"""No AI-tool language may reach the rendered manuscript, and the check can fail.

The author's supervisor ruled on 2026-09-25 that the article carries no
acknowledgment section and no reference to AI tools or coding agents, and that
the disclosure is submitted as a separate report. The material that report
needs is preserved in `reports/ai-use-disclosure-source-2026-09-25.md`, so the
removal loses nothing; what it does not by itself prevent is the language
coming back in a caption, a table cell or a generated file that nobody
associates with the block that was removed.

`scripts/check_no_ai_language.py` reads the PDFs rather than the LaTeX, for the
reason `check_no_repo_paths.py` does: a string reaches the page by several
routes and only the extracted text sees all of them.

**The two halves are equally the point.** The check has to fire on the
disclosure that was removed, and it has to stay silent on this paper's ordinary
vocabulary. "Model" is one of the manuscript's most-used words -- the TLA+
model, model checking, the fault model, our model of a durable-execution engine
-- and "agent" is its motivating example, named in the abstract and the index
terms. A gate that caught those would be turned off within a week.
"""
from __future__ import annotations

import shutil

import pytest

from scripts.check_no_ai_language import (
    BUILDS,
    KNOWN_POSITIVES,
    LEGITIMATE_MODEL_SENSES,
    LEGITIMATE_OTHER,
    PAPER,
    check,
    findings,
    selftest,
)

pytestmark = pytest.mark.skipif(
    shutil.which("pdftotext") is None,
    reason="pdftotext (poppler-utils) is not installed",
)


# -- the committed state ----------------------------------------------------

@pytest.mark.parametrize("name", BUILDS)
def test_no_build_carries_ai_tool_language(name):
    pdf = PAPER / name
    if not pdf.is_file():
        pytest.skip(f"{name} has not been built")
    assert check(pdf) == []


# -- the known-positives ----------------------------------------------------

@pytest.mark.parametrize("sentence", KNOWN_POSITIVES)
def test_every_pattern_family_fires(sentence):
    assert findings(sentence), f"not caught: {sentence}"


def test_the_removed_disclosure_would_be_caught():
    """The exact first sentence of the named build's acknowledgment."""
    removed = (
        "The author used Anthropic's Claude (Claude Code, with Opus, Sonnet "
        "and Haiku models) and OpenAI's Codex as coding and drafting "
        "assistants throughout this work."
    )
    kinds = {kind for _, kind, _, _ in findings(removed)}
    assert "vendor or model name" in kinds
    assert "AI-tool collocation" in kinds


def test_the_anonymous_builds_wording_would_be_caught():
    removed = (
        "The author used generative-AI coding and drafting assistants "
        "throughout this work. No AI system is an author."
    )
    assert findings(removed)


def test_the_provenance_sentence_would_be_caught():
    """Trailers, configuration files and phase prompts, each on its own."""
    for clause in (
        "the commit trailers name the model that signed each commit",
        "the per-assistant configuration files committed beside them",
        "The phase prompts issued from Phase 8 onward are committed",
    ):
        assert findings(clause), f"not caught: {clause}"


# -- the exemptions ---------------------------------------------------------

@pytest.mark.parametrize(
    "sense,sentence", LEGITIMATE_MODEL_SENSES, ids=lambda v: None
)
def test_legitimate_model_senses_pass(sense, sentence):
    assert findings(sentence) == [], f"false positive on {sense}"


@pytest.mark.parametrize("sense,sentence", LEGITIMATE_OTHER, ids=lambda v: None)
def test_other_legitimate_uses_pass(sense, sentence):
    assert findings(sentence) == [], f"false positive on {sense}"


def test_cited_titles_are_exempt():
    """Altering a cited title would misquote its authors."""
    entry = (
        '[38] I. K. Mansoor, A. Phadke, and P. Rana, "Verified tool calls '
        'improve LLM agent reliability under non-atomic failures," CoRR, '
        'vol. abs/2608.02645, 2026.'
    )
    assert findings(entry) == []


def test_the_exemption_is_not_a_blanket_one():
    """A new AI sentence next to a cited title is still caught."""
    line = (
        '[38] "Verified tool calls improve LLM agent reliability under '
        'non-atomic failures." Drafted with Claude.'
    )
    hits = findings(line)
    assert hits, "the exemption swallowed a real occurrence"
    assert any(text.lower() == "claude" for _, _, text, _ in hits)


# -- the gate's own evidence ------------------------------------------------

def test_selftest_passes(capsys):
    assert selftest() == 0
    assert "confirmed" in capsys.readouterr().out


# -- phase 67: wrapped cited titles, and the exemption is still narrow -------

from pathlib import Path  # noqa: E402
import re  # noqa: E402

from scripts.check_no_ai_language import EXEMPT_CITATIONS, _title_pattern  # noqa: E402

_MANSOOR = ("Mansoor, I. K., Phadke, A., and Rana, P. {}. CoRR, "
            "abs/2608.02645, 2026.")


@pytest.mark.parametrize("title", [
    # ICML two-column reference list, pdftotext -raw: a plain wrap.
    "Verified tool calls\nimprove LLM agent reliability under non-atomic failures",
    # IEEE layout: TeX hyphenation across the line break.
    "Verified tool calls im-\nprove LLM agent reliability under non-atomic failures",
    # A soft hyphen inside a word, and a wrap after a real hyphen.
    "Verified tool calls im­prove LLM agent reliability under non-\natomic failures",
    # Several wraps, indentation on the continuation line.
    "Verified tool\n   calls improve\nLLM agent\nreliability under non-atomic failures",
], ids=["wrap", "hyphenated-wrap", "soft-hyphen", "multi-wrap"])
def test_a_wrapped_exempt_title_passes(title):
    assert findings(_MANSOOR.format(title)) == []


@pytest.mark.parametrize("prose", [
    "We evaluate LLM agents under SIGKILL faults.",
    "The caller is an LLM.",
    # The same term wrapped in prose -- caught now that matching spans lines.
    "the caller here is a large language\nmodel acting on the endpoint",
    # The title's opening words followed by prose: not the cited title.
    "Verified tool calls improve LLM throughput in our setting.",
    # A real use on the line right after the cited title.
    _MANSOOR.format("Verified tool calls\nimprove LLM agent reliability under "
                    "non-atomic failures") + "\nWe also used an LLM.",
], ids=["prose", "prose-short", "wrapped-collocation", "title-prefix-only",
        "after-title"])
def test_the_term_in_body_prose_still_fails(prose):
    hits = findings(prose)
    assert hits, f"not caught: {prose!r}"


def test_a_wrapped_hit_reports_the_line_it_starts_on():
    hits = findings("first line\nsecond line has a large language\nmodel in it")
    assert hits and hits[0][0] == 2


def _bib_titles(bib: Path) -> list[str]:
    text = bib.read_text(encoding="utf-8")
    titles = []
    for m in re.finditer(r"^\s*title\s*=\s*\{", text, re.MULTILINE):
        depth, i = 1, m.end()
        while depth:
            depth += {"{": 1, "}": -1}.get(text[i], 0)
            i += 1
        titles.append(" ".join(text[m.end():i - 1].replace("{", "")
                               .replace("}", "").split()))
    return titles


def test_every_exemption_is_a_title_in_at_least_one_refs_bib():
    """The exemption list may only name works the paper actually cites.

    Phase 76 relaxes an earlier per-tree assertion: a title cited only in
    the ICML version's body related-work (e.g. arXiv 2609.29095, positioned
    against AEP in paper-icml only) is a real cited work for that tree but
    is not in paper/refs.bib. The invariant kept here is that every entry in
    EXEMPT_CITATIONS names an actual title in at least one of the paper
    trees' refs.bib files, so a typo or an abandoned exemption still fails.
    """
    bibs = ("paper/refs.bib", "paper-icml/refs.bib")
    titles_per_bib = {
        b: _bib_titles(Path(__file__).resolve().parents[1] / b) for b in bibs
    }
    for ts in titles_per_bib.values():
        assert ts, "parsed no titles from one of the refs.bib files"
    for exempt in EXEMPT_CITATIONS:
        pattern = _title_pattern(exempt)
        assert any(pattern.search(t)
                   for ts in titles_per_bib.values() for t in ts), (
            f"{exempt!r} is not the title of any entry in {bibs}")


# -- Phase 76: the new arXiv 2609.29095 exemption, and the prose-use proof ---

# The title contains "LLM Agents" (a flagged generative-AI term). It must be
# exempt inside the reference list AND the gate must still fire on the term
# anywhere else, so a reviewer cannot sneak "LLM" into the body behind the
# citation. The second half of the test is the "gate that cannot fail is
# decoration" rule for this specific exemption.

_LI = ("Li, J. {}. CoRR, abs/2609.29095, 2026.")
_LI_TITLE = ("Where Does Exactly-Once Live? Model, Harness, and "
             "Tool-Contract Effects on Duplicate Side Effects in LLM Agents")


@pytest.mark.parametrize("title", [
    # Flat.
    _LI_TITLE,
    # Two-column wrap between the subtitle and the "Effects on" clause.
    "Where Does Exactly-Once Live? Model, Harness, and Tool-Contract\n"
    "Effects on Duplicate Side Effects in LLM Agents",
    # Hyphenation break inside "Tool-Contract" and later inside "duplicate".
    "Where Does Exactly-Once Live? Model, Harness, and Tool-\n"
    "Contract Effects on Duplicate Side Effects in LLM Agents",
    # Many short wraps, matching ICML two-column reference-list reflow.
    "Where Does Exactly-Once Live?\nModel, Harness, and Tool-\nContract Effects "
    "on\nDuplicate Side Effects in\nLLM Agents",
], ids=["flat", "wrap", "hyphenated-wrap", "many-wraps"])
def test_phase76_wrapped_exempt_title_passes(title):
    """arXiv 2609.29095's title, in and out of a two-column wrap, is exempt."""
    assert findings(_LI.format(title)) == []


@pytest.mark.parametrize("prose", [
    # The gate must still fire when LLM is used in body prose, even on a page
    # that also contains the exempt title.
    "We measure how LLM behaviour changes under crash points.",
    "a large language model picking a retry",
    # An "LLM"-containing prose line on the next line of a reference entry.
    _LI.format(_LI_TITLE) + "\nWe also report LLM retry rates here.",
    # A sentence that borrows the title's opening words but is NOT the title
    # (the title's prefix alone is not an exemption).
    "Where Does Exactly-Once Live in an LLM agent? our answer differs.",
], ids=["prose", "wrapped-collocation", "after-exempt-title",
        "title-prefix-only"])
def test_phase76_prose_use_of_llm_is_still_caught(prose):
    """A gate that cannot fail is decoration: show it still firing."""
    hits = findings(prose)
    assert hits, f"gate missed an LLM term in prose: {prose!r}"


# -- Phase 110: the AI Disclosure Statement ICML 2027 requires ---------------

# The exemption is one section wide and off by default. Everything that could
# widen it must exempt nothing and fail.

_SECTION = ("no production deployment is claimed.\n"
            "AI Disclosure Statement\n"
            "We used Anthropic's Claude and OpenAI's Codex as coding agents.\n"
            "References\n"
            "Adyen. API idempotency.\n")


def test_phase110_the_section_is_exempt_only_when_asked():
    assert findings(_SECTION, disclosure=True) == []
    assert findings(_SECTION)


@pytest.mark.parametrize("before, after", [
    ("The author used Claude here.\n", ""),
    ("", "This appendix was drafted by a coding agent.\n"),
], ids=["before", "after"])
def test_phase110_the_same_words_outside_the_section_still_fire(before, after):
    hits = findings(before + _SECTION + after, disclosure=True)
    assert hits and all(kind != "disclosure section" for _, kind, _, _ in hits)


@pytest.mark.parametrize("text, reason", [
    (_SECTION.replace("AI Disclosure Statement\n", ""), "found 0"),
    (_SECTION + _SECTION, "found 2"),
    (_SECTION.replace("References\n", ""), "closes the section"),
    (_SECTION.replace("References\n", "x " * 3000 + "\nReferences\n"), "over the cap"),
    (_SECTION.replace("References\n", "Table 2. AEP beside Claude.\nReferences\n"),
     "float"),
    # The heading's words inside a sentence are not the heading.
    (_SECTION.replace("AI Disclosure Statement\n",
                      "See the AI Disclosure Statement below.\n"), "found 0"),
], ids=["missing", "twice", "unclosed", "too-long", "float", "mention"])
def test_phase110_a_malformed_section_fails_and_exempts_nothing(text, reason):
    hits = findings(text, disclosure=True)
    assert any(kind == "disclosure section" and reason in match
               for _, kind, match, _ in hits)
    assert any(kind != "disclosure section" for _, kind, _, _ in hits)


@pytest.mark.parametrize("name", ["main.pdf", "main-anon.pdf"])
def test_phase110_the_icml_builds_carry_the_statement_and_nothing_else(name):
    pdf = PAPER.parent / "paper-icml" / name
    if not pdf.is_file():
        pytest.skip(f"{name} has not been built")
    assert check(pdf, disclosure=True) == []


def test_phase110_the_ieee_gate_does_not_use_the_exemption():
    script = (PAPER.parent / "scripts" / "build_paper.sh").read_text(encoding="utf-8")
    assert "check_no_ai_language.py" in script
    assert "--disclosure-section" not in script
