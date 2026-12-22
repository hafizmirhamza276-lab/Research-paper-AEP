r"""Check AEP's recovery rule against the paper's per-class model.

Phase 89, corrected in phase 90. The paper's Proposition 3 says, for each of
the four endpoint-capability classes, that AEP's rule is sound and that on
every REACHABLE observation where it declares ambiguity an applied and a
not-applied execution both produce that observation. This script writes that
model down for small values, groups the executions by observation, and compares
the result with what the production code decides.

What this checks, and what it does not:

* It checks the implementation against the stated model. The enumeration below
  is written by hand from the same assumptions as the proposition, so it is no
  independent evidence for the proposition: if an assumption is wrong, the
  enumeration is wrong in the same way and this script still passes.
* The model is bounded (``MAX_BASELINE``, ``MAX_FOREIGN``, two step sizes).
  The paper proofs cover the other values; nothing here is a mechanized proof.

What it runs of the production code, class by class:

* AUTHORITATIVE and POSITIVE-ONLY: ``connector_contract.classify_readback``.
* NEGATIVE-ONLY-READBACK: ``connector_contract.classify_aggregate``.
* NO-READBACK: ``classify_readback`` RAISES for this class, because it must
  never be queried, so there is no classification to compare. The script runs
  ``IntentRecoveryService.recover_intent``, the method that handles the class,
  on both unresolved record statuses. The store, the lease and the connector
  are in-memory stand-ins and the barrier is ``FakeDurabilityBarrier``; the
  Redis scripts are not exercised here. The same route covers a negative-only
  record with no baseline, which ``recover_intent`` handles before any read.

Observations outside the model (a contract or assumption was broken, or the
contract does not say who may produce them, as for CONFLICT) are not part of
the maximality claim. ``ESCALATION_CASES`` lists them, and the script checks
only that the rule escalates each one at once.

``--self-test`` also runs deliberately wrong rules; each must be caught
(docs/26 section 3).

Usage::

    python scripts/check_capability_tightness.py
    python scripts/check_capability_tightness.py --self-test
"""

from __future__ import annotations

import argparse
import asyncio
import contextlib
import sys
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from pathlib import Path
from types import SimpleNamespace
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from aep_core.core.connector_contract import (  # noqa: E402
    ReadbackResult,
    ReconciliationCapability,
    ReconciliationOutcome,
    classify_aggregate,
    classify_readback,
)
from aep_core.core.durability import FakeDurabilityBarrier  # noqa: E402
from aep_core.core.intent_recovery import (  # noqa: E402
    IntentRecoveryService,
    RecoveryConnectorConfig,
)
from aep_core.core.intent_workflow import ConnectorPolicy  # noqa: E402
from aep_core.core.intents import (  # noqa: E402
    UNRESOLVED_INTENT_STATUSES,
    IntentStatus,
    ReconciliationProgress,
)

AUTHORITATIVE = ReconciliationCapability.AUTHORITATIVE_READBACK
POSITIVE_ONLY = ReconciliationCapability.POSITIVE_ONLY_READBACK
NEGATIVE_ONLY = ReconciliationCapability.NEGATIVE_ONLY_READBACK
NO_READBACK = ReconciliationCapability.NO_READBACK

CLASSES: tuple[ReconciliationCapability, ...] = (
    AUTHORITATIVE, POSITIVE_ONLY, NEGATIVE_ONLY, NO_READBACK,
)
#: Sorted values; check_icml_consistency.py compares the paper's class list
#: with this one.
CLASS_NAMES: tuple[str, ...] = tuple(sorted(c.value for c in CLASSES))

# Bounds of the model.
MAX_BASELINE: int = 3                 # a0 in 0..MAX_BASELINE
MAX_FOREIGN: int = 3                  # a1 up to a0 + d + MAX_FOREIGN
STEP_SIZES: tuple[int, ...] = (1, 2)  # d, the declared smallest step

AGG_KEY: str = "g"
WRONG_KEY: str = "g-other"
#: Observation of a negative-only record that carries no baseline.
MISSING_BASELINE: str = "missing-baseline"

# What a rule can answer. RETRY and AMBIGUOUS both draw no conclusion; they
# differ in that a RETRY spends budget and may ask again.
CONCLUDE_APPLIED = "CONFIRMED"
CONCLUDE_NOT_APPLIED = "REFUTED"
CONCLUDE_AMBIGUOUS = "AMBIGUOUS"
CONCLUDE_RETRY = "RETRY"
#: Not an answer: the recovery method queried a class it must not query.
QUERIED = "QUERIED"
NON_CONCLUDING = frozenset({CONCLUDE_AMBIGUOUS, CONCLUDE_RETRY})

#: The verdicts each class can soundly reach on a reachable observation. The
#: paper orders the classes by inclusion of these sets.
VERDICT_SETS: dict[ReconciliationCapability, frozenset[str]] = {
    NO_READBACK: frozenset(),
    POSITIVE_ONLY: frozenset({CONCLUDE_APPLIED}),
    NEGATIVE_ONLY: frozenset({CONCLUDE_NOT_APPLIED}),
    AUTHORITATIVE: frozenset({CONCLUDE_APPLIED, CONCLUDE_NOT_APPLIED}),
}


@dataclass(frozen=True)
class Execution:
    """One execution, reduced to its ground truth and what recovery sees."""

    capability: ReconciliationCapability
    applied: bool
    observation: Any


def _key(observation: Any) -> str:
    """The observation as a grouping key."""
    return str(getattr(observation, "value", observation))


# ---------------------------------------------------------------------------
# The model: reachable observations only, written from the assumptions.
# ---------------------------------------------------------------------------
def enumerate_authoritative() -> list[Execution]:
    """APPLIED only if applied, NOT_APPLIED only if not; any query may fail."""
    return [
        Execution(AUTHORITATIVE, True, ReadbackResult.APPLIED),
        Execution(AUTHORITATIVE, True, ReadbackResult.UNKNOWN),
        Execution(AUTHORITATIVE, False, ReadbackResult.NOT_APPLIED),
        Execution(AUTHORITATIVE, False, ReadbackResult.UNKNOWN),
    ]


def enumerate_positive_only() -> list[Execution]:
    """APPLIED only if applied; absence, like a failed query, is UNKNOWN."""
    return [
        Execution(POSITIVE_ONLY, True, ReadbackResult.APPLIED),
        Execution(POSITIVE_ONLY, True, ReadbackResult.UNKNOWN),
        Execution(POSITIVE_ONLY, False, ReadbackResult.UNKNOWN),
    ]


def enumerate_negative_only() -> list[Execution]:
    """Executions under S0--S5 with foreign writers of any size.

    Not applied reaches every ``a1 >= a0`` (foreign writers alone); applied
    reaches every ``a1 >= a0 + d`` (the call plus foreign writers). A read may
    also fail (``a1`` is None) in either case. ``a1`` is enumerated directly
    rather than as a sum of foreign writes, so the upper bound of the window
    does not make large values look decidable.
    """
    out: list[Execution] = []
    for a0 in range(MAX_BASELINE + 1):
        for d in STEP_SIZES:
            for a1 in range(a0, a0 + d + MAX_FOREIGN + 1):
                observation = (a0, d, AGG_KEY, a1)
                out.append(Execution(NEGATIVE_ONLY, False, observation))
                if a1 >= a0 + d:
                    out.append(Execution(NEGATIVE_ONLY, True, observation))
            for applied in (True, False):
                out.append(
                    Execution(NEGATIVE_ONLY, applied, (a0, d, AGG_KEY, None)))
    return out


def enumerate_no_readback() -> list[Execution]:
    """No query: the observation is the unresolved record's status alone."""
    return [
        Execution(NO_READBACK, applied, status)
        for status in sorted(UNRESOLVED_INTENT_STATUSES, key=lambda s: s.value)
        for applied in (True, False)
    ]


CLASS_ENUMERATORS: dict[
    ReconciliationCapability, Callable[[], list[Execution]]
] = {
    AUTHORITATIVE: enumerate_authoritative,
    POSITIVE_ONLY: enumerate_positive_only,
    NEGATIVE_ONLY: enumerate_negative_only,
    NO_READBACK: enumerate_no_readback,
}


# ---------------------------------------------------------------------------
# Outside the model: fail-closed handling, a design property. No ground truth
# is attached, because no claim about executions is made for these.
# ---------------------------------------------------------------------------
ESCALATION_CASES: tuple[tuple[str, ReconciliationCapability, Any], ...] = (
    ("CONFLICT: the contract does not say who may produce it",
     AUTHORITATIVE, ReadbackResult.CONFLICT),
    ("CONFLICT: the contract does not say who may produce it",
     POSITIVE_ONLY, ReadbackResult.CONFLICT),
    ("NOT_APPLIED breaks the positive-only contract",
     POSITIVE_ONLY, ReadbackResult.NOT_APPLIED),
    ("APPLIED breaks the negative-only contract",
     NEGATIVE_ONLY, ReadbackResult.APPLIED),
    ("no baseline in the record breaks S3",
     NEGATIVE_ONLY, MISSING_BASELINE),
    ("another aggregate's key breaks S0",
     NEGATIVE_ONLY, (1, 1, WRONG_KEY, 1)),
    ("a1 < a0 breaks S1 or S5",
     NEGATIVE_ONLY, (1, 1, AGG_KEY, 0)),
    ("a1 < a0 breaks S1 or S5",
     NEGATIVE_ONLY, (3, 2, AGG_KEY, 1)),
)


# ---------------------------------------------------------------------------
# The production code.
# ---------------------------------------------------------------------------
_OUTCOME_LABEL = {
    ReconciliationOutcome.CONFIRMED: CONCLUDE_APPLIED,
    ReconciliationOutcome.REFUTED: CONCLUDE_NOT_APPLIED,
    ReconciliationOutcome.PERMANENTLY_AMBIGUOUS: CONCLUDE_AMBIGUOUS,
    ReconciliationOutcome.RETRY: CONCLUDE_RETRY,
}
_STATUS_LABEL = {
    IntentStatus.FIRED_CONFIRMED: CONCLUDE_APPLIED,
    IntentStatus.FAILED_CONFIRMED: CONCLUDE_NOT_APPLIED,
    IntentStatus.PERMANENTLY_AMBIGUOUS: CONCLUDE_AMBIGUOUS,
    IntentStatus.FIRED_UNCONFIRMED: CONCLUDE_RETRY,
}


class _StandInConnector:
    """Declares a capability and records whether anything queried it."""

    def __init__(self, capability: ReconciliationCapability) -> None:
        self.reconciliation_capability = capability
        self.queried = False

    async def read_back(self, **_: Any) -> None:
        self.queried = True

    async def read_aggregate(self, **_: Any) -> None:
        self.queried = True


class _StandInStore:
    """One unresolved record in memory, without Redis."""

    unresolved_ttl_seconds = 365 * 24 * 60 * 60
    redis = None

    def __init__(self, status: IntentStatus) -> None:
        self.version = 1
        self.intent = SimpleNamespace(
            intent_id="i", step_id="s", correlation_id="k", connector="c",
            target="t", request_fingerprint="f", status=status,
            reconcile_after=0.0, aggregate_baseline=None,
            reconciliation=ReconciliationProgress(
                attempt_count=0, next_check_at=0.0),
        )

    async def get_execution(self, _: str) -> SimpleNamespace:
        return SimpleNamespace(
            version=self.version, intent_ledger={"i": self.intent})

    async def redis_time(self) -> float:
        return 1.0

    @contextlib.asynccontextmanager
    async def pinned_connection(self):
        yield None

    async def transition_intent(
        self, *, new_status: IntentStatus, **_: Any
    ) -> SimpleNamespace:
        self.version += 1
        self.intent = SimpleNamespace(
            **{**vars(self.intent), "status": new_status})
        return self.intent


class _StandInLease:
    async def acquire_lock(self, *_: Any, **__: Any) -> str:
        return "token"

    async def release_lock(self, *_: Any) -> bool:
        return True


def run_recovery(
    capability: ReconciliationCapability, status: IntentStatus
) -> str:
    """Run the production ``recover_intent`` on one record with no baseline."""
    connector = _StandInConnector(capability)
    service = IntentRecoveryService(
        store=_StandInStore(status),
        lock_manager=_StandInLease(),
        connectors={"c": RecoveryConnectorConfig(
            connector=connector,
            barrier=FakeDurabilityBarrier(),
            policy=ConnectorPolicy(client_timeout_seconds=1.0),
        )},
    )
    result = asyncio.run(service.recover_intent("e", "i"))
    if result is None:
        raise RuntimeError(f"recovery did not run on {status.value}")
    if connector.queried or result.readback_performed:
        return QUERIED
    return _STATUS_LABEL[result.status]


def real_rule(execution: Execution) -> str:
    """What the production code answers for this observation."""
    capability, observation = execution.capability, execution.observation
    if capability is NO_READBACK:
        return run_recovery(capability, observation)
    if observation == MISSING_BASELINE:
        return run_recovery(capability, IntentStatus.FIRED_UNCONFIRMED)
    if isinstance(observation, ReadbackResult):
        return _OUTCOME_LABEL[classify_readback(capability, observation).outcome]
    a0, d, key, a1 = observation
    read = None if a1 is None else SimpleNamespace(
        aggregate_key=key, value=str(a1))
    return _OUTCOME_LABEL[classify_aggregate(
        aggregate_key=AGG_KEY, a0=str(a0), d=str(d), observation=read,
    ).outcome]


# ---------------------------------------------------------------------------
# The comparison.
# ---------------------------------------------------------------------------
@dataclass
class ClassReport:
    capability: ReconciliationCapability
    executions: int = 0
    distinct_observations: int = 0
    decidable: int = 0
    ambiguous: int = 0
    escalation_cases: int = 0
    verdicts: set[str] = field(default_factory=set)
    wrong_conclusion: list[str] = field(default_factory=list)
    wrong_ambiguity: list[str] = field(default_factory=list)
    not_escalated: list[str] = field(default_factory=list)
    wrong_verdicts: list[str] = field(default_factory=list)

    @property
    def problems(self) -> list[str]:
        return (self.wrong_conclusion + self.wrong_ambiguity
                + self.not_escalated + self.wrong_verdicts)

    @property
    def ok(self) -> bool:
        return not self.problems


def tightness_report(
    rule: Callable[[Execution], str] = real_rule,
    classes: Iterable[ReconciliationCapability] = CLASSES,
) -> dict[ReconciliationCapability, ClassReport]:
    """Compare ``rule`` with the model, class by class.

    A reachable observation is decidable when one ground truth produces it and
    ambiguous when both do. The rule must conclude correctly on the first kind
    and draw no conclusion on the second. NO-READBACK records and every
    observation outside the model must be escalated at once.
    """
    reports: dict[ReconciliationCapability, ClassReport] = {}
    for capability in classes:
        report = ClassReport(capability)
        executions = CLASS_ENUMERATORS[capability]()
        report.executions = len(executions)
        groups: dict[str, list[Execution]] = {}
        for execution in executions:
            groups.setdefault(_key(execution.observation), []).append(execution)
        report.distinct_observations = len(groups)
        for key, group in groups.items():
            answer = rule(group[0])
            where = f"{capability.value}[{key}]: rule said {answer}"
            truths = {execution.applied for execution in group}
            if len(truths) == 2:
                report.ambiguous += 1
                if answer not in NON_CONCLUDING:
                    report.wrong_conclusion.append(
                        f"{where}, both ground truths are reachable")
                elif capability is NO_READBACK and answer != CONCLUDE_AMBIGUOUS:
                    report.not_escalated.append(f"{where}, want escalation")
                continue
            report.decidable += 1
            want = CONCLUDE_APPLIED if truths == {True} else CONCLUDE_NOT_APPLIED
            if answer == want:
                report.verdicts.add(answer)
            elif answer in NON_CONCLUDING:
                report.wrong_ambiguity.append(
                    f"{where}, the observation is decidable ({want})")
            else:
                report.wrong_conclusion.append(
                    f"{where}, only {want} is reachable")
        for label, owner, observation in ESCALATION_CASES:
            if owner is not capability:
                continue
            report.escalation_cases += 1
            # The ground truth is not read by any rule and none is claimed.
            answer = rule(Execution(capability, False, observation))
            if answer != CONCLUDE_AMBIGUOUS:
                report.not_escalated.append(
                    f"{capability.value}[{_key(observation)}]: rule said "
                    f"{answer}, want escalation ({label})")
        if report.verdicts != VERDICT_SETS[capability]:
            report.wrong_verdicts.append(
                f"{capability.value}: reaches {sorted(report.verdicts)}, the "
                f"paper says {sorted(VERDICT_SETS[capability])}")
        reports[capability] = report
    return reports


# ---------------------------------------------------------------------------
# Deliberately wrong rules: each changes one answer of the real rule.
# ---------------------------------------------------------------------------
def wrong_positive_only_rule(execution: Execution) -> str:
    """POSITIVE_ONLY that reads absence (UNKNOWN) as a refutation."""
    if execution.capability is POSITIVE_ONLY \
            and execution.observation is ReadbackResult.UNKNOWN:
        return CONCLUDE_NOT_APPLIED
    return real_rule(execution)


def wrong_no_readback_rule(execution: Execution) -> str:
    """NO_READBACK that concludes without evidence."""
    if execution.capability is NO_READBACK:
        return CONCLUDE_APPLIED
    return real_rule(execution)


def wrong_negative_only_rule(execution: Execution) -> str:
    """NEGATIVE_ONLY that refutes on ``a1 - a0 <= d`` instead of ``< d``."""
    observation = execution.observation
    if execution.capability is NEGATIVE_ONLY and type(observation) is tuple:
        a0, d, key, a1 = observation
        if key == AGG_KEY and a1 is not None and 0 <= a1 - a0 <= d:
            return CONCLUDE_NOT_APPLIED
    return real_rule(execution)


def wrong_authoritative_rule(execution: Execution) -> str:
    """AUTHORITATIVE that confirms on UNKNOWN."""
    if execution.capability is AUTHORITATIVE \
            and execution.observation is ReadbackResult.UNKNOWN:
        return CONCLUDE_APPLIED
    return real_rule(execution)


def wrong_regression_rule(execution: Execution) -> str:
    """NEGATIVE_ONLY that reads ``a1 < a0`` as a refutation."""
    observation = execution.observation
    if execution.capability is NEGATIVE_ONLY and type(observation) is tuple:
        a0, _, key, a1 = observation
        if key == AGG_KEY and a1 is not None and a1 < a0:
            return CONCLUDE_NOT_APPLIED
    return real_rule(execution)


def wrong_contract_violation_rule(execution: Execution) -> str:
    """Trusts a value the class is not permitted to assert."""
    if (execution.capability, execution.observation) == (
            POSITIVE_ONLY, ReadbackResult.NOT_APPLIED):
        return CONCLUDE_NOT_APPLIED
    return real_rule(execution)


def wrong_conflict_rule(execution: Execution) -> str:
    """Confirms on CONFLICT."""
    if execution.observation is ReadbackResult.CONFLICT:
        return CONCLUDE_APPLIED
    return real_rule(execution)


WRONG_RULES: tuple[tuple[str, Callable[[Execution], str]], ...] = (
    ("POSITIVE_ONLY refutes on absence", wrong_positive_only_rule),
    ("NO_READBACK concludes anything", wrong_no_readback_rule),
    ("NEGATIVE_ONLY refutes on <= d", wrong_negative_only_rule),
    ("AUTHORITATIVE confirms on UNKNOWN", wrong_authoritative_rule),
    ("NEGATIVE_ONLY refutes on a regression", wrong_regression_rule),
    ("POSITIVE_ONLY trusts NOT_APPLIED", wrong_contract_violation_rule),
    ("CONFLICT read as applied", wrong_conflict_rule),
)


def ordering(reports: dict[ReconciliationCapability, ClassReport]) -> str:
    """The verdicts each class soundly reached in the model, on one line."""
    return "; ".join(
        f"{c.value}: {', '.join(sorted(reports[c].verdicts)) or 'none'}"
        for c in reports)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def _print_report(reports: dict[ReconciliationCapability, ClassReport]) -> int:
    for report in reports.values():
        print(
            f"  {'PASS' if report.ok else 'FAIL'}  {report.capability.value}: "
            f"{report.executions} execs, {report.distinct_observations} "
            f"reachable obs, {report.decidable} decidable, "
            f"{report.ambiguous} ambiguous; "
            f"{report.escalation_cases} outside the model"
        )
        for problem in report.problems:
            print(f"        {problem}")
    return sum(not report.ok for report in reports.values())


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument(
        "--self-test", action="store_true",
        help="also run the wrong rules; every one must be caught")
    args = parser.parse_args(argv)
    print("capability-tightness: production rule against the paper's model")
    print(f"  bounds: MAX_BASELINE={MAX_BASELINE}, MAX_FOREIGN={MAX_FOREIGN}, "
          f"STEP_SIZES={STEP_SIZES}")
    print(f"  classes ({len(CLASS_NAMES)}): {', '.join(CLASS_NAMES)}")
    reports = tightness_report()
    failures = _print_report(reports)
    print(f"verdicts each class can soundly reach: {ordering(reports)}")

    if args.self_test:
        print("self-test: each deliberately wrong rule must be caught")
        for label, wrong in WRONG_RULES:
            caught = any(
                not r.ok for r in tightness_report(rule=wrong).values())
            print(f"  {'PASS' if caught else 'FAIL'}  "
                  f"{'caught' if caught else 'NOT caught'}: {label}")
            failures += not caught

    if failures:
        print(f"capability-tightness: {failures} failure(s)")
        return 1
    print("capability-tightness: PASS (implementation matches the stated "
          "model; not evidence for the proposition)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
