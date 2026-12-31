"""Phase 106: the status check and the agent study in the paper.

The counts are recounted from raw data, the generator refuses when an analysis
stops supporting the prose, and the consistency gate fails when a registered
sentence is changed.
"""

from __future__ import annotations

import copy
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
import recount_effect_block  # noqa: E402
import recount_record_loss  # noqa: E402

RAW = ROOT / "reports" / "raw"
FOURTH = RAW / "record-loss-v4-2026-12-28"
THIRD = RAW / "record-loss-v3-2026-12-24"
AGENTS = RAW / "effect-block-2026-12-23"
CHECK = "B3C_INTENT_STATUS_CHECK"

needs_raw = pytest.mark.skipif(
    not all(p.is_dir() for p in (FOURTH, THIRD, AGENTS)),
    reason="raw collections not here")
needs_paper = pytest.mark.skipif(
    not (ROOT / "paper-icml" / "main.tex").is_file(),
    reason="paper-icml/ is not in this tree (review supplement)")


def read(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def write(path: Path, data: dict) -> Path:
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


# -- the recounts --------------------------------------------------------------

@needs_raw
@pytest.mark.parametrize("root,analysis", [
    (FOURTH, paper_tables.STATUS_CHECK),
    (THIRD, paper_tables.STATUS_CHECK_STOPPED)])
def test_the_status_check_recount_agrees(root: Path, analysis: Path) -> None:
    assert recount_record_loss.main([str(root), "--against", str(analysis)]) == 0


@needs_raw
def test_the_agent_study_recount_agrees_and_is_the_stored_one(
    tmp_path: Path
) -> None:
    out = tmp_path / "recount.json"
    assert recount_effect_block.main([
        str(AGENTS), "--against", str(paper_tables.AGENT_STUDY),
        "--out", str(out)]) == 0
    assert read(out) == read(paper_tables.AGENT_STUDY_RECOUNT)


@needs_raw
def test_the_agent_study_recount_can_disagree(tmp_path: Path) -> None:
    report = read(paper_tables.AGENT_STUDY)
    next(iter(report["descriptive"].values()))["error"]["count"] += 1
    changed = write(tmp_path / "analysis.json", report)
    assert recount_effect_block.main([str(AGENTS), "--against", str(changed)]) == 1


# -- the generator -------------------------------------------------------------

def test_the_macros_are_the_ones_in_the_generated_file() -> None:
    text = (ROOT / "paper" / "generated" / "numbers-n1.tex").read_text("utf-8")
    for name, value, *_ in (*paper_tables.status_check_macros(),
                            *paper_tables.agent_study_macros()):
        assert f"\\newcommand{{\\{name}}}{{{value}}}" in text


@pytest.mark.parametrize("change,message", [
    (lambda r: r.update(reading="CHECK_LOSES_NOTHING"), "prediction held"),
    (lambda r: r.update(complete=False), "complete collection"),
    (lambda r: r["arms"][CHECK].update(exposed=299), "one N"),
    (lambda r: r.update(aep_withheld_every_exposed_execution=False),
     "sent no call"),
    (lambda r: r["arms"][CHECK]["status_check"].update(
        problems_reported={"last write failed": 1}), "every call through"),
    (lambda r: r["arms"][CHECK].update(lost_effects=281), "every effect was lost"),
    (lambda r: r["arms"]["AEP_FULL"].update(failed_deliveries=[{}]),
     "no delivery failed"),
])
def test_the_status_check_generator_refuses(
    tmp_path: Path, change, message: str
) -> None:
    report = copy.deepcopy(read(paper_tables.STATUS_CHECK))
    change(report)
    with pytest.raises(SystemExit, match=message):
        paper_tables.status_check_macros(write(tmp_path / "a.json", report))


def test_the_stopped_collection_may_not_be_called_complete(tmp_path: Path) -> None:
    report = read(paper_tables.STATUS_CHECK_STOPPED)
    report["complete"] = True
    with pytest.raises(SystemExit, match="third collection stopped"):
        paper_tables.status_check_macros(
            stopped_path=write(tmp_path / "a.json", report))


@pytest.mark.parametrize("change,message", [
    (lambda r: r.update(outcome="ASK_BETTER"), "supports no claim"),
    (lambda r: r["no_fault"]["gpt-6-luna"].update(rate=0.2), "failed the tickets"),
    (lambda r: r.update(missing=["one"]), "every planned episode"),
    (lambda r: next(iter(r["descriptive"].values()))["error"].update(count=77),
     "recount and the analysis disagree"),
])
def test_the_agent_study_generator_refuses(
    tmp_path: Path, change, message: str
) -> None:
    report = read(paper_tables.AGENT_STUDY)
    change(report)
    with pytest.raises(SystemExit, match=message):
        paper_tables.agent_study_macros(write(tmp_path / "a.json", report))


# -- the consistency gate ------------------------------------------------------

EVAL, THREATS = "sections/06-evaluation.tex", "sections/08-threats.tex"
SENTENCE = "study supports no claim about"
DEFECTS = {
    "status check: why AEP-full lost nothing": (
        "appendix.tex", "AEP-full lost none because it sent\nno call",
        "AEP-full lost none", "the status check is reported without"),
    "status check: third collection not included": (
        "appendix.tex", "It repeats a third collection", "It repeats a collection",
        "the status check is reported without"),
    "agents: a claim in place of the registered sentence": (
        THREATS, SENTENCE, "study favors telling over",
        "in 0 places of the main text"),
    "agents: a fourth sentence": (
        THREATS, "supports no claim about asking.",
        "supports no claim about asking. Telling did well. So did blocking.",
        "more than three sentences"),
    "agents: in the abstract": (
        "main.tex", "That is one machine,",
        "See \\cref{app:agent-study}. That is one machine,",
        "mentions the agent study outside its paragraph"),
    "agents: tickets not validated": (
        "appendix.tex", "no independent", "an independent",
        "app:agent-study: does not say"),
    "agents: post hoc not said": (
        "appendix.tex", "This is post hoc.", "", "app:agent-study: does not say"),
    "agents: an unmarked table": (
        "appendix.tex", "\\caption{\\textbf{This table supports no claim} "
        "(registered outcome: one model could not\ndo the tasks). The registered",
        "\\caption{The registered", "not marked as supporting no claim"),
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


@needs_paper
def test_the_abstract_and_introduction_do_not_mention_the_agent_study() -> None:
    for part in ("main.tex", "sections/01-introduction.tex"):
        text = gate.version_a((ROOT / "paper-icml" / part).read_text("utf-8"))
        # Phase 110: the AI Disclosure Statement has to name the study.
        text = re.sub(r"(?s)\\section\*\{AI Disclosure Statement\}.*?"
                      r"\\bibliographystyle", "", text)
        assert "agent-study" not in text and "AgentStudy" not in text
