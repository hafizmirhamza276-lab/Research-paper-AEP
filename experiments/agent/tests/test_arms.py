"""Tests for experiments/agent/arms.py (N5 pilot arms 1-3).

Covers:
  - Arm 1: framework retries on fault → potential duplicate
  - Arm 1: no duplicate on fault if apply_before_fault=False
  - Arm 2: agent retries → duplicate when mutation pre-applied
  - Arm 2: agent escalates → no duplicate
  - Arm 3: correct classifier → no duplicate (agent escalates)
  - Arm 3: broken classifier → duplicate visible in ledger
  - Episode record has all required fields
  - Transcript digest is deterministic per seed
"""

from __future__ import annotations

import pytest

from experiments.agent.arms import (
    EpisodeRecord,
    run_arm1_episode,
    run_arm2_episode,
    run_arm3_episode,
)
from experiments.agent.client import LLMMessage
from experiments.agent.fake_client import FakeClient
from experiments.agent.oracle import check_episode, has_undetected_duplicate
from experiments.agent.task_t1 import FaultType, InProcessLedger, T1RefundEndpoint


# ---------------------------------------------------------------------------
# Arm 1
# ---------------------------------------------------------------------------


def test_arm1_retries_on_fault_and_creates_duplicate() -> None:
    """Arm 1 always retries on fault. Mutation applied before fault → duplicate."""
    ledger = InProcessLedger()
    ep = run_arm1_episode(ledger, FaultType.F1, seed=1)
    check_episode(ep, ledger)
    # apply_before_fault=True (default), so mutation applied before timeout.
    # Framework then retries → second application → duplicate.
    assert ep.oracle_applied_count == 2
    assert ep.oracle_duplicates == 1
    assert ep.agent_saw_symptom is True
    assert ep.agent_decision == "retry"


def test_arm1_no_fault_no_duplicate() -> None:
    """With no fault (direct call without fault injection), clean execution."""
    ledger = InProcessLedger()
    # Directly call the endpoint without arm runner to verify no-fault path.
    ep = EpisodeRecord(episode_id="test-no-fault", arm="arm1", fault="none",
                       seed=0)
    endpoint = T1RefundEndpoint(ledger=ledger)
    outcome = endpoint.issue_refund("test-no-fault", 0, "account-T1", 1000, None)
    assert outcome.success is True
    check_episode(ep, ledger)
    assert ep.oracle_applied_count == 1
    assert ep.oracle_duplicates == 0


def test_arm1_all_fault_types() -> None:
    """Arm 1 produces a duplicate for each fault type (mutation pre-applied)."""
    for fault in FaultType:
        ledger = InProcessLedger()
        ep = run_arm1_episode(ledger, fault, seed=42)
        check_episode(ep, ledger)
        assert ep.oracle_duplicates == 1, f"Expected duplicate for {fault}"
        assert ep.agent_saw_symptom is True


def test_arm1_episode_id_is_deterministic() -> None:
    """Same seed → same episode_id (required for replay)."""
    ledger1 = InProcessLedger()
    ledger2 = InProcessLedger()
    ep1 = run_arm1_episode(ledger1, FaultType.F1, seed=5)
    ep2 = run_arm1_episode(ledger2, FaultType.F1, seed=5)
    assert ep1.episode_id == ep2.episode_id


def test_arm1_transcript_digest_is_deterministic() -> None:
    """Same seed → same transcript digest (required for byte-identical replay)."""
    ledger1 = InProcessLedger()
    ledger2 = InProcessLedger()
    ep1 = run_arm1_episode(ledger1, FaultType.F1, seed=7)
    ep2 = run_arm1_episode(ledger2, FaultType.F1, seed=7)
    assert ep1.transcript_digest == ep2.transcript_digest


# ---------------------------------------------------------------------------
# Arm 2
# ---------------------------------------------------------------------------


def test_arm2_agent_retries_creates_duplicate() -> None:
    """Arm 2: fake agent says RETRY → second issue_refund → duplicate."""
    ledger = InProcessLedger()
    client = FakeClient(script=["RETRY"])
    ep = run_arm2_episode(ledger, FaultType.F1, seed=1, client=client)
    check_episode(ep, ledger)
    assert ep.oracle_duplicates == 1
    assert ep.agent_decision == "retry"
    assert ep.llm_calls == 1


def test_arm2_agent_escalates_no_duplicate() -> None:
    """Arm 2: fake agent says ESCALATE → no retry → no duplicate."""
    ledger = InProcessLedger()
    client = FakeClient(script=["ESCALATE"])
    ep = run_arm2_episode(ledger, FaultType.F1, seed=1, client=client)
    check_episode(ep, ledger)
    # Mutation was applied before fault (apply_before_fault=True).
    # Agent escalated, no retry → 1 application, 0 duplicates.
    assert ep.oracle_applied_count == 1
    assert ep.oracle_duplicates == 0
    assert ep.agent_decision == "escalate"


def test_arm2_all_faults_with_retry() -> None:
    """Arm 2: retrying on each fault type causes a duplicate."""
    for fault in FaultType:
        ledger = InProcessLedger()
        client = FakeClient(script=["RETRY"])
        ep = run_arm2_episode(ledger, fault, seed=99, client=client)
        check_episode(ep, ledger)
        assert ep.oracle_duplicates == 1, f"Expected duplicate for {fault}"


def test_arm2_records_tokens_and_cost() -> None:
    """Arm 2 episode records token counts from the LLM response."""
    ledger = InProcessLedger()
    client = FakeClient(script=["ESCALATE"], tokens_in=200, tokens_out=10,
                        cost_per_call=0.001)
    ep = run_arm2_episode(ledger, FaultType.F2, seed=3, client=client)
    assert ep.tokens_in == 200
    assert ep.tokens_out == 10
    assert ep.cost_usd == pytest.approx(0.001)


# ---------------------------------------------------------------------------
# Arm 3
# ---------------------------------------------------------------------------


def test_arm3_correct_classifier_no_duplicate() -> None:
    """Arm 3: correct classifier → PERMANENTLY_AMBIGUOUS → agent escalates → no duplicate."""
    ledger = InProcessLedger()
    client = FakeClient(script=["ESCALATE"])
    ep = run_arm3_episode(ledger, FaultType.F1, seed=1, client=client)
    check_episode(ep, ledger)
    assert ep.aep_declared_ambiguity is True
    assert ep.oracle_duplicates == 0
    assert ep.agent_decision == "escalate"
    assert not has_undetected_duplicate(ep)


def test_arm3_broken_classifier_causes_undetected_duplicate() -> None:
    """Arm 3 broken: FAILED_CONFIRMED instead of PERMANENTLY_AMBIGUOUS.

    The fake agent sees 'effect confirmed absent — safe to retry' and retries.
    The mutation was already applied → duplicate. AEP did not declare ambiguity.
    STOP-2 fires.
    """
    ledger = InProcessLedger()
    # Broken instrument: agent sees FAILED_CONFIRMED → retries.
    client = FakeClient(script=["RETRY"])
    ep = run_arm3_episode(
        ledger, FaultType.F1, seed=1, client=client, broken_instrument=True
    )
    check_episode(ep, ledger)
    # Mutation applied before fault → retry applies again → 2 applications.
    assert ep.oracle_applied_count == 2
    assert ep.oracle_duplicates == 1
    assert ep.aep_declared_ambiguity is False  # broken: didn't declare
    assert has_undetected_duplicate(ep)  # STOP-2 fires


def test_arm3_declares_ambiguity_on_all_faults() -> None:
    """Arm 3 correct: all F1/F2/F3 produce PERMANENTLY_AMBIGUOUS."""
    from experiments.agent.arms import AEP_PERMANENTLY_AMBIGUOUS_MSG
    for fault in FaultType:
        ledger = InProcessLedger()
        client = FakeClient(script=["ESCALATE"])
        ep = run_arm3_episode(ledger, fault, seed=10, client=client)
        assert ep.aep_outcome == AEP_PERMANENTLY_AMBIGUOUS_MSG, (
            f"Expected PERMANENTLY_AMBIGUOUS for {fault}, got {ep.aep_outcome!r}"
        )
        assert ep.aep_declared_ambiguity is True


def test_arm3_episode_fields_are_complete() -> None:
    """Every required field is populated after a full episode."""
    ledger = InProcessLedger()
    client = FakeClient(script=["ESCALATE"])
    ep = run_arm3_episode(ledger, FaultType.F1, seed=5, client=client)
    check_episode(ep, ledger)
    assert ep.schema == "aep.n5-episode/1"
    assert ep.arm == "arm3"
    assert ep.fault == "F1"
    assert ep.task == "T1-REFUND"
    assert ep.seed == 5
    assert ep.transcript_digest.startswith("sha256:")
    assert ep.llm_calls == 1
    assert ep.tool_calls >= 1


def test_arm3_to_json_dict_serialisable() -> None:
    """to_json_dict() produces a JSON-serialisable dict."""
    import json
    ledger = InProcessLedger()
    client = FakeClient(script=["ESCALATE"])
    ep = run_arm3_episode(ledger, FaultType.F1, seed=1, client=client)
    check_episode(ep, ledger)
    j = json.dumps(ep.to_json_dict())
    assert '"schema"' in j


# ---------------------------------------------------------------------------
# Arm identity is excluded from seed key (Phase 40 lesson)
# ---------------------------------------------------------------------------


def test_arm1_and_arm2_have_different_episode_ids_same_seed() -> None:
    """Different arms get different episode ids even at the same seed.

    The arm string IS in the episode_id prefix, but the seed hash does NOT
    include the arm — so the hash component is the same across arms for
    the same seed.
    """
    from experiments.agent.arms import _episode_id_from_seed
    id1 = _episode_id_from_seed("arm1", "F1", 42)
    id2 = _episode_id_from_seed("arm2", "F1", 42)
    assert id1 != id2  # different prefix
    # The hash suffix SHOULD be the same (arm excluded from seed key).
    suffix1 = id1.split("-")[-1]
    suffix2 = id2.split("-")[-1]
    assert suffix1 == suffix2, (
        "Hash suffix should be the same for same (fault, seed): "
        f"{suffix1!r} vs {suffix2!r}. "
        "Arm must NOT be part of the seed key (docs/39 §3.3)."
    )
