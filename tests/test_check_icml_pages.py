"""Phase 72: ``scripts/check_icml_pages.py``, the ICML page-limit gate.

Rule 13: every failing branch is driven to fail on synthetic
``pdftotext -bbox-layout`` XML. There is deliberately no test that reads
``paper-icml/main*.pdf``: those PDFs are not tracked, so such a test would
skip in CI (which fails on any skip) and, locally, would judge whichever stale
PDF happens to be on disk. The real PDFs are gated where they are made, by
``scripts/build_icml_paper.sh``.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from scripts import check_icml_pages as gate

ROOT = Path(__file__).resolve().parents[1]
W, H = 612.0, 792.0
LEFT, RIGHT = 55.44, 307.44
TOP, BOTTOM = 70.0, 720.0


def _line(x: float, y: float, text: str) -> str:
    words = []
    cx = x
    for word in text.split():
        words.append(f'<word xMin="{cx:.2f}" yMin="{y:.2f}" xMax="{cx + 20:.2f}" '
                     f'yMax="{y + 9:.2f}">{word}</word>')
        cx += 25
    return (f'<line xMin="{x:.2f}" yMin="{y:.2f}" xMax="{cx:.2f}" yMax="{y + 9:.2f}">'
            + "".join(words) + "</line>")


def _page(lines: list[tuple[float, float, str]], number: int = 1,
          fill: bool = True) -> str:
    body = [
        # Running header, page number, and review-mode line numbers in both
        # margins: none of them may count as body text.
        _line(198, 48, "AEP: running title"),
        _line(296, 733, str(number)),
        _line(25.5, TOP, "001"),
        _line(570, TOP, "002"),
    ]
    if fill:
        # Text-area extent: one line at the very top and one at the bottom.
        body += [_line(LEFT, TOP, "top"), _line(LEFT, BOTTOM - 9, "bottom"),
                 _line(RIGHT, TOP, "top")]
    body += [_line(x, y, text) for x, y, text in lines]
    return (f'<page width="{W}" height="{H}"><flow><block xMin="0" yMin="0" '
            f'xMax="1" yMax="1">' + "".join(body) + "</block></flow></page>")


def _doc(n_pages: int, refs_page: int | None, refs_x: float = LEFT,
         refs_y: float = TOP, extra: list[tuple[int, float, float, str]] | None = None) -> str:
    pages = []
    for number in range(1, n_pages + 1):
        lines: list[tuple[float, float, str]] = [(LEFT, 300, "body text line")]
        if number == refs_page:
            lines.append((refs_x, refs_y, "References"))
        for page, x, y, text in extra or []:
            if page == number:
                lines.append((x, y, text))
        pages.append(_page(lines, number))
    return "<doc>" + "".join(pages) + "</doc>"


def _measure(xml: str) -> float:
    return gate.measure(gate.parse_bbox(xml)).main_pages


def test_references_at_the_top_of_page_nine_is_exactly_eight_pages() -> None:
    assert _measure(_doc(12, refs_page=9)) == pytest.approx(8.0)


def test_references_in_the_right_column_of_page_eight_passes() -> None:
    value = _measure(_doc(12, refs_page=8, refs_x=RIGHT, refs_y=400))
    assert 7.5 < value < 8.0


def test_one_body_line_on_page_nine_before_the_references_fails() -> None:
    value = _measure(_doc(12, refs_page=9, refs_y=200))
    assert value > 8.0


def test_references_on_page_thirty_fails_through_main(tmp_path: Path,
                                                      monkeypatch: pytest.MonkeyPatch) -> None:
    xml = _doc(42, refs_page=30, refs_x=RIGHT, refs_y=392)
    pdf = tmp_path / "x.pdf"
    pdf.write_bytes(b"%PDF-1.5\n")
    monkeypatch.setattr(gate, "run_pdftotext", lambda _p: xml)
    assert gate.main([str(pdf)]) == 1


def test_main_passes_within_the_limit(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    xml = _doc(20, refs_page=8, refs_x=RIGHT, refs_y=600)
    pdf = tmp_path / "x.pdf"
    pdf.write_bytes(b"%PDF-1.5\n")
    monkeypatch.setattr(gate, "run_pdftotext", lambda _p: xml)
    assert gate.main([str(pdf)]) == 0


def test_a_tighter_limit_makes_the_same_pdf_fail(tmp_path: Path,
                                                 monkeypatch: pytest.MonkeyPatch) -> None:
    xml = _doc(20, refs_page=8, refs_x=RIGHT, refs_y=600)
    pdf = tmp_path / "x.pdf"
    pdf.write_bytes(b"%PDF-1.5\n")
    monkeypatch.setattr(gate, "run_pdftotext", lambda _p: xml)
    assert gate.main([str(pdf), "--max-pages", "7"]) == 1


def test_no_references_heading_fails_closed(tmp_path: Path,
                                            monkeypatch: pytest.MonkeyPatch) -> None:
    xml = _doc(10, refs_page=None)
    pdf = tmp_path / "x.pdf"
    pdf.write_bytes(b"%PDF-1.5\n")
    monkeypatch.setattr(gate, "run_pdftotext", lambda _p: xml)
    assert gate.main([str(pdf)]) == 1


def test_the_word_references_inside_a_sentence_is_not_the_heading() -> None:
    xml = _doc(12, refs_page=None,
               extra=[(3, LEFT, 200, "References to the appendix follow")])
    with pytest.raises(ValueError):
        gate.measure(gate.parse_bbox(xml))


def test_an_indented_references_line_is_not_the_heading() -> None:
    # A body line that happens to read "References" but is not at a column's
    # left edge (e.g. inside a table) must not end the main text early.
    xml = _doc(12, refs_page=10, extra=[(2, LEFT + 60, 300, "References")])
    assert _measure(xml) == pytest.approx(9.0)


def test_margin_line_numbers_merged_into_a_line_are_ignored() -> None:
    # pdftotext can merge a review-mode line number into the text line; the
    # number sits in the margin and must not move the line off the column edge.
    merged = ('<line xMin="25.5" yMin="70" xMax="120" yMax="79">'
              '<word xMin="25.5" yMin="70" xMax="40" yMax="79">1375</word>'
              f'<word xMin="{LEFT}" yMin="70" xMax="110" yMax="79">References</word>'
              "</line>")
    xml = _doc(12, refs_page=None).replace("</block></flow></page>",
                                          merged + "</block></flow></page>", 1)
    pages = gate.parse_bbox(xml)
    line, page = gate.find_heading(pages)
    assert page.number == 1 and line.text == "References"


def test_missing_pdf_fails(tmp_path: Path) -> None:
    assert gate.main([str(tmp_path / "absent.pdf")]) == 1


def test_section_starts_lists_sections_then_references_then_appendix() -> None:
    xml = _doc(12, refs_page=9, extra=[
        (1, LEFT, 100, "1. Introduction"),
        (3, RIGHT, 100, "2. Model"),
        (3, LEFT + 60, 500, "3. not a heading (indented)"),
        (10, LEFT, 100, "A. Proofs"),
        (5, LEFT, 100, "A. not an appendix before the references"),
    ])
    names = [name for name, _ in gate.section_starts(gate.parse_bbox(xml))]
    assert names == ["1. Introduction", "2. Model", "References", "A. Proofs"]


def test_a_heading_a_little_below_the_text_top_still_starts_the_column() -> None:
    # The heading's box starts below the text-area top (space above headings),
    # but nothing of page 9's left column precedes it: exactly 8 pages.
    pages = [_page([(LEFT, 300, "body text line")], n) for n in range(1, 9)]
    pages.append(_page([(LEFT, TOP + 6, "References"), (LEFT, 300, "Smith 2020")],
                       9, fill=False))
    pages += [_page([(LEFT, 300, "body")], n) for n in range(10, 12)]
    xml = "<doc>" + "".join(pages) + "</doc>"
    assert _measure(xml) == pytest.approx(8.0)


def test_one_line_above_the_heading_on_page_nine_still_fails() -> None:
    pages = [_page([(LEFT, 300, "body text line")], n) for n in range(1, 9)]
    pages.append(_page([(LEFT, TOP, "last body line"), (LEFT, TOP + 14, "References")],
                       9, fill=False))
    xml = "<doc>" + "".join(pages) + "</doc>"
    assert _measure(xml) > 8.0


# Phase 75 (ICML-8): the Impact Statement is an additional recognised main-body
# end heading, uncounted by ICML rule F1 (and specifically by row ET in
# docs/41). The gate must count up to whichever end-heading comes FIRST in
# reading order.


def test_impact_statement_at_top_of_page_nine_is_exactly_eight_pages() -> None:
    xml = _doc(12, refs_page=11, extra=[(9, LEFT, TOP, "Impact Statement")])
    # The References heading is still present (page 11) but the Impact
    # Statement comes first in reading order and is the boundary.
    assert _measure(xml) == pytest.approx(8.0)


def test_impact_statement_takes_precedence_over_a_later_references() -> None:
    xml = _doc(12, refs_page=10, refs_x=LEFT, refs_y=300,
               extra=[(9, LEFT, TOP, "Impact Statement")])
    # Even though References exists later, the measurement ends at the
    # Impact Statement (page 9, top), which gives exactly 8.0.
    result = gate.measure(gate.parse_bbox(xml))
    assert result.heading_text == "Impact Statement"
    assert result.main_pages == pytest.approx(8.0)


def test_body_overflow_with_impact_statement_still_fails() -> None:
    # Broken input: enough body material was left before the Impact
    # Statement to push the boundary past 8 pages. The phase-75 report
    # calls on this branch to prove the rule-13 "gate must fail on a
    # broken input" standing requirement after the heading change.
    pages = [_page([(LEFT, 300, "body text line")], n) for n in range(1, 10)]
    pages.append(_page([(LEFT, TOP, "last body line"),
                        (LEFT, TOP + 14, "Impact Statement")],
                       10, fill=False))
    xml = "<doc>" + "".join(pages) + "</doc>"
    assert _measure(xml) > 8.0


def test_body_overflow_with_impact_statement_fails_through_main(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    pages = [_page([(LEFT, 300, "body text line")], n) for n in range(1, 10)]
    pages.append(_page([(LEFT, TOP, "last body line"),
                        (LEFT, TOP + 14, "Impact Statement")],
                       10, fill=False))
    xml = "<doc>" + "".join(pages) + "</doc>"
    pdf = tmp_path / "overflow.pdf"
    pdf.write_bytes(b"%PDF-1.5\n")
    monkeypatch.setattr(gate, "run_pdftotext", lambda _p: xml)
    assert gate.main([str(pdf)]) == 1


def test_missing_both_end_headings_fails_closed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # No Impact Statement AND no References in the PDF: the gate refuses to
    # guess the main body's length.
    xml = _doc(10, refs_page=None)
    pdf = tmp_path / "noend.pdf"
    pdf.write_bytes(b"%PDF-1.5\n")
    monkeypatch.setattr(gate, "run_pdftotext", lambda _p: xml)
    assert gate.main([str(pdf)]) == 1


def test_references_only_still_works_for_older_pdfs() -> None:
    # Backward compatibility: a PDF with no Impact Statement and a
    # References heading still measures correctly.
    xml = _doc(12, refs_page=9)
    result = gate.measure(gate.parse_bbox(xml))
    assert result.heading_text == "References"
    assert result.main_pages == pytest.approx(8.0)


def test_section_starts_lists_impact_statement_before_references() -> None:
    xml = _doc(12, refs_page=10, extra=[
        (1, LEFT, 100, "1. Introduction"),
        (3, RIGHT, 100, "2. Model"),
        (9, LEFT, TOP, "Impact Statement"),
        (11, LEFT, 100, "A. Proofs"),
    ])
    names = [name for name, _ in gate.section_starts(gate.parse_bbox(xml))]
    assert names == ["1. Introduction", "2. Model", "Impact Statement",
                     "References", "A. Proofs"]
