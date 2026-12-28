"""The fifth record-loss collection: B3 on two Redis settings.

The fake device is the one of ``test_record_loss.py``. It decides what Redis does under
``always``, so nothing here is evidence about Redis; the stress run on the real device is.
"""

from __future__ import annotations

import inspect
import json

import pytest

from experiments import record_loss as cell
from scripts import analyse_record_loss_always as analysis
from scripts import recount_record_loss as recount
from scripts.analyse_record_loss import Refused, read_events, run_differences
from tests.test_record_loss import MemoryDevice, harness_collection

B3, ALWAYS = cell.ARMS


def evidence(armed: bool = True, **changes) -> dict:
    good = {name: "seen" if row[not armed] == cell.REPORTED else row[not armed]
            for name, row in cell.EXPECTED_ALWAYS.items()}
    return {"armed": armed, "appendfsync": "always", "fault_device": "253:0",
            "ledger_devices": ["8:48"], **good, **changes}


# ---------------------------------------------------------------- the exposure rule


@pytest.mark.parametrize("armed", [True, False])
def test_a_perfect_delivery_passes_and_every_missing_field_fails(armed):
    assert cell.exposure_failures(evidence(armed)) == []
    for field in cell.EXPECTED_ALWAYS:
        seen = evidence(armed)
        del seen[field]
        assert cell.exposure_failures(seen), field


@pytest.mark.parametrize("change", [
    {"record_accepted": True}, {"record_accepted": False}, {"record_in_memory": True},
    {"exit_code": "137"}, {"exit_code": "1"}])
def test_what_redis_did_with_the_intent_never_decides_the_exposure(change):
    """An execution that could refute the prediction must not be dropped for it."""
    assert cell.exposure_failures(evidence(**change)) == []


@pytest.mark.parametrize("change", [
    {"settings": "yes everysec"}, {"probe_after_switch": "written"},
    {"probe_before_kill": "written"}, {"record_after": True}, {"record_on_disk": True}])
def test_a_fault_that_did_not_land_is_still_no_exposure(change):
    assert cell.exposure_failures(evidence(**change))


@pytest.mark.parametrize("change", [
    {"record_accepted": False}, {"exit_code": "1"}, {"record_after": False}])
def test_without_the_fault_redis_must_behave_as_in_the_other_arm(change):
    assert cell.exposure_failures(evidence(armed=False, **change))


def test_the_rule_is_given_neither_the_arm_nor_the_outcome():
    source = (inspect.getsource(cell.exposure_failures) + repr(cell.EXPECTED_ALWAYS)
              + inspect.getsource(cell.expected_for) + inspect.getsource(cell.as_wanted))
    for word in ("system", "B3_", "ARM", "applied", "outcome", "lost", "dispatch"):
        assert word not in source


# ------------------------------------------------------------------ what is started


def created(monkeypatch, tmp_path, *setting) -> tuple[str, ...]:
    calls: list[tuple[str, ...]] = []
    monkeypatch.setattr(cell, "docker", lambda *argv, **_: calls.append(argv))
    cell.RedisBox(tmp_path, *setting).create()
    return calls[0]


def test_only_the_new_arm_changes_how_redis_is_started(monkeypatch, tmp_path):
    before = created(monkeypatch, tmp_path)
    assert before[-2:] == ("redis-server", "/usr/local/etc/redis/redis.conf")
    assert created(monkeypatch, tmp_path, "everysec") == before
    assert created(monkeypatch, tmp_path, "always") == (*before, "--appendfsync", "always")


def test_the_two_arms_have_one_configuration(tmp_path):
    configs = [cell.run_config(tmp_path, arm, "r00", 10) for arm in cell.ARMS]
    assert {c.system.value for c in configs} == {B3}
    assert configs[0].seed == configs[1].seed
    assert [cell.system_and_setting(a)[1] for a in cell.ARMS] == ["everysec", "always"]


# ------------------------------------------------ the analysis on the harness's files


@pytest.fixture(autouse=True)
def small(monkeypatch):
    monkeypatch.setattr(analysis, "TARGET_EXPOSED", 2)


@pytest.fixture(scope="module")
def predicted(tmp_path_factory):
    return harness_collection(tmp_path_factory.mktemp("predicted"))


def test_the_predicted_result_through_the_whole_harness(predicted):
    report = analysis.analyse(predicted)
    everysec, always = (report["arms"][arm] for arm in cell.ARMS)
    assert report["reading"] == "PREDICTION_HOLDS" and report["complete"]
    assert (everysec["exposed"], everysec["lost_effects"]) == (2, 2)
    assert (always["exposed"], always["lost_effects"]) == (2, 0)
    assert always["dispatch_attempts"] == {"0": 2} and always["barrier_passed"] == 0
    assert always["outcomes"] == {"NO_RECORD": 2}
    assert always["redis"] == {"intents_accepted": 0, "ended_by_itself": 2,
                               "exit_codes": {"1": 2}, "reasons_given": {"fsync failed": 2}}
    assert everysec["redis"]["ended_by_itself"] == 0
    assert "PREDICTION_HOLDS" in analysis.render(report)


def test_a_loss_under_always_is_seen_and_refutes(tmp_path):
    """The same path with a Redis that goes on. Nothing in the harness hides the loss."""
    device = MemoryDevice(tmp_path / "device", always_goes_on=True)
    report = analysis.analyse(harness_collection(tmp_path, device=device))
    always = report["arms"][ALWAYS]
    assert report["reading"] == "ALWAYS_LOSES"
    assert (always["exposed"], always["lost_effects"]) == (2, 2)
    assert always["redis"]["intents_accepted"] == 2


@pytest.mark.parametrize("change", [
    {"exit_codes": {"137": 2}},             # something else ended it, as in the rehearsal
    {"reasons_given": {"none": 2}}, {"ended_by_itself": 1}, {"intents_accepted": 1}])
def test_a_zero_for_another_reason_does_not_read_as_the_prediction(predicted, change):
    always = analysis.analyse(predicted)["arms"][ALWAYS]
    assert analysis.as_registered(always)
    always["redis"].update(change)
    assert not analysis.as_registered(always)


def test_the_independent_recount_agrees(predicted, tmp_path, capsys):
    (tmp_path / "report.json").write_text(json.dumps(analysis.analyse(predicted)))
    assert recount.main([str(predicted), "--against", str(tmp_path / "report.json")]) == 0
    assert "agrees" in capsys.readouterr().out


def test_a_smoke_run_does_not_show_which_arm_sent(tmp_path, capsys):
    harness_collection(tmp_path, mode="smoke")
    said = capsys.readouterr().out
    assert said.count("delivered") == 8 and "FAILED" not in said
    for word in ("lost", "sent", "applied", "NO_RECORD", "exit", "ended"):
        assert word not in said


def test_the_pair_differs_in_the_setting_and_a_wrong_setting_is_refused(predicted):
    runs = [read_events(predicted / arm.lower() / "r00" / "events.jsonl")
            for arm in cell.ARMS]
    assert run_differences(*runs, (B3, B3), {}) == []
    assert [analysis.setting_problems(e, a) for e, a in zip(runs, cell.ARMS)] == [[], []]
    assert analysis.setting_problems(runs[0], ALWAYS)


def test_other_arms_are_refused(predicted, tmp_path):
    manifest = json.loads((predicted / "manifest.json").read_text())
    (tmp_path / "manifest.json").write_text(json.dumps({**manifest, "arms": [B3]}))
    with pytest.raises(Refused, match="no comparison is registered"):
        analysis.analyse(tmp_path)


@pytest.mark.parametrize("always, everysec, explained, complete, expected", [
    (0, 9, True, True, "PREDICTION_HOLDS"),
    (0, 9, False, True, "NO_LOSS_FOR_ANOTHER_REASON"),
    (0, 0, True, True, "CONTROL_LOSES_NOTHING"),
    (0, 9, True, False, "INCOMPLETE"),
    (1, 9, False, True, "ALWAYS_LOSES"),
    (1, 0, False, False, "ALWAYS_LOSES"),  # stopping early never hides a loss
])
def test_each_result_has_one_registered_reading(always, everysec, explained, complete,
                                                expected):
    assert analysis.reading(always_undetected=always, everysec_lost=everysec,
                            as_explained=explained, complete=complete) == expected
    assert expected in analysis.READINGS


def test_every_round_has_both_arms_and_both_orders_occur():
    orders = [cell.arm_order(f"r{n:02d}") for n in range(cell.RUNS_PER_ARM)]
    assert all(sorted(o) == sorted(cell.ARMS) for o in orders)
    assert {o[0] for o in orders} == set(cell.ARMS)
