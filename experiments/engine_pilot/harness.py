"""The pilot's harness. Runs as an ordinary user; root is only in the device script.

    python -m experiments.engine_pilot.harness selftest       no root, no real fault
    sudo ... scripts/engine_pilot_device.py smoke | pilot     the real thing

One execution is one new filesystem, one engine database on it, one workflow, one
fault, one restart. The mock API and its ledger are on the machine's own disk. The
number of effects is read from that ledger and from nowhere else.

**Points.** ``in_step``: the effect was applied and the step has not returned.
``after_commit``: the next step is running and a second connection sees the
completion record of the first. The question of the pilot is at ``after_commit``.

**Faults.**

    crash         SIGKILL to the application. The database server, if there is one,
                  is stopped cleanly. Nothing on disk is lost. Control (a).
    server_crash  SIGKILL to the application and to PostgreSQL. The kernel keeps its
                  cache, so only what PostgreSQL itself had not written is lost.
    loss          The device stops accepting writes, then both are killed and the
                  filesystem is mounted again. What had not reached the device is gone.
    certain_loss  Writes fail from before ``charge`` returns, so its record cannot
                  become durable. The engine then goes on. Control (b).

All faults go through the same unmount and mount.

**Before the effect** every cell waits ``DWELL`` seconds and settles the filesystem,
so that the workflow itself is durable and only its newest records are at risk.

**Selftest** replaces the device by a directory, and a loss by putting back the copy
made when the filesystem was settled. That ignores fsync, so it says nothing about
any engine. It only shows that the harness notices a lost record and a duplicate.
"""

from __future__ import annotations

import argparse
import json
import os
import random
import secrets
import selectors
import shutil
import signal
import sqlite3
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

from experiments.mock_api.supervisor import render_config, start_mock_api
from experiments.record_loss import (
    REPO,
    TEMPLATE,
    HostClock,
    InstrumentError,
    SocketDevice,
    Stopped,
    devices_under,
    docker,
)

SCRATCH = REPO / ".scratch" / "phase-111"
PYTHON = SCRATCH / "venv" / "bin" / "python"
WORKER = Path(__file__).with_name("worker.py")
CONTAINER = "aep-p111-postgres"
IMAGE = ("postgres@sha256:"
         "84962f84a57fd2e6333de040999ad81cb6497e10bbf428579955fec06c5db325")
PG_PORT, API_PORT = 6411, 18111
PG_URL = f"postgresql+psycopg://postgres@127.0.0.1:{PG_PORT}/postgres"
SEED = 20261230
PER_CELL = 20
DWELL = 1.0

#: name -> (engine, PostgreSQL synchronous_commit or None, worker options)
CONFIGS: dict[str, tuple[str, str | None, list[str]]] = {
    "dbos-default": ("dbos", None, []),
    "dbos-weaker": ("dbos", "off", ["--url", PG_URL]),
    "dbos-strongest": ("dbos", "on", ["--url", PG_URL]),
    "langgraph-default": ("langgraph", None, []),
    "langgraph-weaker": ("langgraph", None, ["--synchronous", "NORMAL"]),
    "langgraph-strongest": ("langgraph", None,
                            ["--synchronous", "EXTRA", "--durability", "sync"]),
}
#: What the engine's own connection must report, or the cell is not what it says.
SETTINGS = {
    "dbos-default": {"journal_mode": "delete", "synchronous": "2"},
    "dbos-weaker": {"synchronous_commit": "off", "fsync": "on"},
    "dbos-strongest": {"synchronous_commit": "on", "fsync": "on"},
    "langgraph-default": {"journal_mode": "wal", "synchronous": "2",
                          "durability": "not given (async)"},
    "langgraph-weaker": {"journal_mode": "wal", "synchronous": "1",
                         "durability": "not given (async)"},
    "langgraph-strongest": {"journal_mode": "wal", "synchronous": "3",
                            "durability": "sync"},
}
LOSSES = ("loss", "certain_loss")
CELLS: tuple[tuple[str, str, str], ...] = (
    *((name, "after_commit", fault) for name in CONFIGS for fault in ("crash", "loss")),
    ("dbos-weaker", "after_commit", "server_crash"),
    *((name, "in_step", fault) for name in ("dbos-default", "langgraph-default")
      for fault in ("crash", "loss")),
    ("dbos-weaker", "after_commit", "certain_loss"),
    ("langgraph-weaker", "after_commit", "certain_loss"),
)


# --------------------------------------------------------------------- devices


class Device(SocketDevice):
    """The root half. ``cut`` is the only word that phase 104 did not have."""

    real = True

    def cut(self) -> dict[str, Any]:
        return self._ask("cut")

    def settled(self) -> None:
        return None


class Rewind:
    """A directory. Its loss is a return to the last settled state. No root."""

    real = False

    def build(self) -> dict[str, Any]:
        self.root = Path(tempfile.mkdtemp(prefix="selftest-", dir=SCRATCH))
        (self.root / "mnt" / "redis").mkdir(parents=True)
        self.is_cut = False
        return {"mountpoint": str(self.root / "mnt"), "device": "none"}

    def settled(self) -> None:
        shutil.copytree(self.root / "mnt", self.root / "copy")

    def cut(self) -> dict[str, Any]:
        self.is_cut = True
        return {"before": "written", "after": "EIO"}

    def sham(self) -> dict[str, Any]:
        return {"before": "written", "after": "written"}

    def probe(self) -> dict[str, Any]:
        return {"probe": "EIO" if self.is_cut else "written"}

    def cycle(self) -> dict[str, Any]:
        if self.is_cut:
            shutil.rmtree(self.root / "mnt")
            (self.root / "copy").rename(self.root / "mnt")
        return {"block": "A" if self.is_cut else "C", "restored": "written"}

    def remove(self) -> dict[str, Any]:
        docker("rm", "-f", CONTAINER)
        shutil.rmtree(self.root)
        return {"left": []}


# ------------------------------------------------------------------- processes


class Postgres:
    """PostgreSQL as shipped, except synchronous_commit, on the device under test."""

    def __init__(self, data: Path, synchronous_commit: str) -> None:
        docker("create", "--pull", "never", "--name", CONTAINER, "--restart", "no",
               "--user", f"{os.getuid()}:{os.getgid()}",
               "--publish", f"127.0.0.1:{PG_PORT}:5432",
               "--env", "POSTGRES_HOST_AUTH_METHOD=trust", "--env", "PGDATA=/data/pg",
               "--mount", f"type=bind,src={data},dst=/data",
               IMAGE, "postgres", "-c", f"synchronous_commit={synchronous_commit}")

    def start(self) -> None:
        docker("start", CONTAINER)
        deadline = time.monotonic() + 60
        # Over TCP: while the image initialises, its server listens on a socket only.
        while subprocess.run(["docker", "exec", CONTAINER, "pg_isready", "-q", "-h",
                              "127.0.0.1", "-U", "postgres"],
                             capture_output=True).returncode != 0:
            if time.monotonic() > deadline:
                raise InstrumentError("PostgreSQL did not start: "
                                      + docker("logs", "--tail", "5", CONTAINER))
            time.sleep(0.1)
        self.pid = int(docker("inspect", "-f", "{{.State.Pid}}", CONTAINER))

    def running(self) -> bool:
        return docker("inspect", "-f", "{{.State.Running}}", CONTAINER) == "true"

    def kill(self) -> None:
        """SIGKILL to the container's first process, which ends all of them.

        Sent directly, as it runs under our own user id: ``docker kill`` was seen to
        take longer than PostgreSQL's own delay before it writes late records.
        """
        if self.pid:
            try:
                os.kill(self.pid, signal.SIGKILL)
            except ProcessLookupError:  # it stopped itself when its writes failed
                pass
        self.pid = 0
        while self.running():
            time.sleep(0.05)

    def stop(self) -> None:
        docker("stop", "--time", "30", CONTAINER)

    def count(self, sql: str) -> int:
        return int(docker("exec", CONTAINER, "psql", "-h", "127.0.0.1", "-U", "postgres",
                          "-Atc", sql))


class Worker:
    """The application process, spoken to in lines."""

    def __init__(self, config: str, execution: str, cwd: Path, log: Path,
                 *, recover: bool = False) -> None:
        engine, _, options = CONFIGS[config]
        self.log = log.open("ab")
        self.process = subprocess.Popen(
            [str(PYTHON), "-B", str(WORKER), engine, "--execution", execution,
             "--api", f"http://127.0.0.1:{API_PORT}", *options,
             *(["--recover"] if recover else [])],
            cwd=cwd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=self.log,
            env={"PATH": "/usr/bin:/bin", "HOME": str(SCRATCH), "LC_ALL": "C.UTF-8",
                 "LANGSMITH_TRACING": "false"})

    def wait_for(self, point: str, seconds: float = 90) -> dict[str, Any]:
        with selectors.DefaultSelector() as ready:
            ready.register(self.process.stdout, selectors.EVENT_READ)
            if not ready.select(seconds):
                raise InstrumentError(f"the worker did not reach {point}")
        line = self.process.stdout.readline()
        if not line:
            raise InstrumentError(f"the worker ended before {point}; see {self.log.name}")
        said = json.loads(line)
        if said["point"] != point:
            raise InstrumentError(f"the worker is at {said['point']}, not {point}")
        return said

    def go(self) -> None:
        self.process.stdin.write(b"\n")
        self.process.stdin.flush()

    def kill(self) -> None:
        self.process.kill()
        self.process.wait()
        for stream in (self.process.stdin, self.process.stdout, self.log):
            stream.close()


# --------------------------------------------------------------- what is on disk


def recorded(config: str, data: Path, execution: str, keep: Path,
             postgres: Postgres | None) -> bool:
    """Is the completion of ``charge`` in the database now? Asked before recovery.

    A SQLite database is copied off the device first, because opening it may roll
    back or checkpoint it, and that must be left to the engine.
    """
    if postgres is not None:
        return postgres.count("SELECT count(*) FROM dbos.operation_outputs WHERE "
                              f"workflow_uuid = '{execution}' AND "
                              "function_name LIKE '%charge'") > 0
    keep.mkdir()
    for file in data.glob("*.sqlite*"):
        shutil.copy2(file, keep / file.name)
    if CONFIGS[config][0] == "dbos":
        name, sql = "engine_pilot.sqlite", (
            "SELECT count(*) FROM operation_outputs WHERE workflow_uuid = ? "
            "AND function_name LIKE '%charge'")
    else:
        name, sql = "checkpoints.sqlite", (
            "SELECT count(*) FROM checkpoints WHERE thread_id = ? "
            "AND json_extract(CAST(metadata AS TEXT), '$.step') >= 1")
    connection = sqlite3.connect(keep / name)
    try:
        return connection.execute(sql, (execution,)).fetchone()[0] > 0
    finally:
        connection.close()


def effects(ledger: Path, execution: str) -> int:
    connection = sqlite3.connect(f"file:{ledger}?mode=ro", uri=True)
    try:
        return connection.execute("SELECT count(*) FROM applied_mutations "
                                  "WHERE target = ?", (execution,)).fetchone()[0]
    finally:
        connection.close()


# --------------------------------------------------------------- one execution


def problems(e: dict[str, Any]) -> list[str]:
    """Why the fault was not delivered as intended. Empty means it was.

    Reads nothing about the number of effects after recovery, and nothing about
    whether the engine's record survived: those are the results.
    """
    if e.get("error"):
        return [f"instrument: {e['error']}"]
    lossy = e["fault"] in LOSSES
    wanted = {
        "settings_ok": True, "effects_before": 1, "probe_before": "written",
        "probe_after": "EIO" if lossy else "written",
        "probe_late": "EIO" if lossy else "written",
        "block": "A" if lossy else "C", "restored": "written",
        "baseline_after": True, "canary_after": not lossy,
    }
    if e["point"] == "after_commit":
        wanted["seen_before"] = True
    return [f"{k}: saw {e.get(k)!r}, wanted {v!r}" for k, v in wanted.items()
            if e.get(k) != v]


def execute(cell: tuple[str, str, str], execution: str, device, out: Path,
            ledger: Path) -> dict[str, Any]:
    config, point, fault = cell
    e: dict[str, Any] = {"execution": execution, "config": config, "point": point,
                         "fault": fault, "real_device": device.real}
    worker = None
    try:
        built = device.build()
        data = Path(built["mountpoint"]) / "redis"  # the name the reused rig gives it
        e["fault_device"], e["ledger_devices"] = built["device"], devices_under(out)
        if device.real and e["fault_device"] in e["ledger_devices"]:
            raise InstrumentError("the ledger is on the failing device")
        baseline = secrets.token_hex(12)
        with (data / "baseline").open("w") as handle:
            handle.write(baseline)
            handle.flush()
            os.fsync(handle.fileno())

        synchronous_commit = CONFIGS[config][1]
        postgres = None
        if synchronous_commit:
            postgres = Postgres(data, synchronous_commit)
            postgres.start()
        worker = Worker(config, execution, data, out / f"{execution}.log")
        e["settings"] = worker.wait_for("ready")["settings"]
        e["settings_ok"] = SETTINGS[config].items() <= e["settings"].items()
        time.sleep(DWELL)
        subprocess.run(["sync", "-f", str(data)], check=True, timeout=60)
        device.settled()

        worker.go()
        worker.wait_for("effect_done")
        if point == "after_commit" and fault != "certain_loss":
            worker.go()
            e["seen_before"] = worker.wait_for("next_step")["seen"]
        reached = time.monotonic()
        if fault == "server_crash":
            postgres.kill()  # at once: PostgreSQL writes late records by itself soon
        canary = secrets.token_hex(12)
        (data / "canary").write_text(canary)  # deliberately not flushed
        switched = device.cut() if fault in LOSSES else device.sham()
        e["cut_ms"] = round(1000 * (time.monotonic() - reached), 1)
        e["probe_before"], e["probe_after"] = switched["before"], switched["after"]
        if fault == "certain_loss":
            worker.go()
            e["seen_before"] = worker.wait_for("next_step")["seen"]

        worker.kill()
        worker = None
        if postgres is not None:
            postgres.stop() if fault == "crash" else postgres.kill()  # twice is harmless
        e["effects_before"] = effects(ledger, execution)
        e["probe_late"] = device.probe()["probe"]
        cycled = device.cycle()
        e["block"], e["restored"] = cycled["block"], cycled["restored"]

        def content(name: str) -> str | None:
            path = data / name
            return path.read_text(errors="replace") if path.exists() else None

        e["baseline_after"] = content("baseline") == baseline
        e["canary_after"] = content("canary") == canary
        if postgres is not None:
            postgres.start()
        e["record_after"] = recorded(config, data, execution, out / execution, postgres)

        worker = Worker(config, execution, data, out / f"{execution}.log", recover=True)
        e["outcome"] = worker.wait_for("finished")["outcome"]
        e["effects_after"] = effects(ledger, execution)
    except Stopped:
        raise
    except Exception as error:  # noqa: BLE001 -- kept as a failed delivery
        e["error"] = f"{type(error).__name__}: {error}"
    finally:
        if worker is not None:
            worker.kill()
        left = device.remove()["left"]
    if left:
        raise Stopped(f"the device could not be removed: {left}")
    e["problems"] = problems(e)
    return e


# ----------------------------------------------------------------- the session


def session(device, mode: str, per_cell: int) -> Path:
    out = SCRATCH / f"{mode}-{time.strftime('%Y%m%dT%H%M%SZ', time.gmtime())}"
    out.mkdir(parents=True)
    ledger = out / "ledger.sqlite3"
    render_config(TEMPLATE, out / "mock-api.yaml", ledger_path=ledger, seed=SEED)
    freeze = subprocess.run([str(PYTHON), "-c", "import importlib.metadata as m, sys, "
                             "sqlite3; print(sys.version.split()[0], sqlite3.sqlite_version, "
                             "*(f'{d.name}=={d.version}' for d in m.distributions()))"],
                            capture_output=True, text=True, check=True).stdout.split()
    (out / "manifest.json").write_text(json.dumps({
        "mode": mode, "seed": SEED, "per_cell": per_cell, "dwell_s": DWELL,
        "real_device": device.real, "image": IMAGE, "kernel": os.uname().release,
        "worker_python": freeze[0], "worker_sqlite": freeze[1],
        "packages": sorted(freeze[2:]),
        "head": subprocess.run(["git", "rev-parse", "HEAD"], cwd=REPO, check=True,
                               capture_output=True, text=True).stdout.strip(),
    }, indent=1) + "\n")
    order, clock = random.Random(SEED), HostClock()
    provider = start_mock_api(out / "mock-api.yaml", port=API_PORT,
                              log_path=out / "mock-api.txt")
    try:
        with (out / "executions.jsonl").open("w") as results:
            for number in range(per_cell):
                for cell in order.sample(CELLS, len(CELLS)):  # every cell in each round
                    clock.stop_if_suspended()
                    execution = f"r{number:02d}-" + "-".join(cell)
                    e = execute(cell, execution, device, out, ledger)
                    results.write(json.dumps(e) + "\n")
                    results.flush()
                    print(f"  {execution:<52}", "delivered" if not e["problems"]
                          else "NOT DELIVERED: " + "; ".join(e["problems"]), flush=True)
    finally:
        provider.stop()
    print(f"results: {out}")
    return out


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("selftest", "smoke", "pilot"))
    parser.add_argument("--device-fd", type=int)
    args = parser.parse_args()
    if (args.device_fd is None) != (args.mode == "selftest"):
        parser.error("smoke and pilot are started by scripts/engine_pilot_device.py")
    device = Rewind() if args.device_fd is None else Device(args.device_fd)
    try:
        out = session(device, args.mode, PER_CELL if args.mode == "pilot" else 1)
    except Stopped as error:
        print(f"STOPPED: {error}. What was collected is kept.")
        return 1
    from experiments.engine_pilot.table import render
    print(render(out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
