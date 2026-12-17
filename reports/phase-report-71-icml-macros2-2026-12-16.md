# Phase 71 (ICML-5c): the requested macros, and the prose-number baseline

Date: 2026-12-17 (the prompt's file names carry 2026-12-16 and are kept). Branch `phase-71-icml-macros2` at `c06e3fc`. Prompt: `prompts/phase-71-icml-macros2-2026-12-16.md`.
- Nothing is committed or staged. The only git commands run were `status`, `diff`, `log` and `show HEAD:<file>` (read-only).
- `paper/` changed only through the generator (`paper/generated/numbers-n1.tex`). `paper/sections`, `paper/main.tex`, `experiments/`, `aep_core/`, `formal/` and `experiments/results/**` were only read. `reports/phase-report-63-n5-pilot-prediction-2026-12-16.md` is untouched.

**Summary.**
- **20 macros added**, each read from a committed file and cross-checked; the generator refuses if a check disagrees.
- **BLOCKED:** the 2026-09-15 archive extension. It has no committed machine-readable source, so its figures and every total that includes it stay typed.
- **Baseline 22 → 9.** All 9 remaining entries are on two lines of `09-artifact.tex` and depend on the extension. Strict mode is **not** the default, because the baseline is not empty.
- **Regeneration is byte-identical.** The real drift gate (`check_paper_numbers.py`) fails on a changed scratch source.
- **Both ICML builds pass** (exit 0). The PDF text is **identical** before and after. Pages are unchanged: 42 total and 29 before the references (anonymous: 41 and 29).
- **Tests:** the targeted set is 271 passed, 0 skipped. The full suite gave 4 failed (all known), 3 136 passed, 37 skipped, and 91.17 % coverage.

## Asked
1. Save the prompt as the next phase.
2. Add a macro for each requested item (q levels, ρ levels, runs per cell, executions per run, the ρ difference, three TLC step counts, matrix plan size, the two B4b counts, archive figures). Read each value from a committed source, or report it BLOCKED. Derived values are computed by the generator.
3. Verify every macro against the authoritative report line.
4. Regenerate, show the diff, show determinism, and show the drift gate failing on a changed source.
5. Replace the literals by macros, shrink the baseline, and run the scanner after each batch.
6. Turn strict mode on only if the baseline is empty.
7. Build both versions, compare the PDF text and report the pages.
8. Check the IEEE gate did not get worse, then run the targeted tests and the full suite.

## Done

### Step 1: prompt
The next unused number is **71**: `prompts/` and `reports/` stop at 70, and the branch is `phase-71-…`. The prompt is saved verbatim (with `<N>` as received) to `prompts/phase-71-icml-macros2-2026-12-16.md`.

### Step 2: macros (`scripts/paper_tables.py`)
- **Where they go.** All 20 go in `paper/generated/numbers-n1.tex`, which `paper-icml/main.tex` already inputs. `paper-icml/main.tex` is outside the bounds, so a sibling file could not have been wired in. `numbers.tex` is unchanged.
- **N1 design, inside `n1_macros`:**
  - `\NegOnlyStaleLow`/`High`: the positive per_cell q levels. They must equal the progress file's `stale_read_probability` levels, and there must be exactly two.
  - `\NegOnlyForeignRate`: the positive ρ, rendered `1/n`. The generator refuses if 1/ρ is not a whole number to 1e-6, and checks ρ against the progress file and `h2_prime.per_rho[0].rho`.
  - `\NegOnlyRunsPerCell`: per_cell.runs must be constant and equal the runs per `cell_key` in the progress file.
  - `\NegOnlyExecsPerRun`: `executions_per_run` must be constant, and executions = runs × it in every cell.
- **The ρ difference** `\NegOnlyHTwoPrimeDelta`:
  - The point is **computed** as `removed_share_rho.point − removed_share_0` and must equal the stored `diff_rho_minus_0.point`.
  - `Low`/`High` are **read**. They are the analysis's run-clustered bootstrap interval of the difference, which cannot be rebuilt from the two marginal intervals.
  - The values are rendered signed, with `\ensuremath{-}`.
- **TLC lengths** `\TlcStepsUntruthfulDup`/`NoReconcileDelay`/`Operator`:
  - The value is the number of states in the action sequence phase 57 stored under "The nine existing counterexamples, as action sequences".
  - The violated property must match the config's `EXPECT` header.
  - These are lengths, as the table's own comment requires, not the DEPTH column.
- **Full RQ1 plan** `\MatrixPlanRuns`, `\MatrixPlanWallHours`:
  - Source: `reports/raw/e6-matrix-plan-full.txt`, the planner's own print-out (`aep.matrix/1`), committed in the initial commit.
  - The runs must equal both the per-tier sum and the per-regime sum.
  - The hours are the printed seconds / 3600, rounded to whole hours (25.39 → 25). The printed hours must match the seconds.
- **B4b's deferred cell** `\BfourbDeferredNoDispatchApplied`, `\BfourbDeferredExecutions`:
  - Source: the matrix `per-execution.csv`, from the same `--analysis` directory `numbers.tex` reads.
  - Rows: `system=B4B_DURABLE_WORKFLOW_AT_MOST_ONCE`, `crash_point=MIS_MAPPED_CRASH_POINT` (imported).
  - Filter: the same one `\AbdZeroDispatchApplied` uses (`dispatch_attempts=0 AND applied_effects>0`).
- **The 2026-09-03 archive** `\ArchiveOneRoots`, `\ArchiveOneRunDirs`, `\ArchiveOneFiles`, `\ArchiveReanalysisIdentical`, `\ArchiveReanalysisNormalised`:
  - Sources: `reports/raw/phase11-archive-build.json` and `…-verify.json`.
  - `manifest_entries` must equal `verify.steps.manifest.checked`, with no problems.
  - The per-file verdicts are recounted and must equal `totals.identical` and `totals.identical_normalised`.
  - `\ArchiveReanalysisNormalised` (8) was not in the baseline, because the scanner ignores single digits. It is an archive figure on the same line, so it was converted too.
- **New CLI flags.** `--matrix-plan-dump`, `--archive-build` and `--archive-verify` default to the committed files, as phase 69's N1 flags do. `check_paper_numbers.py` and the Makefile reach them without edits. Nothing is hard-coded: the only constants are paths, the TLC config names, the B4b system name and the trace-block heading, all of which are pointers.

**BLOCKED: the 2026-09-15 extension** (`\ArchiveExtRoots`, `\ArchiveExtRunDirs`, `\ArchiveExtFiles`, and the totals `\ArchiveTotalRunDirs`, `\ArchiveTotalFiles`, `\ArchiveMBUncompressed`, `\ArchiveMBCompressed`).
- **Missing source:** a committed copy of the extension's `ARCHIVE-METADATA.json` and of its `build_raw_archive.py --extension` output, the equivalent of `reports/raw/phase11-archive-build.json`. Both live only in `/root/aep-raw-archive-ext` (phase 35 §5).
- **What exists instead:** `reports/phase-report-35-archive-extend-2026-09-15.md` §3 has a hand-formatted table (abbreviated digests, a hand-drawn total line). That is prose, not a machine output.
- **The run-directory count needs a defined source too.** The metadata's own counter says 992, not 1 332: 340 directories have no `run-config.json` (09-artifact.tex comment, docs/29 §3). The 1 332 was counted directly in the extracted tar, and that count has no committed output either.
- **To unblock:** commit the extension's build/metadata JSON and a run-directory count (for example `scripts/verify_published_archive.py` output) under `reports/raw/`.

### Step 3: verification
See the Macro table. Each value was checked against its report line by eye and also by test: `tests/test_paper_tables_icml_macros.py` locates each line by an anchor phrase and asserts that the generated value appears in it. For TLC, the test independently counts `→ + 1` on the stored trace line.

### Step 4: regenerate, determinism, drift
- **Regeneration.** Regenerated with the Makefile's `reproduce-figures` argument list into `paper/generated/`. Only `numbers-n1.tex` changed (+87 / −2: 20 macros and the header). The diff is in Raw outputs.
- **Determinism.** A second run gave the same SHA-256 for all seven files (`BYTE-IDENTICAL`). A third run, after the provenance-path refinement described below, was again unchanged.
- **Drift gate, real gate.** A scratch copy of `experiments/results/matrix/analysis` had one stranded B4b row set to `dispatch_attempts=1`. `check_paper_numbers.py --analysis <scratch>` then gave `FAIL numbers-n1.tex matches the CSVs`, while `numbers.tex` and all tables still PASS. rc 1.
- **Drift gate, defaulted source.** A scratch plan dump with the wall time raised by 2 h, passed via `--matrix-plan-dump`, regenerates `\MatrixPlanWallHours{27}` against the committed 25, so the gate's byte comparison differs.
- **Refusals.** `tests/test_paper_tables_icml_macros.py` shows each new cross-check refusing on a broken scratch input: manifest count, re-analysis totals, stored difference, a run at another q, a trace whose property contradicts its `EXPECT` header, a missing trace block, and a plan whose runs disagree with its tiers. Each changed source changes its macro (B4b row, plan hours, archive roots, share, trace length).
- **Provenance paths.** These now print the path relative to the repository, or the given path when outside it, instead of a hard-coded `reports/raw/` prefix. Committed output is unchanged.

### Step 5: literals replaced (literal → macro only)
| batch | file | replaced | scanner after |
|---|---|---|---|
| 1 | `04-protocol.tex` (table `modelchecking`) | 16, 10, 12 → `\TlcSteps…{}` | 3 STALE → `--write-baseline` → 19, 0 failing |
| 2 | `06-evaluation.tex` | 82, 90 → `\BfourbDeferred…{}` | |
| 2 | `08-threats.tex`, `appendix.tex` | 1 068 → `\MatrixPlanRuns{}` | 4 STALE → 15, 0 failing |
| 3 | `09-artifact.tex` | 20, 1 458, 26 300 (line 11); 114, 8; 1 068, 25 | 9, 0 failing (see below) |

- **One replacement was reverted:** `26\,300` on 09-artifact.tex:23, "extracted and checked file-by-file before deposit, 26 300 and 18 494".
  - The baseline keys an entry on the **whole stripped line**. Replacing 26 300 there changed the line, so the extension's 18 494 beside it no longer matched its entry and was `REFUSED`.
  - The baseline's own rule is that it only shrinks and is never edited by hand, so I did not re-key that entry.
  - Instead I reverted the one literal and restored the line's two original entries verbatim from `HEAD`.
  - Net effect on the baseline: deletions only (`git diff --numstat`: 0 added, 13 removed). It is also byte-identical to what `--write-baseline` writes.
- **Allowlist.** Unchanged. All of its entries are versions, conventions, protocol or harness constants, design-parameter names and dates.

**The 9 entries that remain, one reason each:**
| # | line | literal | reason |
|---|---|---|---|
| 1 | 09-artifact.tex:12 | 11 | extension roots: BLOCKED, no committed source |
| 2 | 09-artifact.tex:13 | 1 332 | extension run dirs: BLOCKED (and the metadata says 992) |
| 3 | 09-artifact.tex:13 | 18 494 | extension files: BLOCKED |
| 4 | 09-artifact.tex:13 | 2 790 | total run dirs = 1 458 + extension: BLOCKED |
| 5 | 09-artifact.tex:14 | 44 794 | total files = 26 300 + extension: BLOCKED |
| 6 | 09-artifact.tex:14 | 848 | MB uncompressed, includes the extension's payload bytes: BLOCKED |
| 7 | 09-artifact.tex:14 | 42 | MB compressed, includes the extension's .tar.gz: BLOCKED |
| 8 | 09-artifact.tex:23 | 26 300 | has a macro (`\ArchiveOneFiles`), but converting it re-keys #9 (above) |
| 9 | 09-artifact.tex:23 | 18 494 | extension entries verified: BLOCKED |

### Step 6: strict mode
**Not enabled.** The baseline has 9 entries, all blocked on the extension's source. The prompt makes strict mode conditional on an empty baseline. `scripts/check_prose_numbers.py` is unchanged.

### Step 7: builds
- `bash scripts/build_icml_paper.sh`: rc 0, `1 build(s) clean, 0 failed`, every gate PASS. Prose numbers: 52 hits, 43 allowlisted, 9 baselined, 0 failing, 0 stale.
- `bash scripts/build_icml_paper.sh --anonymous`: rc 0, same gate results.
- **No undefined references** in either log. The only "undefined" lines are 4 × `Font shape T1/ptm/m/scit undefined`, also present before.
- **PDF text.** Both PDFs were built before any edit (same script, unchanged tree) and again after. `pdftotext -layout` before vs after: **empty diff** for `main` and `main-anon`, so every replaced value prints as before. Spot checks in the after text:
  - "same, duplicate horn … 16", "reconciliation delay … 10", "Operator authentication … 12";
  - "appears in 82 of B4b's 90 executions";
  - "The full plan is 1 068 runs at an estimated 25 h", "The full plan is 1 068 runs; we collected 432";
  - "(20 collection roots, 1 458 run directories, 26 300 files)", "(114 tracked analysis products byte-identical, 8 identical".
- **Pages:**

| | total pages | page with "References" | pages before the references |
|---|---|---|---|
| main, before / after | 42 / 42 | 30 / 30 | 29 / 29 |
| main-anon, before / after | 41 / 41 | 30 / 30 | 29 / 29 |

### Step 8: IEEE gate and tests
- **IEEE gate: not worse.** `check_paper_numbers.py` (default) gives 37 passed, 4 failed.
  - The 4 FAILs are `anonymous build is not stale`, `supplementary.pdf is not stale`, `supplementary-anon.pdf is not stale` and `build artifacts match current sources`.
  - All four give the same reason: "1 changed (generated/numbers.tex); 1 added (generated/numbers-n1.tex); 1 removed (.scratch/aiscan/scan.sh)".
  - They predate this phase. `numbers.tex` is byte-unchanged here (the SHA matches the pre-edit copy), and `numbers-n1.tex` was added in phase 69.
  - `scripts/paper_provenance.verify` classifies a file as "added" by its path alone (`set(current) - set(recorded)`), so the content change in `numbers-n1.tex` cannot alter the verdict. The drift check `numbers-n1.tex matches the CSVs` PASSES.
- **Targeted tests:** phase 70's ten files plus the new `tests/test_paper_tables_icml_macros.py`, run with `-q -ra`: **271 passed, 0 skipped, 0 failed**.
- **Full suite** with the CI flags (`-q -ra --strict-markers --cov=aep_core --cov-fail-under=90`; junit and coverage XML to scratch): **4 failed, 3 136 passed, 37 skipped**, coverage 91.17 % (≥ 90 %), rc 1.
  - All 4 failures are known and pre-existing: `test_the_corpus_is_not_empty` and the three `test_b5_collect_contract` tests. The flaky `test_cumulative_counter` pair passed this run. **No other failure.**
  - The 37 skips are the same count as phase 70: the Redis-integration tests that need `AEP_PHASE2_REDIS_INTEGRATION=1`, plus archive and empty-corpus parametrisations. There are none in the targeted set.

## Not done and why
- **Extension figures and totals:** BLOCKED (Step 2).
- **26 300 on 09-artifact.tex:23** stays typed (Step 5).
- **Strict mode:** off, because the baseline is not empty.
- **Unused new macros.** `\NegOnlyStaleLow`/`High`, `\NegOnlyForeignRate`, `\NegOnlyRunsPerCell`, `\NegOnlyExecsPerRun` and `\NegOnlyHTwoPrimeDelta*` are generated but not yet used.
  - The ICML text has no literal for them: phase 70 wrote the sentences without these numbers.
  - Adding them is a wording change, which is outside this phase.
  - The orphan check does not read `numbers-n1.tex`, so nothing flags them.
- **Phase-70 "Macros requested" rows not in this prompt's list** were not added: `\NegOnlyPreDispatchArm{N,C}Ambig`, `\NegOnlyWMinSeconds`, `\NegOnlyBoundFactor`, `\NegOnlyNoDeliveryRuns`, `\NegOnlyAfterResponseRemovable`, `\TlcNegOnlyDeltaTwo{States,Depth}`.

## Findings outside scope
1. **A comment in `09-artifact.tex` is now partly wrong.** Lines 27–32 say: "These are properties of the deposit, not of a tracked CSV, so they are not macros … a generated macro reading them would fail in the clean clone."
   - For the 2026-09-03 archive this no longer holds: its figures come from the tracked `reports/raw/phase11-archive-*.json`.
   - It is a comment (not rendered), and changing it is a wording change, so it was left.
2. **The model-checking table still types 4, 8, 8 and 9** (rows aof-rewind, write-loss, b3-no-barrier-restart, untruthful-endpoint).
   - The scanner ignores single digits, so they were never in the baseline.
   - The same trace block holds them, so `TLC_STEP_MACROS` can be extended with one line each.
3. **The baseline keys on the whole stripped line**, so converting one literal re-keys any baselined literal on the same line (Step 5).
   - A `--write-baseline` mode that carries an entry across a line edit (same file, literal and position) would remove the trap.
   - That is a scanner change outside this phase.
4. **Pre-existing `SyntaxWarning: invalid escape sequence '\A'`** in `paper_tables.py`'s `--abd-immediate` help string. It is printed on every run. It is not touched here and needs an `r""` prefix.
5. **The IEEE build artifacts are stale** against `numbers.tex` and the phase-69 `numbers-n1.tex` (4 FAILs, Step 8). An IEEE rebuild (`scripts/build_paper.sh`) would clear them. That is outside this phase.
6. **The phase-11 verify JSON also counts `missing: 8`** (`NOT REGENERATED (analyze.py does not write it)`). The text says "none differing", which is correct (`differs = 0`), and does not mention the 8 not regenerated. Phase 39's line records all four counts. Whether the text should name them is the author's call.

## Macro table
P61 = `reports/phase-report-61-n1-results-2026-12-16.md`, P57 = `…-57-n1-tla-2026-12-14.md`, P53 = `…-53-abd-immediate-2026-09-24.md`, P35 = `…-35-archive-extend-2026-09-15.md`, P39 = `…-39-clean-clone-2026-09-15.md`. N1 = `experiments/results/n1-negative-only-2026-12-15/`.

| macro | value | source file (filter) | matching report line |
|---|---|---|---|
| `\NegOnlyStaleLow` | 0.1 | N1 `analysis/n1-analysis.json` (min positive per_cell.q; = progress levels) | P61:302 "count(q = 0.5) = **133** > count(q = 0.1) = **27**" |
| `\NegOnlyStaleHigh` | 0.5 | same (max positive q) | P61:302 (same line) |
| `\NegOnlyForeignRate` | 1/30 | same (positive per_cell.rho, 1/n) | P61:294 "**H2′ (ρ = 1/30, q = 0): NOT REFUTED.**" |
| `\NegOnlyRunsPerCell` | 15 | same (per_cell.runs, constant; = runs per cell_key in `matrix-progress.jsonl`) | P61:90 "`MANIFEST.csv` has 72 cells with 15 runs each" |
| `\NegOnlyExecsPerRun` | 10 | N1 `matrix-progress.jsonl` (executions_per_run, constant) | P61:322 "… 2 workers, 10 executions per run. One host." |
| `\NegOnlyHTwoPrimeDelta` | −0.216 | n1-analysis.json (removed_share_rho.point − removed_share_0, computed; = diff_rho_minus_0.point) | P61:298 "removed_share(ρ) − removed_share(0) = −0.216 [−0.242, −0.189]" |
| `\NegOnlyHTwoPrimeDeltaLow` | −0.242 | n1-analysis.json (diff_rho_minus_0.ci_low) | P61:298 |
| `\NegOnlyHTwoPrimeDeltaHigh` | −0.189 | n1-analysis.json (diff_rho_minus_0.ci_high) | P61:298 |
| `\TlcStepsUntruthfulDup` | 16 | P57, trace block (states in `untruthful-endpoint-duplicate` trace) | P57:358 (16 states, Init … Transmit) |
| `\TlcStepsNoReconcileDelay` | 10 | P57, trace block | P57:355 (10 states) |
| `\TlcStepsOperator` | 12 | P57, trace block | P57:356 (12 states) |
| `\MatrixPlanRuns` | 1 068 | `reports/raw/e6-matrix-plan-full.txt` ("runs planned"; = tier sum = regime sum) | e6-matrix-plan-full.txt:14 "runs planned 1068"; ARTIFACT.md:566 "The full plan is 1 068 runs at roughly 25 h" |
| `\MatrixPlanWallHours` | 25 | same ("estimated wall time" seconds/3600, whole hours) | e6-matrix-plan-full.txt:15 "25.39 h (91422.0 s)"; ARTIFACT.md:566 |
| `\BfourbDeferredNoDispatchApplied` | 82 | `experiments/results/matrix/analysis/per-execution.csv` (B4b, after_barrier_before_dispatch, dispatch_attempts=0 ∧ applied_effects>0) | P53:58 "**82 of 90** (B4b alone)" |
| `\BfourbDeferredExecutions` | 90 | same (row count) | P53:58 |
| `\ArchiveOneRoots` | 20 | `reports/raw/phase11-archive-build.json` (len(roots)) | P35:73 "2026-09-03  20  1 458  26 300  87fa2d53…e2d7" |
| `\ArchiveOneRunDirs` | 1 458 | same (sum(roots.runs)) | P35:73 |
| `\ArchiveOneFiles` | 26 300 | same (manifest_entries; = verify steps.manifest.checked) | P35:73 |
| `\ArchiveReanalysisIdentical` | 114 | `reports/raw/phase11-archive-verify.json` (totals.identical; = per-file recount) | P39:172 "`IDENTICAL 114  IDENTICAL-after-normalisation 8  DIFFERS 0  NOT REGENERATED 8`" |
| `\ArchiveReanalysisNormalised` | 8 | same (totals.identical_normalised; = per-file recount) | P39:172 |

## Raw outputs

**Regeneration (Makefile argument list), determinism:**
```
$ uv run --frozen python scripts/paper_tables.py --analysis experiments/results/matrix/analysis \
    --fsync-analysis experiments/results/fsync-always/analysis --flakey experiments/results \
    --b5-session reports/raw/ws6-b5-s1-2026-09-08-attempt3 --writeloss-cell reports/raw/ws4-writeloss-s1-2026-09-07 \
    --ws5-everysec $WS5/t1-p0-everysec/analysis --ws5-p30 $WS5/t2-p30/analysis --ws5-keying $WS5/t2-keying/analysis \
    --fsync-always-45 experiments/results/fsync-always-2026-09-14/analysis \
    --abd-immediate experiments/results/abd-immediate-2026-09-24/analysis --out paper/generated
rc=0
$ git status --short paper/
 M paper/generated/numbers-n1.tex
$ git diff --stat paper/generated
 paper/generated/numbers-n1.tex | 89 +++++++++++++++++++++++++++++++++++++++++-
 1 file changed, 87 insertions(+), 2 deletions(-)
(second run) cmp sha-run1 sha-run2 -> BYTE-IDENTICAL
ac5fe44eccdb9589c218b526206fb3ba8bd8fc9d312c052eb21fb5c6a56c9a85  paper/generated/numbers-n1.tex
d58d9bbb41375c415708f519d87e44c50d6114fd18707c76ed6118f50ee0fe18  paper/generated/numbers.tex
(table-*.tex unchanged)
```

**Generated diff, `\newcommand` lines added** (each preceded in the file by its provenance comment):
```
+\newcommand{\NegOnlyStaleLow}{0.1}
+\newcommand{\NegOnlyStaleHigh}{0.5}
+\newcommand{\NegOnlyForeignRate}{1/30}
+\newcommand{\NegOnlyRunsPerCell}{15}
+\newcommand{\NegOnlyExecsPerRun}{10}
+\newcommand{\NegOnlyHTwoPrimeDelta}{\ensuremath{-}0.216}
+\newcommand{\NegOnlyHTwoPrimeDeltaLow}{\ensuremath{-}0.242}
+\newcommand{\NegOnlyHTwoPrimeDeltaHigh}{\ensuremath{-}0.189}
+\newcommand{\TlcStepsUntruthfulDup}{16}
+\newcommand{\TlcStepsNoReconcileDelay}{10}
+\newcommand{\TlcStepsOperator}{12}
+\newcommand{\MatrixPlanRuns}{1\,068}
+\newcommand{\MatrixPlanWallHours}{25}
+\newcommand{\BfourbDeferredNoDispatchApplied}{82}
+\newcommand{\BfourbDeferredExecutions}{90}
+\newcommand{\ArchiveOneRoots}{20}
+\newcommand{\ArchiveOneRunDirs}{1\,458}
+\newcommand{\ArchiveOneFiles}{26\,300}
+\newcommand{\ArchiveReanalysisIdentical}{114}
+\newcommand{\ArchiveReanalysisNormalised}{8}
```
The header's `% Sources:` list gained the four new files. The full diff is `git diff paper/generated/numbers-n1.tex`.

**Drift gate on a changed scratch matrix (real gate):**
```
changed 18d3ac7d-0cdb-4d2f-8a70-80b4ed8a310c   (one stranded B4b row: dispatch_attempts 0 -> 1)
$ uv run --frozen python scripts/check_paper_numbers.py --analysis <scratch>/analysis
  FAIL  numbers-n1.tex matches the CSVs
  PASS  numbers.tex matches the CSVs
  PASS  table-ablation.tex matches the CSVs
  ... (all other tables PASS; plus the 4 pre-existing stale-artifact FAILs)
36 passed, 5 failed
  - numbers-n1.tex matches the CSVs: regenerate: python scripts/paper_tables.py --analysis <scratch>/analysis --out .../paper/generated
gate rc=1
```

**Drift on a changed defaulted source (plan dump):**
```
$ diff reports/raw/e6-matrix-plan-full.txt <scratch>/plan.txt
15c15
<   estimated wall time  25.39 h (91422.0 s)
>   estimated wall time  27.39 h (98622.0 s)
$ paper_tables.py --analysis experiments/results/matrix/analysis --matrix-plan-dump <scratch>/plan.txt --out <scratch>/out
gen_rc=0, cmp vs paper/generated/numbers-n1.tex: differ (rc 1)
< \newcommand{\MatrixPlanWallHours}{25}
> \newcommand{\MatrixPlanWallHours}{27}
```

**Scanner after each batch:**
```
batch 1: prose numbers: 62 hit(s); 43 allowlisted, 19 baselined (report-only), 0 failing, 3 stale entr(ies)
         --write-baseline: wrote 19 baseline entries; numstat 0 3
         prose numbers: 62 hit(s); 43 allowlisted, 19 baselined (report-only), 0 failing, 0 stale entr(ies)
batch 2: prose numbers: 58 hit(s); 43 allowlisted, 15 baselined (report-only), 0 failing, 4 stale entr(ies)
         --write-baseline: wrote 15 baseline entries; numstat 0 7
         prose numbers: 58 hit(s); 43 allowlisted, 15 baselined (report-only), 0 failing, 0 stale entr(ies)
batch 3: prose numbers: 51 hit(s); 43 allowlisted, 7 baselined (report-only), 1 failing, 8 stale entr(ies)
           REFUSED paper-icml/sections/09-artifact.tex:23: 18\,494 (not in the existing baseline ...)
         -> line-23 replacement reverted, its two HEAD entries restored verbatim
         prose numbers: 52 hit(s); 43 allowlisted, 9 baselined (report-only), 0 failing, 0 stale entr(ies)  rc=0
         --write-baseline: wrote 9 baseline entries; cmp with the file -> SAME-AS-TOOL-OUTPUT
         git diff --numstat paper-icml/prose-number-baseline.txt -> 0 13
```

**Builds:**
```
$ bash scripts/build_icml_paper.sh            -> rc=0
---- 1 build(s) clean, 0 failed
prose numbers: 52 hit(s); 43 allowlisted, 9 baselined (report-only), 0 failing, 0 stale entr(ies)
build clean (main); artifacts promoted to .../paper-icml/main.pdf.
$ bash scripts/build_icml_paper.sh --anonymous -> rc=0
build clean (main-anon); artifacts promoted to .../paper-icml/main-anon.pdf.
grep -i undefined main.log: 4 x "LaTeX Font Warning: Font shape `T1/ptm/m/scit' undefined" (no references/citations)
pdftotext -layout before vs after: main diff_rc=0 lines=0; main-anon diff_rc=0 lines=0
Pages: main 42 -> 42; main-anon 41 -> 41; "References" on page 30 in all four
```

**IEEE gate (default):**
```
$ uv run --frozen python scripts/check_paper_numbers.py
  FAIL  anonymous build is not stale
        build artifacts predate the current sources: 1 changed (generated/numbers.tex); 1 added (generated/numbers-n1.tex); 1 removed (.scratch/aiscan/scan.sh)
  FAIL  supplementary.pdf is not stale      (same reason)
  FAIL  supplementary-anon.pdf is not stale (same reason)
  FAIL  build artifacts match current sources (same reason)
37 passed, 4 failed
```

**Targeted tests:**
```
$ uv run --frozen pytest -q -ra tests/test_build_paper_safety.py tests/test_check_paper_numbers_icml.py \
  tests/test_check_prose_numbers.py tests/test_generated_caption_numbers.py tests/test_icml_anonymity.py \
  tests/test_no_ai_language.py tests/test_no_repo_paths.py tests/test_paper_tables.py \
  tests/test_paper_tables_n1.py tests/test_run_tlc_expectations.py tests/test_paper_tables_icml_macros.py
271 passed in 14.69s
```

**Full suite:**
```
$ uv run --frozen pytest -q -ra --strict-markers --junitxml=<scratch>/junit.xml --cov=aep_core \
    --cov-report=term-missing --cov-report=xml:<scratch>/coverage.xml --cov-fail-under=90
TOTAL                                  2640    233    91%
Required test coverage of 90% reached. Total coverage: 91.17%
FAILED tests/test_b5_collect_contract.py::test_the_five_applicable_points_arm_five_distinct_positions
FAILED tests/test_b5_collect_contract.py::test_the_session_plan_records_the_point_each_cell_will_arm
FAILED tests/test_b5_collect_contract.py::test_the_recorded_crash_point_is_the_vocabulary_frozen_cells_use
FAILED tests/test_scripted_plan_is_frozen.py::test_the_corpus_is_not_empty - ...
4 failed, 3136 passed, 37 skipped, 3 warnings in 93.46s (0:01:33)
rc=1
```

## Environment
- WSL2 Ubuntu (kernel 6.18.58.1-microsoft-standard-WSL2), `~/aep`, branch `phase-71-icml-macros2` at `c06e3fc`.
- Python via `uv run --frozen`; pdfTeX/BibTeX from TeX Live as used by `scripts/build_icml_paper.sh`; poppler `pdftotext`/`pdfinfo`.
- Scratch: `/tmp/claude-1000/s/856368497567/scratchpad` (pre-edit PDFs, pdftotext dumps, drift scratch copies, hashes).

**Files created or modified:**
- created: `prompts/phase-71-icml-macros2-2026-12-16.md`, `tests/test_paper_tables_icml_macros.py`, `reports/phase-report-71-icml-macros2-2026-12-16.md`;
- modified: `scripts/paper_tables.py`, `paper/generated/numbers-n1.tex` (generator only), `paper-icml/sections/04-protocol.tex`, `paper-icml/sections/06-evaluation.tex`, `paper-icml/sections/08-threats.tex`, `paper-icml/sections/09-artifact.tex`, `paper-icml/appendix.tex`, `paper-icml/prose-number-baseline.txt`, `docs/42-icml-build.md`.
