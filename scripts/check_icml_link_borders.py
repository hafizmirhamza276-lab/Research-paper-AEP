#!/usr/bin/env python3
"""Fail when a PDF's link annotations carry a visible border or coloured box.

Why this gate exists
--------------------
``paper-icml/icml2027.sty`` sets its hyperref options -- ``pdfborder=0 0 0``,
``colorlinks=true``, and dark-blue link/cite/url colours -- inside an
``\\ifdefined\\hypersetup`` guard. In ``paper-icml/main.tex`` the style is
loaded on line 55 and ``\\usepackage{hyperref}`` is loaded on line 70, so
``\\hypersetup`` is undefined when the style runs and that block is skipped.
The resulting PDF therefore ships with hyperref's compiled-in default
``/Border [0 0 1]`` -- a 1 pt rectangle around every cite and cross-reference
-- plus the hyperref link-type ``/C`` colours (green for ``citecolor``, red
for ``linkcolor``, cyan for ``urlcolor``). The boxes do not print on paper,
but they are visible in every common PDF viewer and a reviewer sees them.

The fix lives in ``paper-icml/main.tex`` (a second ``\\hypersetup`` call
right after ``\\usepackage{hyperref}`` that reproduces the style's intent).
This gate is the companion check: it parses the built PDF's link annotations
and refuses when any one of them carries a visible border or coloured box,
so the regression cannot recur silently if someone re-orders the preamble.

What exactly counts as "visible"
--------------------------------
For each ``/Subtype /Link`` annotation:

* ``/Border`` is parsed as ``[ h v w ... ]`` where ``w`` is the border
  width in points. ``w > 0`` is a visible rectangle and fails the gate.
  If the annotation has NO ``/Border`` entry, hyperref's compiled-in
  default is ``[0 0 1]`` (a 1-point border): this is also a failure.
* ``/C`` is parsed as an RGB array ``[ r g b ]`` giving the border
  colour. Any non-zero component on a link whose border is also
  visible is reported with the colour (so the failure message says
  "green box" / "red box" / "cyan box" instead of the raw triple).
  ``/C`` on a link whose border is ``[0 0 0]`` is ignored: hyperref
  emits a ``/C`` even with ``colorlinks=true`` and ``pdfborder=0 0 0``,
  but the box it describes is zero-width and invisible.

Discovery
---------
Link annotations live in the per-page ``/Annots`` arrays, but in
pdfTeX-generated PDFs they are almost always packed into compressed
``/Type /ObjStm`` object streams (PDF 1.5+). This parser reads the file
end-to-end, finds every ``<n> <g> obj ... endobj`` block, decompresses the
stream data with ``zlib`` when the dict says ``/Filter /FlateDecode``, and:

* on an ``/ObjStm``, walks the ``/N`` leading ``(objnum, offset)`` pairs
  and re-slices the decompressed payload into the embedded sub-objects;
* on any other object, scans the dict (or decompressed stream) directly.

Any dict containing ``/Subtype /Link`` (or ``/Subtype/Link``) is treated as
a link annotation. The parser deliberately does NOT follow indirect
references out of the annotation dict: everything relevant (``/Border``,
``/C``, ``/Rect``) is inlined by pdfTeX.

Rule 13 evidence (docs/26 S3): a gate that cannot fail is decoration. The
companion test (``tests/test_check_icml_link_borders.py``) feeds the parser
synthetic byte sequences that mimic the broken-shape annotation
(``Border[0 0 1]/C[0 1 0]``), the fixed-shape annotation
(``Border[0 0 0]``), and an annotation with ``Border[0 0 0]/C[0 0 1]``
(the ``colorlinks=true`` + ``pdfborder=0 0 0`` emission) and asserts the
fail / pass / pass trio. A pdftex round-trip integration test lives
alongside: it runs on the staged ``paper-icml/main-anon.pdf`` so a future
preamble edit that re-breaks the guard is caught by pytest before it
reaches the build gate.

Usage
-----
    python scripts/check_icml_link_borders.py paper-icml/main-anon.pdf
    python scripts/check_icml_link_borders.py paper-icml/main.pdf
    python scripts/check_icml_link_borders.py --quiet paper-icml/main-anon.pdf

Exit code
---------
0 when every link annotation has an invisible border (``w == 0``). 1 when
one or more link annotations have a visible border or coloured box; the
stderr/stdout lists the first failing annotations with their ``/Rect``
coordinates and the colour name (when ``/C`` is set).
"""

from __future__ import annotations

import argparse
import re
import sys
import zlib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable


# -----------------------------------------------------------------------------
# A single link annotation, flattened from whatever object stream held it.
# -----------------------------------------------------------------------------
@dataclass(frozen=True)
class LinkAnnot:
    """A ``/Subtype /Link`` annotation extracted from the PDF.

    ``border_width`` is the third element of ``/Border`` (the rectangle's
    thickness in points). ``None`` means the annotation had no ``/Border``
    entry at all -- in which case the hyperref default of 1 pt applies
    and we treat it as a visible border for gate purposes.
    ``colour`` is the ``/C`` RGB triple, or ``None`` when the annotation
    had no ``/C`` entry (the PDF default is a black border when ``/C`` is
    absent -- still visible when ``border_width > 0``).
    ``rect`` is the annotation's bounding box for the human-readable
    report, so a failure names where on the page the offending box sits.
    """

    border_width: float | None
    colour: tuple[float, float, float] | None
    rect: tuple[float, float, float, float] | None
    raw: bytes = field(repr=False)


# ---------------------------------------------------------------------------
# Low-level PDF object extraction. We intentionally handle only what the
# pdfTeX-produced PDFs for this paper actually contain: compressed object
# streams with FlateDecode, direct dicts, and inline /Border /C /Rect arrays.
# ---------------------------------------------------------------------------

_HEADER_RE = re.compile(rb"(\d+)\s+(\d+)\s+obj\b")
_STREAM_RE = re.compile(rb"stream\r?\n")


def _iter_raw_objects(data: bytes) -> Iterable[tuple[int, int, bytes]]:
    """Yield ``(objnum, gen, body)`` for every ``obj ... endobj`` block.

    ``body`` is the raw bytes between ``obj`` and ``endobj``, including
    any ``stream ... endstream`` payload; callers decide whether and how
    to decompress it.
    """
    for match in _HEADER_RE.finditer(data):
        start = match.end()
        end = data.find(b"endobj", start)
        if end < 0:
            continue
        yield int(match.group(1)), int(match.group(2)), data[start:end]


def _split_stream(body: bytes) -> tuple[bytes, bytes | None]:
    """Split a raw obj body into ``(dict_part, stream_bytes_or_None)``.

    Returns ``(body, None)`` if there is no ``stream`` keyword. Trims the
    trailing ``endstream`` and any PDF-spec-compliant newlines around it
    off the returned stream bytes so ``zlib.decompress`` sees a clean
    deflate payload.
    """
    m = _STREAM_RE.search(body)
    if not m:
        return body, None
    dict_part = body[: m.start()]
    stream_part = body[m.end() :]
    estart = stream_part.rfind(b"endstream")
    if estart < 0:
        return dict_part, stream_part
    payload = stream_part[:estart]
    # PDF 1.7 7.3.8.1: a stream's data is terminated by a single EOL
    # immediately before "endstream". Strip at most one trailing CRLF/LF/CR
    # so compressed streams round-trip cleanly through zlib.
    if payload.endswith(b"\r\n"):
        payload = payload[:-2]
    elif payload.endswith(b"\n") or payload.endswith(b"\r"):
        payload = payload[:-1]
    return dict_part, payload


def _inflate(dict_part: bytes, stream_data: bytes) -> bytes | None:
    """Return the inflated stream if the dict says ``/Filter /FlateDecode``;
    otherwise ``None`` so the caller can fall back to the raw dict bytes."""
    if b"/FlateDecode" not in dict_part:
        return None
    try:
        return zlib.decompress(stream_data)
    except zlib.error:
        return None


def _extract_subobjects(dict_part: bytes, inflated: bytes) -> list[bytes]:
    """Split a decompressed ``/Type /ObjStm`` into its embedded sub-objects.

    PDF 1.7 7.5.7: an object stream starts with ``N`` pairs of integers
    ``(objnum, offset)`` where ``offset`` is relative to ``/First``. We
    re-slice the payload at those offsets and return each sub-object's
    raw bytes.
    """
    m_n = re.search(rb"/N\s+(\d+)", dict_part)
    m_first = re.search(rb"/First\s+(\d+)", dict_part)
    if not (m_n and m_first):
        return []
    n_count = int(m_n.group(1))
    first = int(m_first.group(1))
    header = inflated[:first]
    tokens = header.split()
    if len(tokens) < 2 * n_count:
        return []
    offsets = [int(tokens[2 * i + 1]) for i in range(n_count)]
    out: list[bytes] = []
    for i, off in enumerate(offsets):
        start = first + off
        end = first + offsets[i + 1] if i + 1 < n_count else len(inflated)
        out.append(inflated[start:end])
    return out


# ---------------------------------------------------------------------------
# Field parsing on a single annotation dict (text-level; no indirect refs).
# ---------------------------------------------------------------------------

# /Subtype /Link with any amount of whitespace, OR /Subtype/Link with none.
_LINK_RE = re.compile(rb"/Subtype\s*/Link\b")
# /Border [ h v w ] with optional whitespace variants and an optional dash
# array. We keep the array text and let a second regex parse the numbers.
_BORDER_RE = re.compile(rb"/Border\s*\[\s*([^\]]+?)\s*\]")
_C_RE = re.compile(rb"/C\s*\[\s*([^\]]+?)\s*\]")
_RECT_RE = re.compile(rb"/Rect\s*\[\s*([^\]]+?)\s*\]")

# Numbers inside the arrays. PDF spec allows signed real numbers with a
# decimal point; we allow optional sign and both "." and "" integer forms.
_NUM_RE = re.compile(rb"-?\d+(?:\.\d+)?|-?\.\d+")


def _parse_num_array(bs: bytes) -> list[float]:
    return [float(m.group(0)) for m in _NUM_RE.finditer(bs)]


def _parse_link_annot(blob: bytes) -> LinkAnnot | None:
    """Return a LinkAnnot if ``blob`` contains a ``/Subtype /Link`` dict.

    Only the first ``/Subtype /Link`` within ``blob`` is parsed; the
    caller is responsible for passing one annotation per blob (object
    streams are already split into sub-objects at this point).
    """
    if not _LINK_RE.search(blob):
        return None
    width: float | None = None
    b = _BORDER_RE.search(blob)
    if b:
        nums = _parse_num_array(b.group(1))
        # Third number is width; a dash array may follow and is irrelevant.
        if len(nums) >= 3:
            width = nums[2]
    colour: tuple[float, float, float] | None = None
    c = _C_RE.search(blob)
    if c:
        nums = _parse_num_array(c.group(1))
        if len(nums) >= 3:
            colour = (nums[0], nums[1], nums[2])
    rect: tuple[float, float, float, float] | None = None
    r = _RECT_RE.search(blob)
    if r:
        nums = _parse_num_array(r.group(1))
        if len(nums) >= 4:
            rect = (nums[0], nums[1], nums[2], nums[3])
    return LinkAnnot(border_width=width, colour=colour, rect=rect, raw=blob)


# ---------------------------------------------------------------------------
# Top-level API: given PDF bytes, return every link annotation.
# ---------------------------------------------------------------------------
def extract_link_annotations(data: bytes) -> list[LinkAnnot]:
    """Return every ``/Subtype /Link`` annotation present in ``data``.

    Direct dicts, uncompressed streams, and compressed ``/ObjStm`` streams
    are all walked. Duplicate blobs (the same annotation reachable from
    two different pages' /Annots arrays) are preserved: we want the count
    pdfTeX actually emitted, not a deduplicated set.
    """
    out: list[LinkAnnot] = []
    for _num, _gen, body in _iter_raw_objects(data):
        dict_part, stream_bytes = _split_stream(body)
        if stream_bytes is None:
            # Direct dict/array object.
            annot = _parse_link_annot(dict_part)
            if annot is not None:
                out.append(annot)
            continue
        inflated = _inflate(dict_part, stream_bytes)
        if inflated is None:
            # Non-flate or undecodable stream: fall back to scanning the
            # dict header for a link (unlikely but harmless).
            annot = _parse_link_annot(dict_part)
            if annot is not None:
                out.append(annot)
            continue
        if b"/Type /ObjStm" in dict_part or b"/Type/ObjStm" in dict_part:
            for sub in _extract_subobjects(dict_part, inflated):
                annot = _parse_link_annot(sub)
                if annot is not None:
                    out.append(annot)
        else:
            # Content streams etc.: a Link dict may show up as a
            # free-standing dict literal here (rare). Scan the whole
            # inflated payload for every /Subtype/Link occurrence.
            for match in _LINK_RE.finditer(inflated):
                end = inflated.find(b">>", match.end())
                start = inflated.rfind(b"<<", 0, match.start())
                if start < 0 or end < 0:
                    continue
                annot = _parse_link_annot(inflated[start : end + 2])
                if annot is not None:
                    out.append(annot)
    return out


# ---------------------------------------------------------------------------
# Deciding whether a single annotation is "visible".
# ---------------------------------------------------------------------------
_COLOUR_NAMES = {
    (0.0, 1.0, 0.0): "green",
    (1.0, 0.0, 0.0): "red",
    (0.0, 1.0, 1.0): "cyan",
    (0.0, 0.0, 1.0): "blue",
    (1.0, 1.0, 0.0): "yellow",
    (1.0, 0.0, 1.0): "magenta",
    (0.0, 0.0, 0.0): "black",
}


def _colour_name(colour: tuple[float, float, float] | None) -> str:
    if colour is None:
        return "no /C"
    name = _COLOUR_NAMES.get(colour)
    if name is not None:
        return f"{name} {list(colour)}"
    return f"rgb {list(colour)}"


def annot_failure_reason(annot: LinkAnnot) -> str | None:
    """Return a human-readable failure string, or ``None`` if invisible.

    An annotation is a failure when either:
      (a) its ``/Border`` is missing (hyperref default [0 0 1] -> 1 pt), or
      (b) its ``/Border`` width is > 0.

    An annotation whose border width is 0 but which has a non-zero
    ``/C`` colour is NOT a failure: the box it would draw is zero-width.
    """
    if annot.border_width is None:
        return (
            f"link has no /Border (hyperref default is [0 0 1] -> 1pt box); "
            f"colour={_colour_name(annot.colour)} rect={annot.rect}"
        )
    if annot.border_width > 0:
        return (
            f"link has /Border width={annot.border_width:g} (visible box); "
            f"colour={_colour_name(annot.colour)} rect={annot.rect}"
        )
    return None


def check_pdf_bytes(data: bytes) -> tuple[int, list[str]]:
    """Return ``(total_links, failures)``.

    ``total_links`` is the number of ``/Subtype /Link`` annotations found.
    ``failures`` is one human-readable string per visible-border annotation.
    """
    annots = extract_link_annotations(data)
    failures: list[str] = []
    for a in annots:
        reason = annot_failure_reason(a)
        if reason is not None:
            failures.append(reason)
    return len(annots), failures


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Fail when a built ICML PDF carries hyperref's default coloured "
            "link boxes. Companion to the paper-icml/main.tex hypersetup fix."
        )
    )
    parser.add_argument("pdf", type=Path, help="path to the PDF to check")
    parser.add_argument(
        "--quiet",
        action="store_true",
        help="suppress the PASS summary line; only print failures",
    )
    parser.add_argument(
        "--max-report",
        type=int,
        default=5,
        help=(
            "maximum number of per-annotation failures to print verbatim "
            "(the total count is always reported). Default: 5."
        ),
    )
    args = parser.parse_args(argv)
    if not args.pdf.is_file():
        print(f"not a file: {args.pdf}", file=sys.stderr)
        return 2
    data = args.pdf.read_bytes()
    total, failures = check_pdf_bytes(data)
    if not failures:
        if not args.quiet:
            print(
                f"  PASS  {total} link annotation(s); "
                f"none has a visible /Border or coloured box."
            )
        return 0
    print(
        f"  FAIL  {len(failures)} of {total} link annotation(s) "
        f"have a visible /Border or coloured box.",
        file=sys.stderr,
    )
    for line in failures[: args.max_report]:
        print(f"        {line}", file=sys.stderr)
    if len(failures) > args.max_report:
        print(
            f"        ... {len(failures) - args.max_report} more not shown",
            file=sys.stderr,
        )
    print(
        "        fix: paper-icml/main.tex must call \\hypersetup AFTER "
        "\\usepackage{hyperref} with pdfborder=0 0 0, colorlinks=true, "
        "and the dark-blue link/cite/url colours "
        "(see icml2027.sty lines 183-198).",
        file=sys.stderr,
    )
    return 1


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
