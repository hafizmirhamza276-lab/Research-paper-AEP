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
PROTOCOL = "paper/sections/04-protocol.tex"
RELATED = "paper/sections/07-related.tex"
EVAL, APPENDIX = "paper/sections/06-evaluation.tex", "paper/appendix.tex"

#: (file, text there now, text to put in its place, words of the complaint)
DEFECTS = {
    # Phase 94: the detection claim carries all four conditions, everywhere.
    "a-abstract-record": (
        ABSTRACT, "a record that stays readable, a read-back", "a read-back",
        "abstract: the detection claim omits a condition (a readable record)"),
    "a-abstract-fresh": (
        ABSTRACT, "a read-back that\nis truthful and fresh", "a read-back that\nis truthful",
        "abstract: the detection claim omits a condition (truthful and fresh"),
    "a-abstract-settled": (
        ABSTRACT, "calls that settle within a known bound, and a", "and a",
        "abstract: the detection claim omits a condition (bounded settlement"),
    "a-abstract-timeline": (
        ABSTRACT, "a single store\ntimeline", "a trusted store",
        "abstract: the detection claim omits a condition (a single store"),
    "a-c1": (
        INTRO, "calls settle within a known bound, and the store keeps a "
        "single timeline", "and calls settle within a known bound",
        "contribution C1: the detection claim omits a condition"),
    "a-section": (
        EVAL, "evidence is truthful and fresh, calls", "evidence is truthful, calls",
        "sec:eval-detection: the detection claim omits a condition"),
    "a-appendix": (
        APPENDIX, r"\emph{Bounded settlement.}", r"\emph{Waiting.}",
        "app:eval-scope: the detection claim omits a condition"),
    "a-narrow-scope-back": (
        APPENDIX, "licensed by the detection result where the four",
        "licensed for record-preserving faults by the detection result where "
        "the four", "given as if it were all of them"),
    "record-loss-scope-dropped": (
        "paper/main.tex", "one machine, one Redis version and a fault",
        "a fault", "the record-loss result is stated without"),
    "record-loss-cost-dropped": (
        INTRO, "AEP sent no call, and so completed none.", "",
        "the record-loss result is stated without"),
    "record-loss-first-collection-dropped": (
        APPENDIX, "This is the second collection of this cell.", "",
        "the record-loss result is stated without"),
    "record-loss-untested-again": (
        APPENDIX, "was registered to test that prediction, and it held",
        "was registered. We have not tested that prediction",
        "but the record-loss cell was run"),
    "b-everywhere": (
        EVAL, "are empty across the matrix", "are empty, everywhere measured",
        "'everywhere measured'"),
    "b-never-substitutes": (
        "paper/sections/08-threats.tex",
        "Without an operator study, we do \\emph{not} show",
        "It never substitutes a silent failure. We do \\emph{not} show",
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
        APPENDIX, "did not measurably reduce harm in a small\npilot",
        "did not measurably reduce harm", "small pilot"),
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
        INTRO, "When the outcome cannot be resolved, it can", "It can",
        "omits a resolved outcome"),
    "h-three-things": (
        INTRO, "it can do one of four things, and",
        "it can do one of four things, exactly three things happen, and",
        "leaves out false success"),
    "h-false-success-undefined": (
        INTRO, r"a \textbf{false success}", "an error",
        "does not define a false success"),
    "h-sketch": (
        APPENDIX, "not applied: that is a false\nsuccess.",
        "not applied: that is a lost\neffect.", "a wrong confirmation"),
    "i-invariant": (
        APPENDIX, r"\emph{No invariant covers a", r"\emph{The model covers a",
        "no invariant covers false success"),
    "j-bound-per-run": (
        EVAL, "\\NegOnlyHOneExposedBoundRun{} per run, our unit, and "
        "\\NegOnlyHOneExposedBound{}", "\\NegOnlyHOneRuleOfThree{}",
        "not per run"),
    "j-exposed-bound-per-run": (
        EVAL, "\\NegOnlyHOneExposedBoundRun{} per run, our unit, and ", "",
        "not per run"),
    "k-who-queries": (
        EVAL, "No baseline does, on any class", "Baselines vary",
        "which systems query the endpoint"),
    "l-one-execution": (
        PROTOCOL, "\\textbf{within one execution\nonly}", "always",
        "within one execution only"),
    "third-barrier": (
        APPENDIX, "the declared ambiguities of crashes before that barrier",
        "one crash point's declared ambiguities", "third barrier"),
    "any-protocol-abstract": (
        ABSTRACT, "We characterize what recovery can conclude for\nfour",
        "We characterize what any protocol can decide for four",
        "'any protocol' claim"),
    "tightness-unnamed-class": (
        INTRO, "A per-class\n      characterization of reachable",
        "The result is tight. A per-class\n      characterization of "
        "reachable", "does not name the class"),
    "no-sound-rule-unbounded": (
        APPENDIX,
        "Hence no sound rule over the same evidence concludes on",
        "Hence no sound rule concludes on", "without the evidence"),
    # Phase 90: the phase-89 overclaims, each put back into the current text.
    "p90-theorem-in-abstract": (
        ABSTRACT, "We characterize what recovery can conclude for\nfour",
        "We give a per-class characterization theorem for four", "not a theorem"),
    "p90-theorem-in-body": (
        PROTOCOL, "extends this to a per-class characterization",
        "extends this to a per-class characterization theorem",
        "not a theorem"),
    "p90-main-contribution": (
        APPENDIX, "The non-trivial content is Propositions~1 and~2, which",
        "It is the paper's main theoretical contribution. The non-trivial "
        "content is Propositions~1 and~2, which",
        "not the main theoretical contribution"),
    "p90-corollaries": (
        PROTOCOL, "for the other classes it follows\n"
        "largely from class definitions",
        "the other classes are corollaries",
        "not from Propositions 1 and 2"),
    "p90-maximal-unqualified": (
        INTRO, "A per-class\n      characterization of reachable",
        "The refuted region is maximal. A per-class\n      characterization of "
        "reachable", "maximality without 'reachable'"),
    "p90-body-not-scoped-to-reachable": (
        PROTOCOL, "of reachable observations,", "of observations,",
        "Section 4.3: the characterization is stated without 'reachable'"),
    "p90-definitions-unsaid-in-c2": (
        INTRO, "three follow largely from the class definitions",
        "three are similar", "stated without 'class definitions'"),
    "p90-part-b-unqualified": (
        APPENDIX, r"For every \emph{reachable} observation",
        "For every observation", "does not quantify over reachable"),
    "p90-definitions-unsaid": (
        APPENDIX, "the result follows largely from\nthe class definitions",
        "the result is proved below", "follow from their definitions"),
    "p90-unreachable-in-proof": (
        APPENDIX, r"For $a_1 \ge a_0 + d$ use Proposition~2",
        r"For $a_1 < a_0$ extend both by a rollback that violates S1. "
        r"For $a_1 \ge a_0 + d$ use Proposition~2",
        "uses an unreachable observation"),
    "p90-fail-closed-as-maximality": (
        APPENDIX, "broken contract, and not part of maximality: we do not",
        "broken contract: we do not", "not separated from maximality"),
    "p90-conflict-undefined": (
        APPENDIX, r"\textsc{conflict} means that the connector found",
        r"\textsc{conflict} arises when the connector found",
        "CONFLICT is used without a definition"),
    "p90-conflict-construction": (
        APPENDIX, "In the applied execution the query\nfails;",
        "In the applied execution the query\nfails by the connector's own "
        "corroboration failure;", "which executions return CONFLICT"),
    "p90-ordering": (
        APPENDIX, "by inclusion of these sets",
        "by inclusion of their decidable regions",
        "verdicts each can soundly reach"),
    "p90-verdict-sets-gone": (
        APPENDIX, "be the set of\nverdicts", "be the collection of\nverdicts",
        "not defined by sets of verdicts"),
    "p90-heading": (
        APPENDIX, r"\paragraph{Proposition 3 (per-class",
        r"\paragraph{Main result (per-class", "not headed 'Proposition 3'"),
    "p90-fail-closed-heading": (
        APPENDIX, r"\paragraph{Unreachable and unspecified observations}", "",
        "no paragraph of their own"),
    "p90-record-case-missing": (
        APPENDIX, r"\textsc{fired-unconfirmed}, written by recovery, either",
        "one written by recovery, either", "no pair of executions"),
    "p90-never-a-copy": (
        APPENDIX, "What it runs of the production code depends on the class.",
        "It runs the production code (never a copy).", "say what is run"),
    "p90-raises-unsaid": (
        APPENDIX, "the classification function raises,",
        "the classification function is not used,", "raises for NO-READBACK"),
    # Phase 91: Propositions 1 and 2, stated in the body as they are proved.
    "p91-proposition-1-not-stated": (
        PROTOCOL, r"\textbf{Proposition 1 (soundness).}", "",
        "cites Proposition 1 and does not state it"),
    "p91-proposition-2-reworded": (
        PROTOCOL, "For every unresolved\nrecord and all values",
        "For all values", "states Proposition 2 in other words"),
    "p91-sketch-incomplete": (
        APPENDIX, "Step~1 of the proof of Proposition~3\n", "the text\n",
        "does not say where the others are"),
    "p91-step-1-circular": (
        APPENDIX, "Nothing is written to $R$ between those two points",
        "By Proposition~2, nothing is written to $R$ between those two points",
        "that would be circular"),
    "p90-brute-force-as-evidence": (
        APPENDIX, "no\nindependent evidence for the proposition",
        "further\nevidence for the proposition", "no independent evidence"),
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
    # Phase 92: the comparison table, and pointers to the appendix.
    "p92-only-aep": (
        RELATED, "evidence-guided recovery~\\cite{zhu2026evidence} also keep",
        "evidence-guided recovery~\\cite{zhu2026evidence} help. Only AEP reports unknown. They keep",
        "only AEP has a property"),
    "p92-dash-unexplained": (
        RELATED,
        '% source evidence: "Its evaluation measures storage latency and lines '
        'of code"\nOlive~\\cite{setty2016olive}\n'
        "  & logs intent with lock & effect in its storage\n"
        "  & exactly-once in scope & latency, code size",
        "% unverified evidence\nOlive~\\cite{setty2016olive}\n"
        "  & logs intent with lock & effect in its storage\n"
        "  & exactly-once in scope & \\nocell",
        "does not say what a dash means"),
    "p92-unverified-cell-filled": (
        RELATED,
        '% source evidence: "a prototype on AWS and Kubernetes, with broker '
        'crashes simulated"\n', "% unverified evidence\n",
        "Execution Broker, evidence: printed 'simulated crashes'"),
    "p93-dash-called-verified": (
        RELATED, "retry needs evidence & simulated crashes",
        "retry needs evidence & ---",
        "Execution Broker, evidence: printed '---'"),
    "p93-two-dashes": (
        RELATED, "& fenced or idempotent\n  & agent may redo &",
        "& \\nocell\n  & \\nocell &",
        "LogAct: 2 dashes; a row with two or more"),
    # Phase 93: who called the endpoint, and names only we know.
    "p93-abstract-scripted-gone": (
        ABSTRACT, "with\nscripted callers, not learned agents; this", "; this",
        "abstract: does not say that the callers are scripted"),
    "p93-abstract-behavior-gone": (
        ABSTRACT, "not learned agents; this measures no agent behavior",
        "not learned agents", "abstract: does not say that no agent behavior"),
    "p93-intro-scripted-gone": (
        INTRO, "uses\nscripted callers, not learned agents, and",
        "uses\nmock endpoints and",
        "introduction: does not say that the callers are scripted"),
    "p93-intro-behavior-gone": (
        INTRO, "not learned agents, and measures no agent behavior",
        "not learned agents", "introduction: does not say that no agent behavior"),
    "p93-we-evaluate-agents": (
        EVAL, "\\subsection{Setup}",
        "We evaluate LLM agents on mock endpoints.\n\n\\subsection{Setup}",
        "reads as if agents were evaluated here"),
    "p93-denial-excuses-only-itself": (
        EVAL, "\\subsection{Setup}",
        "We measure how tool-calling agents behave, which are not learned "
        "agents.\n\n\\subsection{Setup}",
        "reads as if agents were evaluated here"),
    "p93-citation-does-not-excuse-us": (
        EVAL, "\\subsection{Setup}",
        "Like others~\\cite{li2026exactlyonce}, we test agents that retry."
        "\n\n\\subsection{Setup}",
        "reads as if agents were evaluated here"),
    "p93-result-without-a-subject": (
        "paper/sections/08-threats.tex", "\\paragraph{Where the protocol",
        "The agents caused no duplicate in any run.\n\n"
        "\\paragraph{Where the protocol",
        "reads as if agents were evaluated here"),
    "p93-impact-statement": (
        ABSTRACT, "The evaluation uses only mock endpoints; no",
        "The evaluation covers LLM agents on mock endpoints; no",
        "impact statement: reads as if agents were evaluated here"),
    "p93-internal-name": (
        EVAL, "were committed before the data",
        "were committed before the N1 data", "internal name 'N1'"),
    "p92-cell-without-source": (
        RELATED, '% source evidence: "in a simulated fault environment"\n', "",
        "Verified Tool Calls, evidence: no source"),
    "p92-source-not-in-the-paper": (
        RELATED, "reserves certificate nonces before mutation",
        "never retries", "Execution Broker, does: not in app:related"),
    "p92-sources-from-another-work": (
        RELATED, "Rerun harm~\\cite{trofimov2026recovery}",
        "Rerun harm~\\cite{khan2026resume}",
        "no source phrase is in a paragraph that cites khan2026resume"),
    "p92-row-missing": (
        RELATED, "Rerun harm~\\cite{trofimov2026recovery}",
        "Rerun harm~\\cite{khan2026resume}",
        "no row for trofimov2026recovery"),
    "p92-pointers": (
        PROTOCOL, "\\subsection{P1: Fenced state}",
        "See " + "\\cref{app:eval} " * 9 + "\n\\subsection{P1: Fenced state}",
        "the main text points to the appendix"),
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
    text = main.read_text(encoding="utf-8")
    condition = "a record that stays readable, "
    assert condition in text
    main.write_text(text.replace(condition, ""), encoding="utf-8")
    assert any("(a readable record)" in p for p in problems(tree))
    cfg = tree / "formal" / "configs" / "b3-no-barrier-restart.cfg"
    cfg.write_text(cfg.read_text(encoding="utf-8").replace(
        "EXPECT: fail NoLostEffect", "EXPECT: pass"), encoding="utf-8")
    assert not any("(a readable record)" in p for p in problems(tree))


def test_the_agent_study_branch_is_read_as_the_default_build_prints_it() -> None:
    """Version B's sentences are in the source and not in this paper."""
    text = r"a\ifagentstudy{} We evaluate agents.\else{} b\fi{} c \ifagentstudy d\fi"
    assert gate.version_a(text) == "a{} b{} c "
    intro = (PAPER / "sections" / "01-introduction.tex").read_text("utf-8")
    assert "LLM-based callers" in intro
    assert "LLM-based callers" not in gate.version_a(intro)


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


def test_every_removed_overclaim_and_required_phrase_has_a_defect() -> None:
    """No phase-90 rule without a defect above that makes it fire."""
    fired = [str(d[3]) for d in DEFECTS.values()]
    complaints = [why for _, why in gate.REMOVED_OVERCLAIMS]
    complaints += [c for _, c in gate.CHARACTERIZATION_MUST_SAY]
    for complaint in complaints:
        assert any(f in complaint for f in fired), complaint
