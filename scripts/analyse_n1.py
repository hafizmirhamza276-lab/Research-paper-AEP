"""Phase 58 (N1 experiment): pre-registered analysis of NEGATIVE_ONLY_READBACK.

Reads a results root directory produced by the N1 harness, validates every run,
produces a per-cell table (arm x q x rho x crash_point), and prints four
hypothesis verdicts: H1 (soundness), H2 (benefit at rho=0), H2' (benefit at
rho>0), H3 (boundary / stale-read sensitivity).

CLI::

    uv run --frozen python scripts/analyse_n1.py \\
        --results-root DIR [--resamples 10000] [--seed 20260806] [--json OUT]

Exit codes: 0 on success (whatever the verdicts are), 2 on InputError.
"""

from __future__ import annotations

import argparse
import json
import math
import random
import re
import sys
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:  # pragma: no cover
    sys.path.insert(0, str(REPO_ROOT))

# Reuse bootstrap machinery from analyse_n1_prediction (do not reimplement).
from scripts.analyse_n1_prediction import (  # noqa: E402
    InputError,
    Rate,
    _rate,
    _stratified_rate,
)
from experiments.statistics import (  # noqa: E402
    DEFAULT_BOOTSTRAP_SEED,
    DEFAULT_RESAMPLES,
    cluster_bootstrap_proportion,
    wilson_interval,
)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

MIN_RUNS_PER_CELL = 15
SCHEMA = "aep.n1-run/1"
ARM_C = "NO_READBACK"
ARM_N = "NEGATIVE_ONLY_READBACK"
KNOWN_ARMS = frozenset({ARM_C, ARM_N})

CRASH_POINTS: tuple[str, ...] = (
    "before_intent_write",
    "after_intent_before_barrier",
    "after_barrier_before_dispatch",
    "mid_dispatch",
    "after_response_before_resolution",
    "after_resolution_before_barrier",
)

_PRE_DISPATCH = frozenset({"after_intent_before_barrier", "after_barrier_before_dispatch"})

# H2' settlement-window floor.
W_MIN_SECONDS = 20.0
# Settlement window [a0 read, a1 read] is at least
# T_client + Buffer + settlement_lag = 5 + 15 + 0 s (RunConfig defaults in
# experiments/harness/config.py); docs/38 §7 states the same window.

FOREIGN_TICK_SECONDS = 1.0
# The harness delivers foreign writes in discrete ticks of this length;
# see FOREIGN_TICK_SECONDS in experiments/harness/runner.py.  A write that
# arrives during a tick is only delivered at the tick boundary.  This constant
# is duplicated here (not imported) so that the analysis does not depend on
# the harness package at import time.

W_EFFECTIVE_MIN_SECONDS = W_MIN_SECONDS - FOREIGN_TICK_SECONDS
# Derivation: reconcile_after = prepared_at + T_client + Buffer +
# settlement_lag, so a1_read - a0_read >= 20 s = W_MIN_SECONDS.
# prepared_at is set at the intent CAS, which happens AFTER the a0 read
# (aep_core/core/intent_workflow.py ~line 500), confirming the 20 s floor.
# However, the harness delivers foreign writes in discrete ticks of
# FOREIGN_TICK_SECONDS = 1.0 s: a write that arrives during a tick is only
# delivered at the tick's end.  Therefore the longest possible covered
# arrival window for writes delivered inside [a0_read, a1_read] is
# W_MIN_SECONDS - FOREIGN_TICK_SECONDS = 19.0 s, not 20.0 s.  The H2'
# bound factor must use exp(-rho * W_EFFECTIVE_MIN_SECONDS) to remain
# conservative under the harness's discrete-tick delivery model.

# H2 frozen prediction (from docs/38 §7 / reports/phase-report-55).
H2_PRED_POINT = 0.361
H2_PRED_LOW = 0.339
H2_PRED_HIGH = 0.383

_DECIMAL_RE = re.compile(r"^\d+$")

# Required keys in the top-level n1 object (the integer 'executions' count key
# is optional; we always derive the count from the list length).
_REQUIRED_RUN_KEYS = frozenset(
    {
        "schema",
        "run_id",
        "arm",
        "crash_point",
        "stale_read_probability",
        "foreign_writer_rate",
        "foreign_increments_delivered",
        "foreign_hook_failures",
        "foreign_delivery_agrees",
        "executions",
    }
)

_REQUIRED_EXEC_KEYS = frozenset(
    {
        "execution_id",
        "crash_selected",
        "status",
        "outcome_class",
        "last_transition_reason",
        "applied_effects",
        "refuted_by_aggregate",
        "refutation",
        "declared_ambiguous",
        "undetected_duplicate",
        "lost_effect",
        "a0",
        "a1",
        "a0_read_wall_ms",
        "a1_read_wall_ms",
        "foreign_increments_in_window",
        "foreign_increments_total",
    }
)


# ---------------------------------------------------------------------------
# Data model
# ---------------------------------------------------------------------------


@dataclass
class RunData:
    run_id: str
    arm: str
    crash_point: str
    stale_read_probability: float
    foreign_writer_rate: float
    executions: list[dict[str, Any]]
    foreign_increments_delivered: int
    foreign_hook_failures: int
    foreign_delivery_agrees: bool


# A cell key identifies a unique experimental condition.
CellKey = tuple[str, float, float, str]  # (arm, q, rho, crash_point)


def _qkey(v: float) -> float:
    return round(v, 6)


def _cell_key(run: RunData) -> CellKey:
    return (
        run.arm,
        _qkey(run.stale_read_probability),
        _qkey(run.foreign_writer_rate),
        run.crash_point,
    )


# ---------------------------------------------------------------------------
# Validation
# ---------------------------------------------------------------------------


def _validate_execution(ex: dict[str, Any], run_id: str) -> None:
    missing = _REQUIRED_EXEC_KEYS - set(ex.keys())
    if missing:
        raise InputError(
            f"run {run_id!r} execution missing keys: {sorted(missing)}"
        )

    eid = ex["execution_id"]
    refuted = bool(ex["refuted_by_aggregate"])
    applied = int(ex["applied_effects"])
    refutation = ex["refutation"]

    if refuted and applied == 0:
        expected = "SOUND"
    elif refuted and applied >= 1:
        expected = "UNSOUND"
    elif not refuted:
        expected = None
    else:
        raise InputError(
            f"run {run_id!r} execution {eid!r}: "
            "cannot determine expected refutation"
        )

    if refutation != expected:
        raise InputError(
            f"run {run_id!r} execution {eid!r}: "
            f"refutation={refutation!r} but expected {expected!r} "
            f"(refuted_by_aggregate={refuted}, applied_effects={applied})"
        )

    for field in ("a0", "a1"):
        val = ex[field]
        if val is not None:
            if not isinstance(val, str) or not _DECIMAL_RE.match(val):
                raise InputError(
                    f"run {run_id!r} execution {eid!r}: "
                    f"{field}={val!r} is not an exact decimal string"
                )


def _parse_run(n1: dict[str, Any], source: Path) -> RunData:
    missing = _REQUIRED_RUN_KEYS - set(n1.keys())
    if missing:
        raise InputError(f"{source}: missing keys: {sorted(missing)}")

    schema = n1["schema"]
    if schema != SCHEMA:
        raise InputError(f"{source}: schema={schema!r} != {SCHEMA!r}")

    arm = n1["arm"]
    if arm not in KNOWN_ARMS:
        raise InputError(f"{source}: unknown arm={arm!r}")

    crash_point = n1["crash_point"]
    if crash_point not in CRASH_POINTS:
        raise InputError(f"{source}: unknown crash_point={crash_point!r}")

    executions = n1["executions"]
    if not isinstance(executions, list):
        raise InputError(f"{source}: 'executions' must be a list")

    run_id: str = n1["run_id"]
    for ex in executions:
        _validate_execution(ex, run_id)

    return RunData(
        run_id=run_id,
        arm=arm,
        crash_point=crash_point,
        stale_read_probability=float(n1["stale_read_probability"]),
        foreign_writer_rate=float(n1["foreign_writer_rate"]),
        executions=executions,
        foreign_increments_delivered=int(n1["foreign_increments_delivered"]),
        foreign_hook_failures=int(n1["foreign_hook_failures"]),
        foreign_delivery_agrees=bool(n1["foreign_delivery_agrees"]),
    )


# ---------------------------------------------------------------------------
# Loading
# ---------------------------------------------------------------------------


def load_results(root: Path) -> tuple[list[RunData], int]:
    """Walk *root*, load every summary.json that contains an 'n1' key.

    Returns ``(runs, skipped)`` where *skipped* counts directories whose
    summary.json is absent or whose payload lacks the 'n1' key.

    Raises :class:`InputError` on the first duplicate run_id or on an empty
    selection (no valid runs at all).
    """
    if not root.is_dir():
        raise InputError(f"results root {root!r} is not a directory or does not exist")

    runs: list[RunData] = []
    skipped = 0
    seen_ids: set[str] = set()

    for entry in sorted(root.iterdir()):
        if not entry.is_dir():
            continue
        summary = entry / "summary.json"
        if not summary.exists():
            skipped += 1
            continue
        with summary.open(encoding="utf-8") as fh:
            data: dict[str, Any] = json.load(fh)
        if "n1" not in data:
            skipped += 1
            continue
        run = _parse_run(data["n1"], summary)
        if run.run_id in seen_ids:
            raise InputError(f"duplicate run_id={run.run_id!r}")
        seen_ids.add(run.run_id)
        runs.append(run)

    if not runs:
        raise InputError(f"no valid runs found in {root!r}")

    return runs, skipped


# ---------------------------------------------------------------------------
# Predicates (operate on execution dicts with native Python types)
# ---------------------------------------------------------------------------


def _is_ambiguous(ex: dict[str, Any]) -> bool:
    return bool(ex["declared_ambiguous"])


def _is_removable(ex: dict[str, Any]) -> bool:
    return bool(ex["declared_ambiguous"]) and int(ex["applied_effects"]) == 0


# ---------------------------------------------------------------------------
# Bootstrap helpers
# ---------------------------------------------------------------------------


def _build_grouped(runs: list[RunData]) -> dict[str, dict[str, list[dict[str, Any]]]]:
    """Build ``{crash_point: {run_id: [executions]}}`` for a set of runs."""
    grouped: dict[str, dict[str, list]] = defaultdict(lambda: defaultdict(list))
    for run in runs:
        for ex in run.executions:
            grouped[run.crash_point][run.run_id].append(ex)
    return {cp: dict(by_run) for cp, by_run in grouped.items()}


def _build_strata(
    grouped: dict[str, dict[str, list[dict[str, Any]]]],
    predicate,
    crash_points: list[str],
) -> list[list[tuple[int, int]]]:
    """Return strata suitable for resampling: one list of (k, n) per crash point."""
    return [
        [
            (sum(1 for ex in execs if predicate(ex)), len(execs))
            for _, execs in sorted(grouped.get(cp, {}).items())
        ]
        for cp in crash_points
    ]


def _strata_rate(strata: list[list[tuple[int, int]]]) -> float:
    k = sum(pair[0] for s in strata for pair in s)
    n = sum(pair[1] for s in strata for pair in s)
    return k / n if n else 0.0


def _resample_strata(
    strata: list[list[tuple[int, int]]], generator: random.Random
) -> float:
    k_total = n_total = 0
    for s in strata:
        if s:
            for _i in range(len(s)):
                k, n = s[generator.randrange(len(s))]
                k_total += k
                n_total += n
    return k_total / n_total if n_total else 0.0


def _stratified_diff_bootstrap(
    c_grouped: dict[str, dict[str, list]],
    n_grouped: dict[str, dict[str, list]],
    predicate,
    *,
    resamples: int,
    seed: int,
    confidence: float = 0.95,
) -> tuple[float, float, float]:
    """Percentile bootstrap CI for (C_rate - N_rate), stratified by crash point.

    C and N runs are resampled independently within each crash-point stratum,
    matching the _stratified_rate contract (runs resampled within each stratum).
    """
    crash_points = sorted(set(c_grouped.keys()) | set(n_grouped.keys()))
    c_strata = _build_strata(c_grouped, predicate, crash_points)
    n_strata = _build_strata(n_grouped, predicate, crash_points)

    point = _strata_rate(c_strata) - _strata_rate(n_strata)

    generator = random.Random(seed)
    draws: list[float] = []
    for _ in range(resamples):
        rc = _resample_strata(c_strata, generator)
        rn = _resample_strata(n_strata, generator)
        draws.append(rc - rn)

    draws.sort()
    tail = (1.0 - confidence) / 2.0
    low = draws[max(0, int(tail * resamples) - 1)]
    high = draws[min(resamples - 1, int((1.0 - tail) * resamples))]
    return point, low, high


def _stratified_diff_diff_bootstrap(
    c_rho_grouped: dict[str, dict[str, list]],
    n_rho_grouped: dict[str, dict[str, list]],
    c0_grouped: dict[str, dict[str, list]],
    n0_grouped: dict[str, dict[str, list]],
    predicate,
    *,
    resamples: int,
    seed: int,
    confidence: float = 0.95,
) -> tuple[float, float, float]:
    """Bootstrap CI for ((C_rho - N_rho) - (C0 - N0)).

    All four groups are resampled independently within each crash-point
    stratum in every draw.  Used for H2' to test whether the removed share
    grew (got worse) at rho > 0.
    """
    crash_points = sorted(
        set(c_rho_grouped.keys())
        | set(n_rho_grouped.keys())
        | set(c0_grouped.keys())
        | set(n0_grouped.keys())
    )
    cr_st = _build_strata(c_rho_grouped, predicate, crash_points)
    nr_st = _build_strata(n_rho_grouped, predicate, crash_points)
    c0_st = _build_strata(c0_grouped, predicate, crash_points)
    n0_st = _build_strata(n0_grouped, predicate, crash_points)

    removed_rho = _strata_rate(cr_st) - _strata_rate(nr_st)
    removed_0 = _strata_rate(c0_st) - _strata_rate(n0_st)
    point = removed_rho - removed_0

    generator = random.Random(seed)
    draws: list[float] = []
    for _ in range(resamples):
        rc = _resample_strata(cr_st, generator)
        rn = _resample_strata(nr_st, generator)
        rc0 = _resample_strata(c0_st, generator)
        rn0 = _resample_strata(n0_st, generator)
        draws.append((rc - rn) - (rc0 - rn0))

    draws.sort()
    tail = (1.0 - confidence) / 2.0
    low = draws[max(0, int(tail * resamples) - 1)]
    high = draws[min(resamples - 1, int((1.0 - tail) * resamples))]
    return point, low, high


# ---------------------------------------------------------------------------
# Per-cell table
# ---------------------------------------------------------------------------


def _cell_stats(
    cell_runs: list[RunData],
    *,
    resamples: int,
    seed: int,
) -> dict[str, Any]:
    arm = cell_runs[0].arm
    all_execs = [ex for run in cell_runs for ex in run.executions]
    by_run: dict[str, list] = {run.run_id: run.executions for run in cell_runs}

    ambig_rate = _rate(by_run, _is_ambiguous, resamples=resamples, seed=seed)

    removable_rate: dict[str, Any] | None = None
    if arm == ARM_C:
        removable_rate = _rate(
            by_run, _is_removable, resamples=resamples, seed=seed
        ).as_dict()

    rho = cell_runs[0].foreign_writer_rate
    nd_runs = sum(
        1
        for run in cell_runs
        if (rho > 0 and run.foreign_increments_delivered == 0)
        or not run.foreign_delivery_agrees
    )

    return {
        "arm": arm,
        "q": cell_runs[0].stale_read_probability,
        "rho": rho,
        "crash_point": cell_runs[0].crash_point,
        "runs": len(cell_runs),
        "executions": len(all_execs),
        "undetected_duplicates": sum(
            1 for ex in all_execs if ex["undetected_duplicate"]
        ),
        "lost_effects": sum(1 for ex in all_execs if ex["lost_effect"]),
        "declared_ambiguity": ambig_rate.as_dict(),
        "SOUND_refuted": sum(
            1 for ex in all_execs if ex["refutation"] == "SOUND"
        ),
        "UNSOUND_refuted": sum(
            1 for ex in all_execs if ex["refutation"] == "UNSOUND"
        ),
        "foreign_increments_delivered": sum(
            run.foreign_increments_delivered for run in cell_runs
        ),
        "nd_runs": nd_runs,
        "hook_failures": sum(run.foreign_hook_failures for run in cell_runs),
        "removable": removable_rate,
    }


def compute_per_cell(
    grouped: dict[CellKey, list[RunData]],
    *,
    resamples: int,
    seed: int,
) -> list[dict[str, Any]]:
    return [
        _cell_stats(cell_runs, resamples=resamples, seed=seed)
        for key, cell_runs in sorted(grouped.items())
    ]


# ---------------------------------------------------------------------------
# Helper: select runs by factors
# ---------------------------------------------------------------------------


def _select(
    runs: list[RunData],
    arm: str | None = None,
    q: float | None = None,
    rho: float | None = None,
) -> list[RunData]:
    result = runs
    if arm is not None:
        result = [r for r in result if r.arm == arm]
    if q is not None:
        result = [r for r in result if abs(r.stale_read_probability - q) < 1e-7]
    if rho is not None:
        rho_key = _qkey(rho)
        result = [r for r in result if _qkey(r.foreign_writer_rate) == rho_key]
    return result


def _min_runs_per_cell(runs: list[RunData]) -> int:
    """Minimum run count over all (crash_point) combinations present."""
    counts: dict[str, int] = defaultdict(int)
    for r in runs:
        counts[r.crash_point] += 1
    return min(counts.values()) if counts else 0


# ---------------------------------------------------------------------------
# H1: soundness
# ---------------------------------------------------------------------------


def h1_verdict(runs: list[RunData]) -> dict[str, Any]:
    """H1 (soundness): arm N, q=0, all rho, all crash points.

    REFUTED if any UNSOUND refutation, undetected duplicate, or lost effect.
    NOT REFUTED if zero of all three and >= MIN_RUNS_PER_CELL per (crash_point, rho).
    INCONCLUSIVE otherwise.
    """
    n_q0 = _select(runs, arm=ARM_N, q=0.0)

    if not n_q0:
        return {"verdict": "INCONCLUSIVE", "reason": "no arm N q=0 runs found"}

    unsound = sum(1 for r in n_q0 for ex in r.executions if ex["refutation"] == "UNSOUND")
    dup = sum(1 for r in n_q0 for ex in r.executions if ex["undetected_duplicate"])
    lost = sum(1 for r in n_q0 for ex in r.executions if ex["lost_effect"])

    counts: dict[tuple[str, float], int] = defaultdict(int)
    for r in n_q0:
        counts[(r.crash_point, _qkey(r.foreign_writer_rate))] += 1

    min_cell_runs = min(counts.values()) if counts else 0

    if unsound > 0 or dup > 0 or lost > 0:
        return {
            "verdict": "REFUTED",
            "unsound_refutations": unsound,
            "undetected_duplicates": dup,
            "lost_effects": lost,
        }
    elif min_cell_runs >= MIN_RUNS_PER_CELL:
        return {
            "verdict": "NOT REFUTED",
            "unsound_refutations": 0,
            "undetected_duplicates": 0,
            "lost_effects": 0,
            "min_runs_per_cell": min_cell_runs,
        }
    else:
        return {
            "verdict": "INCONCLUSIVE",
            "reason": (
                f"minimum {min_cell_runs} runs per (crash_point, rho) cell, "
                f"need {MIN_RUNS_PER_CELL}"
            ),
            "unsound_refutations": 0,
            "undetected_duplicates": 0,
            "lost_effects": 0,
        }


# ---------------------------------------------------------------------------
# H2: benefit at rho=0, q=0
# ---------------------------------------------------------------------------


def h2_verdict(
    runs: list[RunData],
    *,
    resamples: int,
    seed: int,
) -> dict[str, Any]:
    """H2 (benefit): q=0, rho=0.

    removed_share = C_ambig_rate - N_ambig_rate (stratified by crash_point).

    REFUTED if:
      (a) any arm N pre-dispatch execution is declared ambiguous with
          applied_effects==0 and foreign_increments_in_window in {0, None}; OR
      (b) the CI of removed_share excludes the oracle removable fraction
          (arm C stratified rate of declared_ambiguous AND applied_effects==0).

    NOT REFUTED if neither (a) nor (b) holds and both arms have
    >= MIN_RUNS_PER_CELL per crash_point.

    Secondary (reported, does not decide): whether removed_share CI overlaps
    the N1.1 prediction interval [0.339, 0.383].
    """
    c0 = _select(runs, arm=ARM_C, q=0.0, rho=0.0)
    n0 = _select(runs, arm=ARM_N, q=0.0, rho=0.0)

    if not c0 or not n0:
        return {
            "verdict": "INCONCLUSIVE",
            "reason": "missing arm C or N data at q=0, rho=0",
        }

    c_grouped = _build_grouped(c0)
    n_grouped = _build_grouped(n0)

    # Clause (a)
    clause_a_violations: list[dict[str, Any]] = []
    for run in n0:
        if run.crash_point in _PRE_DISPATCH:
            for ex in run.executions:
                fiw = ex["foreign_increments_in_window"]
                if (
                    bool(ex["declared_ambiguous"])
                    and int(ex["applied_effects"]) == 0
                    and (fiw == 0 or fiw is None)
                ):
                    clause_a_violations.append(
                        {
                            "run_id": run.run_id,
                            "execution_id": ex["execution_id"],
                            "crash_point": run.crash_point,
                        }
                    )
    clause_a = len(clause_a_violations) > 0

    # Removed share CI
    removed_point, removed_low, removed_high = _stratified_diff_bootstrap(
        c_grouped, n_grouped, _is_ambiguous, resamples=resamples, seed=seed
    )

    # Oracle removable fraction from this collection (arm C only)
    oracle_rate = _stratified_rate(
        c_grouped, _is_removable, resamples=resamples, seed=seed
    )
    oracle_removable = oracle_rate.point

    # Clause (b): CI excludes oracle removable fraction
    clause_b = not (removed_low <= oracle_removable <= removed_high)

    # Prediction overlap (secondary)
    pred_overlap = not (removed_high < H2_PRED_LOW or removed_low > H2_PRED_HIGH)

    # Run counts
    c_min = _min_runs_per_cell(c0)
    n_min = _min_runs_per_cell(n0)
    enough = c_min >= MIN_RUNS_PER_CELL and n_min >= MIN_RUNS_PER_CELL

    if clause_a or clause_b:
        verdict = "REFUTED"
    elif enough:
        verdict = "NOT REFUTED"
    else:
        verdict = "INCONCLUSIVE"

    return {
        "verdict": verdict,
        "removed_share": {
            "point": removed_point,
            "ci_low": removed_low,
            "ci_high": removed_high,
        },
        "oracle_removable_fraction": oracle_rate.as_dict(),
        "clause_a_violated": clause_a,
        "clause_a_violations": clause_a_violations,
        "clause_b_violated": clause_b,
        "prediction_ci_overlap": pred_overlap,
        "prediction": {
            "point": H2_PRED_POINT,
            "ci_low": H2_PRED_LOW,
            "ci_high": H2_PRED_HIGH,
        },
        "min_c_runs_per_crash_point": c_min,
        "min_n_runs_per_crash_point": n_min,
    }


# ---------------------------------------------------------------------------
# H2': benefit at rho > 0, q = 0
# ---------------------------------------------------------------------------


def h2_prime_verdict(
    runs: list[RunData],
    *,
    resamples: int,
    seed: int,
) -> dict[str, Any]:
    """H2' (rho > 0, q == 0): secondary prediction.

    For each rho > 0: removed_share_rho = C_ambig - N_ambig, stratified by
    crash point.

    Two refutation clauses (either causes REFUTED):

    Clause (a) — bound from the design:
      REFUTED if the CI lower bound of removed_share(rho) >
      (CI upper bound of removable_C(rho)) * exp(-rho * W_MIN_SECONDS),
      where removable_C(rho) is arm C's stratified rate of
      (declared_ambiguous AND applied_effects == 0) at that rho, q=0.
      Under a Poisson foreign writer at rate rho, P(no foreign write in the
      window of length >= W_MIN_SECONDS) <= exp(-rho * W_MIN_SECONDS), so the
      bound is a physical ceiling; exceeding it means the system removes more
      ambiguity than is possible given the foreign-write model.

    Clause (b) — direction check (kept from attempt 1):
      REFUTED if the CI lower bound of
      (removed_share_rho - removed_share_0) > 0, because foreign writes can
      only reduce removals, not increase them.

    Verdict precedence: any REFUTED -> REFUTED; else any rho with
    < MIN_RUNS_PER_CELL runs -> INCONCLUSIVE; else NOT REFUTED.
    """
    # rho=0 baseline
    c0 = _select(runs, arm=ARM_C, q=0.0, rho=0.0)
    n0 = _select(runs, arm=ARM_N, q=0.0, rho=0.0)

    if not c0 or not n0:
        return {
            "verdict": "INCONCLUSIVE",
            "reason": "missing rho=0 baseline data at q=0",
            "per_rho": [],
        }

    c0_grouped = _build_grouped(c0)
    n0_grouped = _build_grouped(n0)
    removed_0_point, _, _ = _stratified_diff_bootstrap(
        c0_grouped, n0_grouped, _is_ambiguous, resamples=resamples, seed=seed
    )

    rho_values = sorted(
        {
            _qkey(r.foreign_writer_rate)
            for r in runs
            if _qkey(r.stale_read_probability) == 0.0
            and r.foreign_writer_rate > 1e-10
        }
    )

    if not rho_values:
        return {
            "verdict": "INCONCLUSIVE",
            "reason": "no rho > 0 runs at q=0",
            "per_rho": [],
        }

    per_rho: list[dict[str, Any]] = []
    overall_refuted = False
    overall_inconclusive = False

    for rho in rho_values:
        c_rho = _select(runs, arm=ARM_C, q=0.0, rho=rho)
        n_rho = _select(runs, arm=ARM_N, q=0.0, rho=rho)

        if not c_rho or not n_rho:
            overall_inconclusive = True
            per_rho.append(
                {
                    "rho": rho,
                    "verdict": "INCONCLUSIVE",
                    "reason": "missing arm data",
                    "removed_share_rho": None,
                    "removed_share_0": removed_0_point,
                    "diff_rho_minus_0": None,
                    "removable_C": None,
                    "bound": None,
                    "bound_point": None,
                    "clause_a_refuted": False,
                    "clause_b_refuted": False,
                    "refuted": False,
                    "min_runs": 0,
                    "predicted_per_crash_point": {},
                }
            )
            continue

        min_runs = min(_min_runs_per_cell(c_rho), _min_runs_per_cell(n_rho))

        c_rho_grouped = _build_grouped(c_rho)
        n_rho_grouped = _build_grouped(n_rho)

        removed_rho_point, removed_rho_low, removed_rho_high = _stratified_diff_bootstrap(
            c_rho_grouped, n_rho_grouped, _is_ambiguous,
            resamples=resamples, seed=seed,
        )

        diff_point, diff_low, diff_high = _stratified_diff_diff_bootstrap(
            c_rho_grouped, n_rho_grouped, c0_grouped, n0_grouped,
            _is_ambiguous, resamples=resamples, seed=seed,
        )

        # H2' clause (a): removable_C(rho) stratified rate and bound.
        removable_c_rate = _stratified_rate(
            c_rho_grouped, _is_removable, resamples=resamples, seed=seed
        )
        exp_factor = math.exp(-rho * W_EFFECTIVE_MIN_SECONDS)
        bound = removable_c_rate.ci_high * exp_factor
        bound_point = removable_c_rate.point * exp_factor

        clause_a_refuted = removed_rho_low > bound
        clause_b_refuted = diff_low > 0.0
        rho_refuted = clause_a_refuted or clause_b_refuted
        rho_inconclusive = min_runs < MIN_RUNS_PER_CELL

        if rho_refuted:
            overall_refuted = True
        if rho_inconclusive:
            overall_inconclusive = True

        # Point prediction per crash point: removable_C × mean(exp(-rho × W))
        # using measured W from arm N executions with applied=0 and both timing
        # fields present.  Reported for reference; does not decide the verdict.
        predicted_per_cp: dict[str, Any] = {}
        for cp in CRASH_POINTS:
            c_cp = [r for r in c_rho if r.crash_point == cp]
            if not c_cp:
                continue
            c_cp_execs = [ex for r in c_cp for ex in r.executions]
            removable_c_cp = (
                sum(1 for ex in c_cp_execs if _is_removable(ex)) / len(c_cp_execs)
                if c_cp_execs
                else 0.0
            )
            n_cp_cands = [
                ex
                for r in n_rho
                if r.crash_point == cp
                for ex in r.executions
                if int(ex["applied_effects"]) == 0
                and ex.get("a0_read_wall_ms") is not None
                and ex.get("a1_read_wall_ms") is not None
            ]
            if n_cp_cands:
                mean_exp: float | None = sum(
                    math.exp(
                        -rho * (ex["a1_read_wall_ms"] - ex["a0_read_wall_ms"]) / 1000.0
                    )
                    for ex in n_cp_cands
                ) / len(n_cp_cands)
                predicted_removal: float | None = removable_c_cp * mean_exp
            else:
                mean_exp = None
                predicted_removal = None
            predicted_per_cp[cp] = {
                "removable_c_rate": removable_c_cp,
                "mean_exp_neg_rho_W": mean_exp,
                "predicted_removal": predicted_removal,
            }

        per_rho.append(
            {
                "rho": rho,
                "removed_share_rho": {
                    "point": removed_rho_point,
                    "ci_low": removed_rho_low,
                    "ci_high": removed_rho_high,
                },
                "removed_share_0": removed_0_point,
                "diff_rho_minus_0": {
                    "point": diff_point,
                    "ci_low": diff_low,
                    "ci_high": diff_high,
                },
                "removable_C": removable_c_rate.as_dict(),
                "bound": bound,
                "bound_point": bound_point,
                "clause_a_refuted": clause_a_refuted,
                "clause_b_refuted": clause_b_refuted,
                "refuted": rho_refuted,
                "min_runs": min_runs,
                "predicted_per_crash_point": predicted_per_cp,
            }
        )

    if overall_refuted:
        verdict = "REFUTED"
    elif not overall_inconclusive:
        verdict = "NOT REFUTED"
    else:
        verdict = "INCONCLUSIVE"

    return {"verdict": verdict, "removed_share_0": removed_0_point, "per_rho": per_rho}


# ---------------------------------------------------------------------------
# H3: boundary / stale-read sensitivity
# ---------------------------------------------------------------------------


def h3_verdict(runs: list[RunData]) -> dict[str, Any]:
    """H3 (boundary): arm N, rho=0, q in {0.1, 0.5}.

    Counts UNSOUND refutations (applied_effects >= 1 but refuted by aggregate).
    REFUTED if count(q=0.5)==0 or count(q=0.5) <= count(q=0.1).
    NOT REFUTED if count(q=0.5) > 0 and count(q=0.5) > count(q=0.1).
    INCONCLUSIVE if q>0 cells missing or < MIN_RUNS_PER_CELL.
    """
    unsound_per_q: dict[float, dict[str, int]] = {}

    for q in (0.1, 0.5):
        q_runs = _select(runs, arm=ARM_N, q=q, rho=0.0)
        if not q_runs:
            continue
        per_cp: dict[str, int] = defaultdict(int)
        for run in q_runs:
            for ex in run.executions:
                if ex["refutation"] == "UNSOUND":
                    per_cp[run.crash_point] += 1
        unsound_per_q[q] = dict(per_cp)

    # Check presence and run counts
    for q in (0.1, 0.5):
        q_runs = _select(runs, arm=ARM_N, q=q, rho=0.0)
        if not q_runs:
            return {
                "verdict": "INCONCLUSIVE",
                "reason": f"q={q} cells missing",
                "unsound_per_q": {str(k): v for k, v in unsound_per_q.items()},
            }
        min_runs = _min_runs_per_cell(q_runs)
        if min_runs < MIN_RUNS_PER_CELL:
            return {
                "verdict": "INCONCLUSIVE",
                "reason": (
                    f"q={q} has only {min_runs} runs per crash-point cell, "
                    f"need {MIN_RUNS_PER_CELL}"
                ),
                "unsound_per_q": {str(k): v for k, v in unsound_per_q.items()},
            }

    count_01 = sum(unsound_per_q.get(0.1, {}).values())
    count_05 = sum(unsound_per_q.get(0.5, {}).values())

    if count_05 == 0:
        verdict = "REFUTED"
        reason = "UNSOUND count at q=0.5 is zero (injector did not bite: tooling defect)"
    elif count_05 <= count_01:
        verdict = "REFUTED"
        reason = f"count(q=0.5)={count_05} <= count(q=0.1)={count_01}"
    else:
        verdict = "NOT REFUTED"
        reason = f"count(q=0.5)={count_05} > count(q=0.1)={count_01} >= 0"

    return {
        "verdict": verdict,
        "reason": reason,
        "count_q_0_1": count_01,
        "count_q_0_5": count_05,
        "unsound_per_q_per_crash_point": {
            str(k): v for k, v in sorted(unsound_per_q.items())
        },
    }


# ---------------------------------------------------------------------------
# Full analysis
# ---------------------------------------------------------------------------


def analyse(
    runs: list[RunData],
    *,
    skipped: int = 0,
    resamples: int = DEFAULT_RESAMPLES,
    seed: int = DEFAULT_BOOTSTRAP_SEED,
) -> dict[str, Any]:
    grouped: dict[CellKey, list[RunData]] = defaultdict(list)
    for run in runs:
        grouped[_cell_key(run)].append(run)

    return {
        "skipped_dirs": skipped,
        "total_runs": len(runs),
        "per_cell": compute_per_cell(dict(grouped), resamples=resamples, seed=seed),
        "h1": h1_verdict(runs),
        "h2": h2_verdict(runs, resamples=resamples, seed=seed),
        "h2_prime": h2_prime_verdict(runs, resamples=resamples, seed=seed),
        "h3": h3_verdict(runs),
    }


# ---------------------------------------------------------------------------
# Rendering
# ---------------------------------------------------------------------------


def _fmt_ci(d: dict[str, Any]) -> str:
    return f"{d['point']:.3f} [{d['ci_low']:.3f},{d['ci_high']:.3f}]"


def render(report: dict[str, Any]) -> str:
    lines: list[str] = []
    lines.append(
        f"runs={report['total_runs']}  skipped_dirs={report['skipped_dirs']}"
    )

    # Per-cell table header
    hdr = (
        f"{'arm':26} {'q':5} {'rho':7} {'crash_point':34} "
        f"{'runs':4} {'execs':5} {'dup':3} {'lost':4} "
        f"{'ambig_pt':8} {'ambig_CI95':16} "
        f"{'SOUND':5} {'UNSOUND':7} "
        f"{'fid':5} {'nd_r':4} {'hook':4} "
        f"{'removable':10}"
    )
    lines.append("")
    lines.append("=== Per-Cell Table ===")
    lines.append(hdr)
    lines.append("-" * len(hdr))

    for cell in report["per_cell"]:
        da = cell["declared_ambiguity"]
        ci_str = f"[{da['ci_low']:.3f},{da['ci_high']:.3f}]"
        rem = cell["removable"]
        rem_str = f"{rem['point']:.3f}" if rem else "   --"
        lines.append(
            f"{cell['arm']:26} {cell['q']:5.2f} {cell['rho']:7.4f} "
            f"{cell['crash_point']:34} "
            f"{cell['runs']:4d} {cell['executions']:5d} "
            f"{cell['undetected_duplicates']:3d} {cell['lost_effects']:4d} "
            f"{da['point']:8.3f} {ci_str:16} "
            f"{cell['SOUND_refuted']:5d} {cell['UNSOUND_refuted']:7d} "
            f"{cell['foreign_increments_delivered']:5d} "
            f"{cell['nd_runs']:4d} {cell['hook_failures']:4d} "
            f"{rem_str:10}"
        )

    # Verdicts
    for key, label in (
        ("h1", "H1 (soundness)"),
        ("h2", "H2 (benefit, rho=0, q=0)"),
        ("h2_prime", "H2' (rho>0, q=0)"),
        ("h3", "H3 (boundary)"),
    ):
        v = report[key]
        lines.append("")
        lines.append(f"=== Verdict: {label} ===")
        lines.append(v["verdict"])
        # Print key numeric details
        for field in (
            "reason",
            "unsound_refutations",
            "undetected_duplicates",
            "lost_effects",
            "min_runs_per_cell",
            "clause_a_violated",
            "clause_b_violated",
            "prediction_ci_overlap",
            "count_q_0_1",
            "count_q_0_5",
        ):
            if field in v:
                lines.append(f"  {field}: {v[field]}")
        if "removed_share" in v:
            lines.append(f"  removed_share: {_fmt_ci(v['removed_share'])}")
        if "oracle_removable_fraction" in v:
            r = v["oracle_removable_fraction"]
            lines.append(f"  oracle_removable_fraction: {r['point']:.3f}")
        if "prediction_ci_overlap" in v:
            lines.append(
                f"  SECONDARY: removed_share CI overlaps N1.1 prediction "
                f"[{H2_PRED_LOW},{H2_PRED_HIGH}]: {v['prediction_ci_overlap']}"
            )
        if key == "h2_prime":
            lines.append(
                f"  W_EFFECTIVE_MIN_SECONDS={W_EFFECTIVE_MIN_SECONDS:.1f}"
                f" (W_MIN_SECONDS={W_MIN_SECONDS:.1f} - FOREIGN_TICK_SECONDS={FOREIGN_TICK_SECONDS:.1f})"
            )
            for rho_entry in v.get("per_rho", []):
                rho_val = rho_entry["rho"]
                factor = math.exp(-rho_val * W_EFFECTIVE_MIN_SECONDS)
                rsr = rho_entry.get("removed_share_rho")
                if rsr is not None:
                    bound = rho_entry.get("bound")
                    bound_pt = rho_entry.get("bound_point")
                    bound_str = f"{bound:.4f}" if bound is not None else "?"
                    bound_pt_str = f"{bound_pt:.4f}" if bound_pt is not None else "?"
                    drm = rho_entry.get("diff_rho_minus_0") or {}
                    lines.append(
                        f"  rho={rho_val:.6f}: "
                        f"factor={factor:.4f}"
                        f" removed_rho={rsr['point']:.3f} [{rsr['ci_low']:.3f},{rsr['ci_high']:.3f}]"
                        f" bound(a)={bound_str} bound_pt={bound_pt_str}"
                        f" clause_a={rho_entry.get('clause_a_refuted','?')}"
                        f" clause_b(diff={drm.get('ci_low','?')})={rho_entry.get('clause_b_refuted','?')}"
                        f" refuted={rho_entry.get('refuted', '?')}"
                    )
                else:
                    lines.append(
                        f"  rho={rho_val}: {rho_entry.get('verdict','?')}"
                        f" - {rho_entry.get('reason','')}"
                    )

    return "\n".join(lines)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Pre-registered analysis of the N1 NEGATIVE_ONLY_READBACK experiment."
    )
    parser.add_argument("--results-root", type=Path, required=True)
    parser.add_argument("--resamples", type=int, default=DEFAULT_RESAMPLES)
    parser.add_argument("--seed", type=int, default=DEFAULT_BOOTSTRAP_SEED)
    parser.add_argument("--json", type=Path, default=None)
    args = parser.parse_args(argv)

    try:
        runs, skipped = load_results(args.results_root)
    except InputError as exc:
        print(f"INPUT ERROR: {exc}", file=sys.stderr)
        return 2

    report = analyse(runs, skipped=skipped, resamples=args.resamples, seed=args.seed)

    if args.json is not None:
        args.json.write_text(json.dumps(report, indent=2, sort_keys=True), encoding="utf-8")

    print(render(report))
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
