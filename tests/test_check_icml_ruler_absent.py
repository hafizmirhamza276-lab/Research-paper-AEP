"""Tests for ``scripts/check_icml_ruler_absent.py`` (phase 86).

Pattern mirrors ``tests/test_check_icml_link_borders.py``: synthetic
``pdftotext -bbox-layout`` XHTML payloads drive the parser directly for the
unit tests (fast, no TeX dependency), and one integration test actually
calls ``pdftotext`` on the committed ``paper-icml/main-anon.pdf`` and
asserts the gate FAILS on it -- "a gate that cannot fail is decoration"
(docs/26 S3).
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "scripts"))

import check_icml_ruler_absent as gate  # noqa: E402


# ---------------------------------------------------------------------------
# Synthetic bbox payload helpers. One <page> with a controllable number of
# ruler-shaped three-digit words in the left margin plus a few other words.
# ---------------------------------------------------------------------------
def _word(x_min: float, x_max: float, text: str) -> str:
    return (f'<word xMin="{x_min}" yMin="0" xMax="{x_max}" yMax="12">'
            f'{text}</word>')


def _page(words: list[str]) -> str:
    return f'<page width="612" height="792">\n' + "\n".join(words) + "\n</page>"


def _ruler_page(n: int, start: int = 1) -> str:
    """A page with ``n`` ruler-shaped counters in the left margin."""
    words = [_word(45.0, 60.0, f"{start + i:03d}") for i in range(n)]
    words.append(_word(300.0, 350.0, "body-text-here"))
    return _page(words)


def _plain_page(extras: int = 0) -> str:
    """A page with no ruler, optionally a handful of 3-digit numbers but NOT
    in the left margin (e.g. "Table 1 shows 100 ..."), to make sure the
    x-coordinate guard works."""
    words = [_word(200.0, 230.0, "body"), _word(260.0, 290.0, "text")]
    for i in range(extras):
        words.append(_word(300.0 + 10 * i, 320.0 + 10 * i, f"{100 + i:03d}"))
    return _page(words)


# ---------------------------------------------------------------------------
# count_ruler_counters
# ---------------------------------------------------------------------------


def test_count_ruler_counters_sees_a_ruler_page() -> None:
    xml = _ruler_page(n=50)
    pages = gate.count_ruler_counters(xml, max_x=75.0)
    assert len(pages) == 1
    assert pages[0].counters == 50


def test_count_ruler_counters_ignores_right_margin_numbers() -> None:
    # Three-digit numbers beyond x=200 are not ruler-shaped: they are
    # incidental body text (equation tags, cross-reference numbers).
    xml = _plain_page(extras=20)
    pages = gate.count_ruler_counters(xml, max_x=75.0)
    assert pages[0].counters == 0


def test_count_ruler_counters_ignores_two_digit_numbers() -> None:
    xml = _page([_word(45.0, 55.0, "42"), _word(45.0, 65.0, "99")])
    pages = gate.count_ruler_counters(xml, max_x=75.0)
    assert pages[0].counters == 0


def test_count_ruler_counters_counts_four_digits_not_ruler() -> None:
    # The gate's three-digit filter is deliberate: year-like 4-digit numbers
    # at the left margin (rare but possible) do not alone indicate a ruler.
    xml = _page([_word(45.0, 70.0, "2024"), _word(45.0, 70.0, "1024")])
    pages = gate.count_ruler_counters(xml, max_x=75.0)
    assert pages[0].counters == 0


# ---------------------------------------------------------------------------
# ruler_is_present: the overall pass/fail decision.
# ---------------------------------------------------------------------------


def test_ruler_present_when_many_pages_carry_counters() -> None:
    xml = "".join(_ruler_page(n=55, start=1 + 55 * i) for i in range(10))
    pages = gate.count_ruler_counters(xml, max_x=75.0)
    present, offending = gate.ruler_is_present(
        pages, min_counters=20, min_pages=5)
    assert present and len(offending) == 10


def test_ruler_absent_on_a_single_sparse_page() -> None:
    # One page with 10 counters, four with none: should NOT trigger "present"
    # because only one page exceeds min_counters (default 20) but we need 5.
    xml = _ruler_page(n=10) + _plain_page() * 4
    pages = gate.count_ruler_counters(xml, max_x=75.0)
    present, _ = gate.ruler_is_present(pages, min_counters=20, min_pages=5)
    assert not present


def test_ruler_absent_when_every_page_is_plain() -> None:
    xml = _plain_page() * 46
    pages = gate.count_ruler_counters(xml, max_x=75.0)
    present, _ = gate.ruler_is_present(pages, min_counters=20, min_pages=5)
    assert not present


def test_ruler_present_edge_counters_at_threshold() -> None:
    # Exactly min_counters per page on min_pages pages: still counts.
    xml = (_ruler_page(n=20) * 5)
    pages = gate.count_ruler_counters(xml, max_x=75.0)
    present, offending = gate.ruler_is_present(
        pages, min_counters=20, min_pages=5)
    assert present and len(offending) == 5


# ---------------------------------------------------------------------------
# Integration against the committed PDF. This IS the failing-first evidence
# that the gate actually looks at the PDF (and does not just return 0 for
# everything).
# ---------------------------------------------------------------------------

needs_pdftotext = pytest.mark.skipif(
    shutil.which("pdftotext") is None
    or not (REPO / "paper-icml" / "main-anon.pdf").is_file(),
    reason="needs pdftotext and paper-icml/main-anon.pdf")


@needs_pdftotext
def test_gate_fails_on_committed_submission_pdf() -> None:
    # The committed submission PDF has the ruler on every page; the gate
    # must FAIL on it. This is the failing-first evidence that a passing run
    # of the gate on the --no-ruler variant actually means something.
    rc = subprocess.run(
        [sys.executable, str(REPO / "scripts" / "check_icml_ruler_absent.py"),
         "--quiet", str(REPO / "paper-icml" / "main-anon.pdf")],
        capture_output=True, text=True,
    )
    assert rc.returncode == 1, (
        f"ruler-absent gate unexpectedly passed on main-anon.pdf; "
        f"stdout={rc.stdout!r} stderr={rc.stderr!r}")
    assert "FAIL" in rc.stderr
