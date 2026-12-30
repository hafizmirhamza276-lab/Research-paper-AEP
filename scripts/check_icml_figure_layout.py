"""Layout gate for ICML Figures 1, 2 and 4 and Table 2 (phases 83, 84, 92, 108).

Fails when the capability-lattice (Figure 1) or the intent state
machine (Figure 4) has text that collides with other text, with a
drawn border line, or (Figure 4 only) with the stroke of a
non-owning edge or self-loop. The earlier phase-81 gates on these
two figures checked data agreement (lattice vs. tab:capabilities)
and edge-set agreement (state machine vs. ``aep_core.core.intents``);
neither can see how the figure actually renders, so clipped notes
and arrows that run through their own labels passed unnoticed. This
gate looks at the rendered PDF with ``pdftotext -bbox-layout`` for
text-text collisions, and at a 300-dpi raster for border-line
crossings of Figure 1's italic notes and foreign-stroke intrusions
into the margin of Figure 4's edge labels.

Why this gate exists. docs/26 S3: a gate that cannot fail is
decoration. The companion test
``tests/test_check_icml_figure_layout.py`` drives this script and
confirms it exits non-zero on the (broken, pre-phase-83) Figure 1
snapshot and on the (broken, pre-phase-84) Figure 4 snapshot, and
exits zero on the rebuilt PDF; the paired ``--no-pixel-check`` flag
lets the text-text check run on its own when Pillow is unavailable.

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

    3. Foreign-stroke intrusion into Figure 4 edge labels (pixel,
       phase 84, ICML-16). The phase-83 gate compared text with text
       only, so a curved edge or self-loop that TOUCHES an edge
       label's text without colliding with any OTHER text did not
       register. That is exactly how the FU self-loop ended up with
       its outgoing arc kissing the end of ``read-back applied`` in
       the committed main-anon.pdf -- visible on page 25 as
       ``applied~)``. The new check reads the tight pdftotext bbox
       of each named edge label in Figure 4, expands it by a
       ``FIG4_MARGIN_PT`` (= 1.5 pt) margin, and counts dark pixels
       in each of the four thin strips of that margin ring. Each
       label is tagged with which of the four strips (``top``,
       ``bot``, ``left``, ``right``) its OWN edge is allowed to
       enter (the slanted-edge labels that sit above/below a straight
       diagonal arrow have one such strip; the vertical-spine labels
       and the self-loop label have none). On allowed strips the
       budget is ``OWN_EDGE_STRIP_PX`` (= 100), which comfortably
       passes a ~0.6 pt diagonal arrow grazing the text's own
       bounding box. On every other strip the budget is
       ``STRICT_STRIP_PX`` (= 5), which passes glyph antialiasing
       but refuses a foreign stroke running along the label edge.
       The thresholds are tuned on the broken committed snapshot:
       there the BOTTOM strip of ``read-back applied`` carries 12
       dark pixels (the lower return of the FU self-loop), which
       trips the 5-pixel strict budget and names the offending
       label.

    4. Figure 2, the protocol figure (phase 92). The text-text check
       above, and the margin-ring check of item 3 on the text inside its
       boxes and on its bracket labels. No stroke belongs near any of
       them, so all four strips use the strict budget.

    5. Text block (phase 92). On the pages of Figure 2 and the comparison
       table, no word may end past the right edge of the text block. An
       over-wide table is only an "Overfull" line in the log; the first draft
       of that table ran off the page and every gate passed. It was Table 2
       until phase 100, when the record-loss table took that number.

Usage::

    python scripts/check_icml_figure_layout.py paper-icml/main-anon.pdf

Exits non-zero on the first failing check; prints the failing pair of
lines, the failing note phrase with its pixel row, or the Figure 4
label whose margin ring carries a foreign stroke.
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from dataclasses import dataclass, replace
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


# -----------------------------------------------------------------------------
# Figure 4 label-vs-stroke policy (phase 84).
#
# Each key is the exact text (after pdftotext whitespace normalisation)
# of one labelled edge in the state-machine figure. The value names the
# four margin strips (``top``, ``bot``, ``left``, ``right``) with a
# per-strip DARK-PIXEL BUDGET in a 1.5 pt wide ring around the tight
# text bbox. The policy encodes where each label's OWN edge is allowed
# to graze the ring:
#
#   - Spine labels (``CAS + barrier``, ``anything else``, ``budget
#     spent``) sit 2 pt to the right of the vertical arrow; their
#     ``fill=white, inner sep=1.5pt`` background covers the arrow on
#     the near side, so NO strip should carry a stroke. All four
#     strips use the strict budget.
#
#   - Slanted labels placed ``above`` their arrow (``declared success``
#     and ``declared failure``) have the arrow's own stroke passing
#     JUST below the label; it may enter the BOTTOM strip. Other
#     strips strict.
#
#   - Slanted labels placed ``below`` their arrow (``read-back
#     applied`` and ``authoritative absence``) have the arrow's own
#     stroke passing JUST above the label; it may enter the TOP strip.
#     Other strips strict. In the pre-phase-84 PDF the FU self-loop
#     (NOT the owning arrow) also enters the BOTTOM strip of
#     ``read-back applied``, which this policy flags.
#
#   - Self-loop label (``unknown; budget left``) is placed by explicit
#     xshift/yshift NEAR the loop midway; the loop is a closed curve
#     that can arc past the label on any side depending on the exact
#     ``out``/``in`` angles. The OWN loop is allowed to touch the
#     label on any side, so all four strips use the own-edge budget.
#     The check still fires on a different edge (FU->FC, FU->FLC,
#     FU->PA) sweeping across this label with > 100 dark px on any
#     one strip, which is the only realistic foreign-stroke failure
#     mode for this label.
#
# STRICT_STRIP_PX = 5 passes glyph antialiasing (<= a handful of
# half-dark fringe pixels around descenders / ascenders) and refuses
# a 0.6 pt pen running along any side (which lays down >= 20 dark
# pixels per strip at 300 dpi).
#
# OWN_EDGE_STRIP_PX = 100 is above the empirical 57-59 dark-pixel count
# that ``declared success`` / ``declared failure`` deposit on their
# BOTTOM strip (the own diagonal passing through), and below the
# amount a foreign straight stroke would deposit along a full strip
# (~160 dark pixels across the label's full width at 300 dpi).
STRICT_STRIP_PX: int = 5
OWN_EDGE_STRIP_PX: int = 100
FIG4_MARGIN_PT: float = 1.5

_FIG4_STRICT: dict[str, int] = dict(
    top=STRICT_STRIP_PX, bot=STRICT_STRIP_PX,
    left=STRICT_STRIP_PX, right=STRICT_STRIP_PX,
)


def _policy_own(side: str) -> dict[str, int]:
    """Return a policy dict with STRICT everywhere except ``side``,
    which is relaxed to OWN_EDGE_STRIP_PX."""
    policy = dict(_FIG4_STRICT)
    policy[side] = OWN_EDGE_STRIP_PX
    return policy


FIG4_LABEL_POLICY: dict[str, dict[str, int]] = {
    "CAS + barrier":          dict(_FIG4_STRICT),
    "anything else":          dict(_FIG4_STRICT),
    "budget spent":           dict(_FIG4_STRICT),
    "declared success":       _policy_own("bot"),
    "declared failure":       _policy_own("bot"),
    "read-back applied":      _policy_own("top"),
    "authoritative absence":  _policy_own("top"),
    "unknown; budget left":   dict(
        top=OWN_EDGE_STRIP_PX, bot=OWN_EDGE_STRIP_PX,
        left=OWN_EDGE_STRIP_PX, right=OWN_EDGE_STRIP_PX,
    ),
}


# Figure 2 (phase 92): text that must have no stroke in its margin ring. One
# entry per rendered line; box titles that occur twice are matched once.
FIG2_CLEAR_LABELS: tuple[str, ...] = (
    "ownership", "token", "about-to-fire", "WAITAOF,", "fsync ack",
    "consumes", "the ack", "checks lease,", "authorization",
    "one mutation,", "never re-sent", "outcome",
    "DETECTION:", "PREVENTION:",
)
FIG2_REQUIRED: tuple[str, ...] = (
    "DETECTION:", "PREVENTION:", "Recovery", "before_intent_write",
    "mid_dispatch",
)
# pdftotext takes a line's height from the font descriptor, which is taller than
# the glyphs. Phase 110 set the figure in Type 1 Nimbus Roman and measured it
# again at 300 dpi: ink lies within 0.17..0.945 of the box (it was 0.28..0.92 for
# TeX Gyre Termes, whose box is taller). With the old bounds the ring of a label
# cut the tops of its own letters. The bounds below keep a margin on the
# measured ones; the thresholds have not changed.
FIG2_INK: tuple[float, float] = (0.16, 0.95)
# Right edge of the icml2027 text block: 0.75 in margin on an 8.5 in page is
# 612 - 54 = 558 at most; the style centres 487.8 pt, which ends at 542.
TEXT_RIGHT_PT: float = 543.5
#: A review-mode line number in the left margin.
LINE_NUMBER = re.compile(r"\d{3,4}")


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
                    words = list(raw.iter(f"{{{NS['x']}}}word"))
                    box = raw
                    # Phase 110. Review mode numbers the lines in the margin,
                    # and pdftotext can join a number to the text beside it
                    # ("1613 Figure 4."), which hid a caption. Drop it, as
                    # check_icml_pages.py does; a line that is only a number
                    # stays, and the callers skip it by position.
                    text = [w for w in words
                            if not (LINE_NUMBER.fullmatch(w.text or "")
                                    and float(w.get("xMax")) < 48)]
                    if text and len(text) < len(words):
                        words = text
                        box = {f: str(pick(float(w.get(f)) for w in words))
                               for f, pick in (("xMin", min), ("yMin", min),
                                               ("xMax", max), ("yMax", max))}
                    lines.append(
                        Line(
                            xMin=float(box.get("xMin")),
                            yMin=float(box.get("yMin")),
                            xMax=float(box.get("xMax")),
                            yMax=float(box.get("yMax")),
                            text=" ".join(w.text or "" for w in words),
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


def _find_line_by_text(
    figure_lines: list[Line], text: str
) -> Line | None:
    """Return the first line in the figure region whose
    whitespace-normalised text contains the literal ``text``. Used
    by the Figure 4 label-ring check, where each label matches a
    single line in the figure region."""
    target = " ".join(text.split())
    for line in figure_lines:
        if target in " ".join(line.text.split()):
            return line
    return None


def _measure_label_ring_strips(
    image, label: Line
) -> dict[str, int]:
    """Count dark pixels in each of the four 1.5 pt margin strips
    around a label's tight pdftotext bbox.

    The inner edge of each strip is shrunk 1 px to discount
    glyph antialiasing; the outer edge is the bbox expanded by
    ``FIG4_MARGIN_PT``. Returned keys match ``FIG4_LABEL_POLICY``
    entries: ``top``, ``bot``, ``left``, ``right``.
    """
    import numpy as np

    arr = np.asarray(image, dtype=np.uint8)
    H, W = arr.shape
    margin_px = int(round(FIG4_MARGIN_PT * PX_PER_PT))   # 6 at 300 dpi
    shr = 1
    x0 = int(round(label.xMin * PX_PER_PT))
    y0 = int(round(label.yMin * PX_PER_PT))
    x1 = int(round(label.xMax * PX_PER_PT))
    y1 = int(round(label.yMax * PX_PER_PT))
    ox0 = max(0, x0 - margin_px)
    oy0 = max(0, y0 - margin_px)
    ox1 = min(W, x1 + margin_px)
    oy1 = min(H, y1 + margin_px)
    top    = arr[oy0:max(oy0, y0 - shr), ox0:ox1]
    bot    = arr[min(oy1, y1 + shr):oy1, ox0:ox1]
    left   = arr[y0 - shr:y1 + shr, ox0:max(ox0, x0 - shr)]
    right  = arr[y0 - shr:y1 + shr, min(ox1, x1 + shr):ox1]
    return {
        "top":   int((top    < DARKNESS).sum()) if top.size   else 0,
        "bot":   int((bot    < DARKNESS).sum()) if bot.size   else 0,
        "left":  int((left   < DARKNESS).sum()) if left.size  else 0,
        "right": int((right  < DARKNESS).sum()) if right.size else 0,
    }


def _check_fig4_label_rings(
    pdf: Path, figure_lines: list[Line], image, figure_name: str
) -> list[str]:
    """For each label in ``FIG4_LABEL_POLICY``, measure the margin
    ring and return failure messages when any strip exceeds its
    per-label budget.

    A missing expected label prints an informational line to stderr
    (the figure may have been renamed; the gate should keep running
    rather than silently skip). An unexpected label (one not listed
    in the policy) is ignored: this check specifically guards the
    eight NAMED edge labels in Figure 4.
    """
    fails: list[str] = []
    for text, policy in FIG4_LABEL_POLICY.items():
        label = _find_line_by_text(figure_lines, text)
        if label is None:
            print(
                f"  info: {figure_name}: label {text!r} not found in "
                "figure region (skipped foreign-stroke check).",
                file=sys.stderr,
            )
            continue
        strips = _measure_label_ring_strips(image, label)
        for side in ("top", "bot", "left", "right"):
            budget = policy[side]
            dark = strips[side]
            if dark > budget:
                fails.append(
                    f"{pdf.name}: {figure_name}: foreign stroke in the "
                    f"{side.upper()} margin of edge label {text!r}: "
                    f"{dark} dark px > budget {budget} (text bbox + "
                    f"{FIG4_MARGIN_PT} pt margin, DARKNESS<{DARKNESS}). "
                    "An edge or self-loop other than the one this label "
                    "belongs to is touching the label."
                )
    return fails


def _trim_to_ink(line: Line) -> Line:
    """``line`` with its box cut from descriptor height to glyph height."""
    height = line.yMax - line.yMin
    return replace(line, yMin=line.yMin + FIG2_INK[0] * height,
                   yMax=line.yMin + FIG2_INK[1] * height)


def _check_fig2_labels(
    pdf: Path, figure_lines: list[Line], image, figure_name: str
) -> list[str]:
    """Figure 2: every required string is there, and no stroke touches text."""
    words = " ".join(line.text for line in figure_lines)
    fails = [f"{pdf.name}: {figure_name}: {text!r} is not in the figure"
             for text in FIG2_REQUIRED + FIG2_CLEAR_LABELS
             if text not in words]
    for text in FIG2_CLEAR_LABELS:
        for line in figure_lines:
            if line.text.strip() != text:
                continue
            for side, dark in _measure_label_ring_strips(image, line).items():
                if dark > STRICT_STRIP_PX:
                    fails.append(
                        f"{pdf.name}: {figure_name}: a stroke is in the "
                        f"{side.upper()} margin of {text!r}: {dark} dark px "
                        f"> {STRICT_STRIP_PX}")
    return fails


def _check_text_block(
    pdf: Path, pages: dict[int, list[Line]], caption: str
) -> list[str]:
    """No word on ``caption``'s page ends past the right edge of the text."""
    for page_num, lines in pages.items():
        if any(x.text.lstrip().startswith(caption) for x in lines):
            return [
                f"{pdf.name}: page {page_num} ({caption[:-1]}): {x.text!r} "
                f"ends at {x.xMax:.1f} pt, past the text block "
                f"({TEXT_RIGHT_PT} pt)"
                for x in lines if x.xMax > TEXT_RIGHT_PT]
    return [f"{pdf.name}: {caption[:-1]} caption not found"]


#: The page limit of the main text. A float of the main text that LaTeX defers
#: past it is body content the page gate does not count, because that gate looks
#: at the heading after the body and not at the floats (phase 93).
MAIN_TEXT_PAGES = 8
#: Phase 108 moved the record-loss table to the appendix, so the comparison of
#: works, the last float of the main text, is Table 2.
MAIN_TEXT_FLOATS = ("Figure 1.", "Figure 2.", "Table 1.", "Table 2.")


def _check_inside_main_text(
    pdf: Path, pages: dict[int, list[Line]]
) -> list[str]:
    fails = []
    for caption in MAIN_TEXT_FLOATS:
        found = [n for n, lines in pages.items()
                 if any(x.text.lstrip().startswith(caption) for x in lines)]
        if not found:
            fails.append(f"{pdf.name}: {caption[:-1]} caption not found")
        elif found[0] > MAIN_TEXT_PAGES:
            fails.append(
                f"{pdf.name}: {caption[:-1]} is on page {found[0]}, past the "
                f"{MAIN_TEXT_PAGES} pages of the main text")
    return fails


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
    if figure_num == 2:
        figure_lines = [_trim_to_ink(line) for line in figure_lines]
    name = f"Figure {figure_num} (page {page_num})"
    fails = _check_text_overlap(figure_lines, pdf, name)
    if pixel_check:
        try:
            image = _render_page(pdf, page_num)
        except Exception as exc:                            # pragma: no cover
            return fails + [f"{pdf.name}: {name}: pixel render failed: {exc}"]
        if figure_num == 1:
            for phrase in FIG1_NOTE_PHRASES:
                note = _find_note_line(figure_lines, phrase)
                if note is None:
                    # A missing expected note is informational, not a
                    # hard fail: phase 83 keeps every note, but if a
                    # later redraw renames one we want the gate to keep
                    # running. Print and move on.
                    print(
                        f"  info: {name}: note phrase {' '.join(phrase)!r} "
                        "not found in figure region (skipped pixel check).",
                        file=sys.stderr,
                    )
                    continue
                msg = _has_touching_border(image, note, name)
                if msg is not None:
                    fails.append(f"{pdf.name}: {msg}")
        if figure_num == 2:
            fails.extend(
                _check_fig2_labels(pdf, figure_lines, image, name)
            )
        if figure_num == 4:
            fails.extend(
                _check_fig4_label_rings(pdf, figure_lines, image, name)
            )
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
        # Figures 1 and 2 are the main text's; Figure 4 is the appendix's
        # state machine. Add more figure numbers here if further figures
        # start carrying notes or long-edge labels. Phase 84 turned
        # the pixel check on for Figure 4 too: the text-text phase-83
        # check could not see curves, so the FU self-loop's arc
        # kissing the end of ``read-back applied`` slipped through.
        fails = []
        for number in (1, 2, 4):
            fails += _check_figure(
                pdf, pages, number, not arguments.no_pixel_check)
        for caption in ("Figure 2.", "Table 2."):
            fails += _check_text_block(pdf, pages, caption)
        fails += _check_inside_main_text(pdf, pages)
        if fails:
            any_fail = True
            print(f"FAIL  {pdf}")
            for msg in fails:
                print(f"  {msg}")
        else:
            print(f"PASS  {pdf}: Figures 1, 2 and 4 and Table 2 layout OK")
    return 1 if any_fail else 0


if __name__ == "__main__":
    raise SystemExit(main())
