r"""Find hand-typed measured values in the ICML manuscript's prose.

``check_paper_numbers.py`` proves that ``paper/generated/*.tex`` matches the
frozen results (drift). It cannot see a number typed straight into a section:
``removed 35.1\% of ambiguity`` compiles, passes every drift check, and goes
stale the day the data moves. This gate looks for such literals.

What is scanned
    * ``paper-icml/main.tex`` -- the ``abstract`` environment only (the rest is
      preamble and author block);
    * ``paper-icml/sections/*.tex``;
    * ``paper-icml/appendix.tex``.

What is removed before scanning (so it can never be a hit)
    * comments (an unescaped ``%`` to end of line);
    * the arguments of reference-like commands: ``\cite*``, ``\ref``,
      ``\cref``/``\Cref``, ``\eqref``, ``\autoref``, ``\pageref``, ``\label``,
      ``\url``, ``\href`` (first argument), ``\input``/``\include``,
      ``\includegraphics``, ``\begin``/``\end`` (environment names);
    * every macro name (``\NegOnlyRuns`` contributes nothing; its *value* lives
      in ``paper/generated/`` and is checked there);
    * TeX dimensions (``0.48\linewidth``, ``2pt``, ``-1em``) and
      ``\renewcommand{\arraystretch}{...}``, which are layout.

What counts as a hit (a "measured-value-like literal")
    * a decimal: ``0.351``, ``.5``;
    * a percentage: ``35\%``, ``3.5\,\%``;
    * a number with thousands separators: ``1,080``, ``10\,800``, ``5{,}861``,
      ``1~080``;
    * an integer of two or more digits: ``27``, ``2026``.
    Single digits are not hits: "two workers", "Proposition 1", "S0--S5".

Allowlist (``paper-icml/prose-number-allowlist.txt``)
    One entry per line, three fields separated by `` | ``::

        <file> | <context> | <reason>

    ``<file>`` is relative to the repository root. A hit is covered when the
    entry's file is the hit's file, ``<context>`` occurs on the hit's
    (stripped) line, and the hit's literal lies INSIDE that occurrence -- so an
    entry for "TLC 2.19" cannot also excuse a "0.351" on the same line.
    ``<reason>`` is mandatory and free text (protocol constant, software
    version, citation year, ...). An entry that covers nothing is itself an
    error: a stale allowlist line is an exemption waiting for a new number.

Baseline (``paper-icml/prose-number-baseline.txt``) -- the report-only mode
    Phase 69 found more than 80 hits in the existing text, so they were NOT
    bulk-allowlisted. Instead each existing hit is recorded, by file, literal
    and the stripped line it sits on, in a generated baseline. Baselined hits
    are REPORTED, never failed. Anything not in the allowlist and not in the
    baseline FAILS -- that is how new text is held to the rule while ICML-5b
    converts the old text to macros. The baseline only ratchets down: an entry
    that no longer matches a hit fails the gate (``STALE``), so removing a
    typed number forces its baseline line out too, and nobody can re-add one
    silently. ``--write-baseline`` rewrites the file from the current text and
    only ever DROPS entries: a hit not already in the baseline is refused and
    the command exits 1. ``--write-baseline --bootstrap`` records everything;
    it was used once, in phase 69, and any further use shows in the file's
    diff.

Exit status: 0 when every hit is allowlisted or baselined and no entry is
stale; 1 otherwise, with ``file:line: literal`` for every failing hit.
"""

from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAPER = ROOT / "paper-icml"
ALLOWLIST = PAPER / "prose-number-allowlist.txt"
BASELINE = PAPER / "prose-number-baseline.txt"

_REF_COMMANDS = (
    r"cite[a-zA-Z]*|ref|cref|Cref|eqref|autoref|pageref|label|url|href|"
    r"input|include|includegraphics|begin|end|bibliography|bibliographystyle|"
    r"usepackage|documentclass"
)
#: ``\cmd[opt]{arg}``: the optional and the first mandatory argument go.
_REF_ARG = re.compile(
    rf"\\(?:{_REF_COMMANDS})\*?(?:\s*\[[^\]]*\])*\s*\{{[^{{}}]*\}}"
)
_DIMENSION = re.compile(
    r"-?(?:\d+(?:\.\d*)?|\.\d+)\s*"
    r"(?:pt|em|ex|cm|mm|in|bp|sp|pc|mu|\\(?:line|text|column)width|"
    r"\\(?:text|column)height|\\baselineskip)\b"
)
_MACRO_NAME = re.compile(r"\\[A-Za-z@]+\*?")
#: Table row stretch is layout. Only ``\arraystretch``: a general
#: ``\renewcommand`` strip would hide ``\newcommand{\X}{0.351}`` typed into a
#: section, which is exactly the hand-typed value this gate exists for.
_ARRAYSTRETCH = re.compile(
    r"\\renewcommand\s*\{?\s*\\arraystretch\s*\}?\s*\{[\d.]+\}"
)
_COMMENT = re.compile(r"(?<!\\)%.*$")

#: Longest alternatives first, so ``10\,800`` is one hit, not ``10`` + ``800``.
_SEP = r"(?:,|\\,|\{,\}|~|\\ )"
_HIT = re.compile(
    r"(?<![\w.])"
    r"(?:"
    rf"\d{{1,3}}(?:{_SEP}\d{{3}})+(?:\.\d+)?(?:\s*(?:\\,)?\s*\\%)?"  # thousands
    r"|\d*\.\d+(?:\s*(?:\\,)?\s*\\%)?"                               # decimal
    r"|\d+\s*(?:\\,)?\s*\\%"                                         # integer %
    r"|\d{2,}"                                                   # >= 2 digits
    r")"
    r"(?![\w])"
)


@dataclass(frozen=True)
class Hit:
    file: str
    line: int
    literal: str
    start: int
    end: int
    text: str  # the stripped line


@dataclass(frozen=True)
class Entry:
    file: str
    context: str
    reason: str
    lineno: int


def strip_line(line: str) -> str:
    r"""The line with comments, reference arguments, dimensions and macro
    names removed. ``\%``, ``\,`` and ``\ `` survive: they are how a
    percentage and a thousands separator are spelled."""
    line = _COMMENT.sub("", line)
    line = _ARRAYSTRETCH.sub(" ", line)
    line = _REF_ARG.sub(" ", line)
    line = _DIMENSION.sub(" ", line)
    protected = (line.replace("\\%", "\x00").replace("\\,", "\x01")
                 .replace("\\ ", "\x02"))
    protected = _MACRO_NAME.sub(" ", protected)
    # Whitespace is collapsed so an allowlist context does not depend on the
    # gaps a removed macro name leaves behind.
    protected = re.sub(r"\s+", " ", protected).strip()
    return (protected.replace("\x00", "\\%").replace("\x01", "\\,")
            .replace("\x02", "\\ "))


def scan_text(text: str, rel: str, first_line: int = 1) -> list[Hit]:
    hits: list[Hit] = []
    for offset, raw in enumerate(text.splitlines()):
        stripped = strip_line(raw)
        for found in _HIT.finditer(stripped):
            hits.append(Hit(rel, first_line + offset, found.group(0),
                            found.start(), found.end(), stripped))
    return hits


def abstract_span(text: str) -> tuple[str, int]:
    """The body of ``\\begin{abstract}...\\end{abstract}`` and its first line."""
    begin = re.search(r"\\begin\{abstract\}", text)
    end = re.search(r"\\end\{abstract\}", text)
    if not begin or not end or end.start() < begin.end():
        return "", 1
    first = text.count("\n", 0, begin.end()) + 1
    body = text[begin.end():end.start()]
    # The rest of the \begin line belongs to the abstract.
    return body, first


def default_targets(paper: Path) -> list[Path]:
    return [paper / "main.tex", *sorted((paper / "sections").glob("*.tex")),
            paper / "appendix.tex"]


def scan_paths(paths: list[Path], root: Path) -> list[Hit]:
    hits: list[Hit] = []
    for path in paths:
        if not path.is_file():
            raise SystemExit(f"check_prose_numbers.py: missing {path}")
        rel = _rel(path, root)
        text = path.read_text(encoding="utf-8")
        if path.name == "main.tex":
            body, first = abstract_span(text)
            hits.extend(scan_text(body, rel, first))
        else:
            hits.extend(scan_text(text, rel))
    return hits


def _rel(path: Path, root: Path) -> str:
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return path.as_posix()


def read_allowlist(path: Path) -> list[Entry]:
    entries: list[Entry] = []
    if not path.is_file():
        return entries
    for number, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        parts = [p.strip() for p in line.split(" | ")]
        if len(parts) != 3 or not all(parts):
            raise SystemExit(
                f"{path.name}:{number}: want '<file> | <context> | <reason>' "
                "with all three non-empty"
            )
        entries.append(Entry(parts[0], parts[1], parts[2], number))
    return entries


def covers(entry: Entry, hit: Hit) -> bool:
    if entry.file != hit.file:
        return False
    start = hit.text.find(entry.context)
    while start != -1:
        if start <= hit.start and hit.end <= start + len(entry.context):
            return True
        start = hit.text.find(entry.context, start + 1)
    return False


def baseline_key(hit: Hit) -> str:
    """``file | literal | stripped line``. No line number, so edits elsewhere
    in a file do not churn the baseline."""
    return f"{hit.file} | {hit.literal} | {hit.text.strip()}"


def read_baseline(path: Path) -> list[str]:
    if not path.is_file():
        return []
    return [line for line in path.read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.startswith("#")]


def write_baseline(path: Path, hits: list[Hit]) -> None:
    header = [
        "# GENERATED by scripts/check_prose_numbers.py --write-baseline.",
        "# Hits that existed when the gate was introduced (phase 69). They are",
        "# REPORTED, not failed; ICML-5b turns them into generated macros or",
        "# allowlist entries. A line here that no longer matches a hit fails",
        "# the gate (STALE), so this file can only shrink. Do not add lines by",
        "# hand: a new hand-typed number must fail.",
        "# Format: <file> | <literal> | <stripped line>  (one line per hit)",
    ]
    path.write_text("\n".join(header + [baseline_key(h) for h in hits]) + "\n",
                    encoding="utf-8")


def evaluate(hits: list[Hit], allow: list[Entry], baseline: list[str]):
    """Split hits into (allowed, baselined, failing) and find stale entries."""
    remaining = list(baseline)
    used: set[int] = set()
    allowed: list[Hit] = []
    baselined: list[Hit] = []
    failing: list[Hit] = []
    for hit in hits:
        entry = next((e for e in allow if covers(e, hit)), None)
        if entry is not None:
            used.add(entry.lineno)
            allowed.append(hit)
            continue
        key = baseline_key(hit)
        if key in remaining:
            remaining.remove(key)  # multiset: one line per hit
            baselined.append(hit)
            continue
        failing.append(hit)
    stale_allow = [e for e in allow if e.lineno not in used]
    return allowed, baselined, failing, stale_allow, remaining


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("paths", nargs="*", type=Path,
                        help="files to scan (default: the ICML abstract, "
                        "sections/*.tex and appendix.tex)")
    parser.add_argument("--paper", type=Path, default=PAPER)
    parser.add_argument("--root", type=Path, default=ROOT,
                        help="paths in the allowlist/baseline are relative to this")
    parser.add_argument("--allowlist", type=Path, default=None)
    parser.add_argument("--baseline", type=Path, default=None,
                        help="report-only baseline; pass --no-baseline to "
                        "enforce on every hit")
    parser.add_argument("--no-baseline", action="store_true",
                        help="ignore the baseline: every unlisted hit fails")
    parser.add_argument("--write-baseline", action="store_true",
                        help="record every current non-allowlisted hit in the "
                        "baseline file, then exit 0")
    parser.add_argument("--bootstrap", action="store_true",
                        help="with --write-baseline: record every current hit "
                        "even if not already baselined. Used once, in phase "
                        "69; any later use is visible in the file's diff")
    parser.add_argument("--summary", action="store_true",
                        help="print hit counts by file")
    args = parser.parse_args(argv)

    allowlist = args.allowlist or args.paper / ALLOWLIST.name
    baseline_path = args.baseline or args.paper / BASELINE.name
    paths = args.paths or default_targets(args.paper)
    hits = scan_paths(paths, args.root)
    allow = read_allowlist(allowlist)

    if args.write_baseline:
        unlisted = [h for h in hits if not any(covers(e, h) for e in allow)]
        if baseline_path.is_file() and not args.bootstrap:
            # Ratchet: rewriting may drop entries, never add them.
            existing = read_baseline(baseline_path)
            kept: list[Hit] = []
            refused: list[Hit] = []
            for hit in unlisted:
                key = baseline_key(hit)
                if key in existing:
                    existing.remove(key)
                    kept.append(hit)
                else:
                    refused.append(hit)
            write_baseline(baseline_path, kept)
            print(f"wrote {len(kept)} baseline entries to {baseline_path}")
            for hit in refused:
                print(f"  REFUSED {hit.file}:{hit.line}: {hit.literal} "
                      "(not in the existing baseline; make it a macro or "
                      "an allowlist entry)")
            return 1 if refused else 0
        write_baseline(baseline_path, unlisted)
        print(f"wrote {len(unlisted)} baseline entries to {baseline_path}")
        return 0

    baseline = [] if args.no_baseline else read_baseline(baseline_path)
    allowed, baselined, failing, stale_allow, stale_base = evaluate(
        hits, allow, baseline)

    if args.summary:
        counts: dict[str, int] = {}
        for hit in hits:
            counts[hit.file] = counts.get(hit.file, 0) + 1
        print("hits by file:")
        for name in sorted(counts):
            print(f"  {counts[name]:5d}  {name}")
        print(f"  {len(hits):5d}  total")

    for hit in baselined:
        print(f"  REPORT  {hit.file}:{hit.line}: {hit.literal}  (baselined)")
    for hit in failing:
        print(f"  FAIL    {hit.file}:{hit.line}: {hit.literal}")
    for entry in stale_allow:
        print(f"  STALE   {allowlist.name}:{entry.lineno}: '{entry.context}' "
              "covers no hit")
    for key in stale_base:
        print(f"  STALE   {baseline_path.name}: {key}")
    print(f"prose numbers: {len(hits)} hit(s); {len(allowed)} allowlisted, "
          f"{len(baselined)} baselined (report-only), {len(failing)} failing, "
          f"{len(stale_allow) + len(stale_base)} stale entr(ies)")
    return 1 if failing or stale_allow or stale_base else 0


if __name__ == "__main__":
    sys.exit(main())
