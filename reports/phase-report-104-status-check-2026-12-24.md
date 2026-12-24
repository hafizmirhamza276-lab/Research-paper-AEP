# Phase 104: a check of Redis's persistence status as a new arm (2026-12-24)

**Result.** The arm, its registration, the harness, the analysis and the tests are ready.
**Nothing has run on the real failing device**, because that needs root. No data was
collected, no paper file was changed and nothing is committed.

**The answer is largely foreseeable: the check should lose about as many effects as B3.**
Section 1 gives the reason, and the registration says so openly. Please read the four
points in Section 5 before you commit.

## 1. What Redis's status can and cannot show

Read in the 7.2.5 source and tried on a plain 7.2.5 container.

* `aof_last_write_status` turns `err` only when an AOF write or a background fsync **has
  failed**. Under `everysec` the next fsync starts in the next wall-clock second. Until then
  a record that is only in memory looks healthy.
* **Redis refuses writes on the same two flags.** Once the status is `err`, the intent
  itself is refused, and B3 sends nothing either. The check can therefore add something only
  if an fsync fails in the few milliseconds between the intent and the call.
* No `INFO` field says how much has reached the disk. Only `WAITAOF` answers that.
* On a healthy Redis the check passed 20 of 20 times right after a write, while `WAITAOF`
  said in 19 of them that the write was not on the disk. On a full disk it withheld.

**The second collection already points the same way.** After the intent, B3 writes an
authorization to Redis. It was accepted 300 times out of 300, so the status was still `ok`
then, 3 to 11 ms before the call. Just before the kill, seconds later, it was `err` in all
600 exposed executions.

## 2. The check

`experiments/baselines/b3c_status_check.py`, arm `B3C_INTENT_STATUS_CHECK`. It is B3 with a
check in the place of the barrier:

* It reads every `INFO persistence` field that can report a problem. A missing field or a
  failed `INFO` withholds the call.
* It waits for an fsync that is already running, up to the barrier's own 2 s limit.
* It then reads once more, because one reply can miss a failure that lands while Redis
  writes it.
* It runs twice: where the barrier runs, and again right before the call.

It never waits for an fsync that has not started. That would be a barrier again.

## 3. The registration

`reports/phase-report-104-status-check-prediction-2026-12-24.md`

| | |
|---|---|
| Arms | AEP-full, B3 and the status check, 300 exposed executions each |
| Fault, provider, Redis, seed, exposure checks | those of the second collection |
| Prediction | AEP-full loses 0, B3 more than 0, **the check more than 0** |
| Refuted if | the check loses 0, or AEP-full loses any, or B3 loses 0 |
| Paper text | five versions, including the check matching the barrier |

If the check matches the barrier, the paper must stop saying that detection needs the
barrier under this fault, in the section title too.

## 4. Harness and tests

* **Safety is unchanged.** The part that runs as root differs in one line, the scratch
  directory. `scripts/control_record_loss.py` is unchanged and its hash is still checked.
* **New control:** the check must find no problem on a healthy disk, before and after the
  collection. Otherwise a check that always withholds would look perfect.
* **The smoke run shows no outcome.** Progress lines no longer print durations, because a
  long one can give away that a call was sent.
* **The earlier collections** still give byte-identical analyses, and the recount agrees.
* **Both outcomes of the new arm** are tested through the real session code with a scripted
  status.
* **Rehearsal** with a simulated device and real Redis: one round and all six controls
  passed, and two stress cycles. The status cannot turn bad there, so it says nothing about
  the result. I did not look at its outcomes.
* **Full suite:** 3,761 passed, 39 skipped, 5 failed. The same five failed before the first
  change (3,709 passed): three in `test_b5_collect_contract.py`, one in
  `test_cumulative_counter.py`, one in `test_scripted_plan_is_frozen.py`. The two new skips
  need a real Redis. They passed against one.

**Not tested:** anything as root, on `dm-flakey` or on ext4.

## 5. Please check before committing

1. **The harness fixes the timing against the check.** Its own baseline `WAITAOF` ends just
   after a second begins, and the calls went out 0.24 to 0.35 s into it. No fsync is due in
   that time. I kept this, because at other times Redis mostly refuses the intent in every
   arm. The registration and paper version A say it. A reviewer may still ask.
2. **A check that waits for the next fsync is not tested.** It would probably catch this
   fault, at the barrier's cost or more. Every paper version says that it was not tested.
3. **B3 runs again**, which adds about 29 minutes. Without it, a zero for the check could
   not be told from a collection in which nothing could be lost.
4. **The seed is kept**, so all arms repeat the amounts and provider faults of the second
   collection.

## 6. What to run

**1. Stress run, before committing.** 60 cycles, 5 to 6 minutes. No protocol.

```
cd /home/demo_account/aep
sudo /usr/bin/python3 -I -B scripts/record_loss_device.py stress
```

It must end in `RESULT: PASS`. If not, do not commit, and send me the log it names.

**2. Commit** the files in Section 7. Then this should report only the phase 63 failure:

```
.venv/bin/python scripts/check_prereg_order.py
```

Until the commit it also reports the new registration. If you edit the registration first,
put its new `git hash-object` value in both fields of its entry in
`reports/prereg-blobs.json`.

**3. Smoke run**, about 2 to 3 minutes. One execution per arm and six controls.

```
sudo /usr/bin/python3 -I -B scripts/record_loss_device.py smoke
```

**4. Collection, about 90 minutes.** 906 executions. The second collection took 57 minutes
for 604. Keep the machine awake.

```
sudo /usr/bin/python3 -I -B scripts/record_loss_device.py collect
```

It refuses to start if the registration or the code is uncommitted, or if
`reports/raw/record-loss-v3-2026-12-24` exists.

**5. Commit the raw data first**, then analyze and recount.

```
.venv/bin/python scripts/analyse_record_loss.py reports/raw/record-loss-v3-2026-12-24 \
    --json reports/record-loss-v3-analysis-2026-12-24.json
.venv/bin/python scripts/recount_record_loss.py reports/raw/record-loss-v3-2026-12-24 \
    --against reports/record-loss-v3-analysis-2026-12-24.json
```

## 7. Files

New:

* `prompts/phase-104-status-check-2026-12-24.md`
* `reports/phase-report-104-status-check-prediction-2026-12-24.md`
* `reports/phase-report-104-status-check-2026-12-24.md`
* `experiments/baselines/b3c_status_check.py`
* `experiments/baselines/tests/test_b3c_status_check.py`

Changed:

* `experiments/record_loss.py`, `scripts/record_loss_device.py`: three arms, the new
  control, the new directories
* `experiments/baselines/contract.py`, `experiments/harness/composition.py`: the new arm
* `scripts/analyse_record_loss.py`, `scripts/recount_record_loss.py`: three arms
* `scripts/check_prereg_order.py`, `reports/prereg-blobs.json` (by hand), `.gitignore`:
  entries for this collection
* `tests/test_record_loss.py`, `tests/record_loss_simulation.py`,
  `experiments/baselines/tests/test_contract.py`

Do not use `git add -A`. It would add the phase 63 file.
