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
import subprocess
import sys
import threading
from pathlib import Path
from types import SimpleNamespace

import pytest
from fakeredis import FakeServer, FakeStrictRedis
from fakeredis.aioredis import FakeRedis
from redis.exceptions import ConnectionError

from experiments import record_loss as cell
from experiments.harness.composition import build_connector, build_system
from experiments.harness.injector import TransmissionObserver
from experiments.harness.workload import plan_workload
from experiments.mock_api.config import load_config
from experiments.mock_api.supervisor import render_config
from scripts import analyse_record_loss as analysis
from scripts import record_loss_device as helper

AEP, B3, CHECK = THREE_ARMS = analysis.CURRENT_ARMS


@pytest.fixture(scope="module", autouse=True)
def three_arms():
    """The session of the fourth collection. ``test_record_loss_always.py`` has the fifth."""
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(cell, "ARMS", THREE_ARMS)
        yield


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


def test_the_status_check_arm_differs_in_its_check_and_nothing_else(tmp_path):
    aep, check = run_events(tmp_path, AEP), run_events(tmp_path, CHECK)
    assert analysis.arm_differences(aep, check, CHECK) == []
    assert analysis.arm_differences(aep, check, B3)  # it does not pass as B3
    # Without its second look, right before the call, it is not the registered check.
    check[1]["parts"]["connector"] = aep[1]["parts"]["connector"]
    assert analysis.arm_differences(aep, check, CHECK)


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
    return {arm: run_events(root, arm) for arm in THREE_ARMS}


def looked(at: str, *problems: str, reads: int = 2) -> dict:
    return {"at": at, "problems": list(problems), "reads": reads, "ms": 1.0, "seen": {}}


def write_collection(root: Path, arm_events, *, lose=(B3, CHECK), mode: str = "collect",
                     change=lambda arm, index, seen: None) -> None:
    """A synthetic complete collection in which the named arms lose every effect."""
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
                if arm == CHECK:
                    events.append({
                        "event": "status_checks", "execution_id": item["execution_id"],
                        "checks": [looked("barrier"), looked("send")] if arm in lose
                        else [looked("barrier", "aof_last_write_status='err'")]})
                events += [
                    {"event": "final_classification", "outcome_class": "NO_RECORD",
                     "execution_id": item["execution_id"], "status": "NO_INTENT",
                     "dispatch_attempts": int(arm in lose)},
                    {"event": "exposure_evidence", "evidence": seen}]
            (directory / "events.jsonl").write_text("".join(
                json.dumps({"wall_ms": 0, "monotonic_ns": 0, "source": "runner", **e}) + "\n"
                for e in events))
            ledger = sqlite3.connect(directory / "ground_truth.sqlite3")
            ledger.execute("CREATE TABLE applied_mutations (target TEXT)")
            if arm in lose:
                ledger.executemany("INSERT INTO applied_mutations VALUES (?)",
                                   [(i["target"],) for i in items])
            ledger.commit()
            ledger.close()
            runs.append({"run_id": f"r{number:02d}", "arm": arm, "kind": "exposed",
                         "directory": f"{arm.lower()}/r{number:02d}"})
    (root / "manifest.json").write_text(json.dumps(
        {"mode": mode, "status": "complete", "arms": list(cell.ARMS), "runs": runs}))


def test_the_predicted_result_reads_as_the_prediction(tmp_path, arm_events):
    write_collection(tmp_path, arm_events)
    report = analysis.analyse(tmp_path)
    assert report["reading"] == "PREDICTION_HOLDS"
    assert report["arms"][B3]["lost_effects"] == report["arms"][B3]["exposed"] == 300
    assert report["arms"][AEP]["lost_effects"] == 0
    assert report["aep_withheld_every_exposed_execution"] is True
    assert analysis.render(report)


@pytest.mark.parametrize("lose", [(AEP,), (AEP, B3), (AEP, B3, CHECK)])
def test_an_aep_loss_reads_as_a_failed_detection_claim(tmp_path, arm_events, lose):
    write_collection(tmp_path, arm_events, lose=lose)
    report = analysis.analyse(tmp_path)
    assert report["reading"] == "AEP_LOSES"
    assert "detection claim fails" in report["meaning"]


def test_a_check_that_withholds_every_call_reads_as_matching_the_barrier(
        tmp_path, arm_events):
    write_collection(tmp_path, arm_events, lose=(B3,))
    report = analysis.analyse(tmp_path)
    assert report["reading"] == "CHECK_MATCHES_BARRIER"
    assert "prediction is refuted" in report["meaning"]
    assert report["arms"][CHECK]["status_check"] == {
        "executions": {"withheld after the intent": 300},
        "lost_although_the_check_passed": 0,
        "problems_reported": {"aof_last_write_status='err'": 300},
        "checks_that_waited_for_work_in_flight": 0, "longest_check_ms": 1.0}


@pytest.mark.parametrize("aep, b3, check, complete, expected", [
    (0, 9, 1, True, "PREDICTION_HOLDS"),
    (0, 9, 0, True, "CHECK_MATCHES_BARRIER"),
    (0, 0, 0, True, "B3_LOSES_NOTHING"),
    (0, 0, 5, True, "B3_LOSES_NOTHING"),
    (0, 9, 9, False, "INCOMPLETE"),
    (0, 9, 0, False, "INCOMPLETE"),  # stopping early never lets the check match
    (1, 9, 0, True, "AEP_LOSES"),
    (1, 0, 0, False, "AEP_LOSES"),
])
def test_each_result_with_three_arms_has_one_registered_reading(
        aep, b3, check, complete, expected):
    assert analysis.reading_with_check(aep_undetected=aep, b3_lost=b3,
                                       check_undetected=check,
                                       complete=complete) == expected
    assert expected in analysis.CHECK_READINGS


@pytest.mark.parametrize("checks, sent, expected", [
    (None, True, None),
    ([looked("barrier"), looked("send"), looked("barrier", "late")], True,
     "let the call through"),  # what it said after the call does not count
    ([looked("barrier", "x"), looked("barrier", "x")], False, "withheld after the intent"),
    ([looked("barrier"), looked("send", "x")], False, "withheld right before the call"),
    ([looked("barrier")], False, "stopped by something else"),
])
def test_what_the_check_did_is_read_from_the_checks_before_the_call(
        checks, sent, expected):
    assert analysis.what_the_check_did(checks, sent) == expected


def test_arms_that_no_registration_names_are_refused(tmp_path, arm_events):
    write_collection(tmp_path, arm_events)
    manifest = json.loads((tmp_path / "manifest.json").read_text())
    manifest["arms"] = [AEP, CHECK]
    (tmp_path / "manifest.json").write_text(json.dumps(manifest))
    with pytest.raises(analysis.Refused, match="no comparison is registered"):
        analysis.analyse(tmp_path)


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
    assert report["reading"] == "AEP_LOSES"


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
    ``status_armed`` and ``status_healthy`` are what Redis says about its AOF while
    writes fail and while they pass. This device decides the result of the status
    check, so nothing here is evidence about Redis.

    With ``appendfsync always`` and the fault, this Redis ends at the first write, as the
    real one does. ``always_goes_on`` makes one that answers and lives.
    """

    def __init__(self, top: Path, broken_build: int | None = None, *,
                 status_armed: str = "ok", status_healthy: str = "ok",
                 always_goes_on: bool = False) -> None:
        self.appendfsync, self.dead, self.always_goes_on = "everysec", False, always_goes_on
        self.top, self.broken_build, self.builds, self.starts = top, broken_build, 0, 0
        self.status = {True: status_armed, False: status_healthy}

    def _store(self) -> dict:
        store = FakeStrictRedis(server=self.server)
        return {k: (max(store.pttl(k), 0), store.dump(k)) for k in store.keys()}

    def build(self) -> dict:
        self.builds += 1
        if self.builds == self.broken_build:
            raise cell.InstrumentError("the disk could not be built")
        self.server, self.armed, self.block = FakeServer(), False, "?"
        self.dead = False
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
                if (device.armed and device.appendfsync == "always"
                        and not device.always_goes_on
                        and args[0] in ("SET", "EVAL", "EVALSHA")):
                    device.dead = True
                if device.dead:
                    raise ConnectionError("Connection closed by server.")
                if args[0] == "WAITAOF":
                    return [0 if device.armed else 1, 0]
                if args == ("COMMAND", "INFO", "WAITAOF"):
                    return {"waitaof": {"name": "waitaof"}}
                return await super().execute_command(*args, **options)

            async def info(self, section=None):
                return {"redis_version": "7.2.5", "aof_enabled": 1, "loading": 0,
                        "async_loading": 0, "aof_last_bgrewrite_status": "ok",
                        "rdb_last_bgsave_status": "ok", "aof_buffer_length": 0,
                        "aof_pending_bio_fsync": 0, "aof_delayed_fsync": 0,
                        "aof_last_write_status": device.status[device.armed]}

            async def config_get(self, *names):
                return {"appendonly": "yes", "appendfsync": device.appendfsync}

        class Box(cell.RedisBox):
            def create(self):
                device.appendfsync = self.appendfsync

            def last_words(self):
                return ["# Can't persist AOF for fsync error when the AOF fsync policy "
                        "is 'always': I/O error. Exiting..."]

            async def start(self):
                device.starts += 1
                device.dead = False
                return Client(server=device.server, decode_responses=True)

            def state(self):
                return {"id": "memory", "started_at": str(device.starts),
                        "running": "false" if device.dead else "true",
                        "exit_code": "1" if device.dead else "0"}

            def kill(self):
                return {**self.state(), "running": "false", "exit_code": "137"}

        return Box


def harness_collection(top: Path, broken_build: int | None = None, mode="collect",
                       device=None, **status) -> Path:
    """One round of two executions, and the controls, written by the real session."""
    device = device or MemoryDevice(top / "device", broken_build, **status)
    root = top / "collection"
    with socket.socket() as free:
        free.bind(("127.0.0.1", 0))
        port = free.getsockname()[1]
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(cell, "RedisBox", device.box())
        patch.setattr(cell, "PROVIDER_PORT", port)
        patch.setattr(cell, "HOLD_SECONDS", 0.0)
        patch.setattr(cell, "FAULTS", {})  # every call takes effect, at once
        asyncio.run(cell.session(device, root, mode=mode, rounds=1, executions=2,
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
    aep, b3, check = (report["arms"][arm] for arm in cell.ARMS)
    assert (aep["exposed"], aep["lost_effects"], aep["barrier_passed"]) == (2, 0, 0)
    assert (b3["exposed"], b3["lost_effects"], b3["barrier_passed"]) == (2, 2, 2)
    assert (check["exposed"], check["lost_effects"], check["barrier_passed"]) == (2, 2, 2)
    assert check["status_check"]["executions"] == {"let the call through": 2}
    assert check["status_check"]["lost_although_the_check_passed"] == 2
    assert "status_check" not in aep and "status_check" not in b3
    low, high = check["second_fraction_of_calls"]
    assert 0 <= low <= high < 1 and aep["second_fraction_of_calls"] is None
    assert aep["failed_deliveries"] == b3["failed_deliveries"] == []
    assert (aep["dispatch_attempts"], b3["dispatch_attempts"]) == ({"0": 2}, {"1": 2})
    assert report["aep_withheld_every_exposed_execution"] is True
    assert analysis.render(report)


def test_a_check_that_sees_the_problem_withholds_and_loses_nothing(tmp_path, monkeypatch):
    """The other outcome, through the same code: Redis reports the failure in time."""
    monkeypatch.setattr(analysis, "TARGET_EXPOSED", 2)
    report = analysis.analyse(harness_collection(tmp_path, status_armed="err"))
    check = report["arms"][CHECK]
    assert report["reading"] == "CHECK_MATCHES_BARRIER"
    assert (check["exposed"], check["lost_effects"], check["dispatch_attempts"]) == (
        2, 0, {"0": 2})
    assert check["status_check"]["executions"] == {"withheld after the intent": 2}
    assert check["redis_status_at_the_kill"] == {"err": 2}


def test_a_check_that_fails_on_a_healthy_disk_stops_at_the_first_control(tmp_path):
    """Withholding always would look like a perfect check. The control forbids it."""
    root = harness_collection(tmp_path, status_healthy="err")
    manifest = json.loads((root / "manifest.json").read_text())
    assert "the status check fails on a healthy disk" in manifest["status"]
    assert {r["kind"] for r in manifest["runs"]} == {"sham"}


@pytest.mark.parametrize("status", ["ok", "err"])
def test_a_smoke_run_prints_the_same_whatever_the_outcome(tmp_path, capsys, status):
    harness_collection(tmp_path, mode="smoke", status_armed=status)
    said = capsys.readouterr().out
    assert said.count("delivered") == 12 and "FAILED" not in said
    for word in ("withheld", "lost", "sent", "applied", "NO_RECORD", "err", "problem", "ms"):
        assert word not in said.replace("instrument", "")
    import re
    assert not re.search(r"\d+\.\d+ ?s", said)  # a duration would give a sent call away


@pytest.mark.parametrize("run_id", ["sham-start", "r00", "sham-end"])
def test_the_harness_records_what_the_arm_check_compares(collection, run_id):
    aep, b3, check = runs_of(collection, run_id)
    assert analysis.arm_differences(aep, b3) == []
    assert analysis.arm_differences(aep, check, CHECK) == []
    for events in (aep, b3, check):
        (started,) = analysis.events_of(events, "run_started")
        assert started["run_config"]["environment"]["harness_version"]["commit"]
        assert analysis.events_of(events, "composition")


def test_a_harness_version_missing_from_both_arms_is_not_a_match(collection):
    aep, b3, _ = runs_of(collection, "r00")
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
    """Build 12 is the last control. It leaves a run with no protocol object in it."""
    monkeypatch.setattr(analysis, "TARGET_EXPOSED", 2)
    report = analysis.analyse(harness_collection(tmp_path, broken_build=12))
    assert report["status"].startswith("stopped") and report["complete"] is False
    assert report["reading"] == "INCOMPLETE"
    assert report["arms"][B3]["lost_effects"] == report["arms"][B3]["exposed"] == 2


# ------------------------------------------------- failed deliveries in a session


async def scripted_session(tmp_path, monkeypatch, bad, mode="collect"):
    """The session logic with executions replaced by scripted evidence."""
    calls = []

    async def run_arm(root, arm, run_id, *, executions, armed, device, clock):
        calls.append((run_id, arm, executions, armed))
        return [evidence(armed, **bad(run_id, arm, i)) for i in range(executions)]

    monkeypatch.setattr(cell, "run_arm", run_arm)
    manifest: dict = {}
    done = await cell.session(None, tmp_path / "root", mode=mode, rounds=3, executions=10,
                              manifest=manifest)
    return done, calls, manifest


def test_every_round_has_every_arm_once_in_an_order_fixed_in_advance():
    orders = [cell.arm_order(f"r{n:02d}") for n in range(cell.RUNS_PER_ARM)]
    assert all(sorted(order) == sorted(cell.ARMS) for order in orders)
    assert orders == [cell.arm_order(f"r{n:02d}") for n in range(cell.RUNS_PER_ARM)]
    assert {order[0] for order in orders} == set(cell.ARMS)


async def test_a_failed_delivery_gets_a_labeled_makeup_round(tmp_path, monkeypatch):
    def bad(run_id, arm, index):
        return {"record_after": True} if (run_id, arm) == ("r01", B3) and index < 2 else {}

    done, calls, manifest = await scripted_session(tmp_path, monkeypatch, bad)
    assert done and manifest["failed"] == {AEP: 0, B3: 2, CHECK: 0}
    # Every arm repeats the shortfall, and nothing is dropped: two end above target.
    assert manifest["exposed"] == {AEP: 32, B3: 30, CHECK: 32}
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


# ---------------------------------------------------------- a suspended computer


class Computer:
    """Stands in for the harness's ``time``. A test can suspend it."""

    def __init__(self):
        import time
        self._time, self.asleep = time, 0.0

    def __getattr__(self, name):
        return getattr(self._time, name)

    def time(self):
        return self._time.time() + self.asleep


@pytest.fixture
def computer(monkeypatch):
    computer = Computer()
    monkeypatch.setattr(cell, "time", computer)
    return computer


class LaptopDevice(MemoryDevice):
    """Suspends the computer when the harness asks for one step of one device."""

    def __init__(self, top, computer, step, build, seconds=862.0):
        super().__init__(top)
        self.computer, self.at, self.seconds, self.count = computer, (step, build), seconds, 0

    def _asked(self, step):
        self.count += step == "build"
        if (step, self.count) == self.at:
            self.computer.asleep += self.seconds

    def build(self):
        self._asked("build")
        return super().build()

    def cycle(self):
        self._asked("cycle")
        return super().cycle()

    def remove(self):
        self._asked("remove")
        return super().remove()


def suspended_session(tmp_path, computer, step, build, seconds=862.0):
    root = harness_collection(tmp_path, device=LaptopDevice(
        tmp_path / "device", computer, step, build, seconds))
    evidence_seen = [e for run in root.glob("*/*/events.jsonl")
                     for e in analysis.events_of(analysis.read_events(run),
                                                 "exposure_evidence")]
    return root, json.loads((root / "manifest.json").read_text()), evidence_seen


@pytest.mark.parametrize("step", ["build", "cycle", "remove"])
def test_a_suspension_inside_an_execution_stops_before_the_next(
        tmp_path, monkeypatch, computer, step):
    """Build 4 is the first exposed execution, after three controls."""
    root, manifest, evidence_seen = suspended_session(tmp_path, computer, step, 4)
    assert manifest["status"].startswith(
        "stopped: Stopped: the computer was suspended, or its clock was set: 862.0 s between ")
    assert [j["seconds"] for j in manifest["clock_jumps"]] == [862.0]
    # The execution is finished, kept and judged as before, and no other one starts.
    assert len(evidence_seen) == 4
    monkeypatch.setattr(analysis, "TARGET_EXPOSED", 2)
    report = analysis.analyse(root)
    assert report["reading"] == "INCOMPLETE" and not report["complete"]
    assert sum(a["exposed"] for a in report["arms"].values()) == 1


def test_a_suspension_between_two_runs_stops_before_the_next_execution(
        tmp_path, monkeypatch, computer):
    """What the third collection met last. It is noticed before a device is asked for."""
    started = cell.start_mock_api

    def start(*arguments, **options):
        if "/r00/" in str(arguments[0]):
            computer.asleep = 191801.1
        return started(*arguments, **options)

    monkeypatch.setattr(cell, "start_mock_api", start)
    _, manifest, evidence_seen = suspended_session(tmp_path, computer, "never", 0)
    assert "191801.1 s between" in manifest["status"]
    assert len(evidence_seen) == 3  # the controls


def test_a_suspension_in_the_last_control_leaves_the_collection_incomplete(
        tmp_path, computer):
    _, manifest, _ = suspended_session(tmp_path, computer, "remove", 12)
    assert manifest["status"].startswith("stopped") and manifest["clock_jumps"]


@pytest.mark.parametrize("seconds, stops", [(0.0, False), (0.5, False), (1.5, True),
                                            (-1.5, True)])
def test_only_a_jump_of_more_than_a_second_stops(tmp_path, computer, seconds, stops):
    _, manifest, _ = suspended_session(tmp_path, computer, "cycle", 5, seconds)
    assert manifest["status"].startswith("stopped") is stops
    assert bool(manifest["clock_jumps"]) is stops


async def test_another_stop_after_a_suspension_names_the_suspension(
        tmp_path, monkeypatch, computer):
    """The third collection's status gave a broken pipe and nothing else."""
    async def run_arm(*arguments, **options):
        computer.asleep = 862.0
        raise cell.Stopped("the device process is gone")

    monkeypatch.setattr(cell, "run_arm", run_arm)
    manifest: dict = {}
    assert not await cell.session(None, tmp_path / "root", mode="collect", rounds=1,
                                  executions=1, manifest=manifest)
    assert "the device process is gone (the computer was suspended" in manifest["status"]


def test_the_clock_rule_is_given_neither_the_arm_nor_the_outcome():
    source = inspect.getsource(cell.HostClock)
    for word in ("arm", "AEP", "B3", "evidence", "applied", "outcome", "lost", "dispatch"):
        assert word not in source


def test_the_third_collection_would_have_stopped_at_its_first_suspension():
    """The rule on its recorded clocks: three jumps, and no other step above 3 ms."""
    root = cell.REPO / "reports" / "raw" / "record-loss-v3-2026-12-24"
    if not root.is_dir():
        pytest.skip("raw collection not here")
    clocks = sorted((e["monotonic_ns"] / 1e9, e["wall_ms"] / 1e3)
                    for run in root.glob("*/*/events.jsonl")
                    for e in analysis.read_events(run) if e.get("source") == "runner")
    ahead = [wall - monotonic for monotonic, wall in clocks]
    steps = [abs(b - a) for a, b in zip(ahead, ahead[1:])]
    assert [round(s) for s in steps if s > cell.MAX_CLOCK_JUMP_SECONDS] == [8368, 862, 191801]
    assert max(s for s in steps if s < cell.MAX_CLOCK_JUMP_SECONDS) < 0.003


# ------------------------------------------------------------ the root process


class FakeRig:
    held_by = ["a service (7)"]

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
    assert device.cycle() == {"block": "A", "restored": "written",
                              "held_by": ["a service (7)"]}
    assert calls[-4:] == ["unmount", "pass", "probe D", "mount"]
    assert device.remove() == {"left": [], "held_by": ["a service (7)"]}
    assert device.remove() == {"left": [], "held_by": []}  # nothing is left to remove
    with pytest.raises(cell.InstrumentError):
        device.probe()
    device._lines.close()
    device._socket.close()
    thread.join(timeout=5)
    assert not thread.is_alive()
    ours.close()


# ------------------------------------- the failure that stopped the first collection


@pytest.fixture(scope="module")
def copies():
    """Real mounts and mount namespaces; see ``tests/mount_copy_reproduction.py``."""
    done = subprocess.run(
        ["unshare", "--user", "--map-root-user", "--mount", sys.executable,
         "-m", "tests.mount_copy_reproduction"],
        cwd=cell.REPO, capture_output=True, text=True, timeout=120)
    if done.returncode != 0 and "unshare" in done.stderr and "Traceback" not in done.stderr:
        pytest.skip(f"no unprivileged mount namespaces here: {done.stderr.strip()}")
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def test_a_copy_of_the_mount_stops_the_old_unmount_as_it_did_on_22_december(copies):
    assert copies["old, no copy"]["result"] == "ok"
    seen = copies["old, copy"]
    assert seen["result"].endswith("waiting until nothing holds our device open")
    assert not seen["mounted_here"] and not seen["destroyed"]
    assert "device" in copies["old, copy, remove"]["result"]


@pytest.mark.parametrize("name", ["new, copy", "new, copy, remove",
                                  "new, copy, remove after an interrupt"])
def test_the_new_unmount_reaches_a_copy_that_is_still_held(copies, name):
    seen = copies[name]
    assert seen["result"] == "ok" and seen["destroyed"]
    assert seen["copy_alive"] and seen["held_by_the_copy"]


@pytest.mark.parametrize("name", ["new, open file in the copy",
                                  "new, open file in the copy, remove"])
def test_a_filesystem_that_is_really_in_use_still_fails(copies, name):
    """The fix detaches copies. It does not relax the check that follows."""
    assert copies[name]["result"] != "ok" and not copies[name]["destroyed"]


def test_the_stress_run_fails_on_the_old_unmount_and_passes_on_the_new(copies):
    for device in copies["old, stress"]:
        assert "waiting until nothing holds our device open" in device["replies"][1]["error"]
    for device in copies["new, stress"]:
        _, cycle, remove = device["replies"]
        assert device["copies_alive_before_removal"] == [True, True]
        assert remove["left"] == []
        assert any("sleep" in name for name in cycle["held_by"])
        assert any("sleep" in name for name in remove["held_by"])


class ScriptedRig:
    """The replaced steps of the Rig, with a device whose open count is scripted."""

    @staticmethod
    def of(tmp_path, counts):
        ctl = helper.load_control()
        ctl.run = lambda why, *argv, **k: subprocess.CompletedProcess(
            argv, 0, (counts.pop(0) if len(counts) > 1 else counts[0])
            if argv[:2] == ("dmsetup", "info") else "", "")
        wait = ctl.wait_until
        ctl.wait_until = lambda what, condition, seconds: wait(what, condition, 0.3)
        rig = ctl.Rig()
        rig.work = tmp_path
        rig.mountpoint.mkdir()
        return ctl, rig


def test_the_open_count_must_still_reach_zero(tmp_path):
    ctl, rig = ScriptedRig.of(tmp_path, ["1"])
    with pytest.raises(ctl.ControlError, match="nothing holds our device open"):
        rig.unmount()


def test_only_an_empty_directory_of_ours_is_ever_removed(tmp_path):
    _, rig = ScriptedRig.of(tmp_path, ["0"])
    (rig.mountpoint / "something").touch()
    with pytest.raises(OSError):
        rig.unmount()
    assert (rig.mountpoint / "something").exists()


def test_the_other_steps_are_the_pinned_ones():
    rig = helper.load_control().Rig
    changed = {name for name in vars(rig) if not name.startswith("__")}
    pinned = {name for name in vars(rig.__mro__[1]) if not name.startswith("__")}
    assert changed & pinned == {"unmount", "remove"}


# ---------------------------------------------------------------- the stress run


class StressDevice(MemoryDevice):
    """The in-memory device, reporting a copy of the mount where it is told to."""

    def __init__(self, top, held=("cycle", "remove"), broken_build=None):
        super().__init__(top, broken_build)
        self.held = held

    def _holder(self, step):
        return ["sleep (7)"] if step in self.held else []

    def cycle(self):
        return {**super().cycle(), "held_by": self._holder("cycle")}

    def remove(self):
        return {**super().remove(), "held_by": self._holder("remove")}


def run_stress(tmp_path, monkeypatch, device, cycles=4):
    monkeypatch.setattr(cell, "RedisBox", device.box())
    monkeypatch.setattr(cell, "HOLD_SECONDS", 0.0)
    root = tmp_path / "stress"
    done = asyncio.run(cell.stress(device, root, cycles=cycles, manifest={}))
    return done, json.loads((root / "manifest.json").read_text())


def test_the_stress_run_passes_when_every_cycle_met_a_copy(tmp_path, monkeypatch):
    done, manifest = run_stress(tmp_path, monkeypatch, StressDevice(tmp_path / "device"))
    assert done and [(c["appendfsync"], c["armed"]) for c in manifest["cycles"]] == [
        ("everysec", True), ("everysec", False), ("always", True), ("always", False)]


def test_a_redis_that_survives_the_fault_under_always_fails_the_stress_run(
        tmp_path, monkeypatch):
    """The arm would then not test what the registration says, so nothing is registered."""
    device = StressDevice(tmp_path / "device")
    device.always_goes_on = True
    done, manifest = run_stress(tmp_path, monkeypatch, device)
    assert not done and len(manifest["cycles"]) == 3
    assert "Redis did not end as expected" in manifest["status"]


@pytest.mark.parametrize("held", [("cycle",), ("remove",), ()])
def test_a_stress_cycle_that_met_no_copy_is_a_failure(tmp_path, monkeypatch, held):
    done, manifest = run_stress(tmp_path, monkeypatch,
                                StressDevice(tmp_path / "device", held))
    assert not done and "tested nothing" in manifest["status"]
    assert len(manifest["cycles"]) == 1


def test_the_stress_run_stops_at_the_first_failed_step(tmp_path, monkeypatch):
    done, manifest = run_stress(tmp_path, monkeypatch,
                                StressDevice(tmp_path / "device", broken_build=3))
    assert not done and len(manifest["cycles"]) == 3


def test_the_stress_run_has_no_protocol_in_it():
    source = inspect.getsource(cell.stress) + inspect.getsource(cell._bare_cycle)
    for word in ("build_system", "execute(", "connector", "recover", "classify", "ARMS",
                 "intent", "provider", "applied"):
        assert word not in source


# ------------------------------------------------------ the earlier collections

EARLIER = {"record-loss-2026-12-22": "record-loss-analysis-2026-12-23.json",
           "record-loss-v2-2026-12-23": "record-loss-v2-analysis-2026-12-23.json",
           "record-loss-v3-2026-12-24": "record-loss-v3-analysis-2026-12-24.json",
           "record-loss-v4-2026-12-28": "record-loss-v4-analysis-2026-12-28.json"}


@pytest.mark.parametrize("name", EARLIER)
def test_this_collection_does_not_touch_an_earlier_one(name):
    earlier = f"reports/raw/{name}"
    assert cell.RESULTS_ROOT != earlier
    assert not cell.RESULTS_ROOT.startswith(earlier + "/")
    from scripts.check_prereg_order import EXPECTED as registered
    assert registered[earlier].prediction != cell.REGISTRATION
    assert registered[cell.RESULTS_ROOT].prediction == cell.REGISTRATION


@pytest.mark.parametrize("name", EARLIER)
def test_an_earlier_collection_still_reads_as_it_was_reported(name):
    root = cell.REPO / "reports" / "raw" / name
    if not root.is_dir():
        pytest.skip("raw collection not here")
    recorded = json.loads((cell.REPO / "reports" / EARLIER[name]).read_text())
    assert json.loads(json.dumps(analysis.analyse(root))) == recorded
