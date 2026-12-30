# Phase 112: B4c and B4r put together (2026-12-30)

**Ready to register and run. No registered data were collected, and the paper is not edited.**
All changes are uncommitted.

**We expect this comparison to go against AEP-full:**

1. *Prompt, truthful read-back:* the combined baseline (B4cr) also has no silent failure, declares
   about as much ambiguity, and completes about as much. No advantage for AEP-full.
2. *Read-back 60 s late:* AEP-full records about 61 of 180 applied effects as **not applied**,
   without a sign that anything is wrong. B4cr applies about as many twice but declares almost all.
3. *30% stale answers:* both fail silently, AEP-full probably more often (about 18 against 5).

Points 2 and 3 contradict a sentence of the paper: that AEP "is for the case where these cannot be
relied on". In AEP's favor there is one thing: it never applies an effect twice.

**Most of this follows from the rules of the systems**, and the registration says which parts.
The numbers come from a small calculation (`scripts/predict_combined_baseline.py`), not from runs.

Registration: `reports/phase-report-112-combined-baseline-prediction-2026-12-30.md`.

## 1. What B4cr does

It looks before it sends again, like B4r, and can record "unknown", like B4c. It believes "not
applied" only from AUTH and only after the 20 s that AEP-full waits too. Then it sends again. If
the provider cannot say, it asks as often as AEP-full and then records "unknown".

**Two choices matter most.** All 14 are in Section 3 of the registration.

- **The last look favors B4cr strongly.** After a second accepted call it asks once more, and
  records "unknown" unless it sees exactly one effect. No other system has this. Without it, B4cr
  would fail silently about as often as AEP-full with a late or stale read-back. The analysis gives
  every reading with and without it.
- **On POS-ONLY it never sends again without proof.** That costs it completion against B4r.

## 2. What was built

| | |
|---|---|
| B4cr | its own module; the code of B4, B4b, B4c, B4r and `aep_core/` is untouched |
| Read-back faults | the provider can show a call late, or omit the newest one. Off by default; then no configuration digest changes and nothing more is logged |
| Six regimes in `run_matrix.py` | no default invocation selects them |
| `experiments/analyze.py` | gives runs with a read-back fault their own regime name, so that they are never pooled with others |
| Driver, analysis, predictions | written before any run |

## 3. Checks

- **Smoke run, machinery only** (seed 77112; the registered seed is 20261230): 32 runs of 2
  executions in 22 minutes. Every run finished, none was disturbed, the provider had the intended
  settings and logged 70 answers under a fault, and the analysis can match these answers to
  executions. **No outcome was read or compared**, and none is reported here. The data are in
  `.scratch/`, which git ignores.
- **Not exercised by the smoke run:** crash-free runs, the crash points `before_intent_write` and
  `after_resolution_before_barrier`, and B4r and AEP-full on POS-ONLY under a fault.
- **Tests:** full suite with the Redis integration tests on, run twice. The second run: 4,173 passed,
  3 skipped, **4 failed**. The same four failed before phase 107: three need `temporalio`, which is
  not installed, and one needs raw run files that are not in git.
- **A fifth failure in the first run.** My output did not keep its name. It is most likely
  `test_cumulative_counter.py`, listed as flaky in earlier reports, which failed in 6 of 7 runs on its
  own. It loads none of the modules changed here. It concerns the agent study's counter of paid
  calls, not this cell. In one of these runs a writer met an unreadable line in the shared journal, so
  this may be a real race and not only a badly timed test. I did not look further.
- **Order check:** see Section 5.
- **No independent recount** of this cell exists. Phase 107 had one.

## 4. Please check before committing

- **Section 9 of the registration, the paper text.** It is fixed by the commit. For the expected
  result it puts a sentence against AEP-full in the abstract.
- **Section 3, the last look.** If you think it goes beyond "the strongest reasonable version", say
  so before the commit.
- If you edit the registration, put its new hash into both fields of its entry in
  `reports/prereg-blobs.json`. Do not use `--update-blobs`.

```
git hash-object reports/phase-report-112-combined-baseline-prediction-2026-12-30.md
```

## 5. What to commit before the collection

All of this, in one commit. **Not `git add -A`:** it would add the phase 63 file.

```
cd /home/demo_account/aep
git add .gitignore \
  prompts/phase-112-combined-baseline-2026-12-30.md \
  reports/phase-report-112-combined-baseline-prediction-2026-12-30.md \
  reports/phase-report-112-combined-baseline-2026-12-30.md \
  reports/prereg-blobs.json \
  scripts/check_prereg_order.py scripts/run_combined_baseline.py \
  scripts/analyse_combined_baseline.py scripts/predict_combined_baseline.py \
  experiments/run_matrix.py experiments/analyze.py \
  experiments/harness/composition.py \
  experiments/mock_api/config.py experiments/mock_api/service.py \
  experiments/mock_api/tests/test_readback_faults.py \
  experiments/baselines/b4cr_combined.py experiments/baselines/common.py \
  experiments/baselines/contract.py experiments/baselines/crash_points.py \
  experiments/baselines/tests/test_b4cr_combined.py \
  experiments/baselines/tests/test_contract.py \
  tests/test_combined_baseline.py tests/test_crash_point_mapping.py
git commit -m "Register the combined baseline B4c+B4r"
.venv/bin/python scripts/check_prereg_order.py
```

The order check needs the registration and the prompt in an earlier commit than the first data. It
now reports two failures:

- *phase 112, "was EDITED"*: only because the file is not committed yet. It goes away with the
  commit; I checked this by giving the script the hash the commit will have.
- *phase 63, "no recorded blob"*: an untracked file from 16 December, not part of this work. It
  **stays**, so the script still ends with an error. What counts is that nothing about phase 112 is
  listed and that `failing: 0` stands in the line that counts the cells.

`collect` refuses to start if the registration is not committed or the code has changed since.

## 6. What to run after the commit

Keep the computer awake, and do not run the test suite meanwhile: it restarts the same Redis.

**1. Collect. About 11 hours** (342 runs: 5.4 h prompt, 5.4 h with faults). This is an estimate from
the measured run times of phase 107 and B4cr's waiting times. The driver itself prints 9.8 h, which
does not count that waiting.

```
docker start aep-phase2-redis72
AEP_HARNESS_SUSPEND_DISABLED=1 .venv/bin/python scripts/run_combined_baseline.py collect
```

- It must end with `COMPLETE`. If it stops or says `NOT COMPLETE`, the same command continues it.
- **`agrees=False` is expected** in the part with faults: it marks runs in which a system's record
  contradicts the ledger. These runs count and are not repeated.
- `HALTED` means that AEP-full had an undetected duplicate. That is a finding. Do not delete the run.
- `AEP_HARNESS_SUSPEND_DISABLED=1` declares that the computer cannot go to sleep. Leave it out if
  that is not so.

**2. Analyze. A few minutes at most.**

```
R=experiments/results/combined-baseline-2026-12-30
.venv/bin/python -m experiments.analyze --results-root $R/prompt
.venv/bin/python -m experiments.analyze --results-root $R/faulty
.venv/bin/python scripts/analyse_combined_baseline.py $R \
    --json reports/combined-baseline-analysis-2026-12-30.json
```

**3. Commit the data and check the order.** `.gitignore` lets through the plans, the progress logs
and the tables, not the raw runs.

```
git add experiments/results/combined-baseline-2026-12-30 \
    reports/combined-baseline-analysis-2026-12-30.json
git commit -m "Combined baseline: registered collection"
.venv/bin/python scripts/check_prereg_order.py
```

The line for `experiments/results/combined-baseline-2026-12-30` must say `ok`.

## 7. What this cannot show

Anything about a failing store, where AEP-full's barrier and fencing would matter; calls that reach
the provider late; crashes while a system is waiting; the cost of B4cr's waiting; or how often real
endpoints answer late or stale. The delays and the 30% are our choice.
