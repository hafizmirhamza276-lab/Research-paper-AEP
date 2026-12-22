r"""Brute-force check of the capability-characterization theorem.

Phase 89 (ICML-theorem).  For each of the four endpoint-capability classes the
paper names (AUTHORITATIVE, POSITIVE-ONLY, NEGATIVE-ONLY-READBACK, NO-READBACK)
this script enumerates a small finite model of executions and the observations
they produce, computes by brute force the set of observations for which both an
``applied`` and a ``not-applied`` execution exist, and checks that AEP's actual
classification rule concludes outside that set and declares ambiguity inside
it.

What the brute force DOES establish (bounded model, not a proof):

* Over the enumerated executions, AEP's real
  :func:`aep_core.core.connector_contract.classify_readback` and
  :func:`aep_core.core.connector_contract.classify_aggregate` (imported
  directly; this script never copies them) do not conclude ``APPLIED`` or
  ``NOT_APPLIED`` on any observation the model also lets the opposite
  execution produce.  So within the model the rules are sound and the paper's
  per-class decidable region is the same as the brute-forced one.

What the brute force does NOT establish:

* It does not prove the theorem.  The paper proofs do.  The enumeration is
  bounded (``MAX_BASELINE``, ``MAX_FOREIGN``, two step sizes).  An execution
  the model does not enumerate (such as one where ``d`` is a parameter rather
  than one of {1, 2}) is not covered.  The theorem's proofs are the thing
  that extends the result to every execution the paper's assumptions allow;
  this script is the companion that keeps the implementation honest against
  the stated region.

The script also runs a battery of ``WRONG`` rules that each deliberately
conclude where the theorem says they must not: a POSITIVE-ONLY rule that
answers ``NOT_APPLIED`` on absence, a NO-READBACK rule that answers anything,
and a NEGATIVE-ONLY rule that refutes on ``a1 - a0 <= d``.  Each wrong rule
must be caught by the same check that the real rules pass, which is how we
know the gate can fail (docs/26 section 3).

Usage::

    python scripts/check_capability_tightness.py            # just the real rules
    python scripts/check_capability_tightness.py --self-test  # also the wrong rules
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

# IMPORTANT: this import is what the theorem is about.  No local copy of the
# rule exists in this file; the gate reads the same function the runtime does.
from aep_core.core.connector_contract import (  # noqa: E402
    ReadbackResult,
    ReconciliationCapability,
    ReconciliationOutcome,
    classify_aggregate,
    classify_readback,
)


# ---------------------------------------------------------------------------
# The theorem's class list.  Kept in a small frozenset so other scripts (and
# the consistency gate) can import it without pulling the whole module.
# ---------------------------------------------------------------------------
CLASSES: tuple[ReconciliationCapability, ...] = (
    ReconciliationCapability.AUTHORITATIVE_READBACK,
    ReconciliationCapability.POSITIVE_ONLY_READBACK,
    ReconciliationCapability.NEGATIVE_ONLY_READBACK,
    ReconciliationCapability.NO_READBACK,
)
#: Sorted literal values, which the icml-consistency gate compares against
#: the class list of ``tab:capabilities`` and ``fig:capability-lattice``.
CLASS_NAMES: tuple[str, ...] = tuple(sorted(c.value for c in CLASSES))


# ---------------------------------------------------------------------------
# Enumeration parameters.  Kept small by design; the brute force is a boundedx
# model, not a scan of all executions the theorem allows.  The report names
# these limits so the model's reach is auditable.
# ---------------------------------------------------------------------------
MAX_BASELINE: int = 3      # a0 ranges over 0..MAX_BASELINE
MAX_FOREIGN: int = 3       # foreign writers add 0..MAX_FOREIGN to A_g in [tau_0, iota_1]
STEP_SIZES: tuple[int, ...] = (1, 2)      # d, the declared minimum applied step

AGG_KEY: str = "g"         # a single aggregate identity suffices for the model
WRONG_KEY: str = "g-other" # an unrelated key used to exercise the S0 branch


# ---------------------------------------------------------------------------
# The verdict a finite execution carries into the check.  "APPLIED" is the
# ground truth ("did the call happen?"), "observation" is what recovery sees,
# "sound_conclusion" is the strongest conclusion a sound rule may draw on
# this observation when only this one execution is consistent with it.
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class Execution:
    capability: ReconciliationCapability
    applied: bool
    observation: Any  # any class-specific observation; keyed by __str__ below


# Observation keys we use for grouping.  They must be hashable and uniquely
# identify what the rule gets to see.
def _key(capability: ReconciliationCapability, observation: Any) -> tuple[str, ...]:
    """A stable, hashable key for grouping executions by the observation."""
    if capability is ReconciliationCapability.NO_READBACK:
        return ("NO_READBACK", "no-query")
    if capability is ReconciliationCapability.NEGATIVE_ONLY_READBACK:
        a0, d, agg_key, a1 = observation
        return ("NEG", str(a0), str(d), agg_key, "none" if a1 is None else str(a1))
    # The querying capabilities' observation is just the ReadbackResult value.
    return (capability.value, observation.value if isinstance(observation, ReadbackResult) else str(observation))


# ---------------------------------------------------------------------------
# Enumeration per class.
# ---------------------------------------------------------------------------
def enumerate_authoritative() -> list[Execution]:
    """Executions of the AUTHORITATIVE class.

    The endpoint answers APPLIED iff the call was applied, and NOT_APPLIED iff
    it was not; transport may degrade either to UNKNOWN or CONFLICT.  CONFLICT
    stands for any corroboration failure (two records for one call, say); we
    treat it as reachable from either ground truth.
    """
    out: list[Execution] = []
    cap = ReconciliationCapability.AUTHORITATIVE_READBACK
    # applied=True: APPLIED is the normal readback; UNKNOWN and CONFLICT model
    # transport failure.  NOT_APPLIED is NOT reachable (the class's
    # defining property is that absence proves the call did not occur).
    for obs in (ReadbackResult.APPLIED, ReadbackResult.UNKNOWN, ReadbackResult.CONFLICT):
        out.append(Execution(cap, True, obs))
    # applied=False: NOT_APPLIED is the normal readback; UNKNOWN and CONFLICT
    # model transport failure.  APPLIED is NOT reachable.
    for obs in (ReadbackResult.NOT_APPLIED, ReadbackResult.UNKNOWN, ReadbackResult.CONFLICT):
        out.append(Execution(cap, False, obs))
    return out


def enumerate_positive_only() -> list[Execution]:
    """Executions of the POSITIVE_ONLY class.

    The endpoint may answer APPLIED when the call was applied; absence proves
    nothing, so from applied=False the connector can only answer UNKNOWN or
    CONFLICT or (defectively) APPLIED.  We also enumerate NOT_APPLIED to
    confirm the contract-violation branch in classify_readback: a POSITIVE_ONLY
    endpoint has no sound way to assert absence.
    """
    out: list[Execution] = []
    cap = ReconciliationCapability.POSITIVE_ONLY_READBACK
    # applied=True: APPLIED, UNKNOWN or CONFLICT.  A POSITIVE_ONLY endpoint
    # that reports NOT_APPLIED is in contract violation; still include that
    # execution so the model exercises the CV branch.
    for obs in (ReadbackResult.APPLIED, ReadbackResult.UNKNOWN,
                ReadbackResult.CONFLICT, ReadbackResult.NOT_APPLIED):
        out.append(Execution(cap, True, obs))
    # applied=False: UNKNOWN or CONFLICT; NOT_APPLIED is a defect, as above.
    # APPLIED is NOT reachable from a correct POSITIVE_ONLY endpoint; if it
    # arrives the rule still trusts it (the paper's rule).  We do not
    # enumerate it from applied=False, so the model preserves the paper's
    # interpretation: APPLIED means applied.
    for obs in (ReadbackResult.UNKNOWN, ReadbackResult.CONFLICT,
                ReadbackResult.NOT_APPLIED):
        out.append(Execution(cap, False, obs))
    return out


def enumerate_negative_only() -> list[Execution]:
    """Executions of the NEGATIVE_ONLY class, under S0--S5.

    The theorem lets foreign writers add any non-negative amount, so we
    enumerate observations analytically rather than by a bounded ``foreign``
    cap that would spuriously make large-``a1`` observations look decidable:

    * for each (a0, d), the baseline a0 is bounded by ``MAX_BASELINE``;
    * for each (a0, d), we enumerate a1 over
      ``range(a0, a0 + d + MAX_FOREIGN + 1)`` plus one strict-regression value
      (a0 - 1, if a0 > 0);
    * an Execution with ``applied=True`` is emitted iff ``a1 >= a0 + d``;
    * an Execution with ``applied=False`` is emitted iff ``a1 >= a0``.

    This matches the theorem's reachability: foreign writers can contribute
    ``a1 - a0`` to the applied=False execution (any non-negative amount), and
    ``a1 - a0 - d`` to the applied=True execution.  The ambiguous region is
    then exactly ``{a1 - a0 >= d}``, which is Proposition 2.

    ``MAX_FOREIGN`` is kept as the ``a1`` range above ``a0 + d`` the check
    exercises: a larger number does not expand the theorem's decidable region.
    """
    out: list[Execution] = []
    cap = ReconciliationCapability.NEGATIVE_ONLY_READBACK
    for a0 in range(MAX_BASELINE + 1):
        for d in STEP_SIZES:
            # a1 in [a0, a0 + d + MAX_FOREIGN] exercises every transition the
            # rule can take at this (a0, d).  Plus one strict regression to
            # cover a1 < a0 (the S1/S5 violation branch of the rule).
            a1_candidates = list(range(a0, a0 + d + MAX_FOREIGN + 1))
            if a0 > 0:
                a1_candidates.append(a0 - 1)
            for a1 in a1_candidates:
                obs = (a0, d, AGG_KEY, a1)
                # applied=True is reachable iff a1 >= a0 + d (foreign writers
                # can supply any non-negative shortfall or surplus >= 0).
                if a1 >= a0 + d:
                    out.append(Execution(cap, True, obs))
                # applied=False is reachable iff a1 >= a0 (foreign writers
                # alone; S1 forbids any decrease).
                if a1 >= a0:
                    out.append(Execution(cap, False, obs))
                # a1 < a0 is an S1/S5 violation; the rule declares ambiguity
                # with a reason.  We emit both sides so the observation
                # stays in the ambiguous bucket, which is what the theorem
                # requires: recovery must not read a regression as a sound
                # refutation.
                if a1 < a0:
                    out.append(Execution(cap, True, obs))
                    out.append(Execution(cap, False, obs))
            # Unusable read: recovery sees a1=None.  Both applied states can
            # produce it, so the observation must be ambiguous (actually
            # budgeted RETRY, but RETRY is non-terminal and therefore not a
            # conclusion in the theorem's sense).
            out.append(Execution(cap, True, (a0, d, AGG_KEY, None)))
            out.append(Execution(cap, False, (a0, d, AGG_KEY, None)))
            # A misrouted read: the observed key differs from the recorded
            # one.  Under S0, both ground truths can produce it (the recovery
            # has no information to tell them apart), and the rule must
            # declare ambiguity (``negative-only-aggregate-key-mismatch``).
            out.append(Execution(cap, True, (a0, d, WRONG_KEY, a0)))
            out.append(Execution(cap, False, (a0, d, WRONG_KEY, a0)))
    return out


def enumerate_no_readback() -> list[Execution]:
    """Executions of the NO_READBACK class.

    No query is issued, so the observation is a single sentinel "no-query"
    for every execution.  Both applied=True and applied=False therefore
    produce the same observation; the theorem's decidable region is empty.
    """
    out: list[Execution] = []
    cap = ReconciliationCapability.NO_READBACK
    out.append(Execution(cap, True, "no-query"))
    out.append(Execution(cap, False, "no-query"))
    return out


CLASS_ENUMERATORS: dict[ReconciliationCapability, Callable[[], list[Execution]]] = {
    ReconciliationCapability.AUTHORITATIVE_READBACK: enumerate_authoritative,
    ReconciliationCapability.POSITIVE_ONLY_READBACK: enumerate_positive_only,
    ReconciliationCapability.NEGATIVE_ONLY_READBACK: enumerate_negative_only,
    ReconciliationCapability.NO_READBACK: enumerate_no_readback,
}


# ---------------------------------------------------------------------------
# Rules.  The REAL rule is the one aep_core exposes; WRONG rules are inlined
# so the gate has something to catch when we claim it can fail.
# ---------------------------------------------------------------------------
# The three outcomes the theorem cares about.  RETRY is non-terminal (the P3
# budget may still convert it) so it is grouped with AMBIGUOUS for the
# tightness check: neither counts as a CONFIRMED/REFUTED conclusion.
CONCLUDE_APPLIED = "CONFIRMED"
CONCLUDE_NOT_APPLIED = "REFUTED"
CONCLUDE_AMBIGUOUS = "AMBIGUOUS"


def _classify_outcome(outcome: ReconciliationOutcome) -> str:
    if outcome is ReconciliationOutcome.CONFIRMED:
        return CONCLUDE_APPLIED
    if outcome is ReconciliationOutcome.REFUTED:
        return CONCLUDE_NOT_APPLIED
    return CONCLUDE_AMBIGUOUS  # PERMANENTLY_AMBIGUOUS and RETRY both non-concluding


@dataclass(frozen=True)
class _Obs:
    """A trivial container with the attributes classify_aggregate expects."""
    aggregate_key: str
    value: str | None


def real_rule(execution: Execution) -> str:
    """AEP's actual rule, read from aep_core.core.connector_contract."""
    cap = execution.capability
    obs = execution.observation
    if cap is ReconciliationCapability.NO_READBACK:
        # The paper's rule: a NO_READBACK intent escalates at once, no query.
        return CONCLUDE_AMBIGUOUS
    if cap is ReconciliationCapability.NEGATIVE_ONLY_READBACK:
        a0, d, agg_key, a1 = obs
        if a1 is None:
            # An unusable observation: budgeted retry.  classify_aggregate
            # calls through to classify_readback(UNKNOWN).
            observation = None
        else:
            observation = _Obs(aggregate_key=agg_key, value=str(a1))
        decision = classify_aggregate(
            aggregate_key=AGG_KEY, a0=str(a0), d=str(d), observation=observation,
        )
        return _classify_outcome(decision.outcome)
    decision = classify_readback(cap, obs)
    return _classify_outcome(decision.outcome)


# ---------------------------------------------------------------------------
# The brute-force check itself.
# ---------------------------------------------------------------------------
@dataclass
class ClassReport:
    capability: ReconciliationCapability
    executions: int = 0
    distinct_observations: int = 0
    decidable: int = 0
    ambiguous: int = 0
    wrong_conclusion: list[str] = field(default_factory=list)
    wrong_ambiguity: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.wrong_conclusion and not self.wrong_ambiguity


def tightness_report(
    rule: Callable[[Execution], str] = real_rule,
    classes: Iterable[ReconciliationCapability] = CLASSES,
) -> dict[ReconciliationCapability, ClassReport]:
    """Run the check for every class and return per-class findings.

    An observation is in the decidable region iff exactly one ground truth
    (``applied``=True or ``applied``=False) can produce it.  The rule must
    conclude on every decidable observation, and must declare ambiguity on
    every ambiguous observation; a conclusion opposite to the unique ground
    truth is the worst case and is reported separately as a soundness bug.
    """
    reports: dict[ReconciliationCapability, ClassReport] = {}
    for cap in classes:
        report = ClassReport(capability=cap)
        executions = CLASS_ENUMERATORS[cap]()
        report.executions = len(executions)
        groups: dict[tuple[str, ...], set[bool]] = {}
        for exe in executions:
            groups.setdefault(_key(cap, exe.observation), set()).add(exe.applied)
        report.distinct_observations = len(groups)
        # Pick one execution per key to feed into the rule; the rule depends
        # only on the observation key, so any representative is equivalent.
        representatives: dict[tuple[str, ...], Execution] = {}
        for exe in executions:
            representatives.setdefault(_key(cap, exe.observation), exe)
        for key, truths in groups.items():
            exe = representatives[key]
            conclusion = rule(exe)
            label = ",".join(key)
            if len(truths) == 1:
                report.decidable += 1
                unique = next(iter(truths))
                want = CONCLUDE_APPLIED if unique else CONCLUDE_NOT_APPLIED
                # "wrong conclusion" means the rule output disagrees with the
                # one ground truth that the model lets reach this observation.
                # "wrong ambiguity" means the rule declared ambiguity on an
                # observation the theorem says is decidable.
                if conclusion not in (want, CONCLUDE_AMBIGUOUS):
                    report.wrong_conclusion.append(
                        f"{cap.value}[{label}]: rule said {conclusion}, "
                        f"only {want} is reachable"
                    )
                elif conclusion != want:
                    # Non-terminal RETRY is grouped with AMBIGUOUS above; the
                    # paper's bound (P3) may still convert RETRY to REFUTED,
                    # but the theorem is about what the rule asserts at the
                    # moment of decision, so under-concluding on a decidable
                    # observation is also a theorem violation.
                    report.wrong_ambiguity.append(
                        f"{cap.value}[{label}]: rule said {conclusion}, "
                        f"the observation is decidable ({want})"
                    )
            else:
                report.ambiguous += 1
                if conclusion != CONCLUDE_AMBIGUOUS:
                    report.wrong_conclusion.append(
                        f"{cap.value}[{label}]: rule said {conclusion}, "
                        f"the observation is ambiguous "
                        f"(both applied and not-applied reachable)"
                    )
        reports[cap] = report
    return reports


# ---------------------------------------------------------------------------
# Deliberately wrong rules.  Each must be caught by the same check that the
# real rule passes, which is how we show the gate can fail.
# ---------------------------------------------------------------------------
def wrong_positive_only_rule(execution: Execution) -> str:
    """POSITIVE_ONLY that concludes NOT_APPLIED on absence."""
    cap = execution.capability
    obs = execution.observation
    if cap is ReconciliationCapability.POSITIVE_ONLY_READBACK:
        if obs is ReadbackResult.APPLIED:
            return CONCLUDE_APPLIED
        # Wrongly concludes REFUTED on UNKNOWN (and NOT_APPLIED), i.e. treats
        # absence as a refutation.  The theorem forbids this for POSITIVE_ONLY.
        if obs in (ReadbackResult.UNKNOWN, ReadbackResult.NOT_APPLIED):
            return CONCLUDE_NOT_APPLIED
        return CONCLUDE_AMBIGUOUS
    return real_rule(execution)


def wrong_no_readback_rule(execution: Execution) -> str:
    """NO_READBACK that concludes CONFIRMED whenever queried."""
    if execution.capability is ReconciliationCapability.NO_READBACK:
        return CONCLUDE_APPLIED  # the theorem says this is always wrong
    return real_rule(execution)


def wrong_negative_only_rule(execution: Execution) -> str:
    """NEGATIVE_ONLY that refutes on ``a1 - a0 <= d`` (should be ``< d``)."""
    cap = execution.capability
    obs = execution.observation
    if cap is ReconciliationCapability.NEGATIVE_ONLY_READBACK:
        a0, d, agg_key, a1 = obs
        if a1 is None or agg_key != AGG_KEY:
            return CONCLUDE_AMBIGUOUS
        if a1 < a0:
            return CONCLUDE_AMBIGUOUS
        # The paper's rule REFUTES iff a1 - a0 < d.  This wrong rule uses <=,
        # which hits exactly a1 = a0 + d, an observation reachable from
        # applied=True (foreign_delta=0).  Prop 2 says this must stay ambiguous.
        if a1 - a0 <= d:
            return CONCLUDE_NOT_APPLIED
        return CONCLUDE_AMBIGUOUS
    return real_rule(execution)


def wrong_authoritative_rule(execution: Execution) -> str:
    """AUTHORITATIVE that concludes CONFIRMED on UNKNOWN."""
    cap = execution.capability
    obs = execution.observation
    if cap is ReconciliationCapability.AUTHORITATIVE_READBACK:
        if obs is ReadbackResult.APPLIED:
            return CONCLUDE_APPLIED
        if obs is ReadbackResult.NOT_APPLIED:
            return CONCLUDE_NOT_APPLIED
        if obs is ReadbackResult.UNKNOWN:
            return CONCLUDE_APPLIED  # wrong: UNKNOWN is ambiguous
        return CONCLUDE_AMBIGUOUS
    return real_rule(execution)


WRONG_RULES: tuple[tuple[str, Callable[[Execution], str]], ...] = (
    ("POSITIVE_ONLY refutes on absence", wrong_positive_only_rule),
    ("NO_READBACK concludes anything", wrong_no_readback_rule),
    ("NEGATIVE_ONLY refutes on <= d", wrong_negative_only_rule),
    ("AUTHORITATIVE confirms on UNKNOWN", wrong_authoritative_rule),
)


# ---------------------------------------------------------------------------
# Ordering of the classes by decidable region.
# ---------------------------------------------------------------------------
def ordering(reports: dict[ReconciliationCapability, ClassReport]) -> str:
    """A one-line description of the per-class decidable region sizes.

    The paper's ordering is ``NO_READBACK < {POSITIVE_ONLY, NEGATIVE_ONLY} <
    AUTHORITATIVE`` as a partial order (POSITIVE_ONLY and NEGATIVE_ONLY are
    incomparable: the first can conclude APPLIED only, the second
    NOT_APPLIED only).  This function returns the numeric decidable-observation
    counts in the fixed model; the partial-order claim is confirmed by the
    disjoint-conclusions audit below.
    """
    parts = []
    for cap in CLASSES:
        rep = reports[cap]
        parts.append(f"{cap.value}:decidable={rep.decidable}/{rep.distinct_observations}")
    return "; ".join(parts)


def audit_partial_order(
    reports: dict[ReconciliationCapability, ClassReport],
) -> list[str]:
    """Record the structural facts the paper's partial order rests on.

    Reported as informational lines; no failure here, since the theorem's
    partial-order claim is a consequence of what the per-class checks already
    established.  Writing them out keeps the gate's output self-documenting.
    """
    lines: list[str] = []
    auth = reports[ReconciliationCapability.AUTHORITATIVE_READBACK]
    pos = reports[ReconciliationCapability.POSITIVE_ONLY_READBACK]
    neg = reports[ReconciliationCapability.NEGATIVE_ONLY_READBACK]
    noq = reports[ReconciliationCapability.NO_READBACK]
    lines.append(
        f"NO_READBACK decidable region is empty ({noq.decidable}/"
        f"{noq.distinct_observations}): the paper's < bottom."
    )
    lines.append(
        f"AUTHORITATIVE decidable region covers "
        f"{auth.decidable}/{auth.distinct_observations} observations."
    )
    lines.append(
        "POSITIVE_ONLY and NEGATIVE_ONLY are incomparable: the first can "
        "conclude APPLIED but never NOT_APPLIED; the second NOT_APPLIED "
        "(under S0-S5) but never APPLIED.  Partial order at that level."
    )
    _ = pos  # Kept for symmetry; the claim is argued above, not counted.
    return lines


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def _print_report(reports: dict[ReconciliationCapability, ClassReport]) -> int:
    failures = 0
    for cap in CLASSES:
        report = reports[cap]
        status = "PASS" if report.ok else "FAIL"
        print(
            f"  {status}  {cap.value}: "
            f"{report.executions} execs, {report.distinct_observations} obs, "
            f"{report.decidable} decidable, {report.ambiguous} ambiguous"
        )
        for problem in report.wrong_conclusion:
            print(f"        wrong conclusion: {problem}")
        for problem in report.wrong_ambiguity:
            print(f"        wrong ambiguity: {problem}")
        if not report.ok:
            failures += 1
    return failures


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--self-test",
        action="store_true",
        help="also run the wrong rules; every one must FAIL the gate",
    )
    args = parser.parse_args(argv)
    print("capability-tightness check")
    print(f"  model: MAX_BASELINE={MAX_BASELINE}, MAX_FOREIGN={MAX_FOREIGN}, "
          f"STEP_SIZES={STEP_SIZES}")
    print(f"  classes ({len(CLASS_NAMES)}): {', '.join(CLASS_NAMES)}")
    print()
    print("real rule (aep_core.core.connector_contract):")
    reports = tightness_report()
    failures = _print_report(reports)
    print()
    print("ordering by decidable region: " + ordering(reports))
    for line in audit_partial_order(reports):
        print(f"  info: {line}")

    if args.self_test:
        print()
        print("self-test: deliberately wrong rules must all FAIL this gate")
        for label, wrong in WRONG_RULES:
            wrong_reports = tightness_report(rule=wrong)
            caught = any(not r.ok for r in wrong_reports.values())
            print(
                f"  {'PASS' if caught else 'FAIL'}  wrong rule caught "
                f"({'yes' if caught else 'no'}): {label}"
            )
            if not caught:
                failures += 1

    if failures:
        print()
        print(f"capability-tightness: {failures} failure(s)")
        return 1
    print()
    print("capability-tightness: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
