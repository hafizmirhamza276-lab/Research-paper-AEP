"""Tests for the N1 outcomes figure and its agreement gate.

Phase 74 (ICML-7). The figure's numeric values
(``paper-icml/figures/n1-outcomes.data.json``) must equal the generated
macros in ``paper/generated/numbers-n1.tex``. These tests drive the
gate's failing branches on scratch copies so the check is not
decoration (``docs/26`` S3 rule 13).

Matplotlib itself is NOT required for these tests: they exercise the
pure-Python side (reading macros, reading the data JSON, the agreement
gate). The one PDF-regeneration path that requires matplotlib is
exercised indirectly through the build (``bash scripts/build_icml_paper.sh``).
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
MACROS = ROOT / "paper" / "generated" / "numbers-n1.tex"
DATA = ROOT / "paper-icml" / "figures" / "n1-outcomes.data.json"
PDF = ROOT / "paper-icml" / "figures" / "n1-outcomes.pdf"
CHECK = ROOT / "scripts" / "check_n1_figure_matches_macros.py"


def _run(args: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, *args],
        cwd=ROOT,
        check=False,
        text=True,
        capture_output=True,
    )


def test_data_json_exists_and_is_wellformed() -> None:
    content = json.loads(DATA.read_text(encoding="utf-8"))
    assert content["NegOnlyHOneUnsound"] == 0
    assert content["NegOnlyHThreeUnsoundLow"] == 27
    assert content["NegOnlyHThreeUnsoundHigh"] == 133
    assert content["NegOnlyHTwoShare"] == 0.351
    assert content["NegOnlyHTwoPrimeShare"] == 0.136


def test_committed_pdf_header() -> None:
    assert PDF.exists(), "n1-outcomes.pdf missing"
    assert PDF.read_bytes()[:5] == b"%PDF-"


def test_check_passes_on_committed_sources() -> None:
    result = _run([str(CHECK)])
    assert result.returncode == 0, result.stderr
    assert "agree on 11" in result.stdout


def test_check_fails_when_macros_drift(tmp_path: Path) -> None:
    drifted = tmp_path / "numbers-n1.tex"
    text = MACROS.read_text(encoding="utf-8")
    drifted.write_text(
        text.replace(
            "\\newcommand{\\NegOnlyHTwoShare}{0.351}",
            "\\newcommand{\\NegOnlyHTwoShare}{0.360}",
        ),
        encoding="utf-8",
    )
    result = _run([str(CHECK), "--macros", str(drifted)])
    assert result.returncode == 1
    assert "NegOnlyHTwoShare" in result.stderr


def test_check_fails_when_figure_data_drifts(tmp_path: Path) -> None:
    drifted = tmp_path / "n1-outcomes.data.json"
    data = json.loads(DATA.read_text(encoding="utf-8"))
    data["NegOnlyHThreeUnsoundHigh"] = 999
    drifted.write_text(
        json.dumps(data, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    result = _run([str(CHECK), "--data", str(drifted)])
    assert result.returncode == 1
    assert "NegOnlyHThreeUnsoundHigh" in result.stderr


def test_check_fails_closed_on_missing_macros_file(tmp_path: Path) -> None:
    missing = tmp_path / "does-not-exist.tex"
    result = _run([str(CHECK), "--macros", str(missing)])
    assert result.returncode == 1
    assert "missing" in result.stderr


def test_check_fails_closed_on_missing_data_file(tmp_path: Path) -> None:
    missing = tmp_path / "does-not-exist.json"
    result = _run([str(CHECK), "--data", str(missing)])
    assert result.returncode == 1
    assert "missing" in result.stderr
