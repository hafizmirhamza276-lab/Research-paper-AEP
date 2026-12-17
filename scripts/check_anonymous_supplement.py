#!/usr/bin/env python3
"""Fail if an identifier reaches the ICML anonymous supplementary zip.

What this gate is
-----------------
The PDF anonymity gate (``scripts/check_icml_anonymity.py``) derives its
forbidden set from the non-anonymous author macros in
``paper-icml/main.tex`` and refuses to pass when any of them reach the
anonymous PDF. This gate does the same job for the supplementary zip:

* it REUSES the PDF gate's identifier derivation (``Identifier`` /
  ``identifiers_from_source``), so the two checks cannot disagree about
  what is identifying;
* it ADDS the host name (``A300704``), the user name (``demo_account``),
  the user's home directory (``/home/demo_account``), and the string
  ``github.com`` (any github.com URL is identifying under double-blind
  review -- even a reviewer-visible mirror would be, and this gate is
  the last line of defence before upload);
* and it scans **three surfaces** of the zip, not one:

  1. **Entry names** -- a file called ``khan.py`` or
     ``~hamza/Research-paper-AEP/...`` leaks via the directory listing.
  2. **Entry comments and extra fields** -- the zip format has a
     per-entry comment and per-entry extra-field block that pdftotext-
     style tools never look at.
  3. **Entry contents** -- text content via UTF-8 decode, raw bytes for
     binary. We do not try to decompress compressed payloads inside the
     zip beyond zipfile's own inflation; everything we ship is either
     plain text, plain JSON, or a PDF, and PDFs are scanned as bytes.

It also checks the archive-wide zip comment, which is a completely
separate field from entry comments.

Policy on exemptions
--------------------
A gate that silently allows a token is a gate with a backdoor. Every
token that is legitimate in some narrow context MUST be declared as a
named exemption with a reason. The PDF gate carries two such
exemptions (the USENIX ``Storage Technologies (FAST)`` venue phrase and
the cited ``Khan, S.`` / ``Khan, 2026`` forms); this gate inherits them.

**The supplementary zip does not ship any .bib file or paper source**,
so neither exemption is expected to fire. The list stays visible so that
a future change (e.g. shipping the bibliography) does not need a new
one-off patch.

Exit codes
----------
* 0 -- the zip is clean.
* 1 -- one or more identifiers were found. The script prints every hit
  with its file, surface and matched string before exiting.
* 2 -- the zip is missing, unreadable, or not derivable (nothing to
  look for). "I could not look" and "I looked and it was clean" must
  never render the same.

Usage
-----
    python scripts/check_anonymous_supplement.py PATH_TO_ZIP
    python scripts/check_anonymous_supplement.py --identity HOST=... ZIP
"""

from __future__ import annotations

import argparse
import re
import sys
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

REPO = Path(__file__).resolve().parent.parent

# Reuse the PDF gate's identifier types and derivation. This is the whole
# point of inheriting from it: the two gates cannot disagree about what is
# identifying because they read the same source.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_icml_anonymity import (  # noqa: E402
    Identifier,
    _as_identifier,
    identifiers_from_source,
    DEFAULT_SOURCE,
)


# -- 1. Extra identifiers (not in the PDF gate's set) --------------------------

#: Host name of the measurement machine. Not in the PDF (the PDF never
#: shows a hostname), but a leak of this string in the supplement would
#: point at the same machine as the raw archive's provenance JSON.
HOST = "A300704"

#: Unix user name on the measurement machine. Same rationale.
USER = "demo_account"

#: The author's home directory on the WSL side. Absolute paths from the
#: repository root also reach ``str(REPO)``; the home directory is a
#: looser match (anything under ``/home/demo_account/...``).
HOME = "/home/demo_account"

#: The author's Windows home directory, as pdftex writes WSL paths (``/c/...``
#: instead of ``C:\``).
WIN_HOME_WSL = "/c/Users/hamza.khan"
WIN_HOME_NATIVE = r"C:\Users\hamza.khan"

#: Any ``github.com`` URL is identifying under double-blind. (The author's
#: slug is already a needle via ``identifiers_from_source``; this catches
#: a slug we did not predict.)
GITHUB_HOST = "github.com"

#: The author's ORCID. The PDF gate catches it by regex over the public PDF;
#: here we name it as a literal so a future regression in the anonymiser is
#: not silent.
ORCID = "0009-0005-9380-2188"

#: The reserved archive DOI -- identifies this record on Zenodo. Same
#: rationale as ``ORCID``: named explicitly so a missing substitution fails
#: the gate directly rather than relying on a sibling check.
ZENODO_DOI = "10.5281/zenodo.22766567"


def extra_identifiers() -> list[Identifier]:
    """Identifiers beyond what ``identifiers_from_source`` returns."""
    return [
        Identifier.literal(HOST),
        Identifier.literal(USER),
        Identifier.literal(HOME),
        Identifier.literal(WIN_HOME_WSL),
        Identifier.literal(WIN_HOME_NATIVE),
        Identifier.literal(GITHUB_HOST),
        Identifier.literal(ORCID),
        Identifier.literal(ZENODO_DOI),
    ]


def derive_supplement_identifiers(
    source: Path = DEFAULT_SOURCE,
    extra: Iterable[str] = (),
) -> list[Identifier]:
    """The full set of forbidden identifiers for the supplement zip.

    Raises ``RuntimeError`` if the PDF gate's derivation does -- i.e. if the
    author macros cannot be read out of ``source``. A gate that found
    nothing to look for must never report clean.
    """
    needles: list[Identifier] = []
    needles += identifiers_from_source(source)
    needles += extra_identifiers()
    # str(REPO) is identifying by the same argument the PDF gate uses: the
    # full absolute path names a user's account.
    needles.append(Identifier.literal(str(REPO)))
    for literal in extra:
        needles.append(Identifier.literal(literal))
    # Dedupe by label, preserve order.
    seen: set[str] = set()
    out: list[Identifier] = []
    for n in needles:
        if n.label and n.label not in seen:
            seen.add(n.label)
            out.append(n)
    return out


# -- 2. Scanners over the zip --------------------------------------------------


@dataclass(frozen=True)
class Hit:
    """One identifier found somewhere in the zip."""

    surface: str         # "entry name" / "entry comment" / "zip comment" / ...
    entry: str           # the archive path, or "<zip>"
    identifier: str      # the identifier that fired
    matched: str         # the text that actually matched

    def format(self) -> str:
        return (f"{self.surface:>17}  {self.entry}:  identifier "
                f"{self.identifier!r} matched {self.matched!r}")


def _hits_in_text(text: str,
                  needles: Iterable[Identifier],
                  surface: str,
                  entry: str,
                  ) -> list[Hit]:
    out: list[Hit] = []
    for n in needles:
        for match in n.hits(text):
            out.append(Hit(surface, entry, n.label, match))
    return out


def _bytes_as_text(data: bytes) -> str:
    """Decode bytes for pattern search.

    Latin-1 maps every byte to one code point so string patterns run over the
    raw bytes without loss; this is what the PDF gate does on the raw PDF
    bytes, so a binary file (a shipped figure PDF, a cached pickle) gets the
    same treatment as a text file.
    """
    return data.decode("latin-1")


def scan_zip(zip_path: Path,
             needles: list[Identifier],
             ) -> list[Hit]:
    """Return every identifier hit across the three zip surfaces."""
    hits: list[Hit] = []
    with zipfile.ZipFile(zip_path, "r") as zf:
        # (a) archive-wide comment.
        if zf.comment:
            text = _bytes_as_text(zf.comment)
            hits += _hits_in_text(text, needles, "zip comment", "<zip>")

        for info in zf.infolist():
            # (b) entry name.
            hits += _hits_in_text(info.filename, needles,
                                  "entry name", info.filename)
            # (c) entry comment and extra field.
            if info.comment:
                text = _bytes_as_text(info.comment)
                hits += _hits_in_text(text, needles,
                                      "entry comment", info.filename)
            if info.extra:
                text = _bytes_as_text(info.extra)
                hits += _hits_in_text(text, needles,
                                      "entry extra", info.filename)
            # (d) entry contents. Latin-1 text scan over raw bytes; this
            # handles UTF-8 text, latin-1 text, and any binary blob the
            # same way.
            if not info.is_dir():
                data = zf.read(info.filename)
                text = _bytes_as_text(data)
                hits += _hits_in_text(text, needles,
                                      "entry content", info.filename)
    return hits


# -- 3. CLI --------------------------------------------------------------------


def _report(hits: list[Hit]) -> None:
    for h in hits:
        print(h.format())
    print()
    print(f"{len(hits)} identifier hit(s) in the supplement zip.")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("zip", type=Path, help="path to the supplement zip")
    parser.add_argument("--identity", action="append", default=[],
                        metavar="STRING",
                        help="extra identifier to forbid (repeatable). Rare: "
                             "the default set is derived from the PDF gate's "
                             "source and should normally not need extension.")
    parser.add_argument("--source", type=Path, default=DEFAULT_SOURCE,
                        help="override the LaTeX source the PDF gate reads "
                             "to derive identifiers")
    args = parser.parse_args(argv)

    if not args.zip.is_file():
        print(f"error: {args.zip} does not exist", file=sys.stderr)
        return 2
    try:
        needles = derive_supplement_identifiers(
            source=args.source, extra=args.identity,
        )
    except RuntimeError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    print(f"supplement: {args.zip}")
    print(f"identifiers derived from: {args.source}")
    print(f"total identifiers: {len(needles)}")

    hits = scan_zip(args.zip, needles)
    _report(hits)
    return 0 if not hits else 1


if __name__ == "__main__":
    raise SystemExit(main())
