#!/usr/bin/env python3
r"""Fail if AI-tool or coding-agent language reaches the RENDERED manuscript.

The author's supervisor ruled on 2026-09-25 that the article carries no
acknowledgment section and no reference to AI tools or coding agents anywhere
in it, and that the disclosure is submitted as a separate report. The material
that report needs is preserved in
``reports/ai-use-disclosure-source-2026-09-25.md``; this gate is what keeps the
decision from quietly reversing itself. A sentence, a caption, a table cell or
a generated file could reintroduce it without anyone editing the block that was
removed.

**This reads the PDFs, not the LaTeX**, for the reason
``check_no_repo_paths.py`` does: a string reaches the page from a caption, a
footnote, a table cell and ``paper/generated/`` by four different routes, and
only the extracted text sees all of them at once. A ``%`` comment is not in the
PDF, so the source may keep its provenance comments.

What is deliberately NOT flagged
--------------------------------
**"model" on its own.** It is one of this manuscript's most-used ordinary
words and every use is legitimate. ``LEGITIMATE_MODEL_SENSES`` below lists the
senses, and ``--selftest`` asserts that a real sentence from each one passes.
Only collocations that can only be about an AI system are flagged, such as
*model identifier* or *language model*.

**"agent" on its own.** An autonomous agent calling a non-idempotent endpoint
is this paper's motivating example, named in the abstract, the index terms,
§I and §II, and it is subject matter. Only collocations such as *coding agent*
are flagged.

**Titles of cited works.** ``EXEMPT_CITATIONS`` carries the four reference-list
titles that contain *LLM*, *agent* or *agentic*. Changing a cited title would
be a citation error, so they are exempted by exact string rather than by
pattern. A new citation whose title trips a pattern has to be added here
deliberately, which is the point.

**The ICML paper's AI Disclosure Statement, and only that section.** ICML 2027
requires one (icml.cc/Conferences/2027/UseOfGenerativeAIByAuthors), which the
2026-09-25 ruling, made for a journal, did not foresee. With
``--disclosure-section`` the text between a line that reads exactly
"AI Disclosure Statement" and the next line that reads exactly "References" is
exempt. The flag is off by default, so the IEEE builds are checked as before.
With the flag the section is also REQUIRED, and the gate fails if it is
missing, repeated, unclosed, longer than ``DISCLOSURE_MAX_CHARS`` or contains
the caption of a float, because a float can land inside the section's text.

Usage
-----
    python scripts/check_no_ai_language.py                 # all four builds
    python scripts/check_no_ai_language.py --disclosure-section paper-icml/main.pdf
    python scripts/check_no_ai_language.py paper/main.pdf
    python scripts/check_no_ai_language.py --text FILE     # extracted text
    python scripts/check_no_ai_language.py --selftest      # rule 13 evidence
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

#: Vendors and products. None of these has a non-AI reading in this manuscript.
#: "Opus", "Sonnet" and "Haiku" are model names here; they are also ordinary
#: English words, and if one ever appears in its ordinary sense this gate
#: should fire and a human should decide, which is cheaper than missing a
#: model name.
VENDORS = [
    "anthropic", "claude", "openai", "codex", "copilot", "chatgpt",
    "gemini", "llama", "mistral", "opus", "sonnet", "haiku",
]

#: Words that are about generative AI whatever surrounds them.
AI_WORDS = [
    r"artificial\s+intelligence",
    r"generative\s+ai",
    r"\bAI\b",
    r"\bLLMs?\b",
    r"large\s+language\s+model",
    r"language\s+model",
    r"foundation\s+model",
    r"frontier\s+model",
    r"\bsubagents?\b",
    r"\bprompt\s+engineering\b",
]

#: Collocations. The head word is legitimate on its own and these are not.
COLLOCATIONS = [
    r"coding\s+(?:and\s+drafting\s+)?assistants?",
    r"drafting\s+assistants?",
    r"\bAI\s+assistants?",
    r"\bassistants?\b",
    r"per-assistant\s+configuration",
    r"coding\s+agents?",
    r"\bAI\s+agents?",
    r"agentic\s+(?:assistant|coding|tool)",
    r"model\s+identifiers?",
    r"model\s+that\s+signed",
    r"model\s+each\s+\w+\s+ran",
    r"commit\s+trailers?",
    r"\bCo-Authored-By\b",
    r"phase\s+prompts?",
    r"prompt\s+files?",
    r"committed\s+prompts?",
    r"machine-generated\s+(?:text|code|prose)",
]

PATTERNS: list[tuple[str, str]] = (
    [("vendor or model name", r"(?<![\w-])(?:" + "|".join(VENDORS) + r")(?![\w-])")]
    + [("generative-AI term", pattern) for pattern in AI_WORDS]
    + [("AI-tool collocation", pattern) for pattern in COLLOCATIONS]
)

#: Titles of cited works. Exempted by exact substring, lowercased, because a
#: cited title is the authors' own and altering it would misquote them.
EXEMPT_CITATIONS = [
    # Phase 110: cited in Section 7 and app:related.
    "agent libos: a runtime substrate for capability-controlled "
    "self-evolving llm agents",
    "evidence-guided recovery for ai agents with ambiguous tool outcomes "
    "and partial execution",
    "did it happen? counterfactual evaluation of llm agent recovery from "
    "ambiguous tool outcomes",
    # Phase 100: cited in Section 7 and app:related.
    "beyond single-use tokens: durable authorization state for "
    "replay-resistant llm agent actions",
    # Phase 94: concurrent work cited in app:related.
    "secure ai execution-finality for ios, android, and cross-platform ai "
    "agents, part 8: distributed effect verification, protected recovery, "
    "and multi-resource finality",
    "safe continuation in llm agents: runtime and tool-contract boundaries",
    "verified tool calls improve llm agent reliability",
    "logact: enabling agentic reliability via shared logs",
    "sovereign execution broker: enforcing certificate-bound authority "
    "in agentic control planes",
    "acrfence: preventing semantic rollback attacks in agent "
    "checkpoint-restore",
    # Phase 76: positioned against in the body related work. Contains "LLM
    # Agents"; the trailing-punctuation forms ("Agents.", "Agents,") are
    # covered because the pattern matches by whole-word prefix and the
    # exempted span must only cover the matched term.
    "where does exactly-once live? model, harness, and tool-contract "
    "effects on duplicate side effects in llm agents",
]

#: The senses of "model" this manuscript uses, all legitimate, none flagged.
#: ``--selftest`` asserts that a real sentence from each passes. Recorded as
#: prose rather than as a pattern: the gate's job is to explain why it is
#: silent about the word a reader would most expect it to catch.
LEGITIMATE_MODEL_SENSES = [
    ("the TLA+ specification",
     "We specify the protocol in TLA+ and check it with TLC. "
     "The model is transcribed from the implementation."),
    ("model checking as an activity",
     "Seven of the nine configurations that must fail; "
     "the properties are model-checked and the Python is not."),
    ("the fault model",
     "The model is crash-and-delay, not Byzantine."),
    ("our model of a durable-execution engine",
     "B4 is our model of a durable-execution engine, and no rate here "
     "is the engine's."),
    ("the endpoint model",
     "The endpoint is modeled as Section 3 describes it, and this is "
     "the modeling decision the result rests on."),
    ("a statistical model",
     "1.74 h of run time by the planner's own model."),
]

#: Sentences that must NOT fire, beyond the model senses: "agent" as this
#: paper's motivating example, and "acknowledgment" in its durability sense.
LEGITIMATE_OTHER = [
    ("agent as motivating example",
     "A caller that crashes around such a call (an autonomous agent, a "
     "workflow engine) has no safe option."),
    ("agent in the index terms",
     "Fault tolerance, non-idempotent APIs, idempotence, distributed "
     "coordination, autonomous agents."),
    ("agent deployment as subject matter",
     "It is a scripted caller, not an agent. The traces show what the "
     "endpoint does to a caller that crashes."),
    ("durability acknowledgment",
     "AEP's barrier withholds dispatch until the store acknowledges the "
     "intent durable, so the protocol is only as strong as that "
     "acknowledgment."),
    ("agent execution reliability as related work",
     "Agent execution reliability: three contemporaneous systems overlap "
     "substantially and delimit the claim."),
]

#: Lines that must fire, one per pattern family. This is the known-positive:
#: a gate that has never been shown to catch what it exists for is decoration
#: (docs/26 section 3 rule 13).
KNOWN_POSITIVES = [
    "The author used Anthropic's Claude and OpenAI's Codex as coding and "
    "drafting assistants throughout this work.",
    "The author used generative AI assistants under review.",
    "No AI system is an author.",
    "The exact model identifiers are not listed here.",
    "the commit trailers name the model that signed each commit",
    "the per-assistant configuration files committed beside them",
    "The phase prompts issued from Phase 8 onward are committed.",
    "produced with the help of a large language model",
    "each subagent ran a different model",
    "the work was done by a coding agent",
]


def extract_text(pdf: Path) -> str:
    """The PDF's text, via pdftotext."""
    if shutil.which("pdftotext") is None:
        raise RuntimeError(
            "pdftotext not found; it ships with poppler-utils and the paper "
            "build already requires a TeX installation"
        )
    # -raw (phase 67): content-stream order, so a two-column page comes out
    # one column at a time. The default mode interleaves the columns line by
    # line, which split a wrapped cited title in the ICML reference list
    # across non-adjacent lines where no exemption could match it.
    result = subprocess.run(
        ["pdftotext", "-q", "-raw", str(pdf), "-"],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    if result.returncode != 0:
        raise RuntimeError(f"pdftotext failed on {pdf}: {result.stderr}")
    return result.stdout


#: Between two letters of a cited title, the extracted text may carry a soft
#: hyphen or a TeX hyphenation break ("im-" at a line end, "prove" on the next).
_INTRA_WORD_BREAK = r"(?:\u00ad|-[ \t]*\n[ \t]*)?"


def _title_pattern(title: str) -> re.Pattern[str]:
    """A cited title, matched across line wraps and hyphenation, exactly otherwise.

    Words are separated by any whitespace run (a wrap is a newline). Inside a
    word, a soft hyphen or a hyphen + newline may appear between any two
    characters. A hyphen IN the title ("non-atomic") may be followed by a
    line break. Nothing else is tolerated: every letter must be there, in
    order.
    """
    words = []
    for word in title.split():
        chars = []
        for char in word:
            if char == "-":
                chars.append(r"-\s*")
            else:
                chars.append(re.escape(char) + _INTRA_WORD_BREAK)
        words.append("".join(chars))
    return re.compile(r"[\s\u00ad]+".join(words), re.IGNORECASE)


_TITLE_PATTERNS = [_title_pattern(title) for title in EXEMPT_CITATIONS]


def _exempt_spans(text: str) -> list[tuple[int, int]]:
    """Character ranges of ``text`` that belong to the title of a cited work."""
    return [m.span() for pattern in _TITLE_PATTERNS
            for m in pattern.finditer(text)]


#: The one section that may name AI tools, and the heading that must close it.
DISCLOSURE_HEADING = "AI Disclosure Statement"
DISCLOSURE_END = "References"
#: The section is about 2,500 characters. The cap stops a lost or moved closing
#: heading from exempting pages of the paper.
DISCLOSURE_MAX_CHARS = 4000


def disclosure_span(text: str) -> tuple[tuple[int, int] | None, str]:
    """The disclosure section's character range, or None and the reason.

    Fail-closed: anything other than one well-formed section exempts nothing.
    """
    starts = list(re.finditer(
        rf"(?m)^[ \t\f]*{re.escape(DISCLOSURE_HEADING)}[ \t]*$", text))
    if len(starts) != 1:
        return None, (f"expected one {DISCLOSURE_HEADING!r} heading, "
                      f"found {len(starts)}")
    start = starts[0].start()
    end = re.compile(rf"(?m)^[ \t\f]*{DISCLOSURE_END}[ \t]*$").search(
        text, starts[0].end())
    if end is None:
        return None, f"no {DISCLOSURE_END!r} heading closes the section"
    body = text[start:end.start()]
    if len(body) > DISCLOSURE_MAX_CHARS:
        return None, (f"the section is {len(body)} characters, over the cap "
                      f"of {DISCLOSURE_MAX_CHARS}")
    caption = re.search(r"(?m)^[ \t\f]*(?:Figure|Table)\s+\d+\.", body)
    if caption:
        return None, (f"a float lies inside the section "
                      f"({caption.group(0).strip()!r})")
    return (start, end.start()), ""


def findings(text: str, disclosure: bool = False,
             ) -> list[tuple[int, str, str, str]]:
    """(line number, kind, matched text, the line) for each hit.

    ``disclosure`` exempts and requires the AI Disclosure Statement.

    Phase 67: the patterns run over the WHOLE text, not line by line, so a
    collocation that wraps ("large language" / "model") is caught too, and
    an exempt cited title is recognised when it wraps. Only a match lying
    entirely inside an exempt title span is skipped.
    """
    out = []
    spans = _exempt_spans(text)
    if disclosure:
        span, reason = disclosure_span(text)
        if span is None:
            out.append((0, "disclosure section", reason, ""))
        else:
            spans.append(span)
    for kind, pattern in PATTERNS:
        for match in re.finditer(pattern, text, re.IGNORECASE):
            start, end = match.span()
            if any(s <= start and end <= e for s, e in spans):
                continue
            number = text.count("\n", 0, start) + 1
            line_start = text.rfind("\n", 0, start) + 1
            line_end = text.find("\n", start)
            line = text[line_start:line_end if line_end != -1 else len(text)]
            out.append((number, kind, " ".join(match.group(0).split()),
                        line.strip()))
    out.sort(key=lambda hit: hit[0])
    return out


def check(pdf: Path, disclosure: bool = False,
          ) -> list[tuple[int, str, str, str]]:
    return findings(extract_text(pdf), disclosure)


def selftest() -> int:
    """Show the gate firing on what it exists for, and silent on what it does not."""
    failures = 0

    print("known-positive: each must be caught")
    for sentence in KNOWN_POSITIVES:
        hits = findings(sentence)
        if hits:
            print(f"  PASS  caught {hits[0][2]!r}")
        else:
            print(f"  FAIL  missed: {sentence[:72]}")
            failures += 1

    print()
    print("legitimate uses of 'model': each must pass")
    for sense, sentence in LEGITIMATE_MODEL_SENSES:
        hits = findings(sentence)
        if hits:
            print(f"  FAIL  {sense}: false positive {hits[0][2]!r}")
            failures += 1
        else:
            print(f"  PASS  {sense}")

    print()
    print("other legitimate uses: each must pass")
    for sense, sentence in LEGITIMATE_OTHER:
        hits = findings(sentence)
        if hits:
            print(f"  FAIL  {sense}: false positive {hits[0][2]!r}")
            failures += 1
        else:
            print(f"  PASS  {sense}")

    print()
    print("cited titles: each must be exempt")
    citations = [
        '[38] I. K. Mansoor, A. Phadke, and P. Rana, "Verified tool calls '
        'improve LLM agent reliability under non-atomic failures," CoRR, 2026.',
        '[39] M. Balakrishnan et al., "LogAct: Enabling agentic reliability '
        'via shared logs," CoRR, 2026.',
        '[41] Y. Zheng et al., "ACRFence: Preventing semantic rollback '
        'attacks in agent checkpoint-restore," CoRR, 2026.',
    ]
    for entry in citations:
        hits = findings(entry)
        if hits:
            print(f"  FAIL  cited title flagged: {hits[0][2]!r}")
            failures += 1
        else:
            print(f"  PASS  {entry[:46]}...")

    total = (len(KNOWN_POSITIVES) + len(LEGITIMATE_MODEL_SENSES)
             + len(LEGITIMATE_OTHER) + len(citations))
    print()
    if failures:
        print(f"selftest: {total - failures} of {total} -- {failures} FAILED")
        return 1
    print(f"selftest: {total} of {total} confirmed -- it fires, it does not "
          f"over-fire, and it leaves cited titles alone")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("pdfs", nargs="*", type=Path)
    parser.add_argument("--text", type=Path,
                        help="check an already-extracted text file")
    parser.add_argument("--disclosure-section", action="store_true",
                        help="require the AI Disclosure Statement and exempt "
                             "that section only (ICML builds)")
    parser.add_argument("--selftest", action="store_true",
                        help="show the gate firing on its own leak")
    args = parser.parse_args(argv)

    if args.selftest:
        return selftest()

    total = 0
    if args.text:
        targets = [(args.text, findings(args.text.read_text(encoding="utf-8"),
                                        args.disclosure_section))]
    else:
        pdfs = args.pdfs or [PAPER / name for name in BUILDS]
        targets = []
        for pdf in pdfs:
            if not pdf.is_file():
                print(f"  FAIL  {pdf} does not exist; build it first")
                total += 1
                continue
            targets.append((pdf, check(pdf, args.disclosure_section)))

    for target, hits in targets:
        name = target.name
        if not hits:
            print(f"  PASS  {name} carries no AI-tool language")
            continue
        total += len(hits)
        for number, kind, text, line in hits:
            print(f"  FAIL  {name} line {number}: {kind} {text!r}")
            print(f"        {line[:110]}")

    if total:
        print(f"---- {total} occurrence(s) of AI-tool language in rendered text")
        print("     AI use may be named only in the ICML paper's AI Disclosure")
        print("     Statement (--disclosure-section); the IEEE disclosure ships as")
        print("     a separate report, reports/ai-use-disclosure-source-2026-09-25.md.")
        return 1
    print(f"---- {len(targets)} build(s) clean, 0 failed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
