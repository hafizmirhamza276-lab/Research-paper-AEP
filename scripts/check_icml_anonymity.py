#!/usr/bin/env python3
r"""Fail if the author's name, affiliation or repo owner reaches a PDF.

The ICML build's anonymous variant (``scripts/build_icml_paper.sh
--anonymous``) must name nobody. The icml2027 class in submission mode
already removes the typeset author block, but that is only one of several
places a name can reach the reader:

* the first-page byline (text layer),
* the PDF DocInfo dictionary (Author, Title, Subject, Keywords, Creator,
  Producer),
* ``/PTEX.FileName`` strings that pdfTeX writes into embedded figures
  (which carry the absolute build path and so, by search, the repository
  owner's account),
* ``CreationDate``/``ModDate`` whose ``+hh'mm'`` offset is a locality
  hint,
* trailer ``/ID`` strings that uniquely identify this build.

This script checks them by reading the PDF's RAW BYTES as well as the
extracted text layer.

WHERE THE IDENTIFIERS COME FROM (phase 67). The target strings are not
hard-coded in this file (that would reintroduce the leak the check exists
to prevent). They are DERIVED from the non-anonymous branch of
``paper-icml/main.tex`` -- the ``\authorname``, ``\authoraffiliation``,
``\authoremail`` and ``\artifacturl`` macros -- plus the ORCID and archive
DOI in the public PDF (when given), any ``--identity`` argument, and the
absolute path of the repository root. From those sources the gate forbids:

* the author's full name and each name token (case-sensitive words);
* the institution's full name, its acronym (``FAST-NUCES``) and the
  acronym's parts, and the place names after it (city, country);
* the author's e-mail address and its local part, and ANY e-mail address
  other than the class's own placeholder ``anon.email@domain.com``;
* the repository owner (GitHub handle) with ``-``/``_``/space/no separator
  variants, its first component on its own, and the repository slug with
  the same separator variants (so any URL pointing at the repo is caught).

What is deliberately NOT an identifier: the protocol's own name. Until
phase 66 the repository root's basename was a needle; the checkout is
called ``aep``, which is also the protocol's name, so the gate could never
pass on a paper about AEP. The author ruled (2026-12-16) that "AEP" is not
identifying. The absolute repository path stays a needle.

Two narrow exemptions, both tied to a cited work. ``FAST`` is also the
USENIX "Conference on File and Storage Technologies (FAST)", which the
bibliography cites twice, so ``FAST`` is forbidden everywhere EXCEPT
inside that exact venue phrase (``TOKEN_EXEMPTIONS``); ``FAST-NUCES``
and ``NUCES`` have no exemption. ``Khan`` is the author's surname, and
the ICML bibliography added in phase 76 cites a different person with
the same surname (``Sajjad Khan``, arXiv 2608.03836). The icml2027.bst
author-year style renders that cited author as ``Khan, S.`` in the
reference list and as ``Khan, 2026`` in body parentheticals; ``Khan``
is forbidden everywhere EXCEPT inside those two exact forms. The
paper's own author initialed (``Khan, H.``), the full ``Hamza Khan``,
or any other ``Khan`` outside those forms still fires.

The previous derivation read the public PDF's first-page byline. In ICML
submission mode the public build is typeset anonymously too ("Anonymous
Authors"), so that line carried no name and, in pdftotext order, was
"1. Introduction" -- which then became a forbidden string.

**Rule 13 evidence.** The scanning logic is split into
``find_identity_in_pdf_bytes`` (metadata scan) and
``find_identity_in_pdf_text`` (text-layer scan) so a unit test can feed
synthetic bytes containing an identifying string and assert the check
fires -- no pdflatex needed. The tests under
``tests/test_icml_anonymity.py`` do that, one per identifier family.

Usage
-----
    python scripts/check_icml_anonymity.py paper-icml/main-anon.pdf
    python scripts/check_icml_anonymity.py --identity 'Jane Doe' paper-icml/main-anon.pdf
    python scripts/check_icml_anonymity.py --public paper-icml/main.pdf paper-icml/main-anon.pdf
"""

from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable, Union

REPO = Path(__file__).resolve().parent.parent
DEFAULT_SOURCE = REPO / "paper-icml" / "main.tex"

#: DocInfo keys that must be present-but-empty in the anonymous PDF. A
#: value here is a name, a tool version, or a date, and all three are
#: identifying. Same set scripts/check_paper_numbers.py enforces for the
#: IEEE anonymous build.
_DOCINFO_KEYS = (b"Author", b"Title", b"Subject", b"Keywords",
                 b"Creator", b"Producer")

#: The source macros whose NON-anonymous value names the author.
_IDENTITY_MACROS = ("authorname", "authoraffiliation", "authoremail",
                    "artifacturl")

#: Values the anonymous branch gives those macros. Not identifiers.
_ANONYMOUS_VALUES = {"", "Anonymous Author",
                     "available via the submission system"}

#: The e-mail address icml2027.sty prints in submission mode.
CLASS_PLACEHOLDER_EMAIL = "anon.email@domain.com"

#: Generic words in an institution name; not identifying on their own.
_GENERIC_WORDS = {
    "the", "and", "for", "with", "from", "university", "department",
    "institute", "author", "authors", "national", "computer", "sciences",
    "science", "emerging", "school", "college", "faculty", "of",
}

#: Exact contexts in which an otherwise-forbidden token is legitimate.
#: Keyed by identifier label. Matched on whitespace-normalised text.
#:
#: ``Khan`` appears as the author's surname. Phase 76 adds a cited work by
#: ``Sajjad Khan`` (arXiv 2608.03836); icml2027.bst's author-year style
#: types the body citation as ``Khan, 2026`` and the reference-list entry
#: as ``Khan, S.``, so the plain tokens ``Sajjad Khan`` never appear in
#: the rendered PDF. The two exempt forms below match ONLY those citation
#: forms. ``Khan, H.`` (the paper's own author with the author-year style),
#: ``Hamza Khan``, or any other ``Khan`` without the comma-then-``S.`` or
#: comma-then-``2026`` punctuation is still caught.
TOKEN_EXEMPTIONS: dict[str, tuple[str, ...]] = {
    "FAST": (r"Storage\s+Technologies\s+\(FAST\)",),
    "Khan": (
        # Reference-list form: `Khan, S.` (initial "S" for Sajjad; "H" for
        # Hamza is NOT exempt and would still fire).
        r"Khan,\s*S\.",
        # Body citation form: `Khan, 2026` (cited work's year; the paper's
        # own byline never has a year beside the author name).
        r"Khan,\s*2026",
    ),
}

_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+")
_GITHUB_RE = re.compile(r"github\.com/([^/\s}]+)/([^/\s}]+)", re.IGNORECASE)


@dataclass(frozen=True)
class Identifier:
    """One forbidden thing: a label for the report and a pattern to search."""

    label: str
    pattern: re.Pattern[str]
    exemptions: tuple[re.Pattern[str], ...] = field(default=())

    @classmethod
    def literal(cls, text: str) -> "Identifier":
        """Exact string, as given (the pre-phase-67 behaviour)."""
        return cls(text, re.compile(re.escape(text)))

    @classmethod
    def word(cls, text: str) -> "Identifier":
        """Case-sensitive whole word; inner whitespace may wrap."""
        body = r"\s+".join(re.escape(part) for part in text.split())
        exempt = tuple(re.compile(p)
                       for p in TOKEN_EXEMPTIONS.get(text, ()))
        return cls(text, re.compile(r"(?<![\w-])" + body + r"(?![\w-])"),
                   exempt)

    @classmethod
    def handle(cls, text: str) -> "Identifier":
        """Case-insensitive; '-', '_', '.', space or nothing between parts."""
        parts = [p for p in re.split(r"[-_.\s]+", text) if p]
        body = r"[-_.\s]?".join(re.escape(p) for p in parts)
        return cls(text, re.compile(body, re.IGNORECASE))

    def hits(self, text: str) -> list[str]:
        """Matched strings not covered by an exemption."""
        spans = [m.span() for ex in self.exemptions
                 for m in ex.finditer(text)]
        out = []
        for m in self.pattern.finditer(text):
            if any(s <= m.start() and m.end() <= e for s, e in spans):
                continue
            out.append(m.group(0))
        return out


Needle = Union[str, Identifier]


def _as_identifier(needle: Needle) -> Identifier:
    return needle if isinstance(needle, Identifier) else Identifier.literal(needle)


def _normalise(text: str) -> str:
    """Soft hyphens out, every whitespace run (line wraps too) to one space."""
    return re.sub(r"\s+", " ", text.replace("\u00ad", ""))


def _pdftotext(path: Path, first_page_only: bool = False) -> str:
    """The PDF's text layer, in reading order. Raises if ``pdftotext`` is missing.

    ``-raw`` keeps content-stream order, so a two-column page comes out one
    column at a time and a name that wraps stays contiguous. The default
    mode interleaves the two columns line by line.

    Returning an empty string on a missing tool would turn a failing
    check into a passing one ('I could not look' and 'I looked and it is
    clean' must never render the same).
    """
    if not shutil.which("pdftotext"):
        raise RuntimeError(
            "pdftotext not found; it ships with poppler-utils. The check "
            "refuses to pass without reading the text layer.")
    cmd = ["pdftotext", "-raw"]
    if first_page_only:
        cmd += ["-f", "1", "-l", "1"]
    cmd += [str(path), "-"]
    done = subprocess.run(cmd, capture_output=True, text=True,
                          encoding="utf-8", errors="replace")
    if done.returncode != 0:
        raise RuntimeError(f"pdftotext failed on {path}: {done.stderr}")
    return done.stdout


def _brace_group(text: str, start: int) -> tuple[str, int]:
    """The contents of the {...} group opening at text[start]."""
    assert text[start] == "{"
    depth = 0
    for i in range(start, len(text)):
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            depth -= 1
            if depth == 0:
                return text[start + 1:i], i + 1
    raise ValueError("unbalanced braces")


def _detex(value: str) -> str:
    value = re.sub(r"(?<!\\)%[^\n]*\n?", "", value)       # comments
    value = re.sub(r"\\url\{([^}]*)\}", r"\1", value)
    value = value.replace("\\ ", " ").replace("~", " ")
    return re.sub(r"\s+", " ", value).strip()


def source_identity(source: Path = DEFAULT_SOURCE) -> dict[str, list[str]]:
    """Every value the identity macros take in ``source``, anonymous ones dropped."""
    text = source.read_text(encoding="utf-8")
    found: dict[str, list[str]] = {name: [] for name in _IDENTITY_MACROS}
    for m in re.finditer(r"\\newcommand\{\\(" + "|".join(_IDENTITY_MACROS)
                         + r")\}\s*", text):
        try:
            raw, _ = _brace_group(text, m.end())
        except (AssertionError, ValueError):
            continue
        value = _detex(raw)
        if value not in _ANONYMOUS_VALUES:
            found[m.group(1)].append(value)
    return found


def identifiers_from_source(source: Path = DEFAULT_SOURCE) -> list[Identifier]:
    """Forbidden identifiers derived from the non-anonymous author macros.

    Raises ``RuntimeError`` if the name or the repository URL cannot be
    derived: a gate that found nothing to look for must not report clean.
    """
    ident = source_identity(source)
    if not ident["authorname"] or not ident["artifacturl"]:
        raise RuntimeError(
            f"could not derive the author name and repository URL from "
            f"{source}; refusing to pass with nothing to look for")
    out: list[Identifier] = []
    for name in ident["authorname"]:
        out.append(Identifier.word(name))
        out += [Identifier.word(tok) for tok in name.split()
                if len(tok) >= 3 and tok.lower() not in _GENERIC_WORDS]
    for affil in ident["authoraffiliation"]:
        head = affil.split("(")[0].split(",")[0].strip()
        if head:
            out.append(Identifier.word(head))
        for acronym in re.findall(r"\(([^)]+)\)", affil):
            out.append(Identifier.handle(acronym))
            out += [Identifier.word(p) for p in re.split(r"[-\s]+", acronym)
                    if len(p) >= 3]
        tail = affil.split(")", 1)[-1] if "(" in affil else ",".join(
            affil.split(",")[1:])
        out += [Identifier.word(p.strip()) for p in tail.split(",")
                if p.strip() and p.strip().lower() not in _GENERIC_WORDS]
    for email in ident["authoremail"]:
        out.append(Identifier.handle(email))
        out.append(Identifier.handle(email.split("@")[0]))
    for url in ident["artifacturl"]:
        for owner, slug in _GITHUB_RE.findall(url):
            out.append(Identifier.handle(owner))
            first = re.split(r"[-_.]", owner)[0]
            if first != owner and len(first) >= 5:
                out.append(Identifier.handle(first))
            out.append(Identifier.handle(slug))
    # De-duplicate by label, preserving order.
    seen: set[str] = set()
    unique = []
    for i in out:
        if i.label not in seen:
            seen.add(i.label)
            unique.append(i)
    return unique


def derive_identifiers(
    public_pdf: Path | None,
    extra: Iterable[str] = (),
    repo_root: Path = REPO,
    source: Path | None = DEFAULT_SOURCE,
) -> list[Needle]:
    """Identifying strings and patterns to search for, derived not written.

    Sources:
    * the non-anonymous author macros in ``source`` (``identifiers_from_source``),
    * any ORCID or archive (Zenodo) DOI in the public build's full text,
    * ``extra`` strings passed by the caller (e.g. ``--identity``),
    * the full absolute path to the repository root.

    NOT the repository root's basename: it is the protocol's name.
    """
    needles: list[Needle] = []
    if source is not None:
        needles += identifiers_from_source(source)
    if public_pdf and public_pdf.is_file():
        full = _pdftotext(public_pdf)
        needles += re.findall(r"\b\d{4}-\d{4}-\d{4}-\d{3}[0-9X]\b", full)
        # A cited reference's DOI is not identifying; the archive DOI
        # (10.5281/zenodo.N) is, because the record names its depositor.
        needles += re.findall(r"\b10\.5281/zenodo\.\d+\b", full)
    needles += list(extra)
    needles.append(str(repo_root))
    seen: set[str] = set()
    out: list[Needle] = []
    for needle in needles:
        key = needle.label if isinstance(needle, Identifier) else needle
        if key and key not in seen:
            seen.add(key)
            out.append(needle)
    return out


def find_identity_in_pdf_bytes(
    raw: bytes, needles: Iterable[Needle],
) -> list[str]:
    """Hits in the raw PDF bytes: DocInfo, metadata, ``/PTEX.FileName``.

    This half of the check is what a text-layer-only scanner would miss:
    pdfTeX records the build path into embedded figures as
    ``/PTEX.FileName``, and the DocInfo dictionary carries
    ``/Author``/``/Title``/... which live outside the compressed text
    stream.
    """
    hits: list[str] = []

    # DocInfo present-but-populated.
    # [^)]+ and not (.+?): pdfTeX writes empty keys adjacently, as
    # "/Author()/Title()/Subject()", so a dot-matching group starting
    # inside /Author() runs past its own ")" and closes on /Title()'s --
    # reporting every empty key as populated.
    for key in _DOCINFO_KEYS:
        if re.search(rb"/" + key + rb"\s*\(([^)]+)\)", raw):
            hits.append(f"DocInfo /{key.decode()} is populated")
    if re.search(rb"/(Creation|Mod)Date\s*\(", raw):
        hits.append("CreationDate/ModDate present (carries locality offset)")
    if b"/PTEX.FileName" in raw:
        hits.append("/PTEX.FileName in a figure (carries absolute path)")

    # Latin-1 maps every byte to one code point, so str patterns apply.
    text = raw.decode("latin-1")
    for needle in needles:
        ident = _as_identifier(needle)
        if ident.label and ident.hits(text):
            hits.append(f"identifying string {ident.label!r} in raw PDF bytes")
    return hits


def find_identity_in_pdf_text(
    text: str, needles: Iterable[Needle],
) -> list[str]:
    """Hits in the extracted text layer (what a reader sees)."""
    hits: list[str] = []
    flat = _normalise(text)
    for needle in needles:
        ident = _as_identifier(needle)
        if ident.label and ident.hits(flat):
            hits.append(f"identifying string {ident.label!r} in extracted text")
    for email in sorted(set(_EMAIL_RE.findall(flat))):
        if email.lower() != CLASS_PLACEHOLDER_EMAIL:
            hits.append(f"e-mail address {email!r} in extracted text")
    if "Anonymous" not in text:
        # The icml2027 class prints "Anonymous Authors" in submission
        # mode. Its absence from the first page is either an incorrect
        # class option or a truncated extraction; both are a problem.
        hits.append("the 'Anonymous' byline is missing from the text layer")
    if "AUTHORERR" in text:
        # icml2027.sty typesets AUTHORERR when the author block is
        # malformed (phase 66: an empty icmlauthorlist).
        hits.append("icml2027 AUTHORERR typeset in the text layer")
    return hits


def check_pdf(
    pdf: Path,
    public_pdf: Path | None = None,
    extra_identifiers: Iterable[str] = (),
    source: Path | None = DEFAULT_SOURCE,
) -> list[str]:
    """All problems found; empty list means the PDF is clean."""
    if not pdf.is_file():
        return [f"{pdf} does not exist"]
    needles = derive_identifiers(public_pdf, extra_identifiers, source=source)
    raw = pdf.read_bytes()
    text = _pdftotext(pdf)
    return (
        find_identity_in_pdf_bytes(raw, needles)
        + find_identity_in_pdf_text(text, needles)
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("pdf", type=Path,
                        help="the anonymous PDF to check")
    parser.add_argument("--public", type=Path, default=None,
                        help=("public (non-anonymous) PDF to derive the "
                              "ORCID and archive DOI from. Defaults to a "
                              "sibling main.pdf if present."))
    parser.add_argument("--source", type=Path, default=DEFAULT_SOURCE,
                        help=("main.tex whose non-anonymous author macros "
                              "name the identifiers (default: "
                              "paper-icml/main.tex)"))
    parser.add_argument("--identity", action="append", default=[],
                        help=("additional identifier to search for. May "
                              "be given multiple times. Nothing identifying "
                              "is hard-coded in this file; pass yours in."))
    args = parser.parse_args(argv)

    public = args.public
    if public is None:
        sibling = args.pdf.parent / "main.pdf"
        if sibling.is_file() and sibling.resolve() != args.pdf.resolve():
            public = sibling

    print(f"check_icml_anonymity.py :: {args.pdf}")
    print(f"  deriving identifiers from {args.source}")
    if public:
        print(f"  and the ORCID/archive DOI from {public}")
    for extra in args.identity:
        print(f"  also searching for {extra!r}")

    try:
        problems = check_pdf(args.pdf, public_pdf=public,
                             extra_identifiers=args.identity,
                             source=args.source)
    except RuntimeError as exc:
        print(f"  FAIL  {exc}")
        return 1

    if not problems:
        print("  PASS  anonymous PDF names nobody")
        return 0
    for p in problems:
        print(f"  FAIL  {p}")
    print(f"\nDO NOT SUBMIT: {len(problems)} anonymity problem(s).")
    return 1


if __name__ == "__main__":
    sys.exit(main())
