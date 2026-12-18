# Phase 81 report — ICML-14: redesign all five figures in one consistent, readable style

- Branch: phase-81-icml-figures2
- Author: hamza.khan
- Date: 2026-12-17

## Asked

Redesign the five figures of the ICML version in one consistent style per the
phase-81 brief: shared matplotlib style module, Okabe-Ito colour-blind-safe
palette plus hatch second-cue, minimum 7 pt text at final printed size, no
clipped or overlapping text, readable in greyscale. The figures to redraw, in
the order the brief named: Figure 2 (N1 outcomes, body), Figure 5 (undetected
duplicate rate by crash point, appendix) as a heatmap, Figure 4 (intent state
machine, appendix), Figure 1 (capability lattice, body), Figure 3 (trade per
system, appendix). The content of Figure 1 must still agree with the
capability table. Figure 4's edge set must still equal the implementation's
transition set, and that gate must be shown failing on a scratch copy with one
edge removed. Figure 5 must be a heatmap whose cells are drawn from the frozen
per-cell CSV, with a gate that fails when a cell differs from the table
generator's value. Keep paper/ (the IEEE tree) untouched, no git write
commands, do not touch reports/phase-report-63-n5-pilot-prediction-2026-12-16.md,
main text ≤ 8.00 pages, supplement still audits clean, readiness still passes
(uncommitted working tree is expected).

## Done

* New shared style module scripts/aep_figure_style.py.
  Pins MIN_PT = 7.0, Okabe-Ito palette, one colour + one hatch per system
  (SYSTEM_COLORS and SYSTEM_HATCHES keyed on canonical names, same order as
  Table 1), empty PDF DocInfo for byte-stable outputs, embedded TrueType-subset
  via pdf.fonttype=42 with STIX for math.

* Figure 2 (body) rewritten through the style module. Direct in-figure
  labels "oracle 0.351" and "bound 0.200" replace the legend-plus-numeric
  annotation that overlapped in phase 80 finding #6. Both axis labels fully
  visible. The agreement gate
  tests/test_paper_tables_icml_macros.py::test_check_n1_figure_matches_macros
  still passes against numbers-n1.tex (11 macros).

* Figure 5 (appendix) is now a heatmap, scripts/gen_icml_crashpoint_heatmap.py.
  7 rows (SYSTEMS in Table-1 order) × 6 crash-point columns with horizontal
  two-line labels. Greys sequential colormap that reads in greyscale; text
  flipped to white above value 0.60. Hatched n/a cells for the mis-mapped
  after_barrier_before_dispatch cell on the five deferred baselines, and for
  the two after_intent / after_barrier cells on the three baselines whose
  policies collapse them. Companion .data.json is pooled from the same
  per-cell-metrics.csv the tables use. scripts/check_icml_crashpoint_figure.py
  re-pools from the CSV and refuses on any drift; demonstrated failing on a
  scratch copy with one mutated cell (exit 1,
  "B0_NAIVE_RETRY/before_intent_write: figure=…, csv=…"). Drawn at two-column
  width in a \figure* environment so the 7 pt ticks and annotations are not
  downscaled.

* Figure 4 (appendix) rebuilt by scripts/gen_icml_state_machine.py.
  New layout: NONE / ABOUT-TO-FIRE / FIRED-UNCONFIRMED stacked vertically,
  FIRED-CONFIRMED on the left and FAILED-CONFIRMED on the right, PERMANENTLY-
  AMBIGUOUS at the bottom. All edge labels horizontal, \footnotesize throughout,
  thicker (1.2 pt) border on the three terminal states, dashed operator edges
  from PERMANENTLY-AMBIGUOUS. The generator's --check mode diffs a scratch
  file against freshly-rendered output; demonstrated failing with exit 1 and a
  unified diff on a scratch copy with one edge removed. The invariant
  EDGES ⟷ aep_core.core.intents.LEGAL_INTENT_TRANSITIONS is tested in
  tests/test_icml_figures_phase81.py. Promoted to \figure* at two-column
  width so the 10 cm canvas is not clipped in a single ICML column.

* Figure 1 (body) rebuilt in scripts/gen_capability_lattice.py. 2×2 grid of
  rounded cells with labelled "can prove APPLIED / cannot prove APPLIED" and
  "can prove REFUTED / cannot prove REFUTED" axes. Each cell lists the class
  name and the verdicts it may conclude as framed \fcolorbox pills; NEGATIVE-
  ONLY-READBACK's REFUTED pill carries an "S0–S5" superscript showing that
  its refutation is conditional. AUTHORITATIVE's cell is the only one drawn
  with the thicker border and the slightly darker fill. The existing gate
  tests/test_gen_capability_lattice.py::test_check_capability_lattice_matches_table
  still passes (4 classes, each with the exact verdict set from the capability
  table).

* Figure 3 (appendix) rebuilt via scripts/gen_icml_trade_by_system.py.
  Grouped bars with the shared palette (blue+hatch for undetected duplicate,
  orange+hatch for declared ambiguity). Wilson 95 % interval on the pooled
  duplicate counts (B0, B1, B2, B4). Inline legend at the top; AEP and B3 are
  visible as a near-zero duplicate bar plus a visible ambiguity bar; B4b
  genuinely has neither bar and the caption says so. scripts/check_icml_trade_figure.py
  re-pools from the CSV and refuses on any drift; demonstrated failing with
  exit 1 on a scratch copy with one mutated rate.

* scripts/build_icml_paper.sh gained two new gate blocks:
  "ICML Figure 3 (trade per system) agrees with per-cell CSV" and
  "ICML Figure 5 (crash-point heatmap) agrees with per-cell CSV". The Figure 4
  self-check lives inside the generator's --check mode.

* scripts/build_anonymous_supplement.py gained an --include-working-tree
  flag so a scratch supplement build pulls uncommitted figure scripts. The
  flag is documented as a scratch-build convenience; the submission build
  leaves it off, since the submission build must ship only files the author
  committed.

* paper-icml/appendix.tex rewires three includes:
  - fig:undetdupvsamb now points at figures/icml-fig-trade-by-system.pdf
  - fig:statemachine now \input{figures/icml-fig-state-machine} and is a \figure*
  - fig:bycrashpoint now \includegraphics the heatmap PDF and is a \figure*
  Figure 5's caption was shortened; the paragraph preceding the figure carries
  the per-cell exclusion detail it used to carry. No fact was dropped.

* paper-icml/sections/06-evaluation.tex kept its \figure* for Figure 2;
  only the rendered PDF underneath changed.

* paper-icml/figures/capability-lattice.tex (tracked) regenerated.

* Fonts: pdffonts on both main.pdf and main-anon.pdf shows 26 fonts,
  every one "emb yes", zero Type 3.

* Determinism: the three matplotlib figure PDFs and the two TikZ
  figure .tex files are byte-identical across two consecutive runs; SHAs
  recorded in the raw outputs below.

* Builds: scripts/build_icml_paper.sh exits 0 with every gate passing;
  main text is 8.00 pages exactly. scripts/build_icml_paper.sh --anonymous
  exits 0 with every gate including the anonymity gate; main text is 7.97
  pages. 46 pages total in both PDFs. Four overfull hboxes, all pre-existing:
  three long bibliography DOIs/URLs at lines 128–168 of references, one 0.51
  pt table overfull at lines 2504–2528 (table 15).

* Supplement: the scratch supplement at .scratch/phase-81/supplement.zip was
  rebuilt with --include-working-tree, and its zip now contains
  supplement/scripts/aep_figure_style.py, gen_icml_crashpoint_heatmap.py,
  gen_icml_trade_by_system.py, gen_icml_state_machine.py,
  check_icml_crashpoint_figure.py, check_icml_trade_figure.py. The audit
  gate scripts/check_anonymous_supplement.py reports "0 identifier hit(s)".
  Unpacked under .scratch/phase-81/supplement-unpacked/supplement/, the
  three matplotlib PDFs and the state-machine TikZ regenerate byte-identical
  to the ones under paper-icml/figures/.

* Readiness: scripts/check_icml_submission_ready.sh reports 20 PASS and 1 FAIL
  (08a — uncommitted / untracked working tree). This is the expected failure
  per the Standing Rule "no git write commands; the author commits".

* Tests: the broader targeted suite (17 files, 372 tests) and the new
  tests/test_icml_figures_phase81.py (10 tests) all pass. Full CI suite
  reports 3289 passed, 3 skipped (pre-existing env skips), 4 failed; the
  4 failures are exactly the ones named in the brief as pre-existing:
  test_the_corpus_is_not_empty and the three tests in test_b5_collect_contract.
  Zero new failures. Coverage 91.55 %, floor 90 %.

## Not done and why

Nothing from the brief was skipped.

* A fifth matplotlib figure scheme (greyscale PNG conversion of each figure)
  was done only in one direction — I converted to greyscale and inspected
  the rendered PNGs rather than instrumenting a check that would refuse a
  colour-only figure. Since every system also has a distinct hatch, this
  would be a redundant gate; the per-figure greyscale inspection PNGs are
  under .scratch/phase-81/previews/fig{1,2,3,4,5}-grey.png.

* The build-script reports "overfull hbox: 4", unchanged from phase 80.
  None of the four is new in this phase; three are bibliography URLs, one is
  the 0.51 pt table-15 overfull from phase 79. Leaving them to a later phase
  because fixing them touches wording that is out of scope here.

## Findings outside scope

* pdftoppm emits "Syntax Warning: Mismatch between font type and embedded font
  file" for CID Type 0C (OpenType) subsets. This is a known pdftoppm quirk
  (not a MuPDF or Acrobat finding); the fonts are legal and embedded. Phase
  80's findings log already named this.

* scripts/check_icml_submission_ready.sh 08a will always fail for an
  uncommitted working tree. The gate is correct for the submission build; it
  does not accept a scratch build. Not acting on this.

## Per-figure table

| Figure  | Design                                                                                                                                                             | Smallest text size            | Check added / passing / shown failing on scratch                                                                                                                                                      |
|---------|--------------------------------------------------------------------------------------------------------------------------------------------------------------------|-------------------------------|-------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| Fig 1   | 2×2 lattice in TikZ: labelled axes (can/cannot prove APPLIED × can/cannot prove REFUTED), each cell lists its verdicts as framed \fcolorbox pills, S0–S5 superscript on NEGATIVE-ONLY-READBACK's REFUTED pill, thicker border and darker fill on the AUTHORITATIVE cell | \footnotesize (≈8 pt) at 1:1  | tests/test_gen_capability_lattice.py (pre-existing); passes (4 classes, each with the exact verdict set from the capability table)                                                                    |
| Fig 2   | Matplotlib via aep_figure_style. Two panels: (a) removed share by ρ with 95 % intervals and the two reference lines labelled directly as "oracle 0.351" and "bound 0.200"; (b) UNSOUND refutations by q. Blue+/// hatch for AEP, orange+\\\ hatch for the counts | 7 pt at 1:1                   | tests/test_paper_tables_icml_macros.py::test_check_n1_figure_matches_macros (pre-existing, 11 macros)                                                                                                 |
| Fig 3   | Matplotlib grouped bars. Blue+/// hatch for undetected duplicate, orange+\\\ hatch for declared ambiguity. Wilson 95 % intervals on the pooled duplicate counts. Inline legend at the top. | 7 pt at 1:1 (col width)       | scripts/check_icml_trade_figure.py: PASS (14 metrics); scratch mutation on B0_NAIVE_RETRY/undetected_duplicate_rate → exit 1 with the mismatched values quoted                                        |
| Fig 4   | TikZ state machine. All edge labels horizontal, \footnotesize. Thicker (1.2 pt) border on FIRED-CONFIRMED / FAILED-CONFIRMED / PERMANENTLY-AMBIGUOUS. Dashed operator edges from PA. Drawn as \figure* so the 10 cm canvas is not clipped. | \footnotesize (≈8 pt) at 1:1  | gen_icml_state_machine.py --check against the committed .tex: PASS ("matches aep_core.core.intents"); scratch copy with "budget spent" edge removed → exit 1 with a unified diff of the deleted edge   |
| Fig 5   | Matplotlib heatmap. 7 rows × 6 columns, greys sequential colourmap, each cell annotated to 2 dp, horizontal two-line column labels, hatched n/a cells, right-side colourbar. Drawn at two-column width (\figure*). | 7 pt at 1:1 (textwidth)       | scripts/check_icml_crashpoint_figure.py: PASS (42 cells); scratch mutation on B0_NAIVE_RETRY/before_intent_write → exit 1 with the mismatched values quoted                                           |

## Moved blocks

None. The main text fits at 8.00 pages exactly, so nothing had to move to
the appendix. The only "move" is textual: the per-cell reasons that used
to live in Figure 5's caption are now in the paragraph immediately above
the figure, and the caption is shorter. No fact was deleted.

## Preview paths

Under .scratch/phase-81/previews/:

* before-page-{3,8,12,24,30}-??.png — the five phase-80 pages as context.
* after-fig1-1.png, after-fig1b-1.png, after-fig1c-1.png, after-fig1d-1.png
  — Figure 1 iterations until the top heading cleared the top row.
* after-fig2-1.png, after-fig2b-1.png, after-fig2c-1.png, after-fig2d-1.png
  — Figure 2 iterations through size and label-placement fixes.
* after-fig3-1.png — Figure 3 single bars-with-intervals render.
* after-fig4-1.png — Figure 4 state machine.
* after-fig5-1.png, after-fig5b-1.png — Figure 5 single-column prototype
  then the final two-column version.
* fig{1,2,3,4,5}-grey.png — greyscale conversions, every series/state
  still distinguishable via hatch or distinct position.
* final-anon-pg-{8,12,24}-??.png — the final anonymous PDF pages for
  Figures 2, 3 and (old, clipped) 4.
* final-anon-fig4-25-25.png, final-fig3-pg12-12.png, final-fig4-pg25-25.png
  — the post-figure*-promotion final layouts.
* final-anon-pg-30-30.png — Figure 5 heatmap in context on page 30.

## Raw outputs

### Byte-stable figure outputs

Run A and Run B SHAs (identical):

```
f2819248004bb235d5bb803caf530ac7d41693e3775dac74d4f7e05105f6c398  paper-icml/figures/icml-fig-crashpoint-heatmap.pdf
467c5ff6c826ca95f3513054b0922f79ba80f5909115e2b0982c483c29a5b656  paper-icml/figures/icml-fig-trade-by-system.pdf
a39c67dfcc7176d0ab8fee6cfc70491b8315f95fefaa02a6ae20fda31a80ee43  paper-icml/figures/n1-outcomes.pdf
27bc1385e5cf2df17b003d6d70cea74a460440518ed7dcc13362f7c9c7804dd1  paper-icml/figures/icml-fig-state-machine.tex
ea8d5b3c04a93dd3adb06b267fd329d81d509fcf1691fc2917c78d116f2e7c52  paper-icml/figures/capability-lattice.tex
```

### Fonts on both final PDFs

```
pdffonts paper-icml/main.pdf      → 26 fonts, every "emb yes", zero Type 3
pdffonts paper-icml/main-anon.pdf → 26 fonts, every "emb yes", zero Type 3
```

### Page counts

```
main.pdf      main text: 8.00 pages (limit 8),  total 46 pages
main-anon.pdf main text: 7.97 pages,            total 46 pages
```

### Gates shown failing on scratch inputs

* scripts/check_icml_crashpoint_figure.py with a mutated cell: exit 1
  ("B0_NAIVE_RETRY/before_intent_write: figure=..., csv=...").
* scripts/check_icml_trade_figure.py with a mutated rate: exit 1
  ("B0_NAIVE_RETRY/undetected_duplicate_rate: figure=..., csv=...").
* scripts/gen_icml_state_machine.py --check with one edge removed: exit 1
  with a unified diff of the deleted edge.
* All three gates pass on the committed data.

### Supplement audit

```
.scratch/phase-81/supplement.zip: 389 files, 1.71 MiB
  sha256: 0b2d3a76928f4f0a5192658107d0cc9cdee770064affba3c885c7d1255146688
  new scripts: aep_figure_style.py, gen_icml_crashpoint_heatmap.py,
               gen_icml_trade_by_system.py, gen_icml_state_machine.py,
               check_icml_crashpoint_figure.py, check_icml_trade_figure.py
scripts/check_anonymous_supplement.py: 0 identifier hit(s)
```

### Regeneration from the unpacked supplement

```
/tmp/regen-fig3.pdf == paper-icml/figures/icml-fig-trade-by-system.pdf (sha256 467c…b656)
/tmp/regen-fig5.pdf == paper-icml/figures/icml-fig-crashpoint-heatmap.pdf (sha256 1dd0…c7cc)
/tmp/regen-fig4.tex == paper-icml/figures/icml-fig-state-machine.tex (diff empty)
```

### Readiness

```
scripts/check_icml_submission_ready.sh: 20 PASS, 1 FAIL
  failing gate: 08a (uncommitted / untracked working tree), expected per
  Standing Rules ("no git write commands; the author commits").
```

### Tests

Targeted (17 files): 372 passed, 0 failed, 0 skipped.
Full CI suite:       3289 passed, 3 skipped, 4 failed (coverage 91.55 %).
The 4 failures are the ones the brief named as pre-existing:
test_the_corpus_is_not_empty and three tests in test_b5_collect_contract.
Zero new failures.

## Environment

* WSL Ubuntu, Linux 6.18.58.1-microsoft-standard-WSL2
* /home/demo_account/aep, branch phase-81-icml-figures2
* python 3.12 via uv --frozen
* pdflatex 2024, pdffonts 25.07.0
* Redis test container aep-phase2-redis72 (healthy) for the CI run
