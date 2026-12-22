"""Tests for ``scripts/check_capability_tightness.py``.

Phase 89 (ICML-theorem).  The script enumerates a finite model of executions
per capability class, groups them by observation, and checks that AEP's real
classification rule concludes outside the brute-forced ambiguous region and
declares ambiguity inside it.  These tests pin:

* every class's enumeration generates at least one execution of each ground
  truth the class allows and at least one observation reachable from both
  (the ambiguous region must not be empty for any class the paper names);
* the real rule is accepted by the gate (what the build runs);
* every deliberately WRONG rule is caught, which is how we know the gate can
  fail (docs/26 section 3);
* the gate's class list is exactly the one ``aep_core`` exports (that list
  is what the paper's theorem speaks about, and the consistency gate reads
  it from here).
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from aep_core.core.connector_contract import (  # noqa: E402
    ReconciliationCapability,
)

from scripts.check_capability_tightness import (  # noqa: E402
    CLASSES,
    CLASS_NAMES,
    CONCLUDE_AMBIGUOUS,
    CONCLUDE_APPLIED,
    CONCLUDE_NOT_APPLIED,
    WRONG_RULES,
    ordering,
    real_rule,
    tightness_report,
)


# ---------------------------------------------------------------------------
# Shape tests: the gate speaks about the same classes the runtime does.
# ---------------------------------------------------------------------------


def test_class_list_matches_runtime():
    """The gate's classes are exactly the ReconciliationCapability enum."""
    runtime = tuple(sorted(c.value for c in ReconciliationCapability))
    assert CLASS_NAMES == runtime, (
        "The theorem speaks about every class the runtime declares; if a new "
        "class is added to the enum the check_capability_tightness script "
        "must enumerate it too."
    )
    # And the fixed display order must stay stable so the paper's claim list
    # does not shuffle on an enum change.
    assert set(CLASSES) == set(ReconciliationCapability)


# ---------------------------------------------------------------------------
# Per-class model sanity.
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("cap", CLASSES)
def test_every_class_has_at_least_one_ambiguous_observation(cap):
    """Each class has observations where both ground truths are reachable.

    If a class's ambiguous region were empty, the maximality part of the
    theorem would be vacuously true and the gate would never catch a wrong
    rule that over-concludes on that class.  The paper does not claim any
    class is fully decidable, so the model must not accidentally imply that.
    """
    reports = tightness_report()
    assert reports[cap].ambiguous > 0, (
        f"{cap.value} has no ambiguous observation in the brute-forced model; "
        "the theorem's maximality claim for this class would be vacuous."
    )


@pytest.mark.parametrize("cap", CLASSES)
def test_real_rule_passes_for_every_class(cap):
    """AEP's real classification rule passes the tightness check per class."""
    reports = tightness_report()
    rep = reports[cap]
    assert rep.ok, (
        f"The real rule failed the tightness check for {cap.value}: "
        f"wrong_conclusion={rep.wrong_conclusion!r}, "
        f"wrong_ambiguity={rep.wrong_ambiguity!r}"
    )


def test_no_readback_decidable_region_is_empty():
    """The paper's ordering puts NO_READBACK at the bottom (empty region)."""
    reports = tightness_report()
    rep = reports[ReconciliationCapability.NO_READBACK]
    assert rep.decidable == 0
    assert rep.ambiguous == 1


def test_authoritative_has_both_confirm_and_refute_observations():
    """AUTHORITATIVE can conclude APPLIED and NOT_APPLIED on different obs."""
    reports = tightness_report()
    rep = reports[ReconciliationCapability.AUTHORITATIVE_READBACK]
    assert rep.decidable >= 2


# ---------------------------------------------------------------------------
# Wrong-rule tests: the gate must FAIL each one.
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("label,wrong_rule", list(WRONG_RULES))
def test_wrong_rule_is_caught(label, wrong_rule):
    """Each deliberately wrong rule must trigger at least one class failure."""
    reports = tightness_report(rule=wrong_rule)
    caught = any(not r.ok for r in reports.values())
    assert caught, f"the gate did not catch the wrong rule: {label!r}"


# ---------------------------------------------------------------------------
# A real end-to-end test of the CLI entry point.
# ---------------------------------------------------------------------------


def test_cli_passes_on_real_rule():
    """``python scripts/check_capability_tightness.py`` exits 0."""
    completed = subprocess.run(
        [sys.executable, "scripts/check_capability_tightness.py", "--self-test"],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        check=False,
    )
    assert completed.returncode == 0, (
        f"stdout:\n{completed.stdout}\nstderr:\n{completed.stderr}"
    )
    # The capability class list of the theorem must appear in the output.
    assert "classes (4)" in completed.stdout
    for name in CLASS_NAMES:
        assert name in completed.stdout
    # And the ordering line.
    assert "ordering by decidable region" in completed.stdout


# ---------------------------------------------------------------------------
# Ordering / partial-order audit.
# ---------------------------------------------------------------------------


def test_ordering_string_names_every_class_and_is_deterministic():
    reports = tightness_report()
    line = ordering(reports)
    for cap in CLASSES:
        assert cap.value in line
    # Called twice on the same report must yield the same string.
    assert ordering(reports) == line


# ---------------------------------------------------------------------------
# Low-level: outcome labels line up with the paper's three-way vocabulary.
# ---------------------------------------------------------------------------


def test_conclude_labels_are_disjoint():
    assert len({CONCLUDE_APPLIED, CONCLUDE_NOT_APPLIED, CONCLUDE_AMBIGUOUS}) == 3


def test_real_rule_never_crashes_on_the_enumerated_executions():
    """A smoke test: the real rule produces one of the three labels."""
    from scripts.check_capability_tightness import CLASS_ENUMERATORS

    for cap in CLASSES:
        for exe in CLASS_ENUMERATORS[cap]():
            label = real_rule(exe)
            assert label in {CONCLUDE_APPLIED, CONCLUDE_NOT_APPLIED, CONCLUDE_AMBIGUOUS}
