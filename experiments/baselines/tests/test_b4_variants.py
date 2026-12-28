"""B4c and B4r: what one different word, and one question, change in B4.

B4c is B4b that records "unknown" where B4b records a timeout or a failure. B4r is B4
that asks the provider before it sends again. The provider is the real one, in this
process, so that what each response class may answer is not assumed here.
"""

from __future__ import annotations

import json
import sqlite3

import httpx
import pytest

from experiments.baselines import b4_durable_workflow as b4
from experiments.baselines.common import MockLegacyApiAmbiguity
from experiments.baselines.contract import OutcomeClass, SystemId, descriptor_for
from experiments.baselines.tests.helpers import item_for
from experiments.baselines.tests.test_b4_durable_workflow import POLICY, CountingBarrier
from experiments.baselines.tests.test_b4b_at_most_once import FakeRedis
from experiments.harness.composition import (
    DURABLE_WORKFLOW_SYSTEMS,
    build_connector,
    build_system,
)
from experiments.harness.config import RunConfig
from experiments.harness.workload import request_for
from experiments.mock_api.config import load_config
from experiments.mock_api.service import MockLegacyAPI, create_app
from experiments.mock_api.supervisor import render_config

B4, B4B, B4C, B4R = DURABLE_WORKFLOW_SYSTEMS
CLASSES = {"payments": "AUTHORITATIVE_READBACK", "notifications": "POSITIVE_ONLY_READBACK",
           "ledger_postings": "NO_READBACK"}


class Locks:
    async def acquire_lock(self, execution_id, ttl_seconds):
        return "token"

    async def release_lock(self, execution_id, token):
        return True


class LossyConnector:
    """The real connector. ``script`` says what the caller hears of each call.

    ``ok``: the answer. ``lost``: the call takes effect and its answer is lost.
    ``refused``: the call never takes effect and the caller hears nothing definite.
    ``died``: the call takes effect and the worker dies.
    """

    test_only = False

    def __init__(self, connector, script):
        self.connector, self.script, self.log = connector, list(script), []

    async def transmit(self, **call):
        what = self.script.pop(0)
        self.log.append(("send", call["client_reference"]))
        if what == "refused":
            raise MockLegacyApiAmbiguity("503")
        response = await self.connector.transmit(**call)
        if what == "ok":
            return response
        raise MockLegacyApiAmbiguity("ReadTimeout") if what == "lost" else WorkerDied

    async def read_back(self, **question):
        answer = await self.connector.read_back(**question)
        self.log.append(("ask", answer.result.value))
        return answer


class WorkerDied(BaseException):
    """Simulated process death: not an ``Exception``, so nothing may catch it."""


@pytest.fixture
def world(tmp_path, monkeypatch):
    """Run one execution of ``system``; every ``died`` in the script is one replay."""
    monkeypatch.setattr("experiments.harness.composition.RealWaitAofDurabilityBarrier",
                        CountingBarrier)

    async def run(system: SystemId, endpoint: str, *script: str):
        path = tmp_path / f"{system.value}-{endpoint}-{'-'.join(script)}"
        path.mkdir()
        render_config("experiments/configs/matrix.yaml", path / "mock.yaml",
                      ledger_path=path / "ledger.sqlite3", seed=1, fault_overrides={})
        config = RunConfig(
            run_id="r", seed=1, system=system, endpoint=endpoint, workers=1,
            executions_per_worker=1, mock_api_config_path=str(path / "mock.yaml"),
            mock_api_base_url="http://mock-api", redis_url="redis://unused/15",
            results_root=str(path))
        api = MockLegacyAPI(load_config(path / "mock.yaml"))
        api.start()
        redis, item = FakeRedis(), item_for()
        try:
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=create_app(api)),
                base_url=config.mock_api_base_url,
            ) as client:
                connector = LossyConnector(
                    build_connector(config, items={item.execution_id: item}, client=client),
                    script)
                runner = build_system(config, redis_client=redis, lock_manager=Locks(),
                                      connector=connector)
                for _ in range(script.count("died") + 1):
                    try:
                        returned = await runner.execute(
                            execution_id=item.execution_id, step_id=item.step_id,
                            request=request_for(item))
                    except WorkerDied:
                        continue
                    break
        finally:
            api.stop()
        ledger = sqlite3.connect(path / "ledger.sqlite3")
        effects = ledger.execute("SELECT COUNT(*) FROM applied_mutations").fetchone()[0]
        ledger.close()
        outcome = await b4.classify(redis, item.execution_id, system=system)
        assert (outcome.status, outcome.outcome_class, outcome.system) == (
            returned.status, returned.outcome_class, system)
        return outcome, effects, connector.log

    return run


# ------------------------------------------------------------------------- B4c


@pytest.mark.parametrize("endpoint", CLASSES)
@pytest.mark.parametrize("script", [("ok",), ("lost",), ("refused",), ("died",)])
async def test_b4c_is_b4b_with_another_word_in_the_record(world, endpoint, script):
    theirs, their_effects, their_log = await world(B4B, endpoint, *script)
    ours, our_effects, our_log = await world(B4C, endpoint, *script)
    assert (our_effects, our_log) == (their_effects, their_log)
    assert our_log == [("send", None)]  # one call, no reference, no question
    if script == ("ok",):
        assert ours.outcome_class is theirs.outcome_class is OutcomeClass.CONFIRMED_APPLIED
    else:
        assert theirs.outcome_class is OutcomeClass.UNVERIFIED_FAILURE
        assert ours.outcome_class is OutcomeClass.DECLARED_AMBIGUOUS


async def test_b4c_says_unknown_even_where_nothing_was_applied(world):
    """The price of the word: it does not separate the two cases, on any class."""
    lost, one, _ = await world(B4C, "payments", "lost")
    never, none, _ = await world(B4C, "payments", "refused")
    assert (one, none) == (1, 0)
    assert lost.outcome_class is never.outcome_class is OutcomeClass.DECLARED_AMBIGUOUS


async def test_b4c_keeps_the_word_when_it_is_replayed_again(world):
    redis = FakeRedis()
    redis.lists[b4.history_key("e")] = [json.dumps(
        {"event": b4.ACTIVITY_TIMED_OUT, "status": "UNKNOWN", "attempt": 1})]
    runner = b4.DurableWorkflowRunner(
        redis_client=redis, lock_manager=Locks(), connector=None, profile=None,
        policy=POLICY, barrier=CountingBarrier(), activity_maximum_attempts=1,
        records_unknown=True, system=B4C)
    outcome = await runner.execute(execution_id="e", step_id="s", request=None)
    assert outcome.outcome_class is OutcomeClass.DECLARED_AMBIGUOUS


# ------------------------------------------------------------------------- B4r


@pytest.mark.parametrize("lost_how", ["lost", "died"])
@pytest.mark.parametrize("endpoint", ["payments", "notifications"])
async def test_b4r_finds_the_effect_and_does_not_send_again(world, endpoint, lost_how):
    outcome, effects, log = await world(B4R, endpoint, lost_how)
    assert effects == 1 and outcome.outcome_class is OutcomeClass.CONFIRMED_APPLIED
    assert [what for what, _ in log] == ["send", "ask"] and log[1] == ("ask", "APPLIED")


@pytest.mark.parametrize("lost_how", ["lost", "died"])
async def test_b4r_is_b4_where_the_provider_cannot_answer(world, lost_how):
    ours = await world(B4R, "ledger_postings", lost_how, "ok")
    theirs = await world(B4, "ledger_postings", lost_how, "ok")
    assert ours[1] == theirs[1] == 2  # a duplicate, in both
    assert ours[0].outcome_class is theirs[0].outcome_class is OutcomeClass.CONFIRMED_APPLIED
    assert ("ask", "UNKNOWN") in ours[2]


@pytest.mark.parametrize("endpoint, answer", [("payments", "NOT_APPLIED"),
                                              ("notifications", "UNKNOWN")])
async def test_b4r_sends_again_when_the_effect_is_not_found(world, endpoint, answer):
    outcome, effects, log = await world(B4R, endpoint, "refused", "ok")
    assert effects == 1 and outcome.outcome_class is OutcomeClass.CONFIRMED_APPLIED
    assert log[1] == ("ask", answer) and len(log) == 3
    assert log[0] == log[2] and log[0][1]  # one reference for every attempt


@pytest.mark.parametrize("endpoint, last, expected", [
    ("payments", "refused", OutcomeClass.CONFIRMED_NOT_APPLIED),
    ("notifications", "refused", OutcomeClass.UNVERIFIED_FAILURE),
    ("ledger_postings", "refused", OutcomeClass.UNVERIFIED_FAILURE),
    ("payments", "lost", OutcomeClass.CONFIRMED_APPLIED),
    ("notifications", "lost", OutcomeClass.CONFIRMED_APPLIED),
])
async def test_b4r_asks_once_more_after_its_last_attempt(world, endpoint, last, expected):
    outcome, effects, log = await world(B4R, endpoint, "refused", "refused", last)
    assert outcome.outcome_class is expected
    assert effects == (last == "lost")
    assert [what for what, _ in log] == ["send", "ask"] * 3


async def test_b4r_does_not_ask_before_its_first_call(world):
    _, _, log = await world(B4R, "payments", "ok")
    assert [what for what, _ in log] == ["send"]


async def test_a_read_back_that_fails_is_not_an_answer(world, monkeypatch):
    async def broken(self, **question):
        raise httpx.ConnectError("gone")

    monkeypatch.setattr(LossyConnector, "read_back", broken)
    outcome, effects, _ = await world(B4R, "payments", "lost", "ok")
    assert effects == 2 and outcome.outcome_class is OutcomeClass.CONFIRMED_APPLIED


# -------------------------------------------------------------- B4 and B4b unchanged


@pytest.mark.parametrize("system", [B4, B4B])
def test_the_originals_have_neither_switch(system):
    descriptor = descriptor_for(system)
    assert not descriptor.can_declare_ambiguity and not descriptor.sends_client_reference


async def test_b4_still_sends_without_a_reference_and_never_asks(world):
    outcome, effects, log = await world(B4, "payments", "lost", "lost", "lost")
    assert log == [("send", None)] * 3 and effects == 3
    assert outcome.outcome_class is OutcomeClass.UNVERIFIED_FAILURE
