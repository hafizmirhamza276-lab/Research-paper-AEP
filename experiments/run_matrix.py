"""The evaluation matrix, as code rather than as a paragraph.

Amendment D2: *"experiments/run_matrix.py executes {system x crash-point x
response-class x read-back-keying} with 30 repetitions per cell, resumable,
seeds recorded, every run in EVALUATION mode on Linux. Before launching, emit
the full matrix plan (cell list + estimated wall time) into the report and the
results directory."*

Four decisions in here are methodological and are stated up front, because
each of them determines what a number in the paper means.

**What a repetition is.** A *cell* needs at least 30 repetitions. The unit of
the metrics in PAPER_ROADMAP.md section 3.2 is one agent execution -- one
intended non-idempotent effect -- so a repetition is one execution, and a cell
is collected as ``runs_per_cell`` independent runs of ``executions_per_run``
executions (3 x 10 by default). Both numbers are recorded. Collecting all 30 in
a single run would make them share one provider, one lease namespace and one
worker-respawn history; collecting 30 separate runs of one execution would cost
thirty provider starts and thirty settling periods per cell and buy nothing but
a longer wall time. Splitting the difference means run-level effects are
sampled too, which is what lets ``analyze.py`` report a cluster-aware interval
rather than assuming thirty independent draws.

**Inapplicable cells are recorded, not filled.** ``after_intent_before_barrier``
does not exist in B0, B1 or B2: those systems write nothing before dispatching,
so there is no window between writing a record and acknowledging it durable.
The plan carries those cells with ``applicable: false`` and the reason, and
nothing is run for them. Aliasing them onto a neighbouring crash point would
have produced a full row of numbers for an experiment that was never performed.

**Every run is isolated.** One provider process, one ledger, one freshly seeded
fault generator per run -- see ``experiments/harness/orchestrate.py`` for the
D0(ii) failure that made this non-negotiable.

**Order is by informativeness, not by loop nesting.** A matrix this size will
not finish in one sitting, so the schedule is tiered: the cells that make up
the paper's Table 1 run first, the remaining response classes second, and the
read-back-keying sensitivity variant last. A partial matrix is then a *usable*
partial matrix, and ``--plan-only`` prints exactly which cells are in which
tier before anything is launched.

    R=experiments/results/my-collection-2026-09-14
    python -m experiments.run_matrix --results-root $R --plan-only
    python -m experiments.run_matrix --results-root $R --redis-url redis://127.0.0.1:6381/15
    python -m experiments.run_matrix --results-root $R --resume  # skips completed runs

``--results-root`` is required and has no default. It used to default to
the frozen ``experiments/results/matrix``; see RESULTS_ROOT_REQUIRED.
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import os
import platform
import sys
import time
import traceback
from dataclasses import dataclass, field, replace
from pathlib import Path
from types import MappingProxyType
from typing import Any, Iterable, Mapping, Sequence

from redis.asyncio import Redis

import yaml

from experiments.baselines.contract import ResumePolicy, SystemId, descriptor_for
from experiments.baselines.crash_points import (
    NOT_APPLICABLE_REASONS,
    CrashPointNotApplicable,
    resolve_for_system,
)
from experiments.harness.crash_points import ROADMAP_CRASH_POINTS
from experiments.harness.injector import HAS_SIGKILL
from experiments.harness.orchestrate import run_once
from experiments.mock_api.config import ReadbackKeying

@dataclass(frozen=True)
class N1Condition:
    """Parameterisation for one N1 (NEGATIVE_ONLY_READBACK) arm.

    ``arm`` is either ``"NO_READBACK"`` (the control) or
    ``"NEGATIVE_ONLY_READBACK"`` (the treatment).  ``stale_read_probability``
    and ``foreign_writer_rate`` are written directly into the per-run mock
    config template so that the mock API's Poisson process and stale-read
    knobs are set to the declared values.
    """

    arm: str
    stale_read_probability: float
    foreign_writer_rate: float


@dataclass(frozen=True)
class ReadbackFault:
    """What is wrong with the provider's read-back in one regime (phase 112).

    Handed to the provider as two of its fault settings; the system under test is not
    told. See ``experiments/mock_api/config.py:FaultProfile``.
    """

    visibility_delay_seconds: float = 0.0
    stale_probability: float = 0.0

    def settings(self) -> dict[str, float]:
        return {"readback_visibility_delay_seconds": self.visibility_delay_seconds,
                "readback_stale_probability": self.stale_probability}


#: The matrix's own version. Bumping it is a statement that cells collected
#: under the previous one are not comparable to new ones.
MATRIX_VERSION = "aep.matrix/1"

#: Amendment E5. Set to ``1`` by the operator on a host whose sleep, standby
#: and hibernation have been disabled, on mains power. Recorded into every run
#: config and therefore into every run log; ``analyze.py`` refuses to put a run
#: without it into any absolute-timing aggregate. It is not detected because it
#: cannot be: a host that simply was not idle long enough to suspend is
#: indistinguishable from one that cannot.
SUSPEND_DISABLED_VARIABLE = "AEP_HARNESS_SUSPEND_DISABLED"

DEFAULT_TEMPLATE = Path("experiments/configs/matrix.yaml")
#: There is deliberately NO default results root.
#:
#: This used to be ``"experiments/results/matrix"`` -- the frozen 432-run
#: root every outcome rate in the paper is computed from. A bare invocation
#: wrote into it, and ``--plan-only`` wrote into it too, because the plan
#: files are written before that flag returns. The documented "just print
#: the plan" path overwrote files inside published data.
#:
#: `docs/25` R16 instance 3. Phase 20 removed the same defect from the
#: shell collection scripts and never reached this one, because that sweep
#: only looked at shell scripts.
RESULTS_ROOT_REQUIRED = (
    "REFUSED: --results-root is required and has no default.\n"
    "         It used to default to experiments/results/matrix, the frozen"
    "         432-run root the paper's outcome rates come from, and even"
    "         --plan-only writes matrix-plan.json into it (docs/25 R16).\n"
    "         Name a new dated directory."
)

#: The response classes, named by the endpoint that declares each one in
#: ``experiments/configs/matrix.yaml``. The dimension is the *capability*; the
#: endpoint is how a run selects it.
ENDPOINTS: tuple[tuple[str, str], ...] = (
    ("payments", "AUTHORITATIVE_READBACK"),
    ("notifications", "POSITIVE_ONLY_READBACK"),
    ("ledger_postings", "NO_READBACK"),
)

SYSTEM_ORDER: tuple[SystemId, ...] = (
    SystemId.AEP_FULL,
    SystemId.B0_NAIVE_RETRY,
    SystemId.B1_LEASE_ONLY,
    SystemId.B2_CAS_ONLY,
    SystemId.B3_INTENT_NO_BARRIER,
    SystemId.B4_DURABLE_WORKFLOW,
    SystemId.B4B_DURABLE_WORKFLOW_AT_MOST_ONCE,
)

#: The two systems amendment E1's ablation is between. Running the Redis kill
#: against the other five would cost four hours to demonstrate that systems
#: with no durability barrier are unaffected by one.
ABLATION_SYSTEMS: tuple[SystemId, ...] = (
    SystemId.AEP_FULL,
    SystemId.B3_INTENT_NO_BARRIER,
)


@dataclass(frozen=True)
class Regime:
    """The fault condition a cell is collected under.

    Session 3's matrix had exactly one of these and never named it: every cell
    was ``crash_probability = 1.0`` with no infrastructure fault. Amendments E1
    and E2 add three more conditions, and a condition is not a *dimension* --
    the cells of different regimes are not a cross product, they are different
    experiments that happen to share a harness.

    **The unnamed regime is Session 3's, and that is load-bearing.** ``name``
    is the empty string for it, and :meth:`Cell.key` appends nothing when the
    name is empty, so every cell collected in Session 3 keeps the identity --
    and therefore the results directory -- it was collected under. Eighty-three
    runs are not re-run to accommodate a new field. Any *other* regime
    contributes its name to the key and cannot collide with them.
    """

    name: str
    label: str
    #: Probability that any one execution is selected for the worker crash.
    crash_probability: float
    #: Whether cells in this regime iterate the six crash points. A regime with
    #: no worker crash has one cell per system, not six identical ones.
    iterates_crash_points: bool = True
    #: Amendment E1: where a worker hard-kills Redis, and how long after.
    redis_kill_point: str | None = None
    redis_kill_delay_ms: int = 0
    redis_kill_executions: int = 0
    #: Per-regime shape overrides. The Redis-kill regimes use one execution per
    #: run so that the unit of the fault and the unit of the metric are the
    #: same thing: a second execution would run against a Redis the first one
    #: had just killed, and its outcome would be about the restart.
    runs_per_cell: int | None = None
    executions_per_run: int | None = None
    workers: int | None = None
    #: Restrict the regime to particular systems, or ``None`` for all of them.
    systems: tuple[SystemId, ...] | None = None
    #: And to particular endpoints, keyings and crash points. A regime is an
    #: experiment with a question, and a dimension that cannot change its
    #: answer is not worth an hour of wall time. Every restriction here is
    #: printed in the plan, so what was *not* collected is as visible as what
    #: was -- which is the only honest way to bound a matrix.
    endpoints: tuple[str, ...] | None = None
    keyings: tuple[ReadbackKeying, ...] | None = None
    crash_points: tuple[str, ...] | None = None
    #: When set, marks this as an N1 regime; ``None`` for every existing regime
    #: so their echoes are unchanged.
    n1: N1Condition | None = None
    #: Phase 112. ``None`` for every regime with a truthful, prompt read-back, and then
    #: absent from the echo.
    readback: ReadbackFault | None = None

    def echo(self) -> dict[str, Any]:
        result: dict[str, Any] = {
            "name": self.name or "(session-3 baseline)",
            "label": self.label,
            "crash_probability": self.crash_probability,
            "iterates_crash_points": self.iterates_crash_points,
            "redis_kill_point": self.redis_kill_point,
            "redis_kill_delay_ms": self.redis_kill_delay_ms,
            "redis_kill_executions": self.redis_kill_executions,
            "runs_per_cell": self.runs_per_cell,
            "executions_per_run": self.executions_per_run,
            "workers": self.workers,
            "systems": (
                [system.value for system in self.systems] if self.systems else None
            ),
            "endpoints": list(self.endpoints) if self.endpoints else None,
            "keyings": (
                [keying.value for keying in self.keyings] if self.keyings else None
            ),
            "crash_points": list(self.crash_points) if self.crash_points else None,
        }
        if self.n1 is not None:
            result["n1"] = {
                "arm": self.n1.arm,
                "stale_read_probability": self.n1.stale_read_probability,
                "foreign_writer_rate": self.n1.foreign_writer_rate,
            }
        if self.readback is not None:
            result["readback_fault"] = self.readback.settings()
        return result


#: Every crash point crashed, no infrastructure fault. Session 3's condition,
#: and the one the paper's Table 1 is built from.
REGIME_CRASH_ALWAYS = Regime(
    name="",
    label="every execution crashed, no infrastructure fault",
    crash_probability=1.0,
)

#: Amendment E2. At ``crash_probability = 1.0`` neither AEP-full nor B3
#: completes an execution, so neither emits a single ``execution_resolved``
#: record and RQ3 has no step-latency sample at all. These are the cells that
#: give it one, and the analysis computes overhead from them *only*.
REGIME_NO_CRASH = Regime(
    name="p0",
    label="no crash (RQ3 overhead: the only cells overhead is computed from)",
    crash_probability=0.0,
    iterates_crash_points=False,
    # Overhead is a property of the protocol's own work, and the read-back
    # keying only matters to a *reconciliation*, which a crash-free execution
    # never performs. Collecting the sensitivity variant here would double the
    # cost to reproduce the same number.
    keyings=(ReadbackKeying.CALLER_REFERENCE,),
)

REGIME_CRASH_SOMETIMES = Regime(
    name="p30",
    label="30% of executions crashed (RQ3 mid-point)",
    crash_probability=0.3,
    # One crash point, not six. This regime exists to put a second point on
    # the overhead curve between 0% and 100% crashed; which instruction the
    # crash lands on does not change what the crash-free executions in the
    # same run cost. ``mid_dispatch`` is the representative because it is the
    # one that leaves the provider's state genuinely unknown.
    crash_points=("mid_dispatch",),
    keyings=(ReadbackKeying.CALLER_REFERENCE,),
)

#: Amendment E1, the load-bearing variant. Redis is hard-killed in the window
#: between the intent CAS and the barrier's acknowledgement -- the exact moment
#: AEP-full waits and B3 does not. AEP-full's WAITAOF fails and its
#: DurabilityAck is never issued, so it refuses to dispatch; B3 has already
#: dispatched. No worker crash: the fault under study is Redis dying.
REGIME_REDIS_KILL_PREACK = Regime(
    name="redis-kill-preack",
    label="hard Redis kill between the intent CAS and the barrier ack (E1)",
    crash_probability=0.0,
    iterates_crash_points=False,
    redis_kill_point="after_intent_before_barrier",
    redis_kill_delay_ms=0,
    redis_kill_executions=1,
    runs_per_cell=30,
    executions_per_run=1,
    workers=1,
    systems=ABLATION_SYSTEMS,
    # Two endpoints, chosen because they are where the same mechanism has two
    # different consequences. Under AUTHORITATIVE_READBACK a read-back can
    # rescue a system that dispatched without an acknowledged intent, so the
    # difference shows only in what was applied. Under NO_READBACK nothing can,
    # so it shows in what the system is left able to say. Collecting the middle
    # endpoint as well would cost 60 runs to interpolate between them.
    endpoints=("payments", "ledger_postings"),
    keyings=(ReadbackKeying.CALLER_REFERENCE,),
)

#: Amendment E1's second variant. Armed at the last instruction before
#: transmission and delivered 200 ms later, so the kill lands while the request
#: is in flight -- inside the appendfsync-everysec window measured from B3's
#: intent write, and outside it for AEP-full, whose barrier moved the window's
#: start. This is the variant that would show a lost record if a process kill
#: could lose one; see experiments/harness/redis_kill.py for why it cannot.
REGIME_REDIS_KILL_INFLIGHT = Regime(
    name="redis-kill-inflight",
    label="hard Redis kill 200 ms after transmission, in flight (E1)",
    crash_probability=0.0,
    iterates_crash_points=False,
    redis_kill_point="mid_dispatch",
    redis_kill_delay_ms=200,
    redis_kill_executions=1,
    runs_per_cell=30,
    executions_per_run=1,
    workers=1,
    systems=ABLATION_SYSTEMS,
    # Two endpoints, chosen because they are where the same mechanism has two
    # different consequences. Under AUTHORITATIVE_READBACK a read-back can
    # rescue a system that dispatched without an acknowledged intent, so the
    # difference shows only in what was applied. Under NO_READBACK nothing can,
    # so it shows in what the system is left able to say. Collecting the middle
    # endpoint as well would cost 60 runs to interpolate between them.
    endpoints=("payments", "ledger_postings"),
    keyings=(ReadbackKeying.CALLER_REFERENCE,),
)

#: WS-4 / backlog B1. The same shape as :data:`REGIME_REDIS_KILL_PREACK` with the
#: fault swapped: instead of killing the server at the checkpoint, the device
#: stops accepting writes while Redis keeps running.
#:
#: **The six regimes above are not modified.** This is a seventh Regime object;
#: the frozen cells are what this one is read against, and a change there would
#: make them incomparable to themselves.
#:
#: **The mechanism is selected by the environment**, exactly as Phase 13 Arm A's
#: was: ``AEP_HARNESS_REDIS_FAULT_MECHANISM=write-loss`` plus
#: ``AEP_HARNESS_WRITE_LOSS_DEVICE``. Neither is a ``RunConfig`` field, so no
#: collected run's ``config_digest`` changes.
#:
#: **NO_READBACK only**, which is where ``docs/24`` B1 and the pre-registration
#: both scope it. **Ten executions per run**, unlike the kill regimes' one: B1
#: asks what the protocol does across a sequence once its record is destroyed.
#: WS-6 / B5. The vendor's engine against our model of it, `1fecb1f`.
#:
#: **The six frozen regimes above are not modified**, and neither are B4's
#: frozen cells: this is an additional Regime object whose whole purpose is to
#: be read against them.
#:
#: **Five crash points, not six.** ``after_intent_before_barrier`` is mapped to
#: ``None`` for B5 in ``experiments/baselines/crash_points.py``, so
#: ``resolve_for_system`` raises ``CrashPointNotApplicable`` and the cell is
#: recorded ``not_applicable`` with its reason rather than aliased onto a
#: neighbour. In Temporal the worker issues an RPC and the server persists the
#: record transactionally, so no worker-side pre-acknowledgement window exists
#: to be cut in (``b5_temporal/B5_SEMANTICS.md`` 2.3). B4 and B4b **have**
#: frozen cells at that point, so the gap is real and must show as a gap.
#:
#: **Both arms**, because `1fecb1f`'s H1 and H2 are about B5 and B5b
#: respectively. Thirty runs of ten executions per cell, ten times the frozen
#: B4/B4b cells' three runs: B4's headline is a point estimate on a thin row,
#: and a comparison whose new arm was equally thin could not tell agreement from
#: coincidence.
REGIME_B5_TEMPORAL = Regime(
    name="b5-temporal",
    label="the vendor's durable-execution engine, worker SIGKILL (WS-6)",
    crash_probability=1.0,
    iterates_crash_points=True,
    redis_kill_point=None,
    redis_kill_delay_ms=0,
    redis_kill_executions=0,
    runs_per_cell=30,
    executions_per_run=10,
    workers=1,
    systems=(SystemId.B5_TEMPORAL, SystemId.B5B_TEMPORAL_AT_MOST_ONCE),
    endpoints=("ledger_postings", "payments"),
    keyings=(ReadbackKeying.CALLER_REFERENCE,),
)

REGIME_WRITE_LOSS_PREACK = Regime(
    name="write-loss-preack",
    label="block-level write loss at the intent CAS, before the barrier (B1)",
    crash_probability=0.0,
    iterates_crash_points=False,
    redis_kill_point="after_intent_before_barrier",
    redis_kill_delay_ms=0,
    redis_kill_executions=1,
    runs_per_cell=30,
    executions_per_run=10,
    workers=1,
    systems=ABLATION_SYSTEMS,
    endpoints=("ledger_postings",),
    keyings=(ReadbackKeying.CALLER_REFERENCE,),
)

#: Phase 13 Arm A (WS-3). The SAME fault class as
#: :data:`REGIME_REDIS_KILL_PREACK` -- F3 crash-stop of the state store,
#: delivered at the same instruction boundary -- with the injector's own
#: contribution to the race narrowed by freezing the container before killing
#: it. ``docker pause`` lands in 58.3 ms against ``docker kill``'s 368.4 ms, and
#: with a third of the spread (`docs/30-controlled-fault-mechanism.md`, all four
#: candidate mechanisms measured 100x).
#:
#: **The old regime is not modified and must not be**: the frozen cells are the
#: uncontrolled replication this one is compared against, and a change there
#: would make them incomparable to themselves.
#:
#: **All three capability classes**, which the old regime deliberately does not
#: reach. That regime restricts itself to two endpoints to save 60 runs of
#: interpolation; WS-3 asks whether the prevention result holds *per capability
#: class*, so the middle endpoint is the point rather than an expense. Nothing
#: about the old regime changes: ``endpoints`` is a per-regime restriction and
#: this is a different :class:`Regime` object.
#:
#: **The mechanism itself is selected by the environment**, not by a field here
#: -- ``experiments/harness/redis_kill.py:REDIS_FAULT_MECHANISM_VARIABLE``
#: explains why, and ``docs/31-transmission-event.md`` §4 shows the 150 frozen
#: runs that a new ``RunConfig`` field would have broken.
REGIME_REDIS_PAUSE_KILL_PREACK = Regime(
    name="redis-pause-kill-preack",
    label=(
        "hard Redis kill between the intent CAS and the barrier ack, preceded "
        "by a container freeze so the injector's own latency is 58 ms rather "
        "than 368 ms (WS-3 Arm A)"
    ),
    crash_probability=0.0,
    iterates_crash_points=False,
    redis_kill_point="after_intent_before_barrier",
    redis_kill_delay_ms=0,
    redis_kill_executions=1,
    runs_per_cell=30,
    executions_per_run=1,
    workers=1,
    systems=ABLATION_SYSTEMS,
    endpoints=("payments", "notifications", "ledger_postings"),
    keyings=(ReadbackKeying.CALLER_REFERENCE,),
)

REGIMES: tuple[Regime, ...] = (
    REGIME_CRASH_ALWAYS,
    REGIME_NO_CRASH,
    REGIME_CRASH_SOMETIMES,
    REGIME_REDIS_KILL_PREACK,
    REGIME_REDIS_KILL_INFLIGHT,
    REGIME_WRITE_LOSS_PREACK,
    REGIME_REDIS_PAUSE_KILL_PREACK,
)

# ===========================================================================
# N1 (NEGATIVE_ONLY_READBACK) experiment regimes
# ===========================================================================

#: The physical endpoint for the N1 experiment. Its mock config carries
#: ``aggregate_*`` keys so the aggregate service is active, while the base
#: ``response_class`` is ``NO_READBACK``. The arm's ``declared_capability``
#: overrides what the connector is told -- arm C sees ``NO_READBACK``, arm N
#: sees ``NEGATIVE_ONLY_READBACK``.
N1_ENDPOINT: tuple[str, str] = ("ledger_postings_agg", "NO_READBACK")

#: The two arms: control (C) and treatment (N).
N1_ARMS: tuple[str, str] = ("NO_READBACK", "NEGATIVE_ONLY_READBACK")

#: Stale-read probability knobs (q) for the N1 matrix.
N1_Q: tuple[float, ...] = (0.0, 0.1, 0.5)

#: Foreign-writer rate knobs (rho, in writes per second expected by the
#: Poisson process).
N1_RHO: tuple[float, ...] = (0.0, 1 / 30)

#: Runs per cell for the N1 experiment (session-3 shape).
N1_RUNS_PER_CELL: int = 15


def _n1_regime_name(arm: str, q: float, rho: float) -> str:
    """A stable, unique, filesystem-safe name for one N1 regime."""
    arm_code = "C" if arm == "NO_READBACK" else "N"
    return f"n1-{arm_code}-q{q:g}-rho{rho:.4g}"


def _build_n1_regimes() -> tuple[Regime, ...]:
    """One Regime per (arm, q, rho)."""
    regimes: list[Regime] = []
    for arm in N1_ARMS:
        for q in N1_Q:
            for rho in N1_RHO:
                name = _n1_regime_name(arm, q, rho)
                arm_code = "C" if arm == "NO_READBACK" else "N"
                label = (
                    f"N1 arm {arm_code} ({arm}): q={q:g}, rho={rho:.4g} "
                    f"(stale-read probability and foreign-writer rate)"
                )
                regimes.append(
                    Regime(
                        name=name,
                        label=label,
                        crash_probability=1.0,
                        iterates_crash_points=True,
                        runs_per_cell=N1_RUNS_PER_CELL,
                        executions_per_run=10,
                        workers=2,
                        systems=(SystemId.AEP_FULL,),
                        endpoints=(N1_ENDPOINT[0],),
                        keyings=(ReadbackKeying.CALLER_REFERENCE,),
                        n1=N1Condition(
                            arm=arm,
                            stale_read_probability=q,
                            foreign_writer_rate=rho,
                        ),
                    )
                )
    return tuple(regimes)


N1_REGIMES: tuple[Regime, ...] = _build_n1_regimes()

# ===========================================================================
# Read-backs that are late or stale (phase 112)
# ===========================================================================

#: AEP-full first asks 20 s after its record (client timeout 5 s, buffer 15 s) and, after a
#: crash, once the dead worker's lease of 25 s is gone. The delays lie on either side.
READBACK_FAULTS: Mapping[str, ReadbackFault] = MappingProxyType({
    "rb-delay10": ReadbackFault(visibility_delay_seconds=10.0),
    "rb-delay60": ReadbackFault(visibility_delay_seconds=60.0),
    "rb-stale30": ReadbackFault(stale_probability=0.3),
})

#: Two regimes per fault: every execution crashed, at the two points at which a call was
#: sent and its outcome is not on record, and none crashed. NO_READBACK is left out, since
#: nobody can ask there. Not in ``REGIMES``: a default invocation does not select them.
READBACK_REGIMES: tuple[Regime, ...] = tuple(
    Regime(
        name=name + suffix,
        label=f"{label}; read-back fault {fault.settings()}",
        crash_probability=probability,
        iterates_crash_points=bool(probability),
        endpoints=("payments", "notifications"),
        keyings=(ReadbackKeying.CALLER_REFERENCE,),
        crash_points=(("mid_dispatch", "after_response_before_resolution")
                      if probability else None),
        readback=fault,
    )
    for name, fault in READBACK_FAULTS.items()
    for suffix, probability, label in (("", 1.0, "every execution crashed"),
                                       ("-p0", 0.0, "no crash"))
)

#: Wall-time model, in seconds. **Re-fitted for this session against the 83
#: runs Session 3 actually collected**, whose median wall times were AEP-full
#: 40.0 s, B0 41.1 s, B1 147.3 s, B2 147.2 s, B3 35.4 s and B4 176.3 s. The
#: previous model predicted 35.5 s for all of them and was wrong by a factor of
#: four on half the table, which is why Session 3's "5.86 h" estimate described
#: a matrix that would have taken far longer. A plan that estimates its own
#: cost has to say where the estimate came from and be corrected when the
#: measurements arrive.
PROVIDER_START_SECONDS = 2.5
PER_EXECUTION_SECONDS = 3.2
#: What a crashed execution costs a system that waits for a dead worker's lease
#: to expire. This is ``lock_ttl_seconds`` (25) plus a poll margin, and it is
#: most of B1, B2 and B4's wall time. Charged only to systems that both take a
#: lease and re-execute a crashed execution.
LEASE_WAIT_SECONDS = 26.0
#: What a crashed execution costs a system that re-sends on an ambiguous
#: answer: another provider round trip, sometimes several.
RETRY_SECONDS = 4.0
#: Systems with a recovery service wait for crashed executions to be
#: classified; lease TTL plus the reconciliation delay dominates it.
SETTLE_SECONDS_WITH_RECOVERY = 25.0
SETTLE_SECONDS_WITHOUT_RECOVERY = 1.0
#: One hard kill plus the explicit restart and the readiness wait. Measured:
#: kill 0.8-1.1 s, start 0.9 s, ready ~2 s.
REDIS_KILL_SECONDS = 5.0


@dataclass(frozen=True)
class Cell:
    """One point of the matrix, and whether it can be visited at all."""

    system: SystemId
    crash_point: str
    endpoint: str
    response_class: str
    readback_keying: ReadbackKeying
    tier: int
    applicable: bool
    reason: str | None = None
    regime: Regime = REGIME_CRASH_ALWAYS

    @property
    def key(self) -> str:
        """The cell's identity, and therefore its results directory.

        The regime is appended only when it has a name, which is what keeps
        every Session 3 cell identified by exactly the string it was collected
        under. This is a deliberate compatibility seam, stated here rather than
        discovered later: it is asserted by ``test_cell_identity.py``, so a
        future edit that silently re-keys 83 collected runs fails a test
        instead of quietly re-running them.
        """
        parts = [
            self.system.value,
            self.crash_point,
            self.endpoint,
            self.readback_keying.value,
        ]
        if self.regime.name:
            parts.append(self.regime.name)
        return "|".join(parts)

    @property
    def slug(self) -> str:
        """A short, stable, filesystem-safe identifier for the cell.

        Readable prefix plus a digest of the full key: the prefix is for a
        human scanning a directory listing, the digest is what guarantees two
        different cells never collide on one results directory.
        """
        digest = hashlib.sha256(self.key.encode("utf-8")).hexdigest()[:8]
        return f"{self.system.value.lower()}-{self.crash_point}-{self.endpoint}-{digest}"

    def echo(self) -> dict[str, Any]:
        return {
            "key": self.key,
            "slug": self.slug,
            "system": self.system.value,
            "crash_point": self.crash_point,
            "endpoint": self.endpoint,
            "response_class": self.response_class,
            "readback_keying": self.readback_keying.value,
            "tier": self.tier,
            "applicable": self.applicable,
            "reason": self.reason,
            "regime": self.regime.echo(),
        }


#: What each tier is for, in the order amendment E6 sets. The order is not
#: loop nesting: it is "which unanswered question is worth the next hour".
TIER_LABELS: Mapping[int, str] = MappingProxyType(
    {
        1: (
            "E3: POSITIVE_ONLY_READBACK and NO_READBACK -- where the "
            "known-ambiguity claim lives, and had no evidence at all"
        ),
        2: "E1: the hard-Redis-kill ablation, AEP-full versus B3",
        3: "E2: crash-free and 30% cells -- the only cells RQ3 can use",
        4: "Table 1 completion: AUTHORITATIVE_READBACK, CALLER_REFERENCE",
        5: "ORACLE_FINGERPRINT sensitivity variant",
        6: (
            "N1: NEGATIVE_ONLY_READBACK paired comparison -- arm C (NO_READBACK) "
            "and arm N (NEGATIVE_ONLY_READBACK) across stale-read and foreign-writer rates"
        ),
    }
)


def _tier(regime: Regime, endpoint: str, keying: ReadbackKeying) -> int:
    """Which pass a cell belongs to. Lower runs first.

    Amendment E6 fixes this order and it is a statement about evidence, not
    about convenience. Tier 1 is E3, because the paper's central claim -- that
    silent failure becomes measured, bounded known-ambiguity -- had *zero*
    evidence after Session 3, and the endpoints where it can appear had never
    been run. Tier 2 is E1, the ablation that could not previously show the
    barrier's benefit. Tier 3 is E2, without which RQ3 has no numbers. Tier 4
    is what Session 3 collected and is therefore mostly already done; tier 5 is
    the sensitivity variant, which ``docs/24-readback-keying.md`` argues is
    more generous than a real legacy endpoint and is a robustness check rather
    than a headline.
    """
    if regime.redis_kill_point is not None:
        return 2
    if regime.name in {"p0", "p30"}:
        return 3
    if keying is ReadbackKeying.ORACLE_FINGERPRINT:
        return 5
    return 4 if endpoint == "payments" else 1


def build_cells(
    *,
    systems: Sequence[SystemId] = SYSTEM_ORDER,
    crash_points: Sequence[str] = tuple(ROADMAP_CRASH_POINTS),
    endpoints: Sequence[tuple[str, str]] = ENDPOINTS,
    keyings: Sequence[ReadbackKeying] = tuple(ReadbackKeying),
    regimes: Sequence[Regime] = REGIMES,
) -> tuple[Cell, ...]:
    """Every cell of every regime, including the ones that cannot be run."""
    cells: list[Cell] = []
    for regime in regimes:
        regime_systems = [
            system
            for system in systems
            if regime.systems is None or system in regime.systems
        ]
        # A regime with no worker crash has one cell per system, not six
        # identical ones under six crash-point labels. "none" is what the run
        # config records and what the analysis groups on.
        regime_crash_points = (
            tuple(regime.crash_points or crash_points)
            if regime.iterates_crash_points
            else ("none",)
        )
        regime_endpoints = [
            entry
            for entry in endpoints
            if regime.endpoints is None or entry[0] in regime.endpoints
        ]
        regime_keyings = [
            keying
            for keying in keyings
            if regime.keyings is None or keying in regime.keyings
        ]
        for system in regime_systems:
            for crash_point in regime_crash_points:
                applicable, reason = True, None
                if crash_point != "none":
                    try:
                        resolve_for_system(system, crash_point)
                    except CrashPointNotApplicable:
                        applicable = False
                        reason = NOT_APPLICABLE_REASONS.get(
                            crash_point, "this system has no such moment"
                        )
                if applicable and regime.redis_kill_point is not None:
                    # The kill is aimed at an instruction boundary too, and a
                    # system without that boundary cannot host the experiment.
                    try:
                        resolve_for_system(system, regime.redis_kill_point)
                    except CrashPointNotApplicable:
                        applicable = False
                        reason = NOT_APPLICABLE_REASONS.get(
                            regime.redis_kill_point,
                            "this system has no such moment for the Redis kill",
                        )
                for endpoint, response_class in regime_endpoints:
                    # For N1 regimes, the cell's response_class is the arm's
                    # declared capability (not the physical endpoint's class),
                    # because that is what the connector is told.
                    effective_response_class = (
                        regime.n1.arm
                        if regime.n1 is not None
                        else response_class
                    )
                    for keying in regime_keyings:
                        # N1 cells always go to tier 6; _tier is not consulted.
                        # Tier is computed inside the keying loop because
                        # _tier(regime, endpoint, keying) depends on keying.
                        effective_tier = (
                            6 if regime.n1 is not None
                            else _tier(regime, endpoint, keying)
                        )
                        cells.append(
                            Cell(
                                system=system,
                                crash_point=crash_point,
                                endpoint=endpoint,
                                response_class=effective_response_class,
                                readback_keying=keying,
                                tier=effective_tier,
                                applicable=applicable,
                                reason=reason,
                                regime=regime,
                            )
                        )
    return tuple(cells)


def estimated_run_seconds(cell: Cell, executions_per_run: int, workers: int) -> float:
    """A crude, stated, checkable model of one run's wall time.

    Fitted against Session 3's measured medians (see the constants above). The
    two terms that dominate are both consequences of a *crashed* execution, so
    both are scaled by the regime's crash probability -- which is why the
    crash-free cells of amendment E2 are cheap and the tier-4 cells are not.
    """
    descriptor = descriptor_for(cell.system)
    per_worker = max(1, executions_per_run // max(1, workers))
    settle = (
        SETTLE_SECONDS_WITH_RECOVERY
        if descriptor.has_recovery_service
        else SETTLE_SECONDS_WITHOUT_RECOVERY
    )
    crash_probability = cell.regime.crash_probability
    per_execution = PER_EXECUTION_SECONDS
    if descriptor.resume_policy is ResumePolicy.REEXECUTE_CRASHED:
        if descriptor.uses_lease:
            per_execution += LEASE_WAIT_SECONDS * crash_probability
        if descriptor.retries_on_ambiguity:
            per_execution += RETRY_SECONDS * crash_probability
    total = PROVIDER_START_SECONDS + per_worker * per_execution + settle
    if cell.regime.redis_kill_point is not None:
        total += REDIS_KILL_SECONDS
    return total


def cell_seed(matrix_seed: int, cell: Cell, repetition: int) -> int:
    """A reproducible seed per (matrix, cell, repetition).

    Derived rather than drawn: the plan can then state every seed it will use
    before any of them is used, and a re-run of one cell reproduces exactly the
    workload and fault stream the first collection saw.
    """
    material = f"{matrix_seed}|{MATRIX_VERSION}|{cell.key}|{repetition}"
    digest = hashlib.sha256(material.encode("utf-8")).digest()
    # Kept inside 2**31 so it is representable everywhere a seed is echoed.
    return int.from_bytes(digest[:4], "big") & 0x7FFFFFFF


def n1_cell_seed(matrix_seed: int, cell: Cell, repetition: int) -> int:
    """A reproducible seed for N1 cells, shared across both arms.

    Derived the same way as :func:`cell_seed` except that the arm (embedded in
    ``cell.regime.name``) is omitted from the key material, so arm C and arm N
    with the same (q, rho, crash_point, repetition) always receive the same
    seed.  This is the cross-arm pairing that lets the oracle compare them on
    identical fault/workload streams.

    Not used for non-N1 cells: :func:`cell_seed` handles those and its key is
    unchanged.
    """
    # Omit the regime name (which encodes the arm) from the key.
    # We keep system, crash_point, endpoint, readback_keying, q and rho so
    # that cells that differ on those dimensions get different seeds.
    n1 = cell.regime.n1
    if n1 is None:
        raise ValueError(f"n1_cell_seed called on a non-N1 cell: {cell.key!r}")
    q = n1.stale_read_probability
    rho = n1.foreign_writer_rate
    # Canonical key: everything except the arm.
    material = (
        f"{matrix_seed}|{MATRIX_VERSION}|n1-paired|"
        f"{cell.system.value}|{cell.crash_point}|{cell.endpoint}|"
        f"{cell.readback_keying.value}|q{q:g}|rho{rho:.4g}|{repetition}"
    )
    digest = hashlib.sha256(material.encode("utf-8")).digest()
    return int.from_bytes(digest[:4], "big") & 0x7FFFFFFF


def _paired_for(entry: Mapping[str, Any]) -> tuple[str, int] | None:
    """The pair identity for this run, or None when pairing does not apply.

    Pairing is for the phase-40 agent-interactive branch and nothing else. The
    matrix runs with neither variable set and is bit-for-bit unaffected.

    The identity is exported into the environment because that is where every
    other phase-40 setting lives: ``docs/31`` §4 keeps them out of
    ``RunConfig`` so that ``config_digest`` -- and therefore the
    attributability of 432 collected runs -- does not move. Worker
    subprocesses inherit it.
    """
    from experiments.harness.agent_loop import is_agent_mode, is_interactive
    from experiments.harness.workload import PAIR_ID_ENV, PAIR_SEED_ENV

    if not (is_agent_mode() and is_interactive()):
        os.environ.pop(PAIR_ID_ENV, None)
        os.environ.pop(PAIR_SEED_ENV, None)
        return None
    pair_id = entry.get("pair_id")
    pair_seed = entry.get("pair_seed")
    if pair_id is None or pair_seed is None:
        # A plan written before amendment 8, resumed under the agent branch.
        # Refused rather than silently unpaired: a collection that looks
        # paired and is not is the defect this amendment exists for.
        # SystemExit rather than an Exception on purpose: the run loop catches
        # Exception so that one bad run does not end the matrix, and this is
        # not one bad run -- it is a whole collection that would be recorded as
        # paired without being paired.
        raise SystemExit(
            "REFUSING: the agent-interactive branch requires a paired plan, "
            "and this plan carries no pair_id/pair_seed. It predates "
            "amendment 8. Re-plan into a fresh results root rather than "
            "resuming onto it."
        )
    os.environ[PAIR_ID_ENV] = str(pair_id)
    os.environ[PAIR_SEED_ENV] = str(int(pair_seed))
    return str(pair_id), int(pair_seed)


def pair_key(cell: Cell) -> str:
    """``cell.key`` with the system removed: what both arms share.

    Amendment 8 §4. ``cell.key`` begins with ``self.system.value``, so every
    seed derived from it is arm-specific -- which is correct for the matrix,
    where each cell is its own condition, and is the leak
    ``reports/phase-report-40-fault-symmetry-2026-09-22.md`` named for a
    paired comparison.
    """
    parts = [cell.crash_point, cell.endpoint, cell.readback_keying.value]
    if cell.regime.name:
        parts.append(cell.regime.name)
    return "|".join(parts)


def pair_identity(matrix_seed: int, cell: Cell, repetition: int) -> tuple[str, int]:
    """The ``(id, seed)`` both arms of a repetition are keyed on.

    Derived the same way ``cell_seed`` is, from a key that simply does not
    contain the arm. Two cells that differ only in their system therefore
    resolve to one identity and receive one workload.
    """
    key = pair_key(cell)
    material = f"{matrix_seed}|{MATRIX_VERSION}|pair|{key}|{repetition}"
    digest = hashlib.sha256(material.encode("utf-8")).digest()
    seed = int.from_bytes(digest[:4], "big") & 0x7FFFFFFF
    return f"pair-{hashlib.sha256(key.encode()).hexdigest()[:8]}-r{repetition}", seed


@dataclass
class MatrixPlan:
    """Everything the matrix will do, decided before any of it is done."""

    cells: tuple[Cell, ...]
    runs_per_cell: int
    executions_per_run: int
    workers: int
    matrix_seed: int
    results_root: str
    template: str
    redis_url: str
    runs: list[dict[str, Any]] = field(default_factory=list)

    @property
    def applicable_cells(self) -> list[Cell]:
        return [cell for cell in self.cells if cell.applicable]

    @property
    def estimated_seconds(self) -> float:
        return sum(entry["estimated_seconds"] for entry in self.runs)

    def echo(self) -> dict[str, Any]:
        by_tier: dict[str, dict[str, Any]] = {}
        for entry in self.runs:
            tier = str(entry["tier"])
            bucket = by_tier.setdefault(tier, {"runs": 0, "estimated_seconds": 0.0})
            bucket["runs"] += 1
            bucket["estimated_seconds"] += entry["estimated_seconds"]
        return {
            "matrix_version": MATRIX_VERSION,
            "platform": platform.platform(),
            "python": sys.version.split()[0],
            "has_sigkill": HAS_SIGKILL,
            "suspend_disabled_declared": suspend_disabled_declared(),
            "matrix_seed": self.matrix_seed,
            "runs_per_cell": self.runs_per_cell,
            "executions_per_run": self.executions_per_run,
            "repetitions_per_cell": self.runs_per_cell * self.executions_per_run,
            "workers": self.workers,
            "results_root": self.results_root,
            "template": self.template,
            "redis_url": self.redis_url,
            "cells_total": len(self.cells),
            "cells_applicable": len(self.applicable_cells),
            "cells_not_applicable": len(self.cells) - len(self.applicable_cells),
            "runs_total": len(self.runs),
            "estimated_seconds": round(self.estimated_seconds, 1),
            "estimated_hours": round(self.estimated_seconds / 3600.0, 2),
            "estimate_model": {
                "provider_start_seconds": PROVIDER_START_SECONDS,
                "per_execution_seconds": PER_EXECUTION_SECONDS,
                "settle_seconds_with_recovery": SETTLE_SECONDS_WITH_RECOVERY,
                "settle_seconds_without_recovery": SETTLE_SECONDS_WITHOUT_RECOVERY,
                "source": (
                    "measured from the D0(ii) smoke matrix (six runs, 6 "
                    "executions each) and the Session 2 self-validation"
                ),
            },
            "by_tier": by_tier,
            "cells": [cell.echo() for cell in self.cells],
            "runs": self.runs,
        }


def _regimes(values: Iterable[str] | None) -> tuple[Regime, ...]:
    """Select regimes by name; ``session-3`` names the unnamed one.

    ``n1`` is a group alias that selects all N1 regimes (the full N1 matrix).
    N1 regime names can also be named individually (they are not in ``REGIMES``
    so the default invocation does not include them).
    """
    if not values:
        return REGIMES
    all_regimes = REGIMES + N1_REGIMES + READBACK_REGIMES
    normalised: set[str] = set()
    selected: list[Regime] = []
    for value in values:
        if value == "n1":
            # Group alias: add all N1 regimes.
            for regime in N1_REGIMES:
                if regime.name not in normalised:
                    selected.append(regime)
                    normalised.add(regime.name)
        elif value == "session-3":
            # The unnamed session-3 baseline.
            for regime in REGIMES:
                if regime.name == "" and regime.name not in normalised:
                    selected.append(regime)
                    normalised.add(regime.name)
        else:
            match = next(
                (r for r in all_regimes if r.name == value), None
            )
            if match is None:
                known = sorted(
                    (r.name or "session-3" for r in all_regimes)
                ) + ["n1"]
                raise SystemExit(
                    f"unknown regime(s) {[value]!r}; known: {known}"
                )
            if value not in normalised:
                selected.append(match)
                normalised.add(value)
    return tuple(selected)


def build_plan(arguments) -> MatrixPlan:
    regimes = _regimes(arguments.regimes)
    if arguments.crash_probability is not None:
        # An explicit override applies to every selected regime and is recorded
        # in the plan, so a run collected under it can never be mistaken for
        # one collected under the regime's own probability.
        regimes = tuple(
            replace(
                regime,
                crash_probability=arguments.crash_probability,
                name=f"{regime.name or 'session-3'}-p"
                f"{int(round(arguments.crash_probability * 100))}",
            )
            for regime in regimes
        )
    endpoints = (
        tuple(
            entry for entry in ENDPOINTS if entry[0] in set(arguments.endpoints)
        )
        if arguments.endpoints
        else ENDPOINTS
    )
    if arguments.endpoints and not endpoints:
        raise SystemExit(
            f"unknown endpoint(s) {sorted(set(arguments.endpoints))}; known: "
            f"{[name for name, _ in ENDPOINTS]}"
        )
    # Include the N1 endpoint when any N1 regime is selected, so build_cells
    # can find it in the endpoint list when filtering by regime.endpoints.
    # Existing endpoints stay first so the non-N1 order is unchanged.
    has_n1_regimes = any(r.n1 is not None for r in regimes)
    all_endpoints = endpoints
    if has_n1_regimes and N1_ENDPOINT not in all_endpoints:
        all_endpoints = tuple(list(endpoints) + [N1_ENDPOINT])

    cells = build_cells(
        systems=arguments.systems or SYSTEM_ORDER,
        crash_points=arguments.crash_points or tuple(ROADMAP_CRASH_POINTS),
        endpoints=all_endpoints,
        keyings=arguments.keyings or tuple(ReadbackKeying),
        regimes=regimes,
    )
    # Raise early if N1 regimes are selected but max_tier < 6; a silent
    # plan with zero runs would be harder to notice than a loud error.
    has_n1_cells = any(cell.regime.n1 is not None for cell in cells if cell.applicable)
    if has_n1_cells and arguments.max_tier < 6:
        raise SystemExit(
            f"N1 cells are tier 6 but --max-tier is {arguments.max_tier}. "
            "Pass --max-tier 6 (or higher) to include N1 runs in the plan."
        )

    plan = MatrixPlan(
        cells=cells,
        runs_per_cell=arguments.runs_per_cell,
        executions_per_run=arguments.executions_per_run,
        workers=arguments.workers,
        matrix_seed=arguments.matrix_seed,
        results_root=arguments.results_root,
        template=str(arguments.template),
        redis_url=arguments.redis_url,
    )
    for cell in cells:
        if not cell.applicable:
            continue
        if cell.tier > arguments.max_tier:
            continue
        # A regime may override the shape of its runs. The Redis-kill regimes
        # do: one execution per run, so that the unit of the fault and the unit
        # of the metric are the same execution.
        runs_per_cell = cell.regime.runs_per_cell or arguments.runs_per_cell
        executions_per_run = (
            cell.regime.executions_per_run or arguments.executions_per_run
        )
        workers = cell.regime.workers or arguments.workers

        for repetition in range(runs_per_cell):
            # N1 arms share seeds; ordinary cells use the per-cell seed.
            if cell.regime.n1 is not None:
                seed = n1_cell_seed(arguments.matrix_seed, cell, repetition)
            else:
                seed = cell_seed(arguments.matrix_seed, cell, repetition)

            entry: dict[str, Any] = {
                "run_id": f"{cell.slug}-r{repetition}",
                "cell_key": cell.key,
                "cell_slug": cell.slug,
                "tier": cell.tier,
                "system": cell.system.value,
                "crash_point": cell.crash_point,
                "endpoint": cell.endpoint,
                "response_class": cell.response_class,
                "readback_keying": cell.readback_keying.value,
                "regime": cell.regime.name or "",
                "crash_probability": cell.regime.crash_probability,
                "redis_kill_point": cell.regime.redis_kill_point,
                "redis_kill_delay_ms": cell.regime.redis_kill_delay_ms,
                "redis_kill_executions": cell.regime.redis_kill_executions,
                "executions_per_run": executions_per_run,
                "workers": workers,
                "repetition": repetition,
                "seed": seed,
                # Recorded on every entry so the plan states it before any
                # of it is used, exactly as the per-cell seed is. Applied
                # only on the agent-interactive branch -- see run_once.
                "pair_id": pair_identity(
                    arguments.matrix_seed, cell, repetition
                )[0],
                "pair_seed": pair_identity(
                    arguments.matrix_seed, cell, repetition
                )[1],
                "estimated_seconds": round(
                    estimated_run_seconds(cell, executions_per_run, workers),
                    1,
                ),
            }
            # N1 entries carry the arm's declared capability and the aggregate
            # knobs. These are NOT added to ordinary entries so the plan is
            # byte-identical for existing regimes.
            if cell.regime.n1 is not None:
                entry["declared_capability"] = cell.regime.n1.arm
                entry["stale_read_probability"] = cell.regime.n1.stale_read_probability
                entry["foreign_writer_rate"] = cell.regime.n1.foreign_writer_rate
            if cell.regime.readback is not None:
                entry["readback_fault"] = cell.regime.readback.settings()
            # Phase 107. Like the N1 keys: only on the entries it applies to.
            if (getattr(arguments, "rerun_never_started", False)
                    and cell.system is SystemId.AEP_FULL
                    and cell.regime.crash_probability > 0):
                entry["rerun_never_started"] = True
            plan.runs.append(entry)
    # Interleaved at RUN level: repetition first, cell second. Every cell's
    # repetition 0 runs before any cell's repetition 1.
    #
    # Phase 8.4 session 1 is why. Ordering by cell first collected each cell as
    # one consecutive block, and the harness's `docker kill` latency drifts
    # monotonically upward within a session -- Spearman 0.703 over 120 runs,
    # block medians rising 829 -> 2176 ms. Because the cell order is
    # deterministic, one arm of a paired comparison was always the earlier block
    # and the other always the later one, so arm and drift were *perfectly
    # collinear*: not a large confound to adjust for, but a non-identifiable one
    # that no number of sessions separates. The session's balance check failed
    # at 213 ms against a 100 ms threshold, and kill latency is the measured
    # cause of the applied rate it was comparing.
    #
    # Counterbalancing whole cells across sessions would not fix it, because the
    # drift is monotonic *within* a session: each arm would still be drawn from
    # a different part of it. Alternating run by run draws both arms from the
    # same distribution, whatever shape it has.
    #
    # Identity- and seed-safe, and that is why this is a sort key and nothing
    # else: `run_id` is `cell.slug`-`repetition`, and `cell_seed` derives from
    # `matrix_seed`, `MATRIX_VERSION`, `cell.key` and `repetition`. None of them
    # depends on position, so this changes the order runs are executed in and
    # no run's identity, seed, or workload.
    plan.runs.sort(key=lambda entry: (entry["tier"], entry["repetition"], entry["cell_key"]))
    return plan


def render_plan(plan: MatrixPlan) -> str:
    """The human-readable plan. Written next to the machine-readable one."""
    echo = plan.echo()
    lines = [
        "=" * 78,
        f"AEP evaluation matrix plan ({MATRIX_VERSION})",
        "=" * 78,
        f"  platform             {echo['platform']}",
        f"  python               {echo['python']}",
        f"  real SIGKILL         {echo['has_sigkill']}",
        f"  suspend disabled     {echo['suspend_disabled_declared']}   "
        f"(E5: absolute timing is excluded from every run without this)",
        f"  matrix seed          {echo['matrix_seed']}",
        f"  repetitions/cell     {echo['repetitions_per_cell']} "
        f"({echo['runs_per_cell']} runs x {echo['executions_per_run']} executions)",
        f"  workers per run      {echo['workers']}",
        f"  cells (total)        {echo['cells_total']}",
        f"  cells (applicable)   {echo['cells_applicable']}",
        f"  cells (not applic.)  {echo['cells_not_applicable']}",
        f"  runs planned         {echo['runs_total']}",
        f"  estimated wall time  {echo['estimated_hours']} h "
        f"({echo['estimated_seconds']} s)",
        "",
        "  by tier:",
    ]
    for tier in sorted(echo["by_tier"], key=int):
        bucket = echo["by_tier"][tier]
        label = TIER_LABELS.get(int(tier), "")
        lines.append(
            f"    tier {tier}: {bucket['runs']:>4} runs, "
            f"{bucket['estimated_seconds'] / 3600.0:>5.2f} h   {label}"
        )

    lines += ["", "  regimes (a regime is a condition, not a dimension):"]
    # Iterate REGIMES first, then N1_REGIMES, so the default-invocation output
    # is byte-identical to HEAD (REGIMES order is preserved) and N1 regimes
    # appear when they are in the plan.  ``if not planned: continue`` silently
    # drops any regime that is not represented in this plan.
    for regime in (*REGIMES, *N1_REGIMES, *READBACK_REGIMES):
        planned = sum(
            1 for entry in plan.runs if entry["regime"] == regime.name
        )
        if not planned:
            continue
        shape = (
            f"{regime.runs_per_cell or plan.runs_per_cell} x "
            f"{regime.executions_per_run or plan.executions_per_run}"
        )
        kill = (
            f", redis kill @ {regime.redis_kill_point} +{regime.redis_kill_delay_ms}ms"
            if regime.redis_kill_point
            else ""
        )
        lines.append(
            f"    {(regime.name or '(session-3)'):<22} p(crash)="
            f"{regime.crash_probability:<4} runs={planned:<4} shape={shape}{kill}"
        )
        lines.append(f"      {regime.label}")

    inapplicable = [cell for cell in plan.cells if not cell.applicable]
    if inapplicable:
        lines += ["", "  not applicable (recorded, never run):"]
        seen: set[tuple[str, str]] = set()
        for cell in inapplicable:
            key = (cell.system.value, cell.crash_point)
            if key in seen:
                continue
            seen.add(key)
            lines.append(f"    {cell.system.value:<22} {cell.crash_point:<34} {cell.reason}")
        lines.append(
            f"    ({len(inapplicable)} cells in total, over "
            f"{len(seen)} system/crash-point pairs)"
        )

    lines += ["", "  cell list:", ""]
    lines.append(
        f"    {'tier':<5} {'regime':<20} {'system':<36} {'crash point':<34} "
        f"{'endpoint':<16} {'keying':<20} runs"
    )
    counts: dict[str, int] = {}
    for entry in plan.runs:
        counts[entry["cell_key"]] = counts.get(entry["cell_key"], 0) + 1
    for cell in sorted(plan.cells, key=lambda item: (item.tier, item.key)):
        if not cell.applicable:
            continue
        planned = counts.get(cell.key, 0)
        if planned == 0:
            continue
        lines.append(
            f"    {cell.tier:<5} {(cell.regime.name or '(session-3)'):<20} "
            f"{cell.system.value:<36} {cell.crash_point:<34} "
            f"{cell.endpoint:<16} {cell.readback_keying.value:<20} {planned}"
        )
    lines.append("")
    lines.append("=" * 78)
    return "\n".join(lines)


# ===========================================================================
# Execution
# ===========================================================================


def suspend_disabled_declared() -> bool:
    """Whether the operator declared this host cannot suspend (amendment E5)."""
    return os.environ.get(SUSPEND_DISABLED_VARIABLE, "").strip() in {
        "1",
        "true",
        "TRUE",
        "yes",
    }


#: Modules that inject faults below the process level. Running one of these
#: beside the matrix is not a slow matrix, it is a *wrong* one: they disturb
#: the kernel the matrix's Redis is running on, and the runs that survive the
#: disturbance are indistinguishable from clean runs in every artifact the
#: analysis reads.
HOST_LEVEL_FAULT_INJECTORS = ("experiments.flakey_write_loss",)


async def coordinator_run_id(redis_url: str) -> str | None:
    """The coordinator's identity, so a restart mid-run is visible.

    Redis mints a fresh ``run_id`` on every start, so comparing it either side
    of a run detects a restart that nothing else in the results would record.
    Returns ``None`` if the server cannot be reached, because a probe that
    cannot answer must not be read as "no restart"; the caller treats a
    missing reading as unknown rather than as clean.
    """
    client = Redis.from_url(redis_url, socket_connect_timeout=5, socket_timeout=5)
    try:
        info = await client.info("server")
        return info.get("run_id")
    except Exception:  # noqa: BLE001 -- unreachable is "unknown", not "clean"
        return None
    finally:
        try:
            await client.aclose()
        except Exception:  # noqa: BLE001
            pass


def host_level_fault_injector_running() -> str | None:
    """Name a conflicting fault injector alive on this host, if any.

    Deliberately best-effort: ``/proc`` is read directly so that the check
    needs no dependency and no privileges, and a platform without ``/proc``
    simply reports nothing rather than blocking a run it cannot assess.
    """
    proc = Path("/proc")
    if not proc.is_dir():
        return None
    own = str(os.getpid())
    for entry in proc.iterdir():
        if not entry.name.isdigit() or entry.name == own:
            continue
        try:
            cmdline = (entry / "cmdline").read_bytes().decode(
                "utf-8", errors="replace"
            )
        except OSError:
            continue
        for module in HOST_LEVEL_FAULT_INJECTORS:
            if module in cmdline:
                return module
    return None


def run_directory(results_root: str, entry: dict[str, Any]) -> Path:
    return Path(results_root) / entry["run_id"]


def already_collected(results_root: str, entry: dict[str, Any]) -> bool:
    """A run counts as collected when its own summary exists and parses.

    Deliberately not "the directory exists": a run killed halfway leaves a
    directory full of shards and no summary, and resuming must re-run it
    rather than treat a partial collection as a result.
    """
    summary = run_directory(results_root, entry) / "summary.json"
    if not summary.is_file():
        return False
    try:
        json.loads(summary.read_text(encoding="utf-8"))
    except (ValueError, OSError):
        return False
    return True


def _render_n1_template(
    *,
    results_root: str,
    entry: dict[str, Any],
    base_template: str,
) -> str:
    """Render a per-run mock config template for the N1 experiment.

    Loads the base template (``matrix.yaml``), adds the ``ledger_postings_agg``
    endpoint with the per-run aggregate knobs, and writes it to
    ``<results_root>/<run_id>/n1-template.yaml``.  Arm C and arm N with the
    same (q, rho, crash_point, repetition) produce a byte-identical file
    because the arm's ``declared_capability`` lives in the run config, not in
    the template.
    """
    # Load the base template so we inherit all the shared settings.
    with open(base_template, encoding="utf-8") as fh:
        base: dict[str, Any] = yaml.safe_load(fh)

    q = entry["stale_read_probability"]
    rho = entry["foreign_writer_rate"]

    # Add the N1 endpoint. ``sort_keys=True`` in ``yaml.safe_dump`` ensures the
    # file content is deterministic regardless of dict insertion order.
    endpoints = dict(base.get("endpoints", {}))
    endpoints["ledger_postings_agg"] = {
        "response_class": "NO_READBACK",
        "identity_fields": ["action", "amount_minor"],
        "aggregate_scope": "per_resource",
        "aggregate_increment": 1,
        "aggregate_stale_read_probability": q,
        "aggregate_foreign_writer_rate": rho,
    }
    base["endpoints"] = endpoints

    run_dir = Path(results_root) / entry["run_id"]
    run_dir.mkdir(parents=True, exist_ok=True)
    output_path = run_dir / "n1-template.yaml"
    output_path.write_text(
        yaml.safe_dump(base, sort_keys=True, allow_unicode=True),
        encoding="utf-8",
    )
    return str(output_path)


async def execute_plan(plan: MatrixPlan, arguments) -> int:
    results_root = plan.results_root
    Path(results_root).mkdir(parents=True, exist_ok=True)
    progress_path = Path(results_root) / "matrix-progress.jsonl"

    total = len(plan.runs)
    collected = 0
    skipped = 0
    failed: list[dict[str, Any]] = []
    started_at = time.monotonic()

    for index, entry in enumerate(plan.runs, start=1):
        if arguments.resume and already_collected(results_root, entry):
            skipped += 1
            continue
        if arguments.max_runs and collected >= arguments.max_runs:
            print(
                f"stopping after {collected} runs as instructed (--max-runs); "
                f"{total - index + 1} of {total} planned runs remain"
            )
            break

        label = (
            f"[{index}/{total}] tier {entry['tier']} {entry['system']} "
            f"{entry['crash_point']} {entry['endpoint']} "
            f"{entry['readback_keying']} rep{entry['repetition']}"
        )
        print(label, flush=True)
        started = time.monotonic()
        coordinator_before = await coordinator_run_id(plan.redis_url)
        record: dict[str, Any] = {
            **entry,
            "started_at": started,
            "coordinator_run_id_before": coordinator_before,
        }
        try:
            workers = int(entry.get("workers") or plan.workers)
            executions_per_run = int(
                entry.get("executions_per_run") or plan.executions_per_run
            )
            # Amendment 8 §4. Applied only on the agent-interactive branch:
            # the matrix keeps per-cell seeds, which are correct for it, and
            # no collected run's workload or config_digest moves.
            paired = _paired_for(entry)
            # For N1 entries, render a per-run mock config template that
            # injects the aggregate endpoint. Arm C and arm N with the same
            # (q, rho, crash_point, repetition) must produce a byte-identical
            # template so their mock configs are comparable.
            is_n1 = "declared_capability" in entry
            if is_n1:
                template_path = _render_n1_template(
                    results_root=results_root,
                    entry=entry,
                    base_template=plan.template,
                )
            else:
                template_path = plan.template

            overrides: dict[str, Any] = {
                "run_id": entry["run_id"],
                "seed": entry["seed"],
                "system": entry["system"],
                "workers": workers,
                "executions_per_worker": max(
                    1, executions_per_run // workers
                ),
                "endpoint": entry["endpoint"],
                "readback_keying": entry["readback_keying"],
                "redis_url": plan.redis_url,
                "results_root": results_root,
                # "none" is the plan's word for a regime that schedules no
                # worker crash; the run config's word is None.
                "crash_point": (
                    None
                    if entry["crash_point"] == "none"
                    else entry["crash_point"]
                ),
                "crash_probability": entry["crash_probability"],
                "crash_delay_ms": arguments.crash_delay_ms,
                "redis_kill_point": entry["redis_kill_point"],
                "redis_kill_delay_ms": entry["redis_kill_delay_ms"],
                "redis_kill_executions": entry["redis_kill_executions"],
                "max_dispatch_attempts": arguments.max_dispatch_attempts,
                "poisoned_executions": arguments.poisoned_executions,
                "recovery_deadline_seconds": arguments.recovery_deadline_seconds,
                "suspend_disabled_declared": suspend_disabled_declared(),
            }
            if is_n1:
                overrides["declared_capability"] = entry["declared_capability"]
            if entry.get("rerun_never_started"):
                overrides["rerun_never_started"] = True

            outcome = await run_once(
                run_config_overrides=overrides,
                template_path=template_path,
                port=arguments.port,
                fault_overrides={**FAULTS, **entry.get("readback_fault", {})},
                provider_seed=entry["seed"],
                pair_seed=paired[1] if paired else None,
            )
            report = outcome["report"]
            # A run collected against a coordinator that was replaced
            # underneath it is not a slow run, it is a different experiment.
            # The regimes that kill Redis on purpose expect this and say so.
            coordinator_after = await coordinator_run_id(plan.redis_url)
            record["coordinator_run_id_after"] = coordinator_after
            unexpected_restart = (
                coordinator_before is not None
                and coordinator_after is not None
                and coordinator_before != coordinator_after
                and not entry["redis_kill_point"]
            )
            record["coordinator_restarted_unexpectedly"] = unexpected_restart
            record.update(
                {
                    "status": "collected",
                    "agrees": report.agrees,
                    "settled": outcome["settled"],
                    "undetected_duplicate_applications": (
                        report.undetected_duplicate_applications
                    ),
                    "declared_ambiguous_executions": (
                        report.declared_ambiguous_executions
                    ),
                    "lost_effect_executions": report.lost_effect_executions,
                    "summary": outcome["summary"],
                }
            )
            collected += 1
            if not report.agrees:
                failed.append(record)
            if unexpected_restart:
                # Loud, and in the results rather than only on the terminal:
                # the whole point is that this run looks ordinary otherwise.
                print(
                    "  WARNING: the coordinator's run_id changed during this "
                    f"run ({coordinator_before[:12]} -> "
                    f"{coordinator_after[:12]}). Something restarted Redis "
                    "while the matrix was collecting -- most likely the "
                    "integration suite, which restarts the container by name "
                    "and clears the aep:* namespace. This run is recorded "
                    "with the flag set; do not report it.",
                    flush=True,
                )
            # D4: an undetected duplicate in AEP-full halts the matrix. It is
            # the session's primary result if it happens, and continuing would
            # only bury it under six hours of further runs.
            if (
                entry["system"] == SystemId.AEP_FULL.value
                and report.undetected_duplicate_applications > 0
                and not arguments.no_halt_on_undetected
            ):
                record["halted_matrix"] = True
                _append(progress_path, record)
                print("")
                print("!" * 78)
                print(
                    "HALTED: AEP-full recorded "
                    f"{report.undetected_duplicate_applications} undetected "
                    f"duplicate application(s) in {entry['run_id']}."
                )
                print(
                    "Amendment D4: this is a finding, not an embarrassment. The "
                    "matrix stops here so the reproduction can be minimised. Do "
                    "not re-run or filter to make the number zero."
                )
                print(f"  events:  {outcome['events']}")
                print(f"  summary: {outcome['summary']}")
                print("!" * 78)
                return 3
        except Exception as error:  # noqa: BLE001 -- one bad run must not end the matrix
            record.update(
                {
                    "status": "failed",
                    "error": f"{type(error).__name__}: {error}",
                    "traceback": traceback.format_exc()[-4000:],
                }
            )
            failed.append(record)
            print(f"  FAILED: {type(error).__name__}: {error}", flush=True)
        finally:
            record["wall_seconds"] = round(time.monotonic() - started, 2)
            _append(progress_path, record)

    elapsed = time.monotonic() - started_at
    print("")
    print("=" * 78)
    print(f"collected {collected} run(s), skipped {skipped} already-collected")
    print(f"wall time {elapsed / 3600.0:.2f} h")
    if failed:
        print(f"{len(failed)} run(s) did not agree or did not complete:")
        for record in failed[:20]:
            print(f"  {record['run_id']}: {record.get('error') or 'agrees=False'}")
    print(f"progress: {progress_path}")
    print(
        "resume with: python -m experiments.run_matrix --resume "
        f"--results-root {results_root}"
    )
    print("=" * 78)
    return 1 if failed else 0


def _append(path: Path, record: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, sort_keys=True, default=str) + "\n")
        handle.flush()


#: The fault surface every matrix run shares. Not a matrix dimension: the
#: dimensions are the four the amendment names, and a fifth would multiply the
#: cost without answering any of the four research questions. These values are
#: chosen so that the ambiguous outcomes the protocol exists for actually
#: occur -- a timeout that applies the effect and never answers is the exact
#: situation a naive retry turns into a duplicate.
FAULTS = {
    "timeout_probability": 0.15,
    "server_error_probability": 0.05,
    # Left at zero on purpose. Every duplicate the ledger reports is then
    # caller-caused, which keeps the attribution in reconcile.py exact and
    # keeps the at-most-once prediction checkable for AEP-full and B3.
    "duplicate_response_probability": 0.0,
    "delay": {"distribution": "constant", "seconds": 2.0},
}


def _systems(values: Iterable[str] | None) -> tuple[SystemId, ...] | None:
    if not values:
        return None
    return tuple(SystemId(value) for value in values)


def _keyings(values: Iterable[str] | None) -> tuple[ReadbackKeying, ...] | None:
    if not values:
        return None
    return tuple(ReadbackKeying(value) for value in values)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run the AEP evaluation matrix.")
    parser.add_argument("--redis-url", default="redis://127.0.0.1:6381/15")
    parser.add_argument("--template", type=Path, default=DEFAULT_TEMPLATE)
    # No default: see RESULTS_ROOT_REQUIRED above.
    parser.add_argument("--results-root", default=None)
    parser.add_argument("--matrix-seed", type=int, default=20260806)
    parser.add_argument("--runs-per-cell", type=int, default=3)
    parser.add_argument("--executions-per-run", type=int, default=10)
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument(
        "--crash-probability",
        type=float,
        default=None,
        help=(
            "override every selected regime's crash probability. The regimes "
            "carry their own; this exists for debugging and renames the regime "
            "so an overridden run cannot be pooled with a normal one."
        ),
    )
    parser.add_argument(
        "--regime",
        dest="regimes",
        action="append",
        help=(
            "collect only these regimes: session-3, p0, p30, "
            "redis-kill-preack, redis-kill-inflight, write-loss-preack, b5-temporal, "
            "redis-pause-kill-preack. Use 'n1' as a group alias to select all "
            "NEGATIVE_ONLY_READBACK paired-comparison regimes (tier 6; requires "
            "--max-tier 6)."
        ),
    )
    parser.add_argument("--crash-delay-ms", type=int, default=400)
    parser.add_argument("--max-dispatch-attempts", type=int, default=3)
    parser.add_argument("--poisoned-executions", type=int, default=0)
    parser.add_argument("--recovery-deadline-seconds", type=float, default=120.0)
    parser.add_argument("--port", type=int, default=8099)
    parser.add_argument(
        "--max-tier",
        type=int,
        default=5,
        help=(
            "run only tiers up to this number. Amendment E6's order: "
            "1 = E3 known-ambiguity endpoints, 2 = E1 Redis-kill ablation, "
            "3 = E2 overhead cells, 4 = Table 1 completion, "
            "5 = ORACLE_FINGERPRINT sensitivity, "
            "6 = N1 NEGATIVE_ONLY_READBACK paired comparison"
        ),
    )
    parser.add_argument("--system", dest="systems", action="append")
    parser.add_argument(
        "--endpoint",
        dest="endpoints",
        action="append",
        help="collect only these endpoints (payments, notifications, ledger_postings)",
    )
    parser.add_argument("--crash-point", dest="crash_points", action="append")
    parser.add_argument("--keying", dest="keyings", action="append")
    parser.add_argument("--max-runs", type=int, default=0)
    parser.add_argument("--resume", action="store_true")
    parser.add_argument(
        "--rerun-never-started",
        action="store_true",
        help=(
            "AEP-full only: after recovery, run a crashed execution again if it left "
            "no intent and sent no call. Off for every collection before phase 107."
        ),
    )
    parser.add_argument("--plan-only", action="store_true")
    parser.add_argument(
        "--allow-concurrent-fault-injector",
        action="store_true",
        help=(
            "collect even though a host-level fault injector is running. "
            "The runs will be disturbed in ways nothing downstream can see; "
            "this exists so that the refusal can be tested, not so that it "
            "can be routinely bypassed."
        ),
    )
    parser.add_argument(
        "--no-halt-on-undetected",
        action="store_true",
        help=(
            "do not stop when AEP-full records an undetected duplicate. "
            "Amendment D4 says to halt and minimise the reproduction; this "
            "exists only so the minimisation itself can be scripted."
        ),
    )
    arguments = parser.parse_args(argv)

    # Before build_plan, before render, before any mkdir: a caller that has
    # not said where results go has not decided where results go.
    if not arguments.results_root:
        print(RESULTS_ROOT_REQUIRED)
        return 2

    arguments.systems = _systems(arguments.systems)
    arguments.keyings = _keyings(arguments.keyings)
    arguments.crash_points = tuple(arguments.crash_points or ()) or None

    plan = build_plan(arguments)
    rendered = render_plan(plan)
    print(rendered)

    root = Path(arguments.results_root)
    root.mkdir(parents=True, exist_ok=True)
    (root / "matrix-plan.json").write_text(
        json.dumps(plan.echo(), indent=2, sort_keys=True), encoding="utf-8"
    )
    (root / "matrix-plan.txt").write_text(rendered + "\n", encoding="utf-8")
    print(f"plan written to {root / 'matrix-plan.json'} and matrix-plan.txt")

    if arguments.plan_only:
        return 0
    if not HAS_SIGKILL:
        print(
            "REFUSED: amendment D2 requires every run in EVALUATION mode on "
            "Linux. This platform has no SIGKILL, so its crashes would be "
            "TerminateProcess (Session 2 report F4)."
        )
        return 2
    conflict = host_level_fault_injector_running()
    if conflict and not arguments.allow_concurrent_fault_injector:
        print(
            f"REFUSED: {conflict} is running on this host. It writes "
            "/proc/sys/vm/drop_caches, which is kernel-wide, and the matrix's "
            "Redis lives on the same kernel. A batch collected this way had "
            "runs fail with connection errors and its Redis restarted "
            "underneath it; the runs that completed anyway looked like "
            "ordinary runs. Wait for it to finish, or pass "
            "--allow-concurrent-fault-injector and say so in the report."
        )
        return 2
    return asyncio.run(execute_plan(plan, arguments))


if __name__ == "__main__":  # pragma: no cover - process entry point
    sys.exit(main())
