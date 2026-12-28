# Registration: three baselines a skeptical reviewer asked for (2026-12-28)

**This registers two collections. No data of either exists.** It must be committed, with
the code, before the smoke run of cell A and before either collection. After that commit
it is not edited: a change goes in a new, dated file.

| | Cell A: record loss | Cell B: crash matrix |
|---|---|---|
| New | B3 on a Redis with `appendfsync always` | **B4c**: B4b that records a timeout as "unknown". **B4r**: B4 that reads back before it retries |
| Beside it | B3 on `everysec` | AEP-full |
| Data go to | `reports/raw/record-loss-v5-2026-12-28` | `experiments/results/reviewer-baselines-2026-12-28` |

Neither is pooled with an earlier collection. Section 9 fixes the paper text for every
result, including those that weaken our claims. The predicted results of both cells do.

**One rule of cell B was changed before registration, and we had seen data that made us
change it.** The harness now runs an AEP-full execution again that crashed before its intent
was written. We decided this before any data of this cell existed, but after seeing the
completion figures of the existing data. It can only raise the completion of our own system.
Section 4 gives the rule and why it is safe.

## 1. The objections

1. *"Under a fault that destroys the record, detection needs the barrier."* You showed
   this against a Redis that syncs once a second. Redis has a setting that syncs before
   every answer. Would B3 with that setting not do as well?
2. B4b loses effects because it writes "failed" when it does not know. Let it write
   "unknown". Is AEP then anything more than one word?
3. No baseline looks before it retries, although the provider can often answer. Is the
   comparison on those classes not unfair?

## 2. The questions

- **A.** When the disk refuses writes, does B3 lose effects on a Redis with
  `appendfsync always`?
- **B1.** Does B4c fail silently, and how often does it declare an ambiguity, compared
  with AEP-full?
- **B2.** Does B4r fail silently, on the classes where the provider can answer and on the
  one where it cannot?

A *silent failure* is an undetected duplicate or a lost effect, as `experiments/analyze.py`
defines them for the whole paper. An execution is *completed* if the ledger holds exactly
one effect and the system's own record says that it was applied.

## 3. What was already known when this was written

**Redis 7.2.5 with `appendfsync always`.** Read in its source, and seen in a throwaway
container in which `fdatasync` returned an I/O error (`tests/redis_fsync_failure_probe.py`):

- Redis writes and syncs the append-only file before it sends any answer of that round
  (`beforeSleep` in `server.c`, `flushAppendOnlyFile` in `aof.c`).
- If the write or the sync fails, it logs `Can't persist AOF for fsync error when the AOF
  fsync policy is 'always'` (or `Can't recover from AOF write error ...`) and exits with
  status 1. The client gets a broken connection and no answer.
- With `everysec`, the same fault left Redis running, the write was accepted, `WAITAOF`
  returned 0, and only then did the status turn to `err`.

So the prediction for A follows from the source. **Cell A mostly tests that our harness,
the real failing disk and Redis fit together as the source says.** That is why it is run:
the paper would otherwise state it without having seen it.

**B3 on `everysec` in this cell** lost 282 of 300 effects in each of the two complete
collections. The seed is the same again, so the amounts and provider faults repeat, and
another 282 would not be independent evidence.

**B4b in the matrix**, at the four crash points of Section 4. B4c differs from B4b only in
the word it records. Relabeling B4b's failures therefore already gives an estimate for B4c
(August and its replication gave the same counts; they share a seed):

| Of 120 executions | AUTH | POS-ONLY | NONE |
|---|---|---|---|
| B4b failed or timed out, so B4c would say "unknown" | 75 | 67 | 75 |
| of these, an effect existed | 69 | 64 | 67 |
| AEP-full declared ambiguous (old rule, 30 of 120 never started) | 0 | 3 | 70 |

**B4 in the matrix** at the same points duplicated undetected in 66, 72 and 69 of 120
(replication: 66, 69 and 69).

**Completion in the existing data** (`reports/completion-by-system-2026-12-28.json`), at the
same points, over 360 crashed executions: AEP-full 53.6%, B4 42.5%, B4b 39.7%. A quarter of
AEP-full's, all 90 that crashed before the intent, never started and were not run again. **All
existing results use this old rule. They stay as they are.**

**Outcomes seen while building.** A smoke run of cell B with *another seed* (18 runs, 36
executions, in `.scratch`), under the old rule but without the crash point it concerns, went
as predicted below: no silent failure in AEP-full or B4c, and two duplicates in B4r, both on
NONE. The tests of the new rule run AEP-full on AUTH without provider faults: 4 of 4
executions that had crashed before the intent were completed, each with one effect. A
rehearsal of cell A used a simulated disk and
killed Redis from outside, so it says nothing about the real result.

## 4. Design

### Cell A

The harness is that of the fourth collection: one new filesystem and Redis per execution,
a disk that refuses writes from just before the intent is written, a kill, a restart from
what the disk holds, recovery, and only then the outcome. The endpoint has no read-back.
No worker is killed.

**Does the same fault test the new arm?** The same disk fault, yes. The same event, no. In
the other arms the fault makes Redis hold an *accepted record that is not on disk*. With
`always` that state cannot arise from this fault, because Redis exits instead of
accepting. What is tested is the step before: does B3 send a call when its record was
refused in this way? The two arms do not differ in how well they survive a lost record,
and the paper must not say that they do.

Three differences follow, all fixed here:

1. **No canary in the new arm.** The harness writes a test key just before the intent. With
   `always` that key would end Redis, and the protocol would never be reached.
2. **Redis has usually ended by itself** when the harness comes to kill it. The harness
   then notes the exit status and Redis's last log lines instead.
3. **What Redis did with the intent does not decide whether an execution counts**
   (Section 5).

| | |
|---|---|
| Arms | `B3_INTENT_NO_BARRIER` (everysec), `B3_APPENDFSYNC_ALWAYS`. One code path; they differ in one Redis option |
| Size | 30 rounds × 10 executions = **300 exposed executions per arm**, plus one control without a fault per arm at the start and the end |
| Seed | 20260806. Both arms of a round have the same workload; the order within a round is drawn from the seed |
| Hold | Redis is killed no earlier than 3 s after the switch, in both arms |

AEP-full is not run again. It lost 0 of 300 in both complete collections. A sentence that
sets it beside the new arm must say that the two come from different sessions.

### Cell B

| | |
|---|---|
| Systems | `AEP_FULL`, `B4C_DURABLE_WORKFLOW_RECORDS_UNKNOWN`, `B4R_DURABLE_WORKFLOW_READBACK` |
| Crash points | the four that all systems have and at which every kill was delivered where the name says: `before_intent_write`, `mid_dispatch`, `after_response_before_resolution`, `after_resolution_before_barrier`; and crash-free |
| Classes | AUTH, POS-ONLY, NONE |
| Size | 3 runs × 10 executions per cell: **120 crashed and 30 crash-free executions per system and class**, 1,350 in all, in 135 runs |
| Seed | 20260806. As in the matrix, each cell has its own workload and faults derived from it. AEP-full's are therefore those of the matrix. At three of the four crash points its counts will largely repeat: it is here to run in the same session, not as new evidence. At `before_intent_write` they are new, because these 90 executions never ran in the matrix. B4c and B4r get new ones |
| AEP-full after a crash before the intent | **run again, once, after recovery** (below). Not so in the matrix |
| Everything else | as in the matrix: 15% timeouts, 5% server errors, 2 s delay, 2 workers |

**The rule for executions that never started.** B4c and B4r are run again after every crash.
In the matrix AEP-full never was, not even where it had written nothing and sent nothing.
That was a choice of our harness and not of the protocol, and it made AEP-full's completion
look worse than it need be. In this cell, once recovery has finished, the harness runs a
crashed AEP-full execution again if all of these hold:

1. the dead worker's lease has expired;
2. after that, the stored state exists, is readable and holds no intent;
3. the run log shows no call for this execution, and that it was started once.

It is run once more and not crashed again, as for the baselines. If it then times out, recovery
resolves it as usual. An execution that has an intent is never run again.

*Why this is safe here.* AEP-full sends no call before its intent is written and acknowledged
as durable. In this cell only workers are killed, and Redis keeps what it accepted. So no
intent means no call, and running it again cannot send a second one. A late write by the dead
worker would be refused, because its lease is gone. Condition 3 is the harness's evidence, not
the protocol's. If it contradicts condition 2, the protocol is broken. Then the execution is
*not* run again, and it counts as a silent failure if it had an effect.

*Where it would not be safe.* If the store can lose a record, a missing intent does not show
that no call was sent. The harness refuses the rule together with any fault of Redis, and for
B3, which does not wait for the disk. The paper must not state the rule without this condition.

**B4c** is B4b, with Maximum Attempts 1. Where B4b records `TIMED_OUT` or `FAILED`, B4c
records `UNKNOWN`, which counts as a declared ambiguity. It sends the same calls. A test
compares the two call by call.

**B4r** is B4, with unlimited attempts. It sends the same reference with every attempt. It
asks the provider before every attempt but the first, and once after the last. If the
provider confirms the effect, B4r records it and sends nothing. On any other answer it
sends again.

**Are they fair?**

- *B4c, yes.* A workflow can catch a timeout and record "unknown"; this needs no feature
  that the engine lacks.
- *B4r, yes, with one flattering condition.* It is built on B4 because B0 to B2 keep no
  record before the call, so after a crash they cannot tell a retry from a first attempt.
  The condition: this provider applies a call at once and always answers truthfully.
  Therefore "I cannot confirm it" on POS-ONLY really means "not applied" here, and sending
  again is safe. With a slow provider or a stale read-back it would not be, and B4r would
  duplicate. This cell cannot show that.
- *Not built:* a B4r that declares an ambiguity when the provider cannot answer. That is
  B4c with AEP's read-back rule, and it would no longer test the retry.

## 5. When an execution counts

**Cell A.** As registered before: the disk took writes before the switch, refused them
right after it and still at the end; the durable test value survived; the intent is
neither on the remounted disk nor in the restarted Redis; the ledger is on another disk.
For the new arm, **whether Redis accepted the intent and how it ended must be observed but
does not decide**. A rule that demanded "refused" would drop exactly the executions that
could refute the prediction. In a control without a fault, the new arm must accept the
intent, keep it, and be ended by our kill.

**Cell B.** Every execution of a run with a summary counts. Two things are noted from the
clocks and from Redis's identity alone: the computer slept during a run, or Redis was
replaced. Such runs stay in. The result is also given without them, and if a reading then
changes, there is no claim for that baseline. An AEP-full execution that was run again is one
execution, with all its effects from both attempts. The analysis refuses AEP-full runs that
were collected without the rule of Section 4.

## 6. Failed deliveries and stopping

**Cell A:** unchanged. A failed delivery is kept, counted and listed, and made up in a
labeled round. More than 30 in an arm, a failed control, or a suspended computer stops
the collection. It is then reported as it is.

**Cell B:** a run that fails has no summary. The same command fills such gaps and never
repeats a run that has one. An undetected duplicate in AEP-full stops the collection.

## 7. The predictions

**A. B3 with `always` loses no effect (0 of 300) and sends no call. Redis accepts no
intent and exits with status 1 every time. B3 with `everysec` loses at least one, near 282.**
Reason: Section 3. *Refuted by* one lost effect or undetected duplicate in the new arm.

**B1. B4c has no silent failure on any class. It declares more ambiguities than AEP-full on
AUTH and POS-ONLY together**: about 140 of 240, against about 5. On NONE we expect about 75 of
120 for each. Reason: it sends at most once, and it says "unknown" exactly where B4b says
"failed". For AEP-full these are the 3 and 70 of Section 3, plus the timeouts among the
executions that now run again (5% of 30 on POS-ONLY and 15% of 30 on NONE, as in its
executions that were not crashed). *Refuted by* one silent failure, or by a share of
ambiguities on AUTH and POS-ONLY that is not above AEP-full's.

**B2. B4r has no silent failure on AUTH and POS-ONLY and duplicates undetected on NONE**, in
roughly 55 to 80 of 120. Reason: where the provider confirms the effect, B4r does not send
again; where it cannot, B4r is B4. *Refuted by* one silent failure on AUTH or POS-ONLY, or
by none on NONE.

**Completion, crashed** (no reading depends on it):

| | AUTH | POS-ONLY | NONE | All |
|---|---|---|---|---|
| AEP-full | 95% | 96% | 38% | about 76% (54% under the old rule) |
| B4r | 98% | 98% | 42% | about 80% |
| B4c | | | | about 40% |

AEP-full's are its counts from the matrix, plus 30 executions per class that complete as often
as those that were not crashed (94%, 95% and 84%). **We expect B4r slightly above AEP-full, and
would not be surprised by the opposite:** the gap is about as wide as the 95% interval of one
share at 360 executions (4 points either way). Before the change of the rule we had predicted
80% against 54%.

## 8. The analysis

`scripts/analyse_record_loss_always.py` and `scripts/analyse_reviewer_baselines.py`, both
committed with this file. No significance test. Rates come with 95% Wilson intervals. For
a zero the one-sided 95% bound is 0.9% at 300 executions, 2.2% at 120 and 0.7% at 360.
`scripts/recount_record_loss.py` recounts cell A without the analysis code. The first rule
that applies gives the reading.

**Cell A**

| Reading | When |
|---|---|
| `ALWAYS_LOSES` | the new arm has a silent failure, complete or not |
| `INCOMPLETE` | fewer than 300 exposed in an arm, or stopped |
| `CONTROL_LOSES_NOTHING` | B3 on `everysec` lost nothing |
| `PREDICTION_HOLDS` | the new arm has no silent failure; in every exposed execution Redis took no intent, B3 sent nothing, and Redis exited with status 1 and named the failed write or sync |
| `NO_LOSS_FOR_ANOTHER_REASON` | no silent failure, but not in that way every time |

**Cell B, crashed executions.** B4c and B4r get one reading each.

| Reading | When |
|---|---|
| `AEP_FAILS` | AEP-full has a silent failure, complete or not |
| `INCOMPLETE` | a cell is short |
| `B4C_FAILS_SILENTLY` | B4c has a silent failure on any class |
| `B4C_DETECTS_BUT_ASKS_MORE` | none, and on AUTH and POS-ONLY together its interval for declared ambiguity lies wholly above AEP-full's |
| `B4C_AS_GOOD_AS_AEP` | none, and it does not |
| `B4R_FAILS_ALTHOUGH_IT_ASKS` | B4r has a silent failure on AUTH or POS-ONLY |
| `B4R_FAILS_ONLY_WITHOUT_AN_ANSWER` | none there, at least one on NONE |
| `B4R_NEVER_FAILS_SILENTLY` | none on any class |

Crash-free executions, and completion in both conditions, are reported for every system and
class and decide no reading. Also reported: how many AEP-full executions were run again (90
are expected), and its completion if these are counted as not completed, as in the matrix.

## 9. The paper text for every result

Numbers in brackets come from the analysis. No text may be softened after the data are seen.
Where a reading does not decide which system has the larger number, the text gives both
numbers and does not say which is larger.

### Cell A

**`PREDICTION_HOLDS`. This weakens a claim in C1 and in Section 6.** The heading "Under a
fault that destroys the record, detection needs the barrier" and the same sentence in C1
become: *"Under a fault that destroys the record, detection needs a record that is on disk
before the call."* Added:

> The barrier is one way to get such a record. Redis's `appendfsync always` is another.
> With it, B3 lost [0] of [300] effects under the same fault, because Redis exited instead
> of accepting the intent and B3 sent nothing. On `everysec`, B3 lost [n] of [300] in the
> same session. The two ways differ in scope: `WAITAOF` waits for one record, while `always`
> syncs every write of every client and, when the disk fails, ends Redis for all of them.
> In our crash-free cells, which are separate sessions, the median step took 2.09 s for B3
> with `always` and 4.01 s for AEP-full with `everysec`.

The last sentence is required: it says that the alternative was cheaper here.

**`NO_LOSS_FOR_ANOTHER_REASON`.** The same change to the claim, and the executions that did not
go as registered are described. The words from "because Redis exited" to the end of that
sentence are not used.

**`ALWAYS_LOSES`.** *"With `appendfsync always`, B3 still failed silently in [n] of [300]
executions under this fault: [l] lost effects and [d] undetected duplicates. The setting does
not replace the barrier here."* This contradicts our prediction. The paper says so and gives
the mechanism, or says that we do not know it. It would support our claim, so the executions
are checked by hand before it is printed.

**`CONTROL_LOSES_NOTHING`, `INCOMPLETE`.** No claim. The appendix gives the counts and the
reason. The sentence that the cell "says nothing about `appendfsync always`" stays, with
Redis's documented behavior beside it.

### Cell B: B4c

**`B4C_DETECTS_BUT_ASKS_MORE`. This weakens the trilemma argument.** The caption of the
trilemma table now says that "what distinguishes AEP is an outcome class in which it can
decline to decide". That goes. New:

> Declining to decide is not what sets AEP apart. A durable workflow with one attempt that
> records a timeout as unknown (B4c) had no silent failure in [360] crashed executions
> either. What it lacks is the resolution: on AUTH and POS-ONLY it declared [n]% of
> executions ambiguous, AEP-full [m]%. On NONE, where the provider cannot answer, B4c
> declared [p]% and AEP-full [q]%.

B4c gets a row in the outcomes table and the trilemma table: no, no, yes. The appendix
sentence that B4b "has no outcome class in which the engine can say that it does not know"
becomes "B4b as documented does not say that it does not know; B4c shows that it could".

**`B4C_AS_GOOD_AS_AEP`. The strongest result against us.**

> In this fault model a durable workflow with one attempt that records a timeout as unknown
> had no silent failure either. On AUTH and POS-ONLY it declared [n]% of executions
> ambiguous and AEP-full [m]% (95% intervals [..] and [..]), so its share was not clearly
> higher. In these two respects we found no advantage of AEP-full over it. We did not
> compare them under a fault of the store.

It goes in the abstract and in C1, not only in the appendix.

**`B4C_FAILS_SILENTLY`.** *"Recording a timeout as unknown was not enough: B4c still had [n]
silent failures."* With the mechanism, after the executions are checked by hand.

### Cell B: B4r

**`B4R_FAILS_ONLY_WITHOUT_AN_ANSWER`. This weakens our comparison on two of three classes.**
The sentence in Section 6 that no baseline queries the endpoint and that "we did not run one"
is replaced:

> A baseline that looks before it retries (B4r) had no silent failure on AUTH and POS-ONLY.
> There AEP-full shows no advantage in detection. On these two classes B4r completed [a]% of
> crashed executions and AEP-full [b]%; on NONE, [c]% and [d]%. On NONE B4r duplicated an
> effect undetected in [n] of [120] executions and lost one in [k]; AEP-full did neither.
> Our provider applies calls at once and answers truthfully. That favors B4r: on POS-ONLY
> it sends again when the provider cannot confirm the first call, which is safe only under
> that condition. AEP-full declares an ambiguity there.

**`B4R_NEVER_FAILS_SILENTLY`.** In the abstract, in C1 and in Section 6:

> A baseline that looks before it retries (B4r) had no silent failure on any class. In this
> fault model AEP-full shows no advantage in detection over it. B4r completed [a]% of
> crashed executions and AEP-full [b]%.

Section 6 adds the numbers per class and the last three sentences of the text above.

**`B4R_FAILS_ALTHOUGH_IT_ASKS`.** *"Reading back before the retry did not prevent [n] silent
failures on AUTH and POS-ONLY."* With the mechanism, after the executions are checked by hand.

### Cell B: both

**`AEP_FAILS`.** *"AEP-full had [n] silent failures in the crash matrix."* C1's detection claim
is withdrawn for this fault model until the cause is found. The executions are printed.

**`INCOMPLETE`.** No claim. The present text stays, with the counts and the reason.

**In every version of cell B** the paper also gives completion for all three systems, per class,
crashed and crash-free, with 95% intervals. It names no system as the better one in completion.
It says that this is a later session, not pooled with the matrix, and it adds:

> In this cell, unlike in the matrix, an AEP-full execution that crashed before its intent
> was written was run again after recovery ([90] of [360] crashed ones). This is safe when
> only workers fail: without an intent, no call was sent. It would not be safe if the store
> could lose the intent. We made this change before collecting the cell, after seeing
> completion in the earlier data. AEP-full completed [b]% of its crashed executions; under
> the matrix's rule it would have been [e]%.

Under `AEP_FAILS`, the sentence that starts "This is safe" is left out if a call was sent
without an intent.

Wherever the paper gives completion from the existing data, it says that AEP-full and B3
executions that crashed before the intent were never run again there.

## 10. What changed in the code

- `experiments/baselines/`: the two systems. B4 and B4b send and record what they did
  before; their tests are unchanged and pass.
- `experiments/harness/runner.py`, `config.py`, `worker.py` and `experiments/run_matrix.py`: the
  rule for executions that never started, as a run setting that is off by default. When off it
  is absent from the configuration, so earlier runs keep their digests. It changes no seed.
- `experiments/record_loss.py`: the second Redis setting, and the three differences of
  Section 4. With `everysec`, the command that starts Redis and the rule for what counts
  are those of the fourth collection. The root part is unchanged.
- `scripts/analyse_record_loss.py` still reads the four earlier collections exactly as they
  were reported. A test compares all four.

## 11. What these cells cannot show

- **A:** anything about storage that reports a sync which did not happen. There `always` and
  `WAITAOF` are both blind. Nor other Redis versions, `no-appendfsync-on-rewrite yes` (with
  which `always` skips syncs during a rewrite), the cost of `always` under load, or a crash
  of the worker.
- **B:** how B4r does with stale or late read-backs. How any of these systems does when the
  store fails, where the rule for executions that never started would not be safe. Real failure
  rates: every execution is made to crash.
- **Neither** compares AEP with a tuned product. B4c and B4r are variants of our own model of
  a durable workflow.
- **The predictions are not blind.** A follows from Redis's source and B1 from relabeled data.

## 12. Files

| | |
|---|---|
| Harness | `experiments/record_loss.py`, `scripts/run_reviewer_baselines.py`, `experiments/run_matrix.py`, `experiments/harness/` (`runner.py`, `config.py`, `worker.py`) |
| Root part, unchanged | `scripts/record_loss_device.py`, `scripts/control_record_loss.py` |
| Baselines | `experiments/baselines/b4_durable_workflow.py`, `contract.py`, `common.py`, `crash_points.py` |
| Analysis | `scripts/analyse_record_loss_always.py`, `scripts/recount_record_loss.py`, `scripts/analyse_reviewer_baselines.py`, `scripts/completion_by_system.py` |
| Tests | `tests/test_record_loss_always.py`, `tests/test_record_loss.py`, `tests/test_reviewer_baselines.py`, `tests/test_rerun_never_started.py`, `experiments/baselines/tests/test_b4_variants.py` |
| Run by hand | `tests/record_loss_simulation.py` (rehearsal), `tests/redis_fsync_failure_probe.py` |
| Existing-data tables | `reports/completion-by-system-2026-12-28.json` |
| Task | `prompts/phase-107-reviewer-baselines-2026-12-28.md` |
