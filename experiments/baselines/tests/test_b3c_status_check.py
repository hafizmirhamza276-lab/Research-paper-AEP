"""B3c: what the status check reads, when it withholds, and what it cannot see.

The scripted replies stand for ``INFO persistence`` of Redis 7.2.5. The last two
tests use a real server and skip without one.
"""

from __future__ import annotations

import inspect
from types import SimpleNamespace

import pytest

from aep_core.core.durability import DurabilityCapabilityError

from experiments.baselines.b3c_status_check import (
    DELAYED,
    HEALTHY,
    PENDING,
    PersistenceProblemReported,
    StatusCheckBarrier,
    problems_in,
)

GOOD = {**HEALTHY, "aof_buffer_length": 0, "aof_pending_bio_fsync": 0, DELAYED: 0}


class Scripted:
    """Gives one reply after another, and then the last one again and again."""

    def __init__(self, *replies) -> None:
        self.replies, self.asked = list(replies), 0

    async def info(self, section):
        assert section == "persistence"
        self.asked += 1
        reply = self.replies.pop(0) if len(self.replies) > 1 else self.replies[0]
        if isinstance(reply, Exception):
            raise reply
        return reply


def ready() -> StatusCheckBarrier:
    """A check whose startup validation has passed."""
    barrier = StatusCheckBarrier()
    barrier._startup_validated, barrier._delayed_before = True, 0
    return barrier


async def test_a_healthy_redis_lets_the_call_through_after_two_reads() -> None:
    barrier, redis = ready(), Scripted(GOOD)
    assert await barrier.confirm_durable(redis, 2000) is True
    assert redis.asked == 2
    assert barrier.records[0]["problems"] == [] and barrier.records[0]["at"] == "barrier"


@pytest.mark.parametrize("field, value", [
    ("aof_last_write_status", "err"), ("aof_enabled", 0), ("loading", 1),
    ("async_loading", 1), ("aof_last_bgrewrite_status", "err"),
    ("rdb_last_bgsave_status", "err"), (DELAYED, 1),
])
async def test_every_reported_problem_withholds(field, value) -> None:
    barrier = ready()
    assert await barrier.confirm_durable(Scripted({**GOOD, field: value}), 2000) is False
    assert any(field in problem for problem in barrier.records[0]["problems"])


@pytest.mark.parametrize("field", sorted(GOOD))
def test_a_field_that_is_missing_is_a_problem(field) -> None:
    assert problems_in(GOOD, 0) == []
    assert problems_in({k: v for k, v in GOOD.items() if k != field}, 0)


async def test_no_answer_withholds() -> None:
    barrier = ready()
    assert await barrier.confirm_durable(Scripted(ConnectionError()), 2000) is False
    assert barrier.records[0]["problems"] == ["INFO failed: ConnectionError"]


@pytest.mark.parametrize("field", PENDING)
async def test_work_in_flight_is_waited_for_and_its_result_counts(field) -> None:
    """The status is ``ok`` while the fsync runs and ``err`` when it has failed."""
    running = {**GOOD, field: 1}
    failed = {**GOOD, "aof_last_write_status": "err"}
    assert await ready().confirm_durable(Scripted(running, running, failed), 2000) is False
    assert await ready().confirm_durable(Scripted(running, running, GOOD), 2000) is True


async def test_a_failure_that_lands_inside_the_first_quiet_reply_is_seen() -> None:
    """INFO reads the fsync status first and counts the pending jobs later."""
    failed = {**GOOD, "aof_last_write_status": "err"}
    assert await ready().confirm_durable(Scripted(GOOD, failed), 2000) is False


async def test_work_that_never_ends_withholds_at_the_time_limit() -> None:
    barrier = ready()
    assert await barrier.confirm_durable(Scripted({**GOOD, PENDING[1]: 1}), 20) is False
    assert "still in flight" in barrier.records[0]["problems"][0]


async def test_an_fsync_that_has_not_been_started_is_invisible() -> None:
    """The limit of any status check: this reply is all Redis says about it."""
    unsynced = {**GOOD, "aof_current_size": 4096}
    assert await ready().confirm_durable(Scripted(unsynced), 2000) is True


async def test_the_check_runs_again_right_before_the_call() -> None:
    sent = []

    async def mutate(**kwargs):
        sent.append(kwargs)
        return "answer"

    inner = SimpleNamespace(mutate=mutate, connector_identity="x")
    barrier = ready()
    healthy = barrier.guard(inner, Scripted(GOOD), 2000)
    assert healthy.connector_identity == "x"
    assert await healthy.mutate(dispatch=1) == "answer"
    broken = barrier.guard(inner, Scripted({**GOOD, "aof_last_write_status": "err"}), 2000)
    with pytest.raises(PersistenceProblemReported, match="aof_last_write_status"):
        await broken.mutate(dispatch=2)
    assert sent == [{"dispatch": 1}]
    assert [r["at"] for r in barrier.records] == ["send", "send"]


async def test_it_refuses_to_answer_before_startup_validation() -> None:
    with pytest.raises(DurabilityCapabilityError):
        await StatusCheckBarrier().confirm_durable(Scripted(GOOD), 2000)


def test_it_never_asks_whether_the_write_is_on_disk() -> None:
    source = inspect.getsource(StatusCheckBarrier)
    assert "WAITAOF" not in source and "execute_command" not in source


async def _validated(redis_client) -> StatusCheckBarrier:
    barrier = StatusCheckBarrier()
    try:
        await barrier.validate_startup(redis_client)
    except DurabilityCapabilityError:
        pytest.skip("this Redis cannot prove WAITAOF support")
    return barrier


async def test_a_real_healthy_redis_reports_every_field_and_passes(redis_client) -> None:
    barrier = await _validated(redis_client)
    await redis_client.set("aep:test:b3c", "x", ex=60)
    assert await barrier.confirm_durable(redis_client, 2000) is True
    assert None not in barrier.records[0]["seen"].values()


async def test_the_offset_that_reached_the_disk_is_in_no_info_field(redis_client) -> None:
    """If a later Redis publishes it, a stronger status check becomes possible."""
    await _validated(redis_client)
    everything = await redis_client.info("everything")
    assert [name for name in everything if "fsync" in name] == [
        "aof_pending_bio_fsync", "aof_delayed_fsync"]
