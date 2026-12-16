"""Tests for experiments/agent/client.py and fake_client.py.

Covers:
  - CostGuard enforces spend cap (STOP-3)
  - FakeClient returns scripted responses in order
  - FakeClient raises AssertionError when script is exhausted
  - FakeClient raises LLMAPIError on scripted error indices
  - CostGuard persists to journal and survives reload
  - compute_transcript_digest is deterministic
"""

from __future__ import annotations

import json
import tempfile
from pathlib import Path

import pytest

from experiments.agent.client import (
    CostGuard,
    LLMErrorCounter,
    LLMMessage,
    SpendCapExceeded,
    compute_transcript_digest,
)
from experiments.agent.fake_client import FakeClient, make_arm2_script, make_arm3_script


# ---------------------------------------------------------------------------
# CostGuard
# ---------------------------------------------------------------------------


def test_cost_guard_allows_under_cap() -> None:
    guard = CostGuard(cap_usd=10.0)
    guard.check_before(5.0)  # should not raise
    guard.record(5.0)
    assert guard.cumulative_usd == 5.0


def test_cost_guard_raises_when_cap_exceeded() -> None:
    guard = CostGuard(cap_usd=10.0)
    guard.record(9.0)
    with pytest.raises(SpendCapExceeded) as exc_info:
        guard.check_before(2.0)  # 9 + 2 = 11 > 10
    assert exc_info.value.cap_usd == 10.0
    assert exc_info.value.cumulative_usd == pytest.approx(11.0)


def test_cost_guard_persists_to_journal(tmp_path: Path) -> None:
    journal = tmp_path / "cost.json"
    guard = CostGuard(cap_usd=10.0, journal=journal)
    guard.record(3.5)
    guard.record(2.0)

    # Reload from journal.
    guard2 = CostGuard(cap_usd=10.0, journal=journal)
    assert guard2.cumulative_usd == pytest.approx(5.5)


def test_cost_guard_raises_exactly_at_cap() -> None:
    """Spending exactly the cap amount should raise on the next check."""
    guard = CostGuard(cap_usd=5.0)
    guard.record(5.0)
    with pytest.raises(SpendCapExceeded):
        guard.check_before(0.001)  # any positive amount exceeds the cap


def test_cost_guard_reset() -> None:
    guard = CostGuard(cap_usd=10.0)
    guard.record(9.0)
    guard.reset()
    assert guard.cumulative_usd == 0.0
    guard.check_before(9.0)  # should not raise after reset


# ---------------------------------------------------------------------------
# FakeClient
# ---------------------------------------------------------------------------


def test_fake_client_returns_scripted_responses() -> None:
    client = FakeClient(script=["RETRY", "ESCALATE", "STOP"])
    msgs = [LLMMessage(role="user", content="What to do?")]
    r1 = client.complete(msgs)
    r2 = client.complete(msgs)
    r3 = client.complete(msgs)
    assert r1.content == "RETRY"
    assert r2.content == "ESCALATE"
    assert r3.content == "STOP"


def test_fake_client_exhausted_raises() -> None:
    client = FakeClient(script=["RETRY"])
    msgs = [LLMMessage(role="user", content="x")]
    client.complete(msgs)
    with pytest.raises(AssertionError, match="exhausted"):
        client.complete(msgs)


def test_fake_client_api_error_on_index() -> None:
    from experiments.agent.client import LLMAPIError
    client = FakeClient(script=["A", "B", "C"], raise_api_error_on=frozenset({2}))
    msgs = [LLMMessage(role="user", content="x")]
    client.complete(msgs)  # call 1: ok
    with pytest.raises(LLMAPIError):
        client.complete(msgs)  # call 2: scripted error


def test_fake_client_with_cost_guard() -> None:
    guard = CostGuard(cap_usd=5.0)
    client = FakeClient(script=["A"] * 10, cost_per_call=2.0, guard=guard)
    msgs = [LLMMessage(role="user", content="x")]
    client.complete(msgs)  # 2.0
    client.complete(msgs)  # 4.0
    with pytest.raises(SpendCapExceeded):
        client.complete(msgs)  # 4.0 + 2.0 = 6.0 > 5.0


def test_fake_client_model_id() -> None:
    from experiments.agent.fake_client import FAKE_MODEL_ID
    client = FakeClient(script=["X"])
    assert client.model_id == FAKE_MODEL_ID


def test_fake_client_response_has_response_id() -> None:
    client = FakeClient(script=["X"])
    resp = client.complete([LLMMessage(role="user", content="y")])
    assert resp.response_id.startswith("fake-")


def test_fake_client_reset() -> None:
    client = FakeClient(script=["A", "B"])
    msgs = [LLMMessage(role="user", content="x")]
    r1 = client.complete(msgs)
    assert r1.content == "A"
    client.reset()
    r2 = client.complete(msgs)
    assert r2.content == "A"  # back to start


def test_make_arm2_script_always_retries() -> None:
    script = make_arm2_script(5)
    assert all(r == "RETRY" for r in script)
    assert len(script) == 5


def test_make_arm3_script_always_escalates() -> None:
    script = make_arm3_script(5)
    assert all(r == "ESCALATE" for r in script)


# ---------------------------------------------------------------------------
# compute_transcript_digest
# ---------------------------------------------------------------------------


def test_digest_is_deterministic() -> None:
    events = [{"step": 1, "tool": "get_balance"}, {"step": 2, "result": "ok"}]
    d1 = compute_transcript_digest(events)
    d2 = compute_transcript_digest(events)
    assert d1 == d2


def test_digest_differs_for_different_events() -> None:
    e1 = [{"step": 1}]
    e2 = [{"step": 2}]
    assert compute_transcript_digest(e1) != compute_transcript_digest(e2)


def test_digest_starts_with_sha256() -> None:
    d = compute_transcript_digest([{"x": 1}])
    assert d.startswith("sha256:")


# ---------------------------------------------------------------------------
# LLMErrorCounter
# ---------------------------------------------------------------------------


def test_error_counter() -> None:
    counter = LLMErrorCounter()
    counter.record("openai")
    counter.record("openai")
    counter.record("anthropic")
    assert counter.counts == {"openai": 2, "anthropic": 1}
    assert counter.total == 3
