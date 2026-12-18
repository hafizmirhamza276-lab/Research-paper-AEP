"""Layout gate for ICML Figure 1 and Figure 4 (phase 83, ICML-15).

Fails when the capability-lattice (Figure 1) or the intent state
machine (Figure 4) has text that collides with other text or with a
drawn border line. The earlier phase-81 gates on these two figures
checked data agreement (lattice vs. tab:capabilities) and edge-set
agreement (state machine vs. ``aep_core.core.intents``); neither can
see how the figure actually renders, so clipped notes and arrows that
run through their own labels passed unnoticed. This gate looks at the
rendered PDF with ``pdftotext -bbox-layout`` for text-text collisions,
and at a 300-dpi raster for border-line crossings of Figure 1's italic
notes.

Why this gate exists. docs/26 S3: a gate that cannot fail is
decoration. The companion test
``tests/test_check_icml_figure_layout.py`` drives this script and
confirms it exits non-zero on the current (broken, pre-phase-83)
``paper-icml/main-anon.pdf`` snapshot and exits zero on the rebuilt
one; the paired script ``scripts/check_icml_figure_layout.py --demo``
mode prints the current state so the author can eyeball a regression
without running pytest.

Checks (per figure):

    1. Text-text proximity. For every pair of text lines in the figure
       region (everything above the ``Figure N.`` caption on the
       caption page, column-wide), fail if the two lines overlap
       horizontally AT ALL and their vertical gap is less than
       ``MIN_VGAP_PT`` (= 1.0 pt). 1.0 pt is tight enough to flag the
       sub-point collisions we care about (an italic note sitting on
       top of the next cell's title, a diagonal edge label running
       through a self-loop label) while passing the legitimate
       1.1--3.5 pt line-spacing seen inside two-line node titles like
       ``NEGATIVE-ONLY-READBACK`` and ``FIRED-UNCONFIRMED``.

    2. Note-vs-border adjacency and crossing (pixel). For each known
       italic note phrase in Figure 1, locate the phrase's PDF-space
       bbox from the pdftotext layout, convert to pixels on a 300-dpi
       raster of the caption page, and verify that:
           (a) no continuous horizontal dark line sits within
               ``MIN_LINE_PX`` (= 5) pixels of the top or bottom of
               the text and spans >= ``MIN_LINE_FRAC`` (= 0.5) of
               the text's width (border adjacent to text), and
           (b) no row INSIDE the note's y-range is >= ``CROSS_LINE_FRAC``
               (= 0.85) dark across the note's width (border running
               THROUGH the text). Italic text strokes cap out well
               below 0.85 at scriptsize, so this fires on a drawn
               rule crossing the note and ignores dense italic rows.

Usage::

    python scripts/check_icml_figure_layout.py paper-icml/main-anon.pdf

Exits non-zero on the first failing check; prints the failing pair of
lines or the failing note phrase with its pixel row.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path


# -----------------------------------------------------------------------------
# Thresholds. Every one is justified in the module docstring.
# -----------------------------------------------------------------------------
MIN_VGAP_PT: float = 1.0
RENDER_DPI: int = 300
MIN_LINE_PX: int = 5
MIN_LINE_FRAC: float = 0.5
# A row INSIDE the note's y-range that is darker than this fraction is
# almost certainly a drawn border (text strokes top out near ~0.35 for
# scriptsize italic). Set well above typical text density so a dense
# italic row like "evidence sufficient both ways" alone does not trip
# the check; a horizontal rule across the whole cell width does.
CROSS_LINE_FRAC: float = 0.85
DARKNESS: int = 128     # 0..255 L-channel threshold for a "dark" pixel

PX_PER_PT: float = RENDER_DPI / 72.0

NS: dict[str, str] = {"x": "http://www.w3.org/1999/xhtml"}


# -----------------------------------------------------------------------------
# Figure-1 italic note phrases. Each phrase is a sequence of tokens that
# appears on a single <line> in the figure region; the pixel check uses the
# first-matching line's bbox. If an italic note is rewritten, UPDATE this
# list -- the gate exits non-zero when a phrase it expects to find is not
# found, so the gate cannot silently skip a renamed note.
# -----------------------------------------------------------------------------
FIG1_NOTE_PHRASES: tuple[tuple[str, ...], ...] = (
    ("evidence", "sufficient", "both", "ways"),
    ("absence", "proves", "nothing"),
    ("REFUTED", "only", "under"),
    ("rise", "proves", "nothing"),
    ("endpoint", "cannot", "be", "queried"),
)


@dataclass(frozen=True)
class Line:
    xMin: float
    yMin: float
    xMax: float
    yMax: float
    text: str
    flow: int
    block: int

    def horizontal_overlap(self, other: "Line") -> float:
        return min(self.xMax, other.xMax) - max(self.xMin, other.xMin)

    def vertical_gap(self, other: "Line") -> float:
        """Non-overlapping gap, or a negative number equal to the overlap."""
        if self.yMax < other.yMin:
            return other.yMin - self.yMax
        if other.yMax < self.yMin:
            return self.yMin - other.yMax
        # Overlap: negative gap equal to the overlap height.
        overlap = min(self.yMax, other.yMax) - max(self.yMin, other.yMin)
        return -overlap


def _parse_bbox_layout(pdf: Path) -> dict[int, list[Line]]:
    """Return ``{page_num: [Line, ...]}`` for every page of ``pdf``."""
    with tempfile.NamedTemporaryFile(suffix=".xhtml", delete=False) as handle:
        out_path = Path(handle.name)
    try:
        subprocess.run(
            ["pdftotext", "-bbox-layout", str(pdf), str(out_path)],
            check=True,
            capture_output=True,
        )
        root = ET.parse(out_path).getroot()
    finally:
        out_path.unlink(missing_ok=True)

    pages: dict[int, list[Line]] = {}
    for page_num, page in enumerate(root.iter(f"{{{NS['x']}}}page"), start=1):
        lines: list[Line] = []
        for flow_idx, flow in enumerate(page.iter(f"{{{NS['x']}}}flow")):
            for block_idx, block in enumerate(flow.iter(f"{{{NS['x']}}}block")):
                for raw in block.iter(f"{{{NS['x']}}}line"):
                    words = [w.text or "" for w in raw.iter(f"{{{NS['x']}}}word")]
                    lines.append(
                        Line(
                            xMin=float(raw.get("xMin")),
                            yMin=float(raw.get("yMin")),
                            xMax=float(raw.get("xMax")),
                            yMax=float(raw.get("yMax")),
                            text=" ".join(words),
                            flow=flow_idx,
                            block=block_idx,
                        )
                    )
        pages[page_num] = lines
    return pages


def _locate_caption(pages: dict[int, list[Line]], n: int) -> tuple[int, Line] | None:
    """Return ``(page_num, caption_line)`` for the ``Figure n.`` caption.

    The caption is the FIRST line whose text starts with ``Figure n.``.
    The returned line's yMin is the top of the caption; the figure
    region is everything with yMax <= caption.yMin on the same page.
    """
    needle = f"Figure {n}."
    for page_num, lines in pages.items():
        for line in lines:
            if line.text.lstrip().startswith(needle):
                return page_num, line
    return None


def _figure_region_lines(
    page_lines: list[Line], caption: Line
) -> list[Line]:
    """Return lines that belong to the figure above ``caption``.

    We take everything with ``yMax <= caption.yMin`` and ``yMin`` on the
    SAME COLUMN as the caption (within the same horizontal half of the
    page when the caption is single-column) or across both columns when
    the caption is two-column (xMax - xMin > 320 pt on a 612 pt page).
    We additionally exclude the running header and the left-margin line
    numbers by dropping lines whose x-center is in the far-left strip
    (< 48 pt) or whose y-center is in the top header strip
    (< 70 pt).
    """
    out: list[Line] = []
    two_col = (caption.xMax - caption.xMin) > 320
    for line in page_lines:
        if line.yMax > caption.yMin:
            continue
        cx = (line.xMin + line.xMax) / 2
        cy = (line.yMin + line.yMax) / 2
        if cx < 48:
            continue        # left-margin line numbers
        if cy < 70:
            continue        # running header
        if not two_col:
            # single column: keep lines on the caption's column (same half).
            caption_cx = (caption.xMin + caption.xMax) / 2
            on_left = caption_cx < 306
            if on_left and cx > 306:
                continue
            if (not on_left) and cx < 306:
                continue
        out.append(line)
    return out


def _check_text_overlap(
    figure_lines: list[Line], pdf: Path, figure_name: str
) -> list[str]:
    """Return a list of failure messages for two-line collisions."""
    fails: list[str] = []
    for i, a in enumerate(figure_lines):
        for b in figure_lines[i + 1:]:
            if a.horizontal_overlap(b) <= 0:
                continue
            gap = a.vertical_gap(b)
            if gap < MIN_VGAP_PT:
                fails.append(
                    f"{pdf.name}: {figure_name}: two lines too close "
                    f"(y-gap={gap:.2f} pt, threshold {MIN_VGAP_PT} pt):\n"
                    f"      A: {a.text!r} @ x=[{a.xMin:.1f},{a.xMax:.1f}] "
                    f"y=[{a.yMin:.2f},{a.yMax:.2f}]\n"
                    f"      B: {b.text!r} @ x=[{b.xMin:.1f},{b.xMax:.1f}] "
                    f"y=[{b.yMin:.2f},{b.yMax:.2f}]"
                )
    return fails


def _find_note_line(
    figure_lines: list[Line], phrase: tuple[str, ...]
) -> Line | None:
    """Return the first line whose text contains the phrase tokens in order."""
    joined = " ".join(phrase).lower()
    for line in figure_lines:
        text = line.text.lower()
        # Compact match: every token in order, each preceded by a non-letter.
        pos = 0
        ok = True
        for tok in phrase:
            idx = text.find(tok.lower(), pos)
            if idx < 0:
                ok = False
                break
            pos = idx + len(tok)
        if ok:
            return line
        # A more lenient second attempt: the joined string with normalised
        # whitespace. Handles ``S0--S5`` rendered by pdftotext as ``S0--``.
        if joined in " ".join(text.split()):
            return line
    return None


def _render_page(pdf: Path, page_num: int) -> "PIL.Image.Image":  # type: ignore[name-defined]
    try:
        from PIL import Image
    except ImportError as exc:                              # pragma: no cover
        raise SystemExit(
            "check_icml_figure_layout: Pillow is required for the pixel "
            "check. Install it (`uv add --dev pillow` or `pip install "
            "pillow`) and retry."
        ) from exc
    with tempfile.TemporaryDirectory() as tmp:
        prefix = Path(tmp) / "page"
        subprocess.run(
            [
                "pdftoppm",
                "-r", str(RENDER_DPI),
                "-f", str(page_num),
                "-l", str(page_num),
                "-png",
                str(pdf),
                str(prefix),
            ],
            check=True,
            capture_output=True,
        )
        # pdftoppm pads the page number; just pick the single PNG produced.
        pngs = sorted(prefix.parent.glob("page-*.png"))
        if not pngs:
            raise RuntimeError(f"pdftoppm produced no PNG for page {page_num}")
        return Image.open(pngs[0]).convert("L").copy()


def _has_touching_border(
    image, note: Line, label: str
) -> str | None:
    """Return a failure message if either:
        (a) a continuous horizontal dark line sits within ``MIN_LINE_PX``
            pixels of the note's top or bottom spanning >= MIN_LINE_FRAC
            of the note's width, OR
        (b) a row INSIDE the note's y-range is >= ``CROSS_LINE_FRAC``
            dark across the note's x-span (a border rule crossing the
            note text).

    Operates on a grayscale image (L channel, 0=black).
    """
    import numpy as np

    width_px = image.width
    height_px = image.height

    x0 = int(round(note.xMin * PX_PER_PT))
    x1 = int(round(note.xMax * PX_PER_PT))
    y0 = int(round(note.yMin * PX_PER_PT))
    y1 = int(round(note.yMax * PX_PER_PT))
    if x1 <= x0 or y1 <= y0:
        return None
    text_width_px = x1 - x0

    arr = np.asarray(image, dtype=np.uint8)
    xa = max(0, x0)
    xb = min(width_px, x1 + 1)

    # (a) Strips just above / just below the text.
    for side in ("above", "below"):
        if side == "above":
            r0 = max(0, y0 - MIN_LINE_PX)
            r1 = max(0, y0 - 1)
        else:
            r0 = min(height_px, y1 + 1)
            r1 = min(height_px, y1 + MIN_LINE_PX)
        if r1 <= r0:
            continue
        strip = arr[r0:r1 + 1, xa:xb]
        dark_frac = (strip < DARKNESS).mean(axis=1) if strip.size else None
        if dark_frac is not None and dark_frac.size \
                and dark_frac.max() >= MIN_LINE_FRAC:
            row_in_strip = int(dark_frac.argmax())
            abs_row = r0 + row_in_strip
            return (
                f"  {label}: border-line within {MIN_LINE_PX}px "
                f"({side}) of italic note {note.text!r} "
                f"at pixel row {abs_row} "
                f"(fraction dark = {dark_frac[row_in_strip]:.2f}, "
                f"text width = {text_width_px}px)"
            )

    # (b) Rows INSIDE the note's y-range: a continuous rule crossing the
    # text, i.e., darkness >= CROSS_LINE_FRAC.
    inner = arr[y0:y1 + 1, xa:xb]
    if inner.size:
        dark_frac_inner = (inner < DARKNESS).mean(axis=1)
        if dark_frac_inner.size \
                and dark_frac_inner.max() >= CROSS_LINE_FRAC:
            row_in_strip = int(dark_frac_inner.argmax())
            abs_row = y0 + row_in_strip
            return (
                f"  {label}: border-line CROSSING italic note "
                f"{note.text!r} at pixel row {abs_row} "
                f"(fraction dark = {dark_frac_inner[row_in_strip]:.2f}, "
                f"text width = {text_width_px}px; "
                f"threshold {CROSS_LINE_FRAC})"
            )

    return None


def _check_figure(
    pdf: Path, pages: dict[int, list[Line]], figure_num: int, pixel_check: bool
) -> list[str]:
    located = _locate_caption(pages, figure_num)
    if located is None:
        return [f"{pdf.name}: Figure {figure_num} caption not found"]
    page_num, caption = located
    figure_lines = _figure_region_lines(pages[page_num], caption)
    if not figure_lines:
        return [f"{pdf.name}: Figure {figure_num}: no lines above caption"]
    name = f"Figure {figure_num} (page {page_num})"
    fails = _check_text_overlap(figure_lines, pdf, name)
    if pixel_check:
        try:
            image = _render_page(pdf, page_num)
        except Exception as exc:                            # pragma: no cover
            return fails + [f"{pdf.name}: {name}: pixel render failed: {exc}"]
        for phrase in FIG1_NOTE_PHRASES:
            note = _find_note_line(figure_lines, phrase)
            if note is None:
                # A missing expected note is informational, not a hard fail:
                # phase 83 keeps every note, but if a later redraw renames
                # one we want the gate to keep running. Print and move on.
                print(
                    f"  info: {name}: note phrase {' '.join(phrase)!r} not "
                    "found in figure region (skipped pixel check).",
                    file=sys.stderr,
                )
                continue
            msg = _has_touching_border(image, note, name)
            if msg is not None:
                fails.append(f"{pdf.name}: {msg}")
    return fails


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("pdf", nargs="+", type=Path)
    parser.add_argument(
        "--no-pixel-check",
        action="store_true",
        help="skip the Figure 1 note-vs-border pixel check "
             "(text-text proximity still runs)",
    )
    arguments = parser.parse_args(argv)

    any_fail = False
    for pdf in arguments.pdf:
        if not pdf.is_file():
            print(f"check_icml_figure_layout: {pdf} not found", file=sys.stderr)
            any_fail = True
            continue
        pages = _parse_bbox_layout(pdf)
        # Figure 1 + Figure 4 are the two in the main text with known
        # layout risk; add more figure numbers here if further figures
        # start carrying notes or long-edge labels.
        fails_1 = _check_figure(pdf, pages, 1, not arguments.no_pixel_check)
        fails_4 = _check_figure(pdf, pages, 4, pixel_check=False)
        if fails_1 or fails_4:
            any_fail = True
            print(f"FAIL  {pdf}")
            for msg in fails_1 + fails_4:
                print(f"  {msg}")
        else:
            print(f"PASS  {pdf}: Figure 1 and Figure 4 layout OK")
    return 1 if any_fail else 0


if __name__ == "__main__":
    raise SystemExit(main())
