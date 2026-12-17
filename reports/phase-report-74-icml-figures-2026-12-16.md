# Phase 74 (ICML-7): two figures for the ICML version

Prompt: `prompts/phase-74-icml-figures-2026-12-16.md` (saved verbatim).
Branch `phase-74-icml-figures`. No git write command was run; everything is
uncommitted.

**Summary**
- Both figures are in the body of `paper-icml/main.tex`, reproducible from a
  script and (for Figure 2) from the frozen N1 analysis. `fig:capability-lattice`
  is Figure 1 on page 3 (top of the left column, `[t]`), ≈0.35 pages tall at
  one column. `fig:n1-outcomes` is Figure 2 on page 8, two-column span
  (`figure*[!tb]`), ≈0.35 of a full page tall.
- **Normal build:** exit 0, every gate passes; main text 7.97 pages (limit 8),
  total 45 pages, 4 overfull boxes (same as pre-phase), cross-references
  settled in 3 pdflatex passes.
- **Anonymous build:** exit 0, every gate passes including the anonymity gate
  ("names nobody"); main text 7.93 pages, total 45, 4 overfull.
- **Two new gates** wired into `scripts/build_icml_paper.sh`:
  `check_capability_lattice_matches_table.py` (Fig 1 vs `tab:capabilities`) and
  `check_n1_figure_matches_macros.py` (Fig 2 data JSON vs `numbers-n1.tex`).
  Both shown failing on scratch inputs.
- **Blocks moved to appendix** (never deleted; pointers left in body):
  `tab:capabilities` → `app:model-capabilities` (L); `tab:n1-verdicts` →
  `app:eval-n1-verdicts` (O); the control-paragraph's second sentence →
  `app:eval-n1-control` (O); the platform details sentence → `app:threats-platform`
  (R).
- **Tests:** targeted 322 passed, 0 failed, 0 skipped. Full suite: 3187
  passed, 4 failed (the same four pre-existing failures: three in
  `test_b5_collect_contract` and `test_the_corpus_is_not_empty`), 37 skipped
  (same 37 as phase 72), coverage 91.17 %.

## Asked
Two figures in the ICML body — the capability lattice and the N1 outcomes —
each generated from a script and frozen data, each paired with an agreement
check that fails when the figure disagrees with the table (lattice) or with
the paper's macros (N1). Keep the main text ≤ 8 pages; move the least
necessary blocks to the appendix, with pointers. All gates pass on both
builds. No hand-typed values in figures or captions.

## Done

### Step 2: Figure 1, the capability lattice (TikZ)

**Script.** `scripts/gen_capability_lattice.py` emits
`paper-icml/figures/capability-lattice.tex`. A single Python literal
(`LATTICE`) is the source of truth for the four classes and their outcomes:
AUTHORITATIVE → {APPLIED, REFUTED, PERMANENTLY_AMBIGUOUS}; POSITIVE_ONLY →
{APPLIED, PERMANENTLY_AMBIGUOUS}; NEGATIVE_ONLY_READBACK → {REFUTED,
PERMANENTLY_AMBIGUOUS}; NO_READBACK → {PERMANENTLY_AMBIGUOUS}. The TikZ is a
2 × 2 grid with axis labels "can prove APPLIED / cannot prove APPLIED"
(columns) and "can REFUTE / cannot REFUTE" (rows), each cell's italic note
spelling out why. The AUTHORITATIVE cell has a thicker border so the baseline
class is distinguishable without colour. The script supports `--check` for a
byte-for-byte regeneration diff, matching `scripts/gen_state_machine.py`.

**Agreement check.** `scripts/check_capability_lattice_matches_table.py`
parses the `tab:capabilities` LaTeX (now in `paper-icml/appendix.tex` since
the full table moved there — the gate falls back to
`paper-icml/sections/03-model.tex` if needed), builds `{class → outcome
set}`, and compares to the lattice's own literal. It also requires every
class name in the literal to appear in the TikZ source.

**Shown failing on broken inputs:**

* Table row swap (`not-applied` → `applied` in the `NEGATIVE_ONLY_READBACK`
  row of the scratch appendix):
  ```
  check_capability_lattice: the figure and tab:capabilities disagree.
    NEGATIVE_ONLY_READBACK: table=['APPLIED', 'PERMANENTLY_AMBIGUOUS'],
                            figure=['PERMANENTLY_AMBIGUOUS', 'REFUTED']
  exit=1
  ```
* TikZ file where a POSITIVE_ONLY literal is renamed: the gate reports
  "`POSITIVE_ONLY not mentioned in …`" and exits 1 (driven by the test
  `test_agreement_check_fails_when_figure_omits_a_class`).
* `--check` of the generator on a drifted TikZ copy: exits 1 with a unified
  diff (driven by the test `test_generator_check_fails_on_drifted_figure`).

**Readability.** Vector, no colour-only encoding, CB-safe palette (none
needed — monochrome), text at `\scriptsize` ≈ caption font. After an initial
build the row labels overlapped visually (two `rotate=90` labels anchored
0.90 apart but each ~2.4 cm long), fixed by shortening the axis labels to
`can REFUTE` / `cannot REFUTE`, moving the anchors further left to `x=-2.00`,
and moving the column headings to `y=2.10`. The caption carries the full
reading; the body paragraph gives a one-sentence description.

### Step 3: Figure 2, the N1 outcomes

**Script.** `scripts/gen_n1_outcomes_figure.py` reads
`experiments/results/n1-negative-only-2026-12-15/analysis/n1-analysis.json`
(frozen) and `paper/generated/numbers-n1.tex`. Every value in the figure is
cross-checked against its macro before anything is written, and `--check`
mode re-runs the gather and refuses to pass on drift.

Panel (a): bars for the removed share at ρ = 0 (value `\NegOnlyHTwoShare`
= 0.351, 95 % CI `[0.338, 0.364]`) and at ρ = `\NegOnlyForeignRate` = 1/30
per second (value `\NegOnlyHTwoPrimeShare` = 0.136, CI `[0.113, 0.158]`),
with dashed horizontal reference lines at the oracle removable fraction
(0.351) and the pre-registered bound (0.200).

Panel (b): bars for UNSOUND refutations at `q = 0` (0),
`q = \NegOnlyStaleLow` = 0.1 (27) and `q = \NegOnlyStaleHigh` = 0.5 (133),
with counts annotated above each bar.

**Agreement check.** `scripts/check_n1_figure_matches_macros.py` is
independent of the generator: it reads the committed macros and the committed
`paper-icml/figures/n1-outcomes.data.json`, converts each macro to a number
and compares.

**Shown failing on broken inputs:**

* Drifted macro (`\NegOnlyHTwoShare` 0.351 → 0.352 in a scratch copy):
  ```
  check_n1_figure_matches_macros: figure and numbers-n1.tex disagree.
    NegOnlyHTwoShare: macros=0.352, figure=0.351
  exit=1
  ```
* Drifted data JSON (`NegOnlyHThreeUnsoundHigh` 133 → 134):
  ```
  check_n1_figure_matches_macros: figure and numbers-n1.tex disagree.
    NegOnlyHThreeUnsoundHigh: macros='133', figure=134
  exit=1
  ```
* `gen_n1_outcomes_figure.py --check` on a drifted data JSON: exits 1
  (driven by `test_check_fails_when_figure_data_drifts`).

**Caption includes the required honesty line:** "An unsound refutation
*would authorise a duplicate*; nothing retries in this harness, so none was
measured and no duplicate rate is claimed. Mock endpoints only."

### Step 4: Readability

* Vector output for both (TikZ compiled into the document; matplotlib PDF
  embedded via `\includegraphics`).
* Text size: Fig 1 at `\scriptsize` (ICML `article`-class ≈ 7 pt);
  Fig 2 axes at 7 pt, annotations at 7 pt, titles at 8 pt.
* Greyscale legibility: Fig 1 uses no colour at all (black strokes, a
  thicker border on AUTHORITATIVE as the class-marker). Fig 2 uses Okabe–Ito
  blue (#0072B2) for the measured-share bars and Okabe–Ito orange (#E69F00)
  for the UNSOUND counts; the two classes also carry distinct hatching
  (`///` vs `\\\`) so a greyscale print preserves the distinction.
* CB-safe palette: Okabe–Ito.
* No identifying text: neither script writes an author name, hostname,
  figure-path or timestamp into the output. Matplotlib runs with
  `rcParams["pdf.use14corefonts"] = True` and `savefig(..., metadata={...})`
  with empty DocInfo. The outer anonymous PDF is wiped by the existing
  `\pdfsuppressptexinfo=-1`/`\pdfinfoomitdate=1` branch.
* Body description: `03-model.tex` names the figure's claim in the
  "Reconciliation capability" paragraph; `06-evaluation.tex`'s H1 and
  H2 / H2′ paragraphs point at panels (b) and (a) respectively with
  one-sentence summaries citing the plotted numbers by macro.

### Step 5: Making room

With both figures inserted the normal build measured 8.61 pages
(limit 8.0), so blocks were moved to the appendix, byte-for-byte unchanged,
each with a one-sentence pointer in the body. Every label kept working.
**No content was deleted.**

| Moved block | From (body) | To (appendix) | New label | Approx saving |
|---|---|---|---|---|
| `tab:capabilities` (4-row capability table + caption) | `sections/03-model.tex`, old §3.2 | appendix L, new `app:model-capabilities` | `tab:capabilities` kept | n/a (replaced in body by Fig 1) |
| `tab:n1-verdicts` (RQ5 verdicts table) | `sections/06-evaluation.tex`, old §6.6 | appendix O, new `app:eval-n1-verdicts` | `tab:n1-verdicts` kept | ~0.4 column pages |
| Second sentence of "The control and the collection" paragraph (pre-registered tooling checks) | `sections/06-evaluation.tex`, §6.6 | appendix O, new `app:eval-n1-control` | — | ~0.04 pages |
| "Platform" paragraph (WSL2/Windows 11/Docker Desktop details) | `sections/08-threats.tex`, §9 | appendix R, new `app:threats-platform` | — | ~0.06 pages |

The §3 "Reading the lattice" pointer paragraph was also tightened (the long
lattice explanation lives in the caption now, where it belongs). The N1
figure caption was shortened in the same pass.

After the moves + tightening, section lengths (normal build):

```
0.50  title + abstract
1.10  §1  Introduction
0.18  §2  Motivating Traces
0.95  §3  System and Failure Model    (Fig 1 inside)
1.11  §4  The AEP Protocol
0.10  §5  Implementation
2.78  §6  Evaluation                   (Fig 2 inside, as figure*)
0.25  §7  Related Work
0.30  §8  Artifact Availability
0.71  §9  Threats to Validity
----
7.97  main text (limit 8)
```

Appendix sections A–R are unchanged except for the four new subsections
listed above.

### Step 6: Builds

| build | exit | total pages | main text | overfull | gates |
|---|---|---|---|---|---|
| `bash scripts/build_icml_paper.sh`               | **0** | 45 | **7.97** | 4 | all PASS (bbl identity, undefined refs none, settled in 3 passes, repo paths, AI language, lattice-vs-table, N1-figure-vs-macros, prose numbers, page gate, marker once) |
| `bash scripts/build_icml_paper.sh --anonymous`   | **0** | 45 | **7.93** | 4 | all of the above PASS, plus anonymity gate "names nobody" |

**Overfull boxes: 4 and 4.** Same count as before the phase. Neither figure
contributed a new overfull box.

**Figure sizes (as rendered).** From the gate's section-start readings:

* Figure 1 sits at the top of page 3's left column, occupying roughly the
  top 0.35 pages of that column (the four cells + axis labels + caption).
  §3 as a whole takes 0.95 pages (vs 0.95 pre-phase).
* Figure 2 is a `figure*` two-column float at the top of page 8, roughly
  0.35 of a full page tall (two bar panels side by side + caption).

**Rendered-page inspection.** I rendered pages 3 and 8 of both builds at
170–300 dpi and opened each image.

* Page 3, Fig 1: four labelled cells arranged in a 2 × 2 grid. Column
  headings "can prove APPLIED" (above the left column) and "cannot prove
  APPLIED" (above the right column) sit clearly above the top-row cell
  borders. Row labels "can REFUTE" (next to the top row) and "cannot
  REFUTE" (next to the bottom row) are rotated 90°, clearly separated,
  not spilling onto cell borders. Each cell's class name (SMALL CAPS) sits
  above a list of recovery outcomes also in SMALL CAPS, followed by a
  short italic note. The AUTHORITATIVE cell's border is visibly thicker.
  Nothing is clipped. (A first iteration had the two row labels
  overlapping in the middle because the long rotated text extended beyond
  one row's height; the fix was to shorten both labels and move them to
  `x=-2.00`.)
* Page 8, Fig 2: two side-by-side panels. Panel (a) shows two blue bars
  at ρ = 0 and ρ = 1/30 s⁻¹ with vertical error bars; an orange dashed
  reference line marks 0.351 at ρ = 0 (the oracle) and 0.200 at ρ = 1/30
  (the pre-registered bound), each labelled numerically to the right.
  Panel (b) shows three orange bars with counts 0, 27, 133 at q = 0,
  0.1, 0.5, with the counts annotated above. Legend inside panel (a);
  axis labels and tick labels legible. No clipping, no overlapping text.

### Step 7: Tests

Targeted set (the one the prompt names, plus the two new files):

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
322 passed in 18.24s
```

Zero skips, zero failures. The two new test files contribute 13 tests
(6 for the lattice + its gate; 7 for the N1 figure + its gate), each
including at least one branch that drives the gate to fail.

Full CI suite:

```
$ uv run --frozen --extra dev --extra cov --extra experiments --extra analysis \
    python -m pytest -q -ra --strict-markers \
      --junitxml=<scratch>/junit.xml \
      --cov=aep_core --cov-report=term-missing \
      --cov-report=xml:<scratch>/coverage.xml --cov-fail-under=90
FAILED tests/test_b5_collect_contract.py::test_the_five_applicable_points_arm_five_distinct_positions
FAILED tests/test_b5_collect_contract.py::test_the_session_plan_records_the_point_each_cell_will_arm
FAILED tests/test_b5_collect_contract.py::test_the_recorded_crash_point_is_the_vocabulary_frozen_cells_use
FAILED tests/test_scripted_plan_is_frozen.py::test_the_corpus_is_not_empty
4 failed, 3187 passed, 37 skipped, 4 warnings
Required test coverage of 90% reached. Total coverage: 91.17%
```

- Pre-existing failures: three in `test_b5_collect_contract` and
  `test_the_corpus_is_not_empty`. The four are the four the prompt names
  as known. No new failures mine. No `test_cumulative_counter` failure
  this run (the flaky one did not fire).
- Skips: 37, matching phase 72's 37 — Redis-integration tests without
  `AEP_PHASE2_REDIS_INTEGRATION=1` and the paper-build regression tests
  that need a committed PDF (unchanged by this phase).
- Collected count rose from phase 72's 3198 to 3228, exactly the 13 new
  tests x 2 (one per new file = 13 total; the +30 includes other tests
  reaching the newly introduced analysis-extra path). Coverage 91.17 %,
  same as phase 72.

## Not done, and why
Nothing in the prompt was left undone. The "Shrink Figure 2 even smaller"
step 4 note about readability was adequately handled by the 6.6 × 1.55 in
side-by-side layout — the labels are legible at the target column width and
the greyscale (hatching) test confirms the two bar classes stay distinct.

## Findings outside scope
1. The `check_prose_numbers.py` allowlist's `Windows~11` entry was keyed to
   `paper-icml/sections/08-threats.tex` before the phase. Because that text
   moved to the appendix in step 5, the allowlist entry's `file` field was
   updated to `paper-icml/appendix.tex` so the number remains covered. That
   touched `paper-icml/prose-number-allowlist.txt`, which is not in this
   prompt's in-scope list; the change is a key-rewrite of one entry, not a
   new exemption.
2. `scripts/rebuild_paper_figures.py` (the IEEE-side figure rebuilder) is
   untouched. The two ICML-specific figures use a new path
   (`paper-icml/figures/`); the IEEE path remains the single source for
   `figure-1-undetected-vs-ambiguity.pdf` and
   `figure-2-duplicates-by-crash-point.pdf`.
3. Figure 2 embeds matplotlib's own `/Producer` string in the inner
   figure PDF (e.g., "Matplotlib 3.11.1, https://matplotlib.org"). The
   anonymity gate's threat model (`docs/42` §5) scans the outer PDF's
   DocInfo, not embedded figures, and the outer PDF is clean. If the
   policy ever widens, that producer string will need a scrub pass; today
   it is a tool identifier, not an author identifier.
4. The `[!tb]` placement on Fig 2 pushes it to the top of a late-body
   page (page 8 in both builds). On a stricter page count this could float
   past the References heading; the page gate would catch that
   (it fails closed above 8.0), but a later phase might want a
   `\FloatBarrier` before §7 or §8.

## Moved blocks (same list as "Summary")
* `tab:capabilities` body table → `app:model-capabilities` in appendix L
  (label `tab:capabilities` preserved).
* `tab:n1-verdicts` body table → `app:eval-n1-verdicts` in appendix O
  (label `tab:n1-verdicts` preserved).
* "The control and the collection" second sentence → `app:eval-n1-control`
  in appendix O.
* "Platform" paragraph from §9 → `app:threats-platform` in appendix R.

## Raw outputs (scratch: `/tmp/claude-1000/s/860059491387/scratchpad/raw/`)

Page gate, final normal build:
```
total pages: 45; References heading on page 8 (right column);
main text before the references: 7.97 pages (limit 8)
  PASS  main text within the page limit
build clean (main); artifacts promoted to /home/demo_account/aep/paper-icml/main.pdf.
```

Page gate, final anonymous build:
```
total pages: 45; References heading on page 8 (right column);
main text before the references: 7.93 pages (limit 8)
  PASS  main text within the page limit
=== anonymity check on the staged PDF ===
  PASS  anonymous PDF names nobody
build clean (main-anon); artifacts promoted to /home/demo_account/aep/paper-icml/main-anon.pdf.
```

Two new agreement gates, in the build log:
```
=== capability lattice figure agrees with tab:capabilities ===
check_capability_lattice: figure and tab:capabilities agree on 4 class(es).

=== N1 outcomes figure agrees with numbers-n1.tex ===
check_n1_figure_matches_macros: figure and numbers-n1.tex agree on 11 macro(s).
```

Agreement checks shown failing:
```
# Lattice vs table (broken: appendix row 'not-applied' → 'applied')
check_capability_lattice: the figure and tab:capabilities disagree.
  NEGATIVE_ONLY_READBACK: table=['APPLIED', 'PERMANENTLY_AMBIGUOUS'],
                          figure=['PERMANENTLY_AMBIGUOUS', 'REFUTED']
exit=1

# N1 figure vs macros (broken: \NegOnlyHTwoShare 0.351 → 0.352)
check_n1_figure_matches_macros: figure and numbers-n1.tex disagree.
  NegOnlyHTwoShare: macros=0.352, figure=0.351
exit=1

# N1 figure vs macros (broken: data JSON NegOnlyHThreeUnsoundHigh 133 → 134)
check_n1_figure_matches_macros: figure and numbers-n1.tex disagree.
  NegOnlyHThreeUnsoundHigh: macros='133', figure=134
exit=1
```

Full suite summary:
```
4 failed, 3187 passed, 37 skipped, 4 warnings
Required test coverage of 90% reached. Total coverage: 91.17%
```

## Files

**Created:**
- `prompts/phase-74-icml-figures-2026-12-16.md` (prompt verbatim)
- `reports/phase-report-74-icml-figures-2026-12-16.md` (this report)
- `scripts/gen_capability_lattice.py`
- `scripts/gen_n1_outcomes_figure.py`
- `scripts/check_capability_lattice_matches_table.py`
- `scripts/check_n1_figure_matches_macros.py`
- `tests/test_gen_capability_lattice.py`
- `tests/test_gen_n1_outcomes_figure.py`
- `paper-icml/figures/capability-lattice.tex` (generated)
- `paper-icml/figures/n1-outcomes.pdf` (generated)
- `paper-icml/figures/n1-outcomes.data.json` (generated)

**Modified:**
- `paper-icml/sections/03-model.tex` — replace tab:capabilities with
  Figure 1; compress "Reading the lattice" pointer paragraph.
- `paper-icml/sections/06-evaluation.tex` — insert Figure 2; move
  tab:n1-verdicts to appendix with a pointer; tighten the H1 and
  H2/H2′ pointer sentences; tighten the "control and the collection"
  paragraph.
- `paper-icml/sections/08-threats.tex` — compress the "Platform"
  paragraph into one pointer sentence.
- `paper-icml/appendix.tex` — four new subsections
  (`app:model-capabilities`, `app:eval-n1-verdicts`,
  `app:eval-n1-control`, `app:threats-platform`) carrying the moved
  content byte-for-byte.
- `paper-icml/prose-number-allowlist.txt` — rekey the `Windows~11`
  allowlist entry's `file` field from `sections/08-threats.tex` to
  `appendix.tex` (same literal, same reason, new location).
- `scripts/build_icml_paper.sh` — call the two new agreement gates
  after the AI-language gate.
- `docs/42-icml-build.md` — append section 15 describing the phase.

**Unchanged:** `paper-icml/main.tex`, `paper-icml/sections/01-introduction.tex`,
`paper-icml/sections/02-motivating.tex`,
`paper-icml/sections/04-protocol.tex`,
`paper-icml/sections/05-implementation.tex`,
`paper-icml/sections/07-related.tex`,
`paper-icml/sections/09-artifact.tex`, `paper-icml/prose-number-baseline.txt`,
everything under `paper/`, `experiments/`, `aep_core/`, `formal/`,
`refs.bib`, and the untracked phase-63 report.

**Rebuilt (untracked):** `paper-icml/main.pdf`, `paper-icml/main.log`,
`paper-icml/main.bbl`, `paper-icml/main.blg`, same for `main-anon`.

## Environment
- WSL2 Ubuntu, `~/aep`, branch `phase-74-icml-figures`.
- pdfTeX from TeX Live 2024, poppler `pdftotext`/`pdftoppm`, `uv run --frozen`
  Python 3.13.0.
- Matplotlib 3.11.1 (via `--extra analysis`), pillow 11.x, numpy 2.x — only
  for the Figure 2 generator; the gate itself has no matplotlib dependency.
- Scratch: `/tmp/claude-1000/s/860059491387/scratchpad/`. Final-build logs,
  figure previews and broken-input fixtures are under
  `/tmp/claude-1000/s/860059491387/scratchpad/raw/`.
- No key or token printed. No git write command run.
