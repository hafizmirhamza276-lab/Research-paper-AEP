#!/usr/bin/env python3
r"""Produce the OpenReview submission-form metadata from paper-icml/.

What this script is for
-----------------------
At abstract-submission time (ICML 2027 abstract deadline 2027-01-14 23:59
AoE, per ``docs/41-icml-2027-paper-plan.md`` row D1) the author fills an
OpenReview form with the paper's title, abstract, keywords and (if the
form has one) a TL;DR. These fields must not drift from the submitted
PDF, so this script derives them from ``paper-icml/main.tex`` and the
``paper/generated/*.tex`` macro files that the manuscript itself uses.

It writes the result to ``.scratch/openreview-metadata.txt`` (under the
scratch directory, which ``.gitignore`` ignores) and -- critically --
cross-checks the plain-text abstract against the one typeset in the
anonymous PDF. If they differ after whitespace normalisation, the check
fails and the script exits non-zero.

Policy
------
* **Macros are expanded, LaTeX is stripped.** The OpenReview abstract
  field is plain text; a ``\emph{...}``, a ``\textsc{...}``, a
  ``\NegOnlyRuns`` or a ``~`` have no business in it.
* **Version A only.** The ``\ifagentstudy ... \fi`` block in the
  abstract is dropped here; Version B's agent-study sentence belongs in
  the Version B OpenReview record, which is produced the same way after
  the author toggles ``\agentstudyfalse -> \agentstudytrue``.
* **No new claims.** The TL;DR is extracted from the abstract itself
  (first sentence, trimmed), never written de novo. The contribution
  type is listed WITH ALL OPTIONS and marked ``author decision`` --
  this script does not choose one.
* **No author-side constants in this file.** Title, keywords and
  abstract are READ from the paper; limits are declared with their
  source; nothing identifying is written.

Source for the character limit
------------------------------
Row D1 of ``docs/41-icml-2027-paper-plan.md`` and the ICML 2027 Call
for Papers (``https://icml.cc/Conferences/2027/CallForPapers``, read
2026-12-16) state the abstract-submission deadline but do NOT state a
per-field character limit for the OpenReview abstract. The historical
OpenReview default for the ``abstract`` field at ICML 2024-2026 venues
is 5000 characters (visible on the live venue form, which the author
must re-verify at upload time). This script treats 5000 as the
assumed limit and reports the abstract's character count against it;
if the live form shows a different number, change
``ABSTRACT_CHAR_LIMIT`` below and re-run.

OpenReview also commonly has a ``TL;DR`` field with a 250-character
limit (same venue-form evidence; author re-verifies).

Exit codes
----------
* ``0`` -- metadata was written AND the PDF-abstract equality check
  passed (or the check was disabled with ``--no-check``).
* ``1`` -- the PDF abstract disagrees with the plain-text abstract
  (after whitespace normalisation), OR one of the hard limits is
  exceeded.
* ``2`` -- the inputs cannot be read / parsed; nothing was written.
  "I could not look" and "I looked and it was clean" must never render
  the same.

Usage
-----
::

    uv run --frozen python scripts/make_openreview_metadata.py
    # ... writes .scratch/openreview-metadata.txt, prints a summary.

    uv run --frozen python scripts/make_openreview_metadata.py \
        --pdf paper-icml/main-anon.pdf \
        --main-tex paper-icml/main.tex \
        --out .scratch/openreview-metadata.txt

    uv run --frozen python scripts/make_openreview_metadata.py \
        --pdf <scratch-copy-with-different-abstract>
    # exits 1; raw diff printed.
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent

#: OpenReview default limit, per the file-level docstring. Author verifies
#: on the live form before submission.
ABSTRACT_CHAR_LIMIT = 5000

#: Same source. If the live form omits a TL;DR field, the author drops the
#: ``TL;DR`` line from the metadata file by hand; it is included here so
#: nothing has to be invented at submission time if the form asks.
TLDR_CHAR_LIMIT = 250

#: Contribution-Type options as stated in ``docs/41`` row C1 (source:
#: ICML 2027 Call for Papers and the ContributionTypes page, read
#: 2026-12-16). This script does NOT choose one -- the choice is an author
#: decision -- and it does NOT invent any option; a new option on the live
#: form means ``docs/41`` has drifted and should be re-synced first.
CONTRIBUTION_TYPE_OPTIONS: tuple[str, ...] = (
    "General",
    "Theory",
    "Application-driven",
    "Concept and Feasibility",
    "Negative Results",
    "Datasets, Evaluations and Benchmarks",
    "Position",
)

DEFAULT_MAIN_TEX = REPO / "paper-icml" / "main.tex"
DEFAULT_ANON_PDF = REPO / "paper-icml" / "main-anon.pdf"
DEFAULT_GENERATED_DIR = REPO / "paper" / "generated"
DEFAULT_OUT = REPO / ".scratch" / "openreview-metadata.txt"


# =============================================================================
# 1. LaTeX source parsing
# =============================================================================

#: ``\newcommand{\foo}{body}`` -- bodies that contain balanced braces one level
#: deep are accepted; the generated files use at most that depth (\, inside
#: thousand separators, etc.).
_NEWCOMMAND = re.compile(
    r"\\newcommand\{\\([A-Za-z]+)\}(?:\[(\d+)\])?\{"
    r"((?:[^{}]|\{[^{}]*\})*)\}"
)


def read_text(path: Path) -> str:
    """Return the file contents. Raises ``FileNotFoundError`` if missing."""
    return path.read_text(encoding="utf-8")


def parse_newcommands(sources: list[Path]) -> dict[str, str]:
    """Collect zero-argument ``\newcommand`` definitions from ``sources``.

    Later definitions in the list OVERRIDE earlier ones (as LaTeX does).
    Macros with arguments are skipped: the abstract uses none.
    """
    out: dict[str, str] = {}
    for src in sources:
        text = read_text(src)
        for m in _NEWCOMMAND.finditer(text):
            name, nargs, body = m.group(1), m.group(2), m.group(3)
            if nargs:
                continue
            out[name] = body
    return out


_TITLE = re.compile(r"\\icmltitle\{((?:[^{}]|\{[^{}]*\})*)\}", re.DOTALL)
_KEYWORDS = re.compile(r"\\icmlkeywords\{((?:[^{}]|\{[^{}]*\})*)\}", re.DOTALL)
_ABSTRACT = re.compile(
    r"\\begin\{abstract\}(.*?)\\end\{abstract\}", re.DOTALL
)
_AGENTSTUDY_BLOCK = re.compile(
    r"\\ifagentstudy.*?\\fi", re.DOTALL
)


def strip_line_comments(latex_text: str) -> str:
    r"""Remove LaTeX ``%`` line comments, preserving escaped ``\%``.

    Needed because the header comment block in ``paper-icml/main.tex``
    contains a literal ``\begin{abstract}...\end{abstract}`` inside a
    ``%`` comment (documenting the IEEE-to-ICML rename), and the
    non-greedy regex below would otherwise match that comment first.
    """
    out: list[str] = []
    for line in latex_text.splitlines(keepends=True):
        swapped = line.replace(r"\%", "\x00")
        idx = swapped.find("%")
        if idx >= 0:
            # Keep the trailing newline (if any) so line structure survives.
            tail = "\n" if swapped.endswith("\n") else ""
            swapped = swapped[:idx] + tail
        out.append(swapped.replace("\x00", r"\%"))
    return "".join(out)


def extract_title(main_tex_text: str) -> str:
    m = _TITLE.search(main_tex_text)
    if not m:
        raise RuntimeError(r"could not find \icmltitle{...} in main.tex")
    return m.group(1)


def extract_keywords(main_tex_text: str) -> str:
    m = _KEYWORDS.search(main_tex_text)
    if not m:
        raise RuntimeError(r"could not find \icmlkeywords{...} in main.tex")
    return m.group(1)


def extract_abstract_source(main_tex_text: str) -> str:
    r"""Return the raw LaTeX inside ``\begin{abstract} ... \end{abstract}``.

    The ``\ifagentstudy ... \fi`` block is dropped (Version A).
    """
    m = _ABSTRACT.search(main_tex_text)
    if not m:
        raise RuntimeError(r"could not find \begin{abstract} in main.tex")
    body = m.group(1)
    body = _AGENTSTUDY_BLOCK.sub("", body)
    return body


# =============================================================================
# 2. LaTeX -> plain text
# =============================================================================


def latex_to_plain(latex: str, macros: dict[str, str]) -> str:
    r"""Convert LaTeX markup to a plain-text string.

    Steps (in order):

    1. Drop line and block comments.
    2. Expand zero-argument ``\<name>`` macros from ``macros``, to a fixed
       point (bounded to 8 iterations to stop a pathological cycle; macros
       in ``paper/generated/*.tex`` do not reference other macros).
    3. Replace common text-mode markup commands (``\emph{X}``,
       ``\textsc{X}``, ``\textbf{X}``, ``\textit{X}``, ``\texttt{X}``) by
       their argument. Non-recursive: the abstract does not nest them.
    4. Replace TeX whitespace tokens (``~``, ``\,``, ``\ ``, ``\\``) by a
       single space.
    5. Replace ``--`` by ``-`` (en-dash as rendered to plain text; the
       OpenReview text field does not typeset a dash).
    6. Drop any remaining LaTeX commands of the form ``\<name>`` (they
       were not in ``macros`` and are not markup -- treat as invisible).
    7. Collapse whitespace runs to single spaces; strip.
    """
    # 1. Comments: ``%`` to end-of-line, except escaped ``\%``.
    lines: list[str] = []
    for line in latex.splitlines():
        # Keep an escaped ``\%`` by swapping, stripping, swapping back.
        swapped = line.replace(r"\%", "\x00")
        if "%" in swapped:
            swapped = swapped.split("%", 1)[0]
        swapped = swapped.replace("\x00", "%")
        lines.append(swapped)
    text = "\n".join(lines)

    # 2. Macro expansion, bounded.
    # The ``{}`` that ends a macro name goes with it. Left in, the form showed
    # "300{} executions", and the comparison below ignores punctuation.
    _MACRO = re.compile(r"\\([A-Za-z]+)(?![A-Za-z])(?:\{\})?")
    for _ in range(8):
        def repl(m: re.Match[str]) -> str:
            name = m.group(1)
            if name in macros:
                return macros[name]
            return m.group(0)

        new = _MACRO.sub(repl, text)
        if new == text:
            break
        text = new

    # 3. Markup commands.
    # ``\textsc{X}`` renders as small caps; ``pdftotext`` extracts small caps
    # as uppercase, so expand to ``X.upper()`` here or the comparison below
    # would always fail on the capability-lattice line.
    def _upper(m: re.Match[str]) -> str:
        return m.group(1).upper()
    text = re.sub(
        r"\\textsc\{((?:[^{}]|\{[^{}]*\})*)\}", _upper, text,
    )
    for cmd in ("emph", "textit", "textbf", "texttt",
                "textsf", "text", "mathrm", "mathit"):
        text = re.sub(
            rf"\\{cmd}\{{((?:[^{{}}]|\{{[^{{}}]*\}})*)\}}",
            r"\1",
            text,
        )

    # 4. TeX whitespace tokens.
    text = text.replace(r"\,", " ")
    text = text.replace(r"\ ", " ")
    text = text.replace(r"\\", " ")
    text = text.replace("~", " ")

    # 5. Simple punctuation.
    text = text.replace("--", "-")
    text = text.replace("``", '"').replace("''", '"')

    # 6. Drop remaining commands.
    text = re.sub(r"\\[A-Za-z]+\*?", "", text)

    # 7. Collapse whitespace.
    text = re.sub(r"\s+", " ", text).strip()
    return text


# =============================================================================
# 3. Extract the abstract from the PDF (rendered text)
# =============================================================================

_PDF_ABSTRACT_START = "Abstract"
#: Where the rendered abstract ends. In the ICML two-column layout the next
#: block the reader sees is either the affiliation (anonymous build:
#: "Anonymous Institution,..." / non-anonymous: the real affiliation) or the
#: "Preliminary work. Under review ..." footer, whichever ``pdftotext -raw``
#: places first in reading order. "1. Introduction" is always after both.
_PDF_ABSTRACT_STOP = (
    "Anonymous Institution",
    "Preliminary work",
    "1. Introduction",
)
#: Phase 100. An abstract longer than the left column goes on at the top of the
#: right one, and ``-raw`` puts the first column's footnote between the two parts.
#: Only the class's own fixed text is cut; the comparison stays strict, so
#: cutting too much or too little fails it.
_PDF_FOOTNOTE = re.compile(
    r"\n\d+\s*\nAnonymous Institution,.*?Do not distribute\.(?=\n)", re.S)


def pdf_abstract(pdf: Path) -> str:
    """Return the abstract as typeset in ``pdf`` (whitespace-collapsed)."""
    result = subprocess.run(
        ["pdftotext", "-raw", str(pdf), "-"],
        capture_output=True, text=True, check=False,
    )
    if result.returncode != 0:
        raise RuntimeError(
            f"pdftotext {pdf} failed with exit {result.returncode}: "
            f"{result.stderr.strip()}"
        )
    text = result.stdout
    idx = text.find(_PDF_ABSTRACT_START + "\n")
    if idx < 0:
        raise RuntimeError(
            f"could not find 'Abstract' heading in {pdf}"
        )
    rest = text[idx + len(_PDF_ABSTRACT_START) + 1:]
    heading = rest.find("\n1. Introduction")
    if heading >= 0:
        rest = _PDF_FOOTNOTE.sub("", rest[:heading], count=1) + rest[heading:]
    stops = [rest.find(s) for s in _PDF_ABSTRACT_STOP if rest.find(s) >= 0]
    if not stops:
        raise RuntimeError(
            f"could not find abstract-end marker in {pdf}; "
            f"tried {_PDF_ABSTRACT_STOP}"
        )
    abstract = rest[:min(stops)]
    # Join soft-hyphen line wraps that ``pdftotext -raw`` leaves behind at
    # column breaks: e.g. ``idem-\npotency`` is one source word broken by
    # the layout engine, not a real hyphenation. Real hyphens inside words
    # (``fail-closed``) are kept because they never carry a trailing
    # newline in ``-raw`` output. Done BEFORE the whitespace collapse so
    # the newline is still there to disambiguate.
    abstract = re.sub(r"(\w)-\n(\w)", r"\1\2", abstract)
    # Strip the trailing affiliation footnote marker. icml2027.sty renders
    # ``\printAffiliationsAndNotice{}`` as a superscript "1" that appears
    # both at the end of the author byline and (because the footnote text
    # begins with that same "1") just before the Anonymous Institution
    # line. In ``-raw`` reading order it lands at the end of the abstract
    # block as a lone digit after whitespace. Dropping it keeps the
    # content comparison honest (the marker is not abstract content).
    abstract = re.sub(r"\s+\d+\s*$", "", abstract.strip())
    return re.sub(r"\s+", " ", abstract).strip()


# =============================================================================
# 4. Normalisation and comparison
# =============================================================================


def normalise(text: str) -> str:
    """Whitespace-only normalisation (for display and TL;DR).

    * Collapse any whitespace run to a single space.
    * Normalise typographic quotes and en/em dashes to ASCII equivalents.
    * Non-breaking space -> plain space.
    """
    text = text.replace("\u201c", '"').replace("\u201d", '"')
    text = text.replace("\u2018", "'").replace("\u2019", "'")
    text = text.replace("\u2013", "-").replace("\u2014", "-")
    text = text.replace("\u00a0", " ")
    text = re.sub(r"\s+", " ", text).strip()
    return text


def comparison_form(text: str) -> str:
    """The strict form used for PDF-vs-metadata equality.

    Reduces to **uppercase alphanumerics only**. Handles three sources of
    cosmetic difference that are not content changes:

    * line-wrap hyphenation introduced by ``pdftotext`` (``machine-\\nchecked``
      becomes ``machinechecked``, which equals the source's
      ``machine-checked`` under this reduction);
    * small-caps rendering (``\\textsc{authoritative}`` becomes
      ``AUTHORITATIVE`` which is what ``pdftotext`` extracts; both reduce
      to the same letters);
    * whitespace and punctuation drift at column breaks (``POSITIVE-ONLY``
      sometimes extracts as ``POSITIVE - ONLY`` or ``POSITIVEONLY``).

    What it does NOT absorb: a missing or added word, a substituted word,
    a changed number, or any letter-level edit. A reviewer who reads the
    OpenReview field and the PDF side-by-side will see the SAME content;
    the only differences this form permits are typographic.
    """
    text = normalise(text).upper()
    return re.sub(r"[^A-Z0-9]", "", text)


def first_sentence(text: str) -> str:
    """The abstract's first sentence, for the TL;DR seed.

    Not a general-purpose sentence splitter; sufficient for the AEP
    abstract. If the first ``.`` is inside a known abbreviation
    (``S0-S5.``) it keeps going.
    """
    match = re.search(r"([^.]+(?:\.[^A-Z ][^.]*)*\.)\s", text + " ")
    if not match:
        return text
    return match.group(1).strip()


# =============================================================================
# 5. CLI
# =============================================================================


@dataclass
class Metadata:
    title: str
    abstract: str
    keywords: str
    tldr: str
    abstract_char_count: int
    abstract_word_count: int
    tldr_char_count: int


def build_metadata(
    main_tex: Path,
    generated_dir: Path,
) -> Metadata:
    main_text = strip_line_comments(read_text(main_tex))
    title_latex = extract_title(main_text)
    keywords_latex = extract_keywords(main_text)
    abstract_latex = extract_abstract_source(main_text)

    generated = sorted(generated_dir.glob("*.tex"))
    if not generated:
        raise RuntimeError(
            f"no \\newcommand sources found under {generated_dir}"
        )
    macros = parse_newcommands(generated)

    title = latex_to_plain(title_latex, macros)
    keywords = latex_to_plain(keywords_latex, macros)
    abstract = latex_to_plain(abstract_latex, macros)
    tldr = first_sentence(abstract)
    return Metadata(
        title=title,
        abstract=abstract,
        keywords=keywords,
        tldr=tldr,
        abstract_char_count=len(abstract),
        abstract_word_count=len(abstract.split()),
        tldr_char_count=len(tldr),
    )


def format_output(md: Metadata, pdf: Path) -> str:
    """Produce the human-readable output written to ``--out``."""
    lines: list[str] = []
    lines.append("# OpenReview submission metadata, derived from paper-icml/.")
    lines.append(f"# Source: {DEFAULT_MAIN_TEX.relative_to(REPO)} + "
                 f"{DEFAULT_GENERATED_DIR.relative_to(REPO)}/*.tex")
    lines.append(f"# PDF checked against: {pdf.relative_to(REPO) if pdf.is_relative_to(REPO) else pdf}")
    lines.append("")
    lines.append("## Title")
    lines.append(md.title)
    lines.append("")
    lines.append("## Keywords")
    lines.append(md.keywords)
    lines.append("")
    lines.append(f"## Abstract  ({md.abstract_word_count} words, "
                 f"{md.abstract_char_count} characters; "
                 f"limit {ABSTRACT_CHAR_LIMIT} characters)")
    lines.append(md.abstract)
    lines.append("")
    lines.append(f"## TL;DR  ({md.tldr_char_count} characters; "
                 f"limit {TLDR_CHAR_LIMIT} characters)")
    lines.append("# Author drops this section if the live form has no TL;DR "
                 "field (docs/41 does not require one).")
    lines.append(md.tldr)
    lines.append("")
    lines.append("## Contribution Type  (author decision -- this script "
                 "does NOT choose one)")
    lines.append("# Options come from docs/41 row C1 "
                 "(ICML 2027 CFP + ContributionTypes page, read 2026-12-16).")
    for option in CONTRIBUTION_TYPE_OPTIONS:
        lines.append(f"  [ ] {option}")
    lines.append("")
    lines.append("## Reminders (author actions, with dates from docs/41)")
    lines.append("# OpenReview account:    by 2026-12-31 AoE (row OR).")
    lines.append("# Abstract submission:   by 2027-01-14 23:59 AoE (row D1).")
    lines.append("# Full paper submission: by 2027-01-22 23:59 AoE (row D2).")
    lines.append("# Papercheck + 5-letter code: before submission (row F6).")
    lines.append("# Fee payment:           by 2027-01-28 AoE (row FE).")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--main-tex", type=Path, default=DEFAULT_MAIN_TEX,
        help="paper-icml/main.tex (default: %(default)s)",
    )
    parser.add_argument(
        "--generated", type=Path, default=DEFAULT_GENERATED_DIR,
        help="directory of paper/generated/*.tex macro sources "
             "(default: %(default)s)",
    )
    parser.add_argument(
        "--pdf", type=Path, default=DEFAULT_ANON_PDF,
        help="PDF whose rendered abstract must match the metadata "
             "(default: %(default)s)",
    )
    parser.add_argument(
        "--out", type=Path, default=DEFAULT_OUT,
        help="where to write the metadata file (default: %(default)s)",
    )
    parser.add_argument(
        "--no-check", action="store_true",
        help="skip the PDF-vs-metadata abstract equality check",
    )
    parser.add_argument(
        "--quiet", action="store_true",
        help="print only errors and the hash-of-output line",
    )
    args = parser.parse_args(argv)

    try:
        md = build_metadata(args.main_tex, args.generated)
    except (FileNotFoundError, RuntimeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(format_output(md, args.pdf), encoding="utf-8")

    if not args.quiet:
        print(f"wrote {args.out}")
        print(f"  title: {md.title}")
        print(f"  abstract: {md.abstract_word_count} words, "
              f"{md.abstract_char_count} characters "
              f"(limit {ABSTRACT_CHAR_LIMIT})")
        print(f"  keywords: {md.keywords}")
        print(f"  tldr: {md.tldr_char_count} characters "
              f"(limit {TLDR_CHAR_LIMIT})")

    if md.abstract_char_count > ABSTRACT_CHAR_LIMIT:
        print(f"FAIL  abstract exceeds character limit: "
              f"{md.abstract_char_count} > {ABSTRACT_CHAR_LIMIT}",
              file=sys.stderr)
        return 1
    if md.tldr_char_count > TLDR_CHAR_LIMIT:
        print(f"FAIL  TL;DR exceeds character limit: "
              f"{md.tldr_char_count} > {TLDR_CHAR_LIMIT}",
              file=sys.stderr)
        return 1

    if args.no_check:
        return 0

    try:
        pdf_text = pdf_abstract(args.pdf)
    except (FileNotFoundError, RuntimeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    a_strict = comparison_form(md.abstract)
    b_strict = comparison_form(pdf_text)
    if a_strict == b_strict:
        if not args.quiet:
            print(f"PASS  metadata abstract matches {args.pdf.name} "
                  f"(whitespace- and typography-normalised; "
                  f"{len(a_strict)} alphanumeric chars compared)")
        return 0

    # Diff -- show enough context on the human-readable form to spot the
    # drift. The strict form tells us the comparison failed; the
    # word-level diff tells the reader WHERE.
    print(f"FAIL  metadata abstract differs from {args.pdf.name} "
          f"after whitespace and typography normalisation "
          f"(strict lengths: metadata={len(a_strict)}, "
          f"pdf={len(b_strict)})",
          file=sys.stderr)
    import difflib
    a_words = normalise(md.abstract).split(" ")
    b_words = normalise(pdf_text).split(" ")
    for line in difflib.unified_diff(
        a_words, b_words,
        fromfile="metadata (plain-text)",
        tofile=f"PDF ({args.pdf.name})",
        lineterm="",
        n=3,
    ):
        print(line, file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
