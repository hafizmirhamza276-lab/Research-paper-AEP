"""Phase 112: the collection of B4cr, its analysis and its registration."""

from __future__ import annotations

import json

import pytest

from experiments import run_matrix
from experiments.analyze import _with_readback_fault
from scripts import analyse_combined_baseline as analysis
from scripts import run_combined_baseline as driver
from scripts.completion_by_system import CLASSES, SHARED_CRASH_POINTS

AEP, B4C, B4R, B4CR = driver.SYSTEMS
AUTH, POSITIVE, NONE = CLASSES
DONE = ("CONFIRMED_APPLIED", 1, "APPLIED")
LOST = ("CONFIRMED_NOT_APPLIED", 1, "FAILED_CONFIRMED")
TWICE = ("CONFIRMED_APPLIED", 2, "APPLIED")
DOUBTED = ("DECLARED_AMBIGUOUS", 2, "UNKNOWN_AFTER_RESEND")
UNKNOWN = ("DECLARED_AMBIGUOUS", 1, "UNKNOWN")

# ------------------------------------------------------------------- the collection


@pytest.fixture
def plans(monkeypatch):
    seen = []
    monkeypatch.setattr(run_matrix, "render_plan", lambda plan: seen.append(plan) or "")
    return seen


def test_the_registered_arguments_give_the_registered_plan(tmp_path, plans):
    for part in driver.parts(tmp_path):
        assert run_matrix.main([*part, "--plan-only"]) == 0
    prompt, faulty = (p.runs for p in plans)
    assert len(prompt) == 4 * 3 * (4 + 1) * 3 == 180
    assert len(faulty) == 3 * 2 * (2 + 1) * 3 * 3 == 162
    assert {r["system"] for r in prompt} == set(driver.SYSTEMS)
    assert {r["system"] for r in faulty} == {AEP, B4R, B4CR}
    assert {r["crash_point"] for r in prompt} == {*SHARED_CRASH_POINTS, "none"}
    assert {r["crash_point"] for r in faulty} == {*analysis.FAULTY_POINTS, "none"}
    assert not any("readback_fault" in r for r in prompt)
    assert {tuple(r["readback_fault"].values()) for r in faulty} == {
        (10.0, 0.0), (60.0, 0.0), (0.0, 0.3)}
    assert all(r.get("rerun_never_started") == (True if r["system"] == AEP
               and r["crash_probability"] else None) for r in prompt + faulty)
    assert {r["executions_per_run"] for r in prompt + faulty} == {10}
    assert len({r["run_id"] for r in prompt + faulty}) == 342


def test_the_smoke_run_shares_no_seed_and_no_directory(tmp_path, plans):
    for part in (*driver.smoke_parts(tmp_path / "s"), *driver.parts(tmp_path / "c")):
        run_matrix.main([*part, "--plan-only"])
    smoke = {r["seed"] for p in plans[:3] for r in p.runs}
    assert smoke and not smoke & {r["seed"] for p in plans[3:] for r in p.runs}
    assert len({p.results_root for p in plans}) == 5


def test_no_default_invocation_selects_the_new_regimes():
    assert not {r.name for r in run_matrix.REGIMES} & set(driver.FAULT_REGIMES)
    assert all("readback_fault" not in r.echo() for r in
               (*run_matrix.REGIMES, *run_matrix.N1_REGIMES))


def test_a_collection_needs_a_committed_registration(monkeypatch):
    monkeypatch.setattr(run_matrix, "main", lambda argv: pytest.fail("it started"))
    answers = {"ls-tree": "", "status": ""}
    monkeypatch.setattr(driver, "git", lambda word, *rest: answers[word])
    with pytest.raises(SystemExit, match="not committed"):
        driver.main(["collect"])
    answers.update({"ls-tree": "x", "status": " M experiments/x.py"})
    with pytest.raises(SystemExit, match="uncommitted changes"):
        driver.main(["collect"])


@pytest.mark.parametrize("first, calls, status", [(0, 2, 0), (1, 2, 0), (3, 1, 3)])
def test_only_a_halt_of_aep_full_stops_the_collection(monkeypatch, first, calls, status):
    """1 is what the matrix driver returns when a run contradicts the ledger, which a
    misleading read-back makes AEP-full do. 3 is an undetected duplicate in AEP-full."""
    seen = []
    monkeypatch.setattr(driver, "refuse_unless_registered", lambda: None)
    monkeypatch.setattr(driver, "without_summary", lambda root: [])
    monkeypatch.setattr(run_matrix, "main", lambda argv: seen.append(argv) or first)
    assert driver.main(["collect"]) == status
    assert len(seen) == calls and all(argv[-1] == "--resume" for argv in seen)


def test_a_collection_with_a_gap_does_not_end_as_a_success(tmp_path, monkeypatch, capsys):
    part = tmp_path / driver.RESULTS_ROOT / "prompt"
    (part / "a").mkdir(parents=True)
    (part / "a" / "summary.json").write_text("{}")
    (part / "matrix-plan.json").write_text(json.dumps({"runs": [{"run_id": "a"},
                                                                {"run_id": "b"}]}))
    monkeypatch.setattr(driver, "ROOT", tmp_path)
    monkeypatch.setattr(driver, "refuse_unless_registered", lambda: None)
    monkeypatch.setattr(run_matrix, "main", lambda argv: 1)
    assert driver.main(["collect"]) == 1 and "NOT COMPLETE: 1 runs" in capsys.readouterr().out
    (part / "b").mkdir()
    (part / "b" / "summary.json").write_text("{}")
    assert driver.main(["collect"]) == 0


# --------------------------------------------------------------------- the analysis


def test_a_run_with_a_misleading_read_back_has_its_own_regime():
    def config(**faults):
        return {"endpoints": {"payments": {"faults": faults}}}

    assert _with_readback_fault("", config(), "payments") == ""
    assert _with_readback_fault("p0", {}, "payments") == "p0"
    for regime in run_matrix.READBACK_REGIMES:
        base = "" if regime.crash_probability else "p0"
        name = regime.name.removesuffix("-p0").removeprefix("rb-")
        assert (_with_readback_fault(base, config(**regime.readback.settings()), "payments")
                == analysis.CONDITIONS[name][0 if regime.crash_probability else 1])


def collection(change=lambda condition, system, response, index: None):
    """A whole synthetic collection; ``change`` replaces the outcome of a crashed one."""
    rows = []
    for name, (crashed, free) in analysis.CONDITIONS.items():
        prompt = name == analysis.PROMPT
        for system in driver.SYSTEMS if prompt else driver.ASKING_SYSTEMS:
            for response in CLASSES if prompt else (AUTH, POSITIVE):
                for point in (*(SHARED_CRASH_POINTS if prompt else analysis.FAULTY_POINTS),
                              "none"):
                    for index in range(30):
                        outcome, applied, status = (
                            point != "none" and change(name, system, response, index) or DONE)
                        run = f"{name}{system}{response}{point}{index // 10}"
                        rows.append({
                            "regime": free if point == "none" else crashed,
                            "system": system, "response_class": response,
                            "crash_point": point, "run_id": run,
                            "execution_id": f"{run}-{index}", "status": status,
                            "outcome_class": outcome, "applied_effects": str(applied),
                            "undetected_duplicate": str(int(
                                applied > 1 and outcome != "DECLARED_AMBIGUOUS")),
                            "lost_effect": str(int(applied > 0 and outcome not in (
                                "CONFIRMED_APPLIED", "DECLARED_AMBIGUOUS")))})
    return rows


def everyone(rows):
    return {r["execution_id"] for r in rows}


def predicted(condition, system, response, index):
    if condition == "prompt":
        if response == NONE and system == B4R:
            return TWICE if index < 17 else None
        if system == B4C or response == NONE:
            return UNKNOWN if index < 17 else None
    if condition == "delay60" and response == AUTH and index < 28:
        return {AEP: LOST, B4R: TWICE, B4CR: DOUBTED if index < 27 else TWICE}[system]
    if condition == "stale30" and response == AUTH and index < 9:
        return {AEP: LOST, B4R: TWICE, B4CR: DOUBTED if index < 6 else TWICE}[system]
    return None


def readings(report, key="reading"):
    return {name: c[key] for name, c in report["conditions"].items()}


def test_the_predicted_result_reads_as_predicted():
    rows = collection(predicted)
    report = analysis.analyse(rows, everyone(rows), {})
    assert all(c["complete"] for c in report["conditions"].values())
    assert readings(report) == {"prompt": "COMBINED_MATCHES_AEP", "delay10": "NEITHER_FAILS",
                                "delay60": "AEP_FAILS_MORE", "stale30": "BOTH_FAIL"}
    assert readings(report, "reading_without_last_look")["delay60"] == "BOTH_FAIL"
    late = report["conditions"]["delay60"]["crashed"]
    assert (late[B4CR][AUTH]["duplicated"], late[B4CR][AUTH]["silent_failures"]) == (56, 2)
    assert late[analysis.NO_LAST_LOOK][AUTH]["silent_failures"] == 56
    assert (late[AEP][AUTH]["duplicated"], late[AEP][AUTH]["silent_failures"]) == (0, 56)
    assert analysis.render(report)


@pytest.mark.parametrize("condition, outcomes, expected", [
    ("prompt", {AEP: LOST}, "AEP_FAILS"),
    ("prompt", {B4CR: TWICE}, "COMBINED_FAILS_SILENTLY"),
    ("prompt", {B4CR: UNKNOWN}, "COMBINED_ASKS_MORE"),
    ("prompt", {AEP: UNKNOWN}, "COMBINED_MATCHES_AEP"),
    ("delay60", {}, "NEITHER_FAILS"),
    ("delay60", {B4CR: TWICE}, "ONLY_COMBINED_FAILS"),
    ("delay60", {AEP: LOST}, "ONLY_AEP_FAILS"),
    ("delay60", {AEP: LOST, B4CR: TWICE}, "BOTH_FAIL")])
def test_every_reading_can_be_reached(condition, outcomes, expected):
    rows = collection(lambda c, s, r, i: outcomes.get(s) if c == condition else None)
    report = analysis.analyse(rows, everyone(rows), {})
    assert readings(report)[condition] == expected and expected in analysis.READINGS


@pytest.mark.parametrize("aep, combined, expected", [
    (28, 5, "AEP_FAILS_MORE"), (5, 28, "COMBINED_FAILS_MORE"), (12, 9, "BOTH_FAIL")])
def test_who_fails_more_is_said_only_if_the_intervals_are_apart(aep, combined, expected):
    def change(condition, system, response, index):
        if condition == "stale30" and response == AUTH:
            if index < {AEP: aep, B4CR: combined}.get(system, 0):
                return LOST if system == AEP else TWICE

    rows = collection(change)
    assert readings(analysis.analyse(rows, everyone(rows), {}))["stale30"] == expected


def test_a_fault_that_misled_nobody_supports_no_reading():
    rows = collection(predicted)
    report = analysis.analyse(rows, set(), {})
    assert set(list(readings(report).values())[1:]) == {"FAULT_NOT_DELIVERED"}
    only_b4r = {r["execution_id"] for r in rows if r["system"] == B4R}
    found = readings(analysis.analyse(rows, only_b4r, {}))
    assert (found["delay10"], found["delay60"]) == ("NEITHER_FAILS", "FAULT_NOT_DELIVERED")


def test_a_short_cell_is_incomplete_and_never_hides_an_aep_failure_with_a_true_answer():
    rows = collection()
    short = [r for r in rows if r["execution_id"] != rows[0]["execution_id"]]
    assert readings(analysis.analyse(short, everyone(rows), {}))["prompt"] == "INCOMPLETE"
    short[0] = {**short[0], "outcome_class": LOST[0], "lost_effect": "1"}
    assert readings(analysis.analyse(short, everyone(rows), {}))["prompt"] == "AEP_FAILS"


def test_other_data_is_refused():
    rows = collection()
    for wrong in ([{**r, "regime": "p30"} for r in rows],
                  [r for r in rows if r["system"] != B4CR],
                  [r for r in rows if r["crash_point"] != "mid_dispatch"]):
        with pytest.raises(analysis.Refused):
            analysis.analyse(wrong, set(), {})


def test_disturbed_runs_are_kept_and_the_readings_given_without_them():
    rows = collection(predicted)
    report = analysis.analyse(rows, everyone(rows), {rows[0]["run_id"]: "slept"})
    assert report["readings_without_disturbed_runs"] == readings(report)
    assert "slept" in analysis.render(report)


def test_misleading_answers_are_read_from_the_providers_own_log(tmp_path):
    (tmp_path / "faulty" / "r").mkdir(parents=True)
    (tmp_path / "faulty" / "r" / "ground_truth.run.jsonl").write_text("".join(
        json.dumps(e) + "\n" for e in (
            {"event": "mutation_applied"},
            {"event": "readback_served", "target": "account-hid", "applied": 1, "visible": 0},
            {"event": "readback_served", "target": "account-ok", "applied": 1, "visible": 1},
            {"event": "readback_served", "target": None, "applied": 0, "visible": 0})))
    assert analysis.misled(tmp_path) == {"hid"}


# ----------------------------------------------------------------- the registration

REGISTRATION = (driver.ROOT / driver.REGISTRATION).read_text(encoding="utf-8")


def test_the_registration_has_a_text_for_every_reading():
    section = REGISTRATION.split("## 9.")[1].split("## 10.")[0]
    assert [name for name in analysis.READINGS if f"`{name}`" not in section] == []


def test_the_registration_states_the_numbers_of_the_code():
    for value in (driver.SEED, "342", driver.RESULTS_ROOT, *driver.FAULT_REGIMES[::2]):
        assert str(value) in REGISTRATION


def test_the_registration_is_pinned_and_mapped():
    from scripts.check_prereg_order import EXPECTED

    cell = EXPECTED[driver.RESULTS_ROOT]
    assert (cell.prediction, cell.prompt) == (driver.REGISTRATION, driver.PROMPT)
    pinned = json.loads((driver.ROOT / "reports/prereg-blobs.json").read_text())["blobs"]
    assert set(pinned[driver.REGISTRATION]) == {"first", "current"}
    assert driver.git("hash-object", driver.REGISTRATION) == pinned[
        driver.REGISTRATION]["current"]
