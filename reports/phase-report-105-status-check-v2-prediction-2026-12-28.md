# Registration: does a check of Redis's persistence status replace the barrier? Second attempt (2026-12-28)

**This registers a fourth collection of the record-loss cell. It repeats the third, which
stopped before its registered size.** It is written after the counts of the third were
seen, and before any data of the fourth exist. Section 3 gives those counts. It must be
committed before the smoke run and before the collection. After that commit it is not
edited: a change goes in a new, dated file.

The arms, question, size, seed, fault, prediction and analysis are those of
`reports/phase-report-104-status-check-prediction-2026-12-24.md`. Section 10 lists every
change. That registration and those of phases 97 and 99 stay as they are and still govern
their own collections. Nothing is pooled across the four.

## 1. The objection

In the second collection B3, which does not wait for the barrier, lost 282 of 300 effects
and AEP-full lost none of 300. The strongest objection is that B3 is too weak a
comparison:

> Redis reports persistence problems itself. A client that reads that status before each
> call, and sends nothing if it is bad, might do as well as `WAITAOF` and would not have
> to wait for an fsync.

## 2. The question

> **When the intent record is destroyed, does a check of Redis's own persistence status
> prevent lost effects as the barrier does?**

A *lost effect* is an effect in the provider's ledger with no confirmed or ambiguous
outcome in the caller's records. Metrics and definitions are those of phases 97 and 99.

## 3. What was already known when this was written

### The third collection, which this one repeats

`reports/raw/record-loss-v3-2026-12-24`, run from commit `9808718`. It started on
2026-12-24 at 11:52 UTC and stopped in round 28 of 30. Its registered reading is
`INCOMPLETE`, no claim. That does not change.

**What was seen in it:**

| | AEP-full | Status check | B3 |
|---|---|---|---|
| Exposed executions, of 300 registered | 270 | 270 | 280 |
| Lost effects | **0** | **254** | **263** |
| Undetected duplicates | 0 | 0 | 0 |
| Failed deliveries | 0 | 0 | 0 |

The check let the call through in all 270 executions. The three opening controls passed.
The closing controls never ran. The analysis also lists 10 AEP-full executions as failed
deliveries: they are the planned executions of the run in which the collection stopped,
and none of them started.

A smoke run before that collection also ran the check once on the failing device. Its
outcomes were not read for this registration.

**Why it stopped.** The computer is a laptop, and its lid was closed three times during
the collection. Windows logged each one, and the Linux machine did not run meanwhile:

| Lid closed (UTC) | Not running for | What it hit |
|---|---|---|
| 24 December, 12:43:33 | 8,368 s | AEP-full, round `r17`: after the protocol had ended, before recovery |
| 24 December, 15:27:45 | 862 s | B3, round `r25`: while the provider's answer was awaited |
| 24 December, 15:47:53 | 191,801 s in all, with short wake-ups | between two runs |

* **The collection went on after the first two.** After the third, the process that holds
  the test device had ended when the harness next asked it for a device, on 26 December at
  21:04:49 UTC. The computer was shut down seconds later.
* What ended that process was not recorded. The records fit only a stop signal that did
  not reach the harness. Which signal, and who sent it, is not known. **So the suspension
  is established, and that it caused the stop is likely but not shown.** The phase 105
  report gives the evidence.
* The lid and the shutdown know nothing of the arm or the outcome.

**Two executions ran across a suspension and count as exposed,** because no exposure check
looks at the clock: the AEP-full one lost nothing, the B3 one lost its effect. Without them
the counts are 0 of 269 and 262 of 279. The table above keeps them.

**What this means here:**

* **The prediction is no longer made blind.** It is the one registered before those 820
  executions, and it was not adjusted to them.
* The seed is the same, so the first 27 rounds, and B3's part of the 28th, repeat amounts,
  provider faults and arm orders already seen. The result is largely known. A new seed
  would have been a choice made after seeing data, so it is kept.
* What this collection adds is the registered size, both sets of controls, and no execution
  that ran across a suspension.
* The third collection's data are kept unchanged and are not pooled with this one, in any
  count, rate or interval.

### What was known before the third collection

The rest of this section is Section 3 of the phase 104 registration, unchanged. "This day"
is 24 December, and "the new arm" is the status check.

**The result is largely foreseeable, and this section says why.** The collection tests a
prediction that follows from Redis's source and from data already seen.

**From the Redis 7.2.5 source and documentation:**

| Fact | Where |
|---|---|
| `aof_last_write_status` is `err` if the last AOF `write` failed or the last background fsync failed. Otherwise it is `ok` | `server.c`, `genRedisInfoString` |
| Under `everysec`, an fsync starts only if the wall-clock second is later than that of the last one (`unixtime > aof_last_fsync`) | `aof.c`, `flushAppendOnlyFile` |
| A failed fsync sets the status when it ends. Until then a write that is only in the kernel's memory looks like any other | `bio.c`, `bioProcessBackgroundJobs` |
| **Redis refuses writes on the same two flags.** Once the status is `err`, the intent itself is refused, in every arm | `server.c`, `writeCommandsDeniedByDiskError` |
| The offset that has reached the disk (`fsynced_reploff`) is in no `INFO` field. `WAITAOF` answers from it | `server.c`, `replication.c` |

So the status can stop a call only if an fsync fails **between** the accepted intent and
the check. Before that, Redis refuses the intent and B3 is protected too. After that, the
call is gone.

**From the first two collections:**

* All their results: AEP-full 0 of 10 and 0 of 300 lost, B3 3 of 4 and 282 of 300.
* The status was `err` just before the kill, 3 to 5 s after the switch, in all 600
  exposed executions of the second collection. Redis does report this fault, later.
* After the intent, B3 writes a dispatch authorization to Redis. It was accepted in 300 of
  300 executions, so the status was still `ok` at that moment in all of them. The call
  followed 3 to 11 ms later.
* **The harness fixes the timing.** The baseline's own `WAITAOF` returns just after a new
  second has begun, and the calls went out 0.24 to 0.35 s into that second. No fsync was
  due before the next one. The cell therefore gives the check almost no chance of a lucky
  fsync. Section 4 says why this is kept, and Section 9 says it in the paper.

**From trying the check on this day**, on a plain Redis 7.2.5 container with no protocol
and no failing device:

* On a healthy disk it passed 20 of 20 times right after a write, while `WAITAOF` said in
  19 of them that the write was not on the disk. It took 1 to 4 ms.
* On a full disk, where the AOF `write` itself fails, it withheld.
* The unit tests run the arm against an in-memory stand-in whose status is scripted, once
  `ok` and once `err`. They show that both outcomes can be recorded.
* A rehearsal of the whole session with a simulated device follows this file. Its Redis
  never sees a failed write, so its status stays `ok` by construction. It tests the harness
  and says nothing about the result.

## 4. Design (unchanged)

| | |
|---|---|
| Arms | `AEP_FULL`, `B3_INTENT_NO_BARRIER` and `B3C_INTENT_STATUS_CHECK` |
| Size | 30 rounds. In each round every arm runs the same 10 executions: **300 exposed executions per arm**, 900 in all |
| Fault | `dm-flakey` `error_writes`: every write to the Redis disk fails with an I/O error |
| Provider | `NO_READBACK`, keying `CALLER_REFERENCE`, 2 s delay, 15% timeouts (effect applied, no answer), 5% server errors (nothing applied) |
| Redis | 7.2.5, `appendfsync everysec` |
| Worker crash | none |
| Seed | 20260806, as before. It fixes amounts, provider faults and the order of the arms in each round |

**AEP-full runs again** so that the barrier and the check face the same fault in the same
session. **B3 runs again** as the control that shows the fault costs effects here. Without
it, a zero for the check could not be told from a collection in which nothing could be
lost.

### The status-check arm

B3, with a check in the place of the barrier. It is meant to be the strongest check that
does not wait for a future fsync. It reads `INFO persistence` and **withholds the call if
any of these holds**:

| Condition | Meaning |
|---|---|
| `aof_last_write_status` is not `ok` | the last AOF write or background fsync failed |
| `aof_enabled` is not 1 | there is no AOF |
| `loading` or `async_loading` is not 0 | the data set is not complete |
| `aof_last_bgrewrite_status` is not `ok` | the last rewrite of the AOF failed |
| `rdb_last_bgsave_status` is not `ok` | the last snapshot failed |
| `aof_delayed_fsync` rose since the execution started | Redis stopped waiting for a slow fsync |
| a field is missing, or `INFO` fails | nothing is known |

Three things make it stronger than a single look at one field:

1. **It waits for work in flight.** While `aof_pending_bio_fsync` or `aof_buffer_length`
   is above 0 it asks again, up to the barrier's own limit of 2 s, and then withholds. An
   fsync that has started is therefore always waited for.
2. **It reads once more after that.** `INFO` reads the fsync status before it counts the
   pending jobs, so a single reply can miss a failure that lands between the two.
3. **It runs twice**, where the barrier runs and again right before the call.

**Not tested: a check that waits.** A client could wait for more than a second, so that
an fsync must have run, and then read the status. That would probably catch this fault. It
costs at least what `WAITAOF` costs and says less, because `WAITAOF` returns as soon as
this client's writes are on the disk. The objection is about a *cheaper* check, so this is
named in the paper and not run.

**Why the timing is kept.** Moving the fault to a random point of the second would mostly
add executions in which Redis refuses the intent in every arm. Those have no record to
lose and cannot separate the arms. It would also make this another cell.

### One execution (unchanged)

Every execution has its own new filesystem, Redis container and fault.

1. Create the execution's state and a baseline key. `WAITAOF` must confirm them.
2. The protocol runs up to the point just before it writes the intent.
3. The device is switched to fail every write. The protocol waits until a direct write to
   the device has been refused.
4. A canary key is written to Redis, and must be accepted.
5. The protocol goes on: it writes the intent and then waits for the barrier, checks the
   status, or does neither, depending on the arm.
6. When the protocol has returned or stopped with an error, and at least 3.0 s after the
   switch, Redis is killed with `SIGKILL`.
7. The filesystem is unmounted, copies of the mount are detached, and nothing may hold
   the device open. The device accepts writes again and is mounted again.
8. Redis restarts from what is on the disk. Recovery runs until nothing is pending.
9. The outcome is read from Redis, and the applied effects from the provider's ledger,
   which is on another disk.

**Controls.** One execution per arm runs before the first round and one after the last,
with a device that keeps accepting writes. There the record must survive. **The status
check must find no problem there.** Otherwise a check that always withholds would look
perfect. If a control fails, the collection stops. Controls are never counted.

## 5. When an execution counts as exposed (unchanged)

All of these must hold. The rule is given neither the arm nor the outcome.

| Claim | Evidence |
|---|---|
| The fault was on | A direct write succeeds before the switch, fails right after it, and fails again just before the kill. After the restore, the block still holds what was written before the switch |
| There was a record to lose | Redis accepted the canary and the intent after the switch, and still held both just before the kill |
| Redis died and came back | Exit status 137, the same container, a new start time |
| Only the recent writes were lost | The baseline key is on the disk and in Redis after the restart |
| **The record was destroyed** | The canary and the intent are gone, both from the files on the disk and from Redis |
| The ledger was safe | It is on another device, and a write next to it reached the disk during the fault |

A missing observation counts as a failed check. In the status-check arm, an execution in
which the check never ran is a failed delivery.

## 6. Failed deliveries, exclusions and stopping (one new stop)

* An execution that fails Section 5 is a **failed delivery**. This is the only reason to
  exclude one. The decision never uses the outcome.
* **None is silently replaced.** It stays in the data and is reported by arm, with its
  reason and with whether its effect was applied or lost.
* After the 30 rounds, extra rounds labeled `makeup` run until every arm has at least 300
  exposed executions. All arms repeat, and all exposed executions are analyzed.
* **The collection stops** when an arm has more than 30 failed deliveries (checked after
  each run), a control fails, the device cannot be removed, or the harness fails outside a
  single execution.
* **New: the collection also stops when the computer was suspended.** Before and after
  every execution, controls included, the harness compares the wall clock with the
  monotonic clock, which stands still during a suspension. If they have moved apart by more
  than 1 s, it stops before the next execution and records for how long and when.
  * The rule sees neither the arm nor the outcome.
  * A clock that is set by more than 1 s stops it too. The harness cannot tell the two
    apart, and says so.
  * Why 1 s: a jump of that size can make an fsync due between the intent and the call. In
    the three earlier collections the clocks moved apart by about 2 ms at most from one event to
    the next, except in the three suspensions, of which the shortest was 862 s.
  * An execution that ran across the suspension stays in the data and is judged by Section
    5 like any other. The collection is then not complete, so only rule 1 of Section 8 can
    still use it.
* **This registration covers one collection.** If it stops or is interrupted, it is kept,
  reported and not resumed. Another needs a new registration first.

## 7. Prediction (unchanged)

> * `AEP_FULL`: **0 lost effects** in 300 executions.
> * `B3_INTENT_NO_BARRIER`: **more than 0**.
> * `B3C_INTENT_STATUS_CHECK`: **more than 0**. The status check does not replace the
>   barrier under this fault.

**Expected in addition, and not part of the test:** the check passes in nearly every
execution, and the arm loses about as many effects as B3, which lost 282 of 300 with this
seed. Just before the kill Redis reports the problem in every execution.

**The prediction is refuted if any of these holds:**

1. **The status-check arm has no lost effect and no undetected duplicate.** The cheaper
   check then did as well as the barrier. If its true loss rate were only 5%, the chance of
   seeing none in 300 would be 2 in 10 million.
2. An exposed AEP-full execution has a lost effect or an undetected duplicate.
3. B3 has no lost effect.

Only this collection counts here. The losses already seen in the third cannot make the
prediction hold.

## 8. Analysis (unchanged)

`scripts/analyse_record_loss.py`, byte for byte the version that read the third
collection.

Both metrics come unchanged from
`experiments/analyze.py`. The first rule that applies gives the reading:

| # | If | Reading |
|---|---|---|
| 1 | AEP-full has a lost effect or an undetected duplicate, complete or not | `AEP_LOSES` |
| 2 | The collection is not complete | `INCOMPLETE` |
| 3 | B3 has no lost effect | `B3_LOSES_NOTHING` |
| 4 | The status check has no lost effect and no undetected duplicate | `CHECK_MATCHES_BARRIER` |
| 5 | Otherwise | `PREDICTION_HOLDS` |

* Per arm, as before: attempted and exposed executions, lost effects, undetected
  duplicates, applied effects, calls sent, outcomes, lost effects per run, failed
  deliveries. Rates have a 95% Wilson interval, and zero counts the one-sided 95% bound
  (0.9% at 300).
* For the status check: in how many executions it let the call through, withheld it after
  the intent, or withheld it right before the call; the fields that reported a problem; how
  many effects were lost although it passed; how often it waited for work in flight; its
  longest duration.
* For every arm: the status just before the kill, and how far into the second the calls
  went out. These two describe the cell. No reading uses them.
* **The arms are compared on the recorded data**, and the analysis refuses to report if
  they differ in more than this: B3 in the barrier object, the status check in the barrier
  object and in the connector that repeats the check.
* No significance test. No timing claim. `scripts/recount_record_loss.py` counts again from
  the raw files without this code.

## 9. What the paper will say

The five versions of phase 104 apply, with the stopped collection disclosed in each.

**Every version also says:**

> We added this arm after we had seen the results of AEP-full and B3, and after we had read
> in the Redis source when the status changes. It is a fourth collection of the cell, and we
> do not pool it with the others.

> It repeats a third collection that stopped before its registered size, after the computer
> it ran on had been suspended. That one had 270 exposed executions of AEP-full, 270 of the
> status check and 280 of B3, out of 300 each, and in them AEP-full lost 0 effects, the
> check 254 and B3 263. We had seen these counts when we registered the repeat. Its data are
> not included.

> The check reads every persistence field of Redis's `INFO`, waits for an fsync that is
> already running, and runs again right before the call. We did not test a check that waits
> for the next fsync. That costs at least as much as the barrier.

Every version gives the number of failed deliveries per arm and any effect lost in them,
and says that this is one machine, one Redis version and one fault at one point. The
numbers of the second collection stay in the paper as they are. *N*, *k* and *m* are the
counts of this collection.

**A. `PREDICTION_HOLDS`: the check loses effects.**

> Reading Redis's persistence status before the call did not replace the barrier. Under the
> same fault, B3 with this check lost k of N effects, B3 lost m of N, and AEP-full lost none
> of N. The status turns bad only after an fsync has failed. Under `everysec` the next one
> can be a second away, and until then a record that is only in memory looks healthy.

*And, because the harness fixes the timing:*

> In this cell no fsync was due between the intent and the call. One that fails in those
> few milliseconds would let the check stop the call. If Redis has reported the failure
> before that, it refuses the intent itself, and B3 sends nothing either.

* If the check withheld some calls, the paper gives that number and says that the check
  prevented some of the losses. It does not say that the check has no effect.
* "Detection needs the barrier" stays, with "under this fault", and names the check as
  tested and not sufficient.

**B. `CHECK_MATCHES_BARRIER`: the check does as well as the barrier.**

> A cheaper check did as well as the barrier under this fault. B3 with a check of Redis's
> persistence status lost none of N effects, like AEP-full, while B3 lost m of N. We
> predicted that it would lose effects. This cell gives no reason to prefer the barrier to
> the check.

* This goes where the record-loss result is, in the main text, and in the abstract if the
  abstract names that result.
* **The paper no longer says that detection needs the barrier under this fault**, in the
  section title or anywhere else. It says that detection needs the barrier *or* this check.
* It gives the number of calls that each of the two completed.
* It may say that the barrier confirms this client's own record and the status does not.
  That is a difference in what is guaranteed. The paper says that this cell did not show it
  to matter.
* An explanation found afterwards is labeled as found afterwards.
* It says that the stopped collection had seen 254 losses with the check, and that the two
  disagree.

**C. `AEP_LOSES`: AEP's detection claim fails under this fault.**

> In a fourth collection AEP-full lost k of N effects when its intent record was destroyed,
> after losing none of 300 in the second. Our detection claim does not hold under this
> fault, and our model predicted that it would.

* This goes in the abstract and the main text, also if the collection stopped early.
* The paper reports what the check did beside it, including if the check lost none.
* The collections are not averaged.

**D. `INCOMPLETE`.**

> We tried twice to test a cheaper check of Redis's persistence status and neither
> collection completed: [reason, exposed and failed executions per arm, for each]. Whether
> such a check would replace the barrier is untested.

Beyond the counts of the third collection above, no rate and no comparison is reported.
What the source says about the status may be described, as reading and not as a result.

**E. `B3_LOSES_NOTHING`.**

> In a fourth collection B3 lost none of N effects, against 282 of 300 in the second. The two
> disagree, and this collection cannot say whether a status check would replace the barrier.

The record-loss result of the second collection is then reported together with this
contradiction, in the main text. It says that the stopped collection had seen 263 losses in
B3.

## 10. Every change since the third collection

**Unchanged:** the question, the arms and the check, the metrics, 10 executions per run, 30
runs per arm, the seed, the fault, the provider and its faults, Redis and its settings, the
hold time, the controls, every exposure check and its expected value, the limit on failed
deliveries, the make-up rule, the prediction and what refutes it, and the readings.

**Byte for byte unchanged:** everything that root runs (`scripts/record_loss_device.py` and
`scripts/control_record_loss.py`), the check (`experiments/baselines/b3c_status_check.py`),
`scripts/analyse_record_loss.py` and `scripts/recount_record_loss.py`. The scratch files
therefore stay under `.scratch/phase-104`, and those scripts still name the third collection
in their descriptions.

| # | Change | Reason |
|---|---|---|
| 1 | The collection stops when the clocks show a suspension (Section 6) | The third went on after two, and two of its executions ran across one |
| 2 | The manifest has a list of clock jumps, `clock_jumps`, normally empty. A stop for another reason also names them | The third collection's status did not mention that the computer had been suspended |
| 3 | New registration and results directory | The third collection is frozen |
| 4 | Section 9 discloses the third collection in every version, "third" becomes "fourth", B and E name the contradiction, and D covers two attempts | Otherwise the paper would hide a stopped collection |
| 5 | Section 3 says what the third collection showed, and Section 7 that it does not count | The prediction is no longer blind |
| 6 | Entries in `scripts/check_prereg_order.py`, `reports/prereg-blobs.json` and `.gitignore`, and tests | Needed for a new registration and directory |

Changes 1 and 2 are in `experiments/record_loss.py`. They read two clocks between
executions and touch nothing inside one.

**Not part of the instrument:** the author keeps the computer awake, on mains power and with
its lid open. If that fails, change 1 stops the collection.

## 11. What this cell cannot show (unchanged, except the last point)

* That a status check is useless. It can see faults that last longer, and Redis itself stops
  accepting writes then.
* How often a fault falls into the gap between a write and its fsync.
* Anything about `appendfsync always`, where Redis exits when an fsync fails, about other
  Redis versions, or about disks that hide failed writes. There neither the status nor the
  acknowledgment sees the loss.
* That AEP keeps its record. It is destroyed in every arm by design.
* A real-world rate. B3's rate is close to the share of calls that take effect.
* Anything more about the third collection. It stays incomplete.

## 12. Files

| | |
|---|---|
| Results | `reports/raw/record-loss-v4-2026-12-28` (the date of this registration) |
| Repeated, not pooled | `reports/raw/record-loss-v3-2026-12-24`, read in `reports/record-loss-v3-analysis-2026-12-24.json` |
| Not pooled | `reports/raw/record-loss-2026-12-22`, `reports/raw/record-loss-v2-2026-12-23` |
| The check | `experiments/baselines/b3c_status_check.py` |
| Harness | `experiments/record_loss.py` |
| Root part | `scripts/record_loss_device.py`, `scripts/control_record_loss.py` |
| Analysis | `scripts/analyse_record_loss.py`, `scripts/recount_record_loss.py` |
| Report | `reports/phase-report-105-status-check-v2-2026-12-28.md` |
| Issued prompt | `prompts/phase-105-status-check-v2-2026-12-28.md` |
