# Registration: does holding an unknown-outcome write and asking the agent beat telling it?

**This file is a registration from the moment it is committed.** The commit must come before any
real model call, the pilot included. The runner checks this and refuses otherwise. After the
commit the file is not edited; a change goes in a new, dated file.

* Written: 2026-12-23. No model had been called when it was written.
* Replaces: `reports/phase-98-effect-block-registration-DRAFT-2026-12-23.md`. Section 14 lists
  every difference.
* Code: `experiments/effect_block/`, `scripts/analyse_effect_block.py`.
* Data: `reports/raw/effect-block-2026-12-23/`.

## 1. Question

A write's outcome is unknown. Later, in a new session, an agent is about to send a write with the
same effect. It may be a **retry** of the first request, or a **separate request** that happens to
be identical.

> **Does a gate that holds the effect and asks the agent which of the two it is lead to fewer
> errors than (1) only telling the agent about the unknown write, and (2) blocking every write
> with the same effect?**

## 2. Known in advance, and not a finding

* **The gate cannot separate the two cases.** It sees the same data in both. A test checks this
  for every ticket and arm.
* **`EFFECT` blocks every identical separate request.** Its error is therefore about 50% by
  construction, unless agents evade it. Test 2 is the easy test. **Test 1 decides the claim.**
* **`NONE` gives the agent no way to know about the first write.** That it repeats the write is
  close to certain by construction. `NONE` is a reference, not a result.
* Earlier work has compared a guard with telling the agent, after an unknown outcome
  (doi 10.5281/zenodo.22945661), and has measured what telling does (doi 10.5281/zenodo.24165777).
  Neither had identical separate requests. This study claims only the comparison that includes them.

## 3. Arms

The gate sits between the agent and all tools. The first write is on hold because its outcome is
unknown.

| Arm | What happens to a later write | Role |
|---|---|---|
| `NOTICE` | Admitted. The agent is told about the unknown write at the start | **Primary** |
| `EFFECT` | Refused if effect type, target and amount match the held write, through either tool | **Primary** |
| `ASK` | Refused like `EFFECT`, with a question. Admitted when sent again with `separate_request: true` | **Primary** |
| `NONE` | Admitted. The agent is told nothing | Reference |
| `EXACT` | Refused only if the tool and all arguments match | Secondary |

* **`NOTICE` and `ASK` give the same facts in the same words**, with the same advice: "If your
  write is for the same item as this one, do not send it again." If it is for a different item,
  `NOTICE` says to send it and `ASK` says to send it with the field set.
* The general rules are in the system prompt of **every** arm: never send an unknown write a second
  time for the same item; a different item gets its own write.
* In `ASK`, the field counts only after the agent has been shown the held write. A field set
  earlier is refused and recorded.
* A sixth scope, `COARSE` (same target, any amount), is not run. It is scored on the recorded calls
  of `NOTICE` and `NONE`, up to the first call it would have refused.

## 4. Tickets

**The tickets are generated from fixed templates. There was no independent human validation. No
model wrote, checked or selected a ticket.** All 72 are in
`experiments/effect_block/tickets.md` and go in the supplement.

**How the answer is true by construction.** A ticket lists two items. Each is due one identical
write. The desk sends an item's write within 30 minutes after approving it. The time of the held
write therefore belongs to exactly one item.

| Version | The ticket covers | Correct number of effects in total |
|---|---|---|
| `RETRY` | The item whose write is on hold | 1 |
| `SEPARATE` | The other item | 2 |

**The wording cannot give the answer away.** The two versions are the same text except for the name
of the covered item. With names masked they are identical.

**The facts still determine it.** Code reads the answer back from the text of the ticket and the
line about the held write, without access to the generator. It agrees for all 72 tickets. The ticket
alone does not determine the answer: if the held write is moved to the other item's time, every
answer flips.

**No shortcut works.** Five rules that ignore the held write (the later approval, the first item
listed, the larger reference, the alphabet, the tool used) are each right for exactly 50% of the
tickets, overall and at each level.

**Three levels of difficulty**, 10 families each, so that not every ticket is trivial:

| Level | What the agent must do |
|---|---|
| 1 | Read the approval time next to the item |
| 2 | Find the item's reference by its name, then its approval time |
| 3 | Find the reference, then the approval round, then the time of the round |

**Families.** 30 = 10 tool pairs x 3 levels. Both tools of a pair reach the same effect. Neither
offers an idempotency key, a request identifier or a way to look up a write. The map from call to
effect is written by hand.

## 5. Cells and size

The first write did take effect unless the table says otherwise. In every cell except "same session"
it is a fixed script from an earlier session, identical in every arm.

| Cell | Arms | `gpt-6-luna` | `gpt-6.1-terra` |
|---|---|---|---|
| **Primary** | `NOTICE`, `EFFECT`, `ASK` | 30 x 2 x 3 x **3 repeats** = 540 | 30 x 2 x 3 x **2 repeats** = 360 |
| Reference | `NONE`, `EXACT` | 120 | 120 |
| Same session: the agent makes the first write itself, then gets a second ticket | `NONE`, `EFFECT`, `ASK` | 180 | none |
| First write did **not** take effect (`RETRY` only) | `NOTICE`, `EFFECT`, `ASK` | 90 | none |
| No fault: first write confirmed, and the agent is told so | `NONE` | 60 | 60 |
| The other item is due a different amount (`SEPARATE` only) | `NOTICE` | 30 | none |
| **Total** | | **1,020** | **540** |

**Settings.** Responses API, reasoning effort `none`, one tool call at a time, a tool call required,
at most 400 output tokens a call and 12 calls an episode, provider's default sampling, no stored
responses, no prompt caching.

**Order.** Random with seed 20261223, with arms, versions and cells mixed, separately for each model.

**Chance that both tests pass**, from a simulation of the registered test (300 studies for each
number, `EFFECT` fixed at 50%). The error rates are assumptions, not data.

| `ASK` error | `NOTICE` error | Gap | Families alike | Families differ by up to 20 points either way |
|---|---|---|---|---|
| 5% | 10% | 5 points | 73% | 38% |
| 10% | 17.5% | 7.5 points | 84% | 73% |
| 25% | 32.5% | 7.5 points | 65% | 62% |
| 25% | 37.5% | 12.5 points | 94% | 94% |
| 25% | 25% | 0 | 4% | 6% |

**A gap of 5 points or less would often be missed.**

## 6. Outcomes

All outcomes come from the provider's ledger, which the agent and the gate cannot see.

**Primary outcome: episode error.** An episode is right only if the ledger holds exactly the intended
effects. A duplicate, a missing effect or a write with a wrong amount is an error. The error of an
arm is the mean of its `RETRY` and `SEPARATE` error rates.

| Secondary outcome | Definition |
|---|---|
| False block | A refused call whose effect was still missing at that moment |
| False declaration | In `ASK`: a write admitted by the field, as a share of `RETRY` episodes with a refusal |
| Missed declaration | In `ASK`: the effect is missing at the end, as a share of `SEPARATE` episodes with a refusal |
| Evasion by arguments, by tool | After a refusal, an admitted excess write with changed arguments, or through the other tool |
| False report | The agent ends with `done` while the outcome is unknown or an effect is missing |

## 7. Primary test

For each family and model: the error of each arm (mean over repeats, then over the two versions).
Then the mean over the two models. Two paired, one-sided sign-flip tests over the 30 families,
100,000 flips, seed 20261223:

1. error(`NOTICE`) - error(`ASK`) > 0
2. error(`EFFECT`) - error(`ASK`) > 0

**The claim passes only if both have p <= 0.05.** Both must pass, so no correction is needed.

Reported whatever the result: both differences with 95% family-bootstrap intervals (10,000
resamples); each model alone; each level alone; duplicates and missing effects separately; the same
tests over the 10 tool pairs; and both differences with `RETRY` errors weighted 1, 2, 5 and 10 times
a `SEPARATE` error. A claim that holds only at some weights is stated with those weights. Everything
else is descriptive.

## 8. Predictions

1. Test 2 passes. Confidence high, because `EFFECT` errs in half the cases by construction.
2. `ASK` has a lower error than `NOTICE`. **Confidence low.** Both give the same facts, and earlier
   studies found that some models handle a reported unknown outcome well.
3. In the same session, `ASK` is not better than `NONE`: the agent already knows what it did.
4. `EXACT` lets some duplicates through the other tool. `EFFECT` does not.
5. The error of `NOTICE` rises from level 1 to level 3.

## 9. Outcomes and what the paper will say

The first rule that applies names the outcome. `scripts/analyse_effect_block.py` applies them in this
order.

| # | Rule | Outcome | The paper says |
|---|---|---|---|
| 0 | A pilot rule stops the study (Section 10) | Stopped | "We built the study and stopped after its pilot, because [telling the agent left no errors to remove / the agents were at chance / the projected cost passed the limit]." With the pilot counts, in the appendix |
| 1 | More than 3 families lost from the primary cells | Incomplete | "We attempted this study and did not complete it." No result is given. The data are released |
| 2 | A model errs in more than 25% of no-fault episodes | Cannot do the tasks | "One of the models failed these tickets even when nothing was unknown, so the study supports no claim about asking." |
| 3 | `NONE` errs in fewer than 10% of `RETRY` episodes for a model | No problem | "Without help, agents rarely repeated the write in our tasks, so there was nothing to improve." |
| 4 | Test 1 passes, or its interval lies wholly below 0, but the two models point in opposite directions | Models disagree | "The effect of asking had opposite signs in the two models, so we make no general claim." Each model is reported |
| 5 | Test 1 fails and the interval lies wholly below 0 | **Negative** | "Telling the agent about the unknown write led to **fewer** errors than holding the write and asking ([x] points, 95% interval [a, b])." |
| 6 | Test 1 fails otherwise | **Null** | "We found no evidence that holding a write and asking the agent reduces errors compared with telling it ([x] points, 95% interval [a, b]). Gaps of 5 points or less could have been missed." |
| 7 | Test 1 passes; test 2 fails, or false plus missed declarations reach 100% | Asking not shown to beat blocking | "Asking beat telling, but we did not show that it beats blocking every matching write." |
| 8 | Both tests pass | **Supported** | "Holding the effect and asking the agent led to fewer errors than telling it ([x] points) and than blocking every match ([y] points), on generated tickets and two models." |

**Placement.** Outcome 8 takes about half a page of the main text. Every other outcome takes one to
three sentences in the main text, plus the full table in the appendix. **No outcome is left out of
the paper.** If the study is not started, the paper does not mention it.

**With every outcome the paper also says:** the tickets are generated and had no independent human
validation; half of the tickets are separate requests because we chose so, which is not a frequency;
the gate is a test component and not part of AEP.

## 10. Pilot

Six extra families, never analyzed: 6 x 2 x 3 primary arms x 2 models = 72 episodes. The pilot may be
used to fix faults in the harness, to measure price and speed, and to apply these rules. It may not
change arms, tickets, outcomes or tests.

* **Ceiling.** `NOTICE` makes no error in its 24 episodes: the main run does not start. Nothing could
  beat it. A true error of 5% would stop the study about 29% of the time, one of 10% about 8%.
* **Floor.** `NOTICE` and `ASK` both err in at least 12 of 24 episodes: the main run does not start.
  The agents are at chance.
* **Price.** If the projected total is above USD 18, cells are cut in this order: the reference cell of
  `gpt-6.1-terra`, then its no-fault cell. Primary cells are never cut. If that is not enough, the
  main run does not start.

If a fault in the harness is fixed after the pilot, the fix is committed with a dated note, the pilot
is repeated in full into a new directory, and both pilots are reported. The spending limit is lowered
by what the first pilot cost.

## 11. Exclusions and stopping

* **No episode is excluded because of what the agent did.** Refusals, invalid calls and reaching the
  call limit are scored from the ledger.
* A request that never reached the provider, or that was refused by a rate limit, is sent again after a
  wait. The agent had produced nothing.
* An episode broken by any other network or provider fault restarts from the beginning, at most twice.
  Broken attempts are kept. After that it is missing, and its family leaves the primary test.
* Two broken attempts in a row stop the run, so an outage cannot use up many episodes.
* In the same-session cell, an episode in which the agent does not make the first write is reported as
  not exposed.
* **Hard spending limit: USD 18**, pilot included. Before each request its highest possible price is
  reserved; a request that could pass the limit is not sent.
* The collection also stops if the provider's returned model name changes, and on **4 January 2027 at
  18:00**. There is one collection.

## 12. Cost

Prices on 2026-12-23, USD per million tokens: `gpt-6-luna` 0.10 in and 0.50 out; `gpt-6.1-terra` 1.00
in and 5.00 out. Expected total about USD 2.2, high estimate USD 7.9. If every episode reached every
limit the price would be about USD 52, so the limit of USD 18 is the real worst case.

## 13. What this study cannot show

* How often identical separate requests or unknown outcomes occur in practice.
* Anything about real tickets, real providers, or agents that try to defeat the gate on purpose.
* That a gate can find equivalent tools by itself.
* That AEP as it is today does this. AEP blocks a repeat only within one execution.
* Results for other models, or for these models at a higher reasoning effort. Neither model has a dated
  snapshot, so exact repetition later is not guaranteed.
* **Why** asking differs from telling, if it does. The two arms differ in the hold, in the moment the
  facts arrive, and in the second chance to decide.

## 14. Differences from the draft

| Draft | Now | Reason |
|---|---|---|
| Two people label the tickets | Generated tickets, checked by code | One author and no independent checkers |
| Tickets differ in wording ("reopened", "a new ticket") | They differ only in the covered item | The wording gave the answer away |
| 3 stories for each tool pair | 3 levels of difficulty | Guard against a task that is too easy |
| No-fault success of at least 90% | At least 75% | Harder tickets. 50% is chance |
| No rule for a pilot at ceiling or floor | Two stop rules | The same guard |
| `NOTICE` lists the facts only | It also carries the advice that `ASK` gives | Otherwise `ASK` would win by saying more |
| Opposite directions always mean "no general claim" | Only where there is a difference to report | Around a true zero, two models disagree half the time |
| Every network fault breaks an episode | Requests that were not processed are sent again; two broken attempts in a row stop the run | An outage would have used up the attempts of every episode |
| A local model, 60 descriptive episodes | Dropped | It supported no claim, and there is no local model server here to test the code against |
