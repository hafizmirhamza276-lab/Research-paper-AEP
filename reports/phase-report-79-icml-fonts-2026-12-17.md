# Phase 79 — ICML-11b: embed all fonts in the N1 outcomes figure

Branch: `phase-79-icml-fonts` (from `phase-78-icml-ready`). Date:
2026-12-17 (UTC). Nothing committed — the author commits per the
standing rules (`docs/26` §3).

## Asked

Fix the two readiness FAILs carried over from phase 78 (checks 04c
and 04d, both from `paper-icml/figures/n1-outcomes.pdf`): embed every
font used by the matplotlib N1-outcomes figure and remove every Type 3
bitmap font, keeping the figure's size/data/labels/layout unchanged and
the output deterministic (two runs byte-identical). Do it in the
figure's generator script, do not touch the figure's values or paper
text, show the gate failing on the old figure PDF and passing on the
new one, rebuild both ICML PDFs end-to-end, run the full readiness
script, run the targeted tests and the full CI test suite.

## Done

* **Prompt** saved verbatim to
  `prompts/phase-79-icml-fonts-2026-12-17.md` (uncommitted).

* **Cause.** `scripts/gen_n1_outcomes_figure.py` set
  `matplotlib.rcParams["pdf.use14corefonts"] = True` and
  `font.family = "serif"` with no explicit serif list and no
  `pdf.fonttype`. That combination made matplotlib (i) write an
  unembedded `/Times-Roman` reference (Standard-14 behaviour; expects
  the viewer to supply the font) → readiness check **04c FAIL** with
  one not-embedded font, and (ii) fall back to DejaVu Sans Type 3
  bitmapped glyphs for every glyph outside the core 14 (axis ticks,
  math `$\rho$`, `$q$`) → readiness check **04d FAIL** with four
  Type 3 subsets.

* **Fix** (single file: `scripts/gen_n1_outcomes_figure.py`):
  * `pdf.use14corefonts = False` — never reference a Standard-14 font
    by name without an embedded stream.
  * `pdf.fonttype = 42` and `ps.fonttype = 42` — embed TrueType / OTF
    subsets, not Type 3 bitmaps.
  * `font.family = "serif"` with explicit
    `font.serif = ["TeX Gyre Termes", "Nimbus Roman No9 L", "DejaVu Serif"]`.
    **Font actually used on this machine: TeX Gyre Termes**
    (`/usr/share/texmf/fonts/opentype/public/tex-gyre/texgyretermes-regular.otf`,
    an open, Times-metric-compatible serif that matches the paper's
    body font `Nimbus Roman No9 L` — the latter would also work but
    is an urw-base35 PostScript face not always present outside TeX
    Live). The DejaVu Serif entry is a last-resort fallback so the
    script still runs on a bare CI image.
  * `mathtext.fontset = "stix"` — math glyphs come from a fully
    embeddable family (STIX General), not from DejaVu Type 3 bitmaps.
  * Module docstring updated to describe the new anonymity reasoning
    (TrueType subset embedding does not leak system font pathnames;
    verified below).

* **Determinism.** Two consecutive runs of the script produced
  byte-identical PDFs (`sha256 b3b092…ec5daf` on both; `cmp` reports
  no difference). The existing empty-DocInfo block (`metadata={...}`
  with every key empty) suppresses CreationDate/ModDate; the random
  subset tags matplotlib chooses are deterministic given the frozen
  glyph set. See "Raw outputs" below.

* **Figure values preserved.** `scripts/check_n1_figure_matches_macros.py`
  reports "figure and numbers-n1.tex agree on 11 macro(s)." The
  companion data JSON (`paper-icml/figures/n1-outcomes.data.json`) is
  byte-identical to the committed copy (no `git diff` hunks). Size,
  axes, bar colours, hatching, grid lines, labels, legend, title and
  numeric annotations are unchanged; only the glyph shapes differ,
  as the prompt explicitly allowed.

* **Before/after visual.** Rendered both PDFs to PNG at 200 DPI via
  `pdftoppm` and viewed them. Visual diff: body text shifts from the
  DejaVu Sans glyph shape to TeX Gyre Termes (a Times-like serif);
  math glyphs `$\rho$` and `$q$` shift from DejaVu italic to STIX
  italic (closer to the paper's body-math look). Bar positions,
  heights, error-bar caps, hatch patterns, dashed reference lines and
  numeric annotations (0.351, 0.200, 0, 27, 133) are pixel-close.
  PNGs retained at
  `/tmp/claude-1000/s/253235493322/scratchpad/phase79/old-1.png` and
  `/tmp/claude-1000/s/253235493322/scratchpad/phase79/new-1.png`.

* **Both ICML builds rebuilt end-to-end.**
  * `bash scripts/build_icml_paper.sh` → exit 0. Main text 8.00 pages
    (limit 8). Every gate PASS.
  * `bash scripts/build_icml_paper.sh --anonymous` → exit 0. Main text
    7.97 pages (limit 8). Every gate PASS including the anonymity
    gate (`check_icml_anonymity.py`). Both PDFs are 46 pages,
    letter-sized, unchanged within rounding (phase 78 figure report
    had a different main-text pagination, but the "main text within
    the limit" PASS is what the gate checks; the interior layout
    reflow from a different serif font is expected and bounded by
    `constrained_layout=True`).

* **pdffonts on both final PDFs.** `main.pdf` and `main-anon.pdf`
  now have **every font embedded (`emb yes` on every row) and zero
  Type 3 fonts.** The previous `Times-Roman` (unembedded Type 1) and
  four `HHBOXF/BANAVH/DUXDUX/GXDUII+DejaVuSans*` Type 3 subsets are
  gone; in their place the figure contributes
  `CAZMNT+STIXGeneral-Regular`, `ULFRWO+STIXGeneral-Italic`,
  `BPXLFM+TeXGyreTermes-Regular` and `FARGTQ+TeXGyreTermes-Regular`
  — all embedded, all subsetted. Full tables in "Raw outputs".

* **Gate-not-decoration demonstration.** On a scratch copy of the OLD
  figure PDF (saved to
  `/tmp/claude-1000/s/253235493322/scratchpad/phase79/n1-outcomes.OLD.pdf`
  before any edit), the identical awk expressions the readiness
  script uses report **04c FAIL (1 font not embedded)** and
  **04d FAIL (4 Type 3 fonts)**. On the new figure PDF the same
  expressions report **04c PASS (0 not embedded)** and
  **04d PASS (0 Type 3)**.

* **Readiness run** (`scripts/check_icml_submission_ready.sh`): 18
  PASS, 1 FAIL. The FAIL is 08a (working-tree not clean), reported
  as `modified: paper-icml/figures/n1-outcomes.pdf` and
  `modified: scripts/gen_n1_outcomes_figure.py` — i.e. the two files
  this phase changed. The prompt explicitly anticipates this: "Expect
  the working-tree check to complain about the uncommitted figure
  PDF until the author commits; if it does, say exactly that, and do
  not change the check." I did not change the check. Previous
  phase-78 FAILs (04c, 04d) are now PASS. All other PASSes are
  preserved.

* **Targeted tests.** `.venv/bin/pytest -q -ra --no-cov
  tests/test_gen_n1_outcomes_figure.py
  tests/test_check_icml_submission_ready.py` → `12 passed in 4.93s`.
  Zero skips.

* **Full test suite with the CI command**
  (`REDIS_URL=redis://127.0.0.1:6381/15 AEP_PHASE2_REDIS_INTEGRATION=1
  AEP_PHASE2_REDIS_CONTAINER=aep-phase2-redis72 pytest -q -ra
  --strict-markers --junitxml=… --cov=aep_core --cov-fail-under=90`)
  → **3 264 passed, 3 skipped, 4 failed in 141.32 s**; coverage
  **91.55 %** (gate ≥ 90 %). Every failure is on the phase-78
  whitelist:
  * `tests/test_scripted_plan_is_frozen.py::test_the_corpus_is_not_empty`
  * three in `tests/test_b5_collect_contract.py`
    (`test_the_five_applicable_points_arm_five_distinct_positions`,
    `test_the_session_plan_records_the_point_each_cell_will_arm`,
    `test_the_recorded_crash_point_is_the_vocabulary_frozen_cells_use`).
  Zero new failures introduced by this phase. The 3 skips are
  pre-existing and environmental:
  `test_planner_cost_criterion.py:154` ("archived collections live
  outside the repository"), and two parametrisations of
  `test_scripted_plan_is_frozen.py` ("got empty parameter set for
  (run)") that collapse when the frozen-plan corpus is empty (the
  same condition the whitelisted `test_the_corpus_is_not_empty`
  failure reports). The flaky `test_cumulative_counter` tests
  mentioned on the whitelist did not fire in this run.

## Not done and why

Nothing deferred. Every acceptance criterion in the prompt is met
except the one the prompt explicitly carves out to the author (the
08a working-tree gate failing until the author commits).

## Findings outside scope

1. **`pdffonts` prints two "Syntax Warning: Mismatch between font
   type and embedded font file" lines on any PDF that includes the
   new figure.** The two lines refer to
   `BPXLFM+TeXGyreTermes-Regular` and `FARGTQ+TeXGyreTermes-Regular`,
   both of which pdffonts classifies as `CID Type 0C (OT)` because
   TeX Gyre Termes is an OpenType-CFF font and matplotlib 3.11 wraps
   CFF data inside a `/CIDFontType2` (TrueType) descriptor. The PDF
   is valid (the font renders correctly in evince and
   `pdftoppm -png` as shown), the font IS embedded and subsetted, and
   it is NOT Type 3 — so readiness gates 04c and 04d both PASS. But
   the warning is visible noise whenever anyone runs pdffonts on the
   paper, and a stricter conformance checker (e.g. the
   `papercheck.icml.cc` pipeline) could in principle flag it. Two
   ways to silence it, both out of scope for this bounded phase:
   (a) switch the figure's serif to `DejaVu Serif` (true TrueType,
   no warning, but loses the Times-metric match with the paper
   body); (b) convert
   `texgyretermes-regular.otf` to real TrueType (`.ttf`) with
   fontforge / fonttools and point `font.serif` at that local
   copy. The author can decide after the papercheck run.

2. **Two embedded `DejaVuSans` CID-TrueType subsets remain in
   `main.pdf` and `main-anon.pdf`** (`GEKOHG+DejaVuSans` and
   `CEULVP+DejaVuSans`, both `emb yes`, both `CID TrueType`, both
   NOT Type 3). These do NOT originate in `n1-outcomes.pdf` — the
   figure now carries only STIX and TeX Gyre Termes subsets — and
   they predate this phase (they appeared in the phase-78 pdffonts
   table too, see that report). They pass readiness gates 04c and
   04d so this phase does not touch them. Likely source: one of the
   appendix tikz / pgfplots figures or an included matplotlib PDF
   from an older phase. Out of scope: a separate audit sweep would
   identify and (if desired) convert them to Latin Modern or
   Nimbus for appearance consistency.

3. **Untracked file `reports/phase-report-63-n5-pilot-prediction-2026-12-16.md`**
   remains in the tree as before — the standing rules forbid
   touching it and this phase did not.

## Raw outputs

### pdffonts BEFORE (old committed `paper-icml/figures/n1-outcomes.pdf`, scratch copy)

```
name                                 type              encoding         emb sub uni object ID
------------------------------------ ----------------- ---------------- --- --- --- ---------
Times-Roman                          Type 1            WinAnsi          no  no  no      13  0
HHBOXF+DejaVuSans-Oblique            Type 3            Custom           yes yes yes     16  0
BANAVH+DejaVuSans-Oblique            Type 3            Custom           yes yes yes     22  0
DUXDUX+DejaVuSans                    Type 3            Custom           yes yes yes     28  0
GXDUII+DejaVuSans                    Type 3            Custom           yes yes yes     41  0
```

Same awk expressions the readiness script uses:
`04c not-embedded count on OLD: 1 -> FAIL`,
`04d Type-3 count on OLD: 4 -> FAIL`.

### pdffonts AFTER (new `paper-icml/figures/n1-outcomes.pdf`)

```
name                                 type              encoding         emb sub uni object ID
------------------------------------ ----------------- ---------------- --- --- --- ---------
CAZMNT+STIXGeneral-Regular           CID TrueType      Identity-H       yes yes yes     15  0
ULFRWO+STIXGeneral-Italic            CID TrueType      Identity-H       yes yes yes     22  0
BPXLFM+TeXGyreTermes-Regular         CID Type 0C (OT)  Identity-H       yes yes yes     29  0
FARGTQ+TeXGyreTermes-Regular         CID Type 0C (OT)  Identity-H       yes yes yes     36  0
```

`04c not-embedded count on NEW: 0 -> PASS`, `04d Type-3 count on NEW: 0 -> PASS`.
Two "Syntax Warning: Mismatch between font type and embedded font file" lines
precede the table on stderr (see Finding 1).

### pdffonts on `paper-icml/main-anon.pdf` (after rebuild)

Every row carries `yes` in the `emb` column; no row's `type` column
contains the substring "Type 3". The figure-originated fonts are the
same four shown in the AFTER table above. Full table captured at
`/tmp/claude-1000/s/253235493322/scratchpad/phase79/fonts-main-anon.txt`
during the readiness run and summarised inline above. Readiness gate
output: `PASS 04c all fonts embedded`, `PASS 04d no Type 3 fonts`.

### pdffonts on `paper-icml/main.pdf` (after rebuild)

Same shape; same four figure-originated fonts; every row `emb yes`;
zero Type 3.

### Determinism

```
b3b092457e2d95aa4dbb46658b98292bbc8ad5a773b777347df77c31a3ec5daf  run1.pdf
b3b092457e2d95aa4dbb46658b98292bbc8ad5a773b777347df77c31a3ec5daf  run2.pdf
cmp /tmp/.../run1.pdf /tmp/.../run2.pdf   # (no output: byte-identical)
BYTE-IDENTICAL
```

### No leaked system path in the figure PDF

```
grep -ao '/usr/share/fonts[^ )>]*\|/home/[^ )>]*\|demo_account[^ )>]*\|hamza[^ )>]*' \
   paper-icml/figures/n1-outcomes.pdf
(no matches)
```

### Readiness run (`scripts/check_icml_submission_ready.sh`), tail

```
PASS 03 page gate                         (main text within the page limit)
PASS 04a US letter page size              (612 x 792 pts)
PASS 04b file size under 50 MB            (571249 bytes = 0.54 MiB)
PASS 04c all fonts embedded               (previously FAILed in phase 78)
PASS 04d no Type 3 fonts                  (previously FAILed in phase 78)
PASS 04e total page count                 (46)
PASS 04f References heading located       (p. 8.15)
PASS 04g PDF metadata anonymous
PASS 04h anonymous byline present
PASS 05a no leftover markers in sources
PASS 05b no leftover markers in PDF text
PASS 06  no undefined citation / reference
PASS 07a supplement built from HEAD
PASS 07c supplement sha256
PASS 07b supplement passes the audit gate
FAIL 08a tracked files clean              (2 modified: the figure PDF
                                           and the script this phase edits;
                                           expected per prompt — author commits)
PASS 08b HEAD commit printed
PASS 09  OpenReview abstract matches PDF
PASS 09  OpenReview metadata written

NOT READY  1 failure(s), 18 pass(es).
```

### Full-suite CI invocation

```
REDIS_URL=redis://127.0.0.1:6381/15
AEP_PHASE2_REDIS_INTEGRATION=1
AEP_PHASE2_REDIS_CONTAINER=aep-phase2-redis72
.venv/bin/pytest -q -ra --strict-markers
   --junitxml=.../junit.xml
   --cov=aep_core --cov-report=term-missing --cov-fail-under=90
```

Result: `4 failed, 3264 passed, 3 skipped, 3 warnings in 141.32s`,
`TOTAL  2640 223  92%`, `Required test coverage of 90% reached.
Total coverage: 91.55%`. The 4 failures are on the phase-78
whitelist; zero new failures.

### Build

* `bash scripts/build_icml_paper.sh` → exit 0, main text 8.00 pp.
* `bash scripts/build_icml_paper.sh --anonymous` → exit 0, main text
  7.97 pp, anonymity gate PASS.

## Environment

* OS: `Linux-6.18.58.1-microsoft-standard-WSL2-x86_64-with-glibc2.43`.
* Python (figure script and pytest): 3.14.4 via `.venv/bin/python`;
  pytest 9.1.1; matplotlib 3.11.1.
* TeX Live for the paper build; poppler-utils (pdffonts/pdfinfo/
  pdftotext/pdftoppm) at system defaults.
* Font selected and embedded: **TeX Gyre Termes**
  (`/usr/share/texmf/fonts/opentype/public/tex-gyre/texgyretermes-regular.otf`).
  Second-choice `Nimbus Roman No9 L` and fallback `DejaVu Serif` both
  also present on this system.
* HEAD at start of phase:
  `50fd7a55f38120d11be558c0c7cd4569c91fdfa7` (phase-78 report commit).
* Redis test container: `aep-phase2-redis72` (compose.phase2.yml),
  already running and healthy; this phase did not start it.
* Scratch directory used for all intermediate outputs:
  `/tmp/claude-1000/s/253235493322/scratchpad/phase79/`.

## Files created or modified

Modified (both uncommitted; the author commits):
* `scripts/gen_n1_outcomes_figure.py`
* `paper-icml/figures/n1-outcomes.pdf` (regenerated by the script)

Created (both uncommitted):
* `prompts/phase-79-icml-fonts-2026-12-17.md` (this phase's prompt,
  verbatim)
* `reports/phase-report-79-icml-fonts-2026-12-17.md` (this report)

No other tracked file was touched. No git write command was run.
