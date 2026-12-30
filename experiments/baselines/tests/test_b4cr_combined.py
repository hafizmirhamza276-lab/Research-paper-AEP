"""B4cr: what it sends, what it asks, when it believes the answer, and what it records.

The provider is the real one, in this process. Time is simulated for both sides, so a
read-back that shows a call only after 10 or 60 seconds does so exactly.
"""

from __future__ import annotations

import json
import random
import sqlite3

import httpx
import pytest

from aep_core.core.connector_contract import ReconciliationCapability
from aep_core.core.exceptions import LockAcquisitionError
from experiments.baselines import b4_durable_workflow as b4
from experiments.baselines import b4cr_combined as b4cr
from experiments.baselines.common import MockLegacyApiAmbiguity
from experiments.baselines.contract import OutcomeClass, SystemId
from experiments.baselines.tests.helpers import item_for
from experiments.baselines.tests.test_b4_durable_workflow import CountingBarrier
from experiments.baselines.tests.test_b4b_at_most_once import FakeRedis
from experiments.harness.composition import build_connector, build_system, classify_execution
from experiments.harness.config import RunConfig
from experiments.harness.workload import request_for
from experiments.mock_api.config import load_config
from experiments.mock_api.service import MockLegacyAPI, create_app
from experiments.mock_api.supervisor import render_config

AUTH, POSITIVE, NONE = "payments", "notifications", "ledger_postings"
APPLIED, AMBIGUOUS, NOT_APPLIED = (OutcomeClass.CONFIRMED_APPLIED,
                                   OutcomeClass.DECLARED_AMBIGUOUS,
                                   OutcomeClass.CONFIRMED_NOT_APPLIED)
B4CR = SystemId.B4CR_DURABLE_WORKFLOW_COMBINED
#: Client timeout 5 s plus buffer 15 s, as for AEP-full.
SETTLED = 20.0
START = 1_000_000.0


class WorkerDied(BaseException):
    """Simulated process death: not an ``Exception``, so nothing may catch it."""


class Clock:
    def __init__(self):
        self.now = START

    def __call__(self):
        return self.now

    async def sleep(self, seconds):
        self.now += seconds


class Locks:
    """Counts renewals. ``lost_after`` renewals, the lease belongs to someone else."""

    def __init__(self, lost_after=None):
        self.renewed, self.lost_after = 0, lost_after

    async def acquire_lock(self, execution_id, ttl_seconds):
        return "token"

    async def renew_lock(self, execution_id, token, extend_ms):
        self.renewed += 1
        return self.lost_after is None or self.renewed <= self.lost_after

    async def release_lock(self, execution_id, token):
        return True


class Connector:
    """The real connector. ``script`` says what the caller hears of each call.

    ``ok``: the answer. ``lost``: applied, and the caller times out. ``refused``: not
    applied, and the caller hears nothing definite. ``died``: applied, the worker dies and
    is replaced when its lease of 25 s is gone. ``died unsent``: the same, not applied.
    """

    test_only = False

    def __init__(self, inner, script, clock):
        self.inner, self.script, self.clock, self.log = inner, list(script), clock, []

    def __getattr__(self, name):
        return getattr(self.inner, name)

    async def transmit(self, **call):
        what = self.script.pop(0)
        self.log.append(("send", self.clock.now - START))
        if what in ("ok", "lost", "died"):
            response = await self.inner.transmit(**call)
            if what == "ok":
                return response
        if what.startswith("died"):
            self.clock.now += 25
            raise WorkerDied
        self.clock.now += 5 if what == "lost" else 0
        raise MockLegacyApiAmbiguity(what)

    async def read_back(self, **question):
        answer = await self.inner.read_back(**question)
        self.log.append((answer.result.value, self.clock.now - START))
        return answer


@pytest.fixture
def world(tmp_path, monkeypatch):
    clock = Clock()
    monkeypatch.setattr("experiments.mock_api.service._now_ms", lambda: int(clock.now * 1000))
    monkeypatch.setattr("experiments.harness.composition.RealWaitAofDurabilityBarrier",
                        CountingBarrier)

    async def run(endpoint, *script, locks=None, wrap=lambda c: c, seed=1, **faults):
        render_config("experiments/configs/matrix.yaml", tmp_path / "mock.yaml",
                      ledger_path=tmp_path / "ledger.sqlite3", seed=seed,
                      fault_overrides=faults)
        config = RunConfig(
            run_id="r", seed=1, system=B4CR, endpoint=endpoint, workers=1,
            executions_per_worker=1, mock_api_config_path=str(tmp_path / "mock.yaml"),
            mock_api_base_url="http://mock-api", redis_url="redis://unused/15",
            results_root=str(tmp_path), recovery_deadline_seconds=120.0)
        api = MockLegacyAPI(load_config(tmp_path / "mock.yaml"))
        api.start()
        redis, item = FakeRedis(), item_for(execution_id="3f1c2f8a-6f5f-4d2f-8f3a-6c1d0e9b7a45")
        try:
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=create_app(api)),
                                         base_url=config.mock_api_base_url) as client:
                connector = wrap(Connector(build_connector(
                    config, items={item.execution_id: item}, client=client), script, clock))
                runner = build_system(config, redis_client=redis,
                                      lock_manager=locks or Locks(), connector=connector)
                runner.clock, runner.sleep = clock, clock.sleep
                runner.random = random.Random(5)
                for _ in range(sum(s.startswith("died") for s in script) + 1):
                    try:
                        returned = await runner.execute(execution_id=item.execution_id,
                                                        step_id=item.step_id,
                                                        request=request_for(item))
                        break
                    except WorkerDied:
                        continue
        finally:
            api.stop()
        with sqlite3.connect(tmp_path / "ledger.sqlite3") as ledger:
            effects = ledger.execute("SELECT COUNT(*) FROM applied_mutations").fetchone()[0]
        outcome = await classify_execution(config, redis, item.execution_id)
        assert (outcome.status, outcome.system) == (returned.status, B4CR)
        run.redis = redis
        return outcome, effects, connector.log

    run.clock = clock
    return run


def words(log):
    return [what for what, _ in log]


# --------------------------------------------------- a prompt and truthful read-back


@pytest.mark.parametrize("endpoint", [AUTH, POSITIVE, NONE])
async def test_an_answered_call_is_recorded_and_nothing_is_asked(world, endpoint):
    outcome, effects, log = await world(endpoint, "ok")
    assert (outcome.outcome_class, effects, words(log)) == (APPLIED, 1, ["send"])


@pytest.mark.parametrize("lost_how", ["lost", "died"])
@pytest.mark.parametrize("endpoint", [AUTH, POSITIVE])
async def test_an_applied_call_is_found_and_not_sent_again(world, endpoint, lost_how):
    outcome, effects, log = await world(endpoint, lost_how)
    assert (outcome.outcome_class, effects, words(log)) == (APPLIED, 1, ["send", "APPLIED"])


@pytest.mark.parametrize("lost_how", ["refused", "died unsent"])
async def test_a_call_proven_absent_is_sent_again(world, lost_how):
    """Here it completes what AEP-full, which never sends twice, records as not applied."""
    outcome, effects, log = await world(AUTH, lost_how, "ok")
    assert (outcome.outcome_class, effects) == (APPLIED, 1)
    assert words(log)[-3:] == ["NOT_APPLIED", "send", "APPLIED"]


async def test_absence_is_believed_only_when_the_call_can_no_longer_land(world):
    _, _, log = await world(AUTH, "refused", "ok")
    second = [at for what, at in log if what == "send"][1]
    assert log[1] == ("NOT_APPLIED", 0) and second == pytest.approx(SETTLED)


async def test_a_positive_only_provider_that_does_not_know_never_causes_a_second_call(world):
    outcome, effects, log = await world(POSITIVE, "refused")
    assert (outcome.outcome_class, effects) == (AMBIGUOUS, 0)
    assert words(log).count("send") == 1
    asked = [at for what, at in log if what == "UNKNOWN" and at >= SETTLED]
    assert 2 <= len(asked) <= 8 and asked[-1] <= SETTLED + 120


@pytest.mark.parametrize("lost_how", ["lost", "refused", "died"])
async def test_without_a_read_back_it_is_b4c(world, lost_how):
    outcome, _, log = await world(NONE, lost_how)
    assert outcome.outcome_class is AMBIGUOUS and words(log) == ["send"]


async def test_it_stops_after_the_same_number_of_calls_as_b4r(world):
    outcome, effects, log = await world(AUTH, "refused", "refused", "refused")
    assert (outcome.outcome_class, effects) == (NOT_APPLIED, 0)
    assert words(log).count("send") == 3 == b4.DEFAULT_MAX_ATTEMPTS


# ------------------------------------------------------- answers that are late or stale


@pytest.mark.parametrize("lost_how", ["lost", "died"])
@pytest.mark.parametrize("endpoint", [AUTH, POSITIVE])
async def test_a_delay_shorter_than_the_wait_is_harmless(world, endpoint, lost_how):
    outcome, effects, log = await world(endpoint, lost_how,
                                        readback_visibility_delay_seconds=10.0)
    assert (outcome.outcome_class, effects) == (APPLIED, 1)
    assert words(log).count("send") == 1


@pytest.mark.parametrize("lost_how", ["lost", "died"])
async def test_a_longer_delay_makes_it_send_twice_and_it_says_so(world, lost_how):
    outcome, effects, log = await world(AUTH, lost_how, "ok",
                                        readback_visibility_delay_seconds=60.0)
    assert effects == 2 and outcome.outcome_class is AMBIGUOUS
    assert outcome.status == "UNKNOWN_AFTER_RESEND"
    assert words(log)[-3:] == ["NOT_APPLIED", "send", "NOT_APPLIED"]


async def test_under_a_long_delay_it_also_doubts_a_second_call_that_was_right(world):
    outcome, effects, _ = await world(AUTH, "refused", "ok",
                                      readback_visibility_delay_seconds=60.0)
    assert effects == 1 and outcome.status == "UNKNOWN_AFTER_RESEND"


async def test_a_positive_only_provider_is_asked_until_the_call_shows(world):
    outcome, effects, log = await world(POSITIVE, "died",
                                        readback_visibility_delay_seconds=60.0)
    assert (outcome.outcome_class, effects) == (APPLIED, 1)
    assert log[-1][1] >= 60 and words(log).count("send") == 1


async def test_a_stale_answer_makes_it_send_twice(world):
    """Every answer omits the newest call, so the look after the second call is misled too."""
    outcome, effects, log = await world(AUTH, "died", "ok", readback_stale_probability=1.0)
    assert (outcome.outcome_class, effects) == (APPLIED, 2)  # a silent duplicate
    assert words(log) == ["send", "NOT_APPLIED", "send", "APPLIED"]


async def test_two_visible_effects_are_never_recorded_as_one(world):
    class StaleOnce:
        def __init__(self, inner):
            self.inner, self.lied = inner, False

        def __getattr__(self, name):
            return getattr(self.inner, name)

        async def read_back(self, **question):
            answer = await self.inner.read_back(**question)
            if not self.lied:
                self.lied = True
                return type(answer)(intent_id=answer.intent_id,
                                    result=type(answer.result).NOT_APPLIED)
            return answer

    outcome, effects, log = await world(AUTH, "died", "ok", wrap=StaleOnce)
    assert effects == 2 and outcome.status == "UNKNOWN_AFTER_RESEND"
    assert words(log)[-1] == "CONFLICT"


async def test_a_question_that_fails_is_not_an_answer(world):
    class Deaf:
        def __init__(self, inner):
            self.inner = inner

        def __getattr__(self, name):
            return getattr(self.inner, name)

        async def read_back(self, **question):
            raise httpx.ConnectError("gone")

    outcome, effects, log = await world(AUTH, "lost", wrap=Deaf)
    assert outcome.outcome_class is AMBIGUOUS and words(log) == ["send"] and effects == 1


# ---------------------------------------------------------- the record and the lease


async def test_every_call_has_its_own_record_before_it(world):
    await world(AUTH, "refused", "refused", "ok")
    events = [json.loads(e) for e in next(iter(world.redis.lists.values()))]
    assert [e["event"] for e in events] == [b4.ACTIVITY_SCHEDULED] * 3 + [b4.ACTIVITY_COMPLETED]
    assert [e["attempt"] for e in events] == [1, 2, 3, 3]
    ats = [e["at"] for e in events[:3]]
    assert ats[1] - ats[0] >= SETTLED and ats[2] - ats[1] >= SETTLED


async def test_the_lease_is_renewed_while_it_waits(world):
    locks = Locks()
    await world(POSITIVE, "refused", locks=locks)
    assert locks.renewed >= (world.clock.now - START) / 25


async def test_a_worker_that_lost_its_lease_sends_and_records_nothing_more(world):
    with pytest.raises(LockAcquisitionError):
        await world(AUTH, "refused", "ok", locks=Locks(lost_after=0))


async def test_a_recorded_result_is_returned_without_a_call(world):
    outcome, _, _ = await world(AUTH, "lost")
    runner = b4cr.CombinedWorkflowRunner(
        redis_client=world.redis, lock_manager=Locks(), connector=None, profile=None,
        policy=_policy(), barrier=CountingBarrier())
    again = await runner.execute(execution_id=outcome.execution_id, step_id="s", request=None)
    assert (again.status, again.dispatch_attempts) == ("APPLIED", 0)


def _policy():
    from aep_core.core.intent_workflow import ConnectorPolicy

    return ConnectorPolicy(client_timeout_seconds=5.0, lock_ttl_seconds=25)


def test_it_asks_exactly_the_classes_that_can_answer_about_one_call():
    assert b4cr.ASKABLE == {ReconciliationCapability.AUTHORITATIVE_READBACK,
                            ReconciliationCapability.POSITIVE_ONLY_READBACK}
