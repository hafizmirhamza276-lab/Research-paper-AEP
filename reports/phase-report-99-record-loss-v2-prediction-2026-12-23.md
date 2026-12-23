# Registration: detection when the intent record is destroyed, second collection (2026-12-23)

**This registers a second collection of the phase 97 cell.** The first one was
stopped by a fault in the instrument. This file is written after the first
collection's results were seen and before any data of the second exists. It must be
committed before the smoke run and before the collection. After that commit it is not
edited: a change goes in a new, dated file.

The first registration, `reports/phase-report-97-record-loss-prediction-2026-12-22.md`,
stays as it is and still governs the first collection.

## 1. The first collection

It ran on 2026-12-23 from 02:59 to 03:01 local time, from commit `3711155`, and is in
`reports/raw/record-loss-2026-12-22`.

**Why it stopped.** After the fifth B3 execution the test device stayed open and could
not be removed. The registered rule then stops the collection. A system service had
started while the test filesystem was mounted and had received its own copy of the
mount. Unmounting did not reach that copy. The phase 99 report gives the evidence. The
service starts on a timer that knows nothing of the arm or the outcome.

**What was seen in it:**

| | AEP-full | B3 |
|---|---|---|
| Exposed executions | 10 | 4 |
| Lost effects | **0 of 10** | **3 of 4** |
| Undetected duplicates | 0 | 0 |
| Executions with an applied effect | 0 | 3 |
| Failed deliveries | 0 | 1, and 5 that never started (the analysis lists all 6) |

The B3 execution that failed had an applied effect. It has no final outcome, so it is
neither counted as lost nor as not lost. Both controls before the first pair passed.

**What happens to it.**

* Its data are kept, unchanged and in the repository.
* **They are not pooled with the second collection**, in any count, rate or interval.
* Its registered reading is "not complete, no claim". That does not change.
* The paper reports that it happened and what was seen (Section 9).

## 2. The question (unchanged)

> **Does detection survive a fault that destroys the pre-dispatch record, and is
> the barrier what makes the difference?**

*Detection* means no lost effect and no undetected duplicate. The *record* is the
intent that the protocol writes before it calls the provider.

## 3. What was already known when this was written

* Everything in Section 3 of the first registration.
* **The 14 exposed executions above, which went in the predicted direction.** The
  prediction is the one registered before them. It was not adjusted to them.
* The seed is the same, so the first pair of runs repeats the amounts and provider
  faults of those executions, and its result is largely known. A new seed would have
  been a choice made after seeing data, so it is kept.

The cell still tests what the first one was meant to test: whether this holds over 300
executions per arm.

## 4. Design (step 7 changed, the rest unchanged)

| | |
|---|---|
| Arms | `AEP_FULL` and `B3_INTENT_NO_BARRIER`, which is AEP without the `WAITAOF` wait. Paired |
| Size | 30 runs per arm, 10 executions per run: **300 exposed executions per arm** |
| Fault | `dm-flakey` `error_writes`: every write to the Redis disk fails with an I/O error |
| Provider | `NO_READBACK`, keying `CALLER_REFERENCE`, with the fault rates of the existing cells: 2 s delay, 15% timeouts (effect applied, no answer), 5% server errors (nothing applied) |
| Redis | 7.2.5, `appendfsync everysec` |
| Worker crash | none |
| Seed | 20260806. Each pair of runs derives its own seed from it |

Both runs of a pair have the same executions, amounts, provider faults, ports and
settings, and the same code. The seed fixes which arm goes first. **The arms differ
only in the barrier.** The analysis checks this on the recorded data and refuses to
report if it does not hold.

**The provider's ledger** is on the machine's main disk. The fault acts only on a
separate loop device. For every execution the harness records the devices under
the ledger, and checks during the fault that a write next to the ledger still
reaches the disk.

### One execution

Every execution has its own new filesystem, Redis container and fault.

1. Create the execution's state and a baseline key. `WAITAOF` must confirm them.
2. The protocol runs up to the point just before it writes the intent.
3. The device is switched to fail every write. The protocol waits until a direct
   write to the device has been refused.
4. A canary key is written to Redis, and must be accepted.
5. The protocol continues: it writes the intent and then waits for the barrier, or
   does not, depending on the arm.
6. When the protocol has returned or stopped with an error, and at least 3.0 s
   after the switch, Redis is killed with `SIGKILL`.
7. The filesystem is unmounted, and copies of the mount that other processes hold are
   detached (Section 1). **Nothing may hold the device open any more**, which discards
   what the kernel held in memory. The device accepts writes again and the filesystem
   is mounted again.
8. Redis restarts from what is on the disk. Recovery runs until nothing is pending.
9. The outcome is read from Redis, and the applied effects from the ledger.

**Controls.** One execution per arm runs before the first pair and one after the
last, with the same steps and a device that keeps accepting writes. There the
record must survive. If a control fails, the collection stops. Controls are never
counted in an arm.

## 5. When an execution counts as exposed (unchanged)

All of these must hold. The check sees neither the arm nor the outcome.

| Claim | Evidence |
|---|---|
| The fault was on | A direct write succeeds before the switch, fails right after it, and fails again just before the kill. After the restore, the block still holds what was written before the switch |
| There was a record to lose | Redis accepted the canary and the intent after the switch, and still held both just before the kill |
| Redis died and came back | Exit status 137, the same container, a new start time |
| Only the recent writes were lost | The baseline key is on the disk and in Redis after the restart |
| **The record was destroyed** | The canary and the intent are gone, both from the files on the disk and from Redis |
| The ledger was safe | Section 4 |

A missing observation counts as a failed check.

**What survives.** The protocol stores the encrypted request, tagged with the
intent's identifier, before it writes the intent. That entry can survive in both
arms. Recovery does not read it.

The harness also records which processes held a copy of the mount when the filesystem
was unmounted. This is for the reader. No check uses it.

## 6. Failed deliveries, exclusions and stopping (unchanged, except the last sentence)

* An execution that fails Section 5 is a **failed delivery**. This is the only
  reason to exclude an execution. The decision never uses the outcome.
* **A failed delivery is never silently replaced.** It stays in the data. It is
  reported by arm, with its reason and with whether its effect was applied or lost.
* It is made up openly: after the 30 pairs, extra pairs labeled `makeup` run until
  both arms have at least 300 exposed executions. Both arms repeat, so one can end
  above 300. **All exposed executions are analyzed.**
* **The collection stops** when an arm has more than 30 failed deliveries (10%,
  checked after each run), a control fails, the device cannot be removed, or the
  harness fails outside a single execution.
* **This registration covers one collection.** If it stops or is interrupted, it is
  kept, reported and not resumed. Another one needs a new registration, committed
  first, and the paper then reports all of them.

## 7. Prediction (unchanged)

> * `B3_INTENT_NO_BARRIER`: **lost effects strictly greater than 0** in 300
>   executions.
> * `AEP_FULL`: **0 lost effects** in 300 executions.

It comes from the model: `b3-no-barrier-restart.cfg` expects a lost effect, and
`aof-rewind.cfg` does not.

Also expected: AEP-full sends no call and has no applied effect, because the
acknowledgment fails and it withholds.

**The prediction is refuted if either holds:**

1. **Any exposed AEP-full execution has a lost effect or an undetected duplicate.**
   One is enough. It may not be explained away as an instrument fault: Section 5
   has already decided that.
2. **B3 has no lost effect in its exposed executions.** If B3's true rate were only
   5%, the chance of seeing none in 300 would be 2 in 10 million.

Only the second collection counts here. The 3 losses already seen in B3 cannot make the
prediction hold.

## 8. Analysis (unchanged)

`scripts/analyse_record_loss.py`. Only its description names the new directory. Both
metrics come unchanged from `experiments/analyze.py`.

* Per arm: attempted and exposed executions, lost effects, undetected duplicates,
  applied effects, calls sent, final outcomes, lost effects per run, and every
  failed delivery.
* Lost-effect rates with a 95% Wilson interval. For a zero count, the one-sided 95%
  Wilson bound, which is 0.9% at 300. The executions of a run share a provider, so
  the per-run counts are reported too.
* No significance test. The prediction is about zero and non-zero counts.
* No timing result is taken from this cell, and it is not pooled with any other.

## 9. What the paper will say

The four versions of the first registration apply, with one addition. **Every version
also says:**

> This is the second collection of this cell. The first was stopped by a fault in the
> test instrument after 10 exposed AEP-full and 4 exposed B3 executions, of which 0
> and 3 had lost an effect. Its data are not included.

As before, every version states the number of failed deliveries per arm and any effect
lost in them, and that this is one machine, one Redis version and a fault placed where
it does the most harm, so *k*/*N* is not a real-world rate.

**A. AEP-full 0, B3 more than 0: the prediction holds.**

> Under a fault that destroys the intent record, AEP-full lost no effect in N
> executions and B3 lost k of N. Under this fault, detection needs the barrier.
> AEP-full kept it by withholding: the acknowledgment failed and it sent no call.
> The barrier did not save the record.

The paper also says that AEP-full completed none of these calls. If AEP-full did
send calls, the paper gives that number and does not say that it withheld every
time.

**B. AEP-full more than 0: AEP's detection claim fails under this fault.**

> AEP-full lost k of N effects when its intent record was destroyed. Nothing in its
> records showed them, and no ambiguity was declared. Our detection claim does not
> hold under this fault, and our model predicted that it would.

* This goes in the abstract and the main text, not only in the appendix.
* The paper no longer says or implies that the barrier extends detection to record
  loss.
* If B3 also lost effects, the paper says that the barrier did not prevent the loss.
  If B3 lost none, it says that the result contradicts the model.
* An explanation found afterwards is labeled as found afterwards.
* This applies even if the collection stops early.

**C. Both 0: the prediction is refuted.**

> We predicted that B3 would lose effects when its record was destroyed. It lost
> none in N executions. We found no benefit of the barrier for detection under this
> fault.

The paper gives the number of effects that B3 applied, because B3 can only lose an
effect that was applied. It also says that the first collection had seen 3 losses in
B3, and that the two disagree.

**D. Not complete, and no AEP-full loss.**

> We attempted this cell twice and neither collection completed: [reason, exposed and
> failed executions per arm, for each]. The prediction remains untested.

No rate and no comparison is reported.

**In A, B and C** the paper replaces its present statements that the case is
untested: Section 6 (detection), and the appendix on the scope of the detection
result and on the cost of the barrier. The condition "the record stays readable"
stays in the claim in every case.

## 10. Every change since the first registration

**Unchanged:** the question, the arms, both metrics, the prediction, 30 runs of 10
executions per arm, the seed, the fault, the provider and its faults, Redis and its
settings, the hold time, every exposure check and its expected value, the 20 s limit for
the device to close, the stop limit, the make-up rule, the analysis, and
`scripts/control_record_loss.py`, whose hash is still checked before root runs it.

| # | Change | Reason |
|---|---|---|
| 1 | After unmounting, the empty mountpoint directory is removed and made again | It detaches copies of the mount in other mount namespaces. This is the fault that stopped the first collection |
| 2 | The same step before the device is removed | A copy made after the remount would block the removal |
| 3 | The step replaces `unmount` and extends `remove` in `scripts/record_loss_device.py`. The control script is not edited | The script whose controls passed stays the one that runs |
| 4 | The log and the evidence name the processes that held a copy | The first collection's log could not say what held the device. No check uses it |
| 5 | A `stress` mode repeats the device steps with a copy always present, and without the protocol | The smoke run is too short to meet the service by chance |
| 6 | New results directory, and scratch files under `.scratch/phase-99` | The first collection is frozen |
| 7 | Section 9 discloses the first collection in every version, and D covers two attempts | Otherwise the paper would hide a stopped collection |
| 8 | Entries for this cell in `scripts/check_prereg_order.py`, `reports/prereg-blobs.json` and `.gitignore` | Needed for a new registration and directory |

**Why change 1 does not weaken a check.** The device must still reach an open count of 0
within the same 20 s, or the execution fails as before. The step only removes an empty
directory that this run created. If a process really uses the filesystem, for example
has a file open on it, the count stays above 0 and the check still fails. The step is
the same for both arms and for the controls.

## 11. What this cell cannot show (unchanged)

* That AEP keeps its record. The record is destroyed in both arms by design.
* How often this happens in practice.
* Anything about disks that lie about failed writes. The earlier write-loss cell
  covers those: there the acknowledgment succeeds and AEP-full does send the call.
* B3's loss rate can be close to the share of calls that take effect (about 95%),
  because an execution only counts if the record was destroyed.

* Anything about the first collection. It stays incomplete.

## 12. Files

| | |
|---|---|
| Results | `reports/raw/record-loss-v2-2026-12-23` (the date of this registration) |
| First collection, not pooled | `reports/raw/record-loss-2026-12-22`, read in `reports/record-loss-analysis-2026-12-23.json` |
| Harness | `experiments/record_loss.py` |
| Root part | `scripts/record_loss_device.py`, with `scripts/control_record_loss.py` unchanged |
| Analysis | `scripts/analyse_record_loss.py` |
| Cause and fix | `reports/phase-report-99-record-loss-v2-2026-12-23.md` |
| Issued prompt | `prompts/phase-99-record-loss-v2-2026-12-23.md` |
