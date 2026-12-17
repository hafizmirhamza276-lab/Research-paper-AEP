# Phase 69 (ICML-5a): generated macros for the N1 and TLA+ results, and a prose-number scanner

Date: 2026-12-16. Branch `phase-69-icml-macros` at `91b74c0`. Nothing is committed.

**Summary.**

- **Macros.** 37 macros, all generated from committed sources, are in a new file, `paper/generated/numbers-n1.tex`.
  - Every requested value has a source. **Nothing is BLOCKED.**
  - Regeneration is byte-identical across runs.
  - The drift gate fails when a source value changes.
- **Scanner.** The new prose-number scanner finds **68 hits** in `paper-icml`; 71 before the 3 `\arraystretch` layout lines were excluded.
  - 68 is at most 80, so the scanner **enforces**.
  - 43 hits are allowlisted with reasons.
  - The other 25 are measured values for ICML-5b to convert. They sit in a shrink-only baseline that is reported, not failed, so the build stays green while any new number fails.
- **Builds and gates.**
  - Both ICML builds exit 0 with every gate passing.
  - The IEEE numbers gate improved from 35 passed / 5 failed to 37 / 4.
  - Full suite: only the known failures.

---

## Asked

The phase 69 prompt (`prompts/phase-69-icml-macros-2026-12-16.md`) asked for seven things:

1. Save the prompt.
2. Implement the union of the docs/41 macros and the listed N1/TLA+ values from committed sources, or mark a value BLOCKED.
3. Regenerate, show the diff and determinism, and report `\CoreLoc`/`\HarnessLoc`.
4. Show the drift check failing on a changed source.
5. Write `scripts/check_prose_numbers.py` with an allowlist, choose its mode from the hit count, and show it failing and passing.
6. Wire the scanner into `build_icml_paper.sh` and document it in docs/42.
7. Compare the IEEE gate before and after, and run the targeted tests and the full suite.

## Done

### Step 1: prompt

- The next unused phase number is **69**: prompts and reports go up to 68, and the branch is named for 69.
- The prompt arrived in two messages. They are joined at "as it appears" + " in the report (NOT REFUTED)." and saved verbatim to `prompts/phase-69-icml-macros-2026-12-16.md`.

### Step 2: the macro set

**Where the macros live.** The generator writes them to a **new file, `paper/generated/numbers-n1.tex`**, not to `numbers.tex`. Reasons:

- `check_paper_numbers.check_macros_are_used` fails every `numbers.tex` macro the manuscript does not quote. These macros are emitted one phase before their prose, so they would all fail as orphans.
- The fix inside the gate would be `PENDING_MACROS` entries in `check_paper_numbers.py`, which is outside this phase's scope.
- The drift check regenerates and byte-compares *every* `*.tex` the generator writes, so the new file is under it automatically.
- The cost: the file is not `\input` yet, and the orphan check does not see it (Findings 3).

**New inputs.** `--n1-analysis`, `--n1-progress`, `--tla-configs` and `--tla-report` **default** to the committed files.

- This differs from WS-5's no-default rule (docs/25 R16). That rule exists because a default once wrote into a frozen root. These inputs are only read.
- With defaults, `check_paper_numbers.py` and `make reproduce-figures` produce the new file without being edited. The Makefile comment records two incidents where a new flag reached one caller and not the others.

**Values computed two ways.** Where a value can be computed twice, the generator computes both and exits without writing if they disagree:

- runs: `total_runs` = Σ cell runs = progress line count;
- executions: Σ cells = Σ `executions_per_run`;
- H1 counts = Σ over arm N, q=0 cells;
- H3 counts = Σ over arm N, q, ρ=0 cells;
- Σ UNSOUND = Σ `lost_effect_executions` over the `agrees=false` runs, with 0 in all other runs;
- the TLC final-suite names match `formal/configs` exactly, and every EXPECT header equals the stored EXPECTED column;
- every stored summary line equals its row count.

#### Macro table

Source abbreviations:

- **J** = `experiments/results/n1-negative-only-2026-12-15/analysis/n1-analysis.json`
- **P** = `experiments/results/n1-negative-only-2026-12-15/matrix-progress.jsonl`
- **C** = `formal/configs/*.cfg`
- **R57** = `reports/phase-report-57-n1-tla-2026-12-14.md` (raw `run_tlc.sh` output)
- **E** = `aep_core/core/connector_contract.py`

Matching sentences are quoted from `reports/phase-report-61-n1-results-2026-12-16.md` (R61) or R57.

| Macro | Value | Source | Matching sentence in the authoritative report | docs/41 item |
|---|---|---|---|---|
| `\NegOnlyCells` | 72 | J `len(per_cell)` | R61: "cells 72"; "`MANIFEST.csv` has 72 cells" | §3.1 "72 N1 cells" |
| `\NegOnlyRuns` | 1\,080 | J `total_runs` (= Σ cell runs = P lines) | R61: "collection \| 1 080 runs, 10 800 executions, 9.94 h" | §3.1 "1 080 N1 runs, 10 800 executions" |
| `\NegOnlyExecutions` | 10\,800 | J Σ `executions` (= P Σ `executions_per_run`) | R61, same row | same |
| `\NegOnlyWallHours` | 9.94 | P Σ `wall_seconds` / 3600 | R61: "Σ wall = 9.94 h" | prompt only |
| `\NegOnlyCrashPoints` | 6 | J distinct `crash_point` | R61: "all six crash points" | §3.1 "6 crash points" (marked "needs verification": no total-crash-point macro existed) |
| `\NumCapabilityClasses` | 4 | E members of `ReconciliationCapability` (parsed) | docs/41 C2 "four-class capability lattice" | §3.1 "4 capability classes" |
| `\NegOnlyHOneUnsound` | 0 | J `h1.unsound_refutations` | R61: "unsound_refutations 0, undetected_duplicates 0, lost_effects 0" | §3.1 "0 unsound refutations at q=0 (over 1800 executions)" |
| `\NegOnlyHOneDup` | 0 | J `h1.undetected_duplicates` | same | same |
| `\NegOnlyHOneLost` | 0 | J `h1.lost_effects` | same | same |
| `\NegOnlyHOneRuns` | 180 | J Σ runs, arm N, q=0 | R61: "Over 12 cells (180 runs, 1 800 executions)" | same |
| `\NegOnlyHOneExecutions` | 1\,800 | J Σ executions, same cells | same | same |
| `\NegOnlyHOneRuleOfThree` | 0.0017 | 3 / `\NegOnlyHOneExecutions`, 2 significant figures (computed; refuses if the count is not 0) | R61: "3/1 800 ≈ 0.0017 … over executions, which are not the unit" | prompt only |
| `\NegOnlyHOneVerdict` | NOT REFUTED | J `h1.verdict` | R61: "**H1 (soundness at q = 0, both ρ): NOT REFUTED.**" | prompt only |
| `\NegOnlyHTwoShare` | 0.351 | J `h2.removed_share.point` | R61: "removed_share **0.351 [0.338, 0.364]**" | §3.1 "0.351 [0.338, 0.364] removed-share" |
| `\NegOnlyHTwoShareLow` | 0.338 | J `h2.removed_share.ci_low` | same | same |
| `\NegOnlyHTwoShareHigh` | 0.364 | J `h2.removed_share.ci_high` | same | same |
| `\NegOnlyHTwoOracle` | 0.351 | J `h2.oracle_removable_fraction.point` | R61: "oracle_removable_fraction 0.351" | prompt only |
| `\NegOnlyHTwoVerdict` | NOT REFUTED | J `h2.verdict` | R61: "**H2 (benefit, q = 0, ρ = 0): NOT REFUTED.**" | prompt only |
| `\NegOnlyHTwoPrimeShare` | 0.136 | J `h2_prime.per_rho[0].removed_share_rho.point` | R61: "removed_share(ρ) **0.136 [0.113, 0.158]**" | prompt only |
| `\NegOnlyHTwoPrimeShareLow` | 0.113 | `….ci_low` | same | prompt only |
| `\NegOnlyHTwoPrimeShareHigh` | 0.158 | `….ci_high` | same | prompt only |
| `\NegOnlyHTwoPrimeBound` | 0.200 | J `h2_prime.per_rho[0].bound` (0.20001…) | R61: "does not exceed bound(a) **0.200**" | prompt only |
| `\NegOnlyHTwoPrimeVerdict` | NOT REFUTED | J `h2_prime.verdict` | R61: "**H2′ (ρ = 1/30, q = 0): NOT REFUTED.**" | prompt only |
| `\NegOnlyHThreeUnsoundLow` | 27 | J `h3.count_q_0_1` (= Σ cells, arm N, q=0.1, ρ=0) | R61: "count(q = 0.5) = **133** > count(q = 0.1) = **27**" | prompt only |
| `\NegOnlyHThreeUnsoundHigh` | 133 | J `h3.count_q_0_5` | same | prompt only |
| `\NegOnlyHThreeVerdict` | NOT REFUTED | J `h3.verdict` | R61: "**H3 (boundary, q > 0, ρ = 0, arm N): NOT REFUTED.**" | prompt only |
| `\NegOnlyDisagreeRuns` | 94 | P count `agrees == false` | R61: "Step 5: the 94 `agrees=False` runs" | prompt only |
| `\NegOnlyDisagreeUnsound` | 223 | J Σ `UNSOUND_refuted` (= P Σ lost effects over those runs) | R61: "The 223 UNSOUND executions across all 1 080 runs all lie in these 94 runs." | prompt only |
| `\NegOnlyRunsSettled` | 1\,080 | P count `settled == true` | R61: "all runs settled" | §3.1 "1 080 runs settled; 0 undetected duplicates in arm C (all 36 cells)" |
| `\NegOnlyArmCCells` | 36 | J cells with arm `NO_READBACK` | docs/41 "(all 36 cells)" | same |
| `\NegOnlyArmCDup` | 0 | J Σ `undetected_duplicates`, arm `NO_READBACK` | docs/41 row | same |
| `\NumTlcTotal` | 26 | C file count (= R57 final-suite rows) | R57: "all 26 configuration(s) matched their declared expectation" | CC3 (name as proposed) |
| `\NumTlcPassing` | 10 | C `EXPECT: pass` | docs/41 CC3 "= 10"; formal/README | CC3 |
| `\NumTlcMustFail` | 16 | C `EXPECT: fail …` | docs/41 CC3 "= 16" | CC3 |
| `\NumTlcPreNegOnly` | 16 | R57 rows of "HEAD's sixteen" raw block | R57: "The 16 existing `.cfg` files are byte-identical to HEAD"; "all 16 configuration(s) matched" | prompt only |
| `\TlcNegOnlyStates` | 5\,861\,174 | R57 final-suite row `negative-only`, STATES | R57: "`negative-only` (H1) \| pass \| pass \| 5,861,174 \| 29" | prompt only |
| `\TlcNegOnlyDepth` | 29 | same row, DEPTH | same | prompt only |

Notes on the table:

- **Reconciliation with docs/41.** docs/41's numbers table has seven "NEW MACRO NEEDED" rows: capability classes, runs/executions, cells, q=0 unsound, removed share, TLA+ counts, and settled/arm C. All seven are covered. Its "6 crash points" row (marked "needs verification") is added too. Rows marked "prompt only" come from the phase-69 prompt's list and are not in docs/41.
- **Naming.** The repository's style is CamelCase without digits (`\Bzero`, `\Pthirty`). The N1 macros use the prefix `NegOnly`, and hypotheses are spelled out (`HOne`, `HTwoPrime`, `HThree`). The CC3 names are used exactly as proposed.
- **Formatting.** Integers use `\,` thousands separators (`\PthirtyRuns` style). Shares and bounds have 3 decimals, as R61 prints them. Wall hours have 2 decimals. The rule-of-three bound uses `tex_sigfigs(…, 2)`.
- **BLOCKED: none.** "Configurations unchanged from before N1" has a machine-readable source: R57 stores the raw `run_tlc.sh` output of HEAD's suite. The `negative-only` states and depth come from R57's stored final-suite output. The same values appear in `formal/README.md` §4 and in the config's own comment.

### Step 3: regenerate, diff, determinism, `\CoreLoc` / `\HarnessLoc`

The generator was run once with the documented invocation (the Makefile's argument list, `--out paper/generated`).

- The diff of `paper/generated/` is in Raw outputs: `numbers-n1.tex` is new, and `numbers.tex` changed in 3 lines.
- A second run is **byte-identical**. All seven files hash the same as the first run's copy, and `diff -r` is empty.

**`\CoreLoc` and `\HarnessLoc` are defined, and were already.**

- The generator covers both: it counts lines of Python under `aep_core/` and `experiments/` on every run.
- The committed values were stale, which was phase 68's known drift. Regenerating moved them:
  - `\CoreLoc`: 6\,862 → **7\,241**;
  - `\HarnessLoc`: 30\,445 → **35\,847** (108 → 125 files).
- This is generator output, the only permitted way `paper/generated/` changes. It clears the `numbers.tex matches the CSVs` failure in both gates.
- The macros are live in `paper-icml/sections/05-implementation.tex:4,6`, so the ICML PDF now prints the new line counts. See Findings 2.

### Step 4: the drift check fails on a changed source

Two demonstrations, both on scratch copies:

- **(a) Generated file.** In a copy of `paper/generated/`, `\NegOnlyHTwoShare` was edited from 0.351 to 0.451. `check_paper_numbers.py --generated <scratch>` then printed `FAIL numbers-n1.tex matches the CSVs` and exited 1. Every other generated file passed.
- **(b) Frozen JSON.** In a copy of `n1-analysis.json`, `h2.removed_share.point` was set to 0.4511. `paper_tables.py --n1-analysis <scratch>` then wrote `\NegOnlyHTwoShare{0.451}`, and `diff` against the committed file exits 1.

`git status` shows nothing under `experiments/`. The same properties are also tests: `test_a_changed_source_value_changes_the_macro` and `test_the_committed_file_is_what_the_generator_writes`.

### Step 5: the prose-number scanner

`scripts/check_prose_numbers.py` is specified in its docstring and in docs/42 §10.2.

**First run.** With `--no-baseline`, the first run found **71 hits**. 3 of them were `\renewcommand{\arraystretch}{1.08}`, a layout setting, which the scanner now strips (only for `\arraystretch`). That leaves **68**:

| File | Hits |
|---|---|
| `paper-icml/sections/09-artifact.tex` | 25 |
| `paper-icml/sections/06-evaluation.tex` | 21 |
| `paper-icml/appendix.tex` | 6 |
| `paper-icml/sections/04-protocol.tex` | 5 |
| `paper-icml/sections/08-threats.tex` | 4 |
| `paper-icml/sections/07-related.tex` | 3 |
| `paper-icml/sections/03-model.tex` | 2 |
| `paper-icml/sections/05-implementation.tex` | 2 |
| abstract (`main.tex`), 01, 02 | 0 |
| **total** | **68** |

**At most 80, so the scanner enforces.**

- **Allowlisted: 43 hits, in 31 entries.** Each entry has a reason. The categories are:
  - software versions (Redis 7.2/7.2.5, Python 3.13, Windows 11);
  - confidence and significance levels (95%, the 97.5th quantile, the Bonferroni 80%, α=0.05, the 3v3 exact-p floor 0.1);
  - protocol and configuration constants (B ≥ 15 s, 24 h budget, 31-day retention, the 1 000 ms everysec/WAITAOF window, the 200 ms injector delay, the 2 000 ms mock delay, HTTP 500, the cited draft's 24 h);
  - design parameters (the 30% crash-probability regime);
  - archive dates.
- **Not allowlisted: 25 measured values.** They are listed under Findings 1 for ICML-5b. Allowlisting them would be wrong, and leaving them unlisted would fail the build that step 6 requires to exit 0.
- **How the build stays green.** The 25 are recorded in a **generated baseline**, `paper-icml/prose-number-baseline.txt`. This is how I reconciled step 5's ≤80 branch with step 6.
  - Baselined hits are **reported** (`REPORT` lines in the build log), not failed.
  - Every other hit fails.
  - A baseline line that stops matching fails as `STALE`, so the file only shrinks.
  - `--write-baseline` refuses to add entries (`REFUSED`, exit 1). Only `--bootstrap` records everything; it was used once, here.
  - This is the "report-only for the existing text, enforcing for new text" mechanism from the >80 branch, applied only to measured values, after allowlisting what is genuinely not measured.

**Failing and passing, on a scratch copy of `paper-icml`** (raw output below):

1. An unchanged copy passes (exit 0).
2. `We removed 35.1\% of declared ambiguity over 1\,080 runs.` inserted in `06-evaluation.tex` fails (exit 1) with `FAIL paper-icml/sections/06-evaluation.tex:498: 35.1\%` and `…: 1\,080`.
3. The same sentence written as `\NegOnlyHTwoShare{}` / `\NegOnlyRuns{}` passes (exit 0).
4. `--write-baseline` refuses a new `4\,096` (`REFUSED`, exit 1), and the gate then fails on it.
5. Removing the baselined `82` leaves two `STALE` baseline lines (exit 1).
6. An allowlist entry without a reason is a parse error (exit 1).

The stale check also fired on my own first allowlist. An entry for `inside a $1\,000$\,ms fsync period` was redundant with a broader entry and was reported `STALE`, so I removed it.

### Step 6: build wiring and docs

`scripts/build_icml_paper.sh` gained an `=== hand-typed numbers in the prose ===` gate.

- It runs after the AI-language gate, on both builds, and counts towards `DO NOT SUBMIT` like the others.
- It takes `--root "$(dirname "$PAPER_ICML")"`, so allowlist paths still resolve when `AEP_PAPER_ICML_DIR` points at a scratch tree.

Results:

- `bash scripts/build_icml_paper.sh` → **exit 0**, `build clean (main)`, 37 pages.
- `bash scripts/build_icml_paper.sh --anonymous` → **exit 0**, `build clean (main-anon)`, anonymity check passed.
- Both print `prose numbers: 68 hit(s); 43 allowlisted, 25 baselined (report-only), 0 failing, 0 stale entr(ies)`.
- **The gate can fail the build.** `AEP_PAPER_ICML_DIR=<scratch copy with 35.1\% typed in>` → exit 1, `FAIL … 35.1\%`, `DO NOT SUBMIT: 1 check(s) failed. Existing main.pdf preserved.`

`docs/42-icml-build.md` gained four rows in the §5 table and a new **§10**, which covers the macro file, its sources and defaults, the scanner, the allowlist, the baseline and the build wiring.

### Step 7: gates and tests

- **IEEE numbers gate** (`scripts/check_paper_numbers.py`, default):
  - before: **35 passed, 5 failed**;
  - after: **37 passed, 4 failed**;
  - `numbers.tex matches the CSVs` went from FAIL to PASS, and `numbers-n1.tex matches the CSVs` is a new PASS;
  - the remaining 4 are the baseline's stale-artifact items: anonymous build, `supplementary.pdf`, `supplementary-anon.pdf`, and build artifacts vs sources;
  - **not worse.**
- **ICML numbers gate** (`--paper paper-icml --generated paper/generated --figures paper/figures`): **28 passed, 3 failed**, against 26/4 in phase 68. The 3 are phase 68's known items: anonymous build not stale, the byline model mismatch, and provenance.
- **Tests for the new and changed scripts.** `tests/test_paper_tables.py`, `test_paper_tables_n1.py` (new), `test_check_prose_numbers.py` (new), `test_check_paper_numbers_icml.py`, `test_icml_anonymity.py`, `test_generated_caption_numbers.py` and `test_build_paper_safety.py`, run with `-q -ra`: **147 passed, 0 failed, 0 skipped.** The new files alone: 69 passed.
- **Full suite, CI command** (`uv run --frozen pytest -q -ra --strict-markers --junitxml … --cov=aep_core --cov-fail-under=90`): **6 failed, 3101 passed, 37 skipped**, coverage 91.17%.
  - **The 6 failures** are all on the known list: `test_the_corpus_is_not_empty`; the three in `test_b5_collect_contract`; and two `test_cumulative_counter` tests (`test_the_probe_detects_loss_when_it_is_injected`, `test_sigkill_mid_flight_loses_nothing_and_double_counts_nothing`), the flaky set. Phase 68 had a different pair from the same file.
  - **The 37 skips** match phase 68's count and are not mine. They are Redis-integration tests (`AEP_PHASE2_REDIS_INTEGRATION` unset), tests needing archived collections, and the empty-corpus parametrisations.
  - **Passed went from 3032 to 3101**, an increase of exactly the 69 new tests.

## Not done and why

- **No prose was edited**, and no `\input{generated/numbers-n1}` was added. Both are out of scope: `paper-icml/main.tex` and the sections belong to ICML-5b.
- **`check_paper_numbers.py` was not changed**, so its orphan check does not cover `numbers-n1.tex` (Findings 3).
- **`make reproduce-figures` was not run.** Its argument list is unchanged, and the new inputs reach it through defaults. Not verified by running it.
- **Values not BLOCKED.** None.

## Findings outside scope

1. **25 measured values are typed by hand in the ICML prose.** They are now in the baseline; ICML-5b should turn each into a macro. Most have no generator source yet.
   - `04-protocol.tex:282–284`: TLC counterexample lengths 16, 10, 12. The single-digit rows 4, 8, 8, 9 in the same table are not flagged (see 4).
   - `06-evaluation.tex:302`: "30 of 30".
   - `06-evaluation.tex:921`: "82 of B4b's 90 executions".
   - `08-threats.tex:292`, `09-artifact.tex:64` and `appendix.tex:255`: "plan is 1\,068 runs". This is a plan number, not a measurement, but it lives in a committed plan and should be generated.
   - `09-artifact.tex:11–25`, archive facts:
     - 20 roots, 1\,458 run directories and 26\,300 files;
     - 11 roots, 1\,332 run directories and 18\,494 files;
     - 2\,790 run directories and 44\,794 files in all;
     - 848 MB uncompressed and 42 MB compressed;
     - the 432-run evaluation;
     - 26\,300 and 18\,494 entries;
     - 114 analysis products;
     - 25 h estimated wall time.
2. **`\CoreLoc` and `\HarnessLoc` drift with every code change.** They are counted from the working tree, so any edit under `aep_core/` or `experiments/` turns `numbers.tex matches the CSVs` red until someone regenerates. This is the third time it has been reported (phases 10, 23, 68). This phase's regeneration also changes the printed implementation size (`05-implementation.tex:4,6`) to 7\,241 / 35\,847 lines. The author should confirm that is intended for the ICML text, or pin the count to a tagged commit.
3. **`numbers-n1.tex` is outside two checks.**
   - It is not `\input` by either tree.
   - `check_macros_are_used` reads only `numbers.tex`, so an N1 macro that ICML-5b never uses would not be reported.
   - Suggested fix for ICML-5b: `\input` the file and extend the orphan check to `numbers*.tex`, or move the macros into `numbers.tex` once they are used.
4. **The scanner ignores single digits, as specified.** Measured single-digit values (the counterexample lengths 4/8/8/9, "Defaults are 8 attempts") pass unseen. Widening the rule would flag every "Proposition 1" and "S0–S5", so it needs a different design, such as a context-aware rule.
5. **Two different 16s.**
   - `\NumTlcMustFail` = 16 is the configurations that must fail.
   - `\NumTlcPreNegOnly` = 16 is the configurations that existed before N1.
   - These are different sets: the pre-N1 sixteen include 7 passing configs. ICML-5b prose must not use one for the other.
   - `paper/sections/04-protocol.tex:259,303` ("Seven of the nine…") still describes only the original classes (R57 Findings 6, docs/41 CC3).
6. **Existing `SyntaxWarning: invalid escape sequence '\A'`** in `scripts/paper_tables.py`, in the `--abd-immediate` help string (`"the \Abd* macros…"`, not a raw string). It is printed on every run and appears in pytest's warning summary. It is harmless today but becomes an error in a future Python.
7. **`\NegOnlyWallHours` is the sum of per-run wall time.** R61 gives both "9.94 h (log; Σ run wall = 9.94 h)". The macro is the sum, and its comment says so. If the paper means elapsed wall-clock, the source should be the collection log, which is not committed.

## Raw outputs

### Generator, first run, and the diff of `paper/generated/`

```
$ uv run --frozen python scripts/paper_tables.py --analysis experiments/results/matrix/analysis \
    --fsync-analysis experiments/results/fsync-always/analysis --flakey experiments/results \
    --b5-session reports/raw/ws6-b5-s1-2026-09-08-attempt3 --writeloss-cell reports/raw/ws4-writeloss-s1-2026-09-07 \
    --ws5-everysec experiments/results/ws5-2026-09-10/t1-p0-everysec/analysis \
    --ws5-p30 experiments/results/ws5-2026-09-10/t2-p30/analysis \
    --ws5-keying experiments/results/ws5-2026-09-10/t2-keying/analysis \
    --fsync-always-45 experiments/results/fsync-always-2026-09-14/analysis \
    --abd-immediate experiments/results/abd-immediate-2026-09-24/analysis --out paper/generated
/home/demo_account/aep/scripts/paper_tables.py:4251: SyntaxWarning: invalid escape sequence '\A'
wrote paper/generated/numbers-n1.tex
wrote paper/generated/numbers.tex
wrote paper/generated/table-ablation.tex
wrote paper/generated/table-ambiguity-by-crashpoint.tex
wrote paper/generated/table-deployment-choice.tex
wrote paper/generated/table-latency.tex
wrote paper/generated/table-outcomes.tex
exit=0

$ git status --short paper/generated
 M paper/generated/numbers.tex
?? paper/generated/numbers-n1.tex

$ git diff paper/generated
--- a/paper/generated/numbers.tex
+++ b/paper/generated/numbers.tex
@@ -664,11 +664,11 @@
 % lines of Python under aep_core/, excluding __pycache__
 % 14 files; regenerated on every run of this script
-\newcommand{\CoreLoc}{6\,862}
+\newcommand{\CoreLoc}{7\,241}
 
 % lines of Python under experiments/, excluding __pycache__
-% 108 files; regenerated on every run of this script
-\newcommand{\HarnessLoc}{30\,445}
+% 125 files; regenerated on every run of this script
+\newcommand{\HarnessLoc}{35\,847}
```

The new file in full is `paper/generated/numbers-n1.tex`: 37 `\newcommand`s, each preceded by its provenance comment. The values are those in the table above.

### Determinism

```
$ <same command, second run>
$ diff -r <copy of run 1> paper/generated && echo BYTE-IDENTICAL
BYTE-IDENTICAL
$ sha256sum (run 2 and run 1 copies) | uniq -c on hashes
      2 14143e47…   2 2338e6f8…   2 4053e98f…   2 4d2ce863…   2 5be75158…   2 d58d9bbb…   2 fec7106d…
```

### Drift

```
(a) scratch copy of paper/generated, \NegOnlyHTwoShare 0.351 -> 0.451
$ uv run --frozen python scripts/check_paper_numbers.py --generated <scratch>/drift-gen
  FAIL  numbers-n1.tex matches the CSVs
  PASS  numbers.tex matches the CSVs
  PASS  table-ablation.tex matches the CSVs
  ... (other tables PASS)
36 passed, 5 failed
exit=1

(b) scratch copy of n1-analysis.json, h2.removed_share.point = 0.4511
$ uv run --frozen python scripts/paper_tables.py --analysis experiments/results/matrix/analysis \
    --n1-analysis <scratch>/n1-analysis.json --out <scratch>/drift-b-out
gen exit=0
$ diff paper/generated/numbers-n1.tex <scratch>/drift-b-out/numbers-n1.tex
64c64
< \newcommand{\NegOnlyHTwoShare}{0.351}
---
> \newcommand{\NegOnlyHTwoShare}{0.451}
diff exit=1
```

### Scanner

```
$ uv run --frozen python scripts/check_prose_numbers.py --no-baseline --summary   # first run, before the \arraystretch strip
hits by file:
      7  paper-icml/appendix.tex
      1  paper-icml/sections/02-motivating.tex
      3  paper-icml/sections/03-model.tex
      5  paper-icml/sections/04-protocol.tex
      2  paper-icml/sections/05-implementation.tex
     21  paper-icml/sections/06-evaluation.tex
      3  paper-icml/sections/07-related.tex
      4  paper-icml/sections/08-threats.tex
     25  paper-icml/sections/09-artifact.tex
     71  total

$ uv run --frozen python scripts/check_prose_numbers.py --no-baseline     # with the allowlist, first draft
  STALE   prose-number-allowlist.txt:43: 'inside a $1\,000$\,ms fsync period' covers no hit
prose numbers: 68 hit(s); 43 allowlisted, 0 baselined (report-only), 25 failing, 1 stale entr(ies)

$ uv run --frozen python scripts/check_prose_numbers.py --write-baseline
wrote 25 baseline entries to /home/demo_account/aep/paper-icml/prose-number-baseline.txt
$ uv run --frozen python scripts/check_prose_numbers.py --summary
prose numbers: 68 hit(s); 43 allowlisted, 25 baselined (report-only), 0 failing, 0 stale entr(ies)
exit=0

Scratch copy of paper-icml:
=== 1. clean scratch copy (unchanged) ===
prose numbers: 68 hit(s); 43 allowlisted, 25 baselined (report-only), 0 failing, 0 stale entr(ies)
exit=0
=== 2. hand-typed measured value in a scratch section ===
498:We removed 35.1\% of declared ambiguity over 1\,080 runs. We hard-kill Redis at \textt
  FAIL    paper-icml/sections/06-evaluation.tex:498: 35.1\%
  FAIL    paper-icml/sections/06-evaluation.tex:498: 1\,080
prose numbers: 70 hit(s); 43 allowlisted, 25 baselined (report-only), 2 failing, 0 stale entr(ies)
exit=1
=== 3. same value written with a generated macro instead ===
prose numbers: 68 hit(s); 43 allowlisted, 25 baselined (report-only), 0 failing, 0 stale entr(ies)
exit=0
=== 4. --write-baseline refuses to absorb a new number ===
  REFUSED paper-icml/sections/05-implementation.tex:54: 4\,096 (not in the existing baseline; make it a macro or an allowlist entry)
exit=1
  FAIL    paper-icml/sections/05-implementation.tex:54: 4\,096
exit=1
=== 5. removing a baselined number leaves a STALE baseline line ===
  STALE   prose-number-baseline.txt: paper-icml/sections/06-evaluation.tex | 82 | that pattern appears in 82 of B4b's 90 executions, and it is the signature of
  STALE   prose-number-baseline.txt: paper-icml/sections/06-evaluation.tex | 90 | that pattern appears in 82 of B4b's 90 executions, and it is the signature of
exit=1
=== 6. allowlist entry without a reason is rejected ===
prose-number-allowlist.txt:56: want '<file> | <context> | <reason>' with all three non-empty
exit=1
```

### Builds

```
$ bash scripts/build_icml_paper.sh
normal exit=0
=== hand-typed numbers in the prose ===
prose numbers: 68 hit(s); 43 allowlisted, 25 baselined (report-only), 0 failing, 0 stale entr(ies)
build clean (main); artifacts promoted to /home/demo_account/aep/paper-icml/main.pdf.

$ bash scripts/build_icml_paper.sh --anonymous
anon exit=0
=== hand-typed numbers in the prose ===
prose numbers: 68 hit(s); 43 allowlisted, 25 baselined (report-only), 0 failing, 0 stale entr(ies)
=== anonymity check on the staged PDF ===
build clean (main-anon); artifacts promoted to /home/demo_account/aep/paper-icml/main-anon.pdf.

$ AEP_PAPER_ICML_DIR=<scratch tree with "We removed 35.1\% of declared ambiguity." typed in> bash scripts/build_icml_paper.sh
broken-tree build exit=1
=== hand-typed numbers in the prose ===
  FAIL    paper-icml/sections/06-evaluation.tex:498: 35.1\%
prose numbers: 69 hit(s); 43 allowlisted, 25 baselined (report-only), 1 failing, 0 stale entr(ies)
DO NOT SUBMIT: 1 check(s) failed. Existing main.pdf preserved.
```

### Numbers gates

```
IEEE, before:                              IEEE, after:
  FAIL  numbers.tex matches the CSVs         FAIL  anonymous build is not stale
  FAIL  anonymous build is not stale         FAIL  supplementary.pdf is not stale
  FAIL  supplementary.pdf is not stale       FAIL  supplementary-anon.pdf is not stale
  FAIL  supplementary-anon.pdf is not stale  FAIL  build artifacts match current sources
  FAIL  build artifacts match current sources
35 passed, 5 failed                         37 passed, 4 failed

ICML (--paper paper-icml --generated paper/generated --figures paper/figures), after:
  FAIL  anonymous build is not stale
  FAIL  anonymous build carries no byline
  FAIL  build artifacts match current sources
28 passed, 3 failed
```

### Tests

```
$ uv run --frozen pytest tests/test_paper_tables.py tests/test_paper_tables_n1.py tests/test_check_prose_numbers.py \
    tests/test_check_paper_numbers_icml.py tests/test_icml_anonymity.py tests/test_generated_caption_numbers.py \
    tests/test_build_paper_safety.py -q -ra -p no:cacheprovider --no-cov
147 passed in 12.50s

$ uv run --frozen pytest -q -ra --strict-markers --junitxml=<scratch>/junit.xml --cov=aep_core \
    --cov-report=term-missing --cov-report=xml:<scratch>/coverage.xml --cov-fail-under=90
TOTAL                                  2640    233    91%
Required test coverage of 90% reached. Total coverage: 91.17%
FAILED tests/test_b5_collect_contract.py::test_the_five_applicable_points_arm_five_distinct_positions
FAILED tests/test_b5_collect_contract.py::test_the_session_plan_records_the_point_each_cell_will_arm
FAILED tests/test_b5_collect_contract.py::test_the_recorded_crash_point_is_the_vocabulary_frozen_cells_use
FAILED tests/test_cumulative_counter.py::test_the_probe_detects_loss_when_it_is_injected
FAILED tests/test_cumulative_counter.py::test_sigkill_mid_flight_loses_nothing_and_double_counts_nothing
FAILED tests/test_scripted_plan_is_frozen.py::test_the_corpus_is_not_empty - ...
6 failed, 3101 passed, 37 skipped, 3 warnings in 96.78s (0:01:36)
```

### `git status --short` (final)

```
 M docs/42-icml-build.md
 M paper/generated/numbers.tex
 M scripts/build_icml_paper.sh
 M scripts/paper_tables.py
?? paper-icml/prose-number-allowlist.txt
?? paper-icml/prose-number-baseline.txt
?? paper/generated/numbers-n1.tex
?? prompts/phase-69-icml-macros-2026-12-16.md
?? reports/phase-report-63-n5-pilot-prediction-2026-12-16.md   (pre-existing, untouched)
?? reports/phase-report-69-icml-macros-2026-12-16.md
?? scripts/check_prose_numbers.py
?? tests/test_check_prose_numbers.py
?? tests/test_paper_tables_n1.py
```

## Environment

- WSL2 Ubuntu, kernel `6.18.58.1-microsoft-standard-WSL2`, `~/aep`, branch `phase-69-icml-macros` at `91b74c0`.
- uv 0.13.15, Python 3.13.0 (`uv run --frozen`); pdfTeX 3.141592653-2.6-1.40.28 (TeX Live 2025/Debian).
- No Docker or Redis used. Scratch files are under the session scratchpad, never in `experiments/` or `paper/generated/`.
