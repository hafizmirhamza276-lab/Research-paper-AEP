r"""Page-count gate for the ICML manuscript (phase 72, ICML-6).

What counts toward the limit
    ICML 2027 (docs/41 section 1, row F1; source: the Call for Papers and the
    Author Instructions, read 2026-12-16) limits the MAIN BODY to 8 pages.
    References, the appendix, the impact statement and the AI disclosure are
    unlimited and do not count. In paper-icml/main.tex the bibliography is
    typeset immediately before the ``% ICML-APPENDIX-STARTS-HERE`` marker and
    the appendix after it, so "main body" is exactly: everything typeset before
    the ``References`` heading.

How it is measured (from the built PDF, not from the sources)
    ``pdftotext -bbox-layout`` gives every text line and word with its bounding
    box.
    The References heading is the first text line (margin line numbers
    removed) that reads exactly ``References`` and starts at a column's left
    edge. Its position is turned
    into a page count, column-aware (the ICML layout has two columns):

        main_pages = (page - 1) + column * 0.5 + 0.5 * f

    where ``column`` is 0 (left) or 1 (right) and ``f`` is how far down the
    column's text area the heading starts (0 at the top, 1 at the bottom). A
    heading at the very top of page 9's left column therefore gives exactly
    8.0: eight full pages of body and nothing of page 9. One body line on
    page 9 above the heading gives more than 8.0 and fails.

    The text area (top and bottom) is measured from the document itself: the
    extent of the body lines on all pages, excluding the running header, the
    page number and the review-mode line numbers in the margins.

Fail-closed
    The gate FAILS (exit 1) when the main body exceeds the limit, when no
    References heading can be found, or when pdftotext is missing or fails.
    It never assumes a length it could not measure.

``--sections`` also prints where every top-level numbered section heading
(``1. Introduction``) and appendix heading (``A. ...``) starts, and the length
of each, so a report can quote per-section lengths from the same measurement.
"""

from __future__ import annotations

import argparse
import html
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

DEFAULT_MAX_PAGES = 8.0
HEADING = "References"

_LINE = re.compile(r"<line [^>]*>(.*?)</line>", re.S)
_WORD = re.compile(
    r'<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">'
    r"([^<]*)</word>"
)
_PAGE = re.compile(r'<page width="([\d.]+)" height="([\d.]+)">(.*?)</page>', re.S)
#: "1. Introduction", "10. Threats": top level only (not "1.2. ...").
_SECTION = re.compile(r"^(\d+)\.\s+([A-Z].*)$")
#: Appendix headings: "A. Title", "B. ...".
_APPENDIX = re.compile(r"^([A-Z])\.\s+([A-Z].*)$")


@dataclass(frozen=True)
class Line:
    """One text line, with the margin words (review-mode line numbers)
    already removed and the box recomputed from the words that remain."""
    page: int  # 1-based
    x0: float
    y0: float
    x1: float
    y1: float
    text: str


@dataclass(frozen=True)
class Page:
    number: int
    width: float
    height: float
    lines: tuple[Line, ...]


def _in_margin(x0: float, x1: float, width: float) -> bool:
    """Review mode numbers every line in both outer margins; pdftotext
    sometimes merges those numbers into the neighbouring text line."""
    return x1 < 0.08 * width or x0 > 0.92 * width


def parse_bbox(xml: str) -> list[Page]:
    pages: list[Page] = []
    for number, match in enumerate(_PAGE.finditer(xml), 1):
        width, height, body = float(match.group(1)), float(match.group(2)), match.group(3)
        lines = []
        for raw in _LINE.findall(body):
            words = [(float(a), float(b), float(c), float(d), html.unescape(t))
                     for a, b, c, d, t in _WORD.findall(raw)]
            words = [w for w in words if not _in_margin(w[0], w[2], width)]
            if not words or not "".join(w[4] for w in words).strip():
                continue
            lines.append(Line(number, min(w[0] for w in words), min(w[1] for w in words),
                              max(w[2] for w in words), max(w[3] for w in words),
                              " ".join(w[4] for w in words)))
        pages.append(Page(number, width, height, tuple(lines)))
    return pages


def is_body(line: Line, page: Page) -> bool:
    """Not the running header, not the page number."""
    if line.y1 < 0.08 * page.height:  # running header
        return False
    if line.y0 > 0.92 * page.height:  # page number / footer
        return False
    return True


def text_area(pages: list[Page]) -> tuple[float, float]:
    tops = [ln.y0 for p in pages for ln in p.lines if is_body(ln, p)]
    bottoms = [ln.y1 for p in pages for ln in p.lines if is_body(ln, p)]
    if not tops:
        raise ValueError("no body text found in the PDF")
    return min(tops), max(bottoms)


def position(line: Line, page: Page, top: float, bottom: float) -> float:
    """Pages of document before ``line`` (column-aware).

    A line with no body line above it in its own column on its page starts
    that column: nothing of the column is used before it, so its fraction is
    exactly 0. (A heading's box starts a little below the text-area top
    because of the space set above headings; without this rule a References
    heading at the very top of page 9 would read 8.001 pages.)"""
    right = line.x0 >= page.width / 2
    column = 1 if right else 0
    above = [ln for ln in page.lines
             if is_body(ln, page) and (ln.x0 >= page.width / 2) == right
             and ln.y0 < line.y0 - 0.5]
    if not above:
        frac = 0.0
    else:
        frac = (line.y0 - top) / (bottom - top) if bottom > top else 0.0
        frac = min(max(frac, 0.0), 1.0)
    return (page.number - 1) + 0.5 * column + 0.5 * frac


def _column_left_edges(pages: list[Page]) -> tuple[float, float]:
    """The x at which body text starts in the left and the right column
    (the most common line x0 on each side)."""
    left: dict[int, int] = {}
    right: dict[int, int] = {}
    for p in pages:
        for ln in p.lines:
            if not is_body(ln, p):
                continue
            side = right if ln.x0 >= p.width / 2 else left
            key = round(ln.x0)
            side[key] = side.get(key, 0) + 1
    lx = max(left, key=left.get) if left else 0
    rx = max(right, key=right.get) if right else 0
    return float(lx), float(rx)


def _at_column_edge(line: Line, page: Page, edges: tuple[float, float]) -> bool:
    edge = edges[1] if line.x0 >= page.width / 2 else edges[0]
    return abs(line.x0 - edge) <= 3.0


def _reading_order(page: Page) -> list[Line]:
    """Left column top to bottom, then the right column."""
    return sorted((ln for ln in page.lines if is_body(ln, page)),
                  key=lambda ln: (ln.x0 >= page.width / 2, ln.y0))


def find_heading(pages: list[Page], heading: str = HEADING) -> tuple[Line, Page] | None:
    edges = _column_left_edges(pages)
    for page in pages:
        for line in _reading_order(page):
            if line.text.strip() == heading and _at_column_edge(line, page, edges):
                return line, page
    return None


@dataclass(frozen=True)
class Measurement:
    total_pages: int
    heading_page: int
    heading_column: str
    main_pages: float


def measure(pages: list[Page], heading: str = HEADING) -> Measurement:
    found = find_heading(pages, heading)
    if found is None:
        raise ValueError(f"no '{heading}' heading found in the PDF")
    line, page = found
    top, bottom = text_area(pages)
    return Measurement(
        total_pages=len(pages),
        heading_page=page.number,
        heading_column="right" if line.x0 >= page.width / 2 else "left",
        main_pages=position(line, page, top, bottom),
    )


def section_starts(pages: list[Page]) -> list[tuple[str, float]]:
    """(heading text, position) for every top-level section, the References
    heading and every appendix section, in document order. A heading is a
    line at a column's left edge that matches ``1. Title`` / ``A. Title``."""
    edges = _column_left_edges(pages)
    top, bottom = text_area(pages)
    found: list[tuple[str, float]] = []
    seen_refs = False
    for page in pages:
        for line in _reading_order(page):
            if not _at_column_edge(line, page, edges):
                continue
            text = line.text.strip()
            if text == HEADING and not seen_refs:
                seen_refs = True
                found.append((text, position(line, page, top, bottom)))
            elif (_SECTION.match(text) and not seen_refs) or (
                    _APPENDIX.match(text) and seen_refs):
                found.append((text, position(line, page, top, bottom)))
    return found


def run_pdftotext(pdf: Path) -> str:
    exe = shutil.which("pdftotext")
    if exe is None:
        raise RuntimeError("pdftotext not found (poppler-utils)")
    proc = subprocess.run([exe, "-bbox-layout", str(pdf), "-"],
                          capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        raise RuntimeError(f"pdftotext failed ({proc.returncode}): {proc.stderr.strip()}")
    return proc.stdout


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("pdf", type=Path)
    parser.add_argument("--max-pages", type=float, default=DEFAULT_MAX_PAGES)
    parser.add_argument("--sections", action="store_true",
                        help="also print where each section starts and its length")
    args = parser.parse_args(argv)
    if not args.pdf.is_file():
        print(f"  FAIL  {args.pdf}: no such file")
        return 1
    try:
        pages = parse_bbox(run_pdftotext(args.pdf))
        result = measure(pages)
    except (RuntimeError, ValueError) as exc:
        print(f"  FAIL  cannot measure the main text: {exc}")
        return 1

    if args.sections:
        starts = section_starts(pages)
        print("section starts (page units, column-aware; length = next start - this start):")
        for i, (name, pos) in enumerate(starts):
            nxt = starts[i + 1][1] if i + 1 < len(starts) else float(len(pages))
            print(f"  {pos:6.2f}  {nxt - pos:5.2f}  {name}")

    print(f"total pages: {result.total_pages}; References heading on page "
          f"{result.heading_page} ({result.heading_column} column); main text "
          f"before the references: {result.main_pages:.2f} pages "
          f"(limit {args.max_pages:g})")
    if result.main_pages > args.max_pages + 1e-9:
        print(f"  FAIL  main text is {result.main_pages:.2f} pages, over the "
              f"{args.max_pages:g}-page limit")
        return 1
    print("  PASS  main text within the page limit")
    return 0


if __name__ == "__main__":
    sys.exit(main())
