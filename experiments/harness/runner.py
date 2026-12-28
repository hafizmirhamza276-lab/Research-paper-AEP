"""The multi-process runner: spawn, kill, supervise, settle, reconcile.

PAPER_ROADMAP.md 3.1(3). One run is:

1. a results directory holding the run configuration and, at the end, the
   merged ``events.jsonl`` and a ``summary.json``;
2. one recovery process, running for the whole run rather than as a tidy phase
   afterwards, because recovery latency measured against a quiesced system is
   not recovery latency;
3. ``workers`` worker processes, each executing its slice of the workload, each
   dying at the configured crash point if the run selected it, and each
   respawned by this supervisor to continue with the *next* execution -- never
   to retry the one it may already have dispatched;
4. optionally: poisoned executions, a Redis restart, a worker-to-Redis
   partition;
5. a settling phase, in which the runner waits for every execution to reach a
   terminal intent state or for the recovery deadline to pass;
6. the final classification of every execution, read from Redis and written
   into the run log, which is what ``reconcile.py`` compares against the
   ground-truth ledger.

**The Redis guard.** Session 1's report closed with a caution: the harness
kills processes holding Redis leases, and ``tests/conftest.py``'s
test-instance-marker is what stops a mis-pointed ``REDIS_URL`` from touching a
production keyspace. That guard is a pytest fixture and does not run here, so
the same precondition is checked directly, before anything is spawned.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import platform
import subprocess
import sys
import time
import uuid
from pathlib import Path
from typing import Any, Sequence

from redis.asyncio import Redis

from aep_core.core.connector_contract import AGGREGATE_READBACK_CAPABILITIES, ReconciliationCapability
from aep_core.core.intents import IntentLedgerStore, IntentStatus

from experiments.baselines.contract import ResumePolicy
from experiments.harness import recovery as recovery_module
from experiments.harness import worker as worker_module
from experiments.harness.composition import classify_execution, delete_run_keys
from experiments.harness.config import RunConfig, load_run_config
from experiments.harness.crash_points import roadmap_name_for
from experiments.harness.events import EventLog, merge_event_shards, read_events
from experiments.harness.faults import (
    ForeignWriterHook,
    ToxiproxyControl,
    restart_after_hard_kill,
    restart_redis_and_verify_aof,
)
from experiments.harness.injector import (
    CRASH_DELAY_VARIABLE,
    CRASH_EXECUTIONS_VARIABLE,
    CRASH_POINT_VARIABLE,
    CRASH_STYLE_VARIABLE,
    HAS_SIGKILL,
    CrashStyle,
)
from experiments.harness.redis_kill import (
    CANARY_PREFIX,
    MECHANISM_WRITE_LOSS,
    REDIS_FAULT_MECHANISM_VARIABLE,
    WRITE_LOSS_DEVICE_VARIABLE,
    mechanism_kills_server,
    REDIS_KILL_CONTAINER_VARIABLE,
    REDIS_KILL_DELAY_VARIABLE,
    REDIS_KILL_EXECUTIONS_VARIABLE,
    REDIS_KILL_POINT_VARIABLE,
)
from experiments.harness.n1_oracle import run_n1_oracle
from experiments.harness.reconcile import (
    poisoned_detection_latencies,
    reconcile,
    write_summary,
)
from experiments.harness.workload import plan_workload, worker_items
from experiments.mock_api.config import load_config

#: How often the foreign-writer pump ticks, in seconds.  One tick per second
#: keeps the delivered window small enough to be useful without hammering the
#: provider.
FOREIGN_TICK_SECONDS: float = 1.0

#: The instance's own assertion that it is disposable. Same key, same meaning,
#: as ``tests/conftest.py``.
TEST_INSTANCE_MARKER_KEY = "aep:test-instance-marker"

#: Intent statuses that still need recovery to act.
PENDING_STATUSES = frozenset(
    {IntentStatus.ABOUT_TO_FIRE.value, IntentStatus.FIRED_UNCONFIRMED.value}
)

#: How many lifetimes one worker slot may burn before the runner gives up.
#: A crash costs one lifetime per selected execution, plus a margin.
MAX_ATTEMPTS_PER_WORKER = 64


def _agent_owns_redispatch() -> bool:
    """Is this the branch where the AGENT decides whether to send again?

    Amendment 6 §4. Established from this file and the live run directory at
    stage 10: under ``REEXECUTE_CRASHED`` the supervisor sets ``from_index``
    back and the driver replays the old decision, so the planner is never
    asked -- and under ``NEXT_EXECUTION`` the crashed payment is never
    re-dispatched at all. The two arms therefore differ in *who decides*, and
    on neither is it the agent. While that holds, what the comparison measures
    is two supervisors rather than two protocols.

    On the agent-interactive branch, and only there, both arms re-enter at the
    crashed execution and the agent is asked. Read from the environment, like
    every other planner setting (``docs/31`` §4), so ``RunConfig`` and every
    ``config_digest`` are untouched.
    """
    from experiments.harness.agent_loop import is_agent_mode, is_interactive

    return is_agent_mode() and is_interactive()


def resume_from_index(config, last_started: int) -> tuple[int, str | None]:
    """Where the replacement worker starts, and what to record about it.

    Three cases, in this order:

    * **the agent owns the re-dispatch** -- re-enter at the crashed execution
      on BOTH arms, so the driver can put the question to the planner. This
      re-dispatches nothing by itself: the driver refuses to replay a decision
      whose outcome was never observed (amendment 6 §3.2), so re-entering here
      produces a question, not a call;
    * ``REEXECUTE_CRASHED`` -- the supervisor runs it again, which is the
      branch that turns a crash into a duplicated external effect;
    * otherwise -- the dead execution is a recovery service's problem.

    Extracted from ``run_worker_slot`` so the first case can be asserted
    directly for both systems, which is the property amendment 6 §4.3 turns on
    and which a subprocess-level test would only reach obliquely.
    """
    if _agent_owns_redispatch():
        return last_started, "resume_for_agent_redecision"
    if config.effective_resume_policy is ResumePolicy.REEXECUTE_CRASHED:
        return last_started, "resume_reexecuting_crashed"
    return last_started + 1, None

REPO_ROOT = Path(__file__).resolve().parents[2]


class RunAborted(RuntimeError):
    """The run could not proceed safely, so it did not proceed at all."""


# ===========================================================================
# Preconditions
# ===========================================================================


async def assert_disposable_redis(redis_client, url: str) -> None:
    """Refuse to run against an instance that has not said it is disposable."""
    try:
        marked = await redis_client.exists(TEST_INSTANCE_MARKER_KEY)
    except Exception as error:  # noqa: BLE001 -- report the URL, not a traceback
        raise RunAborted(f"cannot reach Redis at {url!r}: {error!r}") from None
    if not marked:
        raise RunAborted(
            f"Redis at {url!r} does not advertise {TEST_INSTANCE_MARKER_KEY!r}. "
            "The harness kills processes that hold leases on this instance and "
            "deletes the keys it created, so it refuses to run against an "
            "instance that has not asserted it is disposable:\n"
            f"    redis-cli -n 15 SET {TEST_INSTANCE_MARKER_KEY} 1"
        )


# ===========================================================================
# Worker supervision
# ===========================================================================


def worker_environment(
    config: RunConfig,
    crash_execution_ids: Sequence[str],
    redis_kill_execution_ids: Sequence[str] = (),
) -> dict:
    """The environment one worker process is launched with."""
    environment = {**os.environ, "PYTHONPATH": str(REPO_ROOT)}

    # Amendment E1's Redis kill is independent of the worker crash: a cell may
    # schedule either, both or neither.
    environment.pop(REDIS_KILL_POINT_VARIABLE, None)
    if config.redis_kill_point and redis_kill_execution_ids:
        environment[REDIS_KILL_POINT_VARIABLE] = config.redis_kill_point
        environment[REDIS_KILL_DELAY_VARIABLE] = str(config.redis_kill_delay_ms)
        environment[REDIS_KILL_EXECUTIONS_VARIABLE] = ",".join(
            redis_kill_execution_ids
        )
        environment[REDIS_KILL_CONTAINER_VARIABLE] = config.redis_container

    point = config.resolved_crash_point
    if point is None or not crash_execution_ids:
        # Absent, not empty: the injector returns None and the workflow's
        # disabled path is `crash_injector is None`.
        environment.pop(CRASH_POINT_VARIABLE, None)
        return environment
    environment[CRASH_POINT_VARIABLE] = config.crash_point or point.value
    environment[CRASH_DELAY_VARIABLE] = str(config.crash_delay_ms)
    environment[CRASH_EXECUTIONS_VARIABLE] = ",".join(crash_execution_ids)
    if config.crash_style:
        environment[CRASH_STYLE_VARIABLE] = config.crash_style
    return environment


def worker_progress(config: RunConfig, worker_index: int) -> tuple[int | None, bool]:
    """Read a worker slot's shards: (last started index, finished cleanly).

    A process that was SIGKILLed cannot report anything, so its progress is
    read out of the run log it flushed on every record.
    """
    last_started: int | None = None
    finished = False
    for shard in sorted(
        config.results_dir.glob(f"events-worker-{worker_index}-attempt-*.jsonl")
    ):
        for record in read_events(shard):
            if record.get("event") == "execution_started":
                index = int(record["execution_index"])
                last_started = index if last_started is None else max(last_started, index)
            elif record.get("event") == "worker_finished":
                finished = True
    return last_started, finished


def redis_kill_execution_ids(config: RunConfig) -> list[str]:
    """The executions that arm the Redis kill: the first N of the whole plan.

    Taken from the run's plan rather than from a worker's slice so that exactly
    one execution in the run arms it however the plan is divided between
    workers. A second kill would land on a Redis the first one is still
    restarting and the run would be measuring the restart, not the fault.
    """
    if not config.redis_kill_point or config.redis_kill_executions < 1:
        return []
    return [
        item.execution_id
        for item in plan_workload(config)[: config.redis_kill_executions]
    ]


def run_worker_slot(config: RunConfig, worker_index: int, log: EventLog) -> None:
    """Run one worker slot to completion, respawning it after each crash."""
    items = worker_items(plan_workload(config), worker_index)
    armed_for_redis_kill = set(redis_kill_execution_ids(config))
    from_index = 0
    for attempt in range(1, MAX_ATTEMPTS_PER_WORKER + 1):
        remaining_crashes = [
            item.execution_id
            for item in items
            if item.crash_selected and item.execution_index >= from_index
        ]
        if (
            (
                config.effective_resume_policy is ResumePolicy.REEXECUTE_CRASHED
                or _agent_owns_redispatch()
            )
            and attempt > 1
        ):
            # The re-executed execution must not be crashed a second time, or
            # a system crashed at every attempt would never make progress and
            # the run would exhaust its lifetimes instead of producing a
            # result. The event being measured is "one crash, then the
            # supervisor's retry", and it is recorded as such.
            resumed = {
                item.execution_id
                for item in items
                if item.execution_index == from_index
            }
            remaining_crashes = [
                execution_id
                for execution_id in remaining_crashes
                if execution_id not in resumed
            ]
        command = [
            sys.executable,
            "-m",
            worker_module.__name__,
            "--run-config",
            str(config.results_dir / "run-config.json"),
            "--worker-index",
            str(worker_index),
            "--attempt",
            str(attempt),
            "--from-index",
            str(from_index),
        ]
        # The kill fires once per run. A respawned worker must not carry it,
        # or a system whose supervisor re-executes would kill Redis once per
        # lifetime while a system that does not would kill it once.
        remaining_redis_kills = (
            [
                item.execution_id
                for item in items
                if item.execution_id in armed_for_redis_kill
                and item.execution_index >= from_index
            ]
            if attempt == 1
            else []
        )
        log.emit(
            "worker_spawned",
            worker_index=worker_index,
            attempt=attempt,
            from_index=from_index,
            crash_armed_for=len(remaining_crashes),
            redis_kill_armed_for=len(remaining_redis_kills),
        )
        process = subprocess.Popen(
            command,
            cwd=str(REPO_ROOT),
            env=worker_environment(
                config, remaining_crashes, remaining_redis_kills
            ),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        _, stderr = process.communicate()
        last_started, finished = worker_progress(config, worker_index)
        log.emit(
            "worker_exited",
            worker_index=worker_index,
            attempt=attempt,
            exit_status=process.returncode,
            finished_cleanly=finished,
            last_started_index=last_started,
            stderr_tail=stderr.decode(errors="replace")[-2000:] if stderr else "",
        )
        if finished:
            return
        if last_started is None:
            raise RunAborted(
                f"worker {worker_index} attempt {attempt} died before starting "
                f"any execution (exit {process.returncode}):\n"
                f"{stderr.decode(errors='replace')[-4000:]}"
            )
        from_index, resume_event = resume_from_index(config, last_started)
        if resume_event is not None:
            log.emit(
                resume_event,
                worker_index=worker_index,
                execution_index=last_started,
                policy=config.effective_resume_policy.value,
            )
        if from_index >= config.executions_per_worker:
            # Killed during its last execution: nothing left to resume.
            return
    raise RunAborted(
        f"worker {worker_index} exhausted {MAX_ATTEMPTS_PER_WORKER} lifetimes"
    )


# ===========================================================================
# Settling and classification
# ===========================================================================


async def execution_status(store: IntentLedgerStore, execution_id: str) -> str:
    """The terminal intent status of one execution, as the protocol left it.

    Used for *settling* only -- "has recovery finished with this?" -- so it
    stays specific to the intent ledger. A run's final classification goes
    through ``composition.classify_execution``, which reads whichever record
    the run's system actually keeps.
    """
    from experiments.baselines.intent_classifier import NO_INTENT

    try:
        state = await store.get_execution(execution_id)
    except Exception as error:  # noqa: BLE001 -- a corrupt state is a result
        return f"UNREADABLE:{type(error).__name__}"
    if state is None or not state.intent_ledger:
        return NO_INTENT
    # One intent per execution in this workload; the newest wins if that ever
    # stops being true.
    intent = sorted(state.intent_ledger.values(), key=lambda item: item.prepared_at)[-1]
    return intent.status.value


async def wait_until_settled(
    config: RunConfig,
    store: IntentLedgerStore,
    execution_ids: Sequence[str],
    log: EventLog,
    recovery_process: subprocess.Popen | None = None,
) -> bool:
    """Wait for recovery to reach a terminal state for every execution.

    Watches the recovery process too. A run that kept polling for its full
    deadline against a recovery service that had already died would report
    "did not settle" -- true, but attributed to the protocol rather than to
    the harness, which is the worst kind of wrong number.
    """
    deadline = time.monotonic() + config.recovery_deadline_seconds
    poll = 0
    while time.monotonic() < deadline:
        if recovery_process is not None and recovery_process.poll() is not None:
            log.emit(
                "recovery_died_during_settling",
                exit_status=recovery_process.returncode,
                poll=poll,
            )
            raise RunAborted(
                "the recovery process exited during settling with status "
                f"{recovery_process.returncode}; see recovery-stderr.log. No "
                "recovery measurement from this run is usable."
            )
        statuses = [
            await execution_status(store, execution_id)
            for execution_id in execution_ids
        ]
        pending = [status for status in statuses if status in PENDING_STATUSES]
        poll += 1
        log.emit(
            "settling_poll",
            poll=poll,
            pending=len(pending),
            settled=len(statuses) - len(pending),
        )
        if not pending:
            return True
        await asyncio.sleep(min(config.recovery_pass_interval_seconds, 2.0))
    return False


# ===========================================================================
# Running an execution again that never started (phase 107)
# ===========================================================================


def worker_events(config: RunConfig) -> list[dict[str, Any]]:
    return [
        record
        for shard in sorted(config.results_dir.glob("events-worker-*.jsonl"))
        for record in read_events(shard)
    ]


async def why_not_again(
    config: RunConfig,
    store: IntentLedgerStore,
    execution_id: str,
    events: Sequence[dict[str, Any]],
) -> str | None:
    """``None`` if this crashed execution may be run again, else the reason.

    An intent is written, and acknowledged durable, before any byte of a call. While
    only workers die, the store keeps it. So "no intent" means "no call", and running
    the execution again cannot send a second one. Two things are checked beyond that:

    * The dead worker's lease must be gone *before* the intent is looked for. A write of
      its own that arrived later would be refused, because it carries that lease.
    * The run log must show no call. This is the harness's evidence and not the
      protocol's. If the two disagree the protocol is broken, and the execution stays
      as it is, so that the disagreement is counted.

    Anything unclear is a reason not to.
    """

    async def intent() -> str | None:
        try:
            state = await store.get_execution(execution_id)
        except Exception as error:  # noqa: BLE001 -- unreadable is not absent
            return f"state unreadable: {type(error).__name__}"
        if state is None:
            return "no state"
        return "intent exists" if state.intent_ledger else None

    if reason := await intent():
        return reason
    deadline = time.monotonic() + config.lock_ttl_seconds + 5.0
    while await store.redis.exists(f"aep:lock:{execution_id}"):
        if time.monotonic() > deadline:
            return "lease still held"
        await asyncio.sleep(0.5)
    if reason := await intent():
        return reason
    mine = [r["event"] for r in events if r.get("execution_id") == execution_id]
    if "provider_request_transmitted" in mine:
        return "a call was sent without an intent"
    if mine.count("execution_started") != 1:
        return "not started exactly once"
    return None


def run_again(
    config: RunConfig, worker_index: int, indices: Sequence[int], log: EventLog
) -> None:
    """One worker, without a crash, for the named executions of one slot."""
    slot = f"events-worker-{worker_index}-attempt-"
    attempt = 1 + len(list(config.results_dir.glob(f"{slot}*.jsonl")))
    log.emit("worker_spawned_again", worker_index=worker_index, attempt=attempt,
             execution_indices=list(indices))
    command = [sys.executable, "-m", worker_module.__name__,
               "--run-config", str(config.results_dir / "run-config.json"),
               "--worker-index", str(worker_index), "--attempt", str(attempt)]
    for index in indices:
        command += ["--only-index", str(index)]
    process = subprocess.run(command, cwd=str(REPO_ROOT),
                             env=worker_environment(config, []), capture_output=True)
    stderr = process.stderr.decode(errors="replace")
    log.emit("worker_exited", worker_index=worker_index, attempt=attempt,
             exit_status=process.returncode, stderr_tail=stderr[-2000:])
    shard = config.results_dir / f"{slot}{attempt}.jsonl"
    events = read_events(shard) if shard.is_file() else []
    started = [r["execution_index"] for r in events if r["event"] == "execution_started"]
    if started != list(indices) or events[-1]["event"] != "worker_finished":
        raise RunAborted(
            f"worker {worker_index} did not run {list(indices)} again "
            f"(exit {process.returncode}, started {started}):\n{stderr[-4000:]}"
        )


async def rerun_never_started(
    config: RunConfig, store: IntentLedgerStore, log: EventLog
) -> list[str]:
    """Run each crashed execution again that left no intent and sent no call.

    Once, after recovery, and without a second crash: what a supervisor does for the
    systems with ``REEXECUTE_CRASHED``, limited to the case in which it is safe here.
    Returns the execution ids.
    """
    events = worker_events(config)
    crashed = {r["execution_id"] for r in events if r["event"] == "crash_injected"}
    again: dict[int, list[Any]] = {}
    for item in plan_workload(config):
        if item.execution_id not in crashed:
            continue
        reason = await why_not_again(config, store, item.execution_id, events)
        log.emit("rerun_decision", execution_id=item.execution_id,
                 run_again=reason is None, reason=reason)
        if reason is None:
            again.setdefault(item.worker_index, []).append(item)
    await asyncio.gather(*(
        asyncio.to_thread(run_again, config, worker_index,
                          [item.execution_index for item in items], log)
        for worker_index, items in again.items()
    ))
    return [item.execution_id for items in again.values() for item in items]


# ===========================================================================
# The run
# ===========================================================================


def discard_stale_shards(config: RunConfig) -> list[str]:
    """Remove event shards left by an earlier, interrupted attempt at this run.

    Found by the matrix, not by reasoning. ``--resume`` re-runs any run without
    a parsing ``summary.json``, and such a run's directory still holds the
    shards its interrupted attempt wrote. A fresh attempt overwrites the shard
    *names* it happens to reuse -- ``events-worker-0-attempt-1.jsonl`` and so
    on -- but an attempt that respawned a worker more times than the new one
    does leaves ``attempt-2`` and ``attempt-3`` behind, and
    ``merge_event_shards`` merges every shard it finds. The merged log would
    then contain two runs' events under one run id: two ``run_started``
    records, two workloads, and executions that never happened in the run being
    recorded.

    It surfaced as a digest mismatch, because ``reconcile`` rebuilds the run
    config from the *first* ``run_started`` record and that was the stale one,
    written by an older harness whose config had fewer fields. That is the
    digest check doing exactly what it exists to do. Had the two attempts run
    under the same harness version the merge would have been silent, and the
    run's counts would have been inflated by its own abandoned predecessor.
    """
    discarded: list[str] = []
    for path in sorted(config.results_dir.glob("events*.jsonl")):
        path.unlink()
        discarded.append(path.name)
    # A stale summary would make the *next* resume skip this run on the
    # strength of a result this attempt is about to replace.
    summary = config.results_dir / "summary.json"
    if summary.is_file():
        summary.unlink()
        discarded.append(summary.name)
    return discarded


def assert_run_is_not_empty(records, planned: int) -> None:
    """Refuse a run in which no execution ever started.

    **Found by the first live collection, which passed every check and
    measured nothing.** Two runs completed with ``rc=0``, ``agrees=true`` and
    ``settled=true``, and ``execution_started=0``: the planner stopped on its
    first turn, so the workload was empty, so nothing was dispatched, crashed,
    applied or reconciled. An empty run is *internally consistent* -- there are
    no events to disagree with each other -- and every consistency check in the
    harness therefore passed it.

    That is the dangerous shape. ``agrees=true`` on an empty run does not mean
    the oracle and the log agree about what happened; it means neither of them
    has anything to say. A collection of such runs would report a clean sweep
    and contain no evidence, and at 300 runs the cost of finding that out is
    three hundred times what it was here.

    So emptiness is checked separately from consistency, and it is checked
    against the *plan*: a run that planned executions and started none has
    failed, whatever else is true of it. Raised before ``summary.json`` is
    written, so the run is not recorded as complete and ``--resume`` will
    retry it rather than skip it on the strength of a result that is not one.
    The merged ``events.jsonl`` is left on disk for diagnosis.
    """
    started = sum(
        1 for record in records
        if record.get("event") == "execution_started"
    )
    if planned and not started:
        raise RunAborted(
            f"no execution started: the run planned {planned} and started 0. "
            f"An empty run is not a result. It is internally consistent -- "
            f"there are no events to disagree -- so `agrees` and `settled` "
            f"say nothing about it. Check the planner's transcript: on the "
            f"2026-09-18 live collection the planner stopped on turn 1 "
            f"because its prompt never stated there was work to do."
        )


async def execute_run(config: RunConfig) -> dict[str, Any]:
    if config.rerun_never_started:
        from experiments.harness.agent_loop import is_agent_mode

        if is_agent_mode():
            raise RunAborted("rerun_never_started is for scripted runs: in agent "
                             "mode the agent decides what is sent again")
    config.results_dir.mkdir(parents=True, exist_ok=True)
    discarded = discard_stale_shards(config)
    config_path = config.results_dir / "run-config.json"
    config_path.write_text(json.dumps(config.echo(), indent=2), encoding="utf-8")

    mock_api_config = load_config(config.mock_api_config_path)

    # Fail early when N1 is declared but the endpoint has no aggregate.
    # An N1 connector reads an aggregate on every dispatch; without one, every
    # execution would error rather than producing a recoverable result.
    declared_cap = getattr(config, "declared_capability", None)
    if declared_cap is not None:
        cap_enum = ReconciliationCapability(declared_cap)
        if cap_enum in AGGREGATE_READBACK_CAPABILITIES:
            ep_cfg = mock_api_config.endpoint(config.endpoint)
            if ep_cfg.aggregate is None:
                raise RunAborted(
                    f"declared_capability is {declared_cap!r} but endpoint "
                    f"{config.endpoint!r} has no aggregate configured; "
                    "add aggregate_* keys to the endpoint in the mock config"
                )

    plan = plan_workload(config)
    execution_ids = [item.execution_id for item in plan]

    log = EventLog(
        config.results_dir / "events-runner.jsonl",
        run_id=config.run_id,
        source="runner",
    )
    stop_path = recovery_module.stop_file(config)
    stop_path.unlink(missing_ok=True)

    redis_client = Redis.from_url(config.redis_url, decode_responses=True)
    store = IntentLedgerStore(redis_client)
    toxiproxy: ToxiproxyControl | None = None
    recovery_process: subprocess.Popen | None = None
    recovery_out = recovery_err = None
    poisoned_ids: list[str] = []
    settled = False
    removed = 0
    run_again_ids: list[str] = []
    # Initialised here (before try) so the finally block can always stop the
    # pump even when an exception is raised before the pump is started. The
    # hook is kept alongside the task so its HTTP client is guaranteed to be
    # closed, including on the path where the pump task never gets scheduled.
    foreign_stop = asyncio.Event()
    foreign_pump_task: asyncio.Task | None = None
    foreign_hook: ForeignWriterHook | None = None

    try:
        await assert_disposable_redis(redis_client, config.redis_url)

        if config.partition_seconds > 0:
            toxiproxy = ToxiproxyControl(
                api_url=config.toxiproxy_api_url,
                proxy_name=config.toxiproxy_proxy_name,
            )
            toxiproxy.describe()  # raises if compose never declared it
            toxiproxy.heal()

        if discarded:
            log.emit("stale_shards_discarded", files=discarded)

        log.emit(
            "run_started",
            run_config=config.echo(),
            mock_api_config=mock_api_config.echo(),
            seeds={
                "run_seed": config.seed,
                "mock_api_seed": mock_api_config.seed,
                "workload_derivation": "sha256(run_id|seed|purpose|worker|index)",
            },
            workload={
                "total_executions": len(plan),
                "crash_selected": sum(1 for item in plan if item.crash_selected),
                "items": [item.echo() for item in plan],
            },
            environment={
                "platform": platform.platform(),
                "python": sys.version.split()[0],
                "has_sigkill": HAS_SIGKILL,
                "kill_mechanism": "SIGKILL" if HAS_SIGKILL else "TerminateProcess",
            },
            crash_point_roadmap_name=(
                roadmap_name_for(config.resolved_crash_point)
                if config.resolved_crash_point
                else None
            ),
        )

        # To files, never to a pipe. The recovery service logs a WARNING for
        # every execution it isolates, on every pass; an unread pipe fills its
        # OS buffer within a few passes and the child blocks forever on write.
        # That is not hypothetical -- it is what the first self-validation run
        # of this harness did, and it froze recovery 14 seconds in while the
        # run went on collecting numbers as though recovery were working.
        if not config.descriptor.has_recovery_service:
            # B0, B1, B2 and B4 have no recovery service. Starting AEP's for
            # them would put a component under test inside a run whose whole
            # claim is that it lacks that component.
            log.emit(
                "recovery_not_started",
                system=config.system.value,
                reason="this system declares no recovery service",
            )
        else:
            recovery_out = (config.results_dir / "recovery-stdout.log").open("wb")
            recovery_err = (config.results_dir / "recovery-stderr.log").open("wb")
            recovery_process = subprocess.Popen(
                [
                    sys.executable,
                    "-m",
                    recovery_module.__name__,
                    "--run-config",
                    str(config_path),
                ],
                cwd=str(REPO_ROOT),
                env={**os.environ, "PYTHONPATH": str(REPO_ROOT)},
                stdout=recovery_out,
                stderr=recovery_err,
            )
            log.emit("recovery_spawned", recovery_pid=recovery_process.pid)

        poisoned_ids = await poison_executions(config, redis_client, log)

        # N1 foreign-writer pump: advance the mock API's Poisson process for
        # each target while workers are running AND during settling.  Recovery
        # reads a1 during settling; keeping the pump alive through settling is
        # what makes the rho factor non-void (a foreign write can land in the
        # [a0 read, a1 read] window only if the pump is running during that
        # window).  Stopped after wait_until_settled returns, before final
        # classification.  With rho=0 or no aggregate the pump is not started
        # and no events are emitted.
        ep_config = mock_api_config.endpoint(config.endpoint)
        if (
            ep_config.aggregate is not None
            and ep_config.aggregate.foreign_writer_rate > 0
        ):
            # The HTTP transport lives in experiments/harness/faults.py; the
            # tick loop and event emission stay here.  See the module docstring
            # of faults.py for why there are only two HTTP clients in the
            # harness, and why this is one of them.
            foreign_hook = ForeignWriterHook(
                base_url=config.mock_api_base_url,
                endpoint=config.endpoint,
            )
            foreign_pump_task = asyncio.create_task(
                _foreign_pump(
                    plan=list(plan),
                    hook=foreign_hook,
                    log=log,
                    stop_event=foreign_stop,
                )
            )

        # Worker slots run concurrently; each is a serial chain of lifetimes,
        # so a thread per slot is the whole of the concurrency needed here.
        # WS-4. The device returns to pass mode BEFORE this run arms, so every
        # run begins clean. Without it the first run's arming leaves the device
        # dropping and every later run's pre-fault portion also runs under write
        # loss -- a different experiment from the one the regime declares, and
        # one that completes and looks like data.
        #
        # The abort in `drop_writes_on_device` stays as the backstop: this makes
        # the common case correct, that makes a failure loud.
        if config.redis_kill_point and os.environ.get(
            REDIS_FAULT_MECHANISM_VARIABLE
        ) == MECHANISM_WRITE_LOSS:
            from experiments.harness import write_loss

            device = os.environ.get(WRITE_LOSS_DEVICE_VARIABLE, "").strip()
            if device:
                restored = write_loss.restore_pass_mode(device)
                log.emit(
                    "write_loss_restored",
                    device=device,
                    table_before=restored.table_before,
                    table_after=restored.table_after,
                    still_dropping=restored.armed,
                    error=restored.error,
                    restore_ms=restored.arm_ms,
                )

        await asyncio.gather(
            *(
                asyncio.to_thread(run_worker_slot, config, index, log)
                for index in range(config.workers)
            )
        )
        log.emit("all_workers_finished")

        # Amendment E1. A worker killed Redis and cannot have restarted it --
        # it may not have survived its own fault. Everything after this point
        # (settling, recovery, classification) reads Redis, so the restart has
        # to happen here and has to be verified before anything believes what
        # it reads.
        # The comment above states the premise: a worker killed Redis and
        # cannot have restarted it. That premise is FALSE for a fault class that
        # does not kill -- under write loss Redis keeps running, so the
        # verification inside `restart_after_hard_kill` (uptime_in_seconds shows
        # the server died) can never pass and refuses every run. The restart is
        # therefore conditional on the fault class actually killing the server.
        if config.redis_kill_point and mechanism_kills_server():
            canary_key = f"{CANARY_PREFIX}{config.run_id}"
            kill_record = await restart_after_hard_kill(
                config, redis_client=redis_client, canary_key=canary_key
            )
            log.emit("redis_hard_killed", **kill_record.echo())

        if config.redis_restarts:
            for restart in range(config.redis_restarts):
                record = await restart_redis_and_verify_aof(
                    config, redis_client=redis_client
                )
                log.emit("redis_restarted", restart_number=restart + 1, **record.echo())

        if toxiproxy is not None and config.partition_seconds > 0:
            toxiproxy.partition()
            log.emit("partition_started", seconds=config.partition_seconds)
            await asyncio.sleep(config.partition_seconds)
            toxiproxy.heal()
            log.emit("partition_healed")

        if config.descriptor.has_recovery_service:
            settled = await wait_until_settled(
                config, store, execution_ids, log, recovery_process
            )
        else:
            # Nothing is going to change after the last worker exits: no
            # recovery service is running, so polling for a transition that
            # cannot happen would only add the recovery deadline to every
            # baseline run's wall time.
            settled = True
            log.emit("settling_skipped", system=config.system.value)
        if config.rerun_never_started:
            run_again_ids = await rerun_never_started(config, store, log)
            if run_again_ids:
                # A second attempt can time out too, and recovery is still running.
                settled = await wait_until_settled(
                    config, store, execution_ids, log, recovery_process
                )
        log.emit("settled", settled=settled)

        # Stop the foreign-writer pump now that settling is complete.
        # Recovery reads a1 DURING settling (wait_until_settled above), so the
        # pump must have been running throughout that window.  Stopping here —
        # not at all_workers_finished — is what makes rho non-void: a foreign
        # write can land in [a0 read, a1 read] only while the pump is alive.
        # The hook (its HTTP client) is closed in the finally block so the
        # exception path cannot leak sockets.
        if foreign_pump_task is not None:
            foreign_stop.set()
            try:
                await asyncio.wait_for(foreign_pump_task, timeout=10.0)
            except asyncio.TimeoutError:
                foreign_pump_task.cancel()
            except Exception:  # noqa: BLE001
                pass
            foreign_pump_task = None

        for execution_id in execution_ids:
            outcome = await classify_execution(config, redis_client, execution_id)
            log.emit(
                "final_classification",
                execution_id=execution_id,
                status=outcome.status,
                outcome_class=outcome.outcome_class.value,
                system=config.system.value,
                dispatch_attempts=outcome.dispatch_attempts,
                intent_id=outcome.intent_id,
            )
            # For N1 runs, also emit the intent record details so the oracle
            # can read last_transition_reason and aggregate_baseline offline.
            if declared_cap is not None:
                try:
                    state = await store.get_execution(execution_id)
                    last_reason: str | None = None
                    agg_baseline_echo: dict | None = None
                    if state is not None and state.intent_ledger:
                        intent = sorted(
                            state.intent_ledger.values(),
                            key=lambda it: it.prepared_at,
                        )[-1]
                        if intent.transitions:
                            last_reason = intent.transitions[-1].reason
                        if intent.aggregate_baseline is not None:
                            ab = intent.aggregate_baseline
                            agg_baseline_echo = {
                                "a0": ab.a0,
                                "aggregate_key": ab.aggregate_key,
                                "d": ab.d,
                            }
                except Exception:  # noqa: BLE001 -- missing intent is recorded
                    last_reason = None
                    agg_baseline_echo = None
                log.emit(
                    "n1_intent_record",
                    execution_id=execution_id,
                    status=outcome.status,
                    last_transition_reason=last_reason,
                    aggregate_baseline=agg_baseline_echo,
                )
        for execution_id in poisoned_ids:
            log.emit(
                "poisoned_final_state",
                execution_id=execution_id,
                present=bool(await redis_client.exists(f"aep:state:{execution_id}")),
            )
    finally:
        # Ensure the pump cannot be left running if an exception bypassed the
        # post-settling stop above.  cancel() is safe on an already-done task.
        if foreign_pump_task is not None and not foreign_pump_task.done():
            foreign_stop.set()
            foreign_pump_task.cancel()
            try:
                await foreign_pump_task
            except (asyncio.CancelledError, Exception):  # noqa: BLE001
                pass
        # Close the hook's HTTP client exactly once, even if the task was
        # never scheduled.  aclose() is idempotent.
        if foreign_hook is not None:
            await foreign_hook.aclose()
        stop_path.touch()
        if recovery_process is not None:
            try:
                recovery_process.wait(timeout=30)
            except subprocess.TimeoutExpired:
                recovery_process.kill()
                recovery_process.wait(timeout=10)
            log.emit("recovery_exited", exit_status=recovery_process.returncode)
        for handle in (recovery_out, recovery_err):
            if handle is not None:
                handle.close()
        if toxiproxy is not None:
            try:
                toxiproxy.heal()
            finally:
                toxiproxy.close()
        log.emit("run_finished", settled=settled)
        log.close()
        try:
            removed = await delete_run_keys(
                redis_client, [*execution_ids, *poisoned_ids]
            )
        finally:
            await redis_client.aclose()

    merged = config.results_dir / "events.jsonl"
    merge_event_shards(config.results_dir, output=merged)
    records = read_events(merged)
    # Before anything is reconciled: did this run do anything at all? A run
    # that started nothing reconciles perfectly and means nothing.
    assert_run_is_not_empty(records, len(plan))
    report = reconcile(merged, mock_api_config.ledger_path)

    extra: dict[str, Any] = {
        "settled": settled,
        "keys_removed": removed,
        "poisoned_detection": poisoned_detection_latencies(records),
        "crash_injections": len(
            [record for record in records if record.get("event") == "crash_injected"]
        ),
    }

    if config.rerun_never_started:
        extra["run_again"] = run_again_ids

    # N1 oracle: only when the run declares a capability.
    if declared_cap is not None:
        ep_config = mock_api_config.endpoint(config.endpoint)
        mock_run_log = Path(mock_api_config.ledger_path).with_suffix(".run.jsonl")
        n1_block = run_n1_oracle(
            events=merged,
            ledger_path=mock_api_config.ledger_path,
            mock_run_log_path=mock_run_log,
            declared_capability=declared_cap,
            plan_items=plan,
            run_id=config.run_id,
            # Use config.crash_point (the roadmap name, e.g. "mid_dispatch")
            # so the analysis script can group by the six roadmap names.
            # config.resolved_crash_point.value is the internal CrashPoint enum
            # value (e.g. "AFTER_PREFLIGHT_BEFORE_REQUEST_TRANSMISSION") and
            # is NOT what the analysis script groups on.  redis_kill_point is
            # also not substituted: it is a separate fault mechanism and not
            # the crash point that describes where the worker died.
            crash_point=config.crash_point or "",
            stale_read_probability=(
                ep_config.aggregate.stale_read_probability
                if ep_config.aggregate is not None
                else 0.0
            ),
            foreign_writer_rate=(
                ep_config.aggregate.foreign_writer_rate
                if ep_config.aggregate is not None
                else 0.0
            ),
        )
        extra["n1"] = n1_block

    summary_path = write_summary(config.results_dir, report, **extra)
    return {
        "events": str(merged),
        "summary": str(summary_path),
        "report": report,
        "settled": settled,
    }


async def poison_executions(
    config: RunConfig, redis_client, log: EventLog
) -> list[str]:
    """Write corrupt state payloads so recovery has something to isolate.

    Retires ``phase-report-1b`` F7 by giving the ``scan_failure_alert`` stream
    something to report and recording the instant each poisoning happened, so
    the detection latency is a measured quantity.
    """
    poisoned: list[str] = []
    for index in range(config.poisoned_executions):
        execution_id = str(uuid.uuid4())
        await redis_client.set(
            f"aep:state:{execution_id}",
            "{not valid state json for AEP at all",
            ex=3600,
        )
        poisoned.append(execution_id)
        log.emit("execution_poisoned", execution_id=execution_id, index=index)
    return poisoned


async def _foreign_pump(
    *,
    plan: list,
    hook: ForeignWriterHook,
    log: "EventLog",
    stop_event: asyncio.Event,
) -> None:
    """Advance the mock API's foreign-write Poisson process every tick.

    One POST per target per tick, passing the elapsed seconds since the last
    tick so the provider advances its seeded process by exactly that interval.
    The POST itself is owned by ``hook`` (see
    :class:`experiments.harness.faults.ForeignWriterHook`); this coroutine
    only drives the tick loop and emits events.  A call that fails or returns
    non-200 comes back from ``hook.advance`` as ``ok=False`` with ``writes=0``
    and is logged that way; it does not count as a delivered foreign write.

    Stopped by setting ``stop_event`` before final classification.  The hook's
    HTTP client is closed by the caller's ``finally`` block, not here, so an
    early cancellation of this task cannot leak sockets.
    """
    targets = list({item.target for item in plan})
    last_tick: dict[str, float] = {t: time.monotonic() for t in targets}

    while not stop_event.is_set():
        # Wait for the next tick or until stopped.
        try:
            await asyncio.wait_for(
                asyncio.shield(stop_event.wait()),
                timeout=FOREIGN_TICK_SECONDS,
            )
        except asyncio.TimeoutError:
            pass
        if stop_event.is_set():
            break

        now = time.monotonic()
        for target in targets:
            elapsed = now - last_tick[target]
            last_tick[target] = now
            # target is always f"account-{execution_id}" per
            # experiments/harness/workload.py plan_workload(), which sets
            # target=f"account-{execution_id}" for every WorkloadItem.
            execution_id = target[len("account-"):] if target.startswith("account-") else target
            writes, http_status, ok = await hook.advance(target, elapsed)
            log.emit(
                "foreign_writes_delivered",
                execution_id=execution_id,
                target=target,
                writes=writes,
                http_status=http_status,
                ok=ok,
            )


def default_run_id() -> str:
    return f"run-{uuid.uuid4().hex[:12]}"


def build_config_from_arguments(arguments) -> RunConfig:
    overrides = {
        key: value
        for key, value in vars(arguments).items()
        if value is not None and key not in {"run_config"}
    }
    overrides.setdefault("run_id", default_run_id())
    return RunConfig(**overrides)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Run the AEP Phase 2B fault-injection harness."
    )
    parser.add_argument("--run-config", type=Path, help="a saved run-config.json")
    parser.add_argument("--run-id")
    parser.add_argument("--seed", type=int)
    parser.add_argument("--workers", type=int)
    parser.add_argument("--executions-per-worker", type=int)
    parser.add_argument("--crash-point")
    parser.add_argument("--crash-probability", type=float)
    parser.add_argument("--crash-delay-ms", type=int)
    parser.add_argument("--readback-keying")
    parser.add_argument("--endpoint")
    parser.add_argument("--mock-api-config-path")
    parser.add_argument("--mock-api-base-url")
    parser.add_argument("--redis-url")
    parser.add_argument("--worker-redis-url")
    parser.add_argument("--results-root")
    parser.add_argument("--poisoned-executions", type=int)
    parser.add_argument("--redis-restarts", type=int)
    parser.add_argument("--partition-seconds", type=float)
    parser.add_argument("--recovery-deadline-seconds", type=float)
    arguments = parser.parse_args(argv)

    if arguments.run_config is not None:
        config = load_run_config(arguments.run_config)
    else:
        config = build_config_from_arguments(arguments)

    outcome = asyncio.run(execute_run(config))
    report = outcome["report"]
    print(json.dumps(report.echo(), indent=2, sort_keys=True))
    print(f"events:  {outcome['events']}")
    print(f"summary: {outcome['summary']}")
    if not outcome["settled"]:
        print("WARNING: the run did not settle within the recovery deadline")
    return 0 if report.agrees else 1


if __name__ == "__main__":  # pragma: no cover - process entry point
    sys.exit(main())
