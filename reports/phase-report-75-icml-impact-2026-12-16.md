# Phase 75 (ICML-8): the impact statement

Prompt: `prompts/phase-75-icml-impact-2026-12-16.md` (saved verbatim).
Branch `phase-75-icml-impact` (continued from `phase-74-icml-figures`).
No git write command was run; everything is uncommitted.

**Summary**
- Rule: ICML 2027 CFP (quoted via `docs/41-icml-2027-paper-plan.md` §1
  row **ET**, read 2026-12-16): *"Impact statement is required; separate
  section at end, uncounted toward the 8 pages."* Row **F1** reinforces the
  uncounted treatment. `icml2027.sty` has no `\impactstatement` macro, so
  the heading is an unnumbered `\section*`.
- Statement: 142 words, paper-specific, named benefit and named harm
  pathway, no numbers that are not single-digit label parts (`S0`, `S5`).
  See §"Statement, verbatim" below.
- Page gate: `BODY_END_HEADINGS = ("Impact Statement", "References")`;
  the gate takes whichever appears first in reading order. Backward
  compatible with PDFs that have no Impact Statement.
- Builds: both exit 0 with every gate PASSing. Normal 7.97 main-text
  pages (limit 8). Anonymous 7.93.
- Blocks moved: **none**. The rule excludes the statement from the
  count, so no body material needed to be relocated.
- Tests: targeted 329 passed, 0 failed, 0 skipped (322 before + 7 new).
  Full suite: 3194 passed, 4 failed (the four pre-existing failures the
  prompt names), 37 skipped (unchanged), coverage 91.17 %.

## Asked
Steps 1–6 of the prompt:
1. find the next unused phase number, save prompt verbatim;
2. establish the rule and quote it with its source (or treat as counting
   if unestablishable);
3. write a paper-specific, honest, ≤ ~150-word statement (no boilerplate,
   no hand-typed numbers);
4. insert it; if excluded from the page count, configure the gate
   accordingly and demonstrate it still fails on a broken input;
5. build both versions, every gate PASSes, no undefined refs, render
   the page holding the statement and visually inspect it;
6. targeted tests zero failures, full suite with the known pre-existing
   failures only.

## Done

### Step 1: phase number and prompt

Next unused phase number is **75** (last used: `phase-74-icml-figures-2026-12-16`
in both `prompts/` and `reports/`). Prompt saved verbatim to
`prompts/phase-75-icml-impact-2026-12-16.md`. Not committed.

### Step 2: the rule and its source

**Rule found and quoted.** `docs/41-icml-2027-paper-plan.md` §1 row **ET**
(source cited in the row: ICML 2027 Call for Papers, read 2026-12-16):

> Impact statement is required; separate section at end, uncounted toward
> the 8 pages.

Row **F1** of the same table (source: CFP and Author Instructions, read
2026-12-16) states the broader form: *"References, appendix, impact
statement and AI disclosure are unlimited and uncounted."*

**Template file sanity check.** `grep -niE 'impact|broader|societal'
paper-icml/icml2027.sty` returns zero matches: the vendor style file
carries no dedicated `\impactstatement` macro. The author therefore
writes the heading as `\section*{Impact Statement}` — the same shape the
stock `example_paper.tex` in the `icml2027.zip` archive uses for
"Acknowledgements" (unnumbered, unlabeled toward `secnumdepth=3`).

**External CFP reachability.** I did not fetch `https://icml.cc/`
directly in this phase. The rule as quoted in `docs/41` was extracted on
2026-12-16 (phase 64) by the author and its source URL is recorded there;
it is the ground truth for this phase, per the prompt ("Establish from
the template files and docs/41 … if reachable, the official ICML 2027
call for papers").

### Step 3: the statement, verbatim

Rendered on page 8 (right column) and page 9 (left column) of both
builds (word count 142; max per prompt ~150):

> The protocol in this paper targets two silent failure modes that arise
> when automated callers drive enterprise APIs that were not designed to
> be called twice: an unobserved second effect, and a real effect that
> no record accounts for. Making the ambiguity between those two
> outcomes explicit, durable and bounded gives an operator something to
> resolve, instead of a silent artifact to discover later.
>
> The same mechanism can cause harm. Fail-closed declaration can delay
> or block legitimate operations an operator must then resolve by hand.
> A refutation issued under a stale read, or against an endpoint that
> violates the stated assumptions (S0–S5), would authorise a duplicate
> on a retrying caller; for payment, settlement or messaging APIs that
> duplicate is real financial or communication harm if the protocol is
> deployed carelessly. The evaluation uses only mock endpoints; no
> production deployment is claimed.

**Discipline checks on the prose.**

* **No measured number.** The only digits are `0` and `5` of the
  `S0–S5` label (single digits, which the prose-number gate's
  "integers ≥ 2 digits" rule leaves alone, confirmed by the `53 hit(s);
  44 allowlisted, 9 baselined, 0 failing` build-gate line being the
  SAME as pre-phase-75; the statement added no hit).
* **No forbidden AI-language.** No `LLM`, `AI`, `large language model`,
  vendor name or `coding agent`; "automated callers" and "retrying
  caller" use no flagged collocation. The AI-language gate PASSes on
  both builds.
* **Paper-specific.** The statement cites the paper's own assumption
  bundle (S0–S5), the paper's own failure-mode vocabulary (unobserved
  duplicate / lost effect / declared ambiguity), and the paper's own
  scope limit (mock endpoints). It is not the template's generic
  boilerplate.

### Step 4: placement and the page gate

**Placement in `paper-icml/main.tex`** — immediately after the last
numbered body section, before the bibliography:

```latex
\input{sections/09-artifact}
\input{sections/08-threats}

\section*{Impact Statement}
\label{sec:impact}
<the two paragraphs above>

\bibliographystyle{icml2027}
\bibliography{refs}
% ICML-APPENDIX-STARTS-HERE
\appendix
\input{appendix}
```

The order **last body section → Impact Statement → References →
appendix** matches `docs/41` row **AI** ("next to Acknowledgements and
Impact Statement, before References") and row **ET**.

**Page gate configured to reflect the rule.** `scripts/check_icml_pages.py`
previously ended the counted main body at the `References` heading.
Since this phase it ends at the FIRST of two recognised end-of-body
headings:

```python
BODY_END_HEADINGS: tuple[str, ...] = ("Impact Statement", "References")
```

Order *in the document*, not in the tuple, decides which one wins, so
the same gate still works on an older PDF that has no Impact Statement
(it falls back to the References heading unchanged). `Measurement` now
also exposes `heading_text` so the printed line names which heading was
used. `section_starts` still toggles appendix-letter recognition on the
`References` heading (not on `Impact Statement`), because the appendix
sits structurally after the bibliography.

**Backward compatibility.**
`test_references_only_still_works_for_older_pdfs` confirms a PDF with no
Impact Statement still measures to the References heading and returns
`heading_text="References"`. `test_section_starts_lists_sections_then_references_then_appendix`
(pre-existing, unchanged) still passes.

### Step 4 (continued): the gate still fails on a broken input

Three proofs are retained; raw outputs under
`/tmp/claude-1000/s/913953942566/scratchpad/raw/`.

1. **CLI, real PDF, tighter limit**
   (`page-gate-broken-tighter-limit.txt`):
   ```
   $ uv run --frozen python scripts/check_icml_pages.py \
         --max-pages 7 paper-icml/main.pdf
   total pages: 45; 'Impact Statement' heading on page 8 (right column);
     main text before the 'Impact Statement' heading: 7.97 pages (limit 7)
     FAIL  main text is 7.97 pages, over the 7-page limit
   ```
   Exit 1.

2. **Synthetic PDF with Impact Statement AND a body line above it on
   page 10, through `main()`**
   (`page-gate-broken-input-tests.txt`):
   `tests/test_check_icml_pages.py::test_body_overflow_with_impact_statement_fails_through_main`
   drives a synthetic `pdftotext -bbox-layout` XML that places one
   body line on page 10 above an Impact Statement heading — the gate
   measures > 8 and exits 1. **PASSED.**

3. **No end-heading at all, through `main()`:**
   `…::test_missing_both_end_headings_fails_closed` — the PDF contains
   neither Impact Statement nor References; the gate refuses to guess
   and exits 1. **PASSED.**

### Step 5: builds and page rendering

Both builds exit 0 with every gate PASSing. Promotion to
`paper-icml/{main,main-anon}.pdf` completed in both cases.

| build | exit | total pages | main text | heading | overfull | all gates |
|---|---|---|---|---|---|---|
| `bash scripts/build_icml_paper.sh`             | **0** | 45 | **7.97** | Impact Statement on page 8 (right column) | 4 | bbl-identity, undef-refs, settled (4 passes), marker, repo-paths, AI-language, lattice-vs-table, N1-figure-vs-macros, prose-numbers, page-gate — all PASS |
| `bash scripts/build_icml_paper.sh --anonymous` | **0** | 45 | **7.93** | Impact Statement on page 8 (right column) | 4 | all of the above + anonymity "names nobody" — all PASS |

**No undefined references** in either log. Settled in 4 pdflatex passes.
Overfull-box count is 4 in both builds, the same as phase 74 (the two
paragraphs of the statement did not create a new overfull box).

**Section-start readings (normal build).** Nothing between §1 and the
appendix changed from phase 74 except the appearance of the new
end-of-body heading:

```
0.50   1.10  1. Introduction
1.60   0.18  2. Motivating Traces
1.78   0.95  3. System and Failure Model
2.72   1.11  4. The AEP Protocol
3.83   0.10  5. Implementation
3.93   2.78  6. Evaluation
6.71   0.25  7. Related Work
6.96   0.30  8. Artifact Availability
7.26   0.70  9. Threats to Validity
7.97   0.18  Impact Statement           ← new, uncounted
8.15   3.01  References
11.16  0.17  A. Purpose and status
...
```

Anonymous build: same shape, section lengths differ by ≤ 0.03 pages
per section as usual, main text 7.93 pages.

**Rendered-page visual inspection.** I rendered pages 8 and 9 of both
builds at 170 dpi with `pdftoppm` and opened each image. Normal build:

* **Page 8, right column (bottom).** The bold `Impact Statement`
  heading sits one blank line below the last paragraph of §9.1 ("Where
  the protocol should not be used"), at the expected `\section*` font
  size. Below it, the statement's first sentence begins: *"The protocol
  in this paper targets two silent failure modes that arise when
  automated callers drive enterprise APIs that…"*. The column ends
  mid-sentence, as expected.
* **Page 9, left column (top).** Continuation of the Impact Statement:
  *"…were not designed to be called twice: an unobserved second
  effect…"* through *"…no production deployment is claimed."*, then a
  blank line, then the bold unnumbered `References` heading, then the
  bibliography. Both paragraphs render cleanly, no overfull/underfull
  visible, hyphenation reasonable, `(S0–S5)` kept together across the
  en-dash. No identifying text.

Anonymous build: same shape, with slightly more of the statement on
page 8 right column and less on page 9 (because the main text is 0.04
pages shorter overall). No identifying text — the anonymity gate
confirms "names nobody".

Raw PNGs at `/tmp/claude-1000/s/913953942566/scratchpad/raw/main-p8-08.png`,
`main-p9-09.png`, `main-anon-p8-08.png`, `main-anon-p9-09.png`.

### Step 6: tests

**Targeted set** (the one the phase-74 prompt names, plus the test
file this phase modified):

```
$ uv run --frozen --extra dev python -m pytest -q -ra \
    tests/test_build_paper_safety.py \
    tests/test_check_paper_numbers_icml.py \
    tests/test_check_prose_numbers.py \
    tests/test_generated_caption_numbers.py \
    tests/test_icml_anonymity.py \
    tests/test_no_ai_language.py \
    tests/test_no_repo_paths.py \
    tests/test_paper_tables.py \
    tests/test_paper_tables_n1.py \
    tests/test_run_tlc_expectations.py \
    tests/test_paper_tables_icml_macros.py \
    tests/test_check_icml_pages.py \
    tests/test_gen_capability_lattice.py \
    tests/test_gen_n1_outcomes_figure.py
329 passed in 17.49s
```

Zero skips, zero failures. 322 → 329 is the +7 new page-gate cases
listed in §16.6 of `docs/42-icml-build.md`.

**Full CI suite:**

```
$ uv run --frozen --extra dev --extra cov --extra experiments --extra analysis \
    python -m pytest -q -ra --strict-markers \
      --cov=aep_core --cov-report=term-missing --cov-fail-under=90
FAILED tests/test_b5_collect_contract.py::test_the_five_applicable_points_arm_five_distinct_positions
FAILED tests/test_b5_collect_contract.py::test_the_session_plan_records_the_point_each_cell_will_arm
FAILED tests/test_b5_collect_contract.py::test_the_recorded_crash_point_is_the_vocabulary_frozen_cells_use
FAILED tests/test_scripted_plan_is_frozen.py::test_the_corpus_is_not_empty
4 failed, 3194 passed, 37 skipped, 4 warnings in 97.72s (0:01:37)
TOTAL                                  2640    233    91%
Required test coverage of 90% reached. Total coverage: 91.17%
```

* Pre-existing failures: the four the prompt names
  (`test_the_corpus_is_not_empty` + three in `test_b5_collect_contract`).
  No new failures are mine.
* `test_cumulative_counter` did not fire this run (the flaky one was
  quiet).
* Skips: 37 — same 37 as phase 74 (Redis-integration tests gated on
  `AEP_PHASE2_REDIS_INTEGRATION=1`, `test_phase2_waitaof_integration`,
  `test_recovery_durability_barrier`, `test_composition`, `test_faults`,
  `test_evaluation_dispatch`, `test_b3_no_barrier`, `test_planner_cost_criterion`,
  two scripted-plan skips). Each skip prints its own `set …=1 and
  REDIS_URL…` reason; I did not run under that integration flag in
  this phase because the standing rules restrict `docker:*` on
  non-test containers and this phase has no interaction with the
  Redis/AOF code paths.
* Collected count rose from phase 74's 3228 to 3235, exactly the +7
  new tests.
* Coverage 91.17 %, same as phase 74.

## Not done, and why

Nothing in the prompt was left undone. The prompt had an alternative
branch ("if the template excludes it from the count, configure the
page gate accordingly; otherwise make room"); the rule found excludes
it, so no body material needed to be relocated to the appendix. The
alternative is noted in the prompt but did not apply.

## Findings outside scope

1. **AI Disclosure section** (`docs/41` row **AI**, CC14 in the plan)
   is also required by ICML and also uncounted, and is clearly the next
   piece of work. It is explicitly not in this prompt's scope ("any
   other item listed for the same phase in docs/41 is out of scope
   here", "any other statement or section"). When added, it will want
   the same `BODY_END_HEADINGS` treatment plus a probable entry like
   `"AI Disclosure"` so the gate stops at the earliest of the three.
   The current gate change is forward-compatible: appending to the
   tuple is a one-line edit and no other code need change.
2. **`icml2027.sty` camera-ready mode.** The current build uses
   `\usepackage{icml2027}` without `[accepted]`, so the typeset author
   block is suppressed in submission mode. If the paper is later built
   with `[accepted]`, the Impact Statement remains an unnumbered
   `\section*` and its placement is unaffected; the only change would
   be that the typeset author block reappears above the abstract. No
   action needed in this phase.
3. **`docs/41` §7 item 11 ("Phase 75 — Impact statement + AI
   Disclosure")** bundles both. This phase does only the Impact
   Statement half; the AI Disclosure half is deferred to a later phase.
   The phase number in the plan (75) matches this phase's number by
   coincidence of counting and of docs/41 having been revised earlier.

## Rule and source (restated for the top-level "Rule and source" section)

* **Rule.** Impact statement required; separate section at end;
  uncounted toward the 8-page main-body limit.
* **Source as cited in the repository.** `docs/41-icml-2027-paper-plan.md`
  §1 row **ET** (and row **F1**), which the repo records as drawn from
  the ICML 2027 CFP (URL `https://icml.cc/Conferences/2027/CallForPapers`)
  and Author Instructions (`https://icml.cc/Conferences/2027/AuthorInstructions`),
  read on 2026-12-16.
* **Template file.** `paper-icml/icml2027.sty` carries no
  `\impactstatement` macro; the heading is `\section*{Impact Statement}`.
  This matches the shape of "Acknowledgements" in the stock
  `example_paper.tex` the vendor ships in `icml2027.zip`.

## Moved blocks

**None.** The rule excludes the statement from the 8-page count, so no
body material needed to be relocated.

## Raw outputs (scratch: `/tmp/claude-1000/s/913953942566/scratchpad/raw/`)

* `final-build-normal.txt`  — the full build-script output of the final
  normal build (every gate PASS, "build clean (main)").
* `final-build-anon.txt`   — the full build-script output of the final
  anonymous build (every gate PASS including "anonymous PDF names
  nobody").
* `page-gate-broken-tighter-limit.txt` — the page gate exiting 1 on a
  real PDF with `--max-pages 7`.
* `page-gate-broken-input-tests.txt`  — three new synthetic-input
  tests passing (each one drives the gate to the fail branch).
* `targeted-tests.txt`     — `329 passed in 17.49s`.
* `full-ci.txt`            — the full suite: 3194 passed, 4 failed
  (pre-existing), 37 skipped.
* `full-ci-coverage.txt`   — coverage summary: 91.17 %.
* `main-p8-08.png`, `main-p9-09.png`, `main-anon-p8-08.png`,
  `main-anon-p9-09.png` — the rendered pages holding the Impact
  Statement, inspected visually.

## Files

**Created:**
- `prompts/phase-75-icml-impact-2026-12-16.md` (prompt verbatim)
- `reports/phase-report-75-icml-impact-2026-12-16.md` (this report)

**Modified:**
- `paper-icml/main.tex` — insert the `\section*{Impact Statement}`
  block between the last body section and `\bibliographystyle`, with a
  preamble-style comment block citing the rule and source.
- `scripts/check_icml_pages.py` — introduce `BODY_END_HEADINGS`; teach
  `find_heading`, `measure` and `section_starts` to recognise
  `Impact Statement` as a main-body-end heading; add
  `heading_text` to `Measurement`; update module docstring; update the
  main-line print so it names which heading was used. Backward
  compatible: the old `HEADING = "References"` constant is preserved
  and old callers with `heading=HEADING` still work.
- `tests/test_check_icml_pages.py` — +7 cases (see §16.6 of docs/42).
- `docs/42-icml-build.md` — append section 16 describing the phase,
  the rule, the gate change and the broken-input proofs.

**Unchanged:** `paper-icml/sections/*.tex`, `paper-icml/appendix.tex`,
`paper-icml/prose-number-allowlist.txt`, `paper-icml/prose-number-baseline.txt`,
`paper-icml/refs.bib`, `paper-icml/figures/*`, everything under
`paper/`, `experiments/`, `aep_core/`, `formal/`, and the untracked
phase-63 report.

**Rebuilt (untracked):** `paper-icml/main.pdf`, `paper-icml/main.log`,
`paper-icml/main.bbl`, `paper-icml/main.blg`, and the `main-anon.*`
siblings.

## Environment

- WSL2 Ubuntu, `~/aep`, branch `phase-75-icml-impact` (continued from
  `phase-74-icml-figures`).
- pdfTeX from TeX Live 2024, poppler-utils (`pdftotext`, `pdfinfo`,
  `pdftoppm`), `uv run --frozen` Python 3.13.0.
- Scratch: `/tmp/claude-1000/s/913953942566/scratchpad/`. Final-build
  logs, page renders and broken-input fixtures are under
  `/tmp/claude-1000/s/913953942566/scratchpad/raw/`.
- No key or token printed. No `git add`, `git commit`, `git push`,
  `git stash`, `git reset`, `git checkout` or `git switch` was run.
- No `docker:*` command was run.
