# Phase 89 — ICML capability characterization theorem (2026-12-22)

Prompt: `prompts/phase-89-icml-theorem-2026-12-22.md`. Branch:
`phase-89-icml-theorem`. Nothing is staged or committed; the author is the
one who commits.

## 1. One-paragraph summary

The paper's per-class claim (a tightness result for the negative-only
class only, under an ambition that read "what any protocol can decide per
capability class") is now a precise theorem with two parts for every one
of the four capability classes
`{AUTHORITATIVE_READBACK, POSITIVE_ONLY_READBACK, NEGATIVE_ONLY_READBACK,
NO_READBACK}`. The negative-only case reuses Propositions 1 and 2
verbatim; the other three classes get paper proofs. A companion gate,
`scripts/check_capability_tightness.py`, enumerates a bounded finite
model of executions per class, groups them by observation, and refuses
when the production `classify_readback` / `classify_aggregate` conclude on
an ambiguous observation or stay ambiguous on a decidable one. Four
deliberately wrong rules exercise every branch of the gate. The main-text
theorem statement sits in Section 4.3 and is referenced from the abstract
and the C2 contribution; the proofs live in a new appendix subsection
labelled `supp:theorem`. The anonymous main text is at 7.88 pages, the
same it was before this phase, so the eight-page budget is unchanged.

## 2. The theorem, as stated

> **Theorem (per-class characterization).** For each capability class
> $C$, let $R_C$ be AEP's recovery rule on class $C$ (the recovery
> classification table, together with the body's Section 4.3 for
> `NEGATIVE_ONLY_READBACK`). Then:
>
> **(a)** $R_C$ is sound.
>
> **(b)** For every observation $(R, E)$ outside the region where $R_C$
> returns CONFIRMED or REFUTED, there are two executions of the protocol
> satisfying the class's stated assumptions, one with the call applied
> and one not, that produce the same $(R, E)$. Hence no sound rule over
> the same evidence can conclude CONFIRMED or REFUTED on $(R, E)$, and
> the declared-ambiguity residual of $R_C$ is exactly that region.

Class-by-class decidable regions:

* `AUTHORITATIVE_READBACK`: `{APPLIED, NOT_APPLIED}`. Everywhere else is
  the ambiguous residual (`UNKNOWN`, `CONFLICT`).
* `POSITIVE_ONLY_READBACK`: `{APPLIED}`. `NOT_APPLIED` is a named contract
  violation (declared ambiguous); `UNKNOWN`, `CONFLICT` declared ambiguous.
* `NEGATIVE_ONLY_READBACK`: `{a_1 - a_0 < d}` under S0--S5 (Proposition 1).
  Maximality on `a_1 - a_0 \ge d` is Proposition 2.
* `NO_READBACK`: empty. Every observation is in the ambiguous residual.

Ordering by inclusion of decidable regions on a common observation space:

```
                    NO_READBACK
                   /           \
       POSITIVE_ONLY_READBACK   NEGATIVE_ONLY_READBACK
                   \           /
               AUTHORITATIVE_READBACK
```

The pair `{POSITIVE_ONLY_READBACK, NEGATIVE_ONLY_READBACK}` is
**incomparable**: the first can conclude `CONFIRMED` (on `APPLIED`) but
never `REFUTED`; the second can conclude `REFUTED` (on
$a_1 - a_0 < d$ under S0--S5) but never `CONFIRMED`. That incomparability
is where the ordering is partial.

## 3. What is proved vs. argued

| Class                 | Soundness (a)                           | Maximality (b)                                                 |
|-----------------------|-----------------------------------------|----------------------------------------------------------------|
| AUTHORITATIVE         | Paper proof (class's defining property) | Paper proof (reusing Proposition 2's two-execution construction) |
| POSITIVE_ONLY         | Paper proof (vacuous on the `NOT_APPLIED`/`CONFLICT`/`UNKNOWN` branches) | Paper proof (same two executions; the lookup returns `UNKNOWN` in both) |
| NEGATIVE_ONLY_READBACK| Proposition 1 reused verbatim           | Proposition 2 reused verbatim                                  |
| NO_READBACK           | Paper proof (rule returns AMBIGUOUS)    | Paper proof (empty evidence; every applied execution has a non-applied twin) |

Nothing is mechanized. The TLA+ model still covers the rule over a
bounded state space (`sec:modelchecking` is unchanged), and the paper
continues to say so.

## 4. Brute-force coverage

`scripts/check_capability_tightness.py` enumerates:

* 6 executions for `AUTHORITATIVE_READBACK` (4 distinct observations, 2
  decidable, 2 ambiguous);
* 7 executions for `POSITIVE_ONLY_READBACK` (4 distinct observations, 1
  decidable, 3 ambiguous);
* 120 executions for `NEGATIVE_ONLY_READBACK` (66 distinct observations,
  12 decidable, 54 ambiguous) --- the window exercises every transition
  of the rule including `a_1 = \bot`, the key-mismatch S0 branch, and
  `a_1 < a_0`;
* 2 executions for `NO_READBACK` (1 observation, 0 decidable, 1
  ambiguous).

Bounds: `MAX_BASELINE = 3`, `MAX_FOREIGN = 3`, `STEP_SIZES = (1, 2)`.

What the brute force establishes: within the model, the production
`classify_readback` and `classify_aggregate` never conclude
CONFIRMED/REFUTED on an observation also reachable from the opposite
ground truth. So the implementation is faithful to the paper's per-class
decidable region on the enumerated executions.

What the brute force does NOT establish: the theorem for every execution
the model admits (foreign writers of any magnitude, step sizes outside
`{1, 2}`, more than one aggregate, more than one intent sharing an
aggregate). The paper proofs do that; the gate is a companion that keeps
the implementation and the paper honest about the stated region.

The self-test battery flips four branches of the rule:

* `POSITIVE_ONLY` refuting on absence (`UNKNOWN`/`NOT_APPLIED`),
* `NO_READBACK` concluding `APPLIED`,
* `NEGATIVE_ONLY` refuting on `a_1 - a_0 <= d` (should be `<`),
* `AUTHORITATIVE` confirming on `UNKNOWN`.

Every one is caught by the gate --- each generates at least one
`wrong_conclusion` line against the brute-forced ambiguous region. The
build will fail on any of them.

## 5. Where the formalisation forced a weaker statement

In the body the previous text said *"a tightness proposition for that
class, maximal when foreign writers may raise the aggregate"*. Formalised
for all four classes this would become either stronger (claiming
maximality for every class under the same construction) or wider than
Proposition 2, so we stayed with the honest reading: the theorem's
maximality clause says *"over the same evidence"* --- it is the
maximality of a rule whose input is the intent record and the class's
declared evidence. A rule that could see extra evidence (an exclusive
per-aggregate lease, say, or a request-level witness) is a different
class. The paper already says this through the X1--X4 sidebar in
`docs/38` section 4; the theorem now carries the same qualifier
explicitly.

No class's maximality claim turned out to be false under the stated
assumptions. The `AUTHORITATIVE` and `POSITIVE_ONLY` maximality
arguments reuse Proposition 2's two-execution construction (worker died
before transmission vs. worker transmitted, applied, response lost); the
`NO_READBACK` argument is Proposition 2 restricted to the pre-dispatch
side (no query is ever made). No class needed an assumption the paper
did not already state.

The main-text wording is **at least as narrow** as what is proved:

* The abstract says "a per-class characterization theorem", with the
  details in the appendix.
* The C2 contribution says "for each class, AEP's recovery rule is sound
  and its decidable region is maximal over the same evidence".
* Section 4.3's theorem block says "over the same evidence".

Each of these wordings would be caught by `check_icml_consistency` if it
dropped the "over the same evidence" qualifier (the existing
`no sound rule` rule enforces it; one of the test cases of
`tests/test_check_icml_consistency.py` is the companion firing witness).

## 6. Page counts

| Build                              | pages | main-text before References | notes |
|------------------------------------|-------|------------------------------|-------|
| `paper-icml/main-anon.pdf` (phase 88) | 46 | 7.88 | baseline, 2026-12-22 pre-phase-89 |
| `paper-icml/main-anon.pdf` (phase 89) | 47 | **7.85** | theorem added; Section 4.3 trimmed |
| `paper-icml/main.pdf`      (phase 89) | 47 | same | unchanged by anonymity toggle |

Page budget preserved and improved by 0.03 pages. The total page count
rose by one (46 → 47) because the new appendix subsection `supp:theorem`
sits in the appendix, which ICML counts as unlimited. The Section 4.3
theorem statement is exactly eight source lines, matching the prompt's
upper bound.

## 7. Submission readiness

`scripts/check_icml_submission_ready.sh` with the real builds enabled
exits with one failure, `08a` (tree is uncommitted). Every other check
passes, including the new item 11 (`per-class theorem agrees with
aep_core's rule`). The OpenReview metadata equality check (item 09)
passed after the abstract wording was trimmed from
*"with a per-class characterization theorem pinning each class's
decidable region."* to *"with a per-class characterization theorem."*;
the longer wording changed column wrapping enough that pdftotext read the
anonymous-institution footnote inside the abstract column, dropping the
last line. The shorter wording keeps the same alphanumeric content as the
LaTeX source under the strict comparison form.

Overleaf bundle rebuilt from the final source tree (see
`overleaf-icml.zip` for the committed bytes). Anonymous supplement
rebuilt as `.scratch/phase-77/supplement.zip` (398 files, 1 842 938
bytes, sha256
`d79b1f4b685c13e2ce2087934b4709e793a4785582120528477b1fdbac95a576`).
Both are regenerable from the sources; the author promotes whatever the
build script produces at submission time.

## 8. Tests

250 tests pass across the gates and sources this phase touched
(`test_check_capability_tightness.py`, `test_check_icml_consistency.py`,
`test_check_icml_pages.py`, `test_check_icml_figure_layout.py`,
`test_check_icml_link_borders.py`, `test_connector_contract.py`,
`test_negative_only_readback.py`, `test_gen_capability_lattice.py`,
`test_overleaf_bundle.py`, `test_anonymous_supplement_gate.py`). The
broader suite shows two **pre-existing** failures unrelated to this phase:

* `tests/test_b5_collect_contract.py` --- requires the `temporalio`
  package, which is not installed in this environment;
* `tests/test_scripted_plan_is_frozen.py::test_the_corpus_is_not_empty`
  --- requires tracked run directories that are not present on this
  machine.

Neither test calls the gates added or modified here, and neither was
passing before this phase on this host.

## 9. Changed files

New:

* `prompts/phase-89-icml-theorem-2026-12-22.md` --- the prompt, verbatim.
* `scripts/check_capability_tightness.py` --- the executable check.
* `tests/test_check_capability_tightness.py` --- 19 tests covering the
  shape of the enumeration, the four wrong rules, the CLI, and the
  partial-order audit.
* `reports/phase-report-89-icml-theorem-2026-12-22.md` --- this report.

Modified:

* `paper-icml/main.tex` --- abstract wording ("per-class characterization
  theorem").
* `paper-icml/sections/01-introduction.tex` --- C2 contribution replaced
  "tightness proposition for that class" with the per-class theorem,
  with Propositions 1 and 2 named as the `NEGATIVE_ONLY_READBACK` case.
* `paper-icml/sections/04-protocol.tex` --- Propositions 1 and 2 bold
  inlines replaced with the per-class theorem statement, pointing at
  the new appendix subsection; Proposition 1 and 2 remain in the
  appendix and are explicitly reused by the theorem.
* `paper-icml/appendix.tex` --- new subsection `supp:theorem` with the
  formal observation model, the theorem statement, proofs per class, the
  ordering discussion and the brute-force paragraph.
* `scripts/build_icml_paper.sh` --- wires
  `scripts/check_capability_tightness.py --self-test` into both builds.
* `scripts/check_icml_consistency.py` --- new `check_theorem_class_list`
  rule and a fifth group added to `CHECKS`.
* `scripts/check_icml_submission_ready.sh` --- new readiness item 11.
* `tests/test_check_icml_consistency.py` --- the `any-protocol-abstract`
  and `no-sound-rule-unbounded` defect fixtures were re-targeted at the
  edited phrasing so every consistency rule still has a failing-first
  witness.
* `docs/42-icml-build.md` --- section 22 documents the gate and the
  phase's reach.
* `overleaf-icml.zip` and `overleaf-icml/*` --- regenerated by
  `scripts/build_overleaf_bundle.sh`.

## 10. Standing-rule compliance

* `paper/generated/*.tex` untouched. The gate reads the production
  classifier, not a copy; the paper's macros come from `paper/generated/`
  as before.
* `experiments/results/**` untouched; no experiment was added, run or
  edited.
* `reports/phase-report-63-n5-pilot-prediction-2026-12-16.md` untouched.
* No API keys, no real API call, no spend.
* No `git add`, `git commit`, `git push`, `git stash`, `git reset`,
  `git checkout` or `git switch` was run. `git status`, `git diff` and
  `git log` (read-only) were used to verify the working-tree state.
* No AI-use statement added anywhere.
