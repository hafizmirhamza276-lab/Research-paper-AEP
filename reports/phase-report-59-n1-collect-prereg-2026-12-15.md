# Phase 59: N1.4b-1, register the N1 results root with the pre-registration order gate (no collection)

Prompt: `prompts/phase-59-n1-collect-prereg-2026-12-15.md` (saved verbatim, uncommitted).
Branch `phase-59-n1-collect`, HEAD `bb44175`. Nothing committed; no git command that writes was run against this repository.

## Asked
Add one `EXPECTED` entry in `scripts/check_prereg_order.py` for `experiments/results/n1-negative-only-2026-12-15`, pointing at `reports/phase-report-58-n1-prediction-2026-12-15.md`. Add a test that fails without it. Show the gate passing on the real tree and failing in a throwaway repo when data comes before the prediction. Collect nothing.

## Done
1. **Phase number.** 59 is the next unused number: `prompts/` and `reports/` stop at 58, and the branch is `phase-59-n1-collect`. The prompt is saved verbatim to `prompts/phase-59-n1-collect-prereg-2026-12-15.md`.
2. **EXPECTED entry** added after the last existing entry. It uses the same form as the other entries, with a short comment like the phase 54 one:
   ```python
   "experiments/results/n1-negative-only-2026-12-15": Cell(
       "reports/phase-report-58-n1-prediction-2026-12-15.md", None,
       note="N1 NEGATIVE_ONLY_READBACK collection, 1 080 runs, ..."),
   ```
   The prompt slot is `None`, as in most prediction-only entries (b2-*, ws5-*, phase40-*). See "Not done" for why.
   No existing entry, exemption, `EDITED` ruling or line of logic was changed.
3. **Test** `test_n1_root_is_registered_against_the_phase58_prediction` in `tests/test_prereg_order.py`. It asserts that:
   - the root is in `EXPECTED`;
   - its prediction is exactly the phase 58 file;
   - it is not `predates_rule`;
   - the file is in `prediction_paths()`, so `check_blobs` pins it.

   I showed both failing branches by running the test against a scratch copy of the script (in the session scratchpad, deleted afterwards). In one copy the entry was removed; in the other it pointed at a different file. The real script was never edited to stage the failure. Both branches fail, and the restored real tree passes (raw output below). The full file passes: 13 passed.
4. **Real tree:** the order verdict is clean (`cells: 36 ok: 31 exempt: 5 failing: 0`). The two known history-rewrite failures are unchanged. The script still exits 1 because of a **new third failure**, `phase-report-58-...: pre-registered but has no recorded blob`. See "Not done".
   The new root does not appear in the table. That is expected: `discover()` lists only roots with tracked data, so the entry stays inert until data is committed, as the phase 54 comment describes.
5. **Failing branch for this root**, in a throwaway `git init` repo under the session scratchpad (deleted afterwards). I ran the real CLI with `--repo`, so the real `EXPECTED` entry was used.
   - Data committed before the prediction: N1 verdict **FAIL**, with both the `AFTER first data` and `not an ancestor` messages.
   - Control, with the prediction committed first: N1 verdict **ok**.
6. `experiments/results/n1-negative-only-2026-12-15` does not exist. `git status --short` shows only the three in-scope files, plus this report once it is written.

## Not done and why
- **`reports/prereg-blobs.json` was not updated, so the real-tree check now has three failures, not two.** Adding a prediction to `EXPECTED` makes `check_blobs` require a recorded blob for it. That file is outside this phase's bounds. Running `--update-blobs` would also be harmful here: it rewrites every entry from the current history. That would overwrite the recorded `first` blobs for the phase-9 and ws6-corrected predictions and hide the two history-rewrite findings. The author should add this one entry **by hand**:
  ```json
  "reports/phase-report-58-n1-prediction-2026-12-15.md": {
    "current": "36806c9fa4976c732e7ef2f094c57b9cde91d47e",
    "first": "36806c9fa4976c732e7ef2f094c57b9cde91d47e"
  },
  ```
  Here `first` is the blob at `bb44175`, the file's first commit. `current` is the same, and it also equals the HEAD and working-tree blob, so the file has not been edited since it was pre-registered. This must be in place before the first N1 data commit, or that commit will land with this check red.
- **Prompt slot left `None`.** The prompt that will issue the collection (N1.4b-2) does not exist yet. The phase 58 prompt is the experiment *build* prompt, not the collection prompt. If the author wants rule 4 order-checked for this cell, the collection prompt should go in the slot once it is committed, before the data.
- The prompt's step 4 expects the new root to be "recognised". The script only lists roots that have data, so before collection the only visible evidence is the unit test and the inert entry. I did not change that behaviour.

## Findings outside scope
1. **Known pre-existing failures, not touched.**
   - `reports/phase-report-9-prediction-2026-08-21.md`: first-commit blob `85fdaa29` != recorded `1196e8fc`.
   - `reports/phase-report-ws6-prediction-corrected-2026-09-08.md`: `7e86730a` != `4bd837d0`.

   Both say "the history was rewritten under it". They were present before my change: the baseline run had exactly these two failures.
2. **Every non-exempt cell shows the prediction and the data in the same commit (`5d9d24d`, 2026-11-24).** On this branch's history, "prediction before data" holds only in the trivial same-commit sense: `date > data_date` is false and a commit is its own ancestor. This looks like the same history consolidation behind finding 1. In that situation the order audit cannot tell sound ordering from violated ordering for those cells. It deserves its own phase, possibly a same-commit warning in the audit.
3. **`--update-blobs` is all-or-nothing.** There is no way to record one new prediction without rewriting every existing record. Here, a single new pre-registration forces a choice between leaving the gate red and erasing two standing findings. A per-path `--add-blob PATH` option would remove the trap.
4. `write_blobs` always writes to the module-level `BLOBS` (the real repository's file), even when `--repo` points elsewhere. `check_blobs`, in contrast, reads `repo/reports/prereg-blobs.json`. So `--repo X --update-blobs` would overwrite *this* repository's record with X's blobs. I avoided it in step 5 for that reason.

## Raw outputs

### Baseline, before the change (failures only)
```
exit=1
FAILURES
  - reports/phase-report-9-prediction-2026-08-21.md: first-commit blob 85fdaa29 != recorded 1196e8fc -- the history was rewritten under it
  - reports/phase-report-ws6-prediction-corrected-2026-09-08.md: first-commit blob 7e86730a != recorded 4bd837d0 -- the history was rewritten under it
pre-registrations byte-identical to their first commit: NO
cells: 36   ok: 31   exempt: 5   failing: 0
```

### Step 3: test failing without the entry, wrong file, then restored
```
=== variant: removed
>       assert cell is not None, f"{N1_ROOT} is missing from EXPECTED"
E       AssertionError: experiments/results/n1-negative-only-2026-12-15 is missing from EXPECTED
E       assert None is not None
tests/test_prereg_order.py:309: AssertionError
=== variant: wrongfile
        assert cell is not None, f"{N1_ROOT} is missing from EXPECTED"
>       assert cell.prediction == N1_PRED, (
E       AssertionError: experiments/results/n1-negative-only-2026-12-15 points at 'reports/phase-report-57-n1-tla-2026-12-14.md', not 'reports/phase-report-58-n1-prediction-2026-12-15.md'
E       assert 'reports/phas...2026-12-14.md' == 'reports/phas...2026-12-15.md'
=== restored (real tree)
1 passed, 12 deselected in 0.02s
```
Full file: `13 passed in 0.24s`.

### Step 4: `uv run --frozen python scripts/check_prereg_order.py`
```
====================================================================================================
RULE 5 / RULE 4 ORDER AUDIT
====================================================================================================
COVERS  : the ORDER of commits -- prediction before prompt before first data --
          by date and by ancestry, for every tracked collection root.
DOES NOT: (1) read the prediction's CONTENT, so a file committed early and
          rewritten later still passes here; git history shows the edit but this
          check does not inspect it.
          (2) know when data was COLLECTED, only when it was COMMITTED. A cell
          collected before its prediction and committed after would pass.
          (3) cover untracked collections -- the /root/aep* trees in docs/36 §4.
          Their ordering rests on the phase reports alone.

collection root                                      pred      pred date   data      data date   verdict
----------------------------------------------------------------------------------------------------
experiments/results/abd-immediate-2026-09-24         5d9d24d   2026-11-24  5d9d24d   2026-11-24  ok
experiments/results/b2-2026-08-21                    5d9d24d   2026-11-24  5d9d24d   2026-11-24  ok
experiments/results/b2-paired-s1-2026-08-28          5d9d24d   2026-11-24  5d9d24d   2026-11-24  ok
experiments/results/b2-paired-v2-s1-2026-08-28       5d9d24d   2026-11-24  5d9d24d   2026-11-24  ok
experiments/results/b2-paired-v2-s2-2026-08-28       5d9d24d   2026-11-24  5d9d24d   2026-11-24  ok
experiments/results/b2-paired-v2-s2-aborted-2026-08-28 5d9d24d   2026-11-24  5d9d24d   2026-11-24  ok
experiments/results/b2-paired-v2-s3-2026-08-28       5d9d24d   2026-11-24  5d9d24d   2026-11-24  ok
experiments/results/b2-paired-v2-s4-2026-08-28       5d9d24d   2026-11-24  5d9d24d   2026-11-24  ok
experiments/results/b2-s1-2026-08-21                 5d9d24d   2026-11-24  5d9d24d   2026-11-24  ok
experiments/results/b2-s2-2026-08-21                 5d9d24d   2026-11-24  5d9d24d   2026-11-24  ok
experiments/results/b2-s3-2026-08-21                 5d9d24d   2026-11-24  5d9d24d   2026-11-24  ok
experiments/results/fsync-always                     n/a       n/a         831c796   2026-08-10  EXEMPT
experiments/results/fsync-always-2026-09-14          5d9d24d   2026-11-24  5d9d24d   2026-11-24  ok
experiments/results/matrix                           n/a       n/a         831c796   2026-08-10  EXEMPT
experiments/results/phase10-replication-drvfs-2026-09-02 5d9d24d   2026-11-24  5d9d24d   2026-11-24  ok
experiments/results/phase10-replication-drvfs-arbb30-2026-09-02 5d9d24d   2026-11-24  5d9d24d   2026-11-24  ok
experiments/results/phase10-replication-ext4-2026-09-02 5d9d24d   2026-11-24  5d9d24d   2026-11-24  ok
experiments/results/phase10-replication-ext4-arbb30-2026-09-02 5d9d24d   2026-11-24  5d9d24d   2026-11-24  ok
experiments/results/phase13-armA-s1-2026-09-03       5d9d24d   2026-11-24  5d9d24d   2026-11-24  ok
experiments/results/phase13-armA-s2-2026-09-03       5d9d24d   2026-11-24  5d9d24d   2026-11-24  ok
experiments/results/phase13-armA-s3-2026-09-03       5d9d24d   2026-11-24  5d9d24d   2026-11-24  ok
experiments/results/phase13-inflight-s1-2026-09-04   5d9d24d   2026-11-24  5d9d24d   2026-11-24  ok
experiments/results/phase13-inflight-s2-2026-09-04   5d9d24d   2026-11-24  5d9d24d   2026-11-24  ok
experiments/results/stage3-replication-2026-08-13    n/a       n/a         5d9d24d   2026-11-24  EXEMPT
experiments/results/ws5-2026-09-10/t1-incomplete     5d9d24d   2026-11-24  5d9d24d   2026-11-24  ok
experiments/results/ws5-2026-09-10/t1-p0-everysec    5d9d24d   2026-11-24  5d9d24d   2026-11-24  ok
experiments/results/ws5-2026-09-10/t2-keying         5d9d24d   2026-11-24  5d9d24d   2026-11-24  ok
experiments/results/ws5-2026-09-10/t2-p30            5d9d24d   2026-11-24  5d9d24d   2026-11-24  ok
reports/raw/INCIDENT-fsync-always-destroyed-2026-09-14 n/a       n/a         5d9d24d   2026-11-24  EXEMPT
reports/raw/phase40-deployment-2026-09-18            n/a       n/a         5d9d24d   2026-11-24  EXEMPT
reports/raw/phase40-stage-10-interactive-2026-09-21  5d9d24d   2026-11-24  5d9d24d   2026-11-24  ok
reports/raw/phase40-stage-100-2026-09-22             5d9d24d   2026-11-24  5d9d24d   2026-11-24  ok
reports/raw/phase40-stage-30-2026-09-21              5d9d24d   2026-11-24  5d9d24d   2026-11-24  ok
reports/raw/ws4-writeloss-s1-2026-09-07              5d9d24d   2026-11-24  5d9d24d   2026-11-24  ok
reports/raw/ws6-b5-s1-2026-09-08                     5d9d24d   2026-11-24  5d9d24d   2026-11-24  ok
reports/raw/ws6-b5-s1-2026-09-08-attempt3            5d9d24d   2026-11-24  5d9d24d   2026-11-24  ok

pre-registrations byte-identical to their first commit: NO

cells: 36   ok: 31   exempt: 5   failing: 0

FAILURES
  - reports/phase-report-58-n1-prediction-2026-12-15.md: pre-registered but has no recorded blob -- a new prediction was added without recording it, so a later edit to it would be invisible
  - reports/phase-report-9-prediction-2026-08-21.md: first-commit blob 85fdaa29 != recorded 1196e8fc -- the history was rewritten under it
  - reports/phase-report-ws6-prediction-corrected-2026-09-08.md: first-commit blob 7e86730a != recorded 4bd837d0 -- the history was rewritten under it
exit=1
```

### Step 5: throwaway repository, real CLI with `--repo`
The "no recorded blob" lines are expected in a throwaway repo, because none of the other predictions exist there. The verdict that matters is the N1 row.
```
##### VIOLATION: data committed BEFORE the prediction
6a75791 2026-12-15T10:00:00-05:00 reports/phase-report-58-n1-prediction-2026-12-15.md
e504278 2026-12-15T09:00:00-05:00 experiments/results/n1-negative-only-2026-12-15/MANIFEST.md
collection root                                      pred      pred date   data      data date   verdict
----------------------------------------------------------------------------------------------------
experiments/results/n1-negative-only-2026-12-15      6a75791   2026-12-15  e504278   2026-12-15  FAIL

cells: 1   ok: 0   exempt: 0   failing: 1

FAILURES
  - experiments/results/n1-negative-only-2026-12-15: prediction committed 2026-12-15 AFTER first data 2026-12-15
  - experiments/results/n1-negative-only-2026-12-15: prediction 6a75791 is not an ancestor of the first data commit e504278
  - (15 "pre-registered but has no recorded blob" lines for predictions absent from the throwaway repo)
exit=1
##### CONTROL: prediction committed BEFORE the data
68e31b5 2026-12-15T10:00:00-05:00 experiments/results/n1-negative-only-2026-12-15/MANIFEST.md
24af934 2026-12-15T09:00:00-05:00 reports/phase-report-58-n1-prediction-2026-12-15.md
collection root                                      pred      pred date   data      data date   verdict
----------------------------------------------------------------------------------------------------
experiments/results/n1-negative-only-2026-12-15      24af934   2026-12-15  68e31b5   2026-12-15  ok

cells: 1   ok: 1   exempt: 0   failing: 0
  - (same 15 "no recorded blob" lines; no N1 line)
exit=1
ls: cannot access '/tmp/claude-1000/s/237304553177/scratchpad/step5': No such file or directory
```
(I trimmed only the 15 repeated blob lines; the full output is in the session transcript.)

### Step 6
```
$ ls -d experiments/results/n1-negative-only-2026-12-15
ls: cannot access 'experiments/results/n1-negative-only-2026-12-15': No such file or directory

$ ls experiments/results/
abd-immediate-2026-09-24  b2-2026-08-21  b2-paired-s1-2026-08-28  b2-paired-v2-s1-2026-08-28
b2-paired-v2-s2-2026-08-28  b2-paired-v2-s2-aborted-2026-08-28  b2-paired-v2-s3-2026-08-28
b2-paired-v2-s4-2026-08-28  b2-s1-2026-08-21  b2-s2-2026-08-21  b2-s3-2026-08-21  fsync-always
fsync-always-2026-09-14  g2-flakey-write-loss-rep2.json  g2-flakey-write-loss-rep3.json
g2-flakey-write-loss.json  matrix  phase10-replication-drvfs-2026-09-02
phase10-replication-drvfs-arbb30-2026-09-02  phase10-replication-ext4-2026-09-02
phase10-replication-ext4-arbb30-2026-09-02  phase13-armA-s1-2026-09-03  phase13-armA-s2-2026-09-03
phase13-armA-s3-2026-09-03  phase13-inflight-s1-2026-09-04  phase13-inflight-s2-2026-09-04
stage3-replication-2026-08-13  ws5-2026-09-10

$ git status --short   (before this report was written)
 M scripts/check_prereg_order.py
 M tests/test_prereg_order.py
?? prompts/phase-59-n1-collect-prereg-2026-12-15.md
```

## Environment
WSL2 Ubuntu (kernel 6.18.58.1-microsoft-standard-WSL2), `~/aep`, uv 0.13.15, Python 3.14.4, git 2.53.0. No containers were started or stopped. `run_matrix.py` was not run. Nothing was written under `experiments/results/`. Throwaway repos and scratch copies lived only in the session scratchpad and were deleted.
