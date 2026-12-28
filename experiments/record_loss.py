r"""The record-loss cell: every execution loses its intent record.

Registration: ``reports/phase-report-107-reviewer-baselines-prediction-2026-12-28.md``.
Started by ``scripts/record_loss_device.py``, which holds the only root
privilege and answers six fixed words (build, arm, sham, probe, cycle, remove).
Everything in this file runs as an ordinary user.

This is the fifth collection. It asks whether B3 still loses effects when Redis runs
with ``appendfsync always``, and has two arms: B3 as before, and B3 on such a Redis.
The four before it are in ``reports/raw/record-loss*``. Nothing is pooled.

**One execution, one device, one fault.** Each execution gets a new filesystem
and a new Redis. The device starts failing writes at the checkpoint just before
the intent is written, and the protocol does not continue until a direct write
has been refused. When the execution has ended, and at least ``HOLD_SECONDS``
after the switch, Redis is killed, the filesystem is unmounted and remounted,
Redis restarts, recovery runs, and only then is the outcome read.

**The arms are one code path.** An arm is a system and a Redis setting; nothing here
branches on the arm. ``build_system`` turns the system into the barrier. A barrier that
keeps ``records`` of what it read has them copied to the log.

**The canary is written only under ``everysec``.** Under ``always`` Redis exits at the
first write that it cannot sync. A canary before the intent would be that write, and
the protocol would never be tested.

**Exposure is judged without the outcome.** :func:`exposure_failures` reads only
device, Redis and ledger-placement evidence. It is given neither the arm nor
whether an effect was applied. Under ``always`` it also does not judge whether Redis
accepted the intent or how Redis ended: that is what this collection asks, and a rule
that demanded it would drop the executions that could refute the prediction.

**A suspension stops the session.** :class:`HostClock` looks at the clocks before and
after every execution, and at nothing else.
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import itertools
import json
import os
import platform
import secrets
import socket
import sqlite3
import subprocess
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

from redis.asyncio import Redis
from redis.exceptions import ConnectionError as RedisConnectionError

from aep_core.core.intents import IntentLedgerStore
from aep_core.core.locks import DistributedLockManager
from aep_core.core.storage import RedisStorageAdapter

from experiments.harness.composition import (
    build_connector,
    build_recovery_service,
    build_system,
    classify_execution,
    seed_execution_state,
)
from experiments.harness.config import RunConfig
from experiments.harness.events import EventLog, merge_event_shards
from experiments.harness.injector import (
    HAS_SIGKILL,
    DurabilityAckObserver,
    TransmissionObserver,
    compose_injectors,
)
from experiments.harness.runner import PENDING_STATUSES, execution_status
from experiments.harness.workload import (
    index_by_execution_id,
    plan_workload,
    request_for,
)
from experiments.mock_api.supervisor import render_config, start_mock_api
from experiments.run_matrix import FAULTS

REPO = Path(__file__).resolve().parents[1]
REGISTRATION = "reports/phase-report-107-reviewer-baselines-prediction-2026-12-28.md"
RESULTS_ROOT = "reports/raw/record-loss-v5-2026-12-28"
#: Where the root part, unchanged since phase 104, writes its log.
SCRATCH = REPO / ".scratch" / "phase-104"
CONF = REPO / "redis" / "phase2.conf"
TEMPLATE = REPO / "experiments" / "configs" / "matrix.yaml"

ALWAYS_ARM = "B3_APPENDFSYNC_ALWAYS"
ARMS = ("B3_INTENT_NO_BARRIER", ALWAYS_ARM)
EVERYSEC, ALWAYS = "everysec", "always"
SEED = 20260806
RUNS_PER_ARM = 30
EXECUTIONS_PER_RUN = 10
TARGET_EXPOSED = RUNS_PER_ARM * EXECUTIONS_PER_RUN
#: More failed deliveries than this in any arm stops the collection.
MAX_FAILED_PER_ARM = 30
#: Redis is killed no earlier than this after the switch, in every arm.
HOLD_SECONDS = 3.0
#: The wall clock may move this far against the monotonic clock before the session stops.
MAX_CLOCK_JUMP_SECONDS = 1.0

#: The names the control script uses, so its cleanup and leftover checks apply.
CONTAINER = "aep-p96-redis"
IMAGE = ("redis:7.2.5-alpine@sha256:"
         "6aaf3f5e6bc8a592fbfe2cccf19eb36d27c39d12dab4f4b01556b7449e7b1f44")
REDIS_PORT = 6397
PROVIDER_PORT = 18097
REDIS_URL = f"redis://127.0.0.1:{REDIS_PORT}/15"

BASELINE_KEY = "aep:harness:record-loss:baseline"
CANARY_KEY = "aep:harness:record-loss:canary"
#: The status every intent is written with. It finds the intent itself on disk;
#: the intent's id would not do, because the request vault stores that id before
#: the intent exists. A device holds one execution, so no other intent can match.
RECORD_TOKEN = "ABOUT_TO_FIRE"

#: What must be committed and unmodified before a collection may start.
FROZEN_PATHS = (REGISTRATION, "aep_core", "experiments", "redis/phase2.conf",
                "scripts/record_loss_device.py", "scripts/control_record_loss.py",
                "scripts/analyse_record_loss.py",
                "scripts/analyse_record_loss_always.py", "scripts/check_prereg_order.py",
                "reports/prereg-blobs.json")


class InstrumentError(Exception):
    """The instrument, not the protocol, failed. A failed delivery."""


class Stopped(Exception):
    """The session cannot continue. What was collected is kept."""


# ------------------------------------------------------------ a suspended computer


class HostClock:
    """Notices that the computer was suspended.

    The monotonic clock stands still then, and the wall clock is ahead afterwards. A
    wall clock that somebody set looks the same, so the message names both.
    """

    def __init__(self) -> None:
        self.jumps: list[dict[str, Any]] = []
        self._ahead, self._looked = self._read()

    @staticmethod
    def _read() -> tuple[float, float]:
        wall = time.time()
        return wall - time.monotonic(), wall

    def look(self) -> None:
        """Note a jump since the last one, or since the session began."""
        ahead, wall = self._read()
        if abs(ahead - self._ahead) > MAX_CLOCK_JUMP_SECONDS:
            self.jumps.append({"seconds": round(ahead - self._ahead, 1),
                               "after": _utc(self._looked), "before": _utc(wall)})
            self._ahead = ahead
        self._looked = wall

    def __str__(self) -> str:
        return "the computer was suspended, or its clock was set: " + ", ".join(
            f"{j['seconds']} s between {j['after']} and {j['before']}" for j in self.jumps)

    def stop_if_suspended(self) -> None:
        self.look()
        if self.jumps:
            raise Stopped(str(self))


def _utc(seconds: float) -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(seconds))


# --------------------------------------------------------- the privileged half


class SocketDevice:
    """The six words, asked over the socket the root process opened."""

    def __init__(self, fd: int) -> None:
        self._socket = socket.socket(fileno=fd)
        self._lines = self._socket.makefile("r", encoding="utf-8")

    def _ask(self, word: str) -> dict[str, Any]:
        try:
            self._socket.sendall(word.encode() + b"\n")
            line = self._lines.readline()
        except OSError as error:
            raise Stopped(f"the device process is gone: {error}") from None
        if not line:
            raise Stopped("the device process is gone")
        reply = json.loads(line)
        if "error" in reply:
            raise InstrumentError(reply["error"])
        return reply

    def build(self) -> dict[str, Any]:
        return self._ask("build")

    def arm(self) -> dict[str, Any]:
        return self._ask("arm")

    def sham(self) -> dict[str, Any]:
        return self._ask("sham")

    def probe(self) -> dict[str, Any]:
        return self._ask("probe")

    def cycle(self) -> dict[str, Any]:
        return self._ask("cycle")

    def remove(self) -> dict[str, Any]:
        return self._ask("remove")


# ------------------------------------------------------------------- our Redis


def docker(*argv: str, timeout: float = 60) -> str:
    try:
        done = subprocess.run(["docker", *argv], capture_output=True, text=True,
                              timeout=timeout)
    except (OSError, subprocess.TimeoutExpired) as error:
        raise InstrumentError(f"docker {argv[0]}: {error}") from None
    if done.returncode != 0:
        raise InstrumentError(f"docker {argv[0]}: {done.stderr.strip()[-300:]}")
    return done.stdout.strip()


class RedisBox:
    """One container whose data directory is on the device under test.

    Runs as this user, so the append-only files can be read without root.
    """

    def __init__(self, data: Path, appendfsync: str = EVERYSEC) -> None:
        self.data, self.appendfsync = data, appendfsync

    def create(self) -> None:
        # The file says everysec. Without the option this is the command of before.
        option = [] if self.appendfsync == EVERYSEC else ["--appendfsync", self.appendfsync]
        docker("create", "--pull", "never", "--name", CONTAINER, "--restart", "no",
               "--user", f"{os.getuid()}:{os.getgid()}",
               "--publish", f"127.0.0.1:{REDIS_PORT}:6379",
               "--mount", f"type=bind,src={self.data},dst=/data",
               "--mount", f"type=bind,src={CONF},"
                          "dst=/usr/local/etc/redis/redis.conf,readonly",
               IMAGE, "redis-server", "/usr/local/etc/redis/redis.conf", *option)

    async def start(self) -> Redis:
        await asyncio.to_thread(docker, "start", CONTAINER)
        client = Redis.from_url(REDIS_URL, decode_responses=True)
        deadline = time.monotonic() + 30
        while True:
            try:
                await client.ping()
                break
            except Exception as error:  # noqa: BLE001 -- still starting
                if time.monotonic() > deadline:
                    await client.aclose()
                    raise InstrumentError(f"Redis did not start: {error}") from None
                await asyncio.sleep(0.05)
        inside = await asyncio.to_thread(
            docker, "exec", CONTAINER, "stat", "-c", "%d", "/data")
        if inside != str(os.stat(self.data).st_dev):
            await client.aclose()
            raise InstrumentError("Redis is not writing to the device under test")
        return client

    def state(self) -> dict[str, str]:
        text = docker("inspect", "-f",
                      "{{.Id}} {{.State.StartedAt}} {{.State.Running}} "
                      "{{.State.ExitCode}}", CONTAINER)
        return dict(zip(("id", "started_at", "running", "exit_code"), text.split()))

    def kill(self) -> dict[str, str]:
        docker("kill", "-s", "KILL", CONTAINER)
        deadline = time.monotonic() + 20
        while (state := self.state())["running"] != "false":
            if time.monotonic() > deadline:
                raise InstrumentError("Redis did not stop")
            time.sleep(0.05)
        return state

    def last_words(self) -> list[str]:
        """What Redis logged about its append-only file as it ended, if anything."""
        try:
            done = subprocess.run(["docker", "logs", "--tail", "40", CONTAINER],
                                  capture_output=True, text=True, timeout=60)
        except (OSError, subprocess.TimeoutExpired) as error:
            raise InstrumentError(f"docker logs: {error}") from None
        return [line for line in (done.stdout + done.stderr).splitlines()
                if "Exiting" in line or "AOF" in line]

    def on_disk(self, token: str) -> bool:
        """Is ``token`` in any append-only file on the remounted filesystem?"""
        files = [f for f in (self.data / "appendonlydir").iterdir() if f.is_file()]
        if not files:
            raise InstrumentError("no append-only files after the remount")
        return any(token.encode() in f.read_bytes() for f in files)


def devices_under(path: Path) -> list[str]:
    """Every block device that holds ``path``, down to the physical one."""
    number = os.stat(path).st_dev
    found, queue = [], [f"{os.major(number)}:{os.minor(number)}"]
    while queue:
        device = queue.pop()
        found.append(device)
        for below in Path("/sys/dev/block", device, "slaves").glob("*/dev"):
            queue.append(below.read_text().strip())
    return found


def fsynced_write(path: Path) -> bool:
    """Does a write beside the ledger still reach its disk?"""
    try:
        with path.open("wb") as handle:
            handle.write(b"x")
            handle.flush()
            os.fsync(handle.fileno())
        path.unlink()
        return True
    except OSError:
        return False


# ------------------------------------------------------------------- the fault


@dataclass
class FaultPoint:
    """Throws the switch just before the intent is written, for every arm."""

    switch: Callable[[], dict[str, Any]]
    wanted: str
    write_canary: Callable[[], Any] | None
    evidence: dict[str, Any]
    switched_at: float | None = field(default=None, init=False)

    def enter_execution(self, execution_id: str) -> None:
        return None

    async def checkpoint(self, point: Any) -> None:
        if point.name == "DURING_INTENT_CAS" and self.switched_at is None:
            reply = self.switch()  # blocks the protocol on purpose
            self.switched_at = time.monotonic()
            self.evidence.update(probe_before=reply["before"],
                                 probe_after_switch=reply["after"])
            if (reply["before"], reply["after"]) != ("written", self.wanted):
                raise InstrumentError(f"the switch did not take effect: {reply}")
            if self.write_canary is not None:
                self.evidence["canary_accepted"] = bool(await self.write_canary())
        elif point.name == "AFTER_INTENT_CAS_BEFORE_DURABILITY_BARRIER":
            self.evidence["record_accepted"] = True


#: evidence field -> (value when writes fail, value when they pass, what it means)
EXPECTED = {
    "settings": ("yes everysec", "yes everysec", "Redis settings differ"),
    "probe_before": ("written", "written", "the device refused writes before the switch"),
    "probe_after_switch": ("EIO", "written", "the switch did not take effect"),
    "canary_accepted": (True, True, "Redis refused the canary"),
    "record_accepted": (True, True, "the intent was never written"),
    "record_in_memory": (True, True, "Redis did not hold the intent before the kill"),
    "canary_in_memory": (True, True, "Redis did not hold the canary before the kill"),
    "probe_before_kill": ("EIO", "written", "the switch did not last until the kill"),
    "ledger_write_ok": (True, True, "a write beside the ledger failed"),
    "exit_code": ("137", "137", "Redis was not killed with SIGKILL"),
    "same_container": (True, True, "a different container was restarted"),
    "restarted": (True, True, "Redis was not restarted"),
    "block_after": ("A", "C", "the probe block does not match the switch"),
    "probe_restored": ("written", "written", "the device was not restored"),
    "baseline_on_disk": (True, True, "the durable baseline is missing on disk"),
    "baseline_after": (True, True, "the durable baseline is gone after the restart"),
    "canary_on_disk": (False, True, "the canary is wrong on disk"),
    "canary_after": (False, True, "the canary is wrong after the restart"),
    "record_on_disk": (False, True, "the intent is wrong on disk"),
    "record_after": (False, True, "the intent is wrong after the restart"),
}


#: Must have been observed, and is reported, but does not decide the exposure.
REPORTED = "reported"

#: The same table for a Redis with ``appendfsync always``. There is no canary. With the
#: fault, what Redis did with the intent and how it ended are results; without it, Redis
#: must behave as in the other arm.
EXPECTED_ALWAYS = {
    **{name: row for name, row in EXPECTED.items() if not name.startswith("canary_")},
    "settings": ("yes always", "yes always", "Redis settings differ"),
    "record_accepted": (REPORTED, True, "the intent was never written"),
    "record_in_memory": (REPORTED, True, "Redis did not hold the intent before the kill"),
    "exit_code": (REPORTED, "137", "Redis was not killed with SIGKILL"),
}


def expected_for(evidence: dict[str, Any]) -> dict[str, tuple]:
    """The table for this Redis setting. The first four collections do not name one."""
    return EXPECTED_ALWAYS if evidence.get("appendfsync") == ALWAYS else EXPECTED


def as_wanted(seen: Any, wanted: Any) -> bool:
    return seen is not None if wanted == REPORTED else seen == wanted


def exposure_failures(evidence: dict[str, Any]) -> list[str]:
    """Why this execution was not exposed as intended. Empty means it was.

    A missing field is a failure: what was not observed did not happen.
    """
    column = 0 if evidence.get("armed") is True else 1
    if evidence.get("error"):  # everything after it is missing; one reason is enough
        return [f"instrument error: {evidence['error']}"]
    problems = [
        f"{name}: {meaning} (saw {evidence.get(name)!r}, wanted {wanted[column]!r})"
        for name, (*wanted, meaning) in expected_for(evidence).items()
        if not as_wanted(evidence.get(name), wanted[column])
    ]
    fault, ledger = evidence.get("fault_device"), evidence.get("ledger_devices")
    if not fault or not ledger or fault in ledger:
        problems.append(f"the ledger is not shown to be off the failing device "
                        f"(ledger {ledger}, fault {fault})")
    return problems


# --------------------------------------------------------------- one execution


def composition_of(system: Any) -> dict[str, str]:
    """What the protocol object is made of. The analysis says what may differ."""
    runner = system.runner
    parts = {name: type(value).__name__ for name, value in vars(runner).items()}
    return {**parts, "runner": type(runner).__name__, "policy": repr(runner.policy),
            "mode": runner.mode.value}


async def intents_of(client: Redis, execution_id: str) -> list[str]:
    state = await IntentLedgerStore(client).get_execution(execution_id)
    return sorted(state.intent_ledger) if state is not None else []


async def run_execution(config: RunConfig, item, *, armed: bool, device,
                        log: EventLog, appendfsync: str = EVERYSEC) -> dict[str, Any]:
    """One fresh device, one protocol execution, one kill, one remount."""
    evidence: dict[str, Any] = {"armed": armed, "execution_id": item.execution_id,
                                "appendfsync": appendfsync}
    began = time.monotonic()
    try:
        await _exposed_execution(config, item, armed, device, log, evidence)
    except Stopped:
        raise
    except Exception as error:  # noqa: BLE001 -- recorded as a failed delivery
        evidence["error"] = f"{type(error).__name__}: {error}"
    left = (await asyncio.to_thread(device.remove))["left"]
    evidence["seconds"] = round(time.monotonic() - began, 3)
    log.emit("exposure_evidence", evidence=evidence)
    if left:
        raise Stopped(f"the device could not be removed: {left}")
    return evidence


async def _exposed_execution(config, item, armed, device, log, evidence) -> None:
    built = await asyncio.to_thread(device.build)
    evidence["fault_device"] = built["device"]
    evidence["ledger_devices"] = devices_under(config.results_dir)
    box = RedisBox(Path(built["mountpoint"]) / "redis", evidence["appendfsync"])
    await asyncio.to_thread(box.create)
    client = await box.start()
    baseline, canary = secrets.token_hex(12), secrets.token_hex(12)
    with_canary = evidence["appendfsync"] == EVERYSEC
    connector = None
    try:
        settings = await client.config_get("appendonly", "appendfsync")
        evidence["settings"] = f"{settings['appendonly']} {settings['appendfsync']}"
        locks = DistributedLockManager(client)
        await seed_execution_state(storage_adapter=RedisStorageAdapter(client),
                                   lock_manager=locks, execution_id=item.execution_id)
        # The log is sequential: once the baseline is durable, so is the seed.
        async with client.client() as pinned:
            await pinned.set(BASELINE_KEY, baseline)
            if (await pinned.execute_command("WAITAOF", 1, 0, 3000))[0] != 1:
                raise InstrumentError("the baseline did not become durable")

        async def write_canary() -> bool:
            return await client.set(CANARY_KEY, canary)

        fault = FaultPoint(switch=device.arm if armed else device.sham,
                           wanted="EIO" if armed else "written",
                           write_canary=write_canary if with_canary else None,
                           evidence=evidence)
        injector = compose_injectors(fault, DurabilityAckObserver(emit=log.emit))
        injector.enter_execution(item.execution_id)
        connector = TransmissionObserver(
            connector=build_connector(
                config, items=index_by_execution_id(plan_workload(config))),
            emit=log.emit)
        system = build_system(config, redis_client=client, lock_manager=locks,
                              connector=connector, crash_injector=injector)
        log.emit("composition", execution_id=item.execution_id,
                 parts=composition_of(system))
        log.emit("execution_started", execution_id=item.execution_id,
                 execution_index=item.execution_index)
        try:
            resolved = await system.execute(
                execution_id=item.execution_id, step_id=item.step_id,
                request=request_for(item))
            log.emit("execution_returned", execution_id=item.execution_id,
                     status=resolved.status)
        except InstrumentError:
            raise
        except Exception as error:  # noqa: BLE001 -- the protocol's own refusal
            log.emit("execution_failed", execution_id=item.execution_id,
                     failure_class=type(error).__name__, message=str(error)[:300])
        if fault.switched_at is None:
            raise InstrumentError("the execution never reached the intent write")
        evidence.setdefault("record_accepted", False)
        checks = getattr(system.barrier, "records", None)
        if checks is not None:
            log.emit("status_checks", execution_id=item.execution_id, checks=checks)
            if not checks:
                raise InstrumentError("the status check never ran")
            if not armed and (found := [p for c in checks for p in c["problems"]]):
                raise InstrumentError(f"the status check fails on a healthy disk: {found}")
        await asyncio.sleep(max(0.0, fault.switched_at + HOLD_SECONDS - time.monotonic()))

        first = await asyncio.to_thread(box.state)
        evidence["ended_by_itself"] = first["running"] == "false"
        if evidence["ended_by_itself"]:
            evidence["record_in_memory"] = False  # there is no memory left
            evidence["last_words"] = await asyncio.to_thread(box.last_words)
        else:
            intents = await intents_of(client, item.execution_id)
            evidence["record_in_memory"] = len(intents) == 1
            if with_canary:
                evidence["canary_in_memory"] = await client.get(CANARY_KEY) == canary
            evidence["aof_status"] = {
                key: value for key, value in (await client.info("persistence")).items()
                if key in ("aof_last_write_status", "aof_pending_bio_fsync")}
        evidence["ledger_write_ok"] = fsynced_write(config.results_dir / ".ledger-probe")
        evidence["probe_before_kill"] = (await asyncio.to_thread(device.probe))["probe"]
        evidence["killed_after_seconds"] = round(time.monotonic() - fault.switched_at, 3)
        ended = first if evidence["ended_by_itself"] else await asyncio.to_thread(box.kill)
        evidence["exit_code"] = ended["exit_code"]
    finally:
        if connector is not None:
            await connector.aclose()
        await client.aclose()

    after = await asyncio.to_thread(device.cycle)
    evidence["block_after"], evidence["probe_restored"] = after["block"], after["restored"]
    # For the reader. The device had to close either way, so nothing judges this.
    evidence["mount_copies_detached"] = after.get("held_by")
    evidence["baseline_on_disk"] = box.on_disk(baseline)
    if with_canary:
        evidence["canary_on_disk"] = box.on_disk(canary)
    evidence["record_on_disk"] = box.on_disk(RECORD_TOKEN)

    client = await box.start()
    try:
        second = await asyncio.to_thread(box.state)
        evidence["same_container"] = second["id"] == first["id"]
        evidence["restarted"] = second["started_at"] != first["started_at"]
        evidence["baseline_after"] = await client.get(BASELINE_KEY) == baseline
        if with_canary:
            evidence["canary_after"] = await client.get(CANARY_KEY) == canary
        evidence["record_after"] = bool(await intents_of(client, item.execution_id))
        await recover(config, client, item.execution_id, log)
        outcome = await classify_execution(config, client, item.execution_id)
        log.emit("final_classification", execution_id=item.execution_id,
                 status=outcome.status, outcome_class=outcome.outcome_class.value,
                 system=config.system.value, intent_id=outcome.intent_id,
                 dispatch_attempts=connector.transmissions)
    finally:
        await client.aclose()


async def recover(config: RunConfig, client: Redis, execution_id: str,
                  log: EventLog) -> None:
    """Recovery on the restarted store: at least one pass, then until settled."""
    connector = build_connector(
        config, items=index_by_execution_id(plan_workload(config)), role="recovery")
    try:
        service = build_recovery_service(
            config, redis_client=client, lock_manager=DistributedLockManager(client),
            connector=connector)
        deadline = time.monotonic() + config.recovery_deadline_seconds
        passes = 0
        while True:
            results = await service.scan_once()
            passes += 1
            if service.last_scan_failures:
                raise InstrumentError(f"recovery failed: {service.last_scan_failures}")
            status = await execution_status(IntentLedgerStore(client), execution_id)
            if status not in PENDING_STATUSES or time.monotonic() > deadline:
                break
            await asyncio.sleep(config.recovery_pass_interval_seconds)
        log.emit("recovery_finished", execution_id=execution_id, passes=passes,
                 resolutions=len(results), status=status)
    finally:
        await connector.aclose()


# --------------------------------------------------------------------- one run


def run_seed(run_id: str) -> int:
    digest = hashlib.sha256(f"{SEED}|{run_id}".encode()).digest()
    return int.from_bytes(digest[:4], "big") & 0x7FFFFFFF


def system_and_setting(arm: str) -> tuple[str, str]:
    """What an arm stands for: the system under test, and Redis's ``appendfsync``."""
    return ("B3_INTENT_NO_BARRIER", ALWAYS) if arm == ALWAYS_ARM else (arm, EVERYSEC)


def run_config(root: Path, arm: str, run_id: str, executions: int) -> RunConfig:
    """One arm's configuration. The arms differ in ``system`` or in the Redis setting,
    which is not part of it, and in where their files go; the shared ``run_id`` gives
    them the same workload."""
    return RunConfig(
        run_id=run_id, seed=run_seed(run_id), system=system_and_setting(arm)[0], workers=1,
        executions_per_worker=executions, endpoint="ledger_postings",
        crash_probability=0.0, redis_url=REDIS_URL, redis_container=CONTAINER,
        results_root=str(root / arm.lower()),
        mock_api_config_path=str(root / arm.lower() / run_id / "mock-api.yaml"),
        mock_api_base_url=f"http://127.0.0.1:{PROVIDER_PORT}")


def seal_ledger(path: Path) -> None:
    """Fold the ledger's write-ahead log into the ledger file.

    The provider leaves every row in ``-wal``, which git ignores: without this,
    the ledger that gets committed holds no table at all.
    """
    connection = sqlite3.connect(f"file:{path}?mode=rw", uri=True)
    try:
        mode = connection.execute("PRAGMA journal_mode=DELETE").fetchone()[0]
    finally:
        connection.close()
    if mode != "delete":
        raise RuntimeError(f"{path} is still in {mode} mode")


async def run_arm(root: Path, arm: str, run_id: str, *, executions: int, armed: bool,
                  device, clock: HostClock) -> list[dict[str, Any]]:
    """One run: its own provider, its own ledger, one device per execution."""
    config = run_config(root, arm, run_id, executions)
    appendfsync = system_and_setting(arm)[1]
    config.results_dir.mkdir(parents=True)
    render_config(TEMPLATE, config.mock_api_config_path,
                  ledger_path=config.results_dir / "ground_truth.sqlite3",
                  seed=config.seed, pair_seed=config.seed, fault_overrides=FAULTS)
    provider = start_mock_api(config.mock_api_config_path, port=PROVIDER_PORT,
                              log_path=config.results_dir / "mock-api.txt")
    plan = plan_workload(config)
    collected: list[dict[str, Any]] = []
    log = EventLog(config.results_dir / "events-runner.jsonl", run_id=run_id,
                   source="runner")
    try:
        log.emit("run_started", run_config=config.echo(),
                 mock_api_config=provider.config.echo(),
                 workload={"items": [item.echo() for item in plan]},
                 environment={"platform": platform.platform(),
                              "has_sigkill": HAS_SIGKILL},
                 hold_seconds=HOLD_SECONDS, appendfsync=appendfsync)
        for item in plan:
            clock.stop_if_suspended()
            evidence = await run_execution(config, item, armed=armed, device=device,
                                           log=log, appendfsync=appendfsync)
            collected.append(evidence)
            problems = exposure_failures(evidence)
            # No duration here: a long one would show that a call was sent.
            print(f"  {run_id} {arm:<23} {item.execution_index + 1}/{executions} "
                  + ("delivered" if not problems else "FAILED: " + "; ".join(problems)),
                  flush=True)
            clock.stop_if_suspended()
    finally:
        log.emit("run_finished")
        log.close()
        provider.stop()
        merge_event_shards(config.results_dir)
        seal_ledger(config.results_dir / "ground_truth.sqlite3")
    return collected


# ----------------------------------------------------------------- the session


def arm_order(run_id: str) -> tuple[str, ...]:
    """The order of the arms in this round: fixed in advance by the seed."""
    orders = list(itertools.permutations(ARMS))
    digest = hashlib.sha256(f"{SEED}|order|{run_id}".encode()).digest()
    return orders[int.from_bytes(digest[:4], "big") % len(orders)]


async def session(device, root: Path, *, mode: str, rounds: int, executions: int,
                  manifest: dict[str, Any]) -> bool:
    """Sham, then the exposed rounds, then make-up rounds if needed, then sham.

    A round is one run of every arm, with the same workload.

    A failed delivery is never replaced silently: it stays on disk, it is counted,
    and its make-up run is a separate, labeled round.
    """
    exposed = dict.fromkeys(ARMS, 0)
    failed = dict.fromkeys(ARMS, 0)
    target = rounds * executions
    clock = HostClock()
    manifest.update(mode=mode, arms=list(ARMS), target_exposed=target, runs=[],
                    status="running", clock_jumps=clock.jumps)

    def save() -> None:
        manifest.update(exposed=exposed, failed=failed)
        (root / "manifest.json").write_text(
            json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    async def one_round(run_id: str, kind: str, count: int) -> None:
        for arm in arm_order(run_id):
            manifest["runs"].append({"run_id": run_id, "arm": arm, "kind": kind,
                                     "directory": f"{arm.lower()}/{run_id}",
                                     "executions": count})
            save()
            for evidence in await run_arm(root, arm, run_id, executions=count,
                                          armed=kind != "sham", device=device,
                                          clock=clock):
                problems = exposure_failures(evidence)
                if kind == "sham":
                    if problems:
                        raise Stopped(f"the control without a fault failed: {problems}")
                    continue
                (failed if problems else exposed)[arm] += 1
            save()
            if failed[arm] > MAX_FAILED_PER_ARM or (
                    mode != "collect" and failed[arm]):
                raise Stopped(f"{failed[arm]} failed deliveries in {arm}")

    root.mkdir(parents=True)
    save()
    try:
        await one_round("sham-start", "sham", 1)
        for number in range(rounds):
            await one_round(f"r{number:02d}", "exposed", executions)
        makeup = 0
        while (short := target - min(exposed.values())) > 0:
            await one_round(f"makeup-{makeup:02d}", "makeup", min(short, executions))
            makeup += 1
        await one_round("sham-end", "sham", 1)
        manifest["status"] = "complete"
    except BaseException as error:  # noqa: BLE001 -- the reason is part of the record
        manifest["status"] = f"stopped: {type(error).__name__}: {error}"
        clock.look()
        if clock.jumps and str(clock) not in manifest["status"]:
            manifest["status"] += f" ({clock})"
        if not isinstance(error, (Stopped, asyncio.CancelledError, KeyboardInterrupt)):
            raise
    finally:
        save()
    print(f"status: {manifest['status']}\nexposed: {exposed}\nfailed deliveries: {failed}")
    return manifest["status"] == "complete"


# ---------------------------------------------- the stress run: no protocol at all

STRESS_CYCLES = 60
#: What a cycle without a protocol can show. The rest is about the intent, the
#: provider's ledger, or settings the smoke run checks.
STRESS_FIELDS = tuple(name for name in EXPECTED
                      if not name.startswith("record_")
                      and name not in ("settings", "ledger_write_ok"))
#: With ``always`` and the fault, Redis must refuse the canary and end by itself, saying
#: why. Here that is demanded: it shows that the arm reaches this path of Redis on the
#: real device, before anything is registered.
STRESS_EXPECTED = {
    EVERYSEC: {name: EXPECTED[name] for name in STRESS_FIELDS},
    ALWAYS: {
        **{name: EXPECTED[name] for name in STRESS_FIELDS},
        "canary_accepted": (False, True, "Redis did not treat the canary as expected"),
        "canary_in_memory": (False, True, "Redis did not hold the canary as expected"),
        "exit_code": ("1", "137", "Redis did not end as expected"),
        "named_the_disk": (True, False, "Redis did not give the expected reason"),
    },
}


def stress_failures(evidence: dict[str, Any]) -> list[str]:
    """Why this cycle does not show that the instrument works. Empty means it does."""
    if evidence.get("error"):
        return [f"instrument error: {evidence['error']}"]
    column = 0 if evidence["armed"] else 1
    expected = STRESS_EXPECTED[evidence["appendfsync"]]
    problems = [f"{name}: {row[2]} (saw {evidence.get(name)!r})"
                for name, row in expected.items() if evidence.get(name) != row[column]]
    for step in ("cycle", "remove"):
        if not evidence.get(f"held_by_at_{step}"):
            problems.append(f"no copy of the mount held the device at {step}: "
                            "this cycle tested nothing")
    if evidence.get("left") != []:
        problems.append(f"left behind: {evidence.get('left')}")
    return problems


async def _bare_cycle(device, armed: bool, evidence: dict[str, Any]) -> None:
    """The device and Redis steps of one execution, without the protocol."""
    built = await asyncio.to_thread(device.build)
    box = RedisBox(Path(built["mountpoint"]) / "redis", evidence["appendfsync"])
    await asyncio.to_thread(box.create)
    client = await box.start()
    baseline, canary = secrets.token_hex(12), secrets.token_hex(12)
    try:
        evidence["setting"] = (await client.config_get("appendfsync"))["appendfsync"]
        if evidence["setting"] != evidence["appendfsync"]:
            raise InstrumentError(f"Redis runs with appendfsync {evidence['setting']}")
        async with client.client() as pinned:
            await pinned.set(BASELINE_KEY, baseline)
            if (await pinned.execute_command("WAITAOF", 1, 0, 3000))[0] != 1:
                raise InstrumentError("the baseline did not become durable")
        reply = await asyncio.to_thread(device.arm if armed else device.sham)
        switched_at = time.monotonic()
        evidence["probe_before"] = reply["before"]
        evidence["probe_after_switch"] = reply["after"]
        try:
            evidence["canary_accepted"] = bool(await client.set(CANARY_KEY, canary))
        except RedisConnectionError:  # Redis ended instead of answering
            evidence["canary_accepted"] = False
        evidence["answered_after_seconds"] = round(time.monotonic() - switched_at, 3)
        await asyncio.sleep(max(0.0, switched_at + HOLD_SECONDS - time.monotonic()))
        first = await asyncio.to_thread(box.state)
        gone = first["running"] == "false"
        evidence["canary_in_memory"] = not gone and await client.get(CANARY_KEY) == canary
        evidence["probe_before_kill"] = (await asyncio.to_thread(device.probe))["probe"]
        evidence["last_words"] = await asyncio.to_thread(box.last_words) if gone else []
        evidence["named_the_disk"] = any(
            "the AOF fsync policy is 'always'" in line for line in evidence["last_words"])
        ended = first if gone else await asyncio.to_thread(box.kill)
        evidence["exit_code"] = ended["exit_code"]
    finally:
        await client.aclose()

    after = await asyncio.to_thread(device.cycle)
    evidence["block_after"], evidence["probe_restored"] = after["block"], after["restored"]
    evidence["held_by_at_cycle"] = after["held_by"]
    evidence["baseline_on_disk"] = box.on_disk(baseline)
    evidence["canary_on_disk"] = box.on_disk(canary)
    client = await box.start()
    try:
        second = await asyncio.to_thread(box.state)
        evidence["same_container"] = second["id"] == first["id"]
        evidence["restarted"] = second["started_at"] != first["started_at"]
        evidence["baseline_after"] = await client.get(BASELINE_KEY) == baseline
        evidence["canary_after"] = await client.get(CANARY_KEY) == canary
    finally:
        await client.aclose()


async def stress(device, root: Path, *, cycles: int, manifest: dict[str, Any]) -> bool:
    """Repeat the device steps, with and without the fault. Stop at the first failure."""
    root.mkdir(parents=True)
    manifest.update(mode="stress", cycles=[], status="running")
    try:
        for number in range(cycles):
            evidence: dict[str, Any] = {
                "armed": number % 2 == 0,
                "appendfsync": (EVERYSEC, ALWAYS)[number // 2 % 2]}
            began = time.monotonic()
            try:
                await _bare_cycle(device, evidence["armed"], evidence)
            except Stopped:
                raise
            except Exception as error:  # noqa: BLE001 -- reported, and the run stops
                evidence["error"] = f"{type(error).__name__}: {error}"
            removed = await asyncio.to_thread(device.remove)
            evidence.update(left=removed["left"], held_by_at_remove=removed["held_by"],
                            seconds=round(time.monotonic() - began, 3))
            manifest["cycles"].append(evidence)
            problems = stress_failures(evidence)
            print(f"  cycle {number + 1:>3}/{cycles} "
                  f"{evidence['appendfsync']:<8} "
                  f"{'fault   ' if evidence['armed'] else 'no fault'} "
                  f"{evidence['seconds']:5.1f}s "
                  + ("ok" if not problems else "FAILED: " + "; ".join(problems)),
                  flush=True)
            if problems:
                raise Stopped(f"cycle {number + 1}: {'; '.join(problems)}")
        manifest["status"] = "complete"
    except Stopped as error:
        manifest["status"] = f"stopped: {error}"
    finally:
        (root / "manifest.json").write_text(
            json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"status: {manifest['status']}")
    return manifest["status"] == "complete"


# --------------------------------------------------------------------- starting


def git(*argv: str) -> str:
    return subprocess.run(["git", "-C", str(REPO), *argv], capture_output=True,
                          text=True, check=True).stdout.strip()


def refuse_unless_registered(root: Path) -> None:
    """A collection starts only from the committed registration and code."""
    from scripts.check_prereg_order import EXPECTED as REGISTERED

    if root.exists():
        raise SystemExit(f"REFUSED: {root} exists. There is one collection.")
    if not git("ls-files", "--", REGISTRATION):
        raise SystemExit(f"REFUSED: {REGISTRATION} is not committed")
    if changed := git("status", "--porcelain", "--", *FROZEN_PATHS):
        raise SystemExit(f"REFUSED: uncommitted changes:\n{changed}")
    cell = REGISTERED.get(RESULTS_ROOT)
    if cell is None or cell.prediction != REGISTRATION:
        raise SystemExit(f"REFUSED: {RESULTS_ROOT} is not registered in "
                         "scripts/check_prereg_order.py")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("mode", choices=("stress", "smoke", "collect"))
    parser.add_argument("--device-fd", type=int, required=True)
    parser.add_argument("--device-log", type=Path, required=True)
    arguments = parser.parse_args(argv)
    if os.geteuid() == 0:
        raise SystemExit("REFUSED: the harness must not run as root")

    if arguments.mode == "collect":
        root, size = REPO / RESULTS_ROOT, (RUNS_PER_ARM, EXECUTIONS_PER_RUN)
        refuse_unless_registered(root)
    else:
        stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
        root, size = SCRATCH / f"{arguments.mode}-{stamp}", (1, 1)
    # The stress run may come before the registration exists or is committed.
    registered = (REPO / REGISTRATION).is_file()
    manifest = {"commit": git("rev-parse", "HEAD"), "registration": REGISTRATION,
                "registration_blob": git("hash-object", REGISTRATION) if registered else None,
                "started_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                "kernel": platform.release(), "image": IMAGE,
                "docker": docker("version", "-f", "{{.Server.Version}}"),
                "hold_seconds": HOLD_SECONDS, "seed": SEED}
    try:
        device = SocketDevice(arguments.device_fd)
        if arguments.mode == "stress":
            done = asyncio.run(stress(device, root, cycles=STRESS_CYCLES,
                                      manifest=manifest))
        else:
            done = asyncio.run(session(device, root, mode=arguments.mode, rounds=size[0],
                                       executions=size[1], manifest=manifest))
    except KeyboardInterrupt:
        done = False
    if arguments.device_log.is_file() and root.is_dir():
        (root / "device-log.txt").write_bytes(arguments.device_log.read_bytes())
    print(f"files: {root}")
    if arguments.mode == "stress":
        print("No protocol was run.\nRESULT: " + ("PASS" if done else "FAIL"))
    if arguments.mode == "smoke":
        print("Outcomes are in the files and are not shown: this run tests the "
              "instrument only.\nRESULT: " + ("PASS" if done else "FAIL"))
    return 0 if done else 1


if __name__ == "__main__":
    sys.exit(main())
