"""Phase 107: AEP-full runs an execution again that crashed before its intent.

The rule is safe only because no call is sent before an intent is durable, and only
while nothing but a worker fails. The first tests hold the harness to both. The last
ones run it: real worker processes, a real SIGKILL, a real Redis and a real provider.
"""

from __future__ import annotations

import json
import os
from types import SimpleNamespace

import pytest

from experiments import run_matrix
from experiments.harness import runner
from experiments.harness.config import RunConfig, run_config_from_mapping
from experiments.harness.events import events_of, read_events
from experiments.harness.orchestrate import run_once
from experiments.mock_api.ledger import GroundTruthLedger
from scripts import run_reviewer_baselines as driver

REDIS_URL = "redis://127.0.0.1:6381/15"


def config(**overrides) -> RunConfig:
    return RunConfig(**{**dict(
        run_id="again", seed=1, workers=1, executions_per_worker=1, endpoint="payments",
        mock_api_config_path="unused.yaml", mock_api_base_url="http://127.0.0.1:8099",
        redis_url=REDIS_URL, results_root="unused",
        crash_point="before_intent_write"), **overrides})


# ----------------------------------------------------------------- the configuration


def test_the_rule_is_off_by_default_and_then_leaves_no_trace():
    """Otherwise every run collected before it would fail its own digest."""
    off, on = config(), config(rerun_never_started=True)
    assert "rerun_never_started" not in off.echo()
    assert on.echo()["rerun_never_started"] is True
    assert off.config_digest != on.config_digest
    assert run_config_from_mapping(on.echo()).rerun_never_started is True


@pytest.mark.parametrize("system", ["B0_NAIVE_RETRY", "B4_DURABLE_WORKFLOW",
                                    "B3_INTENT_NO_BARRIER"])
def test_a_system_without_a_durable_intent_and_recovery_is_refused(system):
    with pytest.raises(ValueError, match="writes a durable intent"):
        config(system=system, rerun_never_started=True)


@pytest.mark.parametrize("fault", [
    {"redis_kill_point": "mid_dispatch", "redis_kill_executions": 1},
    {"redis_restarts": 1}, {"partition_seconds": 1.0}])
def test_a_fault_of_the_store_is_refused(fault):
    config(**fault)  # allowed without the rule
    with pytest.raises(ValueError, match="nothing but the worker fails"):
        config(rerun_never_started=True, **fault)


# ---------------------------------------------------------------------- the decision


class Store:
    """An execution state and a lease that lasts for ``held`` more questions."""

    def __init__(self, *states, held=0):
        self.states, self.held, self.redis = list(states), held, self

    async def get_execution(self, execution_id):
        state = self.states.pop(0) if len(self.states) > 1 else self.states[0]
        if isinstance(state, Exception):
            raise state
        return state

    async def exists(self, key):
        assert key == "aep:lock:e"
        self.held -= 1
        return self.held >= 0


EMPTY = SimpleNamespace(intent_ledger={})
INTENT = SimpleNamespace(intent_ledger={"i": object()})
CRASHED = [{"event": "execution_started", "execution_id": "e"},
           {"event": "crash_injected", "execution_id": "e"},
           {"event": "provider_request_transmitted", "execution_id": "another"}]


@pytest.fixture
def no_waiting(monkeypatch):
    clock = SimpleNamespace(now=0.0)

    async def sleep(seconds):
        clock.now += seconds

    monkeypatch.setattr(runner, "time", SimpleNamespace(monotonic=lambda: clock.now))
    monkeypatch.setattr(runner, "asyncio", SimpleNamespace(sleep=sleep))


@pytest.mark.parametrize("store, events, reason", [
    (Store(EMPTY), CRASHED, None),
    (Store(EMPTY, held=3), CRASHED, None),
    (Store(INTENT), CRASHED, "intent exists"),
    # The dead worker's own write arrived while its lease was still alive.
    (Store(EMPTY, INTENT, held=3), CRASHED, "intent exists"),
    (Store(EMPTY, held=10**6), CRASHED, "lease still held"),
    (Store(None), CRASHED, "no state"),
    (Store(ValueError("x")), CRASHED, "state unreadable: ValueError"),
    (Store(EMPTY), [*CRASHED, {"event": "provider_request_transmitted",
                               "execution_id": "e"}], "a call was sent without an intent"),
    (Store(EMPTY), [CRASHED[0], *CRASHED], "not started exactly once"),
    (Store(EMPTY), CRASHED[1:], "not started exactly once"),
])
async def test_only_no_intent_and_no_call_is_run_again(no_waiting, store, events, reason):
    assert await runner.why_not_again(config(), store, "e", events) == reason


# -------------------------------------------------------------------------- the plan


def plan_of(monkeypatch, tmp_path, *drop):
    seen = {}
    monkeypatch.setattr(run_matrix, "render_plan", lambda plan: seen.update(plan=plan) or "")
    argv = [a for a in driver.arguments(tmp_path / "x") if a not in drop]
    assert run_matrix.main([*argv, "--plan-only"]) == 0
    return seen["plan"].runs


def test_the_rule_reaches_only_crashed_runs_of_aep_full(monkeypatch, tmp_path):
    runs = plan_of(monkeypatch, tmp_path)
    marked = [r for r in runs if r.get("rerun_never_started")]
    assert marked == [r for r in runs if r["system"] == "AEP_FULL"
                      and r["crash_point"] != "none"]
    assert len(marked) == 4 * 3 * 3


def test_the_rule_changes_no_seed_and_no_identity(monkeypatch, tmp_path):
    runs = plan_of(monkeypatch, tmp_path)
    old = plan_of(monkeypatch, tmp_path, "--rerun-never-started")
    assert [{k: v for k, v in r.items() if k != "rerun_never_started"}
            for r in runs] == old


def test_the_plan_reaches_the_run_configuration(monkeypatch, tmp_path):
    seen = {}

    async def run_once(*, run_config_overrides, **_):
        seen[run_config_overrides["run_id"]] = run_config_overrides
        raise RuntimeError("far enough")

    async def nobody(url):
        return None

    monkeypatch.setattr(run_matrix, "run_once", run_once)
    monkeypatch.setattr(run_matrix, "coordinator_run_id", nobody)
    monkeypatch.setattr(driver, "SCRATCH", tmp_path)
    assert driver.main(["smoke"]) == 1
    assert len(seen) == 3 * 3 * 3
    for run in seen.values():
        crashed_aep = run["system"] == "AEP_FULL" and run["crash_point"] is not None
        assert run.get("rerun_never_started", False) is crashed_aep


def test_the_smoke_run_exercises_the_rule():
    assert "before_intent_write" in driver.SMOKE_POINTS


# ----------------------------------------------------------------------- the real run


async def one_run(tmp_path, **overrides):
    outcome = await run_once(
        run_config_overrides={**dict(
            run_id="again", seed=107, system="AEP_FULL", workers=2,
            executions_per_worker=2, endpoint="payments", redis_url=REDIS_URL,
            readback_keying="CALLER_REFERENCE", results_root=str(tmp_path),
            crash_point="before_intent_write", crash_probability=1.0,
            recovery_deadline_seconds=120.0), **overrides},
        template_path=run_matrix.DEFAULT_TEMPLATE, port=8097, provider_seed=107,
        fault_overrides={**run_matrix.FAULTS, "timeout_probability": 0.0,
                         "server_error_probability": 0.0,
                         "delay": {"distribution": "constant", "seconds": 1.0}})
    root = tmp_path / "again"
    ledger = GroundTruthLedger(root / "ground_truth.sqlite3")
    ledger.initialise()
    try:
        effects = [row.target for row in ledger.applied_mutations()]
    finally:
        ledger.close()
    return (outcome, read_events(root / "events.jsonl"), sorted(effects),
            json.loads((root / "summary.json").read_text()))


real = [pytest.mark.redis72_integration,
        pytest.mark.skipif(os.environ.get("AEP_PHASE2_REDIS_INTEGRATION") != "1",
                           reason="needs the dedicated Redis 7.2 test instance")]


@pytest.mark.parametrize("rule, applied, classes", [
    pytest.param(True, 4, {"CONFIRMED_APPLIED": 4}, marks=real),
    pytest.param(False, 0, {"NO_RECORD": 4}, marks=real)])
async def test_an_execution_that_never_started_is_completed_only_with_the_rule(
        tmp_path, rule, applied, classes):
    outcome, events, effects, summary = await one_run(
        tmp_path, **({"rerun_never_started": True} if rule else {}))
    assert outcome["report"].agrees and outcome["settled"]
    assert len(events_of(events, "crash_injected")) == 4
    assert len(effects) == len(set(effects)) == applied
    assert summary["outcome_classes"] == classes
    assert len(summary.get("run_again", [])) == applied
    assert ("run_again" in summary) is rule
    assert len(events_of(events, "execution_started")) == 4 + applied


@pytest.mark.parametrize("point", [pytest.param("mid_dispatch", marks=real)])
async def test_an_execution_with_an_intent_is_never_run_again(tmp_path, point):
    _, events, effects, summary = await one_run(
        tmp_path, rerun_never_started=True, crash_point=point)
    assert summary["run_again"] == []
    assert {r["reason"] for r in events_of(events, "rerun_decision")} == {"intent exists"}
    assert len(events_of(events, "rerun_decision")) == 4
    assert len(events_of(events, "execution_started")) == 4
    assert len(effects) == len(set(effects)) <= 4
