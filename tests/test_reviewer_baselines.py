"""Phase 107: completion from existing data, and the cell with B4c and B4r."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from experiments import run_matrix
from experiments.analyze import MIS_MAPPED_CRASH_POINT
from experiments.baselines.contract import SystemId
from experiments.baselines.crash_points import applicable_roadmap_points
from scripts import analyse_reviewer_baselines as analysis
from scripts import completion_by_system as completion
from scripts import run_reviewer_baselines as driver

AEP, B4C, B4R = driver.SYSTEMS
AUTH, POSITIVE, NONE = completion.CLASSES


# ------------------------------------------------------ completion, existing data


def row(outcome: str, applied: int, **more) -> dict[str, str]:
    lost = applied > 0 and outcome not in ("CONFIRMED_APPLIED", "DECLARED_AMBIGUOUS")
    duplicate = applied > 1 and outcome != "DECLARED_AMBIGUOUS"
    return {"outcome_class": outcome, "applied_effects": str(applied), "run_id": "r",
            "undetected_duplicate": str(int(duplicate)), "lost_effect": str(int(lost)),
            **more}


@pytest.mark.parametrize("outcome, applied, expected", [
    ("CONFIRMED_APPLIED", 1, "completed"), ("CONFIRMED_APPLIED", 2, "duplicate"),
    ("CONFIRMED_APPLIED", 0, "false_success"), ("UNVERIFIED_FAILURE", 1, "lost"),
    ("NO_RECORD", 1, "lost"), ("UNVERIFIED_FAILURE", 2, "duplicate"),
    ("UNVERIFIED_FAILURE", 0, "failed_nothing_applied"), ("NO_RECORD", 0, "never_started"),
    ("CONFIRMED_NOT_APPLIED", 0, "known_not_applied"),
    ("DECLARED_AMBIGUOUS", 0, "ambiguous"), ("DECLARED_AMBIGUOUS", 2, "ambiguous")])
def test_every_execution_has_one_fate(outcome, applied, expected):
    assert completion.fate(row(outcome, applied)) == expected
    assert expected in completion.FATES


def test_an_outcome_that_no_fate_covers_is_an_error():
    with pytest.raises(KeyError):
        completion.fate(row("UNREADABLE", 0))


def test_the_shared_points_are_those_every_system_has_and_was_killed_at():
    systems = [SystemId(s) for s in completion.SYSTEMS]
    everywhere = set.intersection(*(set(applicable_roadmap_points(s)) for s in systems))
    assert set(completion.SHARED_CRASH_POINTS) == everywhere - {MIS_MAPPED_CRASH_POINT}


@pytest.fixture(scope="module")
def tables():
    return completion.tables()


def test_every_row_of_the_completion_tables_adds_up(tables):
    for systems in tables["crashed_shared_points"].values():
        assert set(systems) == set(completion.SYSTEMS)
        for classes in systems.values():
            assert classes["ALL"]["executions"] == 360
            for cell in classes.values():
                assert sum(cell["fates"].values()) == cell["executions"]


def test_the_tables_use_the_papers_own_metrics(tables):
    """Silent failures by fate are those of ``analyze.py``, where one does not hide another."""
    for systems in tables["crashed_shared_points"].values():
        for classes in systems.values():
            for cell in classes.values():
                assert cell["undetected_duplicates"] == cell["fates"]["duplicate"]
                assert cell["lost_effects"] >= cell["fates"]["lost"]


def test_the_reported_file_is_what_the_script_computes(tables):
    recorded = json.loads(
        (completion.ROOT / "reports/completion-by-system-2026-12-28.json").read_text())
    assert {k: recorded[k] for k in tables} == json.loads(json.dumps(tables))


# ------------------------------------------------------------------- the collection


def test_the_registered_arguments_give_the_registered_plan(tmp_path, monkeypatch):
    seen = {}
    monkeypatch.setattr(run_matrix, "render_plan", lambda plan: seen.update(plan=plan) or "")
    assert run_matrix.main([*driver.arguments(tmp_path / "x"), "--plan-only"]) == 0
    runs = seen["plan"].runs
    assert len(runs) == 3 * 3 * (4 + 1) * 3 == 135
    assert {r["system"] for r in runs} == set(driver.SYSTEMS)
    assert {r["crash_point"] for r in runs} == {*completion.SHARED_CRASH_POINTS, "none"}
    assert {r["readback_keying"] for r in runs} == {"CALLER_REFERENCE"}
    assert {r["executions_per_run"] for r in runs} == {10}


def test_the_smoke_run_shares_no_seed_with_the_collection(tmp_path, monkeypatch):
    plans = []
    monkeypatch.setattr(run_matrix, "render_plan", lambda plan: plans.append(plan) or "")
    monkeypatch.setattr(run_matrix.asyncio, "run", lambda _: 0)
    monkeypatch.setattr(run_matrix, "execute_plan", lambda plan, arguments: None)
    monkeypatch.setattr(driver, "SCRATCH", tmp_path)
    assert driver.main(["smoke"]) == 0
    run_matrix.main([*driver.arguments(tmp_path / "x"), "--plan-only"])
    smoke, real = ({r["seed"] for r in p.runs} for p in plans)
    assert smoke and not smoke & real


def test_a_collection_needs_a_committed_registration(monkeypatch):
    monkeypatch.setattr(run_matrix, "main", lambda argv: pytest.fail("it started"))
    answers = {"ls-files": "", "status": ""}
    monkeypatch.setattr(driver, "git", lambda word, *rest: answers[word])
    with pytest.raises(SystemExit, match="not committed"):
        driver.main(["collect"])
    answers.update({"ls-files": driver.REGISTRATION, "status": " M experiments/x.py"})
    with pytest.raises(SystemExit, match="uncommitted changes"):
        driver.main(["collect"])


def test_collect_continues_and_never_repeats(monkeypatch):
    calls = []
    monkeypatch.setattr(driver, "refuse_unless_registered", lambda: None)
    monkeypatch.setattr(run_matrix, "main", lambda argv: calls.append(argv) or 0)
    assert driver.main(["collect"]) == 0
    assert calls[0][-1] == "--resume"
    assert calls[0][1] == str(driver.ROOT / driver.RESULTS_ROOT)


# --------------------------------------------------------------------- the analysis


def collection(change=lambda system, response, index: None) -> list[dict[str, str]]:
    """A whole synthetic collection. ``change`` returns ``(outcome, applied)`` or None."""
    rows = []
    for system in driver.SYSTEMS:
        for response in completion.CLASSES:
            for point in (*completion.SHARED_CRASH_POINTS, "none"):
                for index in range(30):
                    outcome = ("CONFIRMED_APPLIED", 1)
                    if point != "none":
                        outcome = change(system, response, index) or outcome
                    rows.append(row(*outcome, system=system, response_class=response,
                                    crash_point=point,
                                    run_id=f"{system}{response}{point}{index // 10}"))
    return rows


def predicted(system, response, index):
    if system == B4C and index < 18:
        return "DECLARED_AMBIGUOUS", 1
    if system == B4R and response == NONE and index < 17:
        return "CONFIRMED_APPLIED", 2
    if system == AEP and response == NONE and index < 17:
        return "DECLARED_AMBIGUOUS", 1
    return None


def test_the_predicted_result_reads_as_predicted():
    report = analysis.analyse(collection(predicted), {})
    assert report["complete"] and report["readings"] == {
        B4C: "B4C_DETECTS_BUT_ASKS_MORE", B4R: "B4R_FAILS_ONLY_WITHOUT_AN_ANSWER"}
    assert report["crashed"][B4C]["ALL"]["fates"]["ambiguous"] == 18 * 4 * 3
    assert analysis.render(report)


@pytest.mark.parametrize("who, where, what, system, expected", [
    (AEP, AUTH, ("UNVERIFIED_FAILURE", 1), B4C, "AEP_FAILS"),
    (AEP, NONE, ("CONFIRMED_APPLIED", 2), B4R, "AEP_FAILS"),
    (B4C, NONE, ("UNVERIFIED_FAILURE", 1), B4C, "B4C_FAILS_SILENTLY"),
    (B4C, AUTH, ("CONFIRMED_APPLIED", 1), B4C, "B4C_AS_GOOD_AS_AEP"),
    (B4R, POSITIVE, ("CONFIRMED_APPLIED", 2), B4R, "B4R_FAILS_ALTHOUGH_IT_ASKS"),
    # Losing an effect is as silent as duplicating one.
    (B4R, NONE, ("UNVERIFIED_FAILURE", 1), B4R, "B4R_FAILS_ONLY_WITHOUT_AN_ANSWER"),
    (B4R, NONE, ("CONFIRMED_APPLIED", 1), B4R, "B4R_NEVER_FAILS_SILENTLY")])
def test_every_other_result_has_its_reading(who, where, what, system, expected):
    whole = expected == "B4C_AS_GOOD_AS_AEP"

    def change(s, response, index):
        if s == who and (whole or response == where):
            return what
        return predicted(s, response, index)

    report = analysis.analyse(collection(change), {})
    assert report["readings"][system] == expected and expected in analysis.READINGS


def test_a_short_cell_is_incomplete_but_never_hides_an_aep_failure():
    rows = collection(predicted)[1:]
    assert set(analysis.analyse(rows, {})["readings"].values()) == {"INCOMPLETE"}
    rows[5] = {**rows[5], **row("UNVERIFIED_FAILURE", 1)}
    rows[5]["run_id"] = "x"
    assert set(analysis.analyse(rows, {})["readings"].values()) == {"AEP_FAILS"}


def test_disturbed_runs_are_kept_and_reported_with_and_without():
    rows = collection(predicted)
    report = analysis.analyse(rows, {rows[0]["run_id"]: "the clocks moved apart by 9.0 s"})
    assert report["complete"] and report["readings_agree_without_them"] is True
    assert (report["without_disturbed_runs"]["crashed"][AEP][AUTH]["executions"]
            == report["crashed"][AEP][AUTH]["executions"] - 10)
    assert "9.0 s" in analysis.render(report)


def test_a_suspension_is_found_from_the_clocks_alone(tmp_path):
    for name, slept in (("quiet", 0.0), ("asleep", 862.0)):
        (tmp_path / name).mkdir()
        events = [{"event": "e", "monotonic_ns": int(t * 1e9), "source": "x", "seq": t,
                   "wall_ms": int((1000 + t + (slept if t > 2 else 0)) * 1000)}
                  for t in range(5)]
        (tmp_path / name / "events.jsonl").write_text(
            "".join(json.dumps(e) + "\n" for e in events))
    (tmp_path / "matrix-progress.jsonl").write_text(
        json.dumps({"run_id": "r9", "coordinator_restarted_unexpectedly": True}) + "\n")
    assert analysis.disturbed_runs(tmp_path) == {
        "r9": "Redis was restarted", "asleep": "the clocks moved apart by 862.0 s"}


def aep_run(root, name, *, system=AEP, point="mid_dispatch", rule=True, again=()):
    (root / name).mkdir()
    (root / name / "run-config.json").write_text(json.dumps(
        {"system": system, "crash_point": point} | ({"rerun_never_started": True} if rule else {})))
    (root / name / "summary.json").write_text(json.dumps({"run_again": list(again)}))


def test_the_executions_run_again_are_counted(tmp_path):
    aep_run(tmp_path, "a", point="before_intent_write", again=["e1", "e2"])
    aep_run(tmp_path, "b")
    aep_run(tmp_path, "crash-free", point=None, rule=False)
    aep_run(tmp_path, "other", system=B4C, rule=False)
    assert analysis.run_again(tmp_path) == {"e1", "e2"}


def test_the_effect_of_the_rule_is_reported():
    rows = [row(*o, system=s, crash_point=p, execution_id=e) for o, s, p, e in (
        (("CONFIRMED_APPLIED", 1), AEP, "before_intent_write", "again"),
        (("DECLARED_AMBIGUOUS", 1), AEP, "before_intent_write", "again, timed out"),
        (("CONFIRMED_APPLIED", 1), AEP, "mid_dispatch", "recovered"),
        (("CONFIRMED_APPLIED", 1), AEP, "none", "never crashed"),
        (("CONFIRMED_APPLIED", 1), B4C, "mid_dispatch", "another system"))]
    assert analysis.effect_of_the_rule(rows, {"again", "again, timed out"}) == {
        "executions": 3, "run_again": 2, "completed": 2, "completed_under_the_old_rule": 1}
    with pytest.raises(analysis.Refused):
        analysis.effect_of_the_rule(rows, {"elsewhere"})


def test_aep_full_runs_under_the_old_rule_are_refused(tmp_path):
    aep_run(tmp_path, "old", point="before_intent_write", rule=False)
    with pytest.raises(analysis.Refused, match="without the rule"):
        analysis.run_again(tmp_path)


#: Where the paper text of section 9 may not say which system did better, because the
#: reading does not decide it.
REGISTRATION = (driver.ROOT / driver.REGISTRATION).read_text(encoding="utf-8")


def test_the_registration_names_every_reading_and_no_other():
    section = REGISTRATION.split("## 9.")[1].split("## 10.")[0]
    for name in analysis.READINGS:
        assert f"`{name}`" in section and f"`{name}`" in REGISTRATION.split("## 9.")[0]
    assert "B4R_DUPLICATES_ONLY" not in REGISTRATION


def test_no_registered_sentence_presumes_who_completes_more():
    section = " ".join(
        REGISTRATION.split("## 9.")[1].split("## 10.")[0].replace(">", " ").split())
    for presumed in ("completed more", "completes more", "completed fewer", "are alike",
                     "did as well as", "no more declared ambiguity"):
        assert presumed not in section


def test_another_collection_is_refused():
    with pytest.raises(analysis.Refused):
        analysis.analyse([r for r in collection() if r["system"] != B4R], {})
    with pytest.raises(analysis.Refused):
        analysis.analyse([r for r in collection() if r["crash_point"] != "none"], {})
