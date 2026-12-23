"""Phase 91: the exploratory benefit-law analysis and its gate.

The gate is shown failing on each kind of perturbed input, and the tick rule is
checked on a run small enough to work out by hand. The frozen tree and the
paper are only read.
"""

from __future__ import annotations

import json
import math
import re
import shutil
from pathlib import Path

import pytest

from scripts import analyse_n1_benefit_law as law_script
from scripts import check_n1_benefit_law as gate
from scripts.paper_tables import N1_ANALYSIS, N1_BENEFIT_LAW, N1_ROOT

ROOT = Path(__file__).resolve().parents[1]
GENERATED = ROOT / "paper" / "generated"
PAPER = ROOT / "paper-icml"
MISS = "after_barrier_before_dispatch"

needs_paper = pytest.mark.skipif(not (PAPER / "main.tex").is_file(),
                                 reason="paper-icml/ is not in this tree")
needs_runs = pytest.mark.skipif(not any(N1_ROOT.glob("*/summary.json")),
                                reason="the frozen run directories are absent")


@pytest.fixture()
def law() -> dict:
    return json.loads(N1_BENEFIT_LAW.read_text(encoding="utf-8"))


@pytest.fixture()
def analysis() -> dict:
    return json.loads(N1_ANALYSIS.read_text(encoding="utf-8"))


def _flip_one(law: dict) -> None:
    cell = law["cells"].index({"crash_point": MISS, "q": 0.0})
    row = next(r for r in law["rows"] if r[0] == cell and r[3] == 0)
    row[3] = 1


# ------------------------------------------------------------ the gate


def test_the_tree_passes(capsys) -> None:
    assert gate.main([]) == 0
    assert "FAIL" not in capsys.readouterr().out


def test_a_flipped_outcome_fails(law, analysis) -> None:
    _flip_one(law)
    assert any("outcomes_not_decided_by_deliveries" in p
               for p in gate.check_results(law))
    assert any("refutations" in p for p in gate.check_frozen(law, analysis))


def test_a_shifted_window_fails(law, analysis) -> None:
    cell = law["cells"].index({"crash_point": MISS, "q": 0.0})
    for row in law["rows"]:
        if row[0] == cell:
            row[5] += 1000
    assert gate.check_results(law)
    assert any("mean exp(-rho W)" in p for p in gate.check_frozen(law, analysis))


def test_an_edited_result_fails(law) -> None:
    law["results"]["pooled"]["difference_ci_high"] += 0.001
    assert gate.check_results(law) and "difference_ci_high" in \
        gate.check_results(law)[0]


@needs_runs
def test_rows_that_do_not_come_from_the_runs_fail(law) -> None:
    assert gate.check_raw(law, N1_ROOT) == []
    _flip_one(law)
    assert gate.check_raw(law, N1_ROOT)


def test_without_run_directories_the_raw_check_is_a_skip(law, tmp_path) -> None:
    assert gate.check_raw(law, tmp_path) is None


def test_an_edited_macro_fails(tmp_path) -> None:
    path = tmp_path / "numbers-n1.tex"
    text = (GENERATED / "numbers-n1.tex").read_text(encoding="utf-8")
    edited = re.sub(r"(\\NegOnlyLawMissObserved\}\{)[^}]*", r"\g<1>0.390", text)
    assert edited != text
    path.write_text(edited, encoding="utf-8")
    problems = gate.check_macros(N1_BENEFIT_LAW, tmp_path, N1_ANALYSIS)
    assert len(problems) == 1 and "NegOnlyLawMissObserved" in problems[0]


def test_the_generator_refuses_when_the_disagreeing_cell_changes(
    law, tmp_path
) -> None:
    law["results"]["crash_points_whose_interval_excludes_zero"] = []
    path = tmp_path / "law.json"
    path.write_text(json.dumps(law), encoding="utf-8")
    problems = gate.check_macros(path, GENERATED, N1_ANALYSIS)
    assert "the one cell that disagrees" in problems[0]


#: Phase 100 moved this sentence out of the main text for space; the derivation and
#: every caveat are in the appendix. The rule still has to hold if it comes back.
QUOTATION = (
    "\n\nIf they are Poisson, the share kept falls as $e^{-\\rho W}$,\n"
    "$W$ the time between the reads; an exploratory, post hoc check of this, in "
    "which\none crash point fell short, is in \\cref{app:benefit-law}.\n")


def _paper_with_quotation(tmp_path: Path) -> Path:
    shutil.copytree(PAPER / "sections", tmp_path / "sections")
    for file in ("main.tex", "appendix.tex"):
        shutil.copy(PAPER / file, tmp_path / file)
    with (tmp_path / "sections" / "06-evaluation.tex").open(
            "a", encoding="utf-8") as handle:
        handle.write(QUOTATION)
    return tmp_path


@needs_paper
@pytest.mark.parametrize(("name", "old", "new", "complaint"), [
    ("sections/06-evaluation.tex", "an exploratory, post hoc check",
     "an exploratory check", "without 'post hoc'"),
    ("sections/06-evaluation.tex", "an exploratory, post hoc check",
     "a post hoc check", "without 'exploratory'"),
    ("sections/06-evaluation.tex", "one crash point fell short", "it held",
     "does not name the crash point that disagrees"),
    ("appendix.tex", r"\caption{Exploratory and post hoc: the", r"\caption{The",
     "without 'exploratory'"),
])
def test_an_unlabeled_quotation_fails(
    law, tmp_path, name, old, new, complaint
) -> None:
    _paper_with_quotation(tmp_path)
    assert gate.check_prose(law, tmp_path) == []
    path = tmp_path / name
    text = path.read_text(encoding="utf-8")
    assert text.count(old) == 1
    path.write_text(text.replace(old, new), encoding="utf-8")
    assert any(complaint in p for p in gate.check_prose(law, tmp_path))


@needs_paper
def test_a_pooled_miss_bars_the_main_text(law, tmp_path) -> None:
    law["results"]["pooled"]["interval_excludes_zero"] = True
    paper = _paper_with_quotation(tmp_path)
    assert any("in the main text" in p for p in gate.check_prose(law, paper))


# -------------------------------------------------------- the analysis


def test_constants_are_the_harness_s_own() -> None:
    runner = (ROOT / "experiments/harness/runner.py").read_text(encoding="utf-8")
    found = re.search(r"^FOREIGN_TICK_SECONDS: float = ([\d.]+)", runner, re.M)
    assert float(found[1]) == law_script.FIRST_TICK_SECONDS
    service = (ROOT / "experiments/mock_api/service.py").read_text(
        encoding="utf-8")
    found = re.search(r"_foreign_random = random\.Random\(config\.seed \^ (\w+)\)",
                      service)
    assert int(found[1].replace("_", ""), 16) == law_script.FOREIGN_SEED_MASK


def _write_run(root: Path, writes: dict[int, int]) -> None:
    """One run, one execution, ticks at 1..6 s, reads at 1.5 s and 4.5 s."""
    run = root / "run-r0"
    run.mkdir(parents=True)
    target, base = "account-x", 1_000_000
    events = [{"event": "aggregate_read", "ok": True, "role": role,
               "execution_id": "x", "monotonic_ns": int(at * 1e9)}
              for role, at in (("worker", 1.5), ("recovery", 4.5))]
    log = []
    for tick in range(1, 7):
        n = writes.get(tick, 0)
        events.append({"event": "foreign_writes_delivered", "execution_id": "x",
                       "target": target, "writes": n, "ok": True, "seq": tick,
                       "monotonic_ns": tick * 10**9})
        if n:
            log.append({"event": "foreign_write", "writes": n, "seconds": 1.0,
                        "aggregate_key": f"e:{target}"})
    refuted = not any(writes.get(t) for t in (2, 3, 4))
    (run / "events.jsonl").write_text(
        "\n".join(map(json.dumps, events)), encoding="utf-8")
    (run / "ground_truth.run.jsonl").write_text(
        "\n".join(map(json.dumps, log)), encoding="utf-8")
    (run / "run-config.json").write_text('{"seed": 1}', encoding="utf-8")
    (run / "summary.json").write_text(json.dumps({"n1": {
        "arm": "NEGATIVE_ONLY_READBACK", "foreign_writer_rate": 0.5,
        "stale_read_probability": 0.0, "crash_point": MISS,
        "executions": [{"execution_id": "x", "applied_effects": 0,
                        "refuted_by_aggregate": refuted,
                        "a0_read_wall_ms": base + 1500,
                        "a1_read_wall_ms": base + 4500}]}}), encoding="utf-8")


@pytest.mark.parametrize(("writes", "arrivals"), [
    ({2: 1}, 1),            # arrived from 1 s on, before the first read too
    ({5: 1}, 0),            # arrived before the second read, delivered after
    ({1: 3, 6: 2}, 0),
    ({3: 2, 4: 1}, 3),
])
def test_ticks_decide_what_the_window_covers(tmp_path, writes, arrivals) -> None:
    _write_run(tmp_path, writes)
    data, _ = law_script.extract(tmp_path)
    row = dict(zip(law_script.ROW_FIELDS, data["rows"][0]))
    # Ticks 2, 3 and 4 land between the reads and cover (1 s, 4 s].
    assert (row["arrivals"], row["window_ms"], row["covered_ms"]) \
        == (arrivals, 3000, 3000)
    assert row["refuted"] == (arrivals == 0)


def test_a_delivery_missing_from_the_provider_log_stops_the_analysis(
    tmp_path
) -> None:
    _write_run(tmp_path, {3: 1})
    (tmp_path / "run-r0" / "ground_truth.run.jsonl").write_text("")
    with pytest.raises(law_script.InputError, match="disagree"):
        law_script.extract(tmp_path)


def test_the_prediction_is_the_mean_of_exponentials() -> None:
    rows = [{"cell": 0, "run": i, "crash_point": MISS, "q": 0.0,
             "window_ms": w, "covered_ms": w, "refuted": 1}
            for i, w in enumerate((10_000, 30_000))]
    got = law_script.compare(rows, 0.1, lambda r: r["refuted"], 50, 1)
    assert got["predicted_share"] == pytest.approx(
        (math.exp(-1) + math.exp(-3)) / 2)


def test_exact_tail_against_the_binomial() -> None:
    # P(X <= 2) for Binomial(10, 1/2) is 56/1024.
    assert law_script.exact_two_sided([0.5] * 10, 2) \
        == pytest.approx(2 * 56 / 1024)


def test_the_analysis_refuses_to_write_into_the_frozen_root(tmp_path) -> None:
    with pytest.raises(SystemExit):
        law_script.main(["--results-root", str(tmp_path),
                         "--json", str(tmp_path / "analysis" / "x.json")])
