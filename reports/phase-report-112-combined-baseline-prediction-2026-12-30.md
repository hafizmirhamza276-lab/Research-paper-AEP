# Registration: B4c and B4r put together, beside AEP-full (2026-12-30)

**This registers one collection. No data of it exists.** It must be committed, with the code,
before the collection. After that commit it is not edited: a change goes in a new, dated file.

| | Part `prompt` | Part `faulty` |
|---|---|---|
| Read-back | prompt and truthful, as in all crash cells so far | an applied call shows after 10 s, or after 60 s, or 30% of the answers omit the newest call |
| Systems | AEP-full, B4c, B4r, **B4cr** | AEP-full, B4r, **B4cr** |
| Data go to | `experiments/results/combined-baseline-2026-12-30/prompt` | `.../faulty` |

**We expect this cell to count against AEP-full.** With a truthful read-back we predict no
advantage over B4cr. With a late or stale one we predict that AEP-full fails silently, and more
often than B4cr. Section 7 says which of this follows from the design alone. Most of it does.

## 1. The objection

The paper says that AEP combines declaring an unknown outcome with looking before a retry, and:
*"We did not build a workflow with both and claim no advantage over one."* A reviewer will ask for
that workflow. The paper also says that its provider applies calls at once and answers truthfully,
and that AEP is for the case where this cannot be relied on. No crash cell has tested that.

## 2. The questions

- **Q1.** With a prompt and truthful read-back, does B4cr fail silently, and does it declare more
  executions ambiguous than AEP-full?
- **Q2.** With a late or stale read-back, which of the two fails silently, how often, and how?

## 3. The combined baseline, B4cr

B4cr has B4's history, replay, lease and durable writes. It sends one stable reference with every
call. When the outcome of a call is not known:

| The provider says | B4cr |
|---|---|
| applied | records it and sends nothing |
| not applied (AUTH only), and 20 s have passed since the call was recorded | sends again, at most 3 calls per run of the activity |
| applied more than once | records "unknown" |
| cannot say, or does not answer | asks again, at most 8 times and for at most 120 s, then records "unknown" |
| nothing, because it has no read-back (NONE) | records "unknown" at once |

After a *second* call was accepted it looks once more. Unless it then sees exactly one effect, it
records "unknown", under a word of its own (`UNKNOWN_AFTER_RESEND`). We call this the **last look**.

### Every choice that could favor a side

| # | Choice | Favors |
|---|---|---|
| 1 | "Not applied" is believed only after client timeout + settlement lag + buffer = 20 s, from the same policy object as AEP-full's. B4r believes it at once | B4cr, against a version without it. Equal to AEP-full |
| 2 | B4cr also asks before the 20 s are over, and then accepts only "applied" | B4cr: one more chance to see the effect |
| 3 | It sends again after a proven absence. AEP-full never does | B4cr in completion. AEP-full in effects applied twice |
| 4 | The last look. B4c, B4r and AEP-full have nothing like it | **B4cr, strongly**, when the read-back misleads. Every result is also given without it |
| 5 | On POS-ONLY it does not send again when the provider cannot say. B4r does, which is safe with *our* provider in part `prompt` | AEP-full in completion there; B4cr in part `faulty` |
| 6 | Two visible effects are recorded as "unknown". B4r records "applied" | B4cr. AEP-full does the same |
| 7 | One "not applied" after 20 s is enough. Asking twice would help against stale answers, not against late ones | Neither: AEP-full does the same. A version that asks twice was not built |
| 8 | The 120 s count from the 20 s mark. AEP-full's count from the end of the last worker, so it can ask a little longer | AEP-full, slightly |
| 9 | One record with a time for every call, and a lease renewed while waiting. B4r has neither | B4cr, against B4r |
| 10 | B4cr waits inside the worker, AEP-full in a separate process. The time this costs is not an outcome here | B4cr |
| 11 | Each execution is crashed once at most, and never while a system waits or asks. B4cr is at work longer | B4cr |
| 12 | Redis does not fail. B4cr's history is not fenced, AEP-full's state is | B4cr. Not tested |
| 13 | The settlement lag is 0 for all, also when the read-back is 60 s late. A correct value of 60 s would protect AEP-full and B4cr alike | Neither. It is the case of an endpoint declared wrongly |
| 14 | An AEP-full execution that never started is run again, as in phase 107 and under its conditions | AEP-full, against the matrix. The others are always run again |

## 4. Design

| | `prompt` | `faulty`, for each of three faults |
|---|---|---|
| Classes | AUTH, POS-ONLY, NONE | AUTH, POS-ONLY |
| Crash points | `before_intent_write`, `mid_dispatch`, `after_response_before_resolution`, `after_resolution_before_barrier`; and crash-free | `mid_dispatch`, `after_response_before_resolution`; and crash-free |
| Size per system and class | 120 crashed, 30 crash-free | 60 crashed, 30 crash-free |
| Runs of 10 executions | 180 | 162 |

**342 runs, 3,420 executions. Seed 20261230**, which no earlier cell used. Each cell has its own
workload and faults derived from it, so systems are compared by rates and not in pairs. Two
workers; 15% timeouts, 5% server errors and a 2 s delay, as in the matrix.

**The three faults** (`rb-delay10`, `rb-delay60`, `rb-stale30`):

- *Late.* An applied call can be found only 10 s or 60 s after it was applied. AEP-full first asks
  after 20 s, and after a crash once the dead worker's lease of 25 s is gone. One delay is on
  each side of that.
- *Stale.* Each answer omits the newest applied call with probability 0.3, drawn for each answer.
- Until a call shows, AUTH says "not applied" and POS-ONLY "cannot say". A fault can hide an
  effect. It never invents one. The provider logs what it hid.

**Left out, and why.** NONE under a fault, because nobody can ask there. B4c under a fault, because
it never asks: its results cannot depend on the read-back. The other two shared crash points under
a fault, because there the call was either not sent or is on record.

## 5. When an execution counts

Every execution of a run with a summary counts. An AEP-full execution that was run again is one
execution, with all its effects. If the computer slept or Redis was replaced during a run, the run
stays in; the readings are also given without it, and where one then changes there is no claim.
The three faults are not pooled with one another, with `prompt`, or with any earlier collection.

A run that fails has no summary. The same command fills such gaps and never repeats a run that has
one. **An undetected duplicate in AEP-full stops the collection**, as before. A lost effect in
AEP-full does not: in part `faulty` it is expected.

## 6. Outcomes and analysis

`scripts/analyse_combined_baseline.py`, committed with this file. For each system, class and
condition, crashed and crash-free:

- **Silent failures**: undetected duplicates plus lost effects, as `experiments/analyze.py`
  defines them for the whole paper. A lost effect is one that the record denies or does not mention.
- **Duplicates**: executions with more than one effect, *whether declared or not*.
- **Declared ambiguity**, which includes AEP-full intents still open at the end of a run.
- **Completion**: exactly one effect, recorded as applied.
- In part `faulty`: how many executions met a misleading answer, and what became of them.

No significance test. Rates have 95% Wilson intervals, which treat executions as independent. One
rate is *clearly higher* if the two intervals do not overlap. A zero means at most 0.7% of 360, or
1.5% of 180 (one-sided 95%).

The first rule that applies gives the reading. **Part `prompt`, the 360 crashed executions:**

| Reading | When |
|---|---|
| `AEP_FAILS` | AEP-full has a silent failure, complete or not |
| `INCOMPLETE` | a cell is short |
| `COMBINED_FAILS_SILENTLY` | B4cr has a silent failure |
| `COMBINED_ASKS_MORE` | none, and B4cr declares clearly more ambiguous |
| `COMBINED_MATCHES_AEP` | none, and it does not |

**Part `faulty`, one reading per fault, the 180 executions of both classes, crashed or not:**

| Reading | When |
|---|---|
| `INCOMPLETE` | a cell is short |
| `FAULT_NOT_DELIVERED` | 60 s, stale: AEP-full or B4cr met no misleading answer. 10 s: neither B4r nor B4cr did |
| `NEITHER_FAILS`, `ONLY_COMBINED_FAILS`, `ONLY_AEP_FAILS` | as named, by silent failures |
| `AEP_FAILS_MORE`, `COMBINED_FAILS_MORE` | both do, one clearly more often |
| `BOTH_FAIL` | both do, neither clearly more often |

Each reading is also given for B4cr *without its last look*, by counting `UNKNOWN_AFTER_RESEND` as
"applied". The last look sends nothing, so this is exactly what that version would have recorded.
B4c and B4r get no reading of their own. Their numbers are reported.

## 7. The predictions

From `scripts/predict_combined_baseline.py`, which applies the rules above to random timeouts and
errors. It runs no system.

**`prompt`: `COMBINED_MATCHES_AEP`.** *Refuted by* any other reading.

| Of 360 crashed | Silent | Declared ambiguous | Completed |
|---|---|---|---|
| AEP-full | 0 | about 78 (72 of them on NONE) | about 276 |
| B4cr | 0 | about 78 (72 on NONE) | about 282: it sends again where AUTH proves absence |
| B4c | 0 | about 216 | about 144 |
| B4r | about 66 duplicates, all on NONE | 0 | about 290 |

**`faulty`:**

| Of 180 | Reading expected | AEP-full silent | B4cr silent | B4cr duplicated, declared or not | B4cr silent without the last look |
|---|---|---|---|---|---|
| 10 s late | `NEITHER_FAILS` | 0 | 0 | 0 | 0 |
| 60 s late | `AEP_FAILS_MORE` (89%) or `ONLY_AEP_FAILS` (11%) | about 61 (57 to 66) | about 2 (0 to 5) | about 62 | about 62 |
| 30% stale | `AEP_FAILS_MORE` (53%) or `BOTH_FAIL` (46%) | about 18 (11 to 26) | about 5 (1 to 10) | about 17 | about 15 |

All of AEP-full's failures are effects recorded as not applied, on AUTH. All of B4cr's are effects
applied twice or more. AEP-full applies no effect twice. B4r duplicates undetected in all three, on
both classes: 10 s late, about 9 of 180, after timeouts, because it asks too early; more in the
others. *Refuted by* a silent failure of either system at 10 s, no silent failure of AEP-full at
60 s or with stale answers, or a silent failure of either on POS-ONLY.

### What counts against AEP

- **`COMBINED_MATCHES_AEP`**: what AEP does in this fault model, a careful engineer gets from a
  durable workflow with two additions.
- **`ONLY_AEP_FAILS`, `AEP_FAILS_MORE`**: where the read-back misleads, AEP-full is the worse of the
  two at its own claim, which is to make failures visible.
- **`BOTH_FAIL`, `NEITHER_FAILS`**: no advantage in detection.
- **`AEP_FAILS`**: the detection claim is false.

Only `COMBINED_FAILS_SILENTLY`, `COMBINED_ASKS_MORE`, `ONLY_COMBINED_FAILS` and
`COMBINED_FAILS_MORE` would favor AEP-full. We predict none of them. A further point for AEP-full,
that it never applies an effect twice, will be reported and follows from its design.

### What follows from the design, and is therefore not informative

| Result | Why it could hardly be otherwise |
|---|---|
| AEP-full applies no effect twice | It sends one call per execution |
| B4cr equals B4c on NONE | It cannot ask, so the same rule applies |
| No silent failure of B4cr in `prompt` | It sends again only after a truthful "not applied", and otherwise says "unknown" |
| Nobody but B4r fails at 10 s | AEP-full and B4cr do not believe "not applied" before 20 s |
| AEP-full loses effects at 60 s | It believes a "not applied" that is not yet true. The count is the number of applied calls whose answer was lost |
| About 30% of such calls are lost with stale answers | It asks once, and 0.3 is our setting |
| No silent failure on POS-ONLY, AEP-full and B4cr | "Cannot say" never makes them act |
| B4cr declares its duplicates at 60 s | The last look was built for this |

**No frequency here says anything about real endpoints.** The delays and the 0.3 are ours, and
every crashed execution was made to crash.

**What the cell can show:** that B4cr as built keeps its rules when real processes are killed, and
AEP-full too; that the two are close in ambiguity and completion, or not; and how often B4cr still
fails silently after several calls, which depends on timing. A deviation from the table above would
be the most informative result, and is reported as such.

## 8. What was known when this was written

- **Phase 107** (another seed): AEP-full 0 silent failures, 78 ambiguous and 277 completed of 360;
  B4c 0, 208 and 152; B4r 67, 0 and 293. The predictions for these three in `prompt` are not blind.
- **Tests** of B4cr run the real provider code with simulated time. They show each rule, including
  a second call at 60 s that is declared and one with stale answers that is not.
- **A smoke run** with another seed (77112) checked the machinery only: that runs finish, that the
  provider had the registered settings, and that it logged its answers. Its script prints no
  outcome, no outcome was read, and nothing here was changed because of one.

## 9. The paper text for every result

Numbers in brackets come from the analysis. No text may be softened after the data are seen. Where
a reading does not decide who has the larger number, the text gives both and does not say.

### Part `prompt`

**In every case** the two sentences that say we did not build such a workflow, in Section 1 and in the
appendix on B4c and B4r, are replaced by the text of the reading.

**`COMBINED_MATCHES_AEP`. This goes in the abstract, in C1 and in Section 1:**

> We then built a durable workflow with both (B4cr). With a prompt and truthful read-back it had no
> silent failure in [360] crashed executions either. It declared [n]% of them ambiguous and
> AEP-full [m]%; it completed [c]% and AEP-full [d]%. We found no advantage of AEP-full over it.

**`COMBINED_ASKS_MORE`.**

> We then built a durable workflow with both (B4cr). It had no silent failure in [360] crashed
> executions either. It declared [n]% of them ambiguous and AEP-full [m]%.

**`COMBINED_FAILS_SILENTLY`.** *"A durable workflow with both (B4cr) still had [n] silent failures in
[360] crashed executions; AEP-full had none."* With the mechanism. It would support our claim and
contradict our prediction, so the executions are checked by hand first. If the cause is an error in
our B4cr, the paper says so and makes no claim.

**`AEP_FAILS`.** *"AEP-full had [n] silent failures with a truthful read-back."* C1's detection claim
is withdrawn for this fault model until the cause is found.

**`INCOMPLETE`.** No claim. The two sentences become: "We built a workflow with both, but its
collection is incomplete, and we claim no advantage over it." With the counts and the reason.

### Part `faulty`

For every fault, the paper gives this, with "applied calls could be found only after [10 or 60] s"
or "30% of the answers omitted the newest call":

> When [fault], AEP-full failed silently in [a] of [180] executions and B4cr in [b]. AEP-full's
> failures were [effects that it recorded as not applied]. B4cr applied an effect more than once in
> [d] executions and declared [e] of these; AEP-full did so in [f]. Without its look after a second
> call, B4cr would have failed silently in [w]. B4r failed silently in [r].

It is followed by the sentence of the reading:

| Reading | Sentence |
|---|---|
| `NEITHER_FAILS` | "Neither AEP-full nor B4cr failed silently here, so AEP-full shows no advantage." |
| `ONLY_AEP_FAILS` | "Here the workflow made its failures visible and AEP-full did not." |
| `AEP_FAILS_MORE` | "Both failed silently, AEP-full more often." |
| `BOTH_FAIL` | "Both failed silently, and we cannot say that either did so less often." |
| `COMBINED_FAILS_MORE` | "Both failed silently, B4cr more often." |
| `ONLY_COMBINED_FAILS` | "Here AEP-full made its failures visible and the workflow did not." |
| `FAULT_NOT_DELIVERED`, `INCOMPLETE` | No claim for this fault. The appendix gives the counts and the reason |

**If AEP-full fails silently under any of the faults**, Section 8's "AEP is for the case where these
cannot be relied on" is wrong as it stands. It becomes:

> AEP does not help where an endpoint is declared as authoritative and its read-back is late or
> stale. It then records applied calls as not applied, without a sign that anything is wrong. Such
> an endpoint must be declared with a settlement time that covers the delay, or as
> \textsc{no-readback}.

and the abstract and C1 name "a read-back that is truthful and fresh" as a condition of detection
wherever they state it.

### In every version

- "The delays and the share of stale answers are ours and say nothing about real endpoints. That
  AEP-full never applies an effect twice, and that it believes a wrong 'not applied', follows from
  its design." The paper names the other results of Section 7's last table as such where it uses them.
- Completion and declared ambiguity of all systems, per class and condition, crashed and crash-free,
  with intervals, in the appendix. No system is called the better one in completion.
- B4cr gets a row in the outcomes table and the trilemma table, from part `prompt`.
- "B4cr is a variant of our own model of a durable workflow, not a tuned product. It was compared
  neither under a fault of the store nor in the time it takes."
- Without the disturbed runs, if a reading changes, no claim for that condition.

## 10. What these cells cannot show

- Anything under a fault of the store, where AEP-full's barrier and fencing would matter, and where
  B4cr's durable but unfenced history might not be enough.
- A call that reaches the provider late, a provider that invents an effect, or stale answers that
  come in series instead of independently.
- A crash while a system waits, asks or recovers; two workers on one execution.
- The cost in time. B4cr occupies its worker while it waits.
- Whether a declared duplicate is better or worse for an operator than an effect wrongly recorded
  as not applied. The paper does not say either.

## 11. Files

| | |
|---|---|
| B4cr | `experiments/baselines/b4cr_combined.py`; entries in `contract.py`, `common.py`, `crash_points.py`, `experiments/harness/composition.py` |
| Read-back faults | `experiments/mock_api/config.py`, `experiments/mock_api/service.py`, off by default |
| Collection | `scripts/run_combined_baseline.py`, `experiments/run_matrix.py` |
| Analysis | `scripts/analyse_combined_baseline.py`, `experiments/analyze.py` (names the faulty regimes) |
| Predictions | `scripts/predict_combined_baseline.py` |
| Tests | `experiments/baselines/tests/test_b4cr_combined.py`, `experiments/mock_api/tests/test_readback_faults.py`, `tests/test_combined_baseline.py` |
| Task | `prompts/phase-112-combined-baseline-2026-12-30.md` |

B4, B4b, B4c, B4r and AEP-full are unchanged: no line of `b4_durable_workflow.py` or `aep_core/` was
edited, and with the new faults off a provider configuration keeps its digest.
