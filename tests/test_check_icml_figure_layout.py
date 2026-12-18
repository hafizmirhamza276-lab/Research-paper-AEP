"""Companion tests for ``scripts/check_icml_figure_layout.py`` (phase 83).

A gate that cannot fail is decoration (docs/26 S3). These tests prove
that the layout gate:

* flags two text lines that overlap vertically beyond the sub-point
  tolerance (``read-back applied`` + ``unknown; budget left`` in the
  broken Figure 4 snapshot),
* flags two text lines that sit within 1 pt of each other but do not
  overlap (``evidence sufficient both ways`` + ``POSITIVE-ONLY`` in
  the broken Figure 1 snapshot),
* ignores a legitimate two-line title wrap whose line gap is >= 1 pt
  (``NEGATIVE-ONLY-READBACK`` wrapped as ``NEGATIVE - ONLY -`` +
  ``READBACK``, measured at 1.15 pt in the broken snapshot),
* ignores adjacent non-overlapping blocks when they are far enough
  apart in y,
* passes on the current (post-phase-83) ``paper-icml/main-anon.pdf``.

The synthetic-``Line`` cases use the same ``Line`` dataclass the gate
builds from pdftotext; the integration case runs the gate end-to-end
against the committed PDF.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest


REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts"))

import check_icml_figure_layout as gate  # noqa: E402


# -----------------------------------------------------------------------------
# Pure-logic tests on synthetic Line objects.
# -----------------------------------------------------------------------------
def _mk(x0, y0, x1, y1, text, flow=0, block=0):
    return gate.Line(
        xMin=x0, yMin=y0, xMax=x1, yMax=y1,
        text=text, flow=flow, block=block,
    )


def test_text_overlap_flags_vertical_overlap() -> None:
    """Fig 4's 'read-back applied' + 'unknown;' had -0.88 pt y-gap."""
    a = _mk(191.7, 185.18, 255.7, 193.19, "read-back applied")
    b = _mk(211.0, 192.31, 246.7, 200.33, "unknown;", block=1)
    fails = gate._check_text_overlap([a, b], Path("mock.pdf"), "Figure 4")
    assert fails, "overlap between read-back applied and unknown; should fail"
    assert "y-gap=-0.88" in fails[0]


def test_text_overlap_flags_sub_point_gap() -> None:
    """Fig 1's italic note sat 0.70 pt above the next cell's title."""
    a = _mk(90.5, 133.04, 174.7, 139.05, "evidence sufficient both ways")
    b = _mk(100.8, 139.75, 164.8, 147.81, "POSITIVE - ONLY", block=1)
    fails = gate._check_text_overlap([a, b], Path("mock.pdf"), "Figure 1")
    assert fails, "0.70 pt gap between note and next-cell title should fail"
    assert "y-gap=0.70" in fails[0]


def test_text_overlap_allows_1_point_wrap() -> None:
    """Two lines of one node title (e.g. 'NEGATIVE-ONLY-' + 'READBACK')
    legitimately sit 1.1-3.6 pt apart; the gate must accept them."""
    a = _mk(200.4, 79.82, 270.5, 87.88, "NEGATIVE - ONLY -")
    b = _mk(212.6, 89.03, 257.0, 95.47, "READBACK")        # gap 1.15 pt
    fails = gate._check_text_overlap([a, b], Path("mock.pdf"), "Figure 1")
    assert fails == [], \
        f"legitimate 1.15 pt title wrap should not flag; got {fails}"


def test_text_overlap_allows_distant_lines() -> None:
    a = _mk(50, 70, 100, 80, "A")
    b = _mk(50, 100, 100, 110, "B", block=1)        # gap 20 pt
    assert gate._check_text_overlap(
        [a, b], Path("mock.pdf"), "Figure 1"
    ) == []


def test_text_overlap_allows_horizontally_disjoint_lines() -> None:
    a = _mk(50, 100, 100, 110, "left")
    b = _mk(200, 100, 250, 110, "right", block=1)        # x-disjoint
    assert gate._check_text_overlap(
        [a, b], Path("mock.pdf"), "Figure 1"
    ) == []


def test_vertical_gap_returns_overlap_as_negative() -> None:
    a = _mk(0, 10, 10, 20, "a")                      # y=[10, 20]
    b = _mk(0, 15, 10, 25, "b", block=1)             # y=[15, 25], overlap 5
    gap = a.vertical_gap(b)
    assert gap == -5.0


# -----------------------------------------------------------------------------
# Integration test: the current, fixed main-anon.pdf must pass.
# -----------------------------------------------------------------------------
PDF = REPO / "paper-icml" / "main-anon.pdf"


@pytest.mark.skipif(not PDF.exists(), reason="main-anon.pdf not built")
def test_fixed_pdf_passes_the_gate() -> None:
    """End-to-end: Figure 1 and Figure 4 in the current built PDF pass."""
    result = subprocess.run(
        [sys.executable, "scripts/check_icml_figure_layout.py", str(PDF)],
        cwd=REPO,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, (
        f"gate must pass on the current main-anon.pdf; "
        f"stdout={result.stdout!r} stderr={result.stderr!r}"
    )
    assert "PASS" in result.stdout
