"""Companion tests for ``scripts/check_icml_link_borders.py`` (phase 85).

A gate that cannot fail is decoration (docs/26 S3). These tests prove the
link-border gate:

* parses the "broken" annotation shape pdfTeX emits when hyperref's
  defaults leak into the PDF (``/Border [0 0 1] /C [0 1 0]`` -- a 1-pt
  green rectangle) and reports it as a failure;
* accepts the "fixed" annotation shape ``/Border [0 0 0]`` (invisible
  rectangle), including when the annotation also carries a ``/C`` triple
  (hyperref emits one even with ``colorlinks=true`` + ``pdfborder=0 0 0``);
* reports an annotation that omits ``/Border`` entirely as a failure,
  because the hyperref compiled-in default is a 1-pt visible border;
* walks a ``/Type /ObjStm`` compressed object stream (the shape pdfTeX
  actually uses in paper-icml/main-anon.pdf) and extracts the embedded
  link annotation from it;
* refuses the post-fix ``paper-icml/main-anon.pdf`` only if the fix was
  undone (see the integration test; it is skipped when no PDF is present).

The synthetic-annotation tests build a minimal PDF-like byte buffer so
the parser can run without any pdflatex round-trip.
"""

from __future__ import annotations

import subprocess
import sys
import zlib
from pathlib import Path

import pytest


REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts"))

import check_icml_link_borders as gate  # noqa: E402


# -----------------------------------------------------------------------------
# Helpers to build minimal PDF-like fragments the parser can walk.
# -----------------------------------------------------------------------------
def _wrap_as_pdf_object(obj_bytes: bytes, num: int = 7, gen: int = 0) -> bytes:
    """Wrap a raw dict/array in a ``<n> <g> obj ... endobj`` envelope.

    The parser only needs the obj/endobj framing; no xref or trailer is
    required for ``_iter_raw_objects`` to see the body.
    """
    return b"%s %s obj\n%s\nendobj\n" % (
        str(num).encode(),
        str(gen).encode(),
        obj_bytes,
    )


def _as_objstm(subobjects: list[bytes]) -> bytes:
    """Build a ``/Type /ObjStm`` compressed object stream the parser can split.

    ``subobjects`` is a list of raw dict/array bytes (no obj framing). The
    returned bytes are an entire ``<n> <g> obj << ... /Filter /FlateDecode
    /Type /ObjStm /N <k> /First <f> /Length <l> >> stream <flate>
    endstream endobj`` block.
    """
    payload = b""
    offsets: list[int] = []
    for sub in subobjects:
        offsets.append(len(payload))
        # Separate adjacent sub-objects with a newline so the slicer
        # returns clean dicts.
        payload += sub + b"\n"
    header = b""
    for i, off in enumerate(offsets):
        # Object numbers are irrelevant for this test because the gate
        # scans sub-objects for /Subtype /Link; use 100 + i.
        header += b"%d %d " % (100 + i, off)
    header += b"\n"
    full = header + payload
    first = len(header)
    compressed = zlib.compress(full)
    dict_part = (
        b"<< /Type /ObjStm /Filter /FlateDecode "
        + b"/N %d /First %d /Length %d >>" % (len(subobjects), first, len(compressed))
    )
    body = dict_part + b"\nstream\n" + compressed + b"\nendstream"
    return _wrap_as_pdf_object(body, num=42)


# -----------------------------------------------------------------------------
# Pure-parse tests on synthetic annotation blobs.
# -----------------------------------------------------------------------------
def test_parses_broken_border_1_and_green_C() -> None:
    """Replicates the exact shape pdfTeX emits today, pre-fix."""
    blob = (
        b"<<\n"
        b"/Type /Annot\n"
        b"/Subtype /Link\n"
        b"/Border[0 0 1]/H/I/C[0 1 0]\n"
        b"/Rect [414.071 139.994 467.988 150.898]\n"
        b"/A << /S /GoTo /D (cite.fischer1985impossibility) >>\n"
        b">>"
    )
    annot = gate._parse_link_annot(blob)
    assert annot is not None
    assert annot.border_width == 1
    assert annot.colour == (0.0, 1.0, 0.0)
    assert annot.rect == (414.071, 139.994, 467.988, 150.898)
    reason = gate.annot_failure_reason(annot)
    assert reason is not None
    assert "width=1" in reason
    assert "green" in reason


def test_parses_fixed_border_0_as_pass() -> None:
    """Border [0 0 0] is the invisible target shape; must not fail."""
    blob = (
        b"<<\n"
        b"/Type /Annot /Subtype /Link\n"
        b"/Border [0 0 0] /H /I\n"
        b"/Rect [100 200 150 220]\n"
        b"/A << /S /GoTo /D (foo) >>\n"
        b">>"
    )
    annot = gate._parse_link_annot(blob)
    assert annot is not None
    assert annot.border_width == 0
    assert gate.annot_failure_reason(annot) is None


def test_parses_border_0_with_colorlinks_C_still_passes() -> None:
    """With colorlinks=true + pdfborder=0 0 0 hyperref still emits a /C.
    The box is zero-width, so the gate accepts it."""
    blob = (
        b"<< /Type /Annot /Subtype/Link"
        b" /Border[0 0 0]/H/I/C[0 0.08 0.45]"
        b" /Rect [100 200 150 220] >>"
    )
    annot = gate._parse_link_annot(blob)
    assert annot is not None
    assert annot.border_width == 0
    assert annot.colour == pytest.approx((0.0, 0.08, 0.45))
    assert gate.annot_failure_reason(annot) is None


def test_missing_border_is_treated_as_hyperref_default_box() -> None:
    """An annotation with no /Border at all gets hyperref's [0 0 1] default,
    which is a 1-pt box. The gate must flag that so a regression in which
    the fix is undone AND the pdfborder key is also stripped is caught."""
    blob = (
        b"<< /Type /Annot /Subtype /Link"
        b" /Rect [1 2 3 4]"
        b" /A << /S /URI /URI (https://example.org) >> >>"
    )
    annot = gate._parse_link_annot(blob)
    assert annot is not None
    assert annot.border_width is None
    reason = gate.annot_failure_reason(annot)
    assert reason is not None
    assert "hyperref default" in reason


def test_non_link_annot_is_ignored() -> None:
    """Widget / highlight / popup annotations are not our concern."""
    blob = b"<< /Type /Annot /Subtype /Widget /Border[0 0 1] /Rect [0 0 1 1] >>"
    assert gate._parse_link_annot(blob) is None


# -----------------------------------------------------------------------------
# End-to-end PDF-shaped buffer. Confirms the parser walks a compressed
# /Type /ObjStm the way pdfTeX actually packages annotations.
# -----------------------------------------------------------------------------
def test_extracts_link_from_compressed_objstm() -> None:
    broken = (
        b"<< /Type /Annot /Subtype /Link /Border[0 0 1]/C[0 1 0]"
        b" /Rect [10 10 20 20] >>"
    )
    fixed = (
        b"<< /Type /Annot /Subtype /Link /Border[0 0 0]"
        b" /Rect [30 30 40 40] >>"
    )
    pdf_bytes = b"%PDF-1.5\n" + _as_objstm([broken, fixed]) + b"%%EOF\n"
    total, failures = gate.check_pdf_bytes(pdf_bytes)
    assert total == 2
    assert len(failures) == 1
    assert "green" in failures[0]


def test_extracts_link_from_direct_object() -> None:
    """An annotation that lives as its own top-level object (uncompressed)
    is also found. Keeps the parser honest against future PDF variants."""
    blob = (
        b"<< /Type /Annot /Subtype /Link /Border[0 0 2]/C[1 0 0]"
        b" /Rect [5 5 15 15] >>"
    )
    pdf_bytes = b"%PDF-1.4\n" + _wrap_as_pdf_object(blob, num=9) + b"%%EOF\n"
    total, failures = gate.check_pdf_bytes(pdf_bytes)
    assert total == 1
    assert len(failures) == 1
    assert "width=2" in failures[0]
    assert "red" in failures[0]


def test_empty_pdf_has_zero_links_and_zero_failures() -> None:
    total, failures = gate.check_pdf_bytes(b"%PDF-1.5\n%%EOF\n")
    assert total == 0
    assert failures == []


# -----------------------------------------------------------------------------
# Integration against the committed anonymous PDF. This test only runs when
# the PDF exists; CI builds it before invoking pytest, but a developer with
# no TeX install can still run the pure-parse tests above.
# -----------------------------------------------------------------------------
ANON_PDF = REPO / "paper-icml" / "main-anon.pdf"


@pytest.mark.skipif(not ANON_PDF.is_file(), reason="paper-icml/main-anon.pdf not built")
def test_committed_anon_pdf_has_no_visible_link_borders() -> None:
    """Post-fix guarantee: main-anon.pdf's link annotations are invisible.

    This is the gate the build script also runs; running it here means a
    preamble change that re-breaks the guard is caught by pytest before
    the author runs the build script again.
    """
    proc = subprocess.run(
        [sys.executable, str(REPO / "scripts" / "check_icml_link_borders.py"),
         str(ANON_PDF)],
        capture_output=True, text=True,
    )
    assert proc.returncode == 0, (
        f"link border gate failed on {ANON_PDF}:\n"
        f"stdout: {proc.stdout}\nstderr: {proc.stderr}"
    )
