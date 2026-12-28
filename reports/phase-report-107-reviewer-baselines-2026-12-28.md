# Phase 107: the baselines a skeptical reviewer asked for (2026-12-28)

**Everything is ready to run; nothing registered has been collected and the paper is not
edited.** All changes are uncommitted. Revised the same day, before registration: the harness
now runs an AEP-full execution again that crashed before its intent, and no registered
sentence presumes who has the larger number. Section 8 has the exact text of both changes.

**The likely results weaken three statements in the paper:**

1. *"Detection needs the barrier."* B3 on a Redis with `appendfsync always` will most
   likely lose nothing either. What detection needs is a record on disk before the call.
2. *"What distinguishes AEP is an outcome class in which it can decline to decide."* B4b
   gets that class by recording another word. What it still lacks is the read-back.
3. *No baseline looks before it retries.* One that does will most likely match AEP-full's
   detection on AUTH and POS-ONLY, and complete about as many executions (predicted: 80%
   against 76%, too close to call).

The registration fixes the wording for these cases and for every other one:
`reports/phase-report-107-reviewer-baselines-prediction-2026-12-28.md`, Section 9.

## 1. B3 with `appendfsync always`

**Does the same fault test it? The same disk fault, yes; the same event, no.** In the
existing cell Redis accepts the intent, the disk refuses it, and the record is then lost.
With `always` Redis never accepts a record that it could not sync. So the new arm does not
show how B3 copes with a lost record. It shows that B3 sends nothing when Redis dies in
place of an answer.

**What Redis 7.2.5 does when the sync fails.** From its source (`flushAppendOnlyFile`,
`beforeSleep`), and seen in a throwaway container in which every sync returned an I/O
error (`tests/redis_fsync_failure_probe.py`):

| | `always` | `everysec` |
|---|---|---|
| Writing the record | no answer, connection broken | **accepted** |
| `WAITAOF` | not reached | returns 0: not on disk |
| Reported status | not reached | `ok` before, `err` only after the failed sync |
| Redis | logs "Can't persist AOF for fsync error ... Exiting..." and **exits with status 1** | keeps running and refuses the next write |

Two limits. A disk that reports a sync it did not do defeats `always` and `WAITAOF` alike.
And with `no-appendfsync-on-rewrite yes`, which is not the default, `always` skips syncs
during a rewrite and still answers.

**The harness could not be used as it was.** It writes a test key just before the intent.
With `always` that key would have ended Redis, and every execution would have been a
failed delivery. The new arm has no such key.

**A trap in the exposure rule, avoided.** The old rule demands that Redis accepted the
intent. The obvious new rule, "refused", would drop exactly the executions that could
refute the prediction. Now both count, and what Redis did is reported.

**Not yet seen:** Redis exiting on the *real* failing disk. The stress run checks this,
which is why it comes before the commit.

## 2. The two crash-matrix baselines

Both can be built fairly, and both are built on B4.

| | What it is | Fair? |
|---|---|---|
| **B4c** | B4b that records "unknown" where B4b records a timeout or a failure. A test shows that the calls are identical | Yes. A workflow can do this today |
| **B4r** | B4 that sends a stable reference, asks the provider before every further attempt, and sends again unless the effect is confirmed | Yes, with one condition that favors it |

**The condition for B4r.** Our provider applies a call at once and answers truthfully. So
when POS-ONLY cannot confirm a call, the call was in fact not applied, and sending again is
safe. With a slow provider or stale answers it would duplicate, and AEP-full would not send.
Existing data and this cell cannot show that difference.

**Not possible for B0 to B2:** they keep no record before the call, so after a crash they
cannot tell a retry from a first attempt.

**AEP-full in this cell is run again if it never started.** B4c and B4r are run again after
every crash. In the matrix AEP-full never was, not even where it had sent nothing. Now the
harness runs such an execution once more after recovery, if no intent exists and no call was
sent. *It is safe here:* AEP-full sends nothing before its intent is durable, and only workers
are killed. *It is not safe if the store can lose a record,* so the harness refuses the rule
together with any fault of Redis, and for B3. This was decided before any data of the cell, but
after seeing the completion figures of Section 3, and it favors our system. The registration
and the paper text say so, and the analysis also gives AEP-full's completion without it.

A smoke run with another seed (18 runs, 36 executions; before this change, and without the
crash point it concerns) agreed with the ledger in every run. B4r duplicated only on NONE, in
2 of 2 crashed executions; AEP-full and B4c had no silent failure.

## 3. Completion, from existing data

*Completed*: exactly one effect in the ledger, and the system's own record says so.
Source: `scripts/completion_by_system.py`, all fates in
`reports/completion-by-system-2026-12-28.json`. Collections are not pooled.

**All figures in this section use the old rule:** AEP-full and B3 executions that crashed before
the intent were never run again. They are unchanged, and must not be compared with AEP-full's
completion in the new cell.

### Crashed: the four crash points all systems share

August matrix, 120 executions per system and class. In brackets, all three classes in the
replication of 13 August, which has the same seed.

| | AUTH | POS-ONLY | NONE | All 360 | Main reason for the rest |
|---|---|---|---|---|---|
| B0 | 21.7% | 23.3% | 25.8% | 23.6% (24.2%) | duplicate |
| B1 | 22.5% | 22.5% | 21.7% | 22.2% (21.7%) | duplicate |
| B2 | 21.7% | 24.2% | 25.8% | 23.9% (23.6%) | duplicate |
| B4 | 45.0% | 40.0% | 42.5% | 42.5% (42.2%) | duplicate |
| B4b | 37.5% | 44.2% | 37.5% | 39.7% (39.7%) | lost effect |
| B3 | 71.7% | 70.0% | 17.5% | 53.1% (53.1%) | ambiguous, or never started |
| **AEP-full** | **71.7%** | **72.5%** | **16.7%** | **53.6%** (53.6%) | ambiguous 20.3%, never started 25.0% |

**On NONE, AEP-full completes the least of all systems.** The paper should say this.

**"Never started" is a choice of our harness.** All 90 executions that crash before the
intent end with no record and no effect, in AEP-full and B3. Nothing runs them again,
although doing so would be safe. The baselines are run again there.

### Crash-free

| | AUTH, 150 each (10 Sept.) | POS-ONLY | NONE |
|---|---|---|---|
| B0 | 85.3% | 87.3% of 110 | 88.1% of 101 |
| B1 | 82.0% | 87.8% of 115 | 82.1% of 106 |
| B2 | 86.0% | 85.8% of 106 | 81.2% of 117 |
| B4 | 83.3% | 84.2% of 101 | 84.1% of 107 |
| B4b | 79.3% | 80.0% of 100 | 75.2% of 101 |
| B3 | 95.3% | 96.9% of 98 | 73.5% of 98 |
| **AEP-full** | **94.0%** | **94.9%** of 99 | **84.0%** of 94 |

POS-ONLY and NONE are not from a crash-free cell. They are the executions that were not
killed in the cell where 30% were, and they shared a worker with killed ones. The rest is
due to the provider's 15% timeouts and 5% errors.

**The record-loss cell:** AEP-full completed 0 of 300.

**Temporal**, at its one crash point (`after_barrier_before_dispatch`), so not comparable
with the tables above, 300 per cell, computed from its run summaries: unlimited attempts
81.0% on AUTH and 78.0% on NONE; one attempt 72.7% and 70.3%.

### The trilemma table on the four shared points

Share of 360 crashed executions, August. The replication differs by at most 0.8 points.

| | Undetected duplicate | Lost effect | Declared ambiguous |
|---|---|---|---|
| B0 | 76.4% | 1.4% | 0 |
| B1 | 77.8% | 0.6% | 0 |
| B2 | 76.1% | 0.6% | 0 |
| B4 | 57.5% | 1.1% | 0 |
| B4b | 0 | 55.6% | 0 |
| B3 | 0 | 0 | 20.8% |
| AEP-full | 0 | 0 | 20.3% |

**The restriction changes no "yes" or "no" of the table.** The paper prints "---" under lost
effect for B0 to B4. The few there are executions that also duplicated and then ended as
failed. A zero means at most 0.7% (one-sided 95%).

### What existing data cannot answer

- Crash-free completion on POS-ONLY and NONE from a crash-free cell. The new cell gives it
  for AEP-full, B4c and B4r only.
- AEP-full's completion if the "never started" executions are run again. The new cell gives it.
  From its executions that were not crashed we expect about 76% instead of 53.6%.
- Anything about B4c or B4r, apart from an estimate for B4c by relabeling B4b: about 60%
  ambiguous on every class.
- B3 with `always` when a worker crashes.
- Temporal at any other crash point.
- What it costs an operator to resolve an ambiguity, and any real-world rate.

## 4. Tests

- Full suite after this revision, with the Redis integration tests on: **3,977 passed, 3
  skipped, 4 failed.** The tests that read the registration were run again after its last edit
  and pass. The same four failed before I changed anything in phase 107: three in `test_b5_collect_contract.py`, one in
  `test_scripted_plan_is_frozen.py`. `test_cumulative_counter.py`, known to be flaky, failed
  before and passed after.
- The four earlier record-loss collections still read exactly as reported; a test compares
  them.
- A rehearsal of cell A with real Redis containers and a *simulated* disk went through. It
  showed that my analysis would have accepted a Redis killed from outside as "exited as
  predicted". The rule now demands status 1 and Redis's own message.
- `scripts/check_prereg_order.py` reports two failures. The one for phase 107 goes away with
  the commit. The other is the phase 63 file, as before.

## 5. Please check before committing

- **The paper wording in Section 9 of the registration.** After the commit it is fixed.
- **`reports/prereg-blobs.json`** holds the registration's hash, entered by hand and renewed
  after this revision. If you
  edit the registration first, put the new `git hash-object` value in both fields.
- **Do not use `git add -A`.** It would add the phase 63 file. The files are in Section 7.

## 6. What to run, in this order

Keep the laptop awake and its lid open. Run one thing at a time.

**1. Stress, before the commit. About 5 minutes** (60 cycles took 5.1 minutes last time).

```
cd /home/demo_account/aep
sudo .venv/bin/python scripts/record_loss_device.py stress
```

It must end with `RESULT: PASS`. Every second pair of cycles uses `always` and passes only
if Redis exits with status 1 and names the failed write or sync. **If one fails, do not
commit:** the registration is then wrong about Redis on this disk.

**2. Commit** the files of Section 7.

**3. Cell A smoke. About 1 minute** (6 executions). It must end with `RESULT: PASS`, and it
does not show outcomes.

```
sudo .venv/bin/python scripts/record_loss_device.py smoke
```

**4. Cell A collection. About 1 hour** (604 executions; the last collection took 5.9 s for
each). It cannot be continued if it stops.

```
sudo .venv/bin/python scripts/record_loss_device.py collect
.venv/bin/python scripts/analyse_record_loss_always.py reports/raw/record-loss-v5-2026-12-28 \
    --json reports/record-loss-v5-analysis-2026-12-28.json
.venv/bin/python scripts/recount_record_loss.py reports/raw/record-loss-v5-2026-12-28 \
    --against reports/record-loss-v5-analysis-2026-12-28.json
```

**5. Cell B smoke. About 11 minutes** (an estimate: 18 of the 27 runs took 6.2; the 9 at
`before_intent_write` are new). All 27 runs must be collected and none listed as failed. The
second command must print 6: the AEP-full executions that were run again. Do not run the test
suite meanwhile: it restarts the same Redis.

```
AEP_HARNESS_SUSPEND_DISABLED=1 .venv/bin/python scripts/run_reviewer_baselines.py smoke
cat "$(ls -dt .scratch/phase-107/smoke-* | head -1)"/*/events-runner.jsonl \
    | grep '"rerun_decision"' | grep -c '"run_again": true'
```

**6. Cell B collection. About 3.5 to 4 hours** (135 runs; 3.6 hours from the mean run times
of the August replication, with B4 standing in for B4r and B4b for B4c, plus under 10 minutes
for the executions that are run again). If it stops, the same command continues it.

```
AEP_HARNESS_SUSPEND_DISABLED=1 .venv/bin/python scripts/run_reviewer_baselines.py collect
.venv/bin/python -m experiments.analyze \
    --results-root experiments/results/reviewer-baselines-2026-12-28
.venv/bin/python scripts/analyse_reviewer_baselines.py \
    experiments/results/reviewer-baselines-2026-12-28 \
    --json reports/reviewer-baselines-analysis-2026-12-28.json
```

`AEP_HARNESS_SUSPEND_DISABLED=1` declares that the computer cannot go to sleep. Leave it out
if that is not so; no timing is taken from this cell.

Run cell A first, or commit cell B's results before it: cell A refuses to start while there
are uncommitted files under `experiments/`.

## 7. Files

**New**

- `prompts/phase-107-reviewer-baselines-2026-12-28.md`
- `reports/phase-report-107-reviewer-baselines-prediction-2026-12-28.md`
- `reports/phase-report-107-reviewer-baselines-2026-12-28.md`
- `reports/completion-by-system-2026-12-28.json`
- `scripts/completion_by_system.py`, `scripts/run_reviewer_baselines.py`
- `scripts/analyse_record_loss_always.py`, `scripts/analyse_reviewer_baselines.py`
- `tests/test_record_loss_always.py`, `tests/test_reviewer_baselines.py`
- `tests/test_rerun_never_started.py`, `tests/redis_fsync_failure_probe.py`
- `experiments/baselines/tests/test_b4_variants.py`

**Changed**

- `experiments/record_loss.py`, `experiments/analyze.py`, `experiments/run_matrix.py`
- `experiments/harness/`: `composition.py`, `config.py`, `runner.py`, `worker.py`
- `experiments/baselines/`: `b4_durable_workflow.py`, `common.py`, `contract.py`,
  `crash_points.py`, `tests/test_contract.py`
- `scripts/analyse_record_loss.py`, `scripts/recount_record_loss.py`,
  `scripts/check_prereg_order.py`
- `tests/test_record_loss.py`, `tests/record_loss_simulation.py`,
  `tests/test_crash_point_mapping.py`
- `reports/prereg-blobs.json`, `.gitignore`

Nothing under `experiments/results/`, `reports/raw/` or `paper-icml/` was changed.

## 8. The exact text of the two changes

### Item 1: sentences that presumed a direction

**B4r, the one you named.** Old:

> There AEP-full shows no advantage in detection, and B4r completed more executions ([a]%
> against [b]%). On NONE it duplicated undetected in [n] of [120], and AEP-full in [0].

New, the whole text of that reading:

> A baseline that looks before it retries (B4r) had no silent failure on AUTH and POS-ONLY.
> There AEP-full shows no advantage in detection. On these two classes B4r completed [a]% of
> crashed executions and AEP-full [b]%; on NONE, [c]% and [d]%. On NONE B4r duplicated an
> effect undetected in [n] of [120] executions and lost one in [k]; AEP-full did neither.
> Our provider applies calls at once and answers truthfully. That favors B4r: on POS-ONLY
> it sends again when the provider cannot confirm the first call, which is safe only under
> that condition. AEP-full declares an ambiguity there.

**The same fault elsewhere in the registration:**

| Reading | Old | Why it could be false | New |
|---|---|---|---|
| `B4R_NEVER_FAILS_SILENTLY` | "The same first two sentences for all classes" | they contained "completed more" | its own text: "B4r completed [a]% of crashed executions and AEP-full [b]%." |
| `B4R_DUPLICATES_ONLY_WITHOUT_AN_ANSWER` | the name, and "duplicated undetected in [n]" | the silent failures on NONE can also be lost effects | renamed `B4R_FAILS_ONLY_WITHOUT_AN_ANSWER`; the text gives both counts |
| `B4C_DETECTS_BUT_ASKS_MORE` | "Where the provider cannot answer, the two are alike ([p]% and [q]%)" | the reading does not look at NONE | "On NONE, where the provider cannot answer, B4c declared [p]% and AEP-full [q]%." |
| `B4C_AS_GOOD_AS_AEP` | "did as well as AEP-full: no silent failure, and no more declared ambiguity" | the reading also applies if B4c declared somewhat more | "it declared [n]% of executions ambiguous and AEP-full [m]% (95% intervals [..] and [..]), so its share was not clearly higher" |
| `B4C_AS_GOOD_AS_AEP` | "AEP-full's advantage over it is limited to faults of the store itself" | never measured, and B4c waits for the disk too | "In these two respects we found no advantage of AEP-full over it. We did not compare them under a fault of the store." |
| `ALWAYS_LOSES` | "still lost [n] of [300] effects"; "contradicts our reading of Redis's source" | the reading also applies to duplicates; the cause could lie elsewhere | "still failed silently in [n] of [300] executions under this fault: [l] lost effects and [d] undetected duplicates"; "contradicts our prediction" |
| `NO_LOSS_FOR_ANOTHER_REASON` | "the cases in which Redis did not exit are described" | Redis may have exited, but in another way | "the executions that did not go as registered are described" |

Added at the top of Section 9 of the registration:

> Where a reading does not decide which system has the larger number, the text gives both
> numbers and does not say which is larger.

And for every version of cell B: "It names no system as the better one in completion."

Left as they are, because the reading itself guarantees the direction: B4c "declared more" on
AUTH and POS-ONLY under `B4C_DETECTS_BUT_ASKS_MORE`, and the losses of B3 on `everysec` under
`PREDICTION_HOLDS`. The step times in cell A are existing data.

### Item 2: running an execution again that never started

Old, in the registration's predictions:

> **B4r will complete more than AEP-full.** One reason is our harness: an execution that
> crashes before AEP-full has written its intent is never run again, a quarter of these
> executions, while B4c and B4r are run again. The protocol would allow a new attempt there.

New, in its Section 4:

> **The rule for executions that never started.** B4c and B4r are run again after every crash.
> In the matrix AEP-full never was, not even where it had written nothing and sent nothing.
> That was a choice of our harness and not of the protocol, and it made AEP-full's completion
> look worse than it need be. In this cell, once recovery has finished, the harness runs a
> crashed AEP-full execution again if all of these hold:
>
> 1. the dead worker's lease has expired;
> 2. after that, the stored state exists, is readable and holds no intent;
> 3. the run log shows no call for this execution, and that it was started once.
>
> It is run once more and not crashed again, as for the baselines. If it then times out, recovery
> resolves it as usual. An execution that has an intent is never run again.
>
> *Why this is safe here.* AEP-full sends no call before its intent is written and acknowledged
> as durable. In this cell only workers are killed, and Redis keeps what it accepted. So no
> intent means no call, and running it again cannot send a second one. A late write by the dead
> worker would be refused, because its lease is gone. Condition 3 is the harness's evidence, not
> the protocol's. If it contradicts condition 2, the protocol is broken. Then the execution is
> *not* run again, and it counts as a silent failure if it had an effect.
>
> *Where it would not be safe.* If the store can lose a record, a missing intent does not show
> that no call was sent. The harness refuses the rule together with any fault of Redis, and for
> B3, which does not wait for the disk. The paper must not state the rule without this condition.

New, in the paper text for every version of cell B:

> In this cell, unlike in the matrix, an AEP-full execution that crashed before its intent
> was written was run again after recovery ([90] of [360] crashed ones). This is safe when
> only workers fail: without an intent, no call was sent. It would not be safe if the store
> could lose the intent. We made this change before collecting the cell, after seeing
> completion in the earlier data. AEP-full completed [b]% of its crashed executions; under
> the matrix's rule it would have been [e]%.

**In the code:** a run setting `rerun_never_started`, off by default, which
`scripts/run_reviewer_baselines.py` switches on for crashed AEP-full runs. The decision is
`why_not_again` in `experiments/harness/runner.py`. When the setting is off it is absent from
the configuration, so all earlier runs keep their digests. No seed or run name changes.

**Tested** (`tests/test_rerun_never_started.py`), with real worker processes, a real SIGKILL and
a real Redis:

| 4 AEP-full executions crashed | Rule | Run again | Effects |
|---|---|---|---|
| before the intent | on | 4 | 4, one each, all confirmed |
| before the intent | off | 0 | 0, as in the matrix |
| during the call | on | 0: an intent exists | at most one each |

Further tests: it is refused with every fault of Redis and for B0, B3 and B4; it does nothing if
the lease is still held, the state is missing or unreadable, a late intent appears, or a call
was logged.
