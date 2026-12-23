# Registration: detection when the intent record is destroyed (2026-12-22)

**This registration replaces phase 54.** It is written before any data exists for
this cell. It must be committed before the smoke run and before the collection.
After that commit it is not edited: a change goes in a new, dated file.

## 1. Phase 54 is retired

`prompts/phase-54-record-loss-restart-2026-09-24.md` stays in the repository,
unchanged. **It was never collected.** No run, partial run or smoke run of it
exists. It is retired because it cannot work as written (phase 95 report,
Section 4):

* Its restart leaves the filesystem mounted, so the kernel still holds the record
  and Redis reads it back. The record is not lost.
* The device's table listing names `error_writes` even when every write passes, so
  its first delivery check proves nothing.
* Its second and fourth checks need different keys: a write that Redis refused was
  never stored, so its absence after the restart shows nothing.
* The fault reaches about one execution in ten, so "300 executions" would have
  meant about 30.

The code written for it also never armed the device (phase 95 report, Section 5).

## 2. The question (unchanged)

> **Does detection survive a fault that destroys the pre-dispatch record, and is
> the barrier what makes the difference?**

*Detection* means no lost effect and no undetected duplicate. The *record* is the
intent that the protocol writes before it calls the provider.

## 3. What was already known when this was written

* The controls of phase 96 passed on this machine
  (`reports/raw/phase96-control-20261222T152606Z.log`): with the fault, `WAITAOF`
  reported failure and the record was gone; without it, the record survived.
* The harness was rehearsed with a **simulated** device. Its outcomes were seen and
  went in the predicted direction. They are not data: the simulation makes
  `WAITAOF` fail by construction.

The predicted result is therefore likely. The cell tests whether the whole
protocol behaves as those parts suggest, over 300 executions per arm.

## 4. Design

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
7. The filesystem is unmounted, which discards what the kernel held in memory. The
   device accepts writes again and the filesystem is mounted again.
8. Redis restarts from what is on the disk. Recovery runs until nothing is pending.
9. The outcome is read from Redis, and the applied effects from the ledger.

**Controls.** One execution per arm runs before the first pair and one after the
last, with the same steps and a device that keeps accepting writes. There the
record must survive. If a control fails, the collection stops. Controls are never
counted in an arm.

## 5. When an execution counts as exposed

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

## 6. Failed deliveries, exclusions and stopping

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
* **There is one collection.** If it stops or is interrupted, it is kept, reported
  and not resumed. Another one needs a new registration, committed first.

## 7. Prediction (unchanged)

> * `B3_INTENT_NO_BARRIER`: **lost effects strictly greater than 0** in 300
>   executions.
> * `AEP_FULL`: **0 lost effects** in 300 executions.

It comes from the model: `b3-no-barrier-restart.cfg` expects a lost effect, and
`aof-rewind.cfg` does not.

Also expected, as in phase 54: AEP-full sends no call and has no applied effect,
because the acknowledgment fails and it withholds.

**The prediction is refuted if either holds:**

1. **Any exposed AEP-full execution has a lost effect or an undetected duplicate.**
   One is enough. It may not be explained away as an instrument fault: Section 5
   has already decided that.
2. **B3 has no lost effect in its exposed executions.** If B3's true rate were only
   5%, the chance of seeing none in 300 would be 2 in 10 million.

## 8. Analysis

`scripts/analyse_record_loss.py`, committed with this file. Both metrics come
unchanged from `experiments/analyze.py`.

* Per arm: attempted and exposed executions, lost effects, undetected duplicates,
  applied effects, calls sent, final outcomes, lost effects per run, and every
  failed delivery.
* Lost-effect rates with a 95% Wilson interval. For a zero count, the one-sided 95%
  Wilson bound, which is 0.9% at 300. The executions of a run share a provider, so
  the per-run counts are reported too.
* No significance test. The prediction is about zero and non-zero counts.
* No timing result is taken from this cell, and it is not pooled with any other.

## 9. What the paper will say

Fixed now. *N* and *k* stand for the counts. Every version also states the number
of failed deliveries per arm and any effect lost in them, and that this is one
machine, one Redis version and a fault placed where it does the most harm, so
*k*/*N* is not a real-world rate.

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
effect that was applied.

**D. Not complete, and no AEP-full loss.**

> We attempted this cell and it did not complete: [reason, exposed and failed
> executions per arm]. The prediction remains untested.

No rate and no comparison is reported.

**In A, B and C** the paper replaces its present statements that the case is
untested: Section 6 (detection), and the appendix on the scope of the detection
result and on the cost of the barrier. The condition "the record stays readable"
stays in the claim in every case.

## 10. Every change from phase 54

The question, the arms, both metrics, the prediction, the number of runs and
executions, the fault type, the Redis settings, the provider class and the seed are
unchanged.

| # | Change | Reason |
|---|---|---|
| 1 | Every execution gets its own fault; before, one per run | After the first failed disk write Redis refuses new writes, so later executions could not write an intent |
| 2 | Every execution gets a new filesystem and Redis | Needed for change 1, and no damage carries over |
| 3 | Unmount and remount between kill and restart | Without it the record survives |
| 4 | The fault is switched on just before the intent write, and the protocol waits for it | Phase 54 did not name the point. Later or in parallel, the record could reach the disk first |
| 5 | Arming is proved by a refused write, not by the table listing | The listing looks the same when writes pass |
| 6 | One canary, accepted after the switch, that must disappear. The refused-write check on Redis is dropped | A refused key proves nothing by being absent. The direct write covers the refusal |
| 7 | New checks: baseline survives, record gone, ledger off the failing device | "Gone" must not mean "everything is gone", and the ledger is the reference |
| 8 | Controls without the fault, before and after | They show that the procedure alone does not lose the record |
| 9 | Exposure is judged per execution, not per run | Follows from change 1 |
| 10 | Failed deliveries are made up openly; before, the cell shrank | 300 exposed executions per arm are required. The stop limit stays at 10% |
| 11 | An AEP-full loss is always a result; before, "AEP > 0, B3 = 0" was an instrument fault | That rule could have hidden a failure of AEP |
| 12 | An undetected duplicate in AEP-full also refutes the prediction | The detection claim covers both |
| 13 | "Both 0" is a refutation, not void by default | Section 5 already requires that the record was destroyed |
| 14 | An unfinished cell is reported in the paper | The paper now says the cell has not been collected; that would no longer be true |
| 15 | Recovery runs after the restart, not during the whole run | Redis is down in between, and an intent is not due for recovery before the kill |
| 16 | Calls sent are counted at the connector | The harness reports a constant 1 for these two arms |
| 17 | Kill at least 3.0 s after the switch | Gives Redis time to meet a failed disk write in both arms |
| 18 | Provider faults are tied to the execution, not to the order of calls | AEP-full sends fewer calls, so the arms would otherwise meet different faults |
| 19 | No tier limit, and the results go to a new directory | Tiers belong to the matrix runner, which is not used. The old name stays with the retired registration |
| 20 | One-sided bound at zero: 0.9%, not 1.0% | Arithmetic |

## 11. What this cell cannot show

* That AEP keeps its record. The record is destroyed in both arms by design.
* How often this happens in practice.
* Anything about disks that lie about failed writes. The earlier write-loss cell
  covers those: there the acknowledgment succeeds and AEP-full does send the call.
* B3's loss rate can be close to the share of calls that take effect (about 95%),
  because an execution only counts if the record was destroyed.

## 12. Files

| | |
|---|---|
| Results | `reports/raw/record-loss-2026-12-22` (the date of this registration) |
| Harness | `experiments/record_loss.py` |
| Root part | `scripts/record_loss_device.py`, with `scripts/control_record_loss.py` unchanged |
| Analysis | `scripts/analyse_record_loss.py` |
| Issued prompt | `prompts/phase-97-record-loss-registration-2026-12-22.md` |
