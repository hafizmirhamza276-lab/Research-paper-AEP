"""The record-loss cell fails loudly when it should.

No root, Docker or Redis is needed. ``tests/record_loss_simulation.py`` runs the
same harness against real Redis containers, by hand. The analysis is tested twice:
on hand-built events, which can say anything, and on events that the harness itself
wrote, which show that the two agree on every field.
"""

from __future__ import annotations

import asyncio
import copy
import hashlib
import inspect
import json
import shutil
import socket
import sqlite3
import threading
from pathlib import Path
from types import SimpleNamespace

import pytest
from fakeredis import FakeServer, FakeStrictRedis
from fakeredis.aioredis import FakeRedis

from experiments import record_loss as cell
from experiments.harness.composition import build_connector, build_system
from experiments.harness.injector import TransmissionObserver
from experiments.harness.workload import plan_workload
from experiments.mock_api.config import load_config
from experiments.mock_api.supervisor import render_config
from scripts import analyse_record_loss as analysis
from scripts import record_loss_device as helper

AEP, B3 = cell.ARMS


def evidence(armed: bool = True, **changes) -> dict:
    """A perfect delivery, with the given fields changed."""
    column = 0 if armed else 1
    good = {name: value[column] for name, value in cell.EXPECTED.items()}
    return {"armed": armed, "fault_device": "253:0", "ledger_devices": ["8:48"],
            **good, **changes}


# ---------------------------------------------------------------- the delivery


def test_a_perfect_delivery_and_a_perfect_control_pass():
    assert cell.exposure_failures(evidence(armed=True)) == []
    assert cell.exposure_failures(evidence(armed=False)) == []


@pytest.mark.parametrize("field, value", [
    ("probe_after_switch", "written"),   # the switch did nothing
    ("probe_before_kill", "written"),    # it did not last
    ("block_after", "C"),                # a write landed while it was "failing"
])
def test_a_fault_that_does_not_land_is_not_an_exposure(field, value):
    assert any(field in p for p in cell.exposure_failures(evidence(**{field: value})))


@pytest.mark.parametrize("field", ["record_after", "record_on_disk",
                                   "canary_after", "canary_on_disk"])
def test_a_surviving_record_is_not_an_exposure(field):
    assert any(field in p for p in cell.exposure_failures(evidence(**{field: True})))


@pytest.mark.parametrize("field", sorted(cell.EXPECTED))
@pytest.mark.parametrize("armed", [True, False])
def test_evidence_that_was_not_observed_is_a_failure(armed, field):
    seen = evidence(armed)
    del seen[field]
    assert cell.exposure_failures(seen)


def test_a_ledger_on_the_failing_device_is_a_failure():
    assert cell.exposure_failures(evidence(ledger_devices=["8:48", "253:0"]))
    assert cell.exposure_failures(evidence(ledger_devices=[]))


def test_an_instrument_error_is_a_failure():
    assert cell.exposure_failures(evidence(error="docker start: timeout"))


def test_the_delivery_check_is_given_neither_the_arm_nor_the_outcome():
    source = inspect.getsource(cell.exposure_failures) + repr(cell.EXPECTED)
    for word in ("system", "AEP_FULL", "B3_", "applied", "outcome", "lost", "dispatch"):
        assert word not in source


async def test_the_protocol_does_not_go_on_unless_the_switch_took_effect():
    wrote = []

    async def canary():
        wrote.append(1)
        return True

    point = SimpleNamespace(name="DURING_INTENT_CAS")
    broken = cell.FaultPoint(switch=lambda: {"before": "written", "after": "written"},
                             wanted="EIO", write_canary=canary, evidence={})
    with pytest.raises(cell.InstrumentError):
        await broken.checkpoint(point)
    assert not wrote

    works = cell.FaultPoint(switch=lambda: {"before": "written", "after": "EIO"},
                            wanted="EIO", write_canary=canary, evidence={})
    await works.checkpoint(point)
    assert works.evidence["canary_accepted"] is True


# --------------------------------------------------------- the two arms differ


def built(tmp_path: Path, arm: str):
    """The real protocol object of one arm, and the configuration behind it."""
    config = cell.run_config(tmp_path, arm, "r00", 10)
    config.results_dir.mkdir(parents=True)
    render_config(cell.TEMPLATE, config.mock_api_config_path,
                  ledger_path=config.results_dir / "ground_truth.sqlite3",
                  seed=config.seed, pair_seed=config.seed, fault_overrides=cell.FAULTS)
    redis = SimpleNamespace(register_script=lambda source: source)
    connector = TransmissionObserver(connector=build_connector(config),
                                     emit=lambda *a, **k: None)
    system = build_system(config, redis_client=redis, lock_manager=object(),
                          connector=connector, crash_injector=object())
    return config, system


def run_events(tmp_path: Path, arm: str) -> list[dict]:
    config, system = built(tmp_path, arm)
    echo = {**config._body(), "environment": {"harness_version": {"commit": "x"}}}
    return [
        {"event": "run_started", "run_config": echo, "hold_seconds": cell.HOLD_SECONDS,
         "mock_api_config": load_config(config.mock_api_config_path).echo(),
         "workload": {"items": [i.echo() for i in plan_workload(config)]}},
        {"event": "composition", "parts": cell.composition_of(system)},
    ]


def test_the_real_arms_differ_in_the_barrier_and_nothing_else(tmp_path):
    aep, b3 = run_events(tmp_path, AEP), run_events(tmp_path, B3)
    assert analysis.arm_differences(aep, b3) == []
    assert aep[1]["parts"]["barrier"] != b3[1]["parts"]["barrier"]


@pytest.mark.parametrize("change", [
    lambda e: e[0]["run_config"].update(durability_timeout_ms=1),
    lambda e: e[0]["run_config"].update(seed=1),
    lambda e: e[0]["mock_api_config"].update(seed=1),
    lambda e: e[0]["workload"]["items"][0].update(amount_minor=-1),
    lambda e: e[0].update(hold_seconds=9.0),
    lambda e: e[0]["run_config"]["environment"].update(harness_version="other"),
    lambda e: e[1]["parts"].update(policy="other"),
    lambda e: e[1]["parts"].update(store="Other"),
    # An execution counts as exposed, but what ran it was not recorded.
    lambda e: e.__setitem__(1, {"event": "exposure_evidence", "evidence": evidence()}),
])
def test_any_other_difference_between_the_arms_is_found(tmp_path, change):
    aep, b3 = run_events(tmp_path, AEP), run_events(tmp_path, B3)
    change(b3)
    assert analysis.arm_differences(aep, b3)


def test_the_same_barrier_in_both_arms_is_found(tmp_path):
    aep, b3 = run_events(tmp_path, AEP), run_events(tmp_path, B3)
    b3[1]["parts"]["barrier"] = aep[1]["parts"]["barrier"]
    assert analysis.arm_differences(aep, b3)


def test_the_harness_never_branches_on_the_arm():
    source = "".join(inspect.getsource(f) for f in (
        cell._exposed_execution, cell.run_execution, cell.recover, cell.run_arm,
        cell.FaultPoint))
    for word in ("AEP_FULL", "B3_", "ARMS", "uses_durability_barrier", "if arm ",
                 "arm =="):
        assert word not in source


# ---------------------------------------------------------------- the analysis


@pytest.mark.parametrize("aep, b3, complete, expected", [
    (0, 1, True, "PREDICTION_HOLDS"),
    (0, 0, True, "NEITHER_LOSES"),
    (1, 1, True, "BOTH_LOSE"),
    (1, 0, True, "ONLY_AEP_LOSES"),
    (0, 9, False, "INCOMPLETE"),
    (1, 0, False, "ONLY_AEP_LOSES"),  # stopping early never hides an AEP loss
    (1, 9, False, "BOTH_LOSE"),
])
def test_each_result_has_one_registered_reading(aep, b3, complete, expected):
    assert analysis.reading(aep_undetected=aep, b3_lost=b3, complete=complete) == expected


@pytest.fixture(scope="module")
def arm_events(tmp_path_factory):
    root = tmp_path_factory.mktemp("arms")
    return {arm: run_events(root, arm) for arm in cell.ARMS}


def write_collection(root: Path, arm_events, *, lose: str = B3, mode: str = "collect",
                     change=lambda arm, index, seen: None) -> None:
    """A synthetic complete collection in which one arm loses every effect."""
    runs = []
    for number in range(cell.RUNS_PER_ARM):
        for arm in cell.ARMS:
            started, parts = copy.deepcopy(arm_events[arm])
            directory = root / arm.lower() / f"r{number:02d}"
            directory.mkdir(parents=True)
            items = started["workload"]["items"]
            for item in items:
                item["execution_id"] = f"{number}-{item['execution_index']}"
                item["target"] = f"account-{item['execution_id']}"
            events = [started, parts]
            for index, item in enumerate(items):
                seen = evidence(execution_id=item["execution_id"])
                change(arm, number * 10 + index, seen)
                events += [
                    {"event": "final_classification", "outcome_class": "NO_RECORD",
                     "execution_id": item["execution_id"], "status": "NO_INTENT",
                     "dispatch_attempts": int(arm == lose)},
                    {"event": "exposure_evidence", "evidence": seen}]
            (directory / "events.jsonl").write_text("".join(
                json.dumps({"wall_ms": 0, "monotonic_ns": 0, "source": "runner", **e}) + "\n"
                for e in events))
            ledger = sqlite3.connect(directory / "ground_truth.sqlite3")
            ledger.execute("CREATE TABLE applied_mutations (target TEXT)")
            if arm == lose:
                ledger.executemany("INSERT INTO applied_mutations VALUES (?)",
                                   [(i["target"],) for i in items])
            ledger.commit()
            ledger.close()
            runs.append({"run_id": f"r{number:02d}", "arm": arm, "kind": "exposed",
                         "directory": f"{arm.lower()}/r{number:02d}"})
    (root / "manifest.json").write_text(json.dumps(
        {"mode": mode, "status": "complete", "runs": runs}))


def test_the_predicted_result_reads_as_the_prediction(tmp_path, arm_events):
    write_collection(tmp_path, arm_events)
    report = analysis.analyse(tmp_path)
    assert report["reading"] == "PREDICTION_HOLDS"
    assert report["arms"][B3]["lost_effects"] == report["arms"][B3]["exposed"] == 300
    assert report["arms"][AEP]["lost_effects"] == 0
    assert report["aep_withheld_every_exposed_execution"] is True
    assert analysis.render(report)


def test_an_aep_loss_reads_as_a_failed_detection_claim(tmp_path, arm_events):
    write_collection(tmp_path, arm_events, lose=AEP)
    report = analysis.analyse(tmp_path)
    assert report["reading"] == "ONLY_AEP_LOSES"
    assert "detection claim fails" in report["meaning"]


def test_an_undetected_duplicate_also_fails_the_claim(tmp_path, arm_events):
    write_collection(tmp_path, arm_events)
    directory = tmp_path / AEP.lower() / "r00"
    text = (directory / "events.jsonl").read_text()
    (directory / "events.jsonl").write_text(
        text.replace('"NO_RECORD"', '"CONFIRMED_APPLIED"', 1))
    ledger = sqlite3.connect(directory / "ground_truth.sqlite3")
    ledger.executemany("INSERT INTO applied_mutations VALUES (?)", [("account-0-0",)] * 2)
    ledger.commit()
    ledger.close()
    report = analysis.analyse(tmp_path)
    assert report["arms"][AEP]["lost_effects"] == 0
    assert report["arms"][AEP]["undetected_duplicates"] == 1
    assert report["reading"] == "BOTH_LOSE"


def test_a_failed_delivery_leaves_the_arm_short_and_stays_listed(tmp_path, arm_events):
    """The analysis trusts the evidence, not the manifest's word "complete"."""
    def survives(arm, index, seen):
        if arm == B3 and index == 7:
            seen["record_after"] = True

    write_collection(tmp_path, arm_events, change=survives)
    report = analysis.analyse(tmp_path)
    assert report["arms"][B3]["exposed"] == 299
    (failed,) = report["arms"][B3]["failed_deliveries"]
    assert failed["applied"] == 1 and "record_after" in failed["problems"][0]
    assert report["reading"] == "INCOMPLETE"


def test_a_smoke_run_cannot_be_analyzed_as_data(tmp_path, arm_events):
    write_collection(tmp_path, arm_events, mode="smoke")
    with pytest.raises(analysis.Refused):
        analysis.analyse(tmp_path)


# --------------------------------------- the analysis on what the harness writes


class MemoryDevice:
    """The device and the Redis on it, in memory. Everything else is real.

    ``armed`` makes ``WAITAOF`` fail; the remount puts back what was stored at the
    switch. ``broken_build`` names the one build, counted from 1, that fails.
    """

    def __init__(self, top: Path, broken_build: int | None = None) -> None:
        self.top, self.broken_build, self.builds, self.starts = top, broken_build, 0, 0

    def _store(self) -> dict:
        store = FakeStrictRedis(server=self.server)
        return {k: (max(store.pttl(k), 0), store.dump(k)) for k in store.keys()}

    def build(self) -> dict:
        self.builds += 1
        if self.builds == self.broken_build:
            raise cell.InstrumentError("the disk could not be built")
        self.server, self.armed, self.block = FakeServer(), False, "?"
        shutil.rmtree(self.top, ignore_errors=True)
        (self.top / "redis" / "appendonlydir").mkdir(parents=True)
        return {"mountpoint": str(self.top), "device": "simulated"}

    def _write(self, marker: str) -> str:
        if self.armed:
            return "EIO"
        self.block = marker
        return "written"

    def arm(self) -> dict:
        before, self.kept, self.armed = self._write("A"), self._store(), True
        return {"before": before, "after": self._write("B")}

    def sham(self) -> dict:
        return {"before": self._write("A"), "after": self._write("B")}

    def probe(self) -> dict:
        return {"probe": self._write("C")}

    def cycle(self) -> dict:
        kept = self.kept if self.armed else self._store()
        self.server, self.armed, block = FakeServer(), False, self.block
        store = FakeStrictRedis(server=self.server)
        for key, (ttl, value) in kept.items():
            store.restore(key, ttl, value)
        (self.top / "redis" / "appendonlydir" / "aof").write_bytes(
            b"".join(value for _, value in kept.values()))
        return {"block": block, "restored": self._write("D")}

    def remove(self) -> dict:
        return {"left": []}

    def box(self) -> type:
        device = self

        class Client(FakeRedis):
            async def execute_command(self, *args, **options):
                if args[0] == "WAITAOF":
                    return [0 if device.armed else 1, 0]
                if args == ("COMMAND", "INFO", "WAITAOF"):
                    return {"waitaof": {"name": "waitaof"}}
                return await super().execute_command(*args, **options)

            async def info(self, section=None):
                return {"redis_version": "7.2.5", "aof_enabled": 1}

            async def config_get(self, *names):
                return {"appendonly": "yes", "appendfsync": "everysec"}

        class Box(cell.RedisBox):
            def create(self):
                return None

            async def start(self):
                device.starts += 1
                return Client(server=device.server, decode_responses=True)

            def state(self):
                return {"id": "memory", "started_at": str(device.starts),
                        "running": "true", "exit_code": "0"}

            def kill(self):
                return {**self.state(), "running": "false", "exit_code": "137"}

        return Box


def harness_collection(top: Path, broken_build: int | None = None) -> Path:
    """One pair of two executions, and the controls, written by the real session."""
    device, root = MemoryDevice(top / "device", broken_build), top / "collection"
    with socket.socket() as free:
        free.bind(("127.0.0.1", 0))
        port = free.getsockname()[1]
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(cell, "RedisBox", device.box())
        patch.setattr(cell, "PROVIDER_PORT", port)
        patch.setattr(cell, "HOLD_SECONDS", 0.0)
        patch.setattr(cell, "FAULTS", {})  # every call takes effect, at once
        asyncio.run(cell.session(device, root, mode="collect", pairs=1, executions=2,
                                 manifest={}))
    return root


@pytest.fixture(scope="module")
def harness_written(tmp_path_factory):
    return harness_collection(tmp_path_factory.mktemp("harness"))


@pytest.fixture
def collection(harness_written, tmp_path, monkeypatch):
    """A copy that a test may damage, with the size the session was asked for."""
    monkeypatch.setattr(analysis, "TARGET_EXPOSED", 2)
    return Path(shutil.copytree(harness_written, tmp_path / "copy"))


def runs_of(root: Path, run_id: str) -> list[list[dict]]:
    return [analysis.read_events(root / arm.lower() / run_id / "events.jsonl")
            for arm in cell.ARMS]


def test_the_analysis_reads_what_the_harness_writes(collection):
    report = analysis.analyse(collection)
    assert report["status"] == "complete" and report["complete"] is True
    assert report["reading"] == "PREDICTION_HOLDS"
    aep, b3 = report["arms"][AEP], report["arms"][B3]
    assert (aep["exposed"], aep["lost_effects"], aep["barrier_passed"]) == (2, 0, 0)
    assert (b3["exposed"], b3["lost_effects"], b3["barrier_passed"]) == (2, 2, 2)
    assert aep["failed_deliveries"] == b3["failed_deliveries"] == []
    assert (aep["dispatch_attempts"], b3["dispatch_attempts"]) == ({"0": 2}, {"1": 2})
    assert report["aep_withheld_every_exposed_execution"] is True
    assert analysis.render(report)


@pytest.mark.parametrize("run_id", ["sham-start", "r00", "sham-end"])
def test_the_harness_records_what_the_arm_check_compares(collection, run_id):
    aep, b3 = runs_of(collection, run_id)
    assert analysis.arm_differences(aep, b3) == []
    for events in (aep, b3):
        (started,) = analysis.events_of(events, "run_started")
        assert started["run_config"]["environment"]["harness_version"]["commit"]
        assert analysis.events_of(events, "composition")


def test_a_harness_version_missing_from_both_arms_is_not_a_match(collection):
    aep, b3 = runs_of(collection, "r00")
    for events in (aep, b3):
        (started,) = analysis.events_of(events, "run_started")
        del started["run_config"]["environment"]["harness_version"]
    assert analysis.arm_differences(aep, b3) == ["harness version: not recorded"]


def test_the_ledger_is_whole_without_the_files_git_ignores(collection):
    assert not [*collection.rglob("*.sqlite3-wal"), *collection.rglob("*.sqlite3-shm")]
    ledger = collection / B3.lower() / "r00" / "ground_truth.sqlite3"
    assert sum(analysis.oracle_effects_by_target(ledger).values()) == 2


def test_a_run_the_harness_never_merged_is_not_skipped(collection):
    (collection / B3.lower() / "r00" / "events.jsonl").unlink()
    with pytest.raises(analysis.Refused, match="never merged"):
        analysis.analyse(collection)


def test_a_control_that_dies_at_its_disk_does_not_hide_the_collection(
        tmp_path, monkeypatch):
    """Build 8 is the last control. It leaves a run with no protocol object in it."""
    monkeypatch.setattr(analysis, "TARGET_EXPOSED", 2)
    report = analysis.analyse(harness_collection(tmp_path, broken_build=8))
    assert report["status"].startswith("stopped") and report["complete"] is False
    assert report["reading"] == "INCOMPLETE"
    assert report["arms"][B3]["lost_effects"] == report["arms"][B3]["exposed"] == 2


# ------------------------------------------------- failed deliveries in a session


async def scripted_session(tmp_path, monkeypatch, bad, mode="collect"):
    """The session logic with executions replaced by scripted evidence."""
    calls = []

    async def run_arm(root, arm, run_id, *, executions, armed, device):
        calls.append((run_id, arm, executions, armed))
        return [evidence(armed, **bad(run_id, arm, i)) for i in range(executions)]

    monkeypatch.setattr(cell, "run_arm", run_arm)
    manifest: dict = {}
    done = await cell.session(None, tmp_path / "root", mode=mode, pairs=3, executions=10,
                              manifest=manifest)
    return done, calls, manifest


async def test_a_failed_delivery_gets_a_labeled_makeup_pair(tmp_path, monkeypatch):
    def bad(run_id, arm, index):
        return {"record_after": True} if (run_id, arm) == ("r01", B3) and index < 2 else {}

    done, calls, manifest = await scripted_session(tmp_path, monkeypatch, bad)
    assert done and manifest["failed"] == {AEP: 0, B3: 2}
    # Both arms repeat the shortfall, and nothing is dropped: AEP ends above target.
    assert manifest["exposed"] == {AEP: 32, B3: 30}
    assert {r["kind"] for r in manifest["runs"] if r["run_id"] == "makeup-00"} == {"makeup"}
    assert calls[-1][3] is False  # the closing control still runs last


async def test_too_many_failed_deliveries_stop_the_collection(tmp_path, monkeypatch):
    done, _, manifest = await scripted_session(
        tmp_path, monkeypatch,
        lambda run_id, arm, i: {"record_after": True} if arm == B3 and "sham" not in run_id
        else {})
    assert not done and manifest["status"].startswith("stopped")
    assert manifest["failed"][B3] == cell.MAX_FAILED_PER_ARM + 10  # checked per run


async def test_a_failed_control_stops_before_any_exposed_execution(tmp_path, monkeypatch):
    done, calls, _ = await scripted_session(
        tmp_path, monkeypatch, lambda run_id, arm, i: {"record_after": False})
    assert not done and all(run_id == "sham-start" for run_id, *_ in calls)


# ------------------------------------------------------------ the root process


class FakeRig:
    def __init__(self, calls, root):
        self.calls, self.work = calls, root
        self.mountpoint = root / "mnt"

    def build(self):
        self.calls.append("build")
        (self.mountpoint / "redis").mkdir(parents=True)

    def switch(self, *, armed):
        self.calls.append("armed" if armed else "pass")

    def unmount(self):
        self.calls.append("unmount")

    def mount(self):
        self.calls.append("mount")

    def remove(self):
        self.calls.append("remove")
        return []


def device_server(tmp_path):
    import os
    calls: list[str] = []
    ctl = SimpleNamespace(
        Rig=lambda: FakeRig(calls, tmp_path), run=lambda why, *argv: calls.append(argv[0]),
        probe_write=lambda m: calls.append(f"probe {m}") or "written",
        probe_read=lambda: "A", device_number=lambda p: "253:0", DM_PATH="x",
        log=lambda text: None)
    return helper.DeviceServer(ctl, os.getuid(), os.getgid()), calls


def test_root_runs_only_the_control_script_that_passed(tmp_path):
    assert (hashlib.sha256(helper.CONTROL.read_bytes()).hexdigest()
            == helper.CONTROL_SHA256)
    assert helper.load_control().Rig
    changed = tmp_path / "control.py"
    changed.write_bytes(helper.CONTROL.read_bytes() + b"\n")
    with pytest.raises(SystemExit):
        helper.load_control(changed)


def test_the_sham_and_the_fault_issue_the_same_steps(tmp_path):
    server, calls = device_server(tmp_path)
    server.answer("build")
    calls.clear()
    server.answer("arm")
    armed = list(calls)
    calls.clear()
    server.answer("sham")
    assert armed == ["sync", "probe A", "armed", "probe B"]
    assert calls == ["sync", "probe A", "pass", "probe B"]


@pytest.mark.parametrize("word", ["arm", "sham", "probe", "cycle", "", "arm /dev/sda", "rm"])
def test_the_root_process_refuses_anything_else(tmp_path, word):
    server, calls = device_server(tmp_path)
    assert "error" in server.answer(word)  # no device exists yet, or no such word
    assert calls == []


def test_the_two_halves_understand_each_other(tmp_path):
    server, calls = device_server(tmp_path)
    ours, theirs = socket.socketpair()
    thread = threading.Thread(target=helper.serve, args=(server, ours, lambda: False))
    thread.start()
    device = cell.SocketDevice(theirs.detach())
    assert device.build()["device"] == "253:0"
    assert device.arm() == {"before": "written", "after": "written"}
    assert device.cycle() == {"block": "A", "restored": "written"}
    assert calls[-4:] == ["unmount", "pass", "probe D", "mount"]
    assert device.remove() == {"left": []}
    with pytest.raises(cell.InstrumentError):
        device.probe()
    device._lines.close()
    device._socket.close()
    thread.join(timeout=5)
    assert not thread.is_alive()
    ours.close()
