#!/usr/bin/env python3
r"""Fail if a repository path reaches the RENDERED manuscript.

A submitted paper does not cite the files of the repository that produced it.
Rendered references such as ``docs/22-formal-model.md``, ``scripts/…``,
``analyze.py`` or ``.claude/agents/`` are wrong for a journal, and under
double-anonymous review a path naming a personal layout is an anonymity risk as
well.

**This reads the PDFs, not the LaTeX.** A ``\texttt{}`` in a caption, a
footnote, a table cell and a generated file all reach the reader by different
routes, and only the extracted text sees all of them at once. It also means a
path added to `paper/generated/` by the table generator is caught even though
nobody edited a `.tex` file by hand.

**Provenance comments are unaffected**, because a ``%`` comment is not in the
PDF. That is the point of putting sources in comments: the evidence trail stays
in the source and never reaches the page.

What is allowed through
-----------------------
* **Vendor documentation URLs.** ``https://redis.io/docs/latest/commands/…``
  and ``https://cadenceworkflow.io/docs/concepts/workflows`` are citations, not
  repository paths. Anything inside an ``http(s)://`` run is skipped, including
  URL continuations that pdftotext wraps across several lines in a compressed
  two-column layout (phase 73).
* **Prose that happens to contain a slash**, such as ``AEP-full/B3``: the
  pattern requires a known repository directory name before the slash, or a
  filename with a source-code extension.

What is NOT allowed through
---------------------------
* Even inside a URL, the repository slug or the GitHub organisation that
  identifies this project. ``https://github.com/<our-org>/<our-slug>`` is an
  identifying link; the author block of the normal build carries it on
  purpose, so the ``--anonymous`` mode of this script is the one that
  enforces the identifier check (phase 73).

Usage
-----
    python scripts/check_no_repo_paths.py                 # all four builds
    python scripts/check_no_repo_paths.py paper/main.pdf
    python scripts/check_no_repo_paths.py --text FILE     # check extracted text
    python scripts/check_no_repo_paths.py --anonymous PDF # also fail on this
                                                          # project's repo slug
                                                          # and GitHub org,
                                                          # anywhere in the PDF
"""

from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
PAPER = REPO / "paper"

BUILDS = ["main.pdf", "main-anon.pdf", "supplementary.pdf",
          "supplementary-anon.pdf"]

#: Top-level directories of this repository. A slash after one of these in
#: rendered text is a repository path.
REPO_DIRECTORIES = [
    "docs", "scripts", "reports", "prompts", "experiments", "tests",
    "aep_core", "results", "analysis", "paper", "figures", "generated",
    r"\.claude", r"\.github",
]

#: Extensions that make a bare word a source filename rather than prose.
SOURCE_EXTENSIONS = [
    "py", "sh", "md", "json", "jsonl", "csv", "yaml", "yml", "toml", "lock",
    "cls", "bib", "sqlite3", "cfg", "ini",
]

PATTERNS = [
    ("repository path",
     r"(?<![\w./-])(?:" + "|".join(REPO_DIRECTORIES) + r")/[\w./*-]*"),
    ("source filename",
     r"(?<![\w./-])[\w-]+\.(?:" + "|".join(SOURCE_EXTENSIONS) + r")\b"),
    ("manifest filename", r"(?<![\w./-])MANIFEST\.\w+"),
    ("artifact doc", r"(?<![\w./-])ARTIFACT\.md\b"),
]

#: Substrings that make an occurrence a citation rather than a path.
URL_MARKERS = ("http://", "https://", "doi.org", "github.com", "zenodo")

#: Phase 73. How many consecutive non-continuation physical lines can appear
#: between the two halves of a wrapped URL before the URL state is dropped.
#: In the compressed two-column ICML layout, pdftotext interleaves lines from
#: the other column between a URL's halves; one such line is the measured
#: case (the Kung/Robinson VLDB citation between the two halves of the Redis
#: persistence URL). Four is well above that and well below any realistic
#: distance at which a genuine repository path could be mistaken for a
#: continuation.
_URL_CONTINUATION_MAX_SLACK = 4

#: A line is treated as the continuation of a wrapped URL only if its stripped
#: content is made entirely of URL-path characters (no whitespace). This rules
#: out real repository paths appearing in prose, which carry spaces and words.
_PURE_URL_PATH_RE = re.compile(
    r"[A-Za-z0-9._~:/?#\[\]@!$&'()*+,;=%-]+"
)


def extract_text(pdf: Path) -> str:
    """The PDF's text, via pdftotext."""
    if shutil.which("pdftotext") is None:
        raise RuntimeError(
            "pdftotext not found; it ships with poppler-utils and the paper "
            "build already requires a TeX installation"
        )
    result = subprocess.run(
        ["pdftotext", "-q", str(pdf), "-"],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    if result.returncode != 0:
        raise RuntimeError(f"pdftotext failed on {pdf}: {result.stderr}")
    return result.stdout


def _url_spans(line: str) -> list[tuple[int, int]]:
    """Character ranges belonging to a URL, which are citations."""
    spans = []
    for match in re.finditer(r"(?:https?://|doi\.org/)\S*", line):
        spans.append(match.span())
    return spans


def _is_pure_url_path(stripped: str) -> bool:
    """True iff the stripped line body is nothing but URL-path characters.

    A real repository path in prose is embedded in a sentence, so the line
    carries words and spaces and this returns False. A bare URL continuation
    emitted by pdftotext is just the path fragment on its own.
    """
    if not stripped:
        return False
    return _PURE_URL_PATH_RE.fullmatch(stripped) is not None


def _still_open_at_eol(run: str) -> bool:
    """Does this URL extent, having reached EOL with no trailing whitespace,
    look like it continues onto the next line?

    A URL that ends with ``/`` or any path character is open; one that ends
    with a sentence terminator (``,``, ``;``) is closed. ``.`` and ``:`` are
    ambiguous (``…/thing.`` could be the end of a sentence or ``thing.pdf``'s
    prefix); we treat them as open and let the per-line continuation check
    (which demands a pure URL-path line) close them on the next line's text.
    """
    if not run:
        return False
    return run[-1] not in ",;"


def _compute_wrapped_url_spans(
    lines: list[str],
) -> list[list[tuple[int, int]]]:
    """For each physical line, the character ranges that belong to a URL.

    Handles URLs that pdftotext wraps across several physical lines, even
    when a line from the other column is interleaved between the URL's two
    halves (the compressed two-column ICML layout). Replaces the pre-phase-73
    one-line lookback in ``findings`` that missed exactly this case.

    The state machine:

    * A line with ``https?://`` or ``doi.org/`` opens a URL. The URL stays
      open across subsequent lines until it is either terminated or
      ``_URL_CONTINUATION_MAX_SLACK`` non-continuation lines go by.
    * A line whose stripped body is nothing but URL-path characters, while a
      URL is open, is marked entirely as URL. (Real prose lines carry spaces,
      so this filter keeps a genuine repository path in a sentence out of
      the URL set even when it happens to sit near a cited URL.)
    * Every ``https?://`` / ``doi.org/`` match on the line is marked as URL
      regardless of state, since it was always a citation.
    """
    spans: list[list[tuple[int, int]]] = [[] for _ in lines]
    url_open = False
    slack = 0

    for idx, line in enumerate(lines):
        # (1) Continuation of an open URL: a pure URL-path line.
        if url_open:
            stripped = line.strip()
            if _is_pure_url_path(stripped):
                lead = line.find(stripped)
                spans[idx].append((lead, lead + len(stripped)))
                url_open = _still_open_at_eol(stripped)
                slack = 0
            elif not stripped:
                # Blank lines do not reset or consume slack.
                pass
            else:
                slack += 1
                if slack > _URL_CONTINUATION_MAX_SLACK:
                    url_open = False
                    slack = 0

        # (2) New URL openers on this line (independent of (1)).
        for m in re.finditer(r"(?:https?://|doi\.org/)\S*", line):
            s, e = m.span()
            spans[idx].append((s, e))
            if e == len(line) and _still_open_at_eol(m.group(0)):
                url_open = True
                slack = 0
            else:
                url_open = False
                slack = 0

    return spans


def _identifier_hits(
    line: str, identifiers: tuple[str, ...],
) -> list[tuple[str, int]]:
    """(matched text, start offset) for every identifier that fires on ``line``.

    Matches are case-insensitive and tolerate ``-``/``_``/``.``/space between
    the handle's tokens (same rule the anonymity gate uses, so a mention
    hyphenated by line wrap still fires). The check runs regardless of
    whether the hit sits inside a URL: an identifying github.com URL is
    exactly what this is meant to catch.
    """
    hits = []
    for ident in identifiers:
        parts = [p for p in re.split(r"[-_.\s]+", ident) if p]
        if not parts:
            continue
        pattern = r"(?<![\w])" + r"[-_.\s]?".join(re.escape(p) for p in parts) + r"(?![\w])"
        for m in re.finditer(pattern, line, re.IGNORECASE):
            hits.append((m.group(0), m.start()))
    return hits


def findings(
    text: str,
    identifiers: tuple[str, ...] = (),
) -> list[tuple[int, str, str, str]]:
    """(line number, kind, matched text, the line) for each hit.

    ``identifiers`` is a tuple of strings that identify this project (the
    repository slug, the GitHub organisation, their first components). When
    non-empty, every occurrence of any of them -- in prose or inside a URL --
    is reported with kind ``"identifying token"``. This is how the
    ``--anonymous`` mode catches a leaked repo link that the URL exemption
    would otherwise let through.
    """
    out = []
    lines = text.splitlines()
    url_spans_per_line = _compute_wrapped_url_spans(lines)

    for number, line in enumerate(lines, 1):
        spans = url_spans_per_line[number - 1]

        for kind, pattern in PATTERNS:
            for match in re.finditer(pattern, line):
                if any(s <= match.start() < e for s, e in spans):
                    continue
                # The path pattern runs to the end of the run, so a sentence's
                # full stop is swallowed: `intents.py.` rather than
                # `intents.py`. Trailing punctuation is never part of a path,
                # and a trailing slash is (`.claude/agents/`).
                found = match.group(0).rstrip(".,;:)")
                if not found:
                    continue
                out.append((number, kind, found, line.strip()))

        if identifiers:
            for matched, _start in _identifier_hits(line, identifiers):
                out.append((number, "identifying token", matched, line.strip()))
    return out


def check(
    pdf: Path, identifiers: tuple[str, ...] = (),
) -> list[tuple[int, str, str, str]]:
    return findings(extract_text(pdf), identifiers=identifiers)


def _derive_identifiers(source: Path) -> tuple[str, ...]:
    """Repository slug + GitHub organisation, derived from ``source``.

    Reads the same ``\\artifacturl`` macro the anonymity gate uses. We only
    need the two github.com path components; we do not need the author's
    name, which the anonymity gate handles.

    Raises ``RuntimeError`` if the macro is missing or carries an anonymous
    placeholder: a gate that found nothing to look for must not pass.
    """
    try:
        from scripts.check_icml_anonymity import source_identity
    except ImportError:  # pragma: no cover -- direct-script invocation
        sys.path.insert(0, str(REPO))
        from scripts.check_icml_anonymity import source_identity

    github_re = re.compile(r"github\.com/([^/\s}]+)/([^/\s}]+)", re.IGNORECASE)
    tokens: list[str] = []
    for url in source_identity(source).get("artifacturl", []):
        for owner, slug in github_re.findall(url):
            slug = slug.rstrip("/}")
            tokens.append(owner)
            tokens.append(slug)
            first = re.split(r"[-_.]", owner)[0]
            if first and first != owner and len(first) >= 5:
                tokens.append(first)
    if not tokens:
        raise RuntimeError(
            f"could not derive a repo slug or GitHub organisation from "
            f"{source}; refusing to pass with nothing to look for")
    seen: set[str] = set()
    out = []
    for t in tokens:
        key = t.lower()
        if key not in seen:
            seen.add(key)
            out.append(t)
    return tuple(out)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("pdfs", nargs="*", type=Path)
    parser.add_argument("--text", type=Path,
                        help="check an already-extracted text file")
    parser.add_argument(
        "--anonymous", action="store_true",
        help="also fail on this project's repo slug and GitHub organisation, "
             "including inside a URL (derived from paper-icml/main.tex).",
    )
    parser.add_argument(
        "--identity-source", type=Path, default=None,
        help="override the file from which --anonymous derives identifiers "
             "(default: paper-icml/main.tex).",
    )
    args = parser.parse_args(argv)

    identifiers: tuple[str, ...] = ()
    if args.anonymous:
        source = args.identity_source or (REPO / "paper-icml" / "main.tex")
        identifiers = _derive_identifiers(source)
        print(f"  --anonymous: also forbidding "
              f"{', '.join(repr(i) for i in identifiers)}")

    total = 0
    if args.text:
        targets = [(args.text, findings(args.text.read_text(encoding="utf-8"),
                                        identifiers=identifiers))]
    else:
        pdfs = args.pdfs or [PAPER / name for name in BUILDS]
        targets = []
        for pdf in pdfs:
            if not pdf.is_file():
                print(f"  FAIL  {pdf} does not exist; build it first")
                total += 1
                continue
            targets.append((pdf, check(pdf, identifiers=identifiers)))

    for target, hits in targets:
        name = target.name
        if not hits:
            print(f"  PASS  {name} carries no repository path")
            continue
        total += len(hits)
        for number, kind, text, line in hits:
            print(f"  FAIL  {name} line {number}: {kind} {text!r}")
            print(f"        {line[:110]}")

    if total:
        print(f"---- {total} occurrence(s) of a repository path in rendered text")
        print("     Replace with a \\cref to the supplementary, a one-clause "
              "statement of the fact, or a generic artifact pointer.")
        return 1
    print(f"---- {len(targets)} build(s) clean, 0 failed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
