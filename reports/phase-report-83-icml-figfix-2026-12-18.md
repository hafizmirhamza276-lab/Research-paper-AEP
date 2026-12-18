# Phase 83 (ICML-15): Figure 1 and Figure 4 layout fix

Date: 2026-12-18. Branch: `phase-83-icml-figfix`. Nothing is committed; the
author commits the tree.

## What was wrong

Reading the rendered `paper-icml/main-anon.pdf` at 300 dpi showed two real
layout defects the phase-81 agreement gates could not see (those gates only
check the lattice-vs-table and the state-machine-edges-vs-code agreements,
not how the TikZ actually lands on the page).

### Figure 1 (capability lattice), page 3

- The AUTHORITATIVE box and the POSITIVE-ONLY box physically touched.
  The italic note "evidence sufficient both ways" sat ON the shared
  border -- the horizontal rule bisected the italic text at pixel row
  576 of the 300-dpi raster (100% dark across the note's 351 px width).
- Same bug on the right column: the NEGATIVE-ONLY-READBACK note
  "REFUTED only under S0--S5; a rise proves nothing" was crossed by
  the top border of NO-READBACK at pixel row 581 (100% dark across the
  306 px width).
- The underlying cause was that phase-81 declared `minimum height=1.60 cm`
  but the cells' natural content (title + 3 pills + 2-line italic note +
  inner ysep) grew to ~1.90 cm, so the two rows centred at y=+/-0.90
  overlapped by 0.10 cm in TikZ coordinates.

### Figure 4 (state machine), page 25

- The self-loop label "unknown; budget left" sat at the midway point of
  the loop on the LEFT of FIRED-UNCONFIRMED, and the FU -> FC edge
  label "read-back applied" sat just above -- `pdftotext -bbox-layout`
  measured a 0.88 pt vertical overlap between the two blocks.
- The diagonal edge labels "declared success", "declared failure",
  "read-back applied" and "authoritative absence" all had the edge
  line running through the middle of the label, because the labels
  carried no background fill.
- The two edges entering FIRED-CONFIRMED (one from ABOUT-TO-FIRE, one
  from FIRED-UNCONFIRMED) ended at the same default anchor on FC's
  east side -- the two arrowheads coincided, and the pair read as one
  bidirectional edge. Same bug on FAILED-CONFIRMED.

## The new gate (step 2 of the prompt)

`scripts/check_icml_figure_layout.py` is new. Companion test is
`tests/test_check_icml_figure_layout.py`. Wired into
`scripts/build_icml_paper.sh` right after the ICML page-limit check, so
every build (normal and anonymous) runs it against the staged PDF. The
supplement already includes `scripts/` by prefix so the new gate ships
to the supplement automatically; the non-anon exclusion list was not
touched.

The gate makes two checks per figure:

1. **Text-text proximity.** For every pair of text lines in the figure
   region (everything above the `Figure N.` caption on that page), fail
   if the two lines overlap horizontally at all AND their vertical gap
   is less than `MIN_VGAP_PT` = 1.0 pt. 1.0 pt is tight enough to flag
   the sub-point collisions of interest (an italic note sitting on top
   of the next cell's title; a self-loop label meeting an edge label)
   while still passing the legitimate 1.1--3.5 pt line-spacing of a
   two-line node title like `NEGATIVE-ONLY-READBACK` or
   `FIRED-UNCONFIRMED`.

2. **Border crossing (pixel).** For each known italic note phrase in
   Figure 1, find its PDF-space bbox from the layout output, convert
   to pixels on a 300 dpi raster (Pillow), and fail if:
   - a continuous horizontal dark line is within 5 pixels of the note's
     top or bottom spanning >= 50% of the width (border adjacent to
     text), OR
   - a row INSIDE the note's y-range is >= 85% dark across the note's
     x-span (a border running THROUGH the text). Italic text strokes
     at scriptsize cap well below 0.85, so this fires on a drawn rule
     and ignores dense italic rows.

### Gate shown failing on the BROKEN PDFs

Captured output in `.scratch/phase-83/gate-before.txt`:

```
FAIL  paper-icml/main-anon.pdf
  main-anon.pdf: Figure 1 (page 3): two lines too close (y-gap=0.70 pt, threshold 1.0 pt):
      A: 'evidence sufficient both ways' @ x=[90.5,174.7] y=[133.04,139.05]
      B: 'POSITIVE - ONLY' @ x=[100.8,164.8] y=[139.75,147.81]
  main-anon.pdf:   Figure 1 (page 3): border-line CROSSING italic note 'evidence sufficient both ways' at pixel row 576 (fraction dark = 1.00, text width = 351px; threshold 0.85)
  main-anon.pdf:   Figure 1 (page 3): border-line CROSSING italic note 'S5; a rise proves nothing' at pixel row 581 (fraction dark = 1.00, text width = 306px; threshold 0.85)
  main-anon.pdf: Figure 4 (page 25): two lines too close (y-gap=-0.88 pt, threshold 1.0 pt):
      A: 'read-back applied' @ x=[191.7,255.7] y=[185.18,193.19]
      B: 'unknown;' @ x=[211.0,246.7] y=[192.31,200.33]
```

### Gate passing on the FIXED PDFs

```
PASS  paper-icml/main-anon.pdf: Figure 1 and Figure 4 layout OK
PASS  paper-icml/main.pdf: Figure 1 and Figure 4 layout OK
```

### Tests

`tests/test_check_icml_figure_layout.py` carries 6 unit tests on the
`_check_text_overlap` logic driven by synthetic `Line` objects built
with the exact bbox numbers measured on the broken PDF (plus the
legitimate 1.15 pt `NEGATIVE - ONLY -` + `READBACK` title wrap that
MUST NOT fire), and 1 integration test that runs the script against
the current built `paper-icml/main-anon.pdf` and asserts PASS. All 7
pass.

## Figure 1 fix (step 3)

`scripts/gen_capability_lattice.py`:
- Row centres moved from y=+/-0.90 to y=+/-0.95 cm.
- Inner y-padding of each cell: `inner ysep=2.5pt` (explicit, same as
  default) with `inner xsep=2.5pt`.
- Content tightened: title-to-pills spacer `\[2pt]` -> `\[1pt]`,
  pill-to-pill spacer `\[1pt]` -> `\[0pt]`, pills-to-note spacer
  `\[3pt]` -> `\[1pt]`. Natural cell height drops from ~1.90 cm to
  ~1.75 cm, so the vertical gap between the two rows turns from NEG
  0.10 cm (overlap, the bug) to POS 0.15 cm (4.3 pt, above the 1 pt
  gate threshold).
- Column headings `can prove APPLIED` / `cannot prove APPLIED` moved
  from y=2.25 to y=2.15 so they stay clear of the top-row cell border
  after the row centres moved up.
- S0--S5 superscript marker preserved on the REFUTED pill of
  NEGATIVE-ONLY-READBACK (unchanged from phase 81).
- Single-column width (fits ICML's 240 pt = 8.46 cm): kept the column
  centres at x=0 and x=3.6 and cells at `minimum width=3.3cm` so the
  figure still fits a single column. `figure*` and moving material to
  the appendix were not needed; see the Section 8 trim below for the
  one small page-budget change that WAS needed to keep the non-anon
  build inside 8.0 pages.

The `check_capability_lattice_matches_table.py` agreement gate still
passes.

## Figure 4 fix (step 4)

`scripts/gen_icml_state_machine.py`:
- Every edge label now carries `fill=white, inner sep=1.5pt` so the
  edge line stops at the label's edge and does not strike through
  "declared success", "declared failure", "read-back applied",
  "authoritative absence", "CAS + barrier", "anything else",
  "budget spent" or "unknown; budget left".
- Added an optional per-edge "destination anchor" to the `EDGES` dict.
  ATF -> FC now ends at `fc.north east`; FU -> FC ends at `fc.south east`.
  ATF -> FLC ends at `flc.north west`; FU -> FLC ends at
  `flc.south west`. The two incoming arrowheads at each terminal land
  on different points of the border, so the pair reads as two edges,
  not one bidirectional edge.
- Self-loop label changed from a two-line `unknown;\\budget left`
  placed `left=2pt` of the loop midway (which collided with
  "read-back applied") to a one-line `unknown; budget left` placed
  `xshift=-18pt, yshift=-18pt` from the midway, i.e., diagonally
  below-and-left of the loop midpoint -- clear in x of
  FIRED-UNCONFIRMED (right edge of the label is ~1.2 cm from the
  node's centre) AND in y of "read-back applied" above.

The generator still asserts `EDGES == LEGAL_INTENT_TRANSITIONS`
(SystemExit if they disagree), and `--check` on the committed TikZ
file fails with exit 1 when one edge is removed:

```
$ sed -i '/declared success/d' .scratch/phase-83/sm-scratch.tex
$ uv run python scripts/gen_icml_state_machine.py --check .scratch/phase-83/sm-scratch.tex
  (diff printed)
gen_icml_state_machine: .scratch/phase-83/sm-scratch.tex differs from the generated output.
$ echo $?
1
```

## Text fixes (step 5)

Section 1 (`paper-icml/sections/01-introduction.tex`):

```
- Automated callers --- data pipelines, workflow orchestrators, retrying batch
- jobs,\ifagentstudy{} and, increasingly, LLM-based agents,\fi{} are the new
+ Automated callers --- data pipelines, workflow orchestrators, retrying batch
+ jobs\ifagentstudy{} and, increasingly, LLM-based agents\fi{} --- are the new
```

The opening em dash now has a closing partner; the comma splice is gone.

Section 9 in the rendered output is `paper-icml/sections/08-threats.tex`:

```
- ... run at the delay, timeout
- and error rates \cref{sec:eval-setup} states. ...
+ ... run at the delay, timeout
+ and error rates that \cref{sec:eval-setup} states. ...
```

The `that` restores the subordinate clause.

### Other unpaired em dashes in `paper-icml/sections/`

Grep (sentence-level scan) found two more sentences with a single
`---`. Both are legitimate stylistic uses (the dash serves as a
connector equivalent to "but" or "namely", not as the opener of a
parenthetical that would need a closer), so neither was changed:

1. `01-introduction.tex`: "This is a systems fact, not a learning
   problem --- but every machine-learning system ..." -- the dash
   joins two independent clauses; a semicolon or `but` after a comma
   would work too but the dash is correct as-is.
2. `01-introduction.tex`: "AEP's typed outcomes are classified against
   a four-class endpoint-capability lattice --- AUTHORITATIVE,
   POSITIVE-ONLY, ..." -- the dash introduces an inline enumeration;
   a colon would work too but the dash is correct as-is.

## Page budget (step 6)

The anon main text was at 8.00 pages at phase 82, so there was zero
slack. The required text fix in Section 1 (adding `---` and removing
two commas) and Section 9 (adding `that `) reflowed the paragraphs
enough to tip the NON-anonymous main text from 8.00 to 8.02. The
anonymous build (shorter author byline) stayed at 8.00.

To restore the 8-page budget on the non-anon build, Section 8
"Artifact Availability" (`paper-icml/sections/09-artifact.tex`) was
tightened by 3 source lines: the prose list of artifact components
was shortened and the two-sentence pointer paragraph collapsed to
one. Nothing was deleted -- the full artifact-availability text
remains in Appendix Q (`app:artifact`), which the section still
references. This is exactly the task's "move something else out of
the body into the appendix with a pointer" permission.

Page counts after all fixes:

- `paper-icml/main-anon.pdf`: main text = 7.95 pages (anon byline),
  total 46 pages. Was 8.00 at phase 82; freed 0.05 pages.
- `paper-icml/main.pdf`: main text = 7.98 pages (real byline),
  total 46 pages. Was 8.00 at phase 82; freed 0.02 pages.

Fonts: all embedded, no Type 3 (poppler shows four "mismatch between
font type and embedded font file" syntax warnings; these are also
present in the HEAD main-anon.pdf and are a poppler warning about
how the font is declared, not that it is missing; `check_icml_submission_ready.sh`
04c/04d pass).

## Supplement and Overleaf bundle (step 7)

- The supplement audit at `check_anonymous_supplement.py` still PASSES
  (0 problems). The new `scripts/check_icml_figure_layout.py` ships
  via the `scripts/` prefix include and is NOT in the exclude list,
  so the supplement carries it. The paired test ships through the
  `tests/` prefix.
- The Overleaf bundle was rebuilt (`bash scripts/build_overleaf_bundle.sh`):
  33 files, 528 793 bytes; zip is 195 629 bytes, sha256
  `26a21fc504d5db22557a2e2d18ae01d0c5099ad948bb46c13446cd7ba8ac8f18`;
  audit `0 problem(s)`; compile check PASS (pages=46, references at
  page 9, main pages=7.95, text identical to `main-anon.pdf` after
  whitespace normalisation across 38 926 words).

## Test results (step 8)

- Full suite: `uv run --frozen pytest -q`: 3 287 passed, 37 skipped,
  2 warnings, **4 failed** -- exactly the 4 known failures listed in
  the phase-82 report (`tests/test_b5_collect_contract.py` x3 and
  `tests/test_scripted_plan_is_frozen.py::test_the_corpus_is_not_empty`).
  No regression from phase 82; the new test file
  `tests/test_check_icml_figure_layout.py` adds 7 passing tests.
- Targeted: the Figure 1, Figure 3, Figure 4, Figure 5 and page-gate
  tests (`test_gen_capability_lattice.py`, `test_icml_figures_phase81.py`,
  `test_check_icml_pages.py`, `test_check_icml_figure_layout.py`,
  `test_icml_anonymity.py`): 88 passed.
- `scripts/check_icml_submission_ready.sh`: 20 PASS, 1 FAIL -- the
  single failure is 08a (tracked files are not clean), exactly as the
  prompt allowed because nothing is committed.

## Preview PNGs

- Figure 1 before the fix: `/home/demo_account/aep/.scratch/phase-83/before-fig1-hires-crop.png`
- Figure 4 before the fix: `/home/demo_account/aep/.scratch/phase-83/before-fig4-25.png`
- Figure 1 after the fix:  `/home/demo_account/aep/.scratch/phase-83/after-fig1-crop.png`
- Figure 4 after the fix:  `/home/demo_account/aep/.scratch/phase-83/after-fig4-crop.png`

All four are 300 dpi renders cropped to the figure region.

## Nothing blocked

Every gate the task named passes on the rebuilt PDFs and on the
Overleaf bundle; only the expected uncommitted-tree 08a failure and
the four pre-existing suite failures remain.
