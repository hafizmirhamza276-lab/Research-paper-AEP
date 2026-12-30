"""The phase 111 pilot: its judging rules, and the names its root half may touch."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

from experiments.engine_pilot.harness import CELLS, CONFIGS, IMAGE, SETTINGS, problems
from experiments.engine_pilot.table import controls, render

REPO = Path(__file__).resolve().parents[1]


def row(config: str, point: str, fault: str, **changes) -> dict:
    lossy = fault in ("loss", "certain_loss")
    base = {
        "execution": f"{config}-{point}-{fault}", "config": config, "point": point,
        "fault": fault, "real_device": True, "settings_ok": True, "effects_before": 1,
        "seen_before": True, "probe_before": "written",
        "probe_after": "EIO" if lossy else "written",
        "probe_late": "EIO" if lossy else "written", "block": "A" if lossy else "C",
        "restored": "written", "baseline_after": True, "canary_after": not lossy,
        "record_after": not lossy, "outcome": "completed",
        "effects_after": 2 if lossy else 1, "cut_ms": 1.0}
    base.update(changes)
    base["problems"] = problems(base)
    return base


def test_every_cell_is_distinct_and_every_configuration_is_checked():
    assert len(set(CELLS)) == len(CELLS)
    assert set(CONFIGS) == set(SETTINGS) == {config for config, _, _ in CELLS}


@pytest.mark.parametrize("cell", CELLS)
def test_a_good_execution_is_delivered(cell):
    assert row(*cell)["problems"] == []


@pytest.mark.parametrize("field, value", [
    ("canary_after", True), ("probe_after", "written"), ("block", "C"),
    ("baseline_after", False), ("seen_before", False), ("settings_ok", False),
    ("effects_before", 0), ("error", "x")])
def test_a_fault_that_did_not_work_is_not_delivered(field, value):
    assert row("dbos-default", "after_commit", "loss", **{field: value})["problems"]


@pytest.mark.parametrize("effects, record", [(1, True), (1, False), (2, True), (2, False)])
def test_the_results_do_not_decide_the_delivery(effects, record):
    assert not row("dbos-default", "after_commit", "loss", effects_after=effects,
                   record_after=record)["problems"]


def test_controls_must_run_and_must_hold():
    crash = row("dbos-default", "after_commit", "crash")
    certain = row("dbos-weaker", "after_commit", "certain_loss")
    assert controls([crash, certain]) == []
    assert controls([crash])
    assert controls([certain])
    assert controls([{**crash, "record_after": False}, certain])
    assert controls([crash, {**certain, "record_after": True}])


def test_a_selftest_is_never_shown_as_a_result(tmp_path):
    rows = [row(*cell, real_device=False) for cell in CELLS]
    (tmp_path / "executions.jsonl").write_text("\n".join(map(json.dumps, rows)))
    assert render(tmp_path).startswith("**SELFTEST")


def test_the_root_half_uses_only_its_own_names():
    path = REPO / "scripts" / "engine_pilot_device.py"
    spec = importlib.util.spec_from_file_location("engine_pilot_device", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    base, ctl = module.load()
    assert module.IMAGE == IMAGE == ctl.IMAGE
    names = (ctl.WORK_PREFIX, ctl.DM_NAME, ctl.DM_PATH, ctl.CONTAINER)
    assert all("aep-p111-" in name for name in names)
    assert ctl.PROBE_OFFSET >= ctl.DEVICE_BYTES - ctl.RESERVED_BYTES
    server = module.server_class(base)(ctl, 1000, 1000)
    for word in ("arm", "cut", "sham", "probe", "cycle", "rm -rf"):
        assert "error" in server.answer(word)
