"""B3c: B3, and dispatch is withheld if Redis reports a persistence problem.

The cheaper alternative to the barrier: read ``INFO persistence`` before the call
instead of waiting for ``WAITAOF``. Registered in
``reports/phase-report-104-status-check-prediction-2026-12-24.md``. Like B3 it is
``WriteAheadRunner`` with another barrier object, and it keeps the same startup
validation and the same dispatch authorization.

It is meant to be the strongest check that never waits for a *future* fsync:

* **Every field that can report a problem is read**, not only
  ``aof_last_write_status`` (:data:`HEALTHY`). A field that is missing, or an
  ``INFO`` that fails, withholds.
* **``aof_delayed_fsync`` must not have risen** since the execution started. Redis
  counts there each time it stopped waiting for a slow fsync.
* **Work in flight is waited for** (:data:`PENDING`), up to the barrier's own time
  limit. A status that is ``ok`` while an fsync is still running says nothing yet.
* **After that, the status is read once more.** ``INFO`` reads the fsync status
  before it counts the pending jobs, so one reply can say ``ok`` and "nothing
  pending" about an fsync that failed in between.
* **It runs twice**: where the barrier runs, and again right before the call.

What it cannot see: an fsync that has not been started. In Redis 7.2.5 the offset
that has reached the disk (``fsynced_reploff``) is in no ``INFO`` field. Only
``WAITAOF`` answers from it. A check that waits for the next fsync would be a
barrier again, at the barrier's cost.
"""

from __future__ import annotations

import asyncio
import time
from typing import Any, Mapping

from aep_core.core.durability import (
    DurabilityCapabilityError,
    RealWaitAofDurabilityBarrier,
    RedisDurabilityCapabilities,
)

from experiments.baselines.contract import SystemId

SYSTEM = SystemId.B3C_INTENT_STATUS_CHECK

#: Field of ``INFO persistence`` -> the only value that is not a problem.
HEALTHY: Mapping[str, Any] = {
    "aof_last_write_status": "ok",  # the last AOF write AND the last background fsync
    "aof_enabled": 1,
    "loading": 0,
    "async_loading": 0,
    "aof_last_bgrewrite_status": "ok",
    "rdb_last_bgsave_status": "ok",
}
#: Work that is under way. Not a problem in itself: waited for, within a limit.
PENDING = ("aof_buffer_length", "aof_pending_bio_fsync")
#: Counts the times Redis gave up waiting for a slow fsync.
DELAYED = "aof_delayed_fsync"
POLL_SECONDS = 0.001


class PersistenceProblemReported(RuntimeError):
    """The call was withheld because of what Redis said about its persistence."""


def problems_in(info: Mapping[str, Any], delayed_before: Any) -> list[str]:
    """What this ``INFO persistence`` reply reports as wrong. Missing is wrong."""
    problems = [f"{name}={info.get(name)!r}" for name, good in HEALTHY.items()
                if info.get(name) != good]
    problems += [f"{name}={info.get(name)!r}" for name in PENDING
                 if type(info.get(name)) is not int]
    if type(info.get(DELAYED)) is not int or info[DELAYED] != delayed_before:
        problems.append(f"{DELAYED}={info.get(DELAYED)!r}, was {delayed_before!r}")
    return problems


class StatusCheckBarrier:
    """In the barrier's place: asks Redis how it is, not whether the intent is safe."""

    test_only = False

    def __init__(self) -> None:
        self._delegate = RealWaitAofDurabilityBarrier()
        self._delayed_before: Any = None
        self._startup_validated = False
        #: One entry per check: where, what was read, and what was wrong.
        self.records: list[dict[str, Any]] = []

    async def validate_startup(self, redis_client: Any) -> RedisDurabilityCapabilities:
        capabilities = await self._delegate.validate_startup(redis_client)
        self._delayed_before = (await redis_client.info("persistence")).get(DELAYED)
        self._startup_validated = True
        return capabilities

    async def confirm_durable(self, connection: Any, timeout_ms: int) -> bool:
        return not await self.check(connection, timeout_ms, at="barrier")

    async def check(self, redis_client: Any, timeout_ms: int, *, at: str) -> list[str]:
        """Read the status until nothing is in flight. Returns the problems."""
        if type(timeout_ms) is not int or timeout_ms <= 0:
            raise ValueError("durability timeout_ms must be a positive integer")
        if not self._startup_validated:
            raise DurabilityCapabilityError(
                "durability startup validation has not succeeded")
        began = time.monotonic()
        reads = quiet = 0
        info: Mapping[str, Any] = {}
        while True:
            try:
                info = await redis_client.info("persistence")
            except Exception as error:  # noqa: BLE001 -- no answer is a problem
                problems = [f"INFO failed: {type(error).__name__}"]
                break
            reads += 1
            if problems := problems_in(info, self._delayed_before):
                break
            quiet = 0 if any(info[name] for name in PENDING) else quiet + 1
            if quiet == 2:
                break
            if not quiet:
                if time.monotonic() - began > timeout_ms / 1000:
                    problems = [f"still in flight after {timeout_ms} ms"]
                    break
                await asyncio.sleep(POLL_SECONDS)
        self.records.append({
            "at": at, "problems": problems, "reads": reads,
            "ms": round((time.monotonic() - began) * 1000, 3),
            "seen": {name: info.get(name) for name in (*HEALTHY, *PENDING, DELAYED)}})
        return problems

    def guard(self, connector: Any, redis_client: Any, timeout_ms: int
              ) -> "StatusCheckedConnector":
        """The connector, with the same check once more right before each call."""
        return StatusCheckedConnector(self, connector, redis_client, timeout_ms)


class StatusCheckedConnector:
    """Checks, then hands over to the real connector. Everything else is delegated."""

    def __init__(self, barrier: StatusCheckBarrier, connector: Any, redis_client: Any,
                 timeout_ms: int) -> None:
        self._barrier, self._connector = barrier, connector
        self._redis, self._timeout_ms = redis_client, timeout_ms

    def __getattr__(self, name: str) -> Any:
        return getattr(self._connector, name)

    async def mutate(self, **kwargs: Any) -> Any:
        if problems := await self._barrier.check(self._redis, self._timeout_ms, at="send"):
            raise PersistenceProblemReported("; ".join(problems))
        return await self._connector.mutate(**kwargs)
