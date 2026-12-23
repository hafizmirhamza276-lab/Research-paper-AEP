# Phase 99: why the record-loss collection stopped, the fix, and a second registration (2026-12-23)

**Result.** The cause is found and reproduced without root. A system service started
while the test filesystem was mounted and kept its own copy of the mount, so the device
stayed open after our `umount`. The fix detaches such copies and keeps every check. It
is tested on real mounts, but **not yet on the real `dm-flakey` device**, because that
needs root. The stress run in Section 5 is that test, and it should run before anything
is committed.

No data was collected and no paper file was changed.

## 1. The cause

All times are local, 2026-12-23, from the system journal and the device log.

| Time | What happened |
|---|---|
| 03:00:58.315 | systemd starts `wsl-pro.service`, a stock Ubuntu service for WSL |
| 03:00:58.360 | Its process, **PID 129800**, writes its first log line |
| 03:00:58.522 | systemd sees our filesystem unmounted (`umount` exits 0) |
| next 20 s | The device's open count stays at 1. The step fails and the collection stops |
| 03:04:28.624 | You delete the leftover directory. In the same instant the kernel reports the filesystem unmounted |
| 03:12:02 | PID 129800 exits |

**How it works.** The service has `PrivateMounts=yes`, so systemd gives it a copy of
every mount that exists when it starts. The root filesystem of this machine does not
pass mount changes on (its propagation is "private"), so our `umount` removed our mount
and left the copy. The copy kept the filesystem alive, and that kept the device open.
`fuser` lists processes with open files. The service had none, only the mount.

**Proven**

* The device was still open after a successful `umount` (device log).
* The service started during that same unmount step, with a private copy of the mounts
  (journal, unit file). You found the mount in the `mountinfo` of its process.
* Only a mount kept the filesystem alive, not an open file: it went away the moment its
  mountpoint directory was deleted, while PID 129800 was still running.
* The mechanism gives the same error. In a test with real mounts and namespaces, the old
  code fails with "waiting until nothing holds our device open", and its removal leaves
  the device behind.

**Inferred**

* That PID 129800 was the only holder. Nothing else is recorded with the mount, but no
  full list of holders was taken at the time.
* The exact order within those 0.2 s: the copy was made before our `umount`. It must
  have been, since the process had the mount, but no log line shows it.

**It was not bad luck.** The service restarts 20 minutes after each exit and runs for
about 11, so it starts about every 31 minutes. The filesystem was mounted for 83 of the
first 88 seconds. A full collection takes about 51 minutes, so the old code would
probably have stopped in almost every attempt. The smoke run takes about a minute and
could easily miss it.

**It has no link to the arm or the outcome.** The service runs on its own timer.

## 2. The fix

After `umount`, the script removes its own empty mountpoint directory and makes it
again. The kernel then detaches every copy mounted on it, in any namespace. This is what
your manual cleanup did at 03:04:28.

The same step runs before the device is removed, because a copy made after the remount
would block the removal.

**No check is weaker:**

* The device must still reach an open count of 0 within the same 20 s. That is what
  makes the kernel drop its cached data.
* A process that really uses the filesystem still makes the step fail. This is tested
  with an open file in the copy.
* `rmdir` refuses a directory that is not empty or is still mounted here.
* The exposure checks and their expected values are unchanged.
* `scripts/control_record_loss.py` is unchanged and its hash is still checked. The new
  step is in `scripts/record_loss_device.py`.

The log now names every process that held a copy.

**Rejected:** a longer wait (the service holds the copy for 11 minutes), ignoring the
count or a lazy unmount (both weaken the check), stopping the service (others do the
same), and a private namespace for our own mount (Docker could not see it).

## 3. Tests

| Test | Old code | New code |
|---|---|---|
| Unmount, no copy | passes | passes |
| Unmount, another process holds a copy | **fails, same error** | passes, the process still running |
| Removal with a copy held | **leaves the device** | complete |
| Removal with a copy, after Ctrl-C | not run | complete |
| A file open in the copy | not run | still fails, as it should |
| The stress run's root part, two devices | **fails** | passes |

These use real mounts and namespaces, with a memory filesystem in place of the test
device (`tests/mount_copy_reproduction.py`).

* **Rehearsal with a simulated device and real Redis:** 6 stress cycles and one normal
  pair with its controls all passed.
* **The first collection** still gives exactly the recorded analysis.
* **Full suite:** 3,614 passed, 37 skipped, 5 failed. Four are the failures phase 97
  listed (`temporalio` missing, and run data that is not tracked). The fifth,
  `test_sigkill_mid_flight_loses_nothing_and_double_counts_nothing`, fails now and then.
  It did so in 2 of 5 runs of that file on a clean copy of the committed code too.

**Not tested:** anything as root, on `dm-flakey` or on ext4.

## 4. The new registration

`reports/phase-report-99-record-loss-v2-prediction-2026-12-23.md`. Results go to
`reports/raw/record-loss-v2-2026-12-23`.

It states that one collection was stopped, what was seen (AEP-full 0 of 10 lost, B3 3 of
4), and that those data are kept and not pooled. Its Section 10 lists every change.

**Unchanged:** question, arms, metrics, prediction, size, seed, fault, exposure checks,
stop limits and analysis.

**Please check two points before committing:**

1. **The seed is kept.** The first pair therefore repeats the executions already seen,
   and its result is largely known. A new seed would have been a choice made after
   seeing data. The registration says so.
2. **Section 9, what the paper will say.** Every version now discloses the stopped
   collection. This change was necessary.

## 5. What to run

**First, remove the leftover device.** It still exists, and every run refuses to start
until it is gone.

```
sudo dmsetup remove aep-p96-flakey
losetup -l | grep aep-p96
```

The second command should print nothing: the loop device is set to detach by itself.

**1. Stress run, before committing.** 60 cycles, about 5 to 6 minutes, with and without
the fault in turn.

```
sudo /usr/bin/python3 -I -B scripts/record_loss_device.py stress
```

It runs the device and Redis steps with no protocol, arm or provider. In every cycle
another process holds a copy of the mount, both at the unmount and at the removal. A
cycle without a copy counts as a failure, so the run cannot pass by testing nothing. The
first cycle also waits 5 s to show that the copy does not go away by itself. **The old
code would have failed in cycle 1.** If it does not end in `RESULT: PASS`, do not commit;
send me the log it names.

**2. Commit** the files in Section 6. Then `.venv/bin/python
scripts/check_prereg_order.py` should report only the phase 63 failure. Until the commit
it also reports the new registration. If you edit the registration first, put its new
`git hash-object` value in both fields of its entry in `reports/prereg-blobs.json`.

**3. Smoke run.** One execution per arm and four controls, about a minute. It does not
show outcomes.

```
sudo /usr/bin/python3 -I -B scripts/record_loss_device.py smoke
```

**4. Collection.** About 51 minutes: 604 executions at the 5.1 s each took in the first
collection. Save other work first and keep the machine awake.

```
sudo /usr/bin/python3 -I -B scripts/record_loss_device.py collect
```

It refuses to start if the registration or code is uncommitted, or if the results
directory exists.

**5. Analysis.**

```
.venv/bin/python scripts/analyse_record_loss.py reports/raw/record-loss-v2-2026-12-23
```

## 6. Files

New:

* `prompts/phase-99-record-loss-v2-2026-12-23.md`
* `reports/phase-report-99-record-loss-v2-prediction-2026-12-23.md`
* `reports/phase-report-99-record-loss-v2-2026-12-23.md`
* `tests/mount_copy_reproduction.py`

Changed:

* `scripts/record_loss_device.py`: the fix and the stress run's root part
* `experiments/record_loss.py`: the stress run, the new directory and registration
* `scripts/analyse_record_loss.py`: description only
* `scripts/check_prereg_order.py`, `reports/prereg-blobs.json`, `.gitignore`: entries for
  the second collection
* `tests/test_record_loss.py`, `tests/record_loss_simulation.py`

Do not use `git add -A`. It would add the phase 63 file.
