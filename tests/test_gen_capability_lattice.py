"""Tests for the capability-lattice figure and its agreement gate.

Phase 74 (ICML-7). The lattice figure
``paper-icml/figures/capability-lattice.tex`` and the table
``tab:capabilities`` in ``paper-icml/sections/03-model.tex`` must agree
on the ``{class -> outcomes}`` mapping. These tests drive the gate's
failing branches on scratch copies so the check is not decoration
(``docs/26`` S3 rule 13).
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[1]
# Phase 74 moved the full tab:capabilities table to the appendix after the
# lattice figure took its body slot. The gate now searches the appendix
# first (see check_capability_lattice_matches_table.py).
MODEL = ROOT / "paper-icml" / "appendix.tex"
FIGURE = ROOT / "paper-icml" / "figures" / "capability-lattice.tex"
GEN = ROOT / "scripts" / "gen_capability_lattice.py"
CHECK = ROOT / "scripts" / "check_capability_lattice_matches_table.py"


def _run(args: list[str], cwd: Path = ROOT) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, *args],
        cwd=cwd,
        check=False,
        text=True,
        capture_output=True,
    )


def test_generator_check_passes_on_committed_figure() -> None:
    """``gen_capability_lattice.py --check`` matches the committed file."""
    result = _run([str(GEN), "--check", str(FIGURE)])
    assert result.returncode == 0, result.stderr
    assert "up to date" in result.stdout


def test_generator_check_fails_on_drifted_figure(tmp_path: Path) -> None:
    """A changed outcome in the figure source trips --check."""
    drifted = tmp_path / "capability-lattice.tex"
    original = FIGURE.read_text(encoding="utf-8")
    # Rename REFUTED to NOT_APPLIED in the figure body: the LATTICE
    # literal still carries REFUTED, so --check must complain.
    drifted.write_text(original.replace("REFUTED", "NOT_APPLIED"), encoding="utf-8")
    result = _run([str(GEN), "--check", str(drifted)])
    assert result.returncode == 1
    assert "differs from the generated output" in result.stderr


def test_agreement_check_passes_on_committed_sources() -> None:
    """``check_capability_lattice_matches_table.py`` passes on the repo."""
    result = _run([str(CHECK)])
    assert result.returncode == 0, result.stderr
    assert "agree on 4 class" in result.stdout


def test_agreement_check_fails_when_table_drifts(tmp_path: Path) -> None:
    """Breaking the NEGATIVE_ONLY row of the table trips the gate."""
    drifted = tmp_path / "03-model.tex"
    model = MODEL.read_text(encoding="utf-8")
    # Swap the negative-only row's description to say "applied" (positive-
    # only wording). The figure still says REFUTED; the two must diverge.
    broken = model.replace(
        "not-applied, and only from an unchanged monotone aggregate",
        "applied, and only from an unchanged monotone aggregate",
    )
    assert broken != model, "model fixture did not change"
    drifted.write_text(broken, encoding="utf-8")
    result = _run([str(CHECK), "--model", str(drifted)])
    assert result.returncode == 1
    assert "disagree" in result.stderr
    assert "NEGATIVE_ONLY_READBACK" in result.stderr


def test_agreement_check_fails_when_figure_omits_a_class(tmp_path: Path) -> None:
    """The gate catches a figure that drops a class literal."""
    drifted = tmp_path / "capability-lattice.tex"
    original = FIGURE.read_text(encoding="utf-8")
    # Erase every spelling of POSITIVE_ONLY from the figure text; the
    # gate's secondary check requires every LATTICE class to appear in
    # the source (case-insensitive match).
    broken = original
    for token in ("positive_only", "positive-only"):
        broken = broken.replace(token, "something_else")
    assert broken != original, "POSITIVE_ONLY tokens not found in figure"
    drifted.write_text(broken, encoding="utf-8")
    result = _run([str(CHECK), "--figure", str(drifted)])
    assert result.returncode == 1
    assert "POSITIVE_ONLY" in result.stderr


def test_agreement_check_fails_closed_on_missing_files(tmp_path: Path) -> None:
    """Missing source paths fail-closed with a clear message."""
    missing = tmp_path / "does-not-exist.tex"
    result = _run([str(CHECK), "--model", str(missing)])
    assert result.returncode == 1
    assert "not found" in result.stderr
