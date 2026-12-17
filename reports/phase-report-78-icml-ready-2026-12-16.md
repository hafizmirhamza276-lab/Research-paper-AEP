# Phase 78 — ICML-11: submission readiness check and OpenReview metadata

Branch: `phase-78-icml-ready` (from `phase-77-icml-supplement`). Date:
2026-12-16/17 (UTC). Nothing committed — the author commits per the
standing rules.

## Asked

Deliver (a) a one-command readiness check that reports PASS/FAIL per
check for the Version A submission package and exits non-zero on any
failure; (b) an OpenReview metadata extractor that produces the form
fields from the paper itself and refuses to drift from the PDF
abstract; (c) tests that show each new gate firing on a broken input;
(d) a submission checklist that maps every `docs/41` requirement row
to the covering check or to a named author action; (e) run the full
readiness script end-to-end and the full test suite.

## Done

* **Prompt** saved verbatim to
  `prompts/phase-78-icml-ready-2026-12-16.md` (uncommitted).
* **Readiness orchestrator** `scripts/check_icml_submission_ready.sh`.
  Runs nine groups of checks in order (01 normal build, 02 anonymous
  build, 03 page gate, 04 PDF properties = 8 sub-checks, 05 leftover
  markers in sources and PDF text, 06 undefined references, 07
  anonymous supplement, 08 working tree state, 09 OpenReview metadata
  equality). Each check prints `PASS` or `FAIL` on one line with a
  detail line below, and the script exits non-zero if any FAILed. The
  commit SHA and branch are printed in the header and footer.
* **OpenReview metadata script** `scripts/make_openreview_metadata.py`.
  Writes `.scratch/openreview-metadata.txt` with the title, abstract
  (macros expanded, LaTeX stripped, word + character count reported
  against the OpenReview 5 000-character default), keywords, a
  first-sentence TL;DR (the author drops it if the live form has no
  such field), and the full Contribution-Type option list from `docs/41`
  row C1 — all seven options, author decision. Exits 1 if the extracted
  abstract disagrees with `paper-icml/main-anon.pdf` after whitespace
  and typography normalisation (small caps + line-wrap hyphenation);
  exits 2 if an input is missing (the "I could not look" vs "I looked
  and it was clean" discipline).
* **Submission checklist** `docs/44-icml-submission-checklist.md`
  maps every row in `docs/41` §1 to a readiness check or to a named
  author action (OpenReview account, institutional e-mail, papercheck
  code, Contribution Type choice, D1/D2/FE dates).
* **Tests** `tests/test_make_openreview_metadata.py` (8 cases) and
  `tests/test_check_icml_submission_ready.py` (5 cases), all green.
  The broken-input pairs:
  * leftover `TODO` in a tracked paper-icml source → 05a FAILs;
  * leftover `TODO` in PDF text (synthetic PDF) → 05b FAILs;
  * modified tracked file under paper-icml/ → 08a FAILs;
  * PDF with populated `/Title` DocInfo (synthetic) → 04g FAILs;
  * scratch `main.tex` with one abstract word changed → 09 FAILs;
  * `main.tex` abstract exceeding 5 000 chars → the script exits 1;
  * missing `main.tex` → the script exits 2.
* **Full readiness run** on the current tree: 19 PASS, 2 FAIL (04c and
  04d, both from the N1 outcomes matplotlib figure); see "Raw outputs".
* **Full targeted + full test suite** run; 3 230 passed, 37 skipped, 4
  failed. The 4 failures are the ones the prompt whitelists
  (`test_the_corpus_is_not_empty` and three in
  `test_b5_collect_contract`). Zero new failures introduced by this
  phase.

## Not done and why

* **The two readiness FAILs (04c unembedded font, 04d Type 3 fonts)
  are not resolved in this phase.** Both originate in
  `paper-icml/figures/n1-outcomes.pdf`, the matplotlib-generated N1
  outcomes figure (`scripts/gen_n1_outcomes_figure.py`). Phase 78's
  bounds forbid paper-text edits and figure regeneration is a
  separate task (and may interact with the anonymity gate: see
  `docs/42` §15.5 on the deliberate `pdf.use14corefonts=True` choice).
  The readiness check correctly reports both as FAIL and the author
  will resolve them in a follow-up phase before submission. Recorded
  under "Findings outside scope" below.

* **"AI Disclosure" section not present in the paper.** Row AI of
  `docs/41` requires an unnumbered "AI Disclosure" section at the end
  of the paper. The current `paper-icml/main.tex` has the Impact
  Statement (phase 75) but no AI Disclosure. The readiness script does
  NOT currently gate on this because phase 78 is forbidden to edit the
  paper and adding a gate for a section that does not yet exist would
  report FAIL on every build until the author adds the section, giving
  the readiness script a built-in failure that the author cannot act
  on inside phase 78. The checklist row for AI marks it BLOCKED and
  directs the author to the follow-up phase. A later phase adds the
  section AND extends the readiness script to require it.

* **`papercheck.icml.cc` 5-letter code** — out of scope per the
  prompt bounds; author action in `docs/44`.

## Findings outside scope

1. **N1 outcomes figure fonts (`paper-icml/figures/n1-outcomes.pdf`).**
   The anonymous PDF carries one unembedded Type 1 font
   (`Times-Roman`) and four Type 3 fonts (`DejaVuSans`,
   `DejaVuSans-Oblique`, two subsets each). The pattern is consistent
   with matplotlib producing the figure with mixed font families:
   `pdf.use14corefonts=True` emits an unembedded reference to Times,
   while glyphs outside the core 14 fall back to Type 3 bitmapped
   glyphs from DejaVu. Fix path (not taken in this phase):
   regenerate `paper-icml/figures/n1-outcomes.pdf` with
   `matplotlib.rcParams["pdf.fonttype"] = 42` (TrueType embed) and
   `pdf.use14corefonts = False`, then re-run the anonymity gate to
   confirm no DocInfo or `/PTEX.FileName` identifier leaked. See
   `docs/42` §15.5 for the current anonymity-side trade-off.

2. **"AI Disclosure" section absent.** `paper-icml/main.tex` has no
   `\section*{AI Disclosure}` block. ICML 2027 CFP row AI requires one
   (`docs/41` §1). Add in a follow-up phase; extend the readiness
   script's leftover-marker gate at the same time to require either
   "AI Disclosure" or a documented opt-out.

3. **`reports/phase-report-63-n5-pilot-prediction-2026-12-16.md` is
   untracked** (standing rule). The readiness script's 08 step reports
   it under INFO as an untracked file, which is correct — it is not a
   tracked modification. The author's commit cadence is unaffected.

## Checklist mapping

`docs/44-icml-submission-checklist.md` contains the full table. Short
summary:

| Requirement block | Automation |
|---|---|
| **F1–F6** (format: pages, size, class, letter size, submission mode, papercheck) | F1 → gate 03; F2 → 04b; F3 → 01/02; F4 → 04a; F5 → 04g+04h; F6 → **author action** (papercheck.icml.cc). |
| **A1–A4** (anonymity) | A1/A2 → gate 02 (`check_icml_anonymity.py` + `check_no_repo_paths.py --anonymous`); A3/A4 → **author action**. |
| **DS, SQ, ER, RW, OP, LS** (ethics / logistics) | **author action**. |
| **C1** (Contribution Type) | **author decision**, options listed in metadata. |
| **ET** (Impact Statement) | gate 01/02 + page gate recognition. |
| **AI** (AI Disclosure) | **BLOCKED** (see "Not done"). |
| **OR** (OpenReview by Dec 31) | **author action**. |
| **D1** (abstract by Jan 14) | gate 09 writes `.scratch/openreview-metadata.txt`; **author pastes**. |
| **D2** (full paper by Jan 22) | gate 01/02 + gate 07 produce PDF + supplement; **author uploads**. |
| **FE** (fee by Jan 28) | **author action**. |
| **RP, AR** (reproducibility, supplementary) | gate 07a/07b/07c (build + audit + hash). |
| **IX** (abstract style) | gate 09 reports word and character count against the 5 000-char default. |

## Raw outputs

### Full readiness run (`bash scripts/check_icml_submission_ready.sh`)

Exit code **1** (NOT READY: 19 PASS, 2 FAIL). The two FAILs are the
outstanding N1 figure font issues documented above. Full output saved
to `.scratch/phase-78/full-readiness.log`; summary (every PASS/FAIL
line):

```
===============================================================================
ICML 2027 submission readiness check
commit:  4ad53e1468524cd6154451cd5f66934911070509
branch:  phase-78-icml-ready
date:    2026-12-17T14:37:02Z
===============================================================================

PASS  01 PDF build (normal)                   promoted paper-icml/main.pdf
PASS  02 PDF build (anonymous)                promoted paper-icml/main-anon.pdf
PASS  03 page gate                            main text within the page limit
PASS  04a US letter page size                 612 x 792 pts (letter)
PASS  04b file size under 50 MB (docs/41 F2)  560785 bytes = 0.53 MiB
FAIL  04c all fonts embedded                  1 font(s) NOT embedded
FAIL  04d no Type 3 fonts                     4 Type 3 font(s) present
PASS  04e total page count                    46 pages
PASS  04f References heading located          8.15   3.09  References
PASS  04g PDF metadata anonymous              (every DocInfo key empty)
PASS  04h anonymous byline 'Anonymous Authors' present
PASS  05a no leftover markers in sources
PASS  05b no leftover markers in the PDF text
PASS  06 no undefined citation / reference in main-anon.log
PASS  07a supplement built from HEAD          .scratch/phase-78/supplement.zip; files=377; size=1741124 bytes = 1.66 MiB
PASS  07c supplement sha256                   e324ecd838aa4fbf76f8a0f22799e21f683c0a316025ba194aa726633e29277b
PASS  07b supplement passes the audit gate
PASS  08a tracked files in paper-icml/scripts/formal/aep_core clean
      INFO: 6 untracked file(s) present (listed below)
      untracked: docs/44-icml-submission-checklist.md
      untracked: prompts/phase-78-icml-ready-2026-12-16.md
      untracked: scripts/check_icml_submission_ready.sh
      untracked: scripts/make_openreview_metadata.py
      untracked: tests/test_check_icml_submission_ready.py
      untracked: tests/test_make_openreview_metadata.py
PASS  08b HEAD commit                         4ad53e1468524cd6154451cd5f66934911070509 (phase-78-icml-ready)
PASS  09 OpenReview abstract matches PDF      1339 alphanumeric chars compared
PASS  09 OpenReview metadata written          .scratch/phase-78/openreview-metadata.txt

===============================================================================
NOT READY  2 failure(s), 19 pass(es).
commit checked: 4ad53e1468524cd6154451cd5f66934911070509  (phase-78-icml-ready)
===============================================================================
```

The uncommitted new files (seven; the sixth shown in 08a plus the
report file itself) are correctly reported under INFO and do NOT
cause 08a to FAIL — 08a looks at **tracked modified** files under
paper-icml, scripts, formal, aep_core, not untracked files.
Re-running the readiness script after the author commits these files
would show zero untracked and the same 2 FAIL / 19 PASS result; the
two FAILs are not caused by the uncommitted state.

### OpenReview metadata (`.scratch/openreview-metadata.txt`)

Full file at `.scratch/openreview-metadata.txt`; header:

```
Title:    AEP: Declared Ambiguity for Non-Idempotent APIs Without Idempotency Keys
Abstract: 237 words, 1630 characters (limit 5000)
Keywords: Fault tolerance, non-idempotent APIs, idempotence, distributed
          coordination, write-ahead logging, fault injection, reliability
          engineering, autonomous agents
TL;DR:    179 characters (limit 250)
Contribution Type: author decision; seven options listed verbatim from
                   docs/41 row C1.
Abstract-vs-PDF:   PASS (1339 alphanumeric chars compared,
                   whitespace+typography normalised)
```

### Broken-input demonstrations

Shell logs in `.scratch/phase-78/broken-demos/`. Pytest demonstrations
in `tests/test_make_openreview_metadata.py` and
`tests/test_check_icml_submission_ready.py`.

* **Demo 1 — changed abstract (gate 09).** Scratch copy of `main.tex`
  with "Enterprise APIs" → "TOTALLY DIFFERENT APIs"; script exits 1
  and prints the unified diff showing both strings; raw at
  `.scratch/phase-78/broken-demos/demo1.out`.
* **Demo 2 — PDF with populated DocInfo (gate 04g).** Scratch PDF
  built with `\hypersetup{pdftitle={AEP paper by Hamza Khan},pdfauthor={Hamza Khan}}`;
  `pdfinfo` reports both fields populated (raw at
  `.scratch/phase-78/broken-demos/demo2-pdfinfo.txt`); the readiness
  script's 04g check fires on that PDF
  (`tests/test_check_icml_submission_ready.py::test_anon_pdf_with_populated_title_field_fires_04g`).
* **Demo 3 — leftover TODO in a scratch source (gate 05a).** Scratch
  copy of `sections/01-introduction.tex` with a trailing `TODO:` and
  `FIXME:` comment; `grep` finds both markers (raw at
  `.scratch/phase-78/broken-demos/demo3.out`); the readiness script's
  05a check fires on that source
  (`tests/test_check_icml_submission_ready.py::test_leftover_todo_in_a_paper_icml_source_fires_05a`).
* **Demo 4 — dirty tree (gate 08a).** A scratch git repo with one
  modified `paper-icml/sections/01-introduction.tex`: the readiness
  script's 08a fires
  (`tests/test_check_icml_submission_ready.py::test_modified_tracked_file_in_paper_icml_fires_08a`).

### Targeted tests

```
$ uv run --frozen pytest -q -ra tests/test_make_openreview_metadata.py \
                                 tests/test_check_icml_submission_ready.py
.............                                                            [100%]
13 passed in 8.50s
```

Zero skips. Every test runs; no test is conditioned on a missing
dependency beyond `pdflatex` (which is present in this environment).

### Full suite

```
$ uv run --frozen pytest -q -ra
...
FAILED tests/test_b5_collect_contract.py::test_the_five_applicable_points_arm_five_distinct_positions
FAILED tests/test_b5_collect_contract.py::test_the_session_plan_records_the_point_each_cell_will_arm
FAILED tests/test_b5_collect_contract.py::test_the_recorded_crash_point_is_the_vocabulary_frozen_cells_use
FAILED tests/test_scripted_plan_is_frozen.py::test_the_corpus_is_not_empty
4 failed, 3230 passed, 37 skipped, 2 warnings in 100.99s (0:01:40)
```

* 4 failures — all on the prompt's whitelist
  (`test_the_corpus_is_not_empty` + three `test_b5_collect_contract`
  tests; the latter three import `temporalio`, which is not installed
  here, so the failure manifests as a `ModuleNotFoundError` at
  collection but is still a whitelisted known failure).
* 37 skips — each guarded by `AEP_PHASE2_REDIS_INTEGRATION=1` /
  `REDIS_URL` for a real Redis 7.2+ AOF DB 15, or by an empty-parameter
  set (`test_scripted_plan_is_frozen`). No skip is new.
* 3 230 passed, zero new failures introduced by phase 78.
* No "flaky `test_cumulative_counter`" failure in this run.

Full output: `.scratch/phase-78/pytest-full.log`.

## Environment

* OS: WSL Ubuntu on `Linux 6.18.58.1-microsoft-standard-WSL2`.
* Python: 3.13 via `uv 0.13.15`.
* TeX Live: `pdflatex`, `bibtex`, `pdfinfo`, `pdftotext`, `pdffonts`
  all on `PATH`.
* Repo: `/home/demo_account/aep`, branch `phase-78-icml-ready` at
  commit `4ad53e1468524cd6154451cd5f66934911070509`.
* Date: 2026-12-17 (UTC).

## Files created or modified

New (uncommitted — the author commits):

* `prompts/phase-78-icml-ready-2026-12-16.md` (verbatim prompt).
* `scripts/check_icml_submission_ready.sh` (readiness orchestrator).
* `scripts/make_openreview_metadata.py` (OpenReview metadata +
  abstract equality check).
* `tests/test_check_icml_submission_ready.py` (5 tests).
* `tests/test_make_openreview_metadata.py` (8 tests).
* `docs/44-icml-submission-checklist.md` (requirement → check /
  author-action mapping).
* `reports/phase-report-78-icml-ready-2026-12-16.md` (this file).

Scratch outputs (ignored, under `.scratch/`):

* `.scratch/phase-78/full-readiness.log`
* `.scratch/phase-78/openreview-metadata.txt`
* `.scratch/phase-78/supplement.zip`
* `.scratch/phase-78/fonts.txt`
* `.scratch/phase-78/broken-demos/*`
* `.scratch/phase-78/pytest-full.log`

No tracked file under `paper/`, `experiments/`, `aep_core/`, `formal/`
or `paper-icml/` was modified. No `git add`, `git commit`, `git push`,
`git stash`, `git reset`, `git checkout` or `git switch` was run.
