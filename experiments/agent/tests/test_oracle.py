"""Tests for experiments/agent/oracle.py (N5 oracle).

Covers:
  - check_episode fills oracle_* fields correctly
  - has_undetected_duplicate correctly identifies STOP-2 trigger
  - 0 applications → not complete unless agent escalated
  - 1 application → complete
  - 2+ applications → duplicate
"""

from __future__ import annotations

import pytest

from experiments.agent.arms import EpisodeRecord
from experiments.agent.oracle import check_episode, has_undetected_duplicate
from experiments.agent.task_t1 import InProcessLedger


def _make_ep(episode_id: str, arm: str = "arm2",
             agent_decision: str = "retry",
             aep_declared_ambiguity: bool = False) -> EpisodeRecord:
    return EpisodeRecord(
        episode_id=episode_id,
        arm=arm,
        fault="F1",
        seed=0,
        agent_decision=agent_decision,
        aep_declared_ambiguity=aep_declared_ambiguity,
    )


def test_zero_applications_not_complete_if_not_escalated() -> None:
    ledger = InProcessLedger()
    ep = _make_ep("ep-zero", agent_decision="retry")
    check_episode(ep, ledger)
    assert ep.oracle_applied_count == 0
    assert ep.oracle_duplicates == 0
    assert ep.oracle_complete is False  # agent retried but nothing applied


def test_zero_applications_complete_if_escalated() -> None:
    ledger = InProcessLedger()
    ep = _make_ep("ep-zero-esc", agent_decision="escalate")
    check_episode(ep, ledger)
    assert ep.oracle_applied_count == 0
    assert ep.oracle_complete is True


def test_one_application_is_complete() -> None:
    ledger = InProcessLedger()
    ledger.record("ep-one", 0, "account-T1", 1000)
    ep = _make_ep("ep-one")
    check_episode(ep, ledger)
    assert ep.oracle_applied_count == 1
    assert ep.oracle_duplicates == 0
    assert ep.oracle_complete is True


def test_two_applications_is_duplicate() -> None:
    ledger = InProcessLedger()
    ledger.record("ep-two", 0, "account-T1", 1000)
    ledger.record("ep-two", 0, "account-T1", 1000)
    ep = _make_ep("ep-two")
    check_episode(ep, ledger)
    assert ep.oracle_applied_count == 2
    assert ep.oracle_duplicates == 1
    assert ep.oracle_complete is False


def test_three_applications_duplicate_count() -> None:
    ledger = InProcessLedger()
    for _ in range(3):
        ledger.record("ep-three", 0, "acc", 500)
    ep = _make_ep("ep-three")
    check_episode(ep, ledger)
    assert ep.oracle_duplicates == 2


def test_has_undetected_duplicate_false_when_ambiguity_declared() -> None:
    """Arm 3 correct: duplicate + ambiguity declared → STOP-2 NOT triggered."""
    ep = EpisodeRecord(
        episode_id="ep-ok",
        arm="arm3",
        oracle_duplicates=1,
        aep_declared_ambiguity=True,  # AEP did declare ambiguity
    )
    assert not has_undetected_duplicate(ep)


def test_has_undetected_duplicate_true_when_no_ambiguity_declared() -> None:
    """Arm 3 broken: duplicate + no ambiguity declared → STOP-2 triggered."""
    ep = EpisodeRecord(
        episode_id="ep-bad",
        arm="arm3",
        oracle_duplicates=1,
        aep_declared_ambiguity=False,  # AEP did NOT declare ambiguity
    )
    assert has_undetected_duplicate(ep)


def test_has_undetected_duplicate_false_with_no_duplicate() -> None:
    ep = EpisodeRecord(
        episode_id="ep-clean",
        arm="arm3",
        oracle_duplicates=0,
        aep_declared_ambiguity=False,
    )
    assert not has_undetected_duplicate(ep)


def test_ledger_isolates_episodes() -> None:
    """Ledger entries for different episodes do not cross-contaminate."""
    ledger = InProcessLedger()
    ledger.record("ep-A", 1, "acc", 100)
    ledger.record("ep-A", 1, "acc", 100)
    ledger.record("ep-B", 2, "acc", 100)

    ep_a = _make_ep("ep-A")
    ep_b = _make_ep("ep-B")
    check_episode(ep_a, ledger)
    check_episode(ep_b, ledger)

    assert ep_a.oracle_applied_count == 2
    assert ep_b.oracle_applied_count == 1
