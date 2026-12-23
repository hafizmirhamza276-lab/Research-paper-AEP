"""Phase 100: the record-loss numbers in the paper, and their independent recount."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import paper_tables  # noqa: E402
import recount_record_loss  # noqa: E402

SECOND = ROOT / "reports" / "raw" / "record-loss-v2-2026-12-23"
FIRST = ROOT / "reports" / "raw" / "record-loss-2026-12-22"
needs_raw = pytest.mark.skipif(
    not SECOND.is_dir() or not FIRST.is_dir(), reason="raw collections not here")


@needs_raw
@pytest.mark.parametrize("root,analysis", [
    (SECOND, paper_tables.RECORD_LOSS), (FIRST, paper_tables.RECORD_LOSS_FIRST)])
def test_the_recount_agrees_with_the_analysis(root: Path, analysis: Path) -> None:
    assert recount_record_loss.main([str(root), "--against", str(analysis)]) == 0


@needs_raw
def test_the_recount_can_disagree(tmp_path: Path) -> None:
    report = json.loads(paper_tables.RECORD_LOSS.read_text(encoding="utf-8"))
    report["arms"]["B3_INTENT_NO_BARRIER"]["lost_effects"] += 1
    changed = tmp_path / "analysis.json"
    changed.write_text(json.dumps(report), encoding="utf-8")
    assert recount_record_loss.main([str(SECOND), "--against", str(changed)]) == 1


@needs_raw
def test_every_call_without_an_effect_was_refused_by_the_provider() -> None:
    b3 = recount_record_loss.recount(SECOND)["B3_INTENT_NO_BARRIER"]
    macros = {m[0]: m[1] for m in paper_tables.record_loss_macros()}
    assert b3["refused_by_the_provider"] == {
        "503 injected-server-error": b3["sent_but_not_applied"]}
    assert macros["RecordLossBthreeRefused"] == str(b3["sent_but_not_applied"])


def test_the_macros_are_the_ones_in_the_generated_file() -> None:
    text = (ROOT / "paper" / "generated" / "numbers-n1.tex").read_text("utf-8")
    for name, value, *_ in paper_tables.record_loss_macros():
        assert f"\\newcommand{{\\{name}}}{{{value}}}" in text


def _set(report: dict, arm: str, key: str, value: object) -> None:
    report["arms"][arm][key] = value


@pytest.mark.parametrize("change,message", [
    (lambda r: r.update(reading="BOTH_LOSE"), "prediction held"),
    (lambda r: r.update(aep_withheld_every_exposed_execution=False),
     "sent no call"),
    (lambda r: _set(r, "B3_INTENT_NO_BARRIER", "lost_effects", 281),
     "lost every effect"),
    (lambda r: _set(r, "AEP_FULL", "failed_deliveries", [{}]), "no delivery"),
    (lambda r: _set(r, "AEP_FULL", "exposed", 299), "one N"),
])
def test_the_generator_refuses_when_the_prose_would_be_wrong(
    tmp_path: Path, change, message: str
) -> None:
    report = json.loads(paper_tables.RECORD_LOSS.read_text(encoding="utf-8"))
    change(report)
    path = tmp_path / "changed.json"
    path.write_text(json.dumps(report), encoding="utf-8")
    with pytest.raises(SystemExit, match=message):
        paper_tables.record_loss_macros(path)
