# Phase 96: record-loss control script, and why the order check fails (2026-12-22)

Prompt: `prompts/phase-96-record-loss-controls-2026-12-22.md`. Branch:
`phase-96-record-loss-controls`, on top of `2e39069`. Nothing is staged or
committed. No data was collected and no paper file changed.

## 1. Result

| Item | State |
|---|---|
| Control script | Written: `scripts/control_record_loss.py`. **Not yet run on a real device**, because that needs root |
| Does the fault destroy the record on this machine? | **Still not established.** The author's run decides it |
| Three recorded-blob failures | Causes found (Section 5). Two have a fix that changes neither the check nor its record. Nothing was applied |

**Command to run:**

```
sudo /usr/bin/python3 -I -B /home/demo_account/aep/scripts/control_record_loss.py
```

It prints `RESULT: PASS` or `RESULT: FAIL` last, then the path of the log,
`.scratch/phase-96/control-<UTC time>.log`. The log holds every command with its
reason, exit status and output. Exit status: 0 pass, 1 fail, 2 refused.
`-I -B` stops Python from loading modules from the repository or leaving
root-owned cache files in it.

SHA-256 of the script described here:
`4445d4b0c73605e811c76977bfacba29d73392af67c700780a181162400123aa`

## 2. What the script tests

Both controls run the same steps on a fresh filesystem. Only step 3 differs.

| Step | Negative control | Positive control |
|---|---|---|
| 1. Write a baseline key and wait for its fsync | `WAITAOF` = 1 | `WAITAOF` = 1 |
| 2. Write directly to the device | accepted | accepted |
| 3. Switch the device table | to "pass all" | to "fail every write" |
| 4. Write directly to the device again | accepted | **refused with EIO** |
| 5. Write the record, `WAITAOF` on the same connection | 1 | **0** |
| 6. Read the record from Redis; write to the device again | present; accepted | present; **EIO** |
| 7. `SIGKILL` Redis, unmount, wait until nothing holds the device | same | same |
| 8. Return the device to "pass all", remount | same | same |
| 9. Search the AOF files on the device | record present | **record absent**, baseline present |
| 10. Restart Redis and read both keys | both present | **record gone**, baseline present |

Every line must match for a PASS. The negative control runs first; if it fails,
the positive control does not run.

**How arming is proved.** The last 1 MiB of the device is left outside the
filesystem. The script writes one 4 KiB block there with `O_DIRECT`, which
bypasses all caches. Armed means that the write fails and that, after the restore,
the block still holds its old content. The kernel's table listing is logged but
never used. The probe is outside the filesystem because a failed write *inside* it
could make ext4 read-only before the record is written.

**No `drop_caches`.** Phase 95 listed it as needed. The script instead waits until
the device's open count is 0 after the unmount, because the kernel discards a
device's cached pages with its last user. If that were wrong, the record would
survive in the positive control, which gives a FAIL and not a false PASS.

## 3. The privileged commands

`WORK` is a new private directory, `/var/tmp/aep-p96-<random>`. `LOOP` is the loop
device the kernel hands out. Every command names our own file, device, directory
or container, except `modprobe`.

| Command | What it does |
|---|---|
| `modprobe dm-flakey` | Loads the kernel's fault-injection target. Skipped if already loaded |
| `losetup --find --show --nooverlap WORK/backing.img` | Presents our 128 MiB file as a block device, on a free loop number |
| `dmsetup create aep-p96-flakey --table '0 262144 flakey LOOP 0 1 0'` | Puts the switchable device over that loop device, passing all I/O |
| `mkfs.ext4 -q -F -b 4096 -E ... /dev/mapper/aep-p96-flakey 32512` | **Formats our device.** 32512 blocks leaves the last 1 MiB free |
| `mount -t ext4 -o nodev,nosuid,errors=remount-ro /dev/mapper/aep-p96-flakey WORK/mnt` | Mounts it inside our own directory |
| `sync -f WORK/mnt` | Writes out our filesystem only |
| `dmsetup reload aep-p96-flakey --table '0 262144 flakey LOOP 0 0 1 1 error_writes'` | Stages the table that fails every write. The other table ends in `0 1 0` |
| `dmsetup suspend --nolockfs --noflush aep-p96-flakey` | Pauses the device for the swap, without writing out cached data |
| `dmsetup resume aep-p96-flakey` | Resumes it, which activates the staged table |
| `umount WORK/mnt` | Unmounts our filesystem |
| `dmsetup remove --retry aep-p96-flakey` | Removes our device |
| `losetup -d LOOP` | Detaches our file |
| `modprobe -r dm-flakey` | Unloads the target, only if the script loaded it |
| `dmsetup deps`, `info`, `table` | Read-only |
| `docker create`, `start`, `exec`, `kill`, `logs`, `inspect`, `rm -f` | Act on our own container `aep-p96-redis` only: the pinned image, never pulled, no network, not privileged. `docker ps` and `docker image inspect` are read-only |

The script itself, as root, also creates and deletes `WORK`, writes the probe
block to `/dev/mapper/aep-p96-flakey`, and creates the log, which it hands to the
owner of `.scratch`.

**Protection of real disks.** No device name can be passed in. Before the format and
before every mount, the script checks that our device rests on exactly one device,
that this is a loop device, and that the kernel reports our own file behind it.

**It refuses to start** without root, with any argument, with a missing tool or
image, with less than 1 GiB free, if `kernel.panic_on_warn` is set, or if anything
from an earlier run exists. In that last case it prints the removal commands.

**Cleanup** runs after success, failure, Ctrl-C, `SIGTERM` and a closed terminal. A
signal is acted on between commands, so the device is not left paused. Anything
left behind is named and turns the result into FAIL. `kill -9` or a VM restart
skips the cleanup.

**Expected side effects.** The kernel log will show I/O errors and ext4 errors for
one `dm-N` device during the positive control. This kernel has `panic_on_oops=1`, so
if the injected errors triggered a kernel bug, the whole WSL VM would restart. This
is unlikely, but save open work first.

## 4. How the script was checked without root

It was rehearsed with real Redis containers and a **simulated** device layer
(`.scratch/phase-96/rehearse.py`, not tracked). This tests the order of steps, the
verdicts and the cleanup. **It says nothing about `dm-flakey`, ext4 or whether the
real commands are accepted.** `WAITAOF` = 0 was also simulated here.

| Case | Result |
|---|---|
| Normal | PASS, nothing left behind (6 s) |
| Listing says armed, writes still pass | FAIL |
| Device drops writes but reports success | FAIL |
| The procedure itself loses data | FAIL, positive control not run |
| Ctrl-C after the record is written | FAIL, cleanup complete |
| `dmsetup suspend` fails | FAIL, cleanup complete |
| `dmsetup resume` fails | FAIL, leftovers named, no hanging `umount` |
| `umount` fails during cleanup | FAIL, leftovers named |
| Leftovers of an earlier run; no root; an argument | Refused |

A FAIL from the first real run may therefore be a script defect rather than a
finding about the fault. The log separates the two: `stopped:` means that a step
failed, and `(expected ...)` means that an observation differed.

## 5. The three recorded-blob failures

The check is right in all three cases. CI fails on them too.

### 5.1 Phase 9 and WS-6 predictions: the history was replaced

**Cause.** On 2026-11-24 at 13:37 UTC a force-push to `main` replaced the old
history (tip `2d2717fe`, 548 commits) with one "Initial commit", `5d9d24d`. The two
file trees are identical. Both predictions had been amended before that, so their
"first commit" now contains the amended text. The record still holds the hash of
the original text.

| Prediction | Original first commit | Its blob | Record |
|---|---|---|---|
| Phase 9 | `85e6c54a`, 2026-08-21 | `1196e8fc` | equal |
| WS-6 corrected | `4f31c42b`, 2026-09-08 | `4bd837d0` | equal |

Two independent confirmations:

* GitHub still holds the old commits, although no branch or tag reaches them.
* Removing only the added lines from today's files (Phase 9: lines 206-340; WS-6:
  173-199 and 244-320) gives exactly the recorded hashes. The edits were pure
  additions of 135 and 104 lines, as the check's `EDITED` notes say.

**Smallest honest fix: make the old history reachable again with one tag.** It
changes neither the check nor its record.

```
git fetch origin 2d2717feaf66870ebb09db786da7985793192e38
git tag pre-squash-history 2d2717feaf66870ebb09db786da7985793192e38
git push origin pre-squash-history
```

*Tested in a throwaway clone:* both failures disappear, and no new one appears.

**It also repairs a larger weakness.** Of the 32 cells marked "ok" today, 31 have
their prediction and their data in the same commit, so the check proves nothing
about their order. With the tag, all 31 show the real commits and still pass.

Before pushing the tag:

* **Decide whether the old history may be prominent.** The repository is public. The
  tag exposes 548 commit messages, 19 files that were later removed or moved, and one
  author e-mail address that is not in the current history. A pattern scan for common
  API-key and private-key formats found nothing; it is not a full audit.
* **Do not wait long.** GitHub may delete unreachable commits at any time. The
  `git fetch` and `git tag` lines alone already keep a local copy.
* Keep a name that does not start with `v`, because CI runs on `v*` tags.

**If the old history must stay hidden,** the alternative is a new, explicit ruling
in the check: accept a rewritten first commit only when removing the listed lines
gives the recorded hash, and still print that the history was rewritten. That
changes the check and leaves the 31 cells unproven, so it is second best.

**Do not run `--update-blobs`.** It would replace the original hashes with today's
and hide the finding.

### 5.2 Phase 63 (N5 pilot) prediction: never committed

**Cause.** Commit `49ee0cf` registered the cell, but its prediction file is still
untracked, so no blob could be recorded. No data exists for this cell: the N5 runs in
`.scratch/` are labelled dry runs with a scripted model.

**Smallest honest fix, in this order:**

1. Fill in the two placeholders in the file (line 87, model id; line 94, prompt
   commit). Filling them in after the commit would count as an edit and fail.
2. Commit the file, before any live call.
3. Add its entry to `reports/prereg-blobs.json` by hand, with `first` and `current`
   both set to the output of
   `git rev-parse HEAD:reports/phase-report-63-n5-pilot-prediction-2026-12-16.md`.

If the model is not chosen yet, this failure should stay. If the pilot is dropped,
remove its entry from `EXPECTED`, together with the test that requires it
(`experiments/agent/tests/test_prereg.py`).

## 6. For the new registration

* **Correction to phase 95.** It said that commit `8d485c0` is not in this
  repository, so the date of the phase-54 registration could not be shown. The
  commit is still on GitHub, dated 2026-09-24, with the same blob `7c190fc0`. The tag
  in 5.1 makes that date checkable again.
* **Replacing phase 54 needs two linked changes.** `EXPECTED` must point to the new
  file. The phase-54 blob is then "recorded but no longer pre-registers any cell",
  which the check reports as a failure. How to retire it openly should be decided
  when the new registration is written.
* The order of steps in Section 2 can go into the new registration, if the real run
  passes.

## 7. Checks

* `scripts/check_prereg_order.py`: exit 1, the same three failures as in phase 95.
  The script and its record are unchanged.
* `tests/test_prereg_order.py` and `tests/test_error_writes_mechanism.py`: 30 passed.
* The two standing test containers were not touched. No container of this phase
  remains.

Files added: this report, the prompt and `scripts/control_record_loss.py`.
