"""scripts/check_icml_consistency.py passes today and fails on each defect.

Phase 88. Every rule is shown firing (docs/26 section 3 rule 13) by putting one
sentence of the pre-phase-88 text, or one wrong count, back into a scratch copy
of the sources. The real tree is only read.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import check_icml_consistency as gate  # noqa: E402

PAPER = ROOT / "paper-icml"
GENERATED = ROOT / "paper" / "generated"
FORMAL = ROOT / "formal"

pytestmark = pytest.mark.skipif(
    not (PAPER / "main.tex").is_file(),
    reason="paper-icml/ is not in this tree (review supplement)",
)


@pytest.fixture()
def tree(tmp_path: Path) -> Path:
    (tmp_path / "paper").mkdir()
    shutil.copy(PAPER / "main.tex", tmp_path / "paper" / "main.tex")
    shutil.copy(PAPER / "appendix.tex", tmp_path / "paper" / "appendix.tex")
    shutil.copytree(PAPER / "sections", tmp_path / "paper" / "sections")
    shutil.copytree(GENERATED, tmp_path / "generated")
    shutil.copytree(FORMAL / "configs", tmp_path / "formal" / "configs")
    return tmp_path


def problems(tree: Path) -> list[str]:
    found = gate.run(tree / "paper", tree / "generated", tree / "formal")
    return [p for group in found.values() for p in group]


def test_the_tree_as_committed_passes() -> None:
    assert not [p for g in gate.run(PAPER, GENERATED, FORMAL).values()
                for p in g]


ABSTRACT, INTRO = "paper/main.tex", "paper/sections/01-introduction.tex"
EVAL, APPENDIX = "paper/sections/06-evaluation.tex", "paper/appendix.tex"

#: (file, text there now, text to put in its place, words of the complaint)
DEFECTS = {
    "a-abstract-scope": (
        ABSTRACT, ", for every fault that\nleaves the record readable", "",
        "detection sentence has no scope"),
    "b-everywhere": (
        EVAL, "are empty across the matrix", "are empty, everywhere measured",
        "'everywhere measured'"),
    "b-never-substitutes": (
        "paper/sections/08-threats.tex",
        "across the\nmatrix, no silent failure replaces it",
        "it never substitutes a silent failure for it",
        "never substitutes a silent failure"),
    "b-stale-read-loss-unnamed": (
        EVAL, r"there AEP-full lost \NegOnlyDisagreeUnsound{} effects",
        "there AEP-full lost effects", "does not name the lost effects"),
    "c-residual": (
        EVAL, "The residual's floor is set by the endpoint",
        "The residual is set by the endpoint, not the protocol",
        "set by the endpoint, not the protocol"),
    "d-caption-pooling-pointer": (
        EVAL, r"{\IcmlOutcomesPoolingRef}{\cref{app:eval-setup}}",
        r"{\IcmlOutcomesPoolingRef}{\cref{sec:eval-setup}}", "why the systems pool different"),
    "d-caption-bound-pointer": (
        EVAL, r"{\IcmlOutcomesBoundRef}{\cref{app:eval-zeros}}",
        r"{\IcmlOutcomesBoundRef}{\cref{sec:eval-detection}}", "the bound on the zero counts"),
    "d-ieee-caption": (
        EVAL, r"\newcommand{\IcmlOutcomesPoolingRef}", r"\newcommand{\Unused}",
        "outcomes caption"),
    "e-p-value-in-body": (
        EVAL, r"\BaselineDupHigh{}; AEP-full",
        r"\BaselineDupHigh{} ($p = \BaselineDupMaxP{}$); AEP-full",
        "does not belong in the main text"),
    "e-p-value-undescribed": (
        APPENDIX, "in that descriptive sense only: it is", "and it is",
        None),
    "f-pilot": (
        "paper/sections/07-related.tex", "in a small pilot, no", "no",
        "small pilot"),
    "f-framing": (
        APPENDIX, "the study states that", "the paper's framing is that",
        "'framing'"),
    "g-stale-read-pointer": (
        APPENDIX, r"\cref{app:threats-construct} explains",
        r"\cref{sec:threats} explains", "stale-read knob"),
    "g-pointer-in-words": (
        APPENDIX, r"Referenced from \cref{sec:related}",
        "Referenced from the main paper's related-work section",
        "pointed to in words"),
    "g-duplicate-appendix": (
        APPENDIX, r"\section{RQ4: recovery}",
        "\\section{Why the provably-empty cell is not resolved}\n"
        "Text.\n\n\\section{RQ4: recovery}",
        "two sections with one title"),
    "h-trilemma": (
        INTRO, "When the outcome cannot be resolved,\nexactly", "Exactly",
        "omits a resolved outcome"),
    "third-barrier": (
        APPENDIX, "the declared ambiguities of crashes before that barrier",
        "one crash point's declared ambiguities", "third barrier"),
    "any-protocol-abstract": (
        ABSTRACT, "with a tightness\nresult for the negative-only class.",
        "with a tightness\nresult delimiting what any protocol can decide "
        "per class.",
        "'any protocol' claim"),
    "tightness-unnamed-class": (
        INTRO, "A tightness result for this class shows",
        "A tightness result shows", "does not name the class"),
    "no-sound-rule-unbounded": (
        "paper/sections/04-protocol.tex",
        "no sound rule over the intent record and the aggregate reads can",
        "no sound rule can", "without the evidence"),
    "c3-count": (
        INTRO, "for four of the six", "for five of the six", "C3 says five"),
    "c3-names": (
        INTRO, "(S0, S1, S3 and S5)", "(S0, S1, S2 and S5)", "C3 says"),
    "boundary-table": (
        APPENDIX, "non-monotone aggregate (S1)  & no lost effect",
        "non-monotone aggregate (S1)  & no undetected duplicate",
        "tab:negonly-boundary S1"),
    "modelchecking-table": (
        APPENDIX, "The barrier, plus a restart & no lost effect",
        "The barrier, plus a restart & no undetected duplicate",
        "b3-no-barrier-restart"),
    "expectation-moved": (
        "formal/configs/write-loss.cfg", "EXPECT: fail NoLostEffect",
        "EXPECT: pass", "write-loss.cfg"),
    "mechanism-count": (
        "paper/sections/07-related.tex", "Of the fourteen", "Of the fifteen",
        "supp:tab:related has 14 rows"),
}


@pytest.mark.parametrize("name", DEFECTS)
def test_each_defect_is_caught(tree: Path, name: str) -> None:
    where, now, broken, complaint = DEFECTS[name]
    assert not problems(tree)
    path = tree / where
    text = path.read_text(encoding="utf-8")
    assert text.count(now) == 1, f"{now!r} occurs {text.count(now)} times"
    text = text.replace(now, broken)
    if name == "e-p-value-undescribed":
        # The paragraph says "descriptively" once more; drop that as well.
        assert text.count("we report them descriptively, not") == 1
        text = text.replace("we report them descriptively, not",
                            "we do not report them")
        complaint = "quoted without 'descriptive'"
    path.write_text(text, encoding="utf-8")
    found = problems(tree)
    assert any(complaint in p for p in found), found


def test_the_scope_rules_follow_the_model_and_the_data(tree: Path) -> None:
    """The abstract needs its scope BECAUSE a configuration expects failure."""
    main = tree / ABSTRACT
    main.write_text(main.read_text(encoding="utf-8").replace(
        ", for every fault that\nleaves the record readable", ""),
        encoding="utf-8")
    assert any("no scope" in p for p in problems(tree))
    cfg = tree / "formal" / "configs" / "b3-no-barrier-restart.cfg"
    cfg.write_text(cfg.read_text(encoding="utf-8").replace(
        "EXPECT: fail NoLostEffect", "EXPECT: pass"), encoding="utf-8")
    assert not any("no scope" in p for p in problems(tree))


def test_the_command_line_exit_codes(tree: Path) -> None:
    command = [sys.executable, str(ROOT / "scripts/check_icml_consistency.py"),
               "--paper", str(tree / "paper"),
               "--generated", str(tree / "generated"),
               "--formal", str(tree / "formal")]
    assert subprocess.run(command, capture_output=True).returncode == 0
    path = tree / EVAL
    path.write_text(path.read_text(encoding="utf-8").replace(
        "across the matrix}", "everywhere measured}"), encoding="utf-8")
    failed = subprocess.run(command, capture_output=True, text=True)
    assert failed.returncode == 1
    assert "everywhere measured" in failed.stdout


@pytest.mark.parametrize("script", ["build_icml_paper.sh",
                                    "check_icml_submission_ready.sh"])
def test_the_gate_is_wired_in(script: str) -> None:
    text = (ROOT / "scripts" / script).read_text(encoding="utf-8")
    code = "\n".join(line for line in text.splitlines()
                     if not line.lstrip().startswith("#"))
    assert "scripts/check_icml_consistency.py" in code
