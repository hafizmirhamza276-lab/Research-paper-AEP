# Phase 85 (ICML-17): hyperref link borders

Date: 2026-12-21. Branch: `phase-85-icml-links`. Nothing is committed; the
author commits the tree.

## What was wrong

`paper-icml/icml2027.sty` (vendored) sets its hyperref options -- `pdfborder=0
0 0`, `colorlinks=true`, and the `mydarkblue` link/cite/file/url colour --
inside

```
\ifdefined\nohyperref\else\ifdefined\hypersetup
  \definecolor{mydarkblue}{rgb}{0,0.08,0.45}
  \hypersetup{pdfborder=0 0 0, colorlinks=true, linkcolor=mydarkblue, ...}
\fi\fi
```

at `icml2027.sty` lines 179-198. `paper-icml/main.tex` loaded the style on
line 55 and `\usepackage{hyperref}` on line 70, so `\hypersetup` was undefined
when the style executed and the whole block was silently skipped. Without it,
pdfTeX compiled in hyperref's own defaults: `/Border [0 0 1]` (1-pt
rectangle) plus the per-type `/C` colour -- green for `citecolor`, red for
`linkcolor`, cyan for `urlcolor` -- around every `/Subtype /Link` annotation.
The boxes do not print on paper but every common PDF viewer renders them;
a reviewer would have seen 500+ coloured rectangles.

## The fix

One block in `paper-icml/main.tex` only, immediately after
`\usepackage{hyperref}`:

```
\providecolor{mydarkblue}{rgb}{0,0.08,0.45}
\hypersetup{%
  pdfborder=0 0 0,
  pdfpagemode=UseNone,
  colorlinks=true,
  linkcolor=mydarkblue,
  citecolor=mydarkblue,
  filecolor=mydarkblue,
  urlcolor=mydarkblue,
}
```

Design notes:

* `\providecolor` (xcolor's "define if undefined", parallel to
  `\providecommand`) is used because the style's own `\definecolor` for
  `mydarkblue` never ran. If a future preamble shuffle ever lets the
  style's block run first, `\providecolor` silently leaves that one in
  place.
* `pdftitle` / `pdfsubject` / `pdfkeywords` / `pdfauthor` are deliberately
  NOT set here. The `\ifanonymous` block (lines 149-183 and 237-239 of
  `main.tex`) already wipes those to empty strings on the anonymous build.
  The anonymous DocInfo stays empty by construction.
* The vendored `paper-icml/icml2027.sty` is NOT edited (per task rule).
* The left-margin review-line ruler (`icmlruler`, drawn via
  `\AddToShipoutPicture` inside the style) is NOT a link annotation and
  was untouched; it still appears on every page of both PDFs.

## The gate

`scripts/check_icml_link_borders.py` (new) parses the built PDF's
`/Subtype /Link` annotations end to end -- walking `/Type /ObjStm`
compressed object streams with nothing but `zlib` and `re` (no third-party
PDF library) -- and refuses any annotation whose `/Border` width is > 0
or whose `/Border` entry is missing (hyperref's compiled-in default is
`[0 0 1]`, which the gate treats as a 1-pt visible box). A `/C` triple on
a `/Border [0 0 0]` link is tolerated: with `pdfborder=0 0 0` the box has
zero width even when hyperref still emits `/C`.

Wired into:

* `scripts/build_icml_paper.sh` -- runs on BOTH the normal and the
  anonymous build (new "=== link annotations have no visible /Border or
  coloured box ===" block, just before the anonymity gate).
* `scripts/check_icml_submission_ready.sh` -- new step **04i**, re-runs
  the gate so a stale PDF left from a pre-phase-85 build is caught at
  readiness time too.

## Companion test

`tests/test_check_icml_link_borders.py` (new, 9 tests) drives the parser
against:

* the broken annotation shape `/Border[0 0 1]/C[0 1 0]` -- must fail;
* the fixed annotation shape `/Border [0 0 0]` -- must pass;
* the `colorlinks=true + pdfborder=0 0 0` shape, `/Border [0 0 0]` plus
  `/C [0 0.08 0.45]` -- must pass (zero-width box);
* the missing-`/Border` shape -- must fail (hyperref default is 1-pt box);
* a non-link annotation (e.g. `/Subtype /Widget`) -- must be ignored;
* a compressed `/Type /ObjStm` round-trip with two embedded annotations
  (one broken, one fixed) -- walks the object-stream header, splits the
  sub-objects, and reports exactly 1/2 failures;
* a direct (uncompressed) annotation object -- parsed too;
* an empty PDF -- 0 links, 0 failures;
* the committed `paper-icml/main-anon.pdf` -- the integration check
  that formalises the before/after evidence below.

All 9 pass after the fix. The committed-PDF test failed before the fix
(this is the "failing-before" evidence, captured in
`/tmp/claude-1000/s/898637064185/scratchpad/link-check-BEFORE-fix.txt`).

## Failing-before / passing-after evidence

**Before** (on the committed `paper-icml/main-anon.pdf` as of this
branch's HEAD `d45f9ca`, before the preamble patch was applied):

```
  FAIL  527 of 527 link annotation(s) have a visible /Border or coloured box.
        link has /Border width=1 (visible box); colour=green [0.0, 1.0, 0.0] rect=(414.071, 139.994, 467.988, 150.898)
        link has /Border width=1 (visible box); colour=green [0.0, 1.0, 0.0] rect=(471.016, 139.994, 493.253, 150.898)
        link has /Border width=1 (visible box); colour=green [0.0, 1.0, 0.0] rect=(496.563, 139.994, 542.437, 150.898)
        link has /Border width=1 (visible box); colour=green [0.0, 1.0, 0.0] rect=(306.444, 128.038, 332.763, 138.942)
        link has /Border width=1 (visible box); colour=green [0.0, 1.0, 0.0] rect=(335.763, 128.038, 357.78, 138.942)
        ... 522 more not shown
```

Exit 1. Every link has `/Border[0 0 1]/C[0 1 0]` (green citation box) or
the equivalent `red` / `cyan` for ref / url slots.

**After** (on `paper-icml/main-anon.pdf` rebuilt with the preamble patch):

```
  PASS  527 link annotation(s); none has a visible /Border or coloured box.
```

Exit 0. Every link has `/Border [0 0 0]`. Spot-checking the raw bytes with
the same ad-hoc parser shows e.g.:

```
<< /Type /Annot /Subtype /Link
   /Border[0 0 0]/H/I/C[0 .08 .45]
   /Rect [...]
   /A << /S /GoTo /D (cite.fischer1985impossibility) >>
>>
```

-- the `pdfborder=0 0 0` and dark-blue `/C` from the new `\hypersetup`.

The non-anonymous build went from 530/530 failures to 530/530 clean
(three extra links come from the author block the anonymous build hides).

## Page counts

| metric                                 | pre-fix | post-fix |
| -------------------------------------- | ------- | -------- |
| `main-anon.pdf` total pages            | 46      | 46       |
| `main-anon.pdf` main text (pre-Refs)   | 7.95    | 7.95     |
| `main-anon.pdf` References heading page| 9       | 9        |
| `main.pdf` total pages                 | 46      | 46       |
| `main.pdf` main text                   | 8.00    | 8.00     |

(`check_icml_pages.py --sections` reports both as before. Total pages
unchanged at 46. Main-text page limit (8.0) still satisfied.)

## Companion gate outcomes on the rebuilt PDFs

* `check_icml_figure_layout.py`: PASS (Figure 1 and Figure 4 layout OK).
* `check_icml_anonymity.py`: PASS ("anonymous PDF names nobody").
* `check_icml_link_borders.py`: PASS (527/530 annotations, border width 0).
* `check_icml_pages.py`: PASS (7.95/8.0 anon, 8.00/8.0 normal).
* `check_anonymous_supplement.py` on the rebuilt supplement: PASS
  (392 files, 1.73 MiB, sha256
  `97a1b7cabfd2c78091e1b84691c0dc0779f6db87bc915047714b60d7ade623ea`).
* `build_overleaf_bundle.sh`: PASS (33 files, 530 891 bytes; zip sha256
  `a0333f354dfd5370c1e49eea02ad31afd95c6fcf5519ccf9790605dc0fa6fbd4`;
  compile-equality check: page count 46, References on page 9, main text
  7.95, pdftotext identical after whitespace normalisation).
* `tests/test_overleaf_bundle.py`: 25 passed (0 failed).
* `tests/test_check_icml_link_borders.py`: 9 passed (0 failed).
* All 154 ICML-related tests pass in one pytest run.
* `check_icml_submission_ready.sh`: 19 pass, 1 fail -- the only failure
  is **08a** (`tracked files in paper-icml/scripts/formal/aep_core clean`),
  which flags the three modified files (`paper-icml/main.tex`,
  `scripts/build_icml_paper.sh`,
  `scripts/check_icml_submission_ready.sh`). This is the expected
  "uncommitted tree" failure described in the task prompt.

## Anonymous PDF metadata

`pdfinfo paper-icml/main-anon.pdf` on the rebuilt PDF (unchanged shape
pre-/post-fix):

```
Title:
Subject:
Keywords:
Author:
Creator:
Producer:
Pages:  46
Page size: 612 x 792 pts (letter)
```

All six DocInfo keys empty; the `pdfauthor={},pdftitle={},...` wipes
in the `\ifanonymous` block (lines 160-161 and 238 of `main.tex`) still
run after the new `\hypersetup`. Byline is still "Anonymous Authors"
(gate 04h).

## Changed files

Tracked, modified (3):

* `paper-icml/main.tex` -- added `\providecolor` + `\hypersetup` block
  immediately after `\usepackage{hyperref}` (lines 70-100 of the new
  file). The vendored `paper-icml/icml2027.sty` is untouched.
* `scripts/build_icml_paper.sh` -- wired the new gate (one block before
  the anonymity gate; runs on both normal and anonymous builds).
* `scripts/check_icml_submission_ready.sh` -- new step **04i** in the
  PDF-properties block.

Tracked, modified by the overleaf-bundle rebuild (2):

* `overleaf-icml/main.tex` -- auto-regenerated to pick up the new
  `\providecolor + \hypersetup` block (anonymised, as for the rest of
  the bundle).
* `overleaf-icml.zip` -- auto-regenerated; new sha256
  `a0333f354dfd5370c1e49eea02ad31afd95c6fcf5519ccf9790605dc0fa6fbd4`.

Tracked, modified for documentation (1):

* `docs/42-icml-build.md` -- new section 20 ("Phase 85 (ICML-17):
  hyperref link borders"), appended after section 19.

Untracked, new (3):

* `scripts/check_icml_link_borders.py` -- the gate.
* `tests/test_check_icml_link_borders.py` -- companion tests (9 tests).
* `prompts/phase-85-icml-links-2026-12-21.md` -- the saved prompt.

Plus this report:

* `reports/phase-report-85-icml-links-2026-12-21.md` -- this file.

Also present but unchanged by this phase:

* `paper-icml/main-anon.pdf`, `paper-icml/main.pdf`,
  `paper-icml/main-anon.log`, `paper-icml/main.log`,
  `paper-icml/main-anon.bbl`, `paper-icml/main.bbl` -- regenerated by
  the build, byte-contents changed, but these PDFs are build artifacts
  (not listed in `git diff --stat` above).

## Standing-rule compliance

* `paper/generated/*.tex` -- not edited.
* `experiments/results/**` -- not touched.
* `reports/phase-report-63-n5-pilot-prediction-2026-12-16.md` -- not
  touched (present as untracked in the tree from an earlier phase).
* `paper-icml/icml2027.sty` -- not edited (vendored style stays as-is).
* No `git add` / `commit` / `push` / `stash` / `reset` / `checkout` /
  `switch` was run; the tree is left uncommitted for the author.
* No API key was written or printed.
