# Phase 95: record-loss cell, preparation stopped at step 2 (2026-12-22)

Prompt: `prompts/phase-95-record-loss-prep-2026-12-22.md`. Branch:
`phase-95-record-loss-prep`, on top of `ba8bbf4`. Nothing is staged or
committed. The cell was not collected and no paper text changed.

## 1. Result

**Stopped at step 2, for two independent reasons.**

1. **No root on this machine.** The registered fault needs `dm-flakey`, and
   `sudo` asks for a password. Neither control was run on the device, so
   **whether the fault destroys the record here is not established**.
2. **The registration cannot be implemented as written.** Its restart leaves the
   page cache in place, two of its four delivery checks cannot do their job, and
   the fault reaches at most about one execution in ten.

| Step | State |
|---|---|
| 1. Find and quote the registration | Done (Section 2) |
| 2. Positive and negative control | **Not run: needs root** (Section 3) |
| 3. Injector, harness cell, analysis, tests | **Not started.** Phase 54's partial code exists and is defective (Section 5) |
| 4. Smoke runs | **0 run** |
| 5. Time, host, command | Partial; there is no command yet (Section 7) |

Decisions needed from the author are in Section 6.

## 2. The registration, quoted

Source: `prompts/phase-54-record-loss-restart-2026-09-24.md`. Its blob
`7c190fc0` matches the pin in `reports/prereg-blobs.json`. No collected data for
this cell exists in `experiments/results` or `reports/raw`.

**Fault (sections 2 and 3).**

> `dm-flakey` `error_writes`, armed at the fault point

> the existing `kill_and_restart` path: `docker kill -s KILL` then `docker start`,
> with the post-restart `uptime_in_seconds` verification the `redis-kill-*`
> regimes already perform

> arm the device → the intent write and (for AEP-full) the `WAITAOF` → dispatch
> decision → kill Redis → restart → recovery reads the replayed AOF

**Arms and scope (section 3).**

> `AEP_FULL` and `B3_INTENT_NO_BARRIER`, two arms, paired

`appendfsync everysec`; `NO_READBACK` only; keying `CALLER_REFERENCE`; no crash
point; seed 20260806; tiers ≤ 4.

**Sample size (section 3).**

> **30 per arm**

> **10 per run — 300 per arm, 600 in the cell**

**Metric (section 8).**

> `lost_effect` count and rate; `undetected_duplicate` count and rate;
> `dispatch_attempts` distribution; `executions_with_an_applied_effect`; the count
> of runs and executions; every void run with its reason and which of §6's four
> checks it failed.

**Prediction (section 4).**

> * `B3_INTENT_NO_BARRIER`: **lost effects strictly greater than 0** in 300
>   executions.
> * `AEP_FULL`: **0 lost effects** in 300 executions.

**Refutation (sections 3, 5 and 6).**

> **B3 at 0/300 is a genuine refutation and not an underpowered null**

> **Both > 0/300** | The barrier does not help under this fault either.

> **AEP > 0, B3 = 0** | Contradicts the model in the opposite direction. Treat as an
> instrument fault, stop, and report it as a defect in the cell

> **If checks 1–4 pass and both arms are still at 0/300, that is a real null** and
> refutes the prediction under §5 row 2. If any fails, the cell is void.

**The four delivery checks (section 6), shortened:** (1) the table read back after
arming names `error_writes`; (2) a key written after arming must return an error;
(3) the restart happened; (4) the canary key is absent after the restart. The
stop rule (section 9) ends the collection if more than 6 of 60 runs are void.

**Provenance note.** The phase-54 report cites commit `8d485c0` for the
registration. That object is not in this repository. The file enters the history
in the initial commit `5d9d24d` (2026-11-24), so the history proves that it
predates any future data, but not the date 2026-09-24.

## 3. What is missing on this machine

| Needed | Found |
|---|---|
| Root for `modprobe`, `losetup`, `dmsetup`, `mkfs.ext4`, `mount`, `umount`, `drop_caches` | `sudo -n` refused: interactive authentication required |
| `/dev/mapper/control` | mode 0600, root only |
| `/dev/loop-control` | group `disk`; this user is not in it |
| `dm-flakey` | present on disk (`CONFIG_DM_FLAKEY=m`), not loaded |
| `dmsetup`, `losetup`, `mkfs.ext4`, Docker, pinned Redis image | present |

Nothing has to be installed; the only gap is root.

This user can reach the Docker socket, and a privileged container could be used
to obtain root on the host. That was **not** done: it would take a privilege this
account was not given.

`scripts/verify_measurement_host.py` fails for the same reason. Its message says
that `dm-flakey.ko` is not on disk, which is wrong: when `dmsetup` is denied, the
script returns before it looks for the file.

## 4. Why the registration does not work as written

Evidence grades: **measured** (run today), **recorded** (from earlier artifacts),
**inferred** (from code or documented behavior, not seen on a device).

The measurements used throwaway containers of the pinned Redis 7.2.5 image with
no volume and no published port. `strace` made `fdatasync` return `EIO` from the
fourth call on. **This is not `dm-flakey`**: `write(2)` still succeeds, and on a
real device ext4 may also abort its journal and fail sooner. They are not smoke
runs of the cell.

**A. The restart does not discard the page cache.** `docker kill` then
`docker start` leaves the filesystem mounted. *Measured:* a write that was never
fsynced, with `fdatasync` failing, survived SIGKILL and restart in 5 of 5 trials.
This is the N.7.1 result again. *Inferred:* the same happens on the device, so
the canary survives, check 4 fails and the stop rule ends the cell. The earlier
two-key probe avoided this by unmounting and dropping caches between the kill and
the restart. The registration does not include that step.

**B. Check 1 cannot tell an armed device from an unarmed one.** *Recorded* in two
phase-14 reports, a device in pass mode reads back as:

```
0 1048576 flakey 7:0 0 1 0 2 error_reads error_writes
```

It names `error_writes` while passing every write. The intervals (`1 0` for pass,
`0 1` for armed) are what differ.

**C. Checks 2 and 4 need different keys.** A write that Redis refuses is never
stored, so its absence after a restart proves nothing. Check 4 needs a key that
was *accepted* after arming. Check 2 also cannot hold at the instant of arming:
*measured*, Redis went on accepting writes until its next background fsync
failed, 1,003 to 1,007 ms after the last good one (5 of 5).

**D. The fault reaches about one execution per run, not ten.** *Measured:* after
the first failed fsync, Redis answered later writes with `MISCONF` for as long as
each trial watched. *Recorded:* in all 60 runs of the earlier write-loss cell the
fault was armed in execution 1, and the next execution started at least 2.0 s
later. *Inferred:* executions 2 to 10 cannot write their lock or intent in either
arm, never dispatch, and cannot lose an effect.

| | As registered | If one execution per run is exposed |
|---|---|---|
| Exposed executions per arm | 300 | about 30 |
| Chance of seeing 0 if B3's true rate is 5% | 2 in 10 million | **21%** |
| One-sided 95% Wilson upper bound at zero events | 0.9% | **8.3%** |

The prediction can still be tested, because B3 is expected to lose nearly every
exposed effect. The registered power argument does not hold.

**E. The fault point is ambiguous.** The ordering row arms the device *before* the
intent write. "Armed at the fault point" names no checkpoint, and the existing
write-loss regime arms *after* the intent write, on a separate thread. In that
order a background fsync can land first and make the record durable.

**What does hold.** The barrier behaves as the registration assumes. *Measured* on
the connection that made the write: `WAITAOF 1 0 2000` returned `0 0` when the
fsync failed (5 of 5), and `1 0` for every write in the 5 trials without the
fault. The metric also fits: an applied effect with no record counts as a lost
effect in `experiments/analyze.py`.

**Discarded probe attempts.** Two earlier versions injected no error (`strace`
could not attach; then a call was miscounted), and are not used. One version also
issued `WAITAOF` on a connection that had written nothing, which returns `1 0`
trivially; only the same-connection result above is used.

## 5. Defects in the phase-54 code

The existing tests pass because they mock `dmsetup`, and none of them gives
`error_writes_on_device` the pass-mode table that the kernel really prints.
Nothing was changed.

| Where | Defect | Effect |
|---|---|---|
| `redis_kill.error_writes_on_device` | Takes the pass-mode table in 4B for an armed one. Reproduced: `issued=False`, no `dmsetup` call | **The fault is never delivered** |
| Same function | Arms the device but never kills Redis, although its docstring says so. `docker start` on a running container does nothing | Every run is refused as "kill did not land" |
| `runner.py` | Restores the device only for `write-loss` | The device stays armed for the next run |
| `write_loss.restore_pass_mode` | Checks only for `drop_writes` afterwards, and suspends with a flush | A failed restore is not noticed |
| `RedisKillInjector` | Writes the canary *before* arming | Does not match checks 2 and 4 |
| `analyze._regime_of` | Labels the new mechanism `redis-kill-preack` | Would mix this cell with another fault |
| `run_matrix.py` | No `write-loss-restart` regime | The cell cannot be launched |
| Provisioning and startup scripts | Self-test and exports cover `drop_writes` only | No control exists for this fault |

With the first two, the harness would normally refuse the run instead of giving
false data. One gap: it accepts any Redis uptime of 30 s or less as proof of a
kill, so a run started just after Redis could pass with no fault at all.

## 6. Decisions for the author

**Decision 1: how to provide root.**

* (a) **Recommended.** A control script is written and reviewed, and the author
  runs it with `sudo`. The collection also runs as root, because the harness
  calls `dmsetup` itself.
* (b) A temporary passwordless `sudo` rule for the commands in Section 3. Smoke
  runs could then be done without the author present.

**Decision 2: a dated addendum, before any data.** Proposed content; fault, arms,
metric, sample size, prediction and refutation condition stay as registered:

1. Between kill and start: unmount, drop caches, return the device to pass mode,
   mount again.
2. Check 1 also requires the intervals `0 1`.
3. Two canaries: one accepted after arming, which must be absent after the restart
   (check 4), and one attempted after the first failed fsync, which must be refused
   (check 2).
4. The device is armed synchronously at the checkpoint just before the intent
   write (`DURING_INTENT_CAS`), as the ordering row says.
5. A negative control per session: the same kill, unmount and remount without the
   fault, after which the record must survive.

If item 1 counts as a change of fault rather than a clarification, the cell needs
a new registration instead.

**Decision 3: the exposure problem (4D).**

* (a) **Recommended.** Keep 30 runs of 10. The addendum states before the data that
  about 30 executions per arm are exposed, and the analysis reports exposed
  executions beside the registered 300, with the 8.3% bound.
* (b) Register a new cell with 300 exposed executions per arm. This changes the
  sample size, so it cannot be an addendum.

## 7. Time, host and command

* **Time: about 1 hour is a floor, not an estimate.** The earlier write-loss cell
  took 61.4 s per run, which gives 61 minutes for 60 runs. This cell adds a
  restart and a remount to every run. A real estimate needs smoke runs.
* **Host.** WSL2, kernel 6.18.58.1, 12 CPUs, 19 GB RAM (17 GB available), load
  below 1, Docker 29.10.2, ext4 with `data=ordered`. The earlier cell ran on
  Docker 29.4.3 and kernel 6.6.114.1. The two standing test containers were not
  touched. The registration reports no timing from this cell.
* **Command: none.** The regime does not exist, so any command given now would
  fail. The gate entry `b1-record-loss-2026-XX-XX` also needs the real date before
  collection.

## 8. Checks

* `scripts/check_prereg_order.py`: **exit 1**. Ordering is clean (37 cells: 32 ok,
  5 exempt, 0 failing). It fails on three recorded blobs, none from this phase or
  this cell: no blob for `phase-report-63-n5-pilot-prediction-2026-12-16.md`, and
  first-commit mismatches for `phase-report-9-prediction-2026-08-21.md` and
  `phase-report-ws6-prediction-corrected-2026-09-08.md`. They need fixing before
  the gate can pass for this collection.
* Affected tests (error-writes, write-loss delivery, lifecycle, verdict and wiring,
  post-fault guard): **74 passed**. Section 5 says why that is weak evidence.

Files added: this report and the prompt.
