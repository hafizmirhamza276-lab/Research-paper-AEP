"""Tests for ``scripts/check_capability_tightness.py``.

The script compares AEP's production recovery rule with the per-class model of
the paper's Proposition 3. These tests pin that the model holds reachable
observations only, that the rest is checked for escalation and nothing more,
that NO-READBACK goes through the production recovery method, that each wrong
rule is caught, and that the script does not call itself evidence for the
proposition.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from aep_core.core import intent_recovery  # noqa: E402
from aep_core.core.connector_contract import (  # noqa: E402
    PERMITTED_READBACK_RESULTS,
    ConnectorContractError,
    ReadbackResult,
    ReconciliationCapability,
    classify_readback,
)
from aep_core.core.intents import (  # noqa: E402
    UNRESOLVED_INTENT_STATUSES,
    IntentStatus,
)
from scripts import check_capability_tightness as check  # noqa: E402

CAP = ReconciliationCapability


def test_class_list_matches_runtime():
    assert check.CLASS_NAMES == tuple(sorted(c.value for c in CAP))
    assert set(check.CLASSES) == set(CAP)


@pytest.mark.parametrize("cap", check.CLASSES)
def test_real_rule_passes_for_every_class(cap):
    report = check.tightness_report()[cap]
    assert report.ok, report.problems


@pytest.mark.parametrize("cap", check.CLASSES)
def test_every_class_has_an_ambiguous_observation(cap):
    """Otherwise the maximality half would be checked on nothing."""
    assert check.tightness_report()[cap].ambiguous > 0


def test_the_model_holds_reachable_observations_only():
    """No execution stands for a broken contract or a broken assumption."""
    for cap in (CAP.AUTHORITATIVE_READBACK, CAP.POSITIVE_ONLY_READBACK):
        seen = {e.observation for e in check.CLASS_ENUMERATORS[cap]()}
        assert seen <= PERMITTED_READBACK_RESULTS[cap]
        assert ReadbackResult.CONFLICT not in seen
    for execution in check.enumerate_negative_only():
        a0, _, key, a1 = execution.observation
        assert key == check.AGG_KEY
        assert a1 is None or a1 >= a0


def test_the_cases_outside_the_model_are_the_ones_the_paper_lists():
    listed = {(cap, str(obs)) for _, cap, obs in check.ESCALATION_CASES}
    for cap, obs in (
        (CAP.AUTHORITATIVE_READBACK, ReadbackResult.CONFLICT),
        (CAP.POSITIVE_ONLY_READBACK, ReadbackResult.CONFLICT),
        (CAP.POSITIVE_ONLY_READBACK, ReadbackResult.NOT_APPLIED),
        (CAP.NEGATIVE_ONLY_READBACK, ReadbackResult.APPLIED),
        (CAP.NEGATIVE_ONLY_READBACK, check.MISSING_BASELINE),
    ):
        assert (cap, str(obs)) in listed
    reads = [obs for _, _, obs in check.ESCALATION_CASES if type(obs) is tuple]
    assert any(key != check.AGG_KEY for _, _, key, _ in reads)
    assert any(a1 < a0 for a0, _, _, a1 in reads)
    # None of them is also a reachable observation of the model.
    for _, cap, obs in check.ESCALATION_CASES:
        assert obs not in [
            e.observation for e in check.CLASS_ENUMERATORS[cap]()]


def test_verdict_sets_are_the_paper_ordering():
    v = check.VERDICT_SETS
    reached = {c: r.verdicts for c, r in check.tightness_report().items()}
    assert reached == {c: set(s) for c, s in v.items()}
    positive, negative = v[CAP.POSITIVE_ONLY_READBACK], v[
        CAP.NEGATIVE_ONLY_READBACK]
    assert v[CAP.NO_READBACK] < positive < v[CAP.AUTHORITATIVE_READBACK]
    assert v[CAP.NO_READBACK] < negative < v[CAP.AUTHORITATIVE_READBACK]
    assert not positive <= negative and not negative <= positive


@pytest.mark.parametrize("label,wrong_rule", check.WRONG_RULES)
def test_wrong_rule_is_caught(label, wrong_rule):
    reports = check.tightness_report(rule=wrong_rule)
    assert any(not r.ok for r in reports.values()), label


# ------------------------------------------- NO-READBACK, production path


def test_the_classification_function_raises_for_no_readback():
    """The reason the paper gives for running the recovery method instead."""
    for result in ReadbackResult:
        with pytest.raises(ConnectorContractError):
            classify_readback(CAP.NO_READBACK, result)


@pytest.mark.parametrize("status", sorted(UNRESOLVED_INTENT_STATUSES))
def test_no_readback_escalates_without_a_query(status):
    assert check.run_recovery(CAP.NO_READBACK, status) \
        == check.CONCLUDE_AMBIGUOUS


def test_the_stand_in_reports_a_query():
    """A queried class is seen as queried, so the check above can fail."""
    assert check.run_recovery(
        CAP.POSITIVE_ONLY_READBACK, IntentStatus.FIRED_UNCONFIRMED
    ) == check.QUERIED


def test_a_changed_production_path_is_caught(monkeypatch):
    """Drop the NO-READBACK branch from the service: the check must fail."""

    def as_positive_only(connector):
        declared = connector.reconciliation_capability
        return (CAP.POSITIVE_ONLY_READBACK
                if declared is CAP.NO_READBACK else declared)

    monkeypatch.setattr(
        intent_recovery, "declared_capability", as_positive_only)
    assert not check.tightness_report()[CAP.NO_READBACK].ok


# ------------------------------------------------------- what it claims


def test_the_docstring_says_what_is_run_and_what_is_not_shown():
    text = " ".join(check.__doc__.split())
    assert "no independent evidence for the proposition" in text
    assert "``classify_readback`` RAISES for this class" in text
    assert "recover_intent" in text
    assert "never a copy" not in text and "theorem" not in text


def test_cli_passes_and_names_every_class():
    done = subprocess.run(
        [sys.executable, "scripts/check_capability_tightness.py",
         "--self-test"],
        cwd=ROOT, capture_output=True, text=True, check=False)
    assert done.returncode == 0, done.stdout + done.stderr
    assert "classes (4)" in done.stdout
    for name in check.CLASS_NAMES:
        assert name in done.stdout
    assert "not evidence for the proposition" in done.stdout
