r"""Fail when the ICML body, its appendix and the formal model disagree.

Phase 88. The phase-87 scouting report listed sentences a reviewer could quote
against each other: a claim stated without its scope in one place and with it
in another, a pointer to a section whose content had moved to the appendix, a
"per class" result where one class is proved. LaTeX, the number gates and the
figure gates are all silent about these, because each sentence is well formed
and each number is right. This gate reads the SOURCES (abstract, sections,
appendix, the generated macros and ``formal/configs/*.cfg``) and holds each of
those claims to the thing that decides it.

Three kinds of check:

* **claims** -- a sentence that makes a scoped claim must carry its scope.
  Where a frozen value or a TLC expectation is what makes the scope necessary,
  the check reads that value and applies only while it holds.
* **pointers** -- "X explains Y" must point at a block that contains Y. Each
  entry of ``POINTERS`` names the sentence and a pattern the target must
  contain; the target is found by its label.
* **counts and model** -- the tables of configurations that must fail, and the
  list of assumptions in contribution C3, against the ``EXPECT`` lines.
* **comparison** -- each printed cell of tab:comparison quotes the text that
  supports it, and each cell without support says so and prints no claim.
* **callers** -- the evaluation's callers are scripted. The abstract and the
  introduction must say so, and no sentence of the main text may read as if we
  had evaluated learned agents (phase 93).

What it does not do: it does not decide whether a sentence is true, and it
does not cover claims that depend on facts outside the repository.

Usage:
    python scripts/check_icml_consistency.py
    python scripts/check_icml_consistency.py --paper DIR --generated DIR \
        --formal DIR        # e.g. a scratch copy, or an extracted old tree
"""

from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

#: TLC invariant -> the words the paper's tables use for it.
INVARIANT_WORDS = {
    "P1_VersionMonotone": "P1 monotonicity",
    "NoLostEffect": "no lost effect",
    "NoUndetectedDuplicate": "no undetected duplicate",
    "S3_BaselineDurableBeforeDispatch": "baseline durable before dispatch",
}
#: The negative-only class's boundary configurations, by assumption removed.
BOUNDARY_CONFIGS = {
    "S0": "negative-only-wrong-aggregate",
    "S1": "negative-only-nonmonotone",
    "S3": "negative-only-no-barrier",
    "S5": "negative-only-stale",
}
NUMBER_WORDS = {
    "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
    "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12,
    "thirteen": 13, "fourteen": 14, "fifteen": 15, "sixteen": 16,
    "seventeen": 17, "eighteen": 18, "nineteen": 19, "twenty": 20,
}

#: (name, pattern of the pointing sentence with the label list as group 1,
#: pattern at least one target block must contain).
_REF = r"\\[Cc]ref\{([^}]*)\}"
POINTERS: tuple[tuple[str, str, str], ...] = (
    ("Table 1 caption: why the systems pool different crash points",
     r"crash points, for the reasons in " + _REF,
     r"excluded from every pooled baseline rate"),
    ("Table 1 caption: the bound on the zero counts",
     r"bound on the zero counts is in " + _REF,
     r"\\AblationZeroUpperRun"),
    ("RQ1: AEP-full's bound beside the baseline rates",
     r"\\AblationZeroExactRun\{\}\\% \(" + _REF,
     r"\\AblationZeroExactRun"),
    ("RQ1: the lost effects under stale reads",
     r"\\NegOnlyDisagreeUnsound\{\} effects over all stale-read runs \(" + _REF,
     r"\\NegOnlyDisagreeUnsound"),
    ("RQ1: what the rate above the floor depends on",
     r"the rate above that floor also depends.*?" + _REF,
     r"The rate depends on the protocol and on when the kill lands"),
    ("N1 design: why the stale-read knob is safe on a_0",
     r"\(" + _REF + r" explains why this is safe and inert",
     r"at \$\\rho=0\$ it is inert"),
    ("comparison table: the subsections that are its rows in prose",
     r"three subsections of " + _REF + r" are this table's rows",
     r"The three subsections below are the three questions"),
    ("comparison table caption: the three questions",
     r"organized by the three questions of " + _REF,
     r"The three subsections below are the three questions"),
    ("third barrier: where the negative result is stated",
     _REF + r" reports the negative result",
     r"unresolvable from the store"),
    ("crash-point table: what was delivered instead",
     _REF + r" states what was delivered instead",
     r"What was delivered at"),
    ("re-collected crash point: the watchdog delivery",
     _REF + r" records that the five baselines'",
     r"watchdog"),
    ("related work: the engine's rates and bounds",
     _REF + r" reports the rates, what produced them",
     r"Four things bound this"),
    ("threats: the production engine run",
     _REF + r" reports the production engine run",
     r"Four things bound this"),
    ("recovery latency as a cost of the timing gate",
     _REF + r" records that as a cost of the gate",
     r"recovery-latency distributions are not reported"),
    ("the reconciliation delay's counterexample",
     r"\\TlcStepsNoReconcileDelay\{\} steps \(" + _REF,
     r"The reconciliation delay"),
    ("the four-session design that rejects",
     _REF + r" reports the same design rejecting",
     r"same design rejects under the \$t\$-analysis"),
    ("matrix coverage headline",
     _REF + r" states the headline coverage",
     r"\\MatrixPlanRuns"),
    ("measurement incidents, one sentence each",
     _REF + r" states each of these in one",
     r"merged stale event shards"),
    ("the traces reproduced from the harness",
     _REF + r" reproduces failures in baselines",
     r"Trace 1"),
)

#: Followed when present, not required: the IEEE caption's own pointers, which
#: are right in paper/ and wrong here, so this tree may not carry them back in.
OPTIONAL_POINTERS: tuple[tuple[str, str, str], ...] = (
    ("outcomes caption: 'says why' the pooling differs",
     _REF + r" says why", r"excluded from every pooled baseline rate"),
    ("outcomes caption: where the zero-event bound is",
     _REF + r" puts both zero-event rates in", r"\\AblationZeroUpperRun"),
)


@dataclass(frozen=True)
class Condition:
    """One condition of the detection claim and what makes it necessary."""

    name: str
    pattern: str
    why: str
    config: str = ""        # a TLC configuration that must fail without it
    macro: str = ""         # or a generated count that must be positive

    def applies(self, src: "Sources") -> bool:
        if self.config:
            return src.expect.get(self.config, ("", ""))[0] == "fail"
        return as_int(src, self.macro) > 0


DETECTION_CONDITIONS = (
    Condition("a readable record",
              r"record (?:that )?stays readable|\\emph\{A readable record",
              "b3-no-barrier-restart.cfg must fail",
              config="b3-no-barrier-restart"),
    Condition("truthful and fresh evidence", r"truthful and fresh",
              r"\NegOnlyDisagreeUnsound > 0", macro="NegOnlyDisagreeUnsound"),
    Condition("bounded settlement",
              r"settle within a known bound|\\emph\{Bounded settlement",
              "no-reconcile-delay.cfg must fail", config="no-reconcile-delay"),
    Condition("a single store timeline", r"single (?:store )?timeline",
              "aof-rewind.cfg must fail", config="aof-rewind"),
)
#: The scopes the paper used before phase 94, each naming one condition of four.
NARROW_DETECTION_SCOPE = (
    r"(?:for )?every fault that leaves the record readable"
    r"|wherever the record (?:stays readable|survives)"
    r"|where the record survives|record-preserving faults")

_HEADING = re.compile(r"\\(section|subsection|subsubsection)\*?\{")
_LEVEL = {"section": 1, "subsection": 2, "subsubsection": 3}


def strip_comments(text: str) -> str:
    """Drop whole-line and trailing comments, keep every other newline."""
    text = re.sub(r"(?m)^[ \t]*%.*\n?", "", text)
    return re.sub(r"(?<!\\)%.*", "", text)


def flat(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def sentences(text: str) -> list[str]:
    """Split flattened prose. A bold lead-in ending in '.}' ends a sentence."""
    return [s for s in re.split(r"(?<=[.;!?])\}?\s+(?=[\\A-Z$`(])", flat(text))
            if s]


def paragraphs(text: str) -> list[str]:
    return [flat(p) for p in re.split(r"\n\s*\n", text) if p.strip()]


def select_branch(text: str, sources: str) -> str:
    r"""A generated file as THIS tree typesets it.

    ``table-outcomes.tex`` carries an IEEE and an ICML caption and picks by
    ``\ifdefined\Icml...``; the ICML pointers are macros the sections define.
    """
    defined = dict(re.findall(
        r"(?m)^\\newcommand\{\\(Icml\w+)\}\{(.*)\}\s*$", sources))

    def pick(m: re.Match[str]) -> str:
        wanted = m.group(2) is None          # no \else: kept when defined
        return m.group(3) if (m.group(1) in defined) == wanted else ""

    text = re.sub(r"(?s)\\ifdefined\\(Icml\w+)(\\else)?(.*?)\\fi\b", pick, text)
    for name, value in defined.items():
        text = text.replace(f"\\{name}{{}}", value)
    return text


@dataclass
class Sources:
    files: dict[str, str]                 # comment-free, by display name
    raw: dict[str, str]                   # with comments
    macros: dict[str, str]
    expect: dict[str, tuple[str, str]]    # config -> (pass|fail, property)
    problems: list[str] = field(default_factory=list)

    def all_text(self) -> str:
        return "\n\n".join(self.files.values())


def load(paper: Path, generated: Path, formal: Path) -> Sources:
    raw: dict[str, str] = {}
    main = (paper / "main.tex").read_text(encoding="utf-8")
    found = re.search(r"(?ms)^\\begin\{abstract\}(.*?)^\\end\{abstract\}", main)
    if not found:
        raise SystemExit("check_icml_consistency: no abstract in main.tex")
    raw["abstract"] = found.group(1)
    # Phase 110: the AI Disclosure Statement follows the Impact Statement. It
    # is read under its own name, so the overclaim checks see it, but it is not
    # main text: check_callers would read "agents wrote ... tests" as a claim
    # that agents were measured.
    impact = re.search(r"(?s)\\section\*\{Impact Statement\}(.*?)"
                       r"(?=\\section\*\{AI Disclosure Statement\}"
                       r"|\\bibliographystyle)", main)
    if impact:
        raw["impact statement"] = impact.group(1)
    disclosure = re.search(r"(?s)\\section\*\{AI Disclosure Statement\}(.*?)"
                           r"\\bibliographystyle", main)
    if disclosure:
        raw["ai disclosure"] = disclosure.group(1)
    for path in sorted((paper / "sections").glob("*.tex")):
        raw[f"sections/{path.name}"] = path.read_text(encoding="utf-8")
    raw["appendix.tex"] = (paper / "appendix.tex").read_text(encoding="utf-8")
    # The generated tables the paper really inputs, and no others.
    for text in list(raw.values()):
        for stem in re.findall(r"\\input\{generated/([\w-]+)\}",
                               strip_comments(text)):
            path = generated / f"{stem}.tex"
            if path.is_file():
                raw[f"generated/{stem}.tex"] = select_branch(
                    path.read_text(encoding="utf-8"), "\n".join(raw.values()))

    macros: dict[str, str] = {}
    for name in ("numbers.tex", "numbers-n1.tex"):
        macros.update(re.findall(
            r"(?m)^\\newcommand\{\\([A-Za-z]+)\}\{(.*)\}\s*$",
            (generated / name).read_text(encoding="utf-8")))

    expect: dict[str, tuple[str, str]] = {}
    for path in sorted((formal / "configs").glob("*.cfg")):
        first = path.read_text(encoding="utf-8").splitlines()[0]
        m = re.match(r"\\\* EXPECT: (pass|fail)\s*(\S*)", first)
        if not m:
            raise SystemExit(f"check_icml_consistency: {path} has no EXPECT")
        expect[path.stem] = (m.group(1), m.group(2))
    if not expect:
        raise SystemExit(f"check_icml_consistency: no configs under {formal}")
    return Sources({k: strip_comments(v) for k, v in raw.items()}, raw, macros,
                   expect)


def block(src: Sources, label: str) -> str | None:
    """The text a reader finds at ``label``: its float, or its section."""
    needle = rf"\label{{{label}}}"
    for text in src.files.values():
        at = text.find(needle)
        if at < 0:
            continue
        for env in re.finditer(
            r"\\begin\{((?:table|figure)\*?)\}.*?\\end\{\1\}", text, re.S
        ):
            if env.start() <= at < env.end():
                return env.group(0)
        heads = [m for m in _HEADING.finditer(text) if m.start() < at]
        if not heads:
            return text
        level = _LEVEL[heads[-1].group(1)]
        end = next(
            (m.start() for m in _HEADING.finditer(text)
             if m.start() > at and _LEVEL[m.group(1)] <= level), len(text))
        return text[heads[-1].start():end]
    return None


def as_int(src: Sources, macro: str) -> int:
    if macro not in src.macros:
        raise SystemExit(f"check_icml_consistency: \\{macro} is not generated")
    return int(src.macros[macro].replace(r"\,", ""))


# ------------------------------------------------------------------ claims


def check_claims(src: Sources) -> None:
    bad = src.problems.append

    # (a) The detection claim needs four conditions (phase 94). Each is required
    # only while the model or the data show that detection fails without it.
    needed = [c for c in DETECTION_CONDITIONS if c.applies(src)]
    abstract = re.search(r"\\emph\{Detection\}.*?\\emph\{Prevention\}",
                         flat(src.files["abstract"]))
    c1 = re.search(r"\\item\[\\textbf\{C1\}\].*?\\item\[\\textbf\{C2\}\]",
                   flat(src.files["sections/01-introduction.tex"]))
    for where, text in (
        ("abstract", abstract.group(0) if abstract else None),
        ("contribution C1", c1.group(0) if c1 else None),
        ("sec:eval-detection", block(src, "sec:eval-detection")),
        ("app:eval-scope", block(src, "app:eval-scope")),
    ):
        if text is None:
            bad(f"{where}: the detection claim is missing")
            continue
        for condition in needed:
            if not re.search(condition.pattern, flat(text), re.I):
                bad(f"{where}: the detection claim omits a condition "
                    f"({condition.name}), but {condition.why}")
    if needed:
        for name, text in src.files.items():
            for m in re.finditer(NARROW_DETECTION_SCOPE, flat(text), re.I):
                bad(f"{name}: {m.group(0)!r} is one of the detection claim's "
                    "conditions given as if it were all of them")

    # (b) AEP-full loses effects under stale reads, so no unscoped 'never'.
    if as_int(src, "NegOnlyDisagreeUnsound") > 0:
        for name, text in src.files.items():
            for phrase in (r"everywhere measured",
                           r"never substitutes a silent failure"):
                if re.search(phrase, flat(text)):
                    bad(f"{name}: '{phrase}' contradicts "
                        r"\NegOnlyDisagreeUnsound > 0")
        rq1 = [p for p in paragraphs(src.files["sections/06-evaluation.tex"])
               if "two silent columns" in p]
        if not any(r"\NegOnlyDisagreeUnsound" in p for p in rq1):
            bad("RQ1: the 'two silent columns' paragraph does not name the "
                r"lost effects under stale reads (\NegOnlyDisagreeUnsound)")

    # (c) The residual depends on the protocol as well as the endpoint.
    for name, text in src.files.items():
        if re.search(r"set by the endpoint, not the protocol", flat(text)):
            bad(f"{name}: 'set by the endpoint, not the protocol' contradicts "
                "the ambiguities that reading the authorization would settle")

    # (e) An execution-level p-value is descriptive wherever it is quoted.
    for name, text in src.files.items():
        for para in paragraphs(text):
            if r"\BaselineDupMaxP" not in para:
                continue
            if name.startswith("sections/"):
                bad(f"{name}: \\BaselineDupMaxP is an execution-level test and "
                    "does not belong in the main text")
            elif "descriptive" not in para:
                bad(f"{name}: \\BaselineDupMaxP quoted without 'descriptive'")

    # (f) The two studies described the same way in body and appendix.
    for name, text in src.files.items():
        for para in paragraphs(text):
            for sentence in re.split(r"(?<=[.;])\s", para):
                if "trofimov2026recovery" in sentence \
                        and re.search(r"operation identifiers", sentence) \
                        and "pilot" not in sentence:
                    bad(f"{name}: the operation-identifier result is quoted "
                        "without saying it comes from a small pilot")
            if "li2026exactlyonce" in para and "framing" in para:
                bad(f"{name}: a result of li2026exactlyonce is called a "
                    "'framing'")

    # (h) The trilemma holds only for an outcome that cannot be resolved, and a
    # wrong guess has three silent forms, not two (phase 94).
    intro = flat(src.files["sections/01-introduction.tex"])
    if re.search(r"exactly three things", intro, re.I):
        bad("introduction: 'exactly three things' leaves out false success")
    choice = [s for s in sentences(intro) if "one of four things" in s]
    if not choice:
        bad("introduction: the trilemma sentence is missing")
    for sentence in choice:
        if "cannot be resolved" not in sentence:
            bad("introduction: 'one of four things' omits a resolved outcome")
    for word, pattern in (
        ("a false success", r"\\textbf\{false success\}"),
        ("an undetected duplicate", r"\\undetdup"),
        ("a lost effect", r"\\lostfx"),
        ("a declared ambiguity", r"\\declamb"),
    ):
        if not re.search(pattern, intro):
            bad(f"introduction: the trilemma does not define {word}")
    sketch = re.search(r"\\emph\{Proof sketch\.\}.*?\\hfill\$\\square\$",
                       flat(src.files["appendix.tex"]))
    if sketch and not re.search(r"confirms errs[^.]*not applied: that is a "
                                r"false success", sketch.group(0)):
        bad("appendix: the proof sketch of Proposition 2 does not call a wrong "
            "confirmation a false success")

    # (i) The model has no invariant for false success, and the paper says so.
    if not any("FalseSuccess" in prop for _, prop in src.expect.values()) \
            and "No invariant covers a false success" not in flat(
                src.files["appendix.tex"]).replace("}", ""):
        bad("appendix: it does not say that no invariant covers false success")

    # (j) A bound per execution is not the bound per run, which is the unit.
    for name, text in src.files.items():
        for para in paragraphs(text):
            for per_execution, per_run in (
                    (r"\NegOnlyHOneRuleOfThree{}", r"\NegOnlyHOneRuleOfThreeRun{}"),
                    # Phase 110: over the executions that could show an error.
                    (r"\NegOnlyHOneExposedBound{}",
                     r"\NegOnlyHOneExposedBoundRun{}")):
                if per_execution in para and per_run not in para:
                    bad(f"{name}: H1's bound is given per execution and not "
                        "per run")

    # (k) Which systems ask the endpoint decides how to read the auth column.
    # Phase 108: two baselines were added later, and one of them does ask.
    setup = flat(block(src, "sec:eval-setup") or "")
    if not re.search(r"There only AEP-full and B3 query the endpoint\. No "
                     r"baseline does, on any class.*B4c and B4r ran later "
                     r"\(\\cref\{sec:eval-closer\}\), and B4cr after them",
                     setup):
        bad("sec:eval-setup: it does not say which systems query the endpoint")

    # (l) The re-entry rule is per execution.
    p2 = flat(block(src, "sec:p2") or "")
    if "within one execution only" not in p2.replace("}", ""):
        bad("sec:p2: it does not say that re-dispatch is blocked within one "
            "execution only")

    # Third barrier: it covers every crash point before it, not one.
    if "one crash point's declared ambiguities" in flat(
            src.files["appendix.tex"]):
        bad("appendix: a third barrier is priced as converting one crash "
            "point's ambiguities; it covers every crash before it")


def check_tightness(src: Sources) -> None:
    """Rank 3, wording only: claims exactly as wide as Proposition 2."""
    bad = src.problems.append
    for name, text in src.files.items():
        for sentence in sentences(text):
            if re.search(r"\bany protocol\b", sentence):
                bad(f"{name}: 'any protocol' claim; Proposition 2 covers rules "
                    f"over one class's evidence: {sentence[:90]!r}")
            if re.search(r"\btight(ness)?\b", sentence) and not re.search(
                r"negative-only|Proposition|th(?:is|at) class", sentence
            ):
                bad(f"{name}: a tightness claim that does not name the class "
                    f"it is proved for: {sentence[:90]!r}")
            if "no sound rule" in sentence and not re.search(
                r"same evidence|aggregate reads", sentence
            ):
                bad(f"{name}: 'no sound rule' without the evidence the rule "
                    f"may read: {sentence[:90]!r}")


def check_theorem_class_list(src: Sources) -> None:
    """Phase 89: the per-class characterization names every capability
    tab:capabilities lists, and no others.  Its four classes are the enum values
    ``scripts/check_capability_tightness.CLASS_NAMES`` exports, which the
    runtime also enforces; here we hold the paper's prose to the same set.
    """
    bad = src.problems.append
    # Resolve the class list the way the brute-force gate does, so the paper
    # cannot drift from the enum.  Add scripts/ to sys.path so a plain import
    # picks up the sibling module; the inline import keeps the dependency
    # local to this check rather than at module import time.
    scripts_dir = str(ROOT / "scripts")
    if scripts_dir not in sys.path:
        sys.path.insert(0, scripts_dir)
    import check_capability_tightness  # type: ignore
    expected = set(check_capability_tightness.CLASS_NAMES)

    # tab:capabilities is the appendix's class table.  Pull the first column
    # of each row; the ``\textsc{...}`` class name is the canonical form the
    # paper uses.  The paper writes \textsc{authoritative} \textsc{readback}
    # as two commands, and \textsc{positive-only} with a hyphen; both need
    # to normalise to the enum spelling POSITIVE_ONLY_READBACK.
    table = block(src, "tab:capabilities") or ""
    rows = _rows(table) if table else []
    name_pattern = re.compile(r"\\textsc\{([a-z0-9\s-]+)\}", re.I)
    canonical: set[str] = {
        "AUTHORITATIVE_READBACK",
        "POSITIVE_ONLY_READBACK",
        "NEGATIVE_ONLY_READBACK",
        "NO_READBACK",
    }
    normalised: set[str] = set()
    for row in rows:
        left = row.split("&", 1)[0]
        pieces = [p.upper().replace("-", "_") for p in name_pattern.findall(left)]
        if not pieces:
            continue
        joined = "_".join(pieces)
        if not joined.endswith("_READBACK"):
            joined += "_READBACK"
        if joined in canonical:
            normalised.add(joined)
    if normalised != expected:
        bad(f"tab:capabilities lists {sorted(normalised)}; "
            f"scripts/check_capability_tightness exports {sorted(expected)}")

    # Characterization block: it must name each of the four classes.
    theorem = block(src, "supp:theorem") or ""
    if not theorem:
        bad("supp:theorem: the capability characterization block is missing")
        return
    theorem_flat = flat(theorem).upper()
    wanted_mentions = {
        "AUTHORITATIVE": "AUTHORITATIVE",
        "POSITIVE_ONLY_READBACK": "POSITIVE-ONLY",
        "NEGATIVE_ONLY_READBACK": "NEGATIVE-ONLY-READBACK",
        "NO_READBACK": "NO-READBACK",
    }
    for enum_name, display in wanted_mentions.items():
        if display not in theorem_flat:
            bad(f"supp:theorem: the characterization does not mention the "
                f"{enum_name} class (looked for {display!r})")


#: Phase 90. Wordings of the phase-89 text that claimed more than is proved.
#: (pattern, why it is wrong); matched on flattened text, any case.
REMOVED_OVERCLAIMS: tuple[tuple[str, str], ...] = (
    (r"characteri[sz]ation\W+theorem|theorem\W+(?:per-class|capability)"
     r"|per-class\W+theorem|(?:textbf|paragraph)\{theorem",
     "the per-class characterization is a proposition, not a theorem"),
    (r"main theoretical contribution",
     "the characterization is not the main theoretical contribution"),
    (r"corollar(?:y|ies)",
     "the other three classes follow from the class definitions, not from "
     "Propositions 1 and 2"),
    (r"inclusion of (?:their )?decidable regions|by decidable region",
     "the classes read different evidence; order them by the verdicts each "
     "can soundly reach"),
    (r"corroboration failure",
     "the connector contract does not say which executions return CONFLICT"),
    (r"never a copy|imports the production classification function directly",
     "the classification function raises for NO-READBACK; say what is run"),
)
#: What the characterization block must say: (pattern, complaint).
CHARACTERIZATION_MUST_SAY: tuple[tuple[str, str], ...] = (
    (r"\\paragraph\{Proposition 3 ",
     "the statement is not headed 'Proposition 3'"),
    (r"every \\emph\{reachable\} observation",
     "part (b) does not quantify over reachable observations"),
    (r"follows largely from the class definitions",
     "it does not say that three classes follow from their definitions"),
    (r"\\paragraph\{Unreachable and unspecified observations\}",
     "the fail-closed cases have no paragraph of their own"),
    (r"design property[^.]*not part of (?:the )?maximality",
     "fail-closed handling is not separated from maximality"),
    (r"\\textsc\{conflict\} means", "CONFLICT is used without a definition"),
    (r"set of verdicts", "the ordering is not defined by sets of verdicts"),
    (r"no independent evidence for the proposition",
     "it does not say the brute force is no independent evidence"),
    (r"classification function raises",
     "it does not say the classification function raises for NO-READBACK"),
)


def check_characterization(src: Sources) -> None:
    """Phase 90: the characterization claims what is proved and no more."""
    bad = src.problems.append
    for name, text in src.files.items():
        prose = flat(text)
        for pattern, why in REMOVED_OVERCLAIMS:
            for m in re.finditer(pattern, prose, re.I):
                bad(f"{name}: {m.group(0)!r}: {why}")
        # Maximality holds over reachable observations, wherever it is stated.
        for sentence in sentences(text):
            if re.search(r"region is maximal", sentence) \
                    and "reachable" not in sentence:
                bad(f"{name}: maximality without 'reachable': "
                    f"{sentence[:90]!r}")

    body = flat(block(src, "supp:theorem") or "")
    if not body:
        bad("supp:theorem: the characterization block is missing")
        return
    for pattern, complaint in CHARACTERIZATION_MUST_SAY:
        if not re.search(pattern, body):
            bad(f"supp:theorem: {complaint}")
    # The maximality proof may not lean on an execution that breaks an
    # assumption: those observations belong to the fail-closed paragraph.
    proof = re.search(r"\\paragraph\{Proof.*?(?=\\paragraph\{|$)", body)
    if not proof:
        bad("supp:theorem: no paragraph headed 'Proof'")
    else:
        if m := re.search(r"violates S\d|misrouted|only as a defect|a_1 < a_0",
                          proof.group(0)):
            bad(f"supp:theorem: the proof uses an unreachable observation: "
                f"{m.group(0)!r}")
        # Both executions for every record recovery runs on, by how it arose.
        for case in (r"\textsc{about-to-fire}: the worker",
                     r"\textsc{fired-unconfirmed}, written by the worker",
                     r"\textsc{fired-unconfirmed}, written by recovery"):
            if case not in proof.group(0):
                bad(f"supp:theorem: the proof gives no pair of executions for "
                    f"the record {case!r}")

    # Both short statements carry the same two qualifications.
    for name, where in (
        ("contribution C2", "sections/01-introduction.tex"),
        ("Section 4.3", "sections/04-protocol.tex"),
    ):
        hits = [p for p in paragraphs(src.files[where])
                if "per-class characterization" in p]
        if not hits:
            bad(f"{name}: the per-class characterization is missing")
        for para in hits:
            for need in ("reachable", "class definitions", "same evidence"):
                if need not in para:
                    bad(f"{name}: the characterization is stated without "
                        f"{need!r}")


def _proposition(text: str, number: int) -> str | None:
    """The emphasized statement of ``Proposition <number>``, flattened."""
    m = re.search(rf"\\textbf\{{Proposition {number} \([a-z]+\)\.\}} "
                  r"\\emph\{((?:[^{}]|\{(?:[^{}]|\{[^{}]*\})*\})*)\}", flat(text))
    return m.group(1) if m else None


def check_propositions(src: Sources) -> None:
    """Phase 91: Propositions 1 and 2 are cited in the body, so the body states
    them, in the words that are proved; and the proof of Proposition 2 is
    complete without being circular."""
    bad = src.problems.append
    appendix = src.files["appendix.tex"]
    for number in (1, 2):
        proved = _proposition(appendix, number)
        stated = _proposition(src.files["sections/04-protocol.tex"], number)
        if proved is None:
            bad(f"appendix: Proposition {number} has no statement")
        elif stated is None:
            bad(f"Section 4.3 cites Proposition {number} and does not state it")
        elif stated != proved:
            bad(f"Section 4.3 states Proposition {number} in other words than "
                "the appendix proves it")

    text = flat(appendix)
    sketch = re.search(r"\\emph\{Proof sketch\.\}.*?\\hfill\$\\square\$", text)
    if not sketch or not re.search(
            r"Step~1 of the proof of Proposition~3", sketch.group(0)):
        bad("appendix: the proof sketch of Proposition 2 covers two ways an "
            "unresolved record arises and does not say where the others are")
    step = re.search(r"\\emph\{Step 1: the record\.\}(.*?)\\end\{itemize\}", text)
    if not step:
        bad("supp:theorem: Step 1 of the proof was not found")
    elif "Proposition" in step.group(1):
        bad("supp:theorem: Step 1 argues from a proposition; the proof of "
            "Proposition 2 uses Step 1, so that would be circular")


# ---------------------------------------------------------------- pointers


def check_pointers(src: Sources) -> None:
    bad = src.problems.append
    corpus = {k: flat(v) for k, v in src.files.items()}
    for name, source, anchor in POINTERS + OPTIONAL_POINTERS:
        hits = [m for text in corpus.values()
                for m in re.finditer(source, text, re.I)]
        if not hits and (name, source, anchor) in POINTERS:
            bad(f"pointer '{name}': the pointing sentence was not found")
        for m in hits:
            labels = [s.strip() for s in m.group(1).split(",")]
            blocks = [flat(b) for b in (block(src, x) for x in labels) if b]
            if not any(re.search(anchor, b) for b in blocks):
                bad(f"pointer '{name}': {', '.join(labels)} does not contain "
                    f"/{anchor}/")

    # One PDF: a pointer is a \cref, which the build resolves, and never a
    # section named in words, which nothing resolves.
    for m in re.finditer(
        r"(?:main )?paper's (?:[\w-]+ ){0,2}(?:sub)?section",
        corpus["appendix.tex"], re.I,
    ):
        bad(f"appendix: a section is pointed to in words: {m.group(0)!r}")

    # Two appendices that say the same thing carry the same title.
    titles = [flat(t).lower() for t in re.findall(
        r"\\section\{((?:[^{}]|\{[^{}]*\})*)\}", src.files["appendix.tex"])]
    for i, first in enumerate(titles):
        for second in titles[i + 1:]:
            if first.startswith(second) or second.startswith(first):
                bad(f"appendix: two sections with one title: {second!r}")


# ------------------------------------------------------- counts and model


def _rows(env: str) -> list[str]:
    body = env[env.index(r"\midrule"):env.index(r"\bottomrule")]
    return [r for r in body.split(r"\\") if "&" in r]


def check_model(src: Sources) -> None:
    bad = src.problems.append
    raw = src.raw["appendix.tex"]

    # tab:modelchecking: each row names its .cfg in a trailing comment.
    env = next((e for e in re.findall(
        r"\\begin\{table\}.*?\\end\{table\}", raw, re.S)
        if r"\label{tab:modelchecking}" in e), "")
    rows = re.findall(r"(?m)^([^%\n]*&[^\n]*?\\\\)\s*%\s*([\w-]+)\.cfg", env)
    if not rows:
        bad("tab:modelchecking: no row names its configuration")
    for row, config in rows:
        verdict, prop = src.expect.get(config, ("missing", ""))
        words = INVARIANT_WORDS.get(prop, prop)
        if verdict != "fail" or words not in flat(row):
            bad(f"tab:modelchecking: {config}.cfg is '{verdict} {prop}', the "
                f"row says {flat(row)[:80]!r}")

    # tab:negonly-boundary and C3's list of assumptions.
    env = block(src, "tab:negonly-boundary") or ""
    listed: dict[str, str] = {}
    for row in _rows(env) if env else []:
        m = re.search(r"\((S\d)\)", row)
        if m:
            listed[m.group(1)] = flat(row.split("&")[1])
    if set(listed) != set(BOUNDARY_CONFIGS):
        bad(f"tab:negonly-boundary lists {sorted(listed)}, formal/configs has "
            f"{sorted(BOUNDARY_CONFIGS)}")
    for assumption, words in listed.items():
        config = BOUNDARY_CONFIGS.get(assumption, "")
        verdict, prop = src.expect.get(config, ("missing", ""))
        if verdict != "fail" or words != INVARIANT_WORDS.get(prop):
            bad(f"tab:negonly-boundary {assumption}: {config}.cfg is "
                f"'{verdict} {prop}', the row says {words!r}")
    intro = flat(src.files["sections/01-introduction.tex"])
    m = re.search(r"boundary configurations for (\w+) of the six assumptions "
                  r"\(([^)]*)\)", intro)
    if not m:
        bad("C3: the sentence on the boundary configurations is missing")
    else:
        names = set(re.findall(r"S\d", m.group(2)))
        if names != set(BOUNDARY_CONFIGS) \
                or NUMBER_WORDS.get(m.group(1)) != len(BOUNDARY_CONFIGS):
            bad(f"C3 says {m.group(1)} ({m.group(2)}); formal/configs has "
                f"{sorted(BOUNDARY_CONFIGS)}")


# ------------------------------------------- comparison table and pointers

COLUMNS = ("does", "needs", "unknown", "evidence")
#: What an unestablished cell prints.
DASHES = (r"\nocell", "---")
#: References from the main text to a label in the appendix. 77 before phase 92.
POINTER_BUDGET = 48


def check_comparison(src: Sources) -> None:
    r"""Phase 92: every printed cell of tab:comparison quotes its support.

    The support is a phrase of ``app:related``, and one phrase of each row must
    be in a paragraph that cites the row's work. A cell without support prints
    \nocell and is declared ``unverified``; the caption must then say what a dash
    means, and a row with two of them belongs in the appendix (phase 93). The old
    sentence, which singled AEP out over a table that left out the closest works,
    may not come back.
    """
    bad = src.problems.append
    for name, text in src.files.items():
        if re.search(r"\bonly AEP(?!-full)|AEP is the only", flat(text),
                     re.I):
            bad(f"{name}: a claim that only AEP has a property; the cited "
                "works have not all been read for it")

    raw = src.raw["sections/07-related.tex"]
    m = re.search(r"\\begin\{table\*\}.*?\\end\{table\*\}", raw, re.S)
    if not m or r"\label{tab:comparison}" not in m.group(0):
        bad("tab:comparison is missing from Section 7")
        return
    dashes = 0
    related = src.files["appendix.tex"]
    start = related.index(r"\label{app:related}")
    related = related[start:related.index(r"\section{", start)]
    support = flat(related)
    body = m.group(0)[m.group(0).index(r"\midrule"):]
    keys: set[str] = set()
    for chunk in re.split(r"\\\\[ \t]*\n", body):
        if "&" not in strip_comments(chunk):
            continue
        cells = [flat(c) for c in strip_comments(chunk).split("&")]
        work = re.sub(r"~?\\cite.*|\\midrule", "", cells[0]).strip()
        cited = re.findall(r"\\cite\w*\{([^}]*)\}", cells[0])
        keys.update(cited)
        if not cited and work != "AEP":
            bad(f"tab:comparison {work}: no citation")
        quotes = dict(re.findall(r'(?m)^% source (\w+): "(.*)"$', chunk))
        unverified = set(re.findall(r"(?m)^% unverified (\w+)$", chunk))
        for column, cell in zip(COLUMNS, cells[1:], strict=True):
            where = f"tab:comparison {work}, {column}"
            if (cell in DASHES) != (column in unverified):
                bad(f"{where}: printed {cell!r}, but the comments "
                    f"{'do' if column in unverified else 'do not'} call it "
                    "unverified")
            elif column in unverified:
                continue
            elif column not in quotes:
                bad(f"{where}: no source for {cell!r}")
            elif quotes[column] not in support:
                bad(f"{where}: not in app:related: {quotes[column]!r}")
        empty = sum(cell in DASHES for cell in cells[1:])
        dashes += empty
        if empty > 1:
            bad(f"tab:comparison {work}: {empty} dashes; a row with two or more "
                "belongs in app:related")
        if cited and not any(
                q in flat(p) and cited[0] in p
                for q in quotes.values() for p in paragraphs(related)):
            bad(f"tab:comparison {work}: no source phrase is in a paragraph "
                f"that cites {cited[0]}")
    if dashes and "claim nothing about it" not in flat(m.group(0)):
        bad("tab:comparison: the caption does not say what a dash means")
    for key in ("li2026exactlyonce", "trofimov2026recovery", "khan2026resume"):
        if key not in keys:
            bad(f"tab:comparison: no row for {key}")


def check_pointer_budget(src: Sources) -> None:
    labels = set(re.findall(r"\\label\{([^}]*)\}", src.files["appendix.tex"]))
    count = sum(
        any(x.strip() in labels for x in m.group(1).split(","))
        for name, text in src.files.items() if name.startswith("sections/")
        for m in re.finditer(_REF, text))
    if count > POINTER_BUDGET:
        src.problems.append(f"the main text points to the appendix {count} "
                            f"times (budget {POINTER_BUDGET})")


# ------------------------------------------------- who called the endpoint

_AGENT = (r"\b(?:LLMs?|language models?|agents?|agentic|"
          r"learned (?:callers?|planners?|polic(?:y|ies)))\b")
_MEASURED = (r"\b(?:evaluat\w*|measur\w*|experiment\w*|test(?:s|ed|ing)?|"
             r"benchmark\w*|observ\w*|stud(?:y|ied|ies)|results?|behaviou?r|"
             r"trials?|episodes?|runs?|ran|recorded)\b")
_OURS = r"\b(?:we|our|ours|us|AEP(?:-full)?|this (?:paper|evaluation)|the harness)\b"
#: Phrases that deny agents or name other people's studies. They are removed
#: before the test, so a denial excuses only itself and not its sentence.
_NOT_OURS = (
    r"\b(?:not|never|rather than) (?:an? )?(?:learned |tool-calling |LLM )?agents?\b",
    r"\bno (?:learned |LLM )?agent behaviou?r\b",
    r"\bno claim about how an? (?:learned )?agent would react\b",
    r"(?<!our )\bstudies of tool-calling agents\b",
)
#: What the abstract and the introduction must each say.
_CALLERS_MUST_SAY = (
    (r"scripted callers, not learned agents",
     "does not say that the callers are scripted, not learned agents"),
    (r"measures no agent behaviou?r",
     "does not say that no agent behavior is measured"),
)


def version_a(text: str) -> str:
    r"""``text`` as the default build typesets it: ``\ifagentstudy`` is false."""
    def pick(m: re.Match[str]) -> str:
        _, _, other = m.group(1).partition(r"\else")
        return other
    return re.sub(r"(?s)\\ifagentstudy\b(.*?)\\fi\b", pick, text)


def main_text(src: Sources) -> dict[str, str]:
    return {name: version_a(text) for name, text in src.files.items()
            if name in ("abstract", "impact statement")
            or name.startswith("sections/")}


#: Phase 106. The registered sentence for the outcome CANNOT_DO_TASKS
#: (reports/phase-101-effect-block-registration-2026-12-23.md, Section 9).
AGENT_STUDY_SENTENCE = (
    "One of the models failed these tickets even when nothing was unknown, so the "
    "study supports no claim about asking.")
#: Said of the agent study in its appendix, whatever the result.
AGENT_STUDY_MUST_SAY = (
    r"had no independent human validation",
    r"because we chose so, which is not a frequency",
    r"The gate is a test component and not part of AEP",
    r"supports a claim, in either direction",
    r"This is post hoc\.",
    r"\\AgentStudyAskUnseen\{\} of its \\AgentStudyAskN\{\} primary episodes the "
    r"agent never got them",
)


def agent_study_paragraph(text: str) -> str:
    """The one paragraph that reports the agent study, or nothing.

    It is found by the registered sentence, word for word, so a paragraph that
    says anything else about agents is not excused from ``check_callers``.
    """
    return next((p for p in re.split(r"\n\s*\n", text)
                 if AGENT_STUDY_SENTENCE in flat(p)), "")


def check_agent_study(src: Sources) -> None:
    """Phase 106: the agent study is disclosed once, briefly, and claims nothing."""
    bad = src.problems.append
    body = main_text(src)
    found = {name: p for name, text in body.items()
             if (p := agent_study_paragraph(text))}
    if len(found) != 1:
        bad("the registered sentence on the agent study is in "
            f"{len(found)} places of the main text, not in one")
    for name, paragraph in found.items():
        if name in ("abstract", "sections/01-introduction.tex"):
            bad(f"{name}: the agent study belongs in neither the abstract nor "
                "the contributions")
        text = re.sub(r"\\paragraph\{[^}]*\}", "", flat(paragraph))
        if len(sentences(text)) > 3:
            bad(f"{name}: more than three sentences on the agent study")
    for name, text in body.items():
        rest = text.replace(found.get(name, "\0"), "")
        if re.search(r"AgentStudy|agent-study", rest):
            bad(f"{name}: mentions the agent study outside its paragraph")
    section = flat(src.files["appendix.tex"]).partition(
        r"\label{app:agent-study}")[2]
    for need in AGENT_STUDY_MUST_SAY:
        if not re.search(need, section):
            bad(f"app:agent-study: does not say /{need[:60]}/")
    captions = re.findall(r"\\caption\{(.{40})", section)
    if len(captions) != 3 or not all("supports no claim" in c for c in captions):
        bad("app:agent-study: a table is not marked as supporting no claim")


def check_callers(src: Sources) -> None:
    """Phase 93: the paper opens on agents and evaluates none, so it says so.

    A clause fails when it names agents beside a word of measurement, unless it
    is plainly about other people's work: it cites, or its subject is "studies",
    and it does not also speak of us.
    """
    bad = src.problems.append
    body = main_text(src)
    for name, where in (("abstract", "abstract"),
                        ("sections/01-introduction.tex", "introduction")):
        for pattern, complaint in _CALLERS_MUST_SAY:
            if not re.search(pattern, flat(body[name])):
                bad(f"{where}: {complaint}")
    for name, text in body.items():
        # The registered paragraph on the agent study has its own check.
        text = text.replace(agent_study_paragraph(text) or "\0", "")
        for sentence in sentences(text):
            for clause in re.split(r";\s+|\\\\\s", sentence):   # or table row
                rest = clause
                for phrase in _NOT_OURS:
                    rest = re.sub(phrase, "", rest, flags=re.I)
                if not (re.search(_AGENT, rest, re.I)
                        and re.search(_MEASURED, rest, re.I)):
                    continue
                theirs = re.search(r"\\cite|\bstudies\b", rest)
                if theirs and not re.search(_OURS, rest, re.I):
                    continue
                bad(f"{name}: reads as if agents were evaluated here: "
                    f"{clause[:110]!r}")


def check_internal_names(src: Sources) -> None:
    """Phase 93: N1, N5 are our names for experiments; the body defines none."""
    for name, text in main_text(src).items():
        for m in re.finditer(r"\bN\d\b", flat(text)):
            src.problems.append(
                f"{name}: internal name {m.group(0)!r}, not defined in the "
                "main text")


#: Phase 100. Said before the record-loss cell was run, and untrue since.
STALE_RECORD_LOSS = (
    r"prediction we have not tested|predicts and we have not tested",
    r"have not tested that prediction|pre-registered, and it has not been "
    r"collected",
    r"the untested case below",
    r"evaluated under crash faults only",
    r"where it is (?:\\emph\{)?unavailable\}?; the latter is untested",
)


def check_record_loss(src: Sources) -> None:
    """Phase 100: the registered text for the record-loss cell stays whole.

    The registration fixes what must stand beside the result: what AEP-full gave
    up for it, what the barrier did not do, how narrow the fault is, and that an
    earlier collection was stopped.
    """
    bad = src.problems.append
    for name, text in src.files.items():
        for pattern in STALE_RECORD_LOSS:
            if m := re.search(pattern, flat(text)):
                bad(f"{name}: {m.group(0)!r}, but the record-loss cell was run")
    if as_int(src, "RecordLossBthreeLost") <= 0 \
            or as_int(src, "RecordLossAepLost") != 0:
        bad("the record-loss macros no longer show the registered reading")
    c1 = re.search(r"\\item\[\\textbf\{C1\}\].*?\\item\[\\textbf\{C2\}\]",
                   flat(src.files["sections/01-introduction.tex"]))
    result = flat(block(src, "sec:eval-recordloss") or "")
    history = flat(block(src, "app:eval-recordloss") or "")
    completed = r"completed none"
    not_saved = r"barrier did not save the record"
    scope = r"one machine, one Redis version and a fault placed where it does " \
            r"the most harm"
    for where, text, needs in (
        ("abstract", flat(src.files["abstract"]),
         (r"\\RecordLossBthreeLost", completed, not_saved, scope)),
        ("contribution C1", c1.group(0) if c1 else "",
         (r"\\RecordLossBthreeLost", completed, not_saved)),
        ("sec:eval-recordloss", result,
         (r"\\RecordLossBthreeLost", completed, not_saved, scope,
          r"is not a real-world rate", r"No delivery failed in either arm",
          r"Two more collections stopped early and are not included")),
        # Phase 108 moved the counts and the history of the collections here.
        ("app:eval-recordloss", history,
         (r"\\RecordLossRows",
          r"This is the second collection of this cell\. The first was stopped "
          r"by a fault in the test instrument after \\RecordLossFirstAepN\{\} "
          r"exposed AEP-full and \\RecordLossFirstBthreeN\{\} exposed B3 "
          r"executions, of which \\RecordLossFirstAepLost\{\} and "
          r"\\RecordLossFirstBthreeLost\{\} had lost an effect\. Its data are "
          r"not included")),
    ):
        for need in needs:
            if not re.search(need, text):
                bad(f"{where}: the record-loss result is stated without "
                    f"/{need[:60]}/")


#: Phase 106. Version A and the sentences every version needs, from Section 9 of
#: reports/phase-report-105-status-check-v2-prediction-2026-12-28.md.
STATUS_CHECK_TEXT = (
    r"Reading Redis's persistence status before the call did not replace the barrier\. "
    r"Under the same fault, B3 with this check lost \\StatusCheckLost\{\} of "
    r"\\StatusCheckN\{\} effects, B3 lost \\StatusCheckBthreeLost\{\} of "
    r"\\StatusCheckN\{\}, and AEP-full lost none of \\StatusCheckN\{\}\.",
    r"AEP-full lost none because it sent no call",
    r"The status turns bad only after an fsync has failed\. Under "
    r"\\texttt\{everysec\} the next one can be a second away, and until then a record "
    r"that is only in memory looks healthy\.",
    r"In this cell no fsync was due between the intent and the call\. One that fails in "
    r"those few milliseconds would let the check stop the call\. If Redis has reported "
    r"the failure before that, it refuses the intent itself, and B3 sends nothing "
    r"either\.",
    r"The check reads every persistence field of Redis's \\texttt\{INFO\}, waits for "
    r"an fsync that is already running, and runs again right before the call\. We did "
    r"not test a check that waits for the next fsync\. That costs at least as much as "
    r"the barrier\.",
    r"We added this arm after we had seen the results of AEP-full and B3, and after we "
    r"had read in the Redis source when the status changes\. It is a fourth collection "
    r"of the cell, and we do not pool it with the others\.",
    r"It repeats a third collection that stopped before its registered size, after the "
    r"computer it ran on had been suspended\. That one had "
    r"\\StatusCheckThirdAepN\{\} exposed executions of AEP-full, "
    r"\\StatusCheckThirdN\{\} of the status check and \\StatusCheckThirdBthreeN\{\} "
    r"of B3, out of \\StatusCheckN\{\} each, and in them AEP-full lost "
    r"\\StatusCheckThirdAepLost\{\} effects, the check \\StatusCheckThirdLost\{\} and "
    r"B3 \\StatusCheckThirdBthreeLost\{\}\. We had seen these counts when we registered "
    r"the repeat\. Its data are not included\.",
    r"no delivery failed in any arm",
    r"one machine, one Redis version and one fault at one point",
)


def check_status_check(src: Sources) -> None:
    """Phase 106: the registered text for the status check stays whole. Phase 108
    moved it to the appendix; the main text keeps the result."""
    result = flat(block(src, "app:eval-statuscheck") or "")
    for need in STATUS_CHECK_TEXT:
        if not re.search(need, result):
            src.problems.append("app:eval-statuscheck: the status check is reported "
                                f"without /{need[:70]}/")
    if not re.search(r"did not replace the barrier: B3 with it lost "
                     r"\\StatusCheckLost\{\} of \\StatusCheckN\{\}",
                     flat(block(src, "sec:eval-recordloss") or "")):
        src.problems.append("sec:eval-recordloss: the status check's result is gone")


#: Phase 108. The registered text for PREDICTION_HOLDS, B4C_DETECTS_BUT_ASKS_MORE and
#: B4R_FAILS_ONLY_WITHOUT_AN_ANSWER, from Section 9 of
#: reports/phase-report-107-reviewer-baselines-prediction-2026-12-28.md: (label of the
#: block it must stand in, text).
REVIEWER_TEXT = (
    ("sec:eval-recordloss",
     r"The barrier is one way to get such a record\} Redis's \\texttt\{appendfsync "
     r"always\} is another\. With it, B3 lost \\AlwaysLossLost\{\} of "
     r"\\AlwaysLossN\{\} effects under the same fault, because Redis exited instead of "
     r"accepting the intent and B3 sent nothing\. On \\texttt\{everysec\}, B3 lost "
     r"\\AlwaysLossEverysecLost\{\} of \\AlwaysLossN\{\} in the same session\."),
    ("sec:eval-recordloss",
     r"The two ways differ in scope: \\texttt\{WAITAOF\} waits for one record, while "
     r"\\texttt\{always\} syncs every write of every client and, when the disk fails, "
     r"ends Redis for all of them\."),
    ("sec:eval-recordloss",     # the registration calls this sentence required
     r"In our crash-free cells, which are separate sessions, the median step took "
     r"\\StepBthreeAlways\{\}\\,s for B3 with \\texttt\{always\} and "
     r"\\StepAepEverysec\{\}\\,s for AEP-full with \\texttt\{everysec\}"),
    ("sec:eval-closer",
     r"Declining to decide is not what sets AEP apart\} A durable workflow with one "
     r"attempt that records a timeout as unknown \(B4c\) had no silent failure in "
     r"\\ReviewerN\{\} crashed executions either\. What it lacks is the resolution"),
    ("sec:eval-closer",
     r"On \\textsc\{none\}, where the provider cannot answer, B4c declared "
     r"\\BfourcAmbNone\{\}\\% and AEP-full \\AepAmbNone\{\}\\%"),
    ("sec:eval-closer",
     r"\(B4r\) had no silent failure on \\textsc\{auth\} and \\textsc\{pos-only\}\. "
     r"There AEP-full shows no advantage in detection\."),
    # Phase 109: registered as "lost one in [k]", which k = 0 made unreadable.
    ("sec:eval-closer",
     r"B4r duplicated an effect undetected in \\BfourrDup\{\} of "
     r"\\ReviewerClassN\{\} executions and lost an effect in \\BfourrLost\{\} of "
     r"them; AEP-full did neither\. Our provider applies calls at once and answers truthfully\. That "
     r"favors B4r: on \\textsc\{pos-only\} it sends again when the provider cannot "
     r"confirm the first call, which is safe only under that condition\. AEP-full "
     r"declares an ambiguity there\."),
    ("sec:eval-closer", r"under the matrix's rule its figure would be "
                        r"\\ReviewerAepOldRule"),
    ("app:eval-completion",
     r"In this cell, unlike in the matrix, an AEP-full execution that crashed before its "
     r"intent was written was run again after recovery \(\\ReviewerRerun\{\} of "
     r"\\ReviewerN\{\} crashed ones\)\. This is safe when only workers fail: without an "
     r"intent, no call was sent\. It would not be safe if the store could lose the "
     r"intent\. We made this change before collecting the cell, after seeing completion "
     r"in the earlier data\. AEP-full completed \\ReviewerAepDone\{\}\\% of its crashed "
     r"executions; under the matrix's rule it would have been "
     r"\\ReviewerAepOldRule\{\}\\%\."),
    ("sec:eval-closer", r"AEP-full and B3 executions that crashed before the intent were "
                        r"never run again"),
    ("app:eval-completion", r"\\ReviewerCompletionRows"),
    ("app:eval-completion", r"\\EarlierCompletionRows"),
    ("app:eval-completion", r"crashed before the intent were never run again"),
    ("app:traces-table", r"Declining to decide is not what sets AEP apart"),
    ("app:traces", r"B4b as documented does not say that it does not know; B4c shows "
                   r"that it could"),
)
#: Claims the phase 107 cells made untrue: (pattern, why).
WITHDRAWN = (
    (r"detection needs the barrier", "B3 with appendfsync always lost nothing either"),
    (r"what distinguishes AEP is an outcome class", "B4c declines to decide too"),
    (r"no baseline queries the endpoint", "B4r does"),
    (r"did not (?:build or )?run one\b", "B4r was run"),
    (r"every \\texttt\{always\} run is crash-free",
     "the record-loss cell ran with always"),
)


def check_reviewer_baselines(src: Sources) -> None:
    """Phase 108: the registered text of both phase 107 cells is there, and nothing
    they made untrue is left."""
    bad = src.problems.append
    for label, need in REVIEWER_TEXT:
        if not re.search(need, flat(block(src, label) or "")):
            bad(f"{label}: the registered text is missing: /{need[:70]}/")
    for name, text in src.files.items():
        for pattern, why in WITHDRAWN:
            if m := re.search(pattern, flat(text), re.I):
                bad(f"{name}: {m.group(0)!r}, but {why}")
    for where in ("abstract", "sections/01-introduction.tex"):
        text = flat(src.files[where])
        if "detection needs a record that is on disk before the call" not in text \
                or r"\texttt{appendfsync always}" not in text:
            bad(f"{where}: the record-loss claim is given without its alternative")


#: Phase 114. The registered text for the readings of phase 112, from Section 9 of
#: reports/phase-report-112-combined-baseline-prediction-2026-12-30.md. The generator
#: refuses other readings, so the sentences and the numbers cannot part.
COMBINED_PROMPT_TEXT = (
    r"We then built a durable workflow with both \(B4cr\)\. With a prompt and truthful "
    r"read-back it had no silent failure in \\CombN\{\} crashed executions either\. It "
    r"declared \\CombAmb\{\}\\% of them ambiguous and AEP-full \\CombAepAmb\{\}\\%; it "
    r"completed \\CombDone\{\}\\% and AEP-full \\CombAepDone\{\}\\%\. We found no "
    r"advantage of AEP-full over it\.")
_LATE = r"applied calls could be found only after \\Fault{}Delay\{{\}}\\,s"


def _fault_text(stem: str, fault: str, failures: bool, reading: str) -> str:
    """One fault's registered paragraph. Without a failure of AEP-full, the sentence on
    what its failures were has nothing to describe and is left out."""
    def m(suffix: str) -> str:
        return rf"\\Fault{stem}{suffix}\{{\}}"
    were = (r"AEP-full's failures were effects that it recorded as not applied\. "
            if failures else "")
    return (rf"When {fault}, AEP-full failed silently in {m('Aep')} of \\FaultN\{{\}} "
            rf"executions and B4cr in {m('Comb')}\. {were}B4cr applied an effect more than "
            rf"once in {m('CombDup')} executions and declared {m('CombDeclared')} of these; "
            rf"AEP-full did so in {m('AepDup')}\. Without its look after a second call, B4cr "
            rf"would have failed silently in {m('NoLook')}\. B4r failed silently in "
            rf"{m('Bfourr')}\. (?:\\textbf\{{)?{reading}")


COMBINED_FAULT_TEXT = (
    _fault_text("Ten", _LATE.format("Ten"), False,
                r"Neither AEP-full nor B4cr failed silently here, so AEP-full shows no "
                r"advantage\."),
    _fault_text("Sixty", _LATE.format("Sixty"), True,
                r"Both failed silently, AEP-full more often\."),
    _fault_text("Stale", r"\\FaultStaleShare\{\}\\% of the answers omitted the newest call",
                True, r"Both failed silently, and we cannot say that either did so less "
                r"often\."),
)
_NOT_REAL = (r"The delays and the share of stale answers are ours and say nothing about "
             r"real endpoints\.")
_NOT_TUNED = (r"B4cr is a variant of our own model of a durable workflow, not a tuned "
              r"product\. It was compared neither under a fault of the store nor in the "
              r"time it takes\.")
#: (label of the block, text)
COMBINED_TEXT = (
    ("app:eval-combined", COMBINED_FAULT_TEXT[0]),
    *(("sec:eval-faulty", text) for text in COMBINED_FAULT_TEXT[1:]),
    ("sec:eval-faulty", r"neither AEP-full nor B4cr failed silently in \\FaultN\{\} "
                        r"executions each, so AEP-full shows no advantage"),
    ("sec:eval-faulty", _NOT_REAL + r" That AEP-full never applies an effect twice, and "
                        r"that it believes a wrong ``not applied'', follows from its "
                        r"design\."),
    ("sec:eval-faulty", _NOT_TUNED),
    ("app:eval-b4readback", COMBINED_PROMPT_TEXT),
    ("app:eval-combined", _NOT_REAL),
    ("app:eval-combined", _NOT_TUNED),
    ("app:eval-combined", r"\\CombPromptRows"),
    ("app:eval-combined", r"\\CombFaultRows"),
    ("app:eval-combined", r"We name no system as the better one in completion"),
    ("tab:outcomes", r"\\CombOutcomeRow"),
    ("tab:trilemma", r"B4cr B4c and B4r together & no & no & \\textbf\{yes\}"),
    ("sec:threats", r"AEP does not help where an endpoint is declared as authoritative and "
                    r"its read-back is late or stale\. It then records applied calls as not "
                    r"applied, without a sign that anything is wrong\. Such an endpoint must "
                    r"be declared with a settlement time that covers the delay, or as "
                    r"\\textsc\{no-readback\}\."),
    # The full repeat of the matrix, and every plain-kill session.
    ("app:eval-repeat", r"\\RepeatRows"),
    ("app:eval-repeat", r"it is not an independent sample"),
    ("supp:uncontrolled", r"\\KillAllRows"),
    ("sec:eval-prevention", r"\\KillAllAepMin\{\} to \\KillAllAepMax"),
)
#: Claims that phase 112 or the check of the data in phase 114 made untrue.
WITHDRAWN_114 = (
    (r"did not build a workflow", "B4cr was built and run"),
    (r"did not test a workflow that has both", "B4cr was built and run"),
    (r"AEP is for the case where", "AEP-full fails silently where a read-back is late or "
     "stale"),
    (r"depends on how the read-back is keyed|how the read-back is keyed",
     "the key is confounded with the session; every ambiguous call was unapplied"),
    (r"nearly twice the margin", "the keying session shows no effect of the key"),
    (r"impossibility result(?<!no new impossibility result)",
     "the paper claims no new one"),
)


def check_combined_baseline(src: Sources) -> None:
    """Phase 114: the registered text of phase 112 stands where it was promised, and what
    it and the data made untrue is gone."""
    bad = src.problems.append
    abstract = flat(src.files["abstract"])
    intro = flat(src.files["sections/01-introduction.tex"])
    c1 = re.search(r"\\item\[\\textbf\{C1\}\].*?\\item\[\\textbf\{C2\}\]", intro)
    specific = re.search(r"\\paragraph\{What is specific to AEP.*?(?=\\paragraph)", intro)
    for where, text in (("abstract", abstract), ("contribution C1", c1 and c1.group(0)),
                        ("introduction, what is specific to AEP",
                         specific and specific.group(0))):
        if not re.search(COMBINED_PROMPT_TEXT, text or ""):
            bad(f"{where}: the registered text on B4cr is missing")
    for where, text in (("abstract", abstract), ("contribution C1", c1 and c1.group(0))):
        if not re.search(r"a read-back that is truthful and fresh", text or ""):
            bad(f"{where}: detection is stated without 'a read-back that is truthful and "
                "fresh'")
        if not re.search(r"never applies an effect twice", text or "") \
                or not re.search(r"cannot notice when a read-back misled it", text or ""):
            bad(f"{where}: what AEP gives is stated without its price")
    for label, need in COMBINED_TEXT:
        if not re.search(need, flat(block(src, label) or "")):
            bad(f"{label}: the text of phase 112 or 114 is missing: /{need[:70]}/")
    for name, text in src.files.items():
        for pattern, why in WITHDRAWN_114:
            if m := re.search(pattern, flat(text), re.I):
                bad(f"{name}: {m.group(0)!r}, but {why}")


CHECKS = (
    ("scoped claims", check_claims),
    ("the record-loss result carries its registered text", check_record_loss),
    ("the status check carries its registered text", check_status_check),
    ("the later baselines carry their registered text", check_reviewer_baselines),
    ("the combined baseline carries its registered text", check_combined_baseline),
    ("tightness claims as wide as Proposition 2", check_tightness),
    ("per-class characterization names every capability the enum declares",
     check_theorem_class_list),
    ("the characterization claims no more than is proved",
     check_characterization),
    ("Propositions 1 and 2 are stated in the body as they are proved",
     check_propositions),
    ("pointers reach what they promise", check_pointers),
    ("counts and tables agree with formal/configs", check_model),
    ("every cell of the comparison table has its source", check_comparison),
    ("pointers from the main text stay within budget", check_pointer_budget),
    ("the main text does not imply that agents were evaluated", check_callers),
    ("the agent study claims nothing and says what it must", check_agent_study),
    ("no internal experiment name in the main text", check_internal_names),
)


def run(paper: Path, generated: Path, formal: Path) -> dict[str, list[str]]:
    """Problems per check group; empty lists mean the group passes."""
    src = load(paper, generated, formal)
    out: dict[str, list[str]] = {}
    for title, check in CHECKS:
        src.problems = []
        check(src)
        out[title] = src.problems
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--paper", type=Path, default=ROOT / "paper-icml")
    parser.add_argument("--generated", type=Path,
                        default=ROOT / "paper" / "generated")
    parser.add_argument("--formal", type=Path, default=ROOT / "formal")
    args = parser.parse_args(argv)
    results = run(args.paper, args.generated, args.formal)
    total = 0
    for title, problems in results.items():
        print(f"  {'FAIL' if problems else 'PASS'}  {title}")
        for problem in problems:
            print(f"        {problem}")
        total += len(problems)
    print(f"icml consistency: {total} problem(s), {len(POINTERS)} pointer(s) "
          f"followed")
    return 1 if total else 0


if __name__ == "__main__":
    sys.exit(main())
