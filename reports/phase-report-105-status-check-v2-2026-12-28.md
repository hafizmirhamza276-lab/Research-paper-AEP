# Phase 105: the status-check cell again, after the stopped collection (2026-12-28)

**Result.** The repeat is registered and ready to run. The harness now stops by itself when
the computer was suspended, and says so. Nothing that root runs has changed. No data was
collected, no paper file was changed and nothing is committed.

**Cause.** The laptop's lid was closed three times during the third collection, and the
Linux machine stood still each time. That is established. But the first two suspensions did
not stop the collection, and a suspension alone does not explain how it ended (Section 1).

## 1. Why the third collection stopped

### Established

**Three suspensions.** The harness logs two clocks with every event. The monotonic clock
stood still three times while the wall clock went on. Windows logged "entering Modern
Standby, Reason: Lid" just before each one.

| Lid closed (EST) | Time lost | Where the collection was | Went on? |
|---|---|---|---|
| 24 December, 07:43:33 | 8,368 s | inside an AEP-full execution (`r17`) | yes |
| 24 December, 10:27:45 | 862 s | inside a B3 execution (`r25`) | yes |
| 24 December, 10:47:53 | 191,801 s in all, with short wake-ups | between two runs | **no** |

Apart from these, the two clocks never moved apart by more than about 2 ms between events.
The first and second collections have no such gap.

**How it ended.** On 26 December at 16:04:49 the harness asked for the next test device and
got `Broken pipe`: the root process had already closed its end. That process then cleaned
up completely. Linux began to power off at 16:05:03, and Windows logged its own power-off
at 16:05:09.

**It was not the instrument's old fault.** No device was left behind, no delivery failed and
no control failed.

### Likely, but not established

* **What closed the root process.** Its loop ends when it gets a stop signal, when the
  harness goes away, or on an error. The harness was alive and no error was logged, so a
  signal is what remains. The script does not log signals.
* **Which signal, and from whom.** I sent each stop signal to the harness in a test. None
  gives the recorded status. Only a signal that reaches the root process alone does. The
  shutdown that was starting, or a closing terminal, would fit. Neither is recorded.
* **When.** Somewhere in the 11 s that the machine ran between 24 December, 10:47:56, and
  the end.

### Two executions ran across a suspension

They count as exposed, because no exposure check looks at the clock. The AEP-full one lost
nothing, the B3 one lost its effect, and its lease had expired meanwhile. Without them the
counts are 0 of 269 and 262 of 279. **The reading stays `INCOMPLETE` either way.** The
registration discloses both.

## 2. The registration

`reports/phase-report-105-status-check-v2-prediction-2026-12-28.md`

Arms, question, size, seed, fault, prediction, analysis and paper wording are those of phase
104. Its Section 10 lists every change. Each paper version now also gives the counts of the
stopped collection, which is not pooled:

| | AEP-full | Status check | B3 |
|---|---|---|---|
| Exposed, of 300 | 270 | 270 | 280 |
| Lost effects | 0 | 254 | 263 |

## 3. The one change to the instrument

`experiments/record_loss.py` compares the two clocks before and after every execution. If
they moved apart by more than 1 s, it stops before the next execution. The status then reads,
for example:

```
stopped: Stopped: the computer was suspended, or its clock was set: 862.0 s between 2026-12-28T07:47:43Z and 2026-12-28T08:02:11Z
```

* The rule sees neither the arm nor the outcome.
* A stop for another reason also names a suspension, if there was one.
* It cannot tell a suspension from a clock that somebody set, and says both.
* `scripts/record_loss_device.py`, `scripts/control_record_loss.py`, the analysis, the
  recount and the check are byte for byte those of the third collection. Scratch files
  therefore stay in `.scratch/phase-104`.

**Not fixed:** the root process still does not log which signal ended it. That needs a
change to the root part. If a signal kills the harness itself, the manifest still says
`running`.

## 4. Tests

* **Full suite:** 3,776 passed, 39 skipped, 4 failed. Before the change: 3,761 passed, 39
  skipped, 5 failed. The four also failed before: three in `test_b5_collect_contract.py`, one
  in `test_scripted_plan_is_frozen.py`. The fifth, in `test_cumulative_counter.py`, passed
  this time. I did not look into it.
* **New tests:** a suspension inside an execution, between two runs and in the last control;
  jumps below and above 1 s; the rule applied to the third collection's recorded clocks.
* **The third collection** still gives exactly its committed analysis, and the recount agrees.
* **Rehearsal** with a simulated device and real Redis: one full round passed, and a second
  one with a simulated 862 s suspension stopped as intended. It says nothing about the result.

**Not tested:** anything as root, and a real suspension.

## 5. Please check before committing

1. **The prediction is no longer blind.** The stopped collection already shows 254 losses with
   the check, and the same seed repeats its first 27 rounds. The registration and every paper
   version say so.
2. **A suspension late in the collection costs the whole collection**, and another one needs
   a new registration. I chose this over going on, because an execution that runs across a
   suspension is not the registered execution.
3. **Version D now gives the lost-effect counts of the stopped collection**, without rates.
   Phase 104 said that an incomplete collection reports no rate and no comparison. You asked
   for the counts in every version, and they were seen before this registration.

## 6. What to run

**Before you start:** mains power, lid open, sleep turned off, no pending Windows restart. Keep
the terminal open until the end. In Windows PowerShell, this turns off the sleep timer on mains
power. It does not cover the lid:

```
powercfg /change standby-timeout-ac 0
```

**1. Stress run, before committing.** 60 cycles, about 5 minutes. No protocol.

```
cd /home/demo_account/aep
sudo /usr/bin/python3 -I -B scripts/record_loss_device.py stress
```

It must end in `RESULT: PASS`. If not, do not commit, and send me the log it names.

**2. Commit** the files in Section 7, the registration and the prompt first. Then this should
report only the phase 63 failure:

```
.venv/bin/python scripts/check_prereg_order.py
```

If you edit the registration before committing, put its new `git hash-object` value in both
fields of its entry in `reports/prereg-blobs.json`.

**3. Smoke run**, 2 to 3 minutes. It must end in `RESULT: PASS`. It shows no outcome.

```
sudo /usr/bin/python3 -I -B scripts/record_loss_device.py smoke
```

**4. Collection, about 90 minutes.** 906 executions.

```
sudo /usr/bin/python3 -I -B scripts/record_loss_device.py collect
```

It refuses to start if the registration or the code is uncommitted, or if
`reports/raw/record-loss-v4-2026-12-28` exists.

**5. Commit the raw data first**, also if it stopped. Then analyze and recount.

```
.venv/bin/python scripts/analyse_record_loss.py reports/raw/record-loss-v4-2026-12-28 \
    --json reports/record-loss-v4-analysis-2026-12-28.json
.venv/bin/python scripts/recount_record_loss.py reports/raw/record-loss-v4-2026-12-28 \
    --against reports/record-loss-v4-analysis-2026-12-28.json
```

## 7. Files

New:

* `prompts/phase-105-status-check-v2-2026-12-28.md`
* `reports/phase-report-105-status-check-v2-prediction-2026-12-28.md`
* `reports/phase-report-105-status-check-v2-2026-12-28.md`

Changed:

* `experiments/record_loss.py`: the clock rule, the new registration and directory
* `tests/test_record_loss.py`
* `scripts/check_prereg_order.py`, `reports/prereg-blobs.json` (by hand), `.gitignore`:
  entries for this collection. The third collection's note now says that it stopped

Do not use `git add -A`. It would add the phase 63 file.

## 8. Where the evidence is

* Clocks: `wall_ms` and `monotonic_ns` in every `events-runner.jsonl` of
  `reports/raw/record-loss-v3-2026-12-24`.
* The root process: `.scratch/phase-104/control-20261224T115222Z.log`, which ends in
  `cleanup: complete`.
* Windows: the System event log, Kernel-Power events 506 and 507, and User32 event 1074.
* Linux: `journalctl --since "2026-12-26 15:00" --until "2026-12-26 16:06"`.

The Windows and Linux logs are not in the repository and may be overwritten in time.
