# Phase 73 (ICML-6b): the anonymous build passes (repo-path gate false positive)

Prompt: `prompts/phase-73-icml-anon-fix-2026-12-16.md` (saved verbatim; `<N>` = 73).
Branch `phase-73-icml-anon-fix` (from `phase-72-icml-compress`). No git write
command was run; everything is uncommitted.

**Summary**
- **Cause.** `scripts/check_no_repo_paths.py` used a one-line context lookback
  to classify a line as the continuation of a wrapped URL. In the compressed
  two-column ICML layout, pdftotext interleaved a column line from the other
  column (the Kung/Robinson VLDB citation) between the two halves of the
  Redis-persistence citation URL, so the gate saw no URL marker one line back
  and flagged the second half, `docs/latest/operate/oss_and_stack/`, as a
  repository path.
- **Fix.** The gate now computes URL spans with a line-order state machine
  (`_compute_wrapped_url_spans`) that keeps a URL "open" across up to four
  non-continuation lines; a continuation line is one whose stripped body is
  entirely URL-path characters (no whitespace), which keeps a real repository
  path in prose OUT of the exemption. The same patch adds a `--anonymous`
  flag that derives the repo slug and GitHub organisation from the
  `\artifacturl` macro in `paper-icml/main.tex` and fails on any occurrence
  of those tokens anywhere (including inside a github.com URL).
  `scripts/build_icml_paper.sh` passes `--anonymous` on the anonymous build
  only.
- **Anonymous build:** exit 0, 44 total pages, 7.85 main-text pages, every
  gate PASS including the anonymity check ("names nobody") and the page gate.
- **Normal build:** exit 0, 44 total pages, 7.89 main-text pages, every gate
  PASS. Author-block github URL is intentional and the `--anonymous` flag is
  NOT passed on this side.
- **Tests:** targeted 309 passed, 0 failed, 0 skipped. Full suite 3173
  passed, 5 failed (all five are the prompt's known-pre-existing list:
  three `test_b5_collect_contract`, one flaky `test_cumulative_counter`,
  one `test_the_corpus_is_not_empty`), 37 skipped (same 37 as phase 72).
  `test_real_anonymous_build_names_nobody` now passes.
- **Files:** created `prompts/phase-73-icml-anon-fix-2026-12-16.md` and this
  report; modified `scripts/check_no_repo_paths.py`,
  `tests/test_no_repo_paths.py`, `scripts/build_icml_paper.sh`, and
  `docs/42-icml-build.md` (new §14). Promoted `paper-icml/main.pdf` and
  `paper-icml/main-anon.pdf` (untracked).

## Asked
Fix the repository-path gate so the anonymous build exits 0 and promotes
`main-anon.pdf` at 8 main-text pages or fewer, without weakening detection of
real repository paths in prose (`docs/41-icml-2027-paper-plan.md`,
`experiments/results/`, `scripts/`, `reports/phase-report-…`) or of
identifying links (the repository slug and the GitHub organisation in prose
and inside a github.com URL).

## Done

### Step 1: prompt saved
`prompts/phase-73-icml-anon-fix-2026-12-16.md` holds the pasted prompt
verbatim. No git write.

### Step 2: reproduce the failure
`bash scripts/build_icml_paper.sh --anonymous` on the pre-phase tree exited
1 with:
```
=== repository paths in the rendered text ===
  FAIL  main-anon.pdf line 1658: repository path 'docs/latest/operate/oss_and_stack/'
        docs/latest/operate/oss_and_stack/
---- 1 occurrence(s) of a repository path in rendered text
DO NOT SUBMIT: 1 check(s) failed. Existing main-anon.pdf preserved.
```

The exact pdftotext extract the gate reads (via its own `extract_text`)
around line 1658 is:

```
1654: 'Redis.'
1655: 'Redis persistence.'
1656: 'https://redis.io/'
1657: 'Kung, H. T. and Robinson, J. T. On optimistic methods for'
1658: 'docs/latest/operate/oss_and_stack/'
1659: 'concurrency control. ACM Transactions on Database Sysmanagement/persistence/, 2026b. Accessed'
1660: 'tems, 6(2):213–226, 1981. doi: 10.1145/319566.319567.'
1661: '2026-08-07.'
1662: '10'
```

Line 1656 opens the Redis URL; line 1658 is its continuation; line 1657 is a
foreign column line (the Kung/Robinson VLDB reference) that pdftotext emitted
between them. The pre-phase-73 lookback only inspected `lines[1656]` (one
line back) and found no URL marker there, so the continuation at 1658 was
not recognised as a URL continuation.

### Step 3: fix

**`scripts/check_no_repo_paths.py`** now computes URL spans with a line-order
state machine in a new helper, `_compute_wrapped_url_spans(lines)`:

- A line containing `https?://` or `doi.org/` opens a URL. Every such run
  is recorded as a URL span on its line.
- The URL stays open across subsequent lines until it is either terminated
  or `_URL_CONTINUATION_MAX_SLACK` (= 4) non-continuation lines go by.
- A **continuation line** is one whose stripped body is entirely URL-path
  characters (`_PURE_URL_PATH_RE`: letters, digits, `/`, `.`, `_`, `-`, `~`,
  `:`, `?`, `#`, `[]@!$&'()*+,;=%`) and carries no whitespace. The whole
  stripped region is recorded as a URL span on that line.
- A non-continuation line (for example, the Kung/Robinson prose) consumes
  one unit of slack; past four, the URL state is dropped.
- A blank line neither consumes slack nor resets state.

This replaces the previous one-line context lookback in `findings`.

The same patch adds `--anonymous`. When set, the script loads the repository
slug and the GitHub organisation from the `\artifacturl` macro in
`paper-icml/main.tex` (same source `scripts/check_icml_anonymity.py` uses,
via `source_identity`) and reports every occurrence of any of those tokens
anywhere in the PDF under a new `identifying token` kind. The check runs
regardless of whether the hit sits inside a URL, so an identifying
`github.com/<our-org>/<our-slug>` link fails. If the macro is missing or
carries an anonymous placeholder, the derivation refuses to pass. A gate
with nothing to look for must not report clean.

**`scripts/build_icml_paper.sh`** passes `--anonymous` to
`check_no_repo_paths.py` only when the build itself is `--anonymous`. The
normal build's author block intentionally carries the repository URL and is
not in scope for this phase; without the flag the identifier check is a
no-op, so the normal build is unchanged.

**Preservation of pre-phase-73 behaviour:**
- Real repository paths in prose still fire. Spaces in the sentence prevent
  the line from being classified as a continuation, so the URL-span
  exemption does not apply.
- Vendor documentation URLs (`redis.io/docs/...`, `cadenceworkflow.io/...`)
  still pass, with or without wrapping.
- Prose with an incidental slash or dot (`AEP-full/B3`, `fsync(2)`) still
  passes.
- `_PURE_URL_PATH_RE` includes the characters a real URL path can carry;
  nothing in the pattern matches "words with spaces".

### Step 4: tests

`tests/test_no_repo_paths.py` goes from 37 to 54 test cases (+17). Every
new case was run in isolation before being committed to the file:

**Rule 13 for the wrap state machine (showing it fails on bad input):**
- `test_a_bare_path_far_after_a_url_is_still_a_repository_path` puts
  `docs/41-icml-2027-paper-plan.md` seven lines after `https://redis.io/`
  (past the four-line slack) and asserts the gate fires with kind
  `repository path`.
- `test_the_gate_fails_on_a_scratch_text_file_carrying_a_real_path`
  subprocesses the CLI (`--text`) at a scratch file containing
  `docs/22-formal-model.md` and asserts exit 1.

**Rule 13 for the wrap state machine (showing it passes on real input):**
- `test_a_wrapped_vendor_url_survives_a_foreign_line_between_its_halves`
  replays the exact pdftotext output from the ICML layout (four lines of
  context and the embedded `Sysmanagement/persistence/` mid-prose fragment)
  and asserts no hits.
- `test_a_wrapped_url_continuation_is_tolerated_with_several_foreign_lines`
  replays four interleaved foreign lines and asserts no hits.
- `test_the_gate_passes_on_the_built_anonymous_pdf_if_one_exists` runs the
  gate (both `check` and the full `--anonymous` derivation) against the
  committed-in-repo `paper-icml/main-anon.pdf`.

**Real-path in-prose coverage (the four examples the prompt names):**
- `test_a_real_repository_path_in_prose_still_fails` is parametrised over
  `docs/41-icml-2027-paper-plan.md`, `experiments/results/matrix/`,
  `scripts/build_paper.sh` and
  `reports/phase-report-73-icml-anon-fix-2026-12-16.md`; each must fire with
  kind `repository path`.

**Identifying-URL coverage in `--anonymous` mode (four cases, parametrised):**
- `test_an_identifying_github_url_or_prose_token_fires_in_anonymous_mode`
  exercises an identifying `github.com` URL, a prose mention of the org, a
  prose mention of the slug, and an identifying `github.com` tree URL. All
  four must fire with kind `identifying token`.
- `test_a_benign_github_url_still_passes_in_anonymous_mode` passes a
  different org's github URL through `--anonymous` identifiers and asserts
  no hits.
- `test_the_normal_mode_does_not_flag_identifiers_by_default` asserts the
  identifying URL is not flagged when `identifiers=()`.
- `test_the_derive_identifiers_helper_reads_the_artifacturl_macro` writes a
  synthetic `main.tex` with an `\artifacturl{\url{https://github.com/syn-org-9/syn-slug-9}}`
  and asserts the two tokens are derived.
- `test_derive_identifiers_refuses_when_the_macro_is_absent` writes a
  `main.tex` whose `\artifacturl` is the anonymous placeholder and asserts
  `_derive_identifiers` raises `RuntimeError`.

Synthetic tokens (`example-org-7`, `example-slug-7`, `syn-org-9`,
`syn-slug-9`) are used in the identifier tests so the assertions do not
depend on whatever the repository happens to be called today.

### Step 5: both builds

| build | exit | total pages | main text before refs | gates |
|---|---|---|---|---|
| `scripts/build_icml_paper.sh` | **0** | 44 | **7.89** (p8, right column) | bibtex clean; undefined refs/cites none; settled; marker once; repo paths PASS; AI language PASS; prose numbers PASS; page gate PASS |
| `scripts/build_icml_paper.sh --anonymous` | **0** | 44 | **7.85** (p8, right column) | all PASS, including repo paths (`--anonymous` mode active, three identifying tokens derived), page gate, prose numbers, AI language, and the anonymity check "names nobody" |

**Anonymous build gate output (phase 73 line only):**
```
=== repository paths in the rendered text ===
  --anonymous: also forbidding 'hafizmirhamza276-lab', 'Research-paper-AEP', 'hafizmirhamza276'
  PASS  main-anon.pdf carries no repository path
```

**Anonymity check (reuse of the independent gate):**
```
=== anonymity check on the staged PDF ===
check_icml_anonymity.py :: .scratch/paper-icml-build/main-anon.<rand>/main-anon.pdf
  deriving identifiers from /home/demo_account/aep/paper-icml/main.tex
  PASS  anonymous PDF names nobody
```

Both PDFs promoted to `paper-icml/main.pdf` and `paper-icml/main-anon.pdf`
atomically from the scratch directory, same discipline as before.

### Step 6: tests

**Targeted** (`-q -ra`, the 12 files the phase-72 report cites):
```
$ uv run --frozen pytest -q -ra \
    tests/test_build_paper_safety.py tests/test_check_paper_numbers_icml.py \
    tests/test_check_prose_numbers.py tests/test_generated_caption_numbers.py \
    tests/test_icml_anonymity.py tests/test_no_ai_language.py \
    tests/test_no_repo_paths.py tests/test_paper_tables.py \
    tests/test_paper_tables_n1.py tests/test_run_tlc_expectations.py \
    tests/test_paper_tables_icml_macros.py tests/test_check_icml_pages.py
309 passed in 16.50s
```
Zero failures, zero skips. Change from phase 72: 291 passed + 1 failed →
309 passed + 0 failed. The one failure (`test_real_anonymous_build_names_nobody`)
is fixed, and the 17 new tests all pass.

**Full suite** (CI command):
```
$ uv run --frozen pytest -q -ra --strict-markers \
    --junitxml=<scratch>/junit.xml --cov=aep_core \
    --cov-report=term-missing --cov-report=xml:<scratch>/coverage.xml \
    --cov-fail-under=90
Required test coverage of 90% reached. Total coverage: 91.17%
FAILED tests/test_b5_collect_contract.py::test_the_five_applicable_points_arm_five_distinct_positions
FAILED tests/test_b5_collect_contract.py::test_the_session_plan_records_the_point_each_cell_will_arm
FAILED tests/test_b5_collect_contract.py::test_the_recorded_crash_point_is_the_vocabulary_frozen_cells_use
FAILED tests/test_cumulative_counter.py::test_the_probe_detects_loss_when_it_is_injected
FAILED tests/test_scripted_plan_is_frozen.py::test_the_corpus_is_not_empty
5 failed, 3173 passed, 37 skipped, 3 warnings in 93.52s
```
All five failures are in the prompt's known-pre-existing list (three in
`test_b5_collect_contract`, one flaky `test_cumulative_counter`, one
`test_the_corpus_is_not_empty`). None is mine. Change from phase 72:
3156 → 3173 passes (+17 new tests, +1 recovered anonymity test, –1 the flaky
`test_cumulative_counter` passed last time and failed this time). 37 skips,
same as phase 72. The 37 skips are environment skips (Redis-integration
tests without `AEP_PHASE2_REDIS_INTEGRATION`, and a couple of WAITAOF probes
on a Redis that cannot prove WAITAOF support).

## Not done, and why

- **Did not touch main.tex or any section file.** The author's own
  github URL in the author block of the normal build is identifying and
  would fail an unconditional `--anonymous`-style check, but the prompt
  forbids shortening or moving a URL to dodge the gate. The
  identifier check is therefore scoped to the anonymous build, which is
  the one that actually must not carry identifiers.
- **Did not re-key or edit the prose-number baseline.** This phase changed
  only the repo-path gate and its tests.

## Findings outside scope

1. The anonymity gate (`scripts/check_icml_anonymity.py`) and the repo-paths
   gate now overlap in `--anonymous` mode: both check for the repository
   slug and the GitHub organisation. The overlap is deliberate (defence in
   depth, since the phase prompt specifically asks the repo-paths gate to
   fire on identifying URLs), but a later editorial pass could factor the
   identifier derivation into a shared helper.
2. `pdftotext`'s mangling that produced `Sysmanagement/persistence/` by
   concatenating two column lines is a column-ordering artefact of the
   compressed layout; the gate ignores it because `management/` is not a
   repository top-level directory. If a future citation URL happens to
   end with a segment that collides with a repo directory name, the
   wrap-detector's slack-bounded exemption would still cover it, but the
   gate would have no reason to flag the collision.
3. The anonymity gate's own PDF-text run (`find_identity_in_pdf_text`)
   reads the text with `pdftotext -raw`, which keeps a two-column page in
   content-stream order, while the repo-paths gate reads it with the
   default mode, which interleaves the two columns. That difference is
   what lets `pdftotext -raw` see `https://redis.io/docs/latest/operate/...`
   as one contiguous string; a longer-term unification could run both
   gates off one extracted text.

## Raw outputs (scratch: `/tmp/claude-1000/s/973098374510/scratchpad/raw/`)

Pre-fix anonymous build (the failing one):
```
=== repository paths in the rendered text ===
  FAIL  main-anon.pdf line 1658: repository path 'docs/latest/operate/oss_and_stack/'
        docs/latest/operate/oss_and_stack/
---- 1 occurrence(s) of a repository path in rendered text
DO NOT SUBMIT: 1 check(s) failed. Existing main-anon.pdf preserved.
```

Post-fix anonymous build (tail):
```
=== repository paths in the rendered text ===
  --anonymous: also forbidding 'hafizmirhamza276-lab', 'Research-paper-AEP', 'hafizmirhamza276'
  PASS  main-anon.pdf carries no repository path

=== AI-tool language in the rendered text ===
  PASS  main-anon.pdf carries no AI-tool language

=== hand-typed numbers in the prose ===
(... prose-numbers output ...)

=== ICML page limit (main text before the references) ===
total pages: 44; References heading on page 8 (right column); main text before the references: 7.85 pages (limit 8)
  PASS  main text within the page limit

=== anonymity check on the staged PDF ===
  deriving identifiers from /home/demo_account/aep/paper-icml/main.tex
  PASS  anonymous PDF names nobody

build clean (main-anon); artifacts promoted to /home/demo_account/aep/paper-icml/main-anon.pdf.
```

Post-fix normal build (tail):
```
=== repository paths in the rendered text ===
  PASS  main.pdf carries no repository path

=== ICML page limit (main text before the references) ===
total pages: 44; References heading on page 8 (right column); main text before the references: 7.89 pages (limit 8)
  PASS  main text within the page limit

build clean (main); artifacts promoted to /home/demo_account/aep/paper-icml/main.pdf.
```

Full raw outputs:
- `raw/reproduce-anon.txt` — the failing pre-fix build.
- `raw/final-anon.txt` — the passing post-fix anonymous build.
- `raw/final-normal.txt` — the passing post-fix normal build.
- `raw/full-suite.txt` — full CI pytest run.
- `anon-build/main-anon.pdf` — the staged build used to reproduce the
  original hit (kept so the pdftotext slice around line 1658 could be
  shown verbatim).

## Files

**Created:**
- `prompts/phase-73-icml-anon-fix-2026-12-16.md` (prompt verbatim)
- `reports/phase-report-73-icml-anon-fix-2026-12-16.md` (this report)

**Modified:**
- `scripts/check_no_repo_paths.py` (wrapped-URL state machine, `--anonymous`
  mode, `_derive_identifiers` helper)
- `tests/test_no_repo_paths.py` (+17 cases; 37 → 54 total)
- `scripts/build_icml_paper.sh` (pass `--anonymous` to the gate on the
  anonymous build only)
- `docs/42-icml-build.md` (new §14 for phase 73)

**Rebuilt (untracked):** `paper-icml/main.pdf`, `paper-icml/main-anon.pdf`,
and the corresponding `.log`, `.bbl`, `.blg` files.

**Unchanged:** `paper-icml/main.tex`, `paper-icml/sections/*`, `refs.bib`,
everything under `paper/`, `experiments/`, `aep_core/`, `formal/`, and the
untracked `reports/phase-report-63-n5-pilot-prediction-2026-12-16.md`.

## Environment
- WSL2 Ubuntu, `~/aep`, branch `phase-73-icml-anon-fix` (from
  `phase-72-icml-compress`).
- pdfTeX / bibtex from TeX Live, poppler `pdftotext`, `uv run --frozen`
  Python.
- Scratch: `/tmp/claude-1000/s/973098374510/scratchpad/`.
- No git write command was run. No key or token was printed.
- No Docker command was run. (Auto-mode rule covers Docker on non-test
  containers; this phase needs no Docker at all.)
