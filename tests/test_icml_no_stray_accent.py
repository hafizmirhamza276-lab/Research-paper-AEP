"""Phase 80: no stray acute accent in the ICML paper's text.

The defect. ``scripts/paper_tables.py`` writes the possessive in Table 1's
caption as ``artifact\\'s`` inside a raw string. In LaTeX ``\\'s`` is an acute
accent on ``s``, so the PDF showed ``artifactś`` (read by a viewer as a stray
``´``). The generator and its output live outside paper-icml/ (the IEEE tree
reads the same file), so the ICML build reads that one file with ``\\'``
locally meaning an apostrophe (paper-icml/sections/06-evaluation.tex).

Two checks, both of which can fail:

* ``find_stray_acutes`` -- the text-level detector. It flags a free-standing
  acute (U+00B4, U+02CA), and an acute combined with a consonant (after NFD
  decomposition), which is what ``\\'`` before a consonant produces. An acute
  on a vowel (``Fóra`` in the reference list) is a real spelling and passes.
  Run it on a built PDF with ``python tests/test_icml_no_stray_accent.py
  <pdf>...`` (needs ``pdftotext``); it exits 1 on any hit.
* ``test_every_accent_macro_in_icml_inputs_is_neutralised`` -- the
  source-level check CI can run without a built PDF (the PDFs are untracked,
  and a skipped test fails CI). It fails if any LaTeX file the ICML build
  reads uses ``\\'`` before a consonant, unless the ICML source reads that file
  inside the local group that sets both ``\\'`` and ``\\@acci`` (LaTeX resets
  ``\\'`` to ``\\@acci`` on entering every float, so ``\\def\\'`` alone does not
  reach a caption -- the first attempt at this fix failed exactly that way).

As in tests/test_check_icml_pages.py, no test reads paper-icml/main*.pdf.
"""

from __future__ import annotations

import re
import subprocess
import sys
import unicodedata
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
ICML = ROOT / "paper-icml"
GENERATED = ROOT / "paper" / "generated"

#: Free-standing acute accents: ACUTE ACCENT and MODIFIER LETTER ACUTE ACCENT.
FREE_ACUTES = "\u00b4\u02ca"
COMBINING_ACUTE = "\u0301"
VOWELS = set("aeiouyAEIOUY")

#: ``\'`` (optionally ``\'{``) directly before a consonant.
ACCENT_ON_CONSONANT = re.compile(r"\\'\{?(?![aeiouyAEIOUY])[A-Za-z]")
#: The ICML-side neutralisation of one generated file.
NEUTRALISED_INPUT = re.compile(
    r"\{\\def\\'\{'\}\\expandafter\\def\\csname @acci\\endcsname\{'\}%?\s*"
    r"\\input\{generated/([\w-]+)\}\}"
)
INPUT = re.compile(r"\\input\{(generated/[\w-]+|sections/[\w-]+|appendix)\}")


def find_stray_acutes(text: str) -> list[str]:
    """Return every whitespace-separated word of ``text`` with a stray acute."""
    hits = []
    for word in text.split():
        if any(ch in word for ch in FREE_ACUTES):
            hits.append(word)
            continue
        decomposed = unicodedata.normalize("NFD", word)
        for i, ch in enumerate(decomposed):
            if ch == COMBINING_ACUTE and (i == 0 or decomposed[i - 1] not in VOWELS):
                hits.append(word)
                break
    return hits


def _strip_comments(tex: str) -> str:
    return "\n".join(re.sub(r"(?<!\\)%.*", "", line) for line in tex.splitlines())


# ---------------------------------------------------------------- detector


@pytest.mark.parametrize(
    "scratch",
    [
        "are in the artifactś per-cell metrics.",  # what the PDF held (precomposed)
        "are in the artifacts\u0301 per-cell metrics.",  # same, decomposed
        "per-cell metrics. \u00b4 \u00b4",  # free-standing, as a viewer shows it
        "artifact\u00b4s",
        "artifact\u02cas",
    ],
)
def test_detector_fails_on_a_stray_acute(scratch: str) -> None:
    assert find_stray_acutes(scratch), scratch


@pytest.mark.parametrize(
    "clean",
    [
        "are in the artifact\u2019s per-cell metrics.",
        "are in the artifact's per-cell metrics.",
        "Fóra, J. and others.",  # real accent on a vowel, from the references
        "Fo\u0301ra",  # same, decomposed
    ],
)
def test_detector_passes_clean_text(clean: str) -> None:
    assert find_stray_acutes(clean) == []


# ---------------------------------------------------------------- sources


def _icml_inputs() -> tuple[dict[Path, str], set[str]]:
    """Every file the ICML build reads by \\input, and the neutralised ones."""
    files: dict[Path, str] = {}
    neutralised: set[str] = set()
    todo = [ICML / "main.tex"]
    while todo:
        path = todo.pop()
        if path in files or not path.exists():
            continue
        tex = _strip_comments(path.read_text(encoding="utf-8"))
        files[path] = tex
        neutralised.update(NEUTRALISED_INPUT.findall(tex))
        for name in INPUT.findall(tex):
            base = GENERATED.parent if name.startswith("generated/") else ICML
            todo.append(base / f"{name}.tex")
    return files, neutralised


def accent_offenders(files: dict[Path, str], neutralised: set[str]) -> list[str]:
    out = []
    for path, tex in files.items():
        if path.parent == GENERATED and path.stem in neutralised:
            continue
        for m in ACCENT_ON_CONSONANT.finditer(tex):
            out.append(f"{path.relative_to(ROOT)}: {tex[max(0, m.start() - 20):m.end() + 5]!r}")
    return out


def test_every_accent_macro_in_icml_inputs_is_neutralised() -> None:
    files, neutralised = _icml_inputs()
    assert GENERATED / "table-outcomes.tex" in files  # the walk reached the generated tables
    assert accent_offenders(files, neutralised) == []


def test_source_check_fails_without_the_neutralisation() -> None:
    files, neutralised = _icml_inputs()
    assert "table-outcomes" in neutralised
    # Drop the ICML-side group: the generated caption's \'s must now be caught.
    offenders = accent_offenders(files, neutralised - {"table-outcomes"})
    if "\\'" in files[GENERATED / "table-outcomes.tex"]:
        assert any("table-outcomes.tex" in o for o in offenders)
    # And a scratch file with the same spelling is caught regardless.
    scratch = {ICML / "sections" / "scratch.tex": r"the artifact\'s per-cell metrics"}
    assert accent_offenders(scratch, set())


def main(argv: list[str]) -> int:
    status = 0
    for pdf in argv:
        text = subprocess.run(
            ["pdftotext", "-enc", "UTF-8", pdf, "-"],
            check=True, capture_output=True, text=True,
        ).stdout
        hits = find_stray_acutes(text)
        print(f"{pdf}: {len(hits)} stray acute accent(s){': ' if hits else ''}"
              + ", ".join(hits))
        status |= bool(hits)
    return status


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
