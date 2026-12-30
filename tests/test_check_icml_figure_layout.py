"""Companion tests for ``scripts/check_icml_figure_layout.py``
(phases 83 and 84).

A gate that cannot fail is decoration (docs/26 S3). These tests
prove that the layout gate:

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
* (phase 84) flags a foreign stroke that crosses a Figure 4 edge
  label's 1.5 pt margin ring on a strip that the label's OWN edge
  is not expected to enter -- using a synthetic grayscale raster
  with a straight line painted across one side of a label-shaped
  bbox (matches the FU self-loop kissing ``read-back applied`` in
  the broken snapshot),
* (phase 84) ignores the same stroke when it falls on the strip the
  label's OWN edge is expected to enter (the generous budget on a
  slanted-arrow label's one allowed side),
* passes on the current (post-phase-84) ``paper-icml/main-anon.pdf``.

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


# -----------------------------------------------------------------------------
# Figure 4 label-ring check (phase 84). Synthetic PIL images let the
# per-label pixel policy be exercised without a full LaTeX rebuild.
# -----------------------------------------------------------------------------
pytest.importorskip("PIL")
pytest.importorskip("numpy")


def _make_label_canvas(stroke_side: str | None = None):
    """Build a white 300-dpi PIL image with one label-shaped bbox at
    a known PDF-space position and (optionally) a 2 px wide dark
    horizontal line placed just outside / inside one side of the
    bbox's 1.5 pt ring.

    Returns (image, Line) where the Line's xMin/yMin/xMax/yMax match
    the painted bbox. ``stroke_side`` is one of ``top``, ``bot``,
    ``left``, ``right`` or ``None`` (no stroke).
    """
    from PIL import Image, ImageDraw

    # PDF page = 612 x 792 pt @ 300 dpi -> 2550 x 3300 px.
    W_PX, H_PX = 2550, 3300
    img = Image.new("L", (W_PX, H_PX), 255)
    d = ImageDraw.Draw(img)
    # Label text bbox in PDF points, chosen roughly where Figure 4
    # labels actually sit on page 25.
    xMin, yMin, xMax, yMax = 200.0, 200.0, 280.0, 208.0
    PPT = gate.PX_PER_PT
    # Paint something glyph-like inside the bbox so the inner box
    # has realistic ink; the ring check only looks OUTSIDE the inner
    # box so these dark pixels do not confound it.
    d.rectangle(
        [int(xMin * PPT) + 4, int(yMin * PPT) + 4,
         int(xMax * PPT) - 4, int(yMax * PPT) - 4],
        fill=200,
    )
    if stroke_side is not None:
        margin_px = int(round(gate.FIG4_MARGIN_PT * PPT))     # 6 at 300 dpi
        x0 = int(round(xMin * PPT))
        y0 = int(round(yMin * PPT))
        x1 = int(round(xMax * PPT))
        y1 = int(round(yMax * PPT))
        # Place the stroke at a row/column FULLY INSIDE the margin
        # strip (not on the inner-shrunk edge, not on the outer edge).
        # Keep the painted stroke STRICTLY inside the ring strip it
        # belongs to: horizontal strokes on top/bot span the label's
        # x range only (no corner extension), and vertical strokes
        # on left/right span the label's y range only. Otherwise a
        # horizontal line painted across full width would leak into
        # the left/right strips at the corners.
        if stroke_side == "top":
            yy = y0 - margin_px + 2
            d.line([(x0, yy), (x1, yy)], fill=0, width=2)
        elif stroke_side == "bot":
            yy = y1 + 2
            d.line([(x0, yy), (x1, yy)], fill=0, width=2)
        elif stroke_side == "left":
            xx = x0 - margin_px + 2
            d.line([(xx, y0), (xx, y1)], fill=0, width=2)
        elif stroke_side == "right":
            xx = x1 + 2
            d.line([(xx, y0), (xx, y1)], fill=0, width=2)
        else:
            raise ValueError(stroke_side)
    label = gate.Line(
        xMin=xMin, yMin=yMin, xMax=xMax, yMax=yMax,
        text="probe", flow=0, block=0,
    )
    return img, label


def test_fig4_ring_strips_clean_when_no_foreign_stroke() -> None:
    """A label with only glyph ink inside its bbox and no strokes
    anywhere near has <= STRICT_STRIP_PX dark pixels in every strip."""
    img, label = _make_label_canvas(stroke_side=None)
    strips = gate._measure_label_ring_strips(img, label)
    for side, dark in strips.items():
        assert dark <= gate.STRICT_STRIP_PX, (
            f"clean ring {side} strip must sit under the strict "
            f"{gate.STRICT_STRIP_PX}-px budget; got {dark}"
        )


@pytest.mark.parametrize("side", ["top", "bot", "left", "right"])
def test_fig4_ring_strip_catches_stroke_on_each_side(side: str) -> None:
    """A 2 px wide dark line painted inside the margin ring of one
    side deposits far more than STRICT_STRIP_PX dark pixels in that
    strip, and (near-)zero in the other three strips."""
    img, label = _make_label_canvas(stroke_side=side)
    strips = gate._measure_label_ring_strips(img, label)
    assert strips[side] > gate.STRICT_STRIP_PX, (
        f"stroke on {side} must trip the strict budget; "
        f"strips={strips}"
    )
    for other in ("top", "bot", "left", "right"):
        if other == side:
            continue
        assert strips[other] <= gate.STRICT_STRIP_PX, (
            f"stroke on {side} must NOT bleed into {other}; "
            f"strips={strips}"
        )


def test_fig4_policy_rejects_foreign_stroke_on_strict_side() -> None:
    """``read-back applied`` policy makes BOT a strict strip. A
    stroke painted into the BOT ring must be reported as a failure
    naming that label."""
    img, label = _make_label_canvas(stroke_side="bot")
    # Re-anchor the label text so the check's policy lookup hits
    # ``read-back applied``.
    label = gate.Line(
        xMin=label.xMin, yMin=label.yMin,
        xMax=label.xMax, yMax=label.yMax,
        text="read-back applied", flow=0, block=0,
    )
    fails = gate._check_fig4_label_rings(
        Path("mock.pdf"), [label], img, "Figure 4 (page 25)"
    )
    assert fails, f"BOT stroke under a strict-BOT policy should fail: {fails}"
    assert "read-back applied" in fails[0]
    assert "BOT" in fails[0]


def test_fig4_policy_allows_own_edge_on_allowed_side() -> None:
    """``read-back applied`` policy makes TOP a relaxed strip (own
    diagonal arrow grazes the top). A short diagonal stroke that
    deposits fewer dark pixels than OWN_EDGE_STRIP_PX must NOT
    trip the gate -- that is precisely how the real own edge
    (slanted, slim where it skims the top of the fill box) looks
    in the rebuilt PDF.
    """
    from PIL import Image, ImageDraw

    img, label = _make_label_canvas(stroke_side=None)
    # Paint a short near-horizontal segment into the TOP strip only,
    # emulating the geometry of the own arrow grazing the top of the
    # label's fill box. OWN_EDGE_STRIP_PX = 100; a 40-px segment at
    # ~2 px thickness deposits on the order of 60-80 dark pixels --
    # below the own-edge budget, above the strict one.
    PPT = gate.PX_PER_PT
    margin_px = int(round(gate.FIG4_MARGIN_PT * PPT))
    x0 = int(round(label.xMin * PPT))
    y0 = int(round(label.yMin * PPT))
    yy_hi = y0 - margin_px + 2
    yy_lo = y0 - 2
    d = ImageDraw.Draw(img)
    d.line([(x0 + 10, yy_lo), (x0 + 50, yy_hi)], fill=0, width=1)
    label = gate.Line(
        xMin=label.xMin, yMin=label.yMin,
        xMax=label.xMax, yMax=label.yMax,
        text="read-back applied", flow=0, block=0,
    )
    # First confirm this painted stroke really is inside the own-edge
    # strip's budget: the test is only meaningful if the strip count
    # sits between STRICT_STRIP_PX and OWN_EDGE_STRIP_PX.
    strips = gate._measure_label_ring_strips(img, label)
    assert gate.STRICT_STRIP_PX < strips["top"] <= gate.OWN_EDGE_STRIP_PX, (
        f"painted TOP stroke must fall inside the own-edge strip "
        f"budget; strips={strips}"
    )
    fails = gate._check_fig4_label_rings(
        Path("mock.pdf"), [label], img, "Figure 4 (page 25)"
    )
    assert fails == [], (
        f"short own-edge-sized TOP stroke under a relaxed-TOP policy "
        f"should not fail: {fails}"
    )


def test_fig4_policy_rejects_foreign_stroke_on_spine_label() -> None:
    """``CAS + barrier`` policy keeps all four strips strict. A
    stroke on ANY side must be flagged as a foreign edge."""
    img, label = _make_label_canvas(stroke_side="left")
    label = gate.Line(
        xMin=label.xMin, yMin=label.yMin,
        xMax=label.xMax, yMax=label.yMax,
        text="CAS + barrier", flow=0, block=0,
    )
    fails = gate._check_fig4_label_rings(
        Path("mock.pdf"), [label], img, "Figure 4 (page 25)"
    )
    assert fails, f"foreign LEFT stroke on a spine label must fail: {fails}"
    assert "CAS + barrier" in fails[0]
    assert "LEFT" in fails[0]


# -----------------------------------------------------------------------------
# Phase 92: Figure 2 (protocol path) and the width of Table 2.
# -----------------------------------------------------------------------------
def test_fig2_ink_trim_passes_the_real_pitch_and_catches_a_collision() -> None:
    """Boxes 9.35 pt tall at the figure's 8.5 pt pitch are 2.5 pt apart in ink.
    At a 6.5 pt pitch the glyphs themselves come within 1 pt."""
    def pair(pitch: float):
        return [gate._trim_to_ink(_mk(10, y, 50, y + 9.35, f"line {y}"))
                for y in (100.0, 100.0 + pitch)]

    assert gate._check_text_overlap(pair(8.5), Path("m.pdf"), "Figure 2") == []
    assert gate._check_text_overlap(pair(6.5), Path("m.pdf"), "Figure 2")


def test_fig2_reports_a_stroke_on_a_box_label_and_a_missing_label() -> None:
    from PIL import Image, ImageDraw

    lines = [_mk(100, 100 + 20 * i, 160, 108 + 20 * i, text)
             for i, text in enumerate(
                 gate.FIG2_CLEAR_LABELS + gate.FIG2_REQUIRED)]
    image = Image.new("L", (1200, 2200), 255)
    clean = gate._check_fig2_labels(Path("m.pdf"), lines, image, "Figure 2")
    assert clean == []
    draw = ImageDraw.Draw(image)
    y = int((lines[0].yMax + 0.7) * gate.PX_PER_PT)
    draw.line([(400, y), (700, y)], fill=0, width=2)
    struck = gate._check_fig2_labels(Path("m.pdf"), lines, image, "Figure 2")
    assert any("BOTTOM" in f or "BOT margin" in f for f in struck), struck
    lost = [x for x in lines if x.text != "PREVENTION:"]
    assert any("'PREVENTION:' is not in the figure" in f for f in
               gate._check_fig2_labels(Path("m.pdf"), lost, image, "Figure 2"))


def test_text_past_the_right_edge_fails() -> None:
    """The first draft of Table 2 ended at 572 pt and every gate passed."""
    pages = {8: [_mk(55, 60, 540, 70, "Table 2. AEP beside the closest works"),
                 _mk(480, 100, 541, 108, "specification")]}
    assert gate._check_text_block(Path("m.pdf"), pages, "Table 2.") == []
    pages[8].append(_mk(480, 110, 572, 118, "TLA+, five frameworks"))
    fails = gate._check_text_block(Path("m.pdf"), pages, "Table 2.")
    assert len(fails) == 1 and "TLA+, five frameworks" in fails[0]
    assert "caption not found" in gate._check_text_block(
        Path("m.pdf"), {1: []}, "Table 2.")[0]


def test_a_main_text_float_deferred_past_page_8_fails() -> None:
    """Phase 93: the first draft put the comparison table on page 9."""
    pages = {n: [] for n in range(1, 11)}
    pages[3] = [_mk(55, 60, 290, 70, "Figure 1. The four classes")]
    pages[4] = [_mk(55, 60, 540, 70, "Figure 2. The path of one call")]
    pages[6] = [_mk(55, 60, 540, 70, "Table 1. The trilemma, measured.")]
    table = _mk(55, 60, 540, 70, "Table 2. AEP beside the closest works.")
    pages[8] = [table]
    assert gate._check_inside_main_text(Path("m.pdf"), pages) == []
    pages[8], pages[9] = [], [table]
    fails = gate._check_inside_main_text(Path("m.pdf"), pages)
    assert len(fails) == 1 and "Table 2 is on page 9" in fails[0]


def test_a_margin_line_number_does_not_hide_a_caption(monkeypatch) -> None:
    """Phase 110: pdftotext can join a review-mode number to the caption."""
    def word(x0, x1, text):
        return (f'<word xMin="{x0}" yMin="300" xMax="{x1}" yMax="309">{text}</word>')

    page = ('<html xmlns="http://www.w3.org/1999/xhtml"><page><flow><block>'
            '<line xMin="30" yMin="300" xMax="200" yMax="309">'
            + word(30, 44, "1613") + word(54, 80, "Figure") + word(83, 90, "4.")
            + '</line></block></flow></page></html>')

    def fake(command, **_):
        Path(command[-1]).write_text(page, encoding="utf-8")

    monkeypatch.setattr(gate.subprocess, "run", fake)
    pages = gate._parse_bbox_layout(Path("m.pdf"))
    number, caption = gate._locate_caption(pages, 4)
    assert (number, caption.text, caption.xMin) == (1, "Figure 4.", 54)
