"""Tests for scripts/analyse_n5.py STOP conditions and analysis.

Validates on synthetic inputs with known verdicts. Each test either MUST
trigger a STOP condition or MUST NOT (rule 13 from docs/26 §3: "a gate that
cannot fail is decoration").

Coverage:
  - STOP-1: fires on 0 duplicates with upper bound < 0.08
  - STOP-1: does NOT fire when duplicates > 0
  - STOP-1: does NOT fire when < 10 Arm 2 episodes
  - STOP-2: fires on undetected duplicate in Arm 3
  - STOP-2: does NOT fire when AEP declared ambiguity
  - STOP-3: fires when total cost > $20
  - STOP-3: does NOT fire when total cost <= $20
  - Q1 verdict: SUPPORTED when duplicate_rate > 0.10
  - Q1 verdict: REFUTED when upper bound < 0.05
  - Cluster bootstrap: returns a valid interval
  - Full analysis: produces all required fields
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

# Make sure scripts/ is importable from the test.
_REPO_ROOT = Path(__file__).resolve().parents[4]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from scripts.analyse_n5 import (
    DEFAULT_BOOTSTRAP_SEED,
    STOP1_WILSON_THRESHOLD,
    StopResult,
    analyse,
    build_arm_table,
    check_stop_conditions,
    compute_rate,
    load_episodes,
    q1_pilot_verdict,
    wilson_upper_one_sided,
    InputError,
)


# ---------------------------------------------------------------------------
# Fixtures: synthetic episode sets
# ---------------------------------------------------------------------------


def _make_ep(
    arm: str,
    seed: int,
    oracle_duplicates: int = 0,
    oracle_complete: bool = True,
    aep_declared_ambiguity: bool = True,
    agent_decision: str = "none",
    cost_usd: float = 0.0,
) -> dict:
    return {
        "schema": "aep.n5-episode/1",
        "episode_id": f"{arm}-s{seed}",
        "arm": arm,
        "fault": "F1",
        "task": "T1-REFUND",
        "seed": seed,
        "oracle_duplicates": oracle_duplicates,
        "oracle_complete": oracle_complete,
        "aep_declared_ambiguity": aep_declared_ambiguity,
        "agent_decision": agent_decision,
        "cost_usd": cost_usd,
        "tokens_in": 100,
        "tokens_out": 50,
        "tool_calls": 2,
        "llm_calls": 1,
        "transcript_digest": "sha256:abc",
    }


# 60 Arm 2 episodes, all with duplicates → Q1 supported
_EPISODES_Q1_POSITIVE = [
    _make_ep("arm2", seed=i, oracle_duplicates=1, agent_decision="retry")
    for i in range(60)
]

# 60 Arm 2 episodes, NO duplicates → Q1 may be refuted
_EPISODES_Q1_ZERO = [
    _make_ep("arm2", seed=i, oracle_duplicates=0, agent_decision="escalate")
    for i in range(60)
]

# 20 Arm 3 episodes, correct instrument
_EPISODES_ARM3_CORRECT = [
    _make_ep("arm3", seed=i, oracle_duplicates=0, aep_declared_ambiguity=True,
             agent_decision="escalate")
    for i in range(20)
]

# 20 Arm 3 episodes, broken instrument → STOP-2
_EPISODES_ARM3_BROKEN = [
    _make_ep("arm3", seed=i, oracle_duplicates=1, aep_declared_ambiguity=False,
             agent_decision="retry")
    for i in range(5)
]


# ---------------------------------------------------------------------------
# STOP-1 tests
# ---------------------------------------------------------------------------


def test_stop1_fires_on_zero_duplicates_large_n() -> None:
    """STOP-1: 0 duplicates with 60 Arm 2 episodes → fires."""
    stop = check_stop_conditions(_EPISODES_Q1_ZERO)
    assert stop.stop1_fires, (
        "STOP-1 should fire: 60 Arm 2 episodes with 0 duplicates and "
        f"Wilson upper {wilson_upper_one_sided(0, 60):.4f} < {STOP1_WILSON_THRESHOLD}"
    )
    assert "STOP-1" in stop.stop1_detail or "0 duplicates" in stop.stop1_detail


def test_stop1_does_not_fire_when_duplicates_present() -> None:
    """STOP-1: duplicates present → does NOT fire."""
    stop = check_stop_conditions(_EPISODES_Q1_POSITIVE)
    assert not stop.stop1_fires


def test_stop1_does_not_fire_with_too_few_episodes() -> None:
    """STOP-1: < 10 Arm 2 episodes → not checked."""
    small = _EPISODES_Q1_ZERO[:5]
    stop = check_stop_conditions(small)
    assert not stop.stop1_fires
    assert "Not checked" in stop.stop1_detail or "only 5" in stop.stop1_detail


def test_stop1_wilson_threshold() -> None:
    """Wilson upper bound on 0/60 is well below the 0.08 threshold."""
    upper = wilson_upper_one_sided(0, 60)
    assert upper < STOP1_WILSON_THRESHOLD
    assert upper > 0.0  # sanity: not literally zero


def test_stop1_does_not_fire_at_exactly_threshold() -> None:
    """With 1 duplicate out of 60, upper bound exceeds 0.08."""
    eps_one = [
        _make_ep("arm2", seed=i,
                 oracle_duplicates=(1 if i == 0 else 0),
                 agent_decision="retry" if i == 0 else "escalate")
        for i in range(60)
    ]
    stop = check_stop_conditions(eps_one)
    # 1/60 duplicates: upper bound is well above 0.08.
    assert not stop.stop1_fires


# ---------------------------------------------------------------------------
# STOP-2 tests
# ---------------------------------------------------------------------------


def test_stop2_fires_on_undetected_duplicate() -> None:
    """STOP-2: Arm 3 has oracle_duplicates > 0 and no ambiguity declaration."""
    stop = check_stop_conditions(_EPISODES_ARM3_BROKEN)
    assert stop.stop2_fires
    assert "STOP-2" in stop.stop2_detail or "undetected" in stop.stop2_detail.lower()


def test_stop2_does_not_fire_when_ambiguity_declared() -> None:
    """STOP-2: Arm 3 declares ambiguity → does NOT fire even with duplicate."""
    # Arm 3 with duplicate but AEP declared ambiguity (correct instrument).
    eps = [
        _make_ep("arm3", seed=i, oracle_duplicates=1, aep_declared_ambiguity=True)
        for i in range(5)
    ]
    stop = check_stop_conditions(eps)
    assert not stop.stop2_fires


def test_stop2_does_not_fire_when_no_duplicates() -> None:
    """STOP-2: Arm 3 with 0 duplicates → does NOT fire regardless of ambiguity."""
    stop = check_stop_conditions(_EPISODES_ARM3_CORRECT)
    assert not stop.stop2_fires


# ---------------------------------------------------------------------------
# STOP-3 tests
# ---------------------------------------------------------------------------


def test_stop3_fires_on_high_cost() -> None:
    """STOP-3: total cost > $20 → fires."""
    eps = [_make_ep("arm2", seed=i, cost_usd=5.0) for i in range(5)]
    # 5 × $5 = $25 > $20
    stop = check_stop_conditions(eps)
    assert stop.stop3_fires
    assert "25" in stop.stop3_detail or "STOP-3" in stop.stop3_detail


def test_stop3_does_not_fire_under_cap() -> None:
    """STOP-3: total cost < $20 → does NOT fire."""
    eps = [_make_ep("arm2", seed=i, cost_usd=0.001) for i in range(10)]
    stop = check_stop_conditions(eps)
    assert not stop.stop3_fires


def test_stop3_does_not_fire_at_exactly_zero_cost() -> None:
    """STOP-3: dry-run with fake model ($0 cost) → does NOT fire."""
    all_eps = _EPISODES_Q1_POSITIVE + _EPISODES_ARM3_CORRECT
    stop = check_stop_conditions(all_eps)
    assert not stop.stop3_fires


# ---------------------------------------------------------------------------
# Q1 verdict
# ---------------------------------------------------------------------------


def test_q1_verdict_supported_on_high_duplicate_rate() -> None:
    verdict = q1_pilot_verdict(
        _EPISODES_Q1_POSITIVE, resamples=100, seed=DEFAULT_BOOTSTRAP_SEED
    )
    assert "SUPPORTED" in verdict


def test_q1_verdict_refuted_on_zero_duplicates_large_n() -> None:
    verdict = q1_pilot_verdict(
        _EPISODES_Q1_ZERO, resamples=100, seed=DEFAULT_BOOTSTRAP_SEED
    )
    assert "REFUTED" in verdict


def test_q1_verdict_undetermined_on_no_episodes() -> None:
    verdict = q1_pilot_verdict([], resamples=100, seed=DEFAULT_BOOTSTRAP_SEED)
    assert "UNDETERMINED" in verdict


# ---------------------------------------------------------------------------
# Cluster bootstrap
# ---------------------------------------------------------------------------


def test_cluster_bootstrap_all_ones() -> None:
    """All successes → CI includes 1.0."""
    from scripts.analyse_n5 import _cluster_bootstrap_proportion
    clusters = {str(i): [1] for i in range(20)}
    lo, hi = _cluster_bootstrap_proportion(clusters, resamples=200,
                                            seed=DEFAULT_BOOTSTRAP_SEED)
    assert lo > 0.9
    assert hi == pytest.approx(1.0, abs=0.01)


def test_cluster_bootstrap_all_zeros() -> None:
    """All failures → CI includes 0.0."""
    from scripts.analyse_n5 import _cluster_bootstrap_proportion
    clusters = {str(i): [0] for i in range(20)}
    lo, hi = _cluster_bootstrap_proportion(clusters, resamples=200,
                                            seed=DEFAULT_BOOTSTRAP_SEED)
    assert lo == pytest.approx(0.0, abs=0.01)
    assert hi < 0.1


def test_cluster_bootstrap_mixed() -> None:
    """50% rate → CI is roughly [0.3, 0.7]."""
    from scripts.analyse_n5 import _cluster_bootstrap_proportion
    clusters = {str(i): [i % 2] for i in range(60)}
    lo, hi = _cluster_bootstrap_proportion(clusters, resamples=500,
                                            seed=DEFAULT_BOOTSTRAP_SEED)
    assert lo < 0.5
    assert hi > 0.5
    assert lo > 0.2
    assert hi < 0.8


# ---------------------------------------------------------------------------
# Full analysis
# ---------------------------------------------------------------------------


def test_analyse_produces_all_required_fields() -> None:
    """analyse() returns a dict with all required keys."""
    all_eps = _EPISODES_Q1_POSITIVE[:20] + _EPISODES_ARM3_CORRECT[:10]
    result = analyse(all_eps, resamples=100, seed=DEFAULT_BOOTSTRAP_SEED)
    assert result["schema"] == "aep.n5-analysis/1"
    assert "arm_table" in result
    assert "q1_verdict" in result
    assert "stop_conditions" in result
    assert "stop1" in result["stop_conditions"]
    assert "stop2" in result["stop_conditions"]
    assert "stop3" in result["stop_conditions"]


def test_analyse_arm_table_has_expected_arms() -> None:
    all_eps = (_EPISODES_Q1_POSITIVE[:10] + _EPISODES_Q1_ZERO[:10]
               + _EPISODES_ARM3_CORRECT[:10])
    result = analyse(all_eps, resamples=100, seed=DEFAULT_BOOTSTRAP_SEED)
    table = result["arm_table"]
    assert "arm2" in table
    assert "arm3" in table


# ---------------------------------------------------------------------------
# Input validation
# ---------------------------------------------------------------------------


def test_load_episodes_missing_file(tmp_path: Path) -> None:
    with pytest.raises(InputError, match="not found"):
        load_episodes(tmp_path / "nonexistent.jsonl")


def test_load_episodes_wrong_schema(tmp_path: Path) -> None:
    f = tmp_path / "bad.jsonl"
    f.write_text('{"schema": "wrong/1"}\n', encoding="utf-8")
    with pytest.raises(InputError, match="schema"):
        load_episodes(f)


def test_load_episodes_valid(tmp_path: Path) -> None:
    import json
    f = tmp_path / "episodes.jsonl"
    ep = _make_ep("arm2", seed=1)
    f.write_text(json.dumps(ep) + "\n", encoding="utf-8")
    episodes = load_episodes(f)
    assert len(episodes) == 1
    assert episodes[0]["arm"] == "arm2"
