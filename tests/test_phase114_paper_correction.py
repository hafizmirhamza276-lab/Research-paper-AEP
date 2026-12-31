"""Phase 114: B4cr, the repeat of the matrix, the kill sessions and the withdrawn claims.

The counts are recounted from raw data, the generator refuses when a reading or a fact
behind a sentence changes, and the consistency gate fails when registered text is changed
or a withdrawn claim comes back.
"""

from __future__ import annotations

import copy
import csv
import hashlib
import json
import re
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import check_icml_consistency as gate  # noqa: E402
import paper_tables  # noqa: E402
import recount_combined_baseline  # noqa: E402

RAW = ROOT / "experiments" / "results" / "combined-baseline-2026-12-30"
AEP, B4CR = "AEP_FULL", "B4CR_DURABLE_WORKFLOW_COMBINED"

needs_raw = pytest.mark.skipif(
    not any(RAW.glob("prompt/*/events.jsonl")), reason="raw collection not here")
needs_paper = pytest.mark.skipif(
    not (ROOT / "paper-icml" / "main.tex").is_file(),
    reason="paper-icml/ is not in this tree (review supplement)")


@pytest.fixture(scope="module")
def analysis() -> dict:
    return json.loads(paper_tables.COMBINED_BASELINE.read_text(encoding="utf-8"))


@needs_raw
def test_the_recount_agrees_and_can_disagree(analysis: dict) -> None:
    counts = recount_combined_baseline.recount(RAW)
    assert recount_combined_baseline.disagreements(counts, analysis) == []
    changed = copy.deepcopy(analysis)
    cell = changed["conditions"]["delay60"]["all"][AEP]["AUTHORITATIVE_READBACK"]
    cell["lost_effects"] += 1
    assert recount_combined_baseline.disagreements(counts, changed)


def test_the_macros_are_the_ones_in_the_generated_file() -> None:
    text = (ROOT / "paper" / "generated" / "numbers-n1.tex").read_text("utf-8")
    for name, value, *_ in (*paper_tables.combined_baseline_macros(),
                            *paper_tables.matrix_repeat_macros(),
                            *paper_tables.kill_session_macros(),
                            *paper_tables.keying_macros()):
        assert f"\\newcommand{{\\{name}}}{{{value}}}" in text, name


def test_the_macros_have_the_counts_of_the_report() -> None:
    """Typed by hand from Section 1 of the phase 112 report."""
    m = {name: value for name, value, *_ in paper_tables.combined_baseline_macros()}
    assert (m["CombN"], m["CombAmb"], m["CombAepAmb"]) == ("360", "21.9", "21.9")
    assert (m["CombDone"], m["CombAepDone"], m["FaultN"]) == ("78.1", "75.3", "180")
    for stem, expected in {"Ten": "0 0 0 0 0 0 13", "Sixty": "64 1 60 59 0 60 119",
                           "Stale": "14 4 15 11 0 15 33"}.items():
        assert " ".join(m[f"Fault{stem}{s}"] for s in (
            "Aep", "Comb", "CombDup", "CombDeclared", "AepDup", "NoLook", "Bfourr"
        )) == expected


def _all(report: dict, condition: str, system: str) -> dict:
    return report["conditions"][condition]["all"][system]["ALL"]


@pytest.mark.parametrize("change", [
    lambda r: r["conditions"]["prompt"].update(reading="COMBINED_ASKS_MORE"),
    lambda r: r["conditions"]["stale30"].update(reading="AEP_FAILS_MORE"),
    lambda r: r["conditions"]["delay60"].update(complete=False),
    lambda r: r.update(disturbed_runs={"run": "why"}),
    lambda r: _all(r, "prompt", B4CR).update(silent_failures=1),
    lambda r: _all(r, "delay60", AEP).update(duplicated=1),
    lambda r: _all(r, "delay60", B4CR).update(lost_effects=1),
    lambda r: _all(r, "stale30", AEP).update(silent_failures=15),
])
def test_the_generator_refuses_another_result(tmp_path: Path, analysis, change) -> None:
    report = copy.deepcopy(analysis)
    change(report)
    path = tmp_path / "a.json"
    path.write_text(json.dumps(report), encoding="utf-8")
    with pytest.raises(SystemExit, match="combined-baseline cross-check failed"):
        paper_tables.combined_baseline_macros(path)


# ------------------------------------------- the repeat, the kills and the key


def _rewrite(source: Path, target: Path, change) -> Path:
    rows = list(csv.DictReader(source.open(encoding="utf-8")))
    change(rows)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    return target


def _first(rows, **wanted):
    return next(r for r in rows if all(r[k] == v for k, v in wanted.items()))


@pytest.mark.parametrize("change", [
    lambda rows: _first(rows, system=AEP, regime="crashed").update(lost_effect="1"),
    lambda rows: rows.pop(),
    # A call of B4 that never had an effect in a run that nothing suspended.
    lambda rows: _first(rows, system="B4_DURABLE_WORKFLOW", crash_point="mid_dispatch")
    .update(applied_effects="0"),
])
def test_the_repeat_is_refused_when_its_text_would_be_wrong(tmp_path, change) -> None:
    repeat = tmp_path / "repeat"
    _rewrite(paper_tables.MATRIX_REPEAT / "analysis" / "per-execution.csv",
             repeat / "analysis" / "per-execution.csv", change)
    name = "operator-declaration-e5-correction.json"
    shutil.copy(paper_tables.MATRIX_REPEAT / name, repeat / name)
    with pytest.raises(SystemExit, match="matrix-repeat cross-check failed"):
        paper_tables.matrix_repeat_macros(repeat=repeat)


def test_no_complete_plain_kill_session_is_left_out() -> None:
    """The range in the paper once covered four of ten."""
    found = set()
    for path in (ROOT / "experiments" / "results").glob("*/analysis/per-execution.csv"):
        rows = [r for r in csv.DictReader(path.open(encoding="utf-8"))
                if r["regime"] == "redis-kill-preack" and r["system"] == AEP
                and r["response_class"] == "NO_READBACK"
                and r["run_id"].startswith("aep_full-none-ledger_postings-8530cc0f")]
        if len(rows) == 30:
            found.add(path.parents[1].name)
    if len(found) < 5:
        pytest.skip("the kill sessions are not in this tree")
    assert found - {"matrix"} == {d for _, d in paper_tables.KILL_SESSIONS}


def test_a_key_that_missed_an_applied_call_is_refused(tmp_path) -> None:
    def miss(rows):
        _first(rows, system=AEP, response_class="POSITIVE_ONLY_READBACK",
               outcome_class="CONFIRMED_APPLIED").update(outcome_class="DECLARED_AMBIGUOUS")
    path = _rewrite(paper_tables.KEYING_SESSION, tmp_path / "keying.csv", miss)
    with pytest.raises(SystemExit, match="keying cross-check failed"):
        paper_tables.keying_macros(session=path)


@needs_paper
def test_the_style_file_is_the_recorded_one() -> None:
    """The URL and both hashes are in docs/42, Section 1."""
    digest = hashlib.sha256((ROOT / "paper-icml" / "icml2027.sty").read_bytes()).hexdigest()
    assert digest == "ae6767d55ac414ed7dcfa51d6c2cd14e4a29ca19f02e9d300e60549639905844"
    assert digest in (ROOT / "docs" / "42-icml-build.md").read_text(encoding="utf-8")


# ------------------------------------------------------------------- the gate

INTRO, EVAL, THREATS = (f"sections/{n}.tex" for n in (
    "01-introduction", "06-evaluation", "08-threats"))
#: name: (file, text there now, text in its place, words of the complaint)
DEFECTS = {
    "abstract, softened": ("main.tex", "We found\nno advantage of AEP-full over it",
                           "They were close", "abstract: the registered text on B4cr"),
    "abstract, fresh": ("main.tex", "a read-back that\nis truthful and fresh",
                        "evidence that is truthful and fresh", "detection is stated without"),
    "abstract, price": ("main.tex", ", but cannot notice when a\nread-back misled it", "",
                        "without its price"),
    "C1, softened": (INTRO, "We found no\n      advantage of AEP-full over it.", "",
                     "contribution C1: the registered text on B4cr"),
    "Section 1, softened": (INTRO, "We found no advantage of AEP-full over it. What", "What",
                            "what is specific to AEP: the registered text on B4cr"),
    "60 s, softened": (EVAL, "\\textbf{Both failed silently, AEP-full more often.}",
                       "Both failed silently.", "sec:eval-faulty"),
    "stale, one-sided": (EVAL, "and we cannot say that either did so less often",
                         "AEP-full less often", "sec:eval-faulty"),
    "invented delays": (EVAL, "say nothing about real endpoints", "are realistic",
                        "sec:eval-faulty"),
    "10 s, not in full": ("appendix.tex", "Neither\nAEP-full nor B4cr failed silently here",
                          "Nothing failed here", "app:eval-combined"),
    "where not to use it": (THREATS, "without a sign that anything is wrong", "rarely",
                            "sec:threats"),
    "old Section 8": (THREATS, "AEP does not help where", "AEP is for the case where "
                      "these fail. AEP does not help where", "AEP is for the case where"),
    "old Section 1": (INTRO, "What is left to AEP", "We did not build a workflow with both. "
                      "What is left to AEP", "did not build a workflow"),
    "keying again": (EVAL, "also depends on the protocol (", "also depends on the protocol "
                     "and on how the read-back is keyed (", "confounded with the session"),
    "trilemma without B4cr": ("appendix.tex", "B4cr B4c and B4r together ", "Both ",
                              "tab:trilemma"),
    "repeat, oversold": ("appendix.tex", "it is not an independent sample",
                         "it confirms the matrix", "app:eval-repeat"),
    "a new impossibility": (INTRO, "claim no new impossibility result",
                            "claim an impossibility result", "claims no new one"),
}


@needs_paper
@pytest.mark.parametrize("name", DEFECTS)
def test_each_changed_statement_is_caught(tmp_path: Path, name: str) -> None:
    where, now, broken, complaint = DEFECTS[name]
    paper = tmp_path / "paper"
    paper.mkdir()
    for part in ("main.tex", "appendix.tex"):
        shutil.copy(ROOT / "paper-icml" / part, paper / part)
    shutil.copytree(ROOT / "paper-icml" / "sections", paper / "sections")
    path = paper / where
    text = path.read_text(encoding="utf-8")
    pattern = r"\s+".join(re.escape(w) for w in now.split())
    # C1 and Section 1 both hold the sentence; the first place is the one named here.
    assert re.search(pattern, text), now
    path.write_text(re.sub(pattern, lambda _: broken, text, count=1), encoding="utf-8")
    found = [p for group in gate.run(
        paper, ROOT / "paper" / "generated", ROOT / "formal").values() for p in group]
    assert any(complaint in p for p in found), found
