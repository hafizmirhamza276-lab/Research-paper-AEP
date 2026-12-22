"""Figure 2 (the path of one call) matches the code, and its gate can fail.

Phase 92. Each test hands ``scripts/check_icml_protocol_figure.py`` one scratch
input with one thing wrong. The real files are only read.
"""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import check_icml_protocol_figure as gate  # noqa: E402

pytestmark = [
    pytest.mark.skipif(not gate.DEFAULT_APPENDIX.is_file(),
                       reason="paper-icml/ is not in this tree"),
    pytest.mark.skipif(shutil.which("pdftotext") is None,
                       reason="poppler is not installed"),
]


def run(capsys, *args: object) -> tuple[int, str]:
    code = gate.main([str(a) for a in args])
    return code, capsys.readouterr().out


def test_the_figure_in_the_tree_passes(capsys) -> None:
    code, out = run(capsys)
    assert code == 0, out


def test_the_path_is_the_one_the_paper_describes() -> None:
    steps, crashes, problems = gate.derive_path(gate.DEFAULT_WORKFLOW)
    assert problems == []
    assert steps == ["lease", "intent", "barrier", "authorize", "preflight",
                     "call", "resolve", "barrier-2"]
    assert crashes[3] == {"name": "mid_dispatch", "after": None, "in": "call"}


@pytest.mark.parametrize(("change", "complaint"), [
    (lambda d: d["steps"].reverse(), "steps: the figure has"),
    (lambda d: d["crash_points"][2].update(after="barrier"),
     "crash_points: the figure has"),
    (lambda d: d["crash_points"][0].update(state="record durable"),
     "crash_points: the figure has"),
    (lambda d: d["prevention_steps"].append("intent"),
     "prevention_steps: the figure has"),
    (lambda d: d["labels"]["call"].append("retried"),
     "'retried' (from 'retried') is not printed"),
], ids=["order", "crash-point-moved", "state", "mechanism", "label"])
def test_a_wrong_figure_fails(tmp_path, capsys, change, complaint) -> None:
    data = json.loads(gate.DEFAULT_DATA.read_text(encoding="utf-8"))
    change(data)
    scratch = tmp_path / "data.json"
    scratch.write_text(json.dumps(data), encoding="utf-8")
    code, out = run(capsys, "--data", scratch)
    assert code == 1 and complaint in out, out


@pytest.mark.parametrize(("now", "then", "complaint"), [
    ("ack=ack,", "ack=None,", "no longer takes the barrier's"),
    ("authorization=dispatch_authorization,", "authorization=None,",
     "no longer takes the dispatch authorization"),
    ('"AFTER_DURABLE_ABOUT_TO_FIRE_BEFORE_PREFLIGHT"', '"DURING_INTENT_CAS"',
     "does not reach the six crash points"),
], ids=["ack", "authorization", "checkpoint"])
def test_a_changed_workflow_fails(tmp_path, capsys, now, then,
                                  complaint) -> None:
    text = gate.DEFAULT_WORKFLOW.read_text(encoding="utf-8")
    assert text.count(now) == 1
    scratch = tmp_path / "workflow.py"
    scratch.write_text(text.replace(now, then), encoding="utf-8")
    code, out = run(capsys, "--workflow", scratch)
    assert code == 1 and complaint in out, out


@pytest.mark.parametrize(("now", "then", "complaint"), [
    (r"& no record, no effect \\", r"& record durable \\",
     "crash_points: the figure has"),
    ("B3 AEP minus the barrier  & no & no", "B3 AEP minus the barrier  & yes & no",
     "no longer gives B3 and AEP-full the same answers"),
], ids=["crash-table", "ablation"])
def test_a_changed_table_fails(tmp_path, capsys, now, then, complaint) -> None:
    text = gate.DEFAULT_APPENDIX.read_text(encoding="utf-8")
    assert text.count(now) == 1
    scratch = tmp_path / "appendix.tex"
    scratch.write_text(text.replace(now, then), encoding="utf-8")
    code, out = run(capsys, "--appendix", scratch)
    assert code == 1 and complaint in out, out


def test_the_generator_writes_the_committed_data() -> None:
    import gen_icml_protocol_figure as gen

    assert gen.payload() == json.loads(
        gate.DEFAULT_DATA.read_text(encoding="utf-8"))


def test_the_gate_is_wired_into_the_build() -> None:
    text = (ROOT / "scripts/build_icml_paper.sh").read_text(encoding="utf-8")
    assert "! \"${RUNNER[@]}\" scripts/check_icml_protocol_figure.py" in text
