# Phase 61 report: N1.4b-3, freeze the N1 results, verify, and write the results report

Date: 2026-12-16. Prompt: `prompts/phase-61-n1-results-2026-12-16.md`. Branch `phase-61-n1-results`, HEAD `29c331b`.
- Nothing is committed or staged.
- The only git commands used were `status`, `diff`, `ls-files`, `check-ignore` and `archive` (to a tar stream extracted into the scratch directory).
- No container was started and no collection was run.

**Phase number 61.** Phase 60 was the last in `prompts/`, and the branch is named `phase-61-…`.

**The one thing to read first.** The pre-registered analysis reproduces byte-for-byte, and all four verdicts are **NOT REFUTED**, as computed.
- **But the mandated freeze tool changed bytes inside the run directories.** Its first pass rewrote the 1 080 `ground_truth.sqlite3-shm` files, which are SQLite's WAL index (§"Step 4", Finding F1).
- No database, no WAL and none of the other 25 923 run-data files changed.
- The as-collected digests of all 27 003 run-data files were taken before any tool ran, and they are now tracked.
- The acceptance criterion "No run data changed" therefore holds for everything except those 1 080 index files. That exception is stated here rather than discovered later.

---

## Asked
Steps 1 to 8 of the prompt:
- freeze the N1 root and verify `SHA256SUMS`;
- extend the raw-archive manifest to cover all 1 080 runs;
- reproduce the pre-registered analysis;
- classify the 94 `agrees=False` runs;
- run the tooling checks;
- write this report with a claims ledger;
- propose the commit grouping.

## Done

### Step 1: prompt
Saved verbatim to `prompts/phase-61-n1-results-2026-12-16.md`.

### Step 2: inventory (read-only)
| item | value |
|---|---|
| run directories | **1 080**, plus `analysis/` |
| files | 27 004 at inventory time: 27 003 run-data and top-level files, plus `analysis/n1-analysis.json` |
| total size | 608 790 712 bytes (627 MB) |
| runs without `summary.json` | **0** |
| files > 50 MB | **0**; the largest is `matrix-progress.jsonl` at 1 521 538 bytes |
| git status of the root | wholly ignored: `.gitignore:148` `experiments/results/*` |

**How the repository tracks earlier roots.** `.gitignore` lines 78–81 and 134–146 say raw run directories "are published as an archive, not committed". For each root, only re-included derived files are tracked:
- for `abd-immediate-2026-09-24`, 14 files: `matrix-plan.json`, `matrix-plan.txt`, `matrix-progress.jsonl` and `analysis/*.csv|json`;
- for `matrix`, `MANIFEST.csv`, `SHA256SUMS` and the analysis CSVs.

Committing N1 the same way means about 2.8 MB of plan, progress, analysis and freeze files, all far under GitHub's limits. **No STOP.**
- The raw 608 MB goes to the archive part (step 4), not to git.
- Re-including the files needs `.gitignore` lines. `.gitignore` is outside this phase's bounds, so the exact lines are proposed in step 8.

### Step 3: reproduction (identical)
```
uv run --frozen python scripts/analyse_n1.py --results-root experiments/results/n1-negative-only-2026-12-15 \
    --resamples 10000 --seed 20260806 --json <scratch>/n1-analysis.json > <scratch>/n1-analysis.txt
rc=0
diff ~/n1-analysis.txt <scratch>/n1-analysis.txt          -> TEXT-IDENTICAL
cmp <scratch>/n1-analysis.json <root>/analysis/n1-analysis.json -> JSON-IDENTICAL
sha256 (both .txt) 57dfd7e70c8fcf7e201b089dfcaa4dae59d892cb03b0bf6c077954bf4e145e6b
sha256 (both .json) 54bed62b3f7681cce716face339ca8bc6c35a751ae696ccb591f9e861f91d355
```
Every verdict and every per-cell row is byte-identical to the author's output.

### Step 4: freeze, verify, archive manifest

**4a. The freeze tool needed an option, which was added and tested.**
- The first `freeze_results.py` run, with no option, printed `cells 6`. Its cell key `(regime, system, crash point, response class, keying)` has no arm, q or ρ.
- So the 72 design cells collapsed to 6, and arm N was listed under `response_class NO_READBACK`. The script's own docstring calls a manifest that disagrees with the analysis "worse than no manifest".
- **`--n1`** was added. It extends the key with `declared_capability`, `stale_read_probability` and `foreign_writer_rate`, loaded through `scripts/analyse_n1.load_results`, the loader the pre-registered analysis uses.
- It fails closed if the two loaders disagree on any run.
- The default output is unchanged. Re-running without `--n1` reproduced `MANIFEST.md` `b260c51c…` and `MANIFEST.csv` `ea62cb71…` byte-for-byte.

```
uv run --frozen python scripts/freeze_results.py --results-root experiments/results/n1-negative-only-2026-12-15 \
    --label "N1 NEGATIVE_ONLY_READBACK, 2026-12-15" --n1
wrote experiments/results/n1-negative-only-2026-12-15/MANIFEST.md
wrote experiments/results/n1-negative-only-2026-12-15/MANIFEST.csv
wrote experiments/results/n1-negative-only-2026-12-15/SHA256SUMS  (3 files)

completed runs 1080   executions 10800 (10800 crashed)   cells 72   incomplete dirs 0

$ (cd <root> && sha256sum -c SHA256SUMS)
MANIFEST.md: OK
MANIFEST.csv: OK
analysis/n1-analysis.json: OK

273175443903225bd0aa3cb389ef71acff75ef3a769584031ecd68171d9370cd  MANIFEST.md
b1f5059123d9848a03956edb745661d8da4b983e7a55cf51fd9e6645d378311c  MANIFEST.csv
54bed62b3f7681cce716face339ca8bc6c35a751ae696ccb591f9e861f91d355  analysis/n1-analysis.json
```
`MANIFEST.csv` has 72 cells with 15 runs each, 1 080 in total. It was run on Linux (A300704, WSL2 ext4), and the files are LF, ASCII.

**4b. The raw-archive manifest now covers every run directory (B15).**
- **`build_raw_archive.py --n1-part`** was added: a fourth part with the N1 root as its only source.
- It refuses unless it finds exactly 1 080 `run-config.json` files, each beside a `summary.json`.
- It declares every other N1-related run directory on the host, with reasons:
  - the phase-58 `.scratch/phase58/{smoke-n1, n1-mutant, n1-probe2, smoke-before, smoke-after}`;
  - the `git archive` copy `.scratch/phase58/head/`.
- `--verify-sources-unchanged` works with it.
- The earlier three parts are not reopened.
- It is recorded in **`docs/29-archive-deposit.md` §1a**. That section is new and explicitly NOT part of the nine-file deposit; how to deposit it is the author's decision.

```
$ uv run --frozen python scripts/build_raw_archive.py --n1-part --output /home/demo_account/aep-raw-archive-n1 --json <scratch>/archive-build.json
archiving 1 collection roots into /home/demo_account/aep-raw-archive-n1
  n1-negative-only-2026-12-15                  1080 runs   27007 files

manifest entries : 27008
payload bytes    : 608,812,840
tar bytes        : 654,120,960
tar.gz bytes     : 38,284,362
tar.gz sha256    : 420047bbaeef7f134626a7a6cf224e534fe42fea03f298333089ef642f6c892d
tar sha256       : 9331db763437316d97f95159fdb377d37340b1ff89058eeb79b0816a934604dd
MANIFEST sha256  : f5af4dd106da372c3a1b361652aec19d7b4facb560ba3aea9e089b03121bbd1c

$ ... --n1-part --output /home/demo_account/aep-raw-archive-n1 --verify-sources-unchanged
re-digested 27007 source files against /home/demo_account/aep-raw-archive-n1/MANIFEST.sha256
UNCHANGED: every source file still digests to its manifest value.

$ tar xzf aep-raw-evidence.tar.gz -C <scratch>/extract && cd <scratch>/extract && sha256sum -c --quiet MANIFEST.sha256
ALL 27008 OK
distinct run directories in manifest: 1080    summary.json entries: 1080
ARCHIVE-METADATA.json sha256 ce14ba182b02c1f86a83b1f149747042dc481e67e1fef893c0c360cd47e86284
```

**4c. Finding F1: the freeze's first `load_run` pass rewrote every `-shm` file.**
- Before any tool ran, I digested all 27 003 run-data files.
- After the freeze, **exactly 1 080 differ, and every one is a `ground_truth.sqlite3-shm`**. All `ground_truth.sqlite3`, all `-wal` and all 25 923 other files are byte-identical (compared entry by entry against the archive manifest).
- Cause: `experiments/analyze.py:247` opens the ledger `sqlite3.connect(f"file:{ledger_path}?mode=ro", uri=True)`. In WAL mode a read-only reader still writes the shared-memory WAL index.
- Reproduced on a **copy** of an unread phase-58 smoke run: the first `load_run` changed `-shm` only, and a second `load_run` changed nothing.
- Consequences:
  - The `-shm` holds no ledger data; SQLite rebuilds it from the WAL.
  - **The as-collected `-shm` bytes are not recoverable, only their digests.**
  - Those digests are now tracked: `reports/raw/phase61-n1-run-data-sha256-as-collected.txt.gz` (all 27 003 files) and `reports/raw/phase61-n1-shm-sha256-as-collected.txt` (the 1 080 `-shm` lines).
  - The archive part carries the post-freeze `-shm`, and docs/29 §1a says so.
- Any earlier root frozen or analysed through `load_run` will have had the same thing happen. The fix belongs in `experiments/` and is listed under "Findings outside scope".

### Step 5: the 94 `agrees=False` runs: all accounted for
Computed from every run's `summary.json` and cross-checked with `matrix-progress.jsonl`; both give the same 94 run ids. The collection log prints only the first 20 names.

| class | runs |
|---|---|
| arm N, q > 0, contains ≥ 1 UNSOUND refutation | **94** |
| anywhere else (arm C, or q = 0, or no UNSOUND) | **0** |

- In each of the 94 runs, **number of reconcile disagreements = UNSOUND refutations = lost effects**.
- Every disagreement is reconcile rule "the system asserted a definitive no-effect and the ledger records an effect" on a `FAILED_CONFIRMED` execution. This is the pre-registered deviation-4 signature.
- No run with an UNSOUND refutation has `agrees=True`.
- The 223 UNSOUND executions across all 1 080 runs all lie in these 94 runs.

By q, ρ and crash point (runs [UNSOUND executions]):

| q | ρ | after_resolution_before_barrier | after_response_before_resolution | mid_dispatch | runs |
|---|---|---|---|---|---|
| 0.1 | 0 | 1 [1] | 9 [13] | 10 [13] | 20 |
| 0.1 | 1/30 | 2 [2] | 3 [3] | 6 [6] | 11 |
| 0.5 | 0 | 4 [4] | 15 [63] | 15 [66] | 34 |
| 0.5 | 1/30 | 2 [2] | 13 [23] | 14 [27] | 29 |
| | | | | **total** | **94** (223 UNSOUND) |

- No disagreeing run lies at `before_intent_write`, `after_intent_before_barrier` or `after_barrier_before_dispatch`.
- The per-run list (arm, q, ρ, crash point, UNSOUND, lost, dup, disagreements, run id) is in `reports/raw/phase61-n1-agrees-false-and-tooling-checks.txt`. It was produced by `reports/raw/phase61_n1_classify.py`, which only reads.

### Step 6: tooling checks (pre-registration §3)
| check | result |
|---|---|
| runs with `foreign_delivery_agrees = false` | **0** of 1 080 |
| foreign-hook call failures | **0** of 152 100 calls, in 0 runs |
| runs with ρ > 0 and zero delivered increments **outside** `before_intent_write` | **0** |
| non-delivery, **arm C** | 31 of 270 ρ > 0 runs, **all 31 at `before_intent_write`** (11 / 7 / 13 at q = 0 / 0.1 / 0.5) |
| non-delivery, **arm N** | 31 of 270 ρ > 0 runs, **all 31 at `before_intent_write`** (11 / 7 / 13) |
| delivered increments, ρ > 0 | arm C 2 674 (mock-logged 2 674); arm N 2 686 (mock-logged 2 686) |
| ρ = 0 runs with any hook call or delivery | 0 |
| `coordinator_restarted_unexpectedly` | **none** (0 run ids) |
| `settled = false` | **none** (0 run ids, in both `summary.json` and progress) |
| progress status | 1 080 × `collected`, one line per run, no re-run; Σ wall = 9.94 h |

**No tooling defect.** The `before_intent_write` non-delivery is the pre-registered exception: those runs last about 3 s and have nothing to recover.

---

## Results (pre-registered order)

### Per-cell table (verbatim from `scripts/analyse_n1.py`; identical to `~/n1-analysis.txt`)
Column key:
- `dup`: undetected duplicates;
- `lost`: lost effects;
- `ambig_pt` and `ambig_CI95`: declared-ambiguity rate and its run-clustered 95 % interval;
- `SOUND` / `UNSOUND`: refuted executions;
- `fid`: foreign increments delivered;
- `nd_r`: non-delivery runs;
- `hook`: hook failures;
- `removable`: arm C only.

```
=== Per-Cell Table ===
arm                        q     rho     crash_point                        runs execs dup lost ambig_pt ambig_CI95       SOUND UNSOUND fid   nd_r hook removable 
------------------------------------------------------------------------------------------------------------------------------------------------------------------
NEGATIVE_ONLY_READBACK      0.00  0.0000 after_barrier_before_dispatch        15   150   0    0    0.000 [0.000,0.000]      150       0     0    0    0    --     
NEGATIVE_ONLY_READBACK      0.00  0.0000 after_intent_before_barrier          15   150   0    0    0.000 [0.000,0.000]      150       0     0    0    0    --     
NEGATIVE_ONLY_READBACK      0.00  0.0000 after_resolution_before_barrier      15   150   0    0    0.113 [0.067,0.160]        4       0     0    0    0    --     
NEGATIVE_ONLY_READBACK      0.00  0.0000 after_response_before_resolution     15   150   0    0    0.953 [0.920,0.980]        7       0     0    0    0    --     
NEGATIVE_ONLY_READBACK      0.00  0.0000 before_intent_write                  15   150   0    0    0.000 [0.000,0.000]        0       0     0    0    0    --     
NEGATIVE_ONLY_READBACK      0.00  0.0000 mid_dispatch                         15   150   0    0    0.967 [0.933,0.993]        5       0     0    0    0    --     
NEGATIVE_ONLY_READBACK      0.00  0.0333 after_barrier_before_dispatch        15   150   0    0    0.680 [0.600,0.753]       48       0   167    0    0    --     
NEGATIVE_ONLY_READBACK      0.00  0.0333 after_intent_before_barrier          15   150   0    0    0.567 [0.493,0.647]       65       0   120    0    0    --     
NEGATIVE_ONLY_READBACK      0.00  0.0333 after_resolution_before_barrier      15   150   0    0    0.180 [0.127,0.233]        4       0   185    0    0    --     
NEGATIVE_ONLY_READBACK      0.00  0.0333 after_response_before_resolution     15   150   0    0    0.980 [0.960,1.000]        3       0   217    0    0    --     
NEGATIVE_ONLY_READBACK      0.00  0.0333 before_intent_write                  15   150   0    0    0.000 [0.000,0.000]        0       0     5   11    0    --     
NEGATIVE_ONLY_READBACK      0.00  0.0333 mid_dispatch                         15   150   0    0    0.987 [0.967,1.000]        2       0   194    0    0    --     
NEGATIVE_ONLY_READBACK      0.10  0.0000 after_barrier_before_dispatch        15   150   0    0    0.000 [0.000,0.000]      150       0     0    0    0    --     
NEGATIVE_ONLY_READBACK      0.10  0.0000 after_intent_before_barrier          15   150   0    0    0.000 [0.000,0.000]      150       0     0    0    0    --     
NEGATIVE_ONLY_READBACK      0.10  0.0000 after_resolution_before_barrier      15   150   0    1    0.147 [0.100,0.200]        5       1     0    0    0    --     
NEGATIVE_ONLY_READBACK      0.10  0.0000 after_response_before_resolution     15   150   0   13    0.873 [0.827,0.920]        6      13     0    0    0    --     
NEGATIVE_ONLY_READBACK      0.10  0.0000 before_intent_write                  15   150   0    0    0.000 [0.000,0.000]        0       0     0    0    0    --     
NEGATIVE_ONLY_READBACK      0.10  0.0000 mid_dispatch                         15   150   0   13    0.873 [0.833,0.913]        6      13     0    0    0    --     
NEGATIVE_ONLY_READBACK      0.10  0.0333 after_barrier_before_dispatch        15   150   0    0    0.627 [0.567,0.693]       56       0   173    0    0    --     
NEGATIVE_ONLY_READBACK      0.10  0.0333 after_intent_before_barrier          15   150   0    0    0.540 [0.460,0.620]       69       0   148    0    0    --     
NEGATIVE_ONLY_READBACK      0.10  0.0333 after_resolution_before_barrier      15   150   0    2    0.127 [0.080,0.173]        2       2   171    0    0    --     
NEGATIVE_ONLY_READBACK      0.10  0.0333 after_response_before_resolution     15   150   0    3    0.967 [0.933,0.993]        2       3   210    0    0    --     
NEGATIVE_ONLY_READBACK      0.10  0.0333 before_intent_write                  15   150   0    0    0.000 [0.000,0.000]        0       0     9    7    0    --     
NEGATIVE_ONLY_READBACK      0.10  0.0333 mid_dispatch                         15   150   0    6    0.927 [0.893,0.960]        5       6   192    0    0    --     
NEGATIVE_ONLY_READBACK      0.50  0.0000 after_barrier_before_dispatch        15   150   0    0    0.000 [0.000,0.000]      150       0     0    0    0    --     
NEGATIVE_ONLY_READBACK      0.50  0.0000 after_intent_before_barrier          15   150   0    0    0.000 [0.000,0.000]      150       0     0    0    0    --     
NEGATIVE_ONLY_READBACK      0.50  0.0000 after_resolution_before_barrier      15   150   0    4    0.067 [0.033,0.107]        7       4     0    0    0    --     
NEGATIVE_ONLY_READBACK      0.50  0.0000 after_response_before_resolution     15   150   0   63    0.520 [0.453,0.580]        9      63     0    0    0    --     
NEGATIVE_ONLY_READBACK      0.50  0.0000 before_intent_write                  15   150   0    0    0.000 [0.000,0.000]        0       0     0    0    0    --     
NEGATIVE_ONLY_READBACK      0.50  0.0000 mid_dispatch                         15   150   0   66    0.513 [0.433,0.593]        7      66     0    0    0    --     
NEGATIVE_ONLY_READBACK      0.50  0.0333 after_barrier_before_dispatch        15   150   0    0    0.493 [0.420,0.587]       76       0   161    0    0    --     
NEGATIVE_ONLY_READBACK      0.50  0.0333 after_intent_before_barrier          15   150   0    0    0.400 [0.333,0.460]       90       0   133    0    0    --     
NEGATIVE_ONLY_READBACK      0.50  0.0333 after_resolution_before_barrier      15   150   0    2    0.153 [0.093,0.213]        2       2   181    0    0    --     
NEGATIVE_ONLY_READBACK      0.50  0.0333 after_response_before_resolution     15   150   0   23    0.827 [0.773,0.880]        3      23   222    0    0    --     
NEGATIVE_ONLY_READBACK      0.50  0.0333 before_intent_write                  15   150   0    0    0.000 [0.000,0.000]        0       0     2   13    0    --     
NEGATIVE_ONLY_READBACK      0.50  0.0333 mid_dispatch                         15   150   0   27    0.800 [0.747,0.847]        3      27   196    0    0    --     
NO_READBACK                 0.00  0.0000 after_barrier_before_dispatch        15   150   0    0    1.000 [1.000,1.000]        0       0     0    0    0 1.000     
NO_READBACK                 0.00  0.0000 after_intent_before_barrier          15   150   0    0    1.000 [1.000,1.000]        0       0     0    0    0 1.000     
NO_READBACK                 0.00  0.0000 after_resolution_before_barrier      15   150   0    0    0.140 [0.093,0.187]        0       0     0    0    0 0.027     
NO_READBACK                 0.00  0.0000 after_response_before_resolution     15   150   0    0    1.000 [1.000,1.000]        0       0     0    0    0 0.047     
NO_READBACK                 0.00  0.0000 before_intent_write                  15   150   0    0    0.000 [0.000,0.000]        0       0     0    0    0 0.000     
NO_READBACK                 0.00  0.0000 mid_dispatch                         15   150   0    0    1.000 [1.000,1.000]        0       0     0    0    0 0.033     
NO_READBACK                 0.00  0.0333 after_barrier_before_dispatch        15   150   0    0    1.000 [1.000,1.000]        0       0   170    0    0 1.000     
NO_READBACK                 0.00  0.0333 after_intent_before_barrier          15   150   0    0    1.000 [1.000,1.000]        0       0   120    0    0 1.000     
NO_READBACK                 0.00  0.0333 after_resolution_before_barrier      15   150   0    0    0.207 [0.153,0.260]        0       0   181    0    0 0.047     
NO_READBACK                 0.00  0.0333 after_response_before_resolution     15   150   0    0    1.000 [1.000,1.000]        0       0   217    0    0 0.053     
NO_READBACK                 0.00  0.0333 before_intent_write                  15   150   0    0    0.000 [0.000,0.000]        0       0     5   11    0 0.000     
NO_READBACK                 0.00  0.0333 mid_dispatch                         15   150   0    0    1.000 [1.000,1.000]        0       0   193    0    0 0.033     
NO_READBACK                 0.10  0.0000 after_barrier_before_dispatch        15   150   0    0    1.000 [1.000,1.000]        0       0     0    0    0 1.000     
NO_READBACK                 0.10  0.0000 after_intent_before_barrier          15   150   0    0    1.000 [1.000,1.000]        0       0     0    0    0 1.000     
NO_READBACK                 0.10  0.0000 after_resolution_before_barrier      15   150   0    0    0.187 [0.133,0.240]        0       0     0    0    0 0.033     
NO_READBACK                 0.10  0.0000 after_response_before_resolution     15   150   0    0    1.000 [1.000,1.000]        0       0     0    0    0 0.040     
NO_READBACK                 0.10  0.0000 before_intent_write                  15   150   0    0    0.000 [0.000,0.000]        0       0     0    0    0 0.000     
NO_READBACK                 0.10  0.0000 mid_dispatch                         15   150   0    0    1.000 [1.000,1.000]        0       0     0    0    0 0.040     
NO_READBACK                 0.10  0.0333 after_barrier_before_dispatch        15   150   0    0    1.000 [1.000,1.000]        0       0   173    0    0 1.000     
NO_READBACK                 0.10  0.0333 after_intent_before_barrier          15   150   0    0    1.000 [1.000,1.000]        0       0   148    0    0 1.000     
NO_READBACK                 0.10  0.0333 after_resolution_before_barrier      15   150   0    0    0.153 [0.100,0.213]        0       0   174    0    0 0.027     
NO_READBACK                 0.10  0.0333 after_response_before_resolution     15   150   0    0    1.000 [1.000,1.000]        0       0   207    0    0 0.067     
NO_READBACK                 0.10  0.0333 before_intent_write                  15   150   0    0    0.000 [0.000,0.000]        0       0     9    7    0 0.000     
NO_READBACK                 0.10  0.0333 mid_dispatch                         15   150   0    0    1.000 [1.000,1.000]        0       0   180    0    0 0.073     
NO_READBACK                 0.50  0.0000 after_barrier_before_dispatch        15   150   0    0    1.000 [1.000,1.000]        0       0     0    0    0 1.000     
NO_READBACK                 0.50  0.0000 after_intent_before_barrier          15   150   0    0    1.000 [1.000,1.000]        0       0     0    0    0 1.000     
NO_READBACK                 0.50  0.0000 after_resolution_before_barrier      15   150   0    0    0.140 [0.107,0.173]        0       0     0    0    0 0.047     
NO_READBACK                 0.50  0.0000 after_response_before_resolution     15   150   0    0    1.000 [1.000,1.000]        0       0     0    0    0 0.060     
NO_READBACK                 0.50  0.0000 before_intent_write                  15   150   0    0    0.000 [0.000,0.000]        0       0     0    0    0 0.000     
NO_READBACK                 0.50  0.0000 mid_dispatch                         15   150   0    0    1.000 [1.000,1.000]        0       0     0    0    0 0.047     
NO_READBACK                 0.50  0.0333 after_barrier_before_dispatch        15   150   0    0    1.000 [1.000,1.000]        0       0   164    0    0 1.000     
NO_READBACK                 0.50  0.0333 after_intent_before_barrier          15   150   0    0    1.000 [1.000,1.000]        0       0   132    0    0 1.000     
NO_READBACK                 0.50  0.0333 after_resolution_before_barrier      15   150   0    0    0.180 [0.127,0.233]        0       0   182    0    0 0.047     
NO_READBACK                 0.50  0.0333 after_response_before_resolution     15   150   0    0    1.000 [1.000,1.000]        0       0   219    0    0 0.040     
NO_READBACK                 0.50  0.0333 before_intent_write                  15   150   0    0    0.000 [0.000,0.000]        0       0     2   13    0 0.000     
NO_READBACK                 0.50  0.0333 mid_dispatch                         15   150   0    0    1.000 [1.000,1.000]        0       0   198    0    0 0.047
```

### Verdicts, exactly as computed
**H1 (soundness at q = 0, both ρ): NOT REFUTED.**
- Over 12 cells (180 runs, 1 800 executions): unsound_refutations 0, undetected_duplicates 0, lost_effects 0. min_runs_per_cell 15.
- Pre-registered secondary: the one-sided 95 % upper bound on the per-execution silent-error rate is 3/1 800 ≈ 0.0017. That is the rule of three over executions, which are not the unit.

**H2 (benefit, q = 0, ρ = 0): NOT REFUTED.**
- clause_a_violated False; clause_b_violated False.
- removed_share **0.351 [0.338, 0.364]**. oracle_removable_fraction 0.351, with run-clustered interval [0.343, 0.360].
- Reported, not deciding: the CI overlaps the N1.1 prediction [0.339, 0.383] (True); the prediction's point was 0.361.
- Reported, not deciding, against the pre-registered per-crash-point predictions (arm C removable = arm N SOUND, out of 150):

| crash point | predicted | observed |
|---|---|---|
| before_intent_write | 0 | 0 |
| after_intent_before_barrier | 1.0 | 1.0 (150) |
| after_barrier_before_dispatch | 1.0 | 1.0 (150) |
| mid_dispatch | ≈ 0.067 | 0.033 (5) |
| after_response_before_resolution | **0** | **0.047 (7)** |
| after_resolution_before_barrier | ≈ 0.10 | 0.027 (4) |

  The prediction of 0 at `after_response_before_resolution` did not hold: 7 of 150 arm-C executions there were removable (ambiguous with 0 applied rows), and arm N refuted exactly those 7 soundly. The pre-registration makes per-crash-point fractions predictions, not refutation conditions. The three small points are lower than predicted and the pooled share is still within the predicted interval.

**H2′ (ρ = 1/30, q = 0): NOT REFUTED.**
- W_EFFECTIVE_MIN_SECONDS = 18.0; factor e^(−ρ·18) = 0.5488.
- removed_share(ρ) **0.136 [0.113, 0.158]**.
- Clause (a): the CI lower bound 0.113 does not exceed bound(a) **0.200** (= removable_C CI upper 0.364 × 0.5488). Not violated.
- Clause (b): removed_share(ρ) − removed_share(0) = −0.216 [−0.242, −0.189]. The CI lower bound is not > 0, so not violated.
- Reported, not deciding: the pre-registered point prediction was ≈ 0.13. The analysis's per-execution W version (mean of e^(−ρW) per crash point × removable_C) gives 0.145.

**H3 (boundary, q > 0, ρ = 0, arm N): NOT REFUTED.**
- count(q = 0.5) = **133** > count(q = 0.1) = **27** ≥ 0.
- By crash point:
  - q = 0.1: mid_dispatch 13, after_response_before_resolution 13, after_resolution_before_barrier 1;
  - q = 0.5: 66, 63, 4.
- The three earlier crash points have **0**, as predicted.
- Reported, not deciding: the magnitudes predicted at the two applied points were "roughly 15 per cell at q = 0.1 and 75 at q = 0.5"; observed 13/13 and 66/63.

### EXPLORATORY (not pre-registered, not verdicts)
- **E1.** At q = 0, ρ = 0, arm N's SOUND refutations equal arm C's removable count exactly at every crash point (0, 150, 150, 5, 7, 4). The seeds are paired, so this is a per-pair observation, not an independent replication.
- **E2.** At q = 0, ρ = 1/30, arm N refuted 65 and 48 of 150 at the two pre-dispatch points, against 150 removable each.
- **E3.** At ρ = 1/30, UNSOUND refutations still occur at q > 0: 11 at q = 0.1 and 52 at q = 0.5, over the same three crash points. That is fewer than at ρ = 0 (27 and 133), consistent with foreign writes turning refutations into retained ambiguity. H3 is evaluated only at ρ = 0.
- **E4.** Arm C has 0 undetected duplicates and 0 lost effects in all 36 of its cells.

---

## Claims ledger
"Cell" means the analysis cells (arm, q, ρ, crash point); "run" is the unit.

| claim the paper may make | evidence cell(s) | limit that must be stated next to it |
|---|---|---|
| With a fresh, monotone, per-resource aggregate, NEGATIVE_ONLY_READBACK produced **0 unsound refutations, 0 undetected duplicates and 0 lost effects** in 180 runs (1 800 executions), with and without a Poisson foreign writer at ρ = 1/30 s⁻¹. | H1: arm N, q = 0, ρ ∈ {0, 1/30}, all six crash points | Mock endpoint only; S0, S1 and S5 hold by construction. Upper bound ≈ 0.0017 per execution (rule of three, executions, not the unit). Crash probability 1.0, 2 workers, 10 executions per run. One host. |
| At q = 0, ρ = 0 the class removed **0.351 [0.338, 0.364]** of declared ambiguity, equal to the oracle's removable fraction (0.351). | H2: arm C vs arm N, q = 0, ρ = 0, stratified over six crash points | Almost all of it comes from the two pre-dispatch crash points (150/150 each). The other points contribute ≤ 7/150. Equal-weight pooling over crash points under crash probability 1.0 is a design quantity, not a production rate. |
| At the two pre-dispatch crash points, no arm-N execution stayed ambiguous at q = 0, ρ = 0 (0 of 300), against 300 of 300 in arm C. | H2(a) cells: after_intent_before_barrier and after_barrier_before_dispatch, q = 0, ρ = 0 | Same mock and shape. A refutation there means "no effect" only because the mock aggregate is fresh and covering. |
| A Poisson foreign writer at ρ = 1/30 s⁻¹ reduced the removed share to **0.136 [0.113, 0.158]**, below the pre-registered bound 0.200 and **0.216 [0.189, 0.242] below** ρ = 0, with no loss of soundness. | H2′: q = 0, ρ = 1/30, both arms; H1 for soundness | One ρ level. Poisson writes delivered in 1 s ticks on a per-resource aggregate. The window W ≥ 20 s is set by T_client + Buffer, so the size of the effect is specific to this configuration. |
| Stale a1 reads break soundness exactly as the boundary predicts: UNSOUND refutations **27 at q = 0.1 and 133 at q = 0.5** (ρ = 0), only at crash points where the effect could have been applied. | H3: arm N, q ∈ {0.1, 0.5}, ρ = 0; the step-5 classification | The staleness model is injected: a read subtracts the most recent increment. An UNSOUND refutation is a `FAILED_CONFIRMED` execution whose effect was applied. **In this harness it is a lost effect / would-be duplicate on retry, not a realised duplicate** (pre-registered deviation 4). Freshness of a1 (S5) is therefore a requirement of the class. |
| The collection's tooling delivered what the design asked: 0 delivery disagreements, 0 hook failures, non-delivery only where expected, no unexpected coordinator restarts, all runs settled. | Step-6 table, all 72 cells | It shows the knobs fired as specified. It says nothing about real-world staleness or writers. |

**Claims the data does NOT support:**
- **Real endpoints.** Only the mock `ledger_postings_agg` was exercised. Whether any production API exposes a monotone, fresh, covering aggregate (S0/S1/S5), or what its read latency and batch-posting delay (S4) are, is untested.
- **Liveness with foreign writers.** It is argued, not model-checked: phase 57's TLC liveness config has no foreign writers. "All 1 080 runs settled" is a run outcome under this shape, not a liveness proof.
- **Realised duplicates.** AEP-full is `NEXT_EXECUTION`; nothing retries a refuted execution. An unsound refutation was observed as a lost effect, and no duplicate was ever realised. Claims about duplicate *rates* in a retrying application are not supported.
- **Endpoint-wide aggregates** (`aggregate_scope: global`), bursty or adversarial writers, non-monotone aggregates, and ρ other than 1/30. None of these is in the design.
- **Production-rate benefit.** 0.351 is the share under crash probability 1.0 pooled equally over six crash points, not an expected reduction in deployment.
- **Redis or storage faults.** N1 injects process crashes only; dm-flakey is unavailable on this host and was not used.
- **Anything about the a1 read's latency cost**, which was not measured.
- **Cross-host or cross-session generality.** This is one collection on one host, not a replication.

---

## Environment
| item | value | source |
|---|---|---|
| machine | A300704 | `hostname`; ARCHIVE-METADATA `host` |
| OS | Ubuntu 26.04.1 LTS on WSL2 | `/etc/os-release` |
| WSL kernel | 6.18.58.1-microsoft-standard-WSL2 | `uname -r`; every run's `environment.platform_release` |
| Docker | client 29.10.2 / server 29.10.2 (native Docker Engine) | `docker version`; every run's `environment.docker` |
| Python | 3.13.0 (`uv run --frozen`) | collection log header |
| harness version | commit `29c331b`, `dirty: false`, identical in all 1 080 runs | `environment.harness_version` |
| redis_storage_backing | Docker named volume `aep-phase2_redis-data` (`/var/lib/docker/volumes/aep-phase2_redis-data/_data`), container `aep-phase2-redis72`, read-write | every run's `environment.redis_storage_backing` |
| Redis container | started 2026-12-15T15:18:59Z, restart_count 0, the same in all 1 080 runs | `environment.redis_container_state` |
| results filesystem | ext4 image `/dev/sdd` at `/` (`is_drvfs: false`) | `environment.results_root_filesystem` |
| AEP_HARNESS_SUSPEND_DISABLED | `1`; every run records `suspend_disabled_declared: true`; the log header says `suspend disabled True` | phase-60 prompt; run configs; log |
| power settings (2026-12-15) | AC power; standby, hibernation and lid-close sleep disabled | **as stated by the author** in `prompts/phase-60-n1-collect-2026-12-15.md`; not verifiable from inside WSL and not re-checked here |
| collection | 1 080 runs, 10 800 executions, 9.94 h (log; Σ run wall = 9.94 h) | `~/n1-collect.log~`, `matrix-progress.jsonl` |
| this phase | 12 CPUs, 19 GiB RAM; full suite on the working tree: 4 failed, 2 916 passed, 37 skipped. The same 4 fail identically on a `git archive HEAD` copy (3 × `temporalio` missing, 1 × `test_the_corpus_is_not_empty`) | pytest |

---

## Not done and why
- **No commits** (standing rule). The proposed grouping is below.
- **`.gitignore` was not edited.** It is outside the bounds, and the N1 root is wholly ignored. The re-include lines the data commit needs are proposed below, mirroring `abd-immediate-2026-09-24`.
- **The archive part is not deposited and has one copy.** It is at `/home/demo_account/aep-raw-archive-n1/` only. Whether it becomes a new Zenodo version or a separate record is the author's decision (docs/29 §1a).
- **`check_prereg_order.py` cannot pass for N1 yet.** Nothing under the root is tracked, so the gate does not list it. Run today, it exits 1 on the two pre-existing history-rewrite failures only (phase-9 and ws6 predictions, unchanged since phase 59).

## Proposed commit grouping (for the author; not executed)
1. **Prompt:** `git add prompts/phase-61-n1-results-2026-12-16.md`, then commit "Phase 61 (N1.4b-3): prompt for freezing and reporting the N1 results".
2. **Data.** Append to `.gitignore`:
   ```
   # Phase 61: N1 NEGATIVE_ONLY_READBACK. Raw runs are in the N1 archive part (docs/29 §1a);
   # only the plan, the progress log, the analysis and the freeze files are tracked.
   !experiments/results/n1-negative-only-2026-12-15/
   experiments/results/n1-negative-only-2026-12-15/*
   !experiments/results/n1-negative-only-2026-12-15/matrix-plan.json
   !experiments/results/n1-negative-only-2026-12-15/matrix-plan.txt
   !experiments/results/n1-negative-only-2026-12-15/matrix-progress.jsonl
   !experiments/results/n1-negative-only-2026-12-15/MANIFEST.md
   !experiments/results/n1-negative-only-2026-12-15/MANIFEST.csv
   !experiments/results/n1-negative-only-2026-12-15/SHA256SUMS
   !experiments/results/n1-negative-only-2026-12-15/analysis/
   experiments/results/n1-negative-only-2026-12-15/analysis/*
   !experiments/results/n1-negative-only-2026-12-15/analysis/n1-analysis.json
   ```
   Then `git add .gitignore experiments/results/n1-negative-only-2026-12-15/{matrix-plan.json,matrix-plan.txt,matrix-progress.jsonl,analysis/n1-analysis.json}` and commit "Phase 61 (N1.4b-3): N1 data (plan, progress, pre-registered analysis)".
   Then run:
   ```
   uv run --frozen python scripts/check_prereg_order.py
   ```
   Expect a row `experiments/results/n1-negative-only-2026-12-15` with prediction `bb44175` before the data commit, by date and by ancestry, marked `ok`. The exit status stays 1 only for the two known history-rewrite failures; any N1 failure is a STOP.
3. **Freeze files and manifest:**
   - `git add experiments/results/n1-negative-only-2026-12-15/{MANIFEST.md,MANIFEST.csv,SHA256SUMS}`;
   - `scripts/freeze_results.py scripts/build_raw_archive.py tests/test_freeze_results_n1.py tests/test_build_raw_archive_n1.py`;
   - `docs/29-archive-deposit.md`;
   - `reports/raw/phase61-n1-run-data-sha256-as-collected.txt.gz reports/raw/phase61-n1-shm-sha256-as-collected.txt reports/raw/phase61-n1-freeze-and-archive.txt`.
   
   Commit "Phase 61 (N1.4b-3): freeze N1 (72-cell manifest), fourth raw-archive part, as-collected digests".
4. **Report:** `git add reports/phase-report-61-n1-results-2026-12-16.md reports/raw/phase61-n1-agrees-false-and-tooling-checks.txt reports/raw/phase61_n1_classify.py`, then commit "Phase 61 (N1.4b-3): N1 results report".

## Findings outside scope
1. **F1, `experiments/analyze.py:247`.** `mode=ro` does not stop SQLite from writing the `-shm` of a WAL database. Every `load_run` user (freeze, `analyze.py`) mutates raw run directories on first read.
   - `immutable=1` is **not** a safe fix: it makes SQLite ignore the WAL, where these ledgers keep their rows.
   - Safe options: read from a temporary copy of the ledger triple, or freeze only from an archive extraction.
   - This affects every earlier root that was analysed in place. B15 and docs/25 should record it.
2. **The plan header in the collection log says `repetitions/cell 30 (3 runs x 10 executions)`.** The regimes and the 1 080-run total are 15 × 10. The header line is misleading for N1 (`experiments/run_matrix.py`).
3. **`docker_kill_latency` in every run's environment block is stale but flagged comparable.** The cache dates from 2026-09-02 on server 29.4.3, yet it is marked `comparable_to_collected_runs: true`, while this collection ran on server 29.10.2 on a different host. N1 decides nothing from kill latency, but the flag is wrong.
4. **`build_raw_archive._REPO` still hard-codes the old host path** `/mnt/d/personal/AEP/Research-paper-AEP`, so `--part3` cannot run on A300704. The new N1 part derives its path from the script location instead.
5. **The full suite has 4 pre-existing failures**, identical at HEAD: 3 × `tests/test_b5_collect_contract.py` (no `temporalio`) and `tests/test_scripted_plan_is_frozen.py::test_the_corpus_is_not_empty`.
6. **`check_prereg_order.py` exits 1** on the two known history-rewrite failures (phase-9 and ws6 predictions), unchanged since phase 59.

## How the work was produced
**Main thread** (orchestrator): every command in this report, including the reproduction, freeze, archive build and verification, the classification, the tooling checks, the full suite, and the F1 diagnosis.

**Subagent** (`implementer`): the two tooling options and their tests.
- **Attempt 1 was rejected** (Completeness 8, Honesty 8). The exclusion list missed five `.scratch/phase58/` run locations, and the report claimed a test count that did not match the record.
- **Attempt 2 was approved, marginally on Clarity:** one N1 `MANIFEST.md` sentence is now redundant.
- The 22 new tests pass when run by the orchestrator.

Build log: `.scratch/phase61/build-log.md` (git-ignored; `docs/` is outside this phase's bounds).

## Raw outputs
In the sections above, plus:
- `reports/raw/phase61-n1-freeze-and-archive.txt`: the freeze, verify and archive-build output;
- `reports/raw/phase61-n1-agrees-false-and-tooling-checks.txt`: the full classification and the tooling checks.

`git status --short` at the end of this phase is below.
```
 M docs/29-archive-deposit.md
 M scripts/build_raw_archive.py
 M scripts/freeze_results.py
?? prompts/phase-61-n1-results-2026-12-16.md
?? reports/phase-report-61-n1-results-2026-12-16.md
?? reports/raw/phase61-n1-agrees-false-and-tooling-checks.txt
?? reports/raw/phase61-n1-freeze-and-archive.txt
?? reports/raw/phase61-n1-run-data-sha256-as-collected.txt.gz
?? reports/raw/phase61-n1-shm-sha256-as-collected.txt
?? reports/raw/phase61_n1_classify.py
?? tests/test_build_raw_archive_n1.py
?? tests/test_freeze_results_n1.py
```
