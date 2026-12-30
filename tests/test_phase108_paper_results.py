"""Phase 108: the closer baselines and `appendfsync always` in the paper.

The counts are recounted from raw data, the generators refuse when a reading
changes, and the consistency gate fails when registered text is changed.
"""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import check_icml_consistency as gate  # noqa: E402
import paper_tables  # noqa: E402
import recount_record_loss  # noqa: E402
import recount_reviewer_baselines  # noqa: E402

ALWAYS_RAW = ROOT / "reports" / "raw" / "record-loss-v5-2026-12-28"
CLOSER_RAW = ROOT / "experiments" / "results" / "reviewer-baselines-2026-12-28"
ALWAYS_ARM = "B3_APPENDFSYNC_ALWAYS"

needs_raw = pytest.mark.skipif(
    not (ALWAYS_RAW.is_dir() and CLOSER_RAW.is_dir()),
    reason="raw collections not here")
needs_paper = pytest.mark.skipif(
    not (ROOT / "paper-icml" / "main.tex").is_file(),
    reason="paper-icml/ is not in this tree (review supplement)")


def read(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def write(path: Path, data: dict) -> Path:
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


@needs_raw
def test_the_always_recount_agrees() -> None:
    assert recount_record_loss.main(
        [str(ALWAYS_RAW), "--against", str(paper_tables.ALWAYS_LOSS)]) == 0


@needs_raw
def test_the_closer_baselines_recount_agrees_and_can_disagree(
    tmp_path: Path
) -> None:
    analysis = read(paper_tables.REVIEWER_BASELINES)
    counts = recount_reviewer_baselines.recount(CLOSER_RAW)
    assert recount_reviewer_baselines.disagreements(counts, analysis) == []
    cell = analysis["crashed"]["AEP_FULL"]["NO_READBACK"]
    cell["fates"]["completed"] += 1
    assert recount_reviewer_baselines.disagreements(counts, analysis)


def test_the_macros_are_the_ones_in_the_generated_file() -> None:
    text = (ROOT / "paper" / "generated" / "numbers-n1.tex").read_text("utf-8")
    for name, value, *_ in (*paper_tables.always_loss_macros(),
                            *paper_tables.reviewer_baseline_macros()):
        assert f"\\newcommand{{\\{name}}}{{{value}}}" in text, name


@pytest.mark.parametrize("change", [
    lambda r: r.update(reading="ALWAYS_LOSES_TOO"),
    lambda r: r.update(complete=False),
    lambda r: r["arms"][ALWAYS_ARM].update(lost_effects=1),
    lambda r: r["arms"][ALWAYS_ARM]["redis"].update(intents_accepted=1),
    lambda r: r["arms"][ALWAYS_ARM].update(exposed=299),
])
def test_the_always_generator_refuses(tmp_path: Path, change) -> None:
    report = read(paper_tables.ALWAYS_LOSS)
    change(report)
    with pytest.raises(SystemExit, match="appendfsync-always cross-check failed"):
        paper_tables.always_loss_macros(write(tmp_path / "a.json", report))


@pytest.mark.parametrize("change", [
    lambda r: r.update(complete=False),
    lambda r: r["readings"].update({next(iter(r["readings"])): "OTHER"}),
    lambda r: r["crashed"]["AEP_FULL"]["ALL"].update(silent_failures=1),
    lambda r: r["crashed"]["AEP_FULL"]["NO_READBACK"]["fates"].update(completed=1),
    lambda r: r["rule_for_never_started"].update(completed=1),
])
def test_the_closer_baselines_generator_refuses(tmp_path: Path, change) -> None:
    report = read(paper_tables.REVIEWER_BASELINES)
    change(report)
    with pytest.raises(SystemExit, match="reviewer-baselines cross-check failed"):
        paper_tables.reviewer_baseline_macros(write(tmp_path / "a.json", report))


EVAL = "sections/06-evaluation.tex"
DEFECTS = {
    "the cost sentence": (
        EVAL, "In our crash-free cells, which are separate sessions, the\nmedian",
        "The\nmedian", "the registered text is missing"),
    "always as an alternative": (
        EVAL, "because Redis exited instead of accepting the intent and B3 sent\nnothing",
        "because nothing was sent", "the registered text is missing"),
    "B4c detects too": (
        EVAL, "Declining to decide is not what sets AEP apart",
        "Declining to decide", "the registered text is missing"),
    "no advantage over B4r": (
        EVAL, "There AEP-full shows no advantage in detection.", "",
        "the registered text is missing"),
    "the provider favors B4r": (
        EVAL, "That favors B4r: ", "", "the registered text is missing"),
    "the old rule's figure": (
        EVAL, "\\ReviewerAepOldRule{}", "lower", "the registered text is missing"),
    "the re-run rule was changed after seeing data": (
        "appendix.tex", "after seeing completion", "before seeing completion",
        "the registered text is missing"),
    "a withdrawn claim comes back": (
        EVAL, "In the matrix, detection also holds", "Under that fault detection "
        "needs the barrier. In the matrix, detection also holds",
        "lost nothing either"),
    "the abstract without the alternative": (
        "main.tex", "Redis's \\texttt{appendfsync always}", "Another setting",
        "given without its alternative"),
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
    assert text.count(now) == 1, f"{now!r} occurs {text.count(now)} times"
    path.write_text(text.replace(now, broken), encoding="utf-8")
    found = [p for group in gate.run(
        paper, ROOT / "paper" / "generated", ROOT / "formal").values()
        for p in group]
    assert any(complaint in p for p in found), found
