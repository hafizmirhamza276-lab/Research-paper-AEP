"""Tests for scripts/make_openreview_metadata.py (phase 78, ICML-11).

Rule-13 pairing (docs/26 section 3): every new gate must be shown failing on
a crafted broken input, not only passing on the real one.

What this file covers:

* ``test_metadata_builds_from_current_main_tex``: the script extracts a
  title, keywords and abstract from the real ``paper-icml/main.tex`` and
  the ``paper/generated/*.tex`` macro sources without raising.
* ``test_latex_to_plain_expands_macros_and_strips_markup``: the plain-text
  conversion handles the exact LaTeX constructs the abstract uses
  (``\\emph``, ``\\textsc``, ``~``, ``\\,``, ``--``, zero-arg macros).
* ``test_strip_line_comments_preserves_escaped_percent``: the comment
  stripper does NOT remove ``\\%`` (needed because the header comment in
  ``main.tex`` carries a literal ``\\begin{abstract}...\\end{abstract}``).
* ``test_abstract_matches_the_real_anon_pdf``: the full equality check
  passes on the shipped anonymous PDF. If this test fails, the paper has
  drifted from the metadata that would be submitted.
* ``test_abstract_mismatch_fails_on_modified_source``: the gate FIRES on
  a scratch copy of ``main.tex`` where one abstract word has been
  changed. This is the broken-input demonstration for the OpenReview
  equality check (step 4 of the phase-78 prompt).
* ``test_contribution_type_options_are_the_docs_41_list``: the script
  cannot drift silently from the list in ``docs/41`` row C1. If the CFP
  adds a type, the author syncs ``docs/41`` first and this test keeps
  the script honest.
* ``test_script_exits_2_when_main_tex_is_missing``: "I could not look"
  and "I looked and it was clean" never render the same.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
SCRIPT = REPO / "scripts" / "make_openreview_metadata.py"
MAIN_TEX = REPO / "paper-icml" / "main.tex"
ANON_PDF = REPO / "paper-icml" / "main-anon.pdf"
GEN_DIR = REPO / "paper" / "generated"

# Import the script's functions directly. ``scripts/`` is not a package,
# so we add it to ``sys.path`` once; the test file never imports two
# scripts, so this does not collide.
sys.path.insert(0, str(REPO / "scripts"))
import make_openreview_metadata as mom  # noqa: E402


def _run_script(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        capture_output=True, text=True,
    )


# -- basic parsing -------------------------------------------------------------


def test_strip_line_comments_preserves_escaped_percent() -> None:
    text = r"""% this is a comment
    keep this \% literal
    drop this % trailing
    """
    out = mom.strip_line_comments(text)
    assert r"keep this \% literal" in out
    assert "drop this " in out
    assert "trailing" not in out
    # The header comment case that caused the original bug:
    header = r"%  \IEEEtitleabstractindextext{...}   -> \begin{abstract}...\end{abstract}" + "\n"
    header += r"\begin{abstract}" + "\nReal body\n" + r"\end{abstract}" + "\n"
    assert r"\begin{abstract}" in mom.strip_line_comments(header)
    # After stripping, there should be only ONE \begin{abstract} (the real one).
    assert mom.strip_line_comments(header).count(r"\begin{abstract}") == 1


def test_metadata_builds_from_current_main_tex() -> None:
    md = mom.build_metadata(MAIN_TEX, GEN_DIR)
    assert md.title, "title must not be empty"
    assert "AEP" in md.title
    assert md.keywords, "keywords must not be empty"
    # Phase 76 added the 'autonomous agents' keyword; keep the whole phrase
    # as a sentinel rather than a smaller token that could appear elsewhere.
    assert "autonomous agents" in md.keywords
    assert md.abstract_word_count > 150, "AEP abstract is not that short"
    assert md.abstract_char_count < mom.ABSTRACT_CHAR_LIMIT, (
        f"abstract already exceeds {mom.ABSTRACT_CHAR_LIMIT}; "
        "the script will refuse to pass the readiness check as-is"
    )
    assert md.tldr_char_count <= mom.TLDR_CHAR_LIMIT, (
        f"TL;DR is {md.tldr_char_count} chars; limit {mom.TLDR_CHAR_LIMIT}"
    )
    # No ``\\`` or ``\emph`` or ``\textsc`` should survive.
    for forbidden in ("\\\\", "\\emph", "\\textsc", "\\,"):
        assert forbidden not in md.abstract, (
            f"plain-text abstract still contains LaTeX construct {forbidden!r}: "
            f"{md.abstract[:120]!r}"
        )


def test_latex_to_plain_expands_macros_and_strips_markup() -> None:
    macros = {"NegOnlyRuns": r"1\,080", "NegOnlyCells": "72"}
    src = (
        r"\emph{Enterprise} APIs fall into \textsc{four-class} lattice. "
        r"We used \NegOnlyRuns{} runs across \NegOnlyCells\ cells~--~tight."
    )
    plain = mom.latex_to_plain(src, macros)
    assert "Enterprise" in plain
    # \\textsc rendered uppercase, matching pdftotext's small-caps extraction.
    assert "FOUR-CLASS" in plain
    # \\, expanded to a space inside "1\\,080".
    assert "1 080" in plain or "1080" in plain
    assert "72" in plain
    # No backslashes left, and no ``{}`` after an expanded macro (phase 108).
    assert "\\" not in plain, f"unresolved LaTeX: {plain!r}"
    assert "{" not in plain and "}" not in plain, plain


def test_contribution_type_options_are_the_docs_41_list() -> None:
    # If CFP changes, the author amends docs/41 row C1 AND this script's
    # constant. The test exists to make that sync visible as a diff.
    assert "General" in mom.CONTRIBUTION_TYPE_OPTIONS
    assert "Datasets, Evaluations and Benchmarks" in mom.CONTRIBUTION_TYPE_OPTIONS
    assert "Position" in mom.CONTRIBUTION_TYPE_OPTIONS
    assert len(mom.CONTRIBUTION_TYPE_OPTIONS) == 7


# -- Comparison against the real PDF ------------------------------------------


@pytest.mark.skipif(not ANON_PDF.is_file(),
                    reason="paper-icml/main-anon.pdf is not built here")
def test_abstract_matches_the_real_anon_pdf(tmp_path: Path) -> None:
    """The PDF-vs-metadata equality check passes on the shipped anonymous PDF.

    Passing here is a non-trivial content claim: the abstract in main.tex
    and the abstract typeset in main-anon.pdf agree letter-for-letter
    after whitespace and typography normalisation.
    """
    out = tmp_path / "meta.txt"
    result = _run_script(
        "--out", str(out),
        "--pdf", str(ANON_PDF),
    )
    assert result.returncode == 0, (
        f"abstract mismatch (exit {result.returncode}):\n"
        f"stdout:\n{result.stdout}\nstderr:\n{result.stderr}"
    )
    assert out.is_file()
    body = out.read_text()
    # Spot checks on the metadata file contents.
    assert "## Title" in body
    assert "## Keywords" in body
    assert "## Abstract" in body
    assert "## TL;DR" in body
    assert "## Contribution Type" in body
    for option in mom.CONTRIBUTION_TYPE_OPTIONS:
        assert option in body


# -- Broken-input demonstrations (rule-13 pairing) ----------------------------


@pytest.mark.skipif(not ANON_PDF.is_file(),
                    reason="paper-icml/main-anon.pdf is not built here")
def test_abstract_mismatch_fails_on_modified_source(tmp_path: Path) -> None:
    """A scratch copy of main.tex with one word changed in the abstract
    causes the equality check to FAIL with exit 1, not exit 0.

    This is the broken-input pair for the readiness script's step 09.
    """
    # Copy the paper-icml tree to a scratch location and mutate ONE word in
    # the abstract. The real tree is untouched.
    scratch_main = tmp_path / "main.tex"
    source = MAIN_TEX.read_text(encoding="utf-8")
    opening = "\nLearned agents and ML-driven automation"
    assert source.count(opening) == 1, "the abstract's opening words changed"
    scratch_main.write_text(
        source.replace(opening, "\nTOTALLY DIFFERENT automation"),
        encoding="utf-8",
    )
    out = tmp_path / "meta.txt"
    result = _run_script(
        "--main-tex", str(scratch_main),
        "--pdf", str(ANON_PDF),
        "--out", str(out),
    )
    assert result.returncode == 1, (
        f"expected exit 1 on mismatched abstract, got {result.returncode}:\n"
        f"stdout:\n{result.stdout}\nstderr:\n{result.stderr}"
    )
    assert "FAIL" in result.stderr, (
        f"stderr did not carry the expected FAIL banner:\n{result.stderr}"
    )
    # The diff should mention both the added phrase and the removed one.
    combined = result.stderr
    assert "TOTALLY" in combined or "DIFFERENT" in combined
    assert "Learned" in combined


def test_script_exits_2_when_main_tex_is_missing(tmp_path: Path) -> None:
    """Exit 2 distinguishes "I could not look" from "I looked and it was clean".

    Phase 77's audit gate uses the same discipline.
    """
    missing = tmp_path / "does-not-exist.tex"
    result = _run_script("--main-tex", str(missing))
    assert result.returncode == 2, (
        f"expected exit 2 when the main.tex is missing, got {result.returncode}:\n"
        f"{result.stderr}"
    )


def test_script_exits_1_when_abstract_exceeds_limit(tmp_path: Path) -> None:
    """If ``\\input`` pulled in a 6000-character abstract, the gate must fire.

    Builds a tiny scratch main.tex whose abstract is deliberately long.
    """
    scratch_main = tmp_path / "main.tex"
    big = "Words " * 2000  # ~12 000 chars, well above the 5000-char limit.
    scratch_main.write_text(
        r"\documentclass{article}" + "\n"
        r"\icmltitle{Test}" + "\n"
        r"\icmlkeywords{test}" + "\n"
        r"\begin{abstract}" + "\n" + big + "\n" + r"\end{abstract}" + "\n",
        encoding="utf-8",
    )
    out = tmp_path / "meta.txt"
    # No macro sources needed for this case.
    gen_dir = tmp_path / "generated"
    gen_dir.mkdir()
    (gen_dir / "empty.tex").write_text(
        "% generated stub for the test\n", encoding="utf-8"
    )
    result = _run_script(
        "--main-tex", str(scratch_main),
        "--generated", str(gen_dir),
        "--out", str(out),
        "--no-check",  # we only care about the limit, not the PDF match.
    )
    assert result.returncode == 1
    assert "exceeds character limit" in result.stderr
