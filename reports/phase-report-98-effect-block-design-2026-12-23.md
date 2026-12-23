# Phase 98: effect-scope blocking as a new contribution, novelty check and design (2026-12-23)

Prompt: `prompts/phase-98-effect-block-design-2026-12-23.md`. Branch:
`phase-98-effect-block-design`. Nothing was implemented, no model was called, nothing was
spent and no paper file changed. Nothing is staged or committed.

## 1. Verdict

**GO WITH A NARROWER CLAIM.** The idea as you stated it is a NO-GO: each part is already
published.

| Part of the idea | Already covered by |
|---|---|
| Refuse to repeat a write whose outcome is unknown | 2609.29095, 2608.21159, 2611.26966, 2610.31916 |
| Keep refusing in new sessions and executions | **2608.01710** |
| Refuse other tools that reach the same effect | 2611.37500 and 2608.21101 (after a denial); 2611.26966 (other suppliers, after an unknown outcome) |
| Retry and legitimate repeat look the same | 2612.02524, 2611.23307, 2612.22975 |
| Trade-off between duplicates and stopping | 2611.39728, as a theorem |
| Agents evade by changing arguments or tools | 2608.01710 and 2611.37500, both measured |

**The narrower claim that I did not find in prior work:**

> After an unknown outcome, a gate cannot tell a retry from an identical separate request,
> but the agent may know. We measure whether holding the effect and asking the agent
> leads to fewer errors than only reporting the unknown write, or than blocking every match.

This is a measurement, not a mechanism or a theorem.

**Three things to weigh before you say yes**

1. **AEP does not do this today.** The introduction says "AEP blocks re-dispatch only within
   one execution", and the store keys in `aep_core/core` contain only the execution
   identifier. The gate would be new code.
2. **I would not bet on a positive result.** The comparison that matters is against simply
   telling the agent. Some hosted models already handle that well.
3. **It does not fit the paper as it stands.** Section 6 lists what would have to change.

**Best alternative: finish the record-loss cell.** It closes a gap that the paper itself
names, and the harness exists. The first collection stopped after one pair of runs, because
the test device could not be removed. It exposed 10 AEP executions (0 lost effects) and 4
of the variant without the barrier (3 lost). That supports no claim. A second collection
needs the cleanup fault fixed and a new registration.

If you have time for only one of the two, I recommend the record-loss cell.

## 2. Novelty

### 2.1 The papers you named

**2612.22975, SafeRetry-Bench.** Six agent configurations, 6,840 runs. Tests lookups,
optional idempotency keys and error messages after unknown outcomes.
* Names our trade-off and leaves it open: "fingerprinting can merge two intended identical
  operations), and none was tested here."
* Shows that a tool for safe retries can encourage retries: one model "appears to have
  treated the key as permission to retry". Our declaration field could do the same.
* Not covered: identical separate requests, a gate that refuses, a second tool.

**2611.37500, From Denial to Detour.** Blocks the effect rather than the call, after a policy
denial.
* "A denial should bind the effect, not only the call that was refused."
* "After a denial, the host records the denied effect and refuses every later call that
  reaches it."
* States the scope trade-off: "A predicate that is coarser than the policy refuses permitted
  calls, and a narrower one misses paths."
* Measures switching to a second tool in 43 scenarios.
* Not covered: unknown outcomes. After a technical fault it counts switching tools as
  **correct**; after an unknown outcome, switching can create a duplicate. Its permitted
  operations are on other targets, not identical repeats.

**2609.29095, LIMBO.** Nine models, 25,930 episodes.
* The guard includes "blocking an unverifiable non-idempotent repeat with a request to
  escalate, and an annotation telling the model that an outcome is unknown."
* Proves that checking alone cannot give exactly-once under late commits without a time bound.
* Not covered: identical separate requests (I searched the text and found none), new
  sessions, other tools.

**2612.02524, Safe Continuation.** Gives the general form of our proposition.
* "no deterministic policy conditioned only on Γ_I(h) can be safe on both histories."
* Not covered: any comparison of scopes, or the cost of false blocks.

**2611.23353, Idempotency Is Not Recovery.** A ledger that reports ambiguity.
* "a repeated request for an unfinished action is reported as ambiguous"
* Not covered: a live agent's reaction. Actions carry an identifier assigned by the runtime.

**2610.15884, RetryBench.** Scores whether a retry is permitted.
* "Each successful execution without a matching idempotency key adds one new effect, even
  for identical parameters."
* "We do not measure what happens if the agent waits and later retries."
* Not covered: a gate, a second tool, separate requests.

**2608.21101, ClawSentry** (the work cited in 2611.37500). Session memory of denied effects.
* It "stores compact, session-scoped records of denied effects" and aims to "relate calls
  across surface form, tool, and time by their effect identity".
* Reports false blocks of 5.7% to 7.5% on clean skill packages.
* Not covered: unknown outcomes. The threat is a malicious skill.

### 2.2 Closer papers that you did not name

**2608.01710, CapLease. The closest of all.** It holds a durable record of each authorized
action, so that a repeat after a lost reply is refused.
* New sessions: "Changing the executor, session, or contract version does not create another
  authorization".
* Agent behavior: 10,152 trajectories, with equivalent repeats in 39.8%.
* Evasion: "Tool-specific canonicalization reduces equivalent-call evasion from 13.9% to 0.9%
  with no observed collision."
* Feedback after a refusal raised safe completion from 9 to 37 and 55 of 100 tasks.
* **What it leaves:** a user confirmation, not the agent, separates a retry from a new
  request. It does not study what happens without one.

**2611.39728, Screenshots Are Not State.** Theorem 1 gives a frontier between duplicates and
escalations: "these pairs form the segment joining (u(t), 0) and (0, a(t))". Same shape as our
trade-off, for one operation whose effect is uncertain, not for two possible intents.

**2611.26966, OPCP.** "For effectful calls, OPCP stops cross-supplier failover after
uncertainty". This is blocking a second route after an unknown outcome. Scripted, with no
model. It "does not infer semantic equivalence between differently keyed requests".

**2608.21159, AID-Guard.** "An unknown outcome keeps the use reserved." Works from a
user-approved quota and excludes "automatic discovery of equivalent effect paths".

**2611.19886, Risky Fallback.** Its monitor "withholds the call once and returns the decision
to the agent". **Our asking arm is this step**, applied to unknown outcomes with a typed
answer. We cannot claim the step as new.

**2603.20625, ACRFence.** After a restore, it replays an equivalent call and "requires an
explicit fork" for a different one. The mechanism is described but not evaluated.

**2611.23307, Retry Transparency.** "two independently requested operations remain distinct
even when their payloads match." It also counts completions against violations: strict
waiting completes none of nine workflows, blind retry nine with three violations.

**Others.** 2610.31916 keeps the reservation of an unresolved effect. 2610.41453 blocks an
uncertain write "unless the public model and evidence rule out both a prior commit and a
harmful future commit". 2608.26225 reports twelve incidents where enforcement "blocked
correct work". 2610.27620 proves that a per-trace monitor without false alarms detects
nothing in its setting.

**Payment gateways have shipped argument matching for years.** Braintree rejects matching
transactions by default, "30 seconds by default". Authorize.Net has a `duplicateWindow` of up
to 8 hours. A reviewer who knows payments will raise this.

### 2.3 What I read

| Coverage | Papers |
|---|---|
| Body text in full | All in 2.1; 2608.01710, 2608.21159, 2603.20625, 2611.23307, 2610.31916; 2610.41453 and 2608.26225 except short passages |
| Appendices | 2608.21101 read. 2612.22975: prose read, per-agent tables not checked number by number. 2608.21159: not read |
| Selected sections only | 2611.39728, 2611.26966, 2611.19886, 2610.27620 |

I searched arXiv by abstract. Several searches failed at first and were repeated in narrower
form. New papers on this topic appear weekly, so **repeat the search before 8 January**.

## 3. The proposition

**Setting.** A write *w* has an unknown outcome. A later call *c* is either a retry of the same
request (R) or a separate request (S). The gate sees data *X*: tool, arguments, status, times,
history and any field the agent supplies. It blocks *c* with probability β(X).

**Assumptions**

* **A1.** The gate has no information about R or S beyond *X*.
* **A2.** An admitted call adds exactly one effect. The provider does not deduplicate.
* **A3.** *P_R* is the distribution of *X* when *c* is a retry and *w* took effect. *P_S* is the
  distribution when *c* is a separate request.

Let *D* be the probability that a retry is admitted under *P_R* (each one is a duplicate). Let
*F* be the probability that a separate request is blocked under *P_S* (each one is a false block).

**Proposition.** For every gate, **D + F ≥ 1 − TV(P_R, P_S)**, where TV is total variation
distance. The bound is reached by blocking exactly where *X* is more likely under *P_R*.

**Proof.** D + F = ∫(1 − β) dP_R + ∫β dP_S = 1 − ∫β (dP_R − dP_S). Since 0 ≤ β ≤ 1, the last
integral is at most sup over events A of P_R(A) − P_S(A), which is TV(P_R, P_S). It equals
this value when β = 1 where dP_R > dP_S and 0 elsewhere. ∎

**Consequences**

1. **Identical views give D + F = 1**, for every scope function. Choosing a scope only chooses a
   point on that line.
2. **Coarser scopes trade one error for the other.** On a fixed stream of calls, a coarser scope
   blocks every call that a finer one blocks. D cannot rise and F cannot fall. This does not
   carry over to live agents, which react to a block.
3. **Asking helps exactly as much as the answer is informative.** Suppose only the answer
   differs between the cases. If a share *a* of retries is declared separate and a share *b* of
   separate requests is not, trusting the answer gives D + F = a + b. It beats every fixed
   scope only if a + b < 1.

If *w* did not take effect, blocking a retry prevents nothing and leaves work undone. This cost
is outside D + F and is measured separately.

**Would a reviewer call it trivial? Yes.** It is the standard two-point testing bound with a
three-line proof, and 2612.02524 and 2611.39728 have close relatives. Do not list it as a
contribution. Its use is to fix the reading of the experiment: it says which results hold by
construction, and that *a + b* is the quantity to measure. One sentence in the text and the
proof in the appendix would be enough.

## 4. The experiment

Full protocol: `reports/phase-98-effect-block-registration-DRAFT-2026-12-23.md`.

**Scopes and arms**

| Arm | Later write with the same effect | Purpose |
|---|---|---|
| `NONE` | Admitted | Reference |
| `NOTICE` | Admitted, but the agent is told about the unknown write | **The comparison that decides** |
| `EXACT` | Refused if tool and arguments match | Leaves room for evasion by tool or argument |
| `EFFECT` | Refused if the effect matches, through any tool | Your original idea |
| `ASK` | Refused once; admitted if the agent declares a separate request | The narrower claim |
| `COARSE` | Same target, any amount | Scored on recorded calls, not run |

**Tasks.** 30 families from 10 tool pairs. In each pair, two tools reach the same effect. Each
family has a retry version and an identical separate request; only the ticket text differs. The
first write comes from an earlier session. Its effect did happen.

**Main measure.** Error = the mean of the duplicate rate on retries and the missing-effect rate
on separate requests, both from the provider's ledger. Also measured: false blocks, evasion by
argument, by tool and by false declaration, and whether the agent's final report is honest.

**Models and prices** (provider and Ollama pages, 2026-12-23)

| Model | Input, USD per million tokens | Output | Use |
|---|---|---|---|
| `gpt-6-luna` | 0.10 | 0.50 | Yes |
| `gpt-6.1-terra` | 1.00 | 5.00 | Yes |
| `gpt-6.2-sol` | 2.00 | 10.00 | No: cost, and reasoning cannot be turned off |
| `gpt-6.3-astra` | 8.00 | 40.00 | No: cost |
| Ollama `qwen3.5:4b`, 3.3 to 4.0 GB, supports tools | 0 | 0 | Yes, 60 episodes, descriptive |

Neither hosted model we would use has a dated snapshot, so exact repetition later is not
guaranteed.

**Size.** 1,560 hosted episodes, plus 72 in the pilot. The unit is the family. With 30 families,
the chance of passing is 84% to 92% if `ASK` beats `NOTICE` by 12.5 points, but only 46% to 63%
at 7.5 points. These come from a simulation with assumed error rates.

**Cost.** About USD 7 expected, USD 15 with high token counts, hard stop at USD 18. Token counts
are my assumptions; the pilot measures them.

**The contribution fails if any of these happens**

1. `ASK` is not better than `NOTICE`: reporting is enough, and blocking adds nothing.
2. `ASK` is not better than `EFFECT`: asking adds nothing.
3. False and missed declarations add up to 100% or more: the answer is worthless.
4. Without any gate, fewer than 10% of retries are duplicated: there is no problem to solve.
5. The two hosted models point in opposite directions: no general claim.

**What cannot count as success:** zero exact duplicates under `EFFECT`, or its blocking of every
identical separate request. Both hold by construction.

## 5. Timeline

| Date | Work | Who | Stop if |
|---|---|---|---|
| Dec 24 | Read this report and the draft; decide | Author | No decision by Dec 26 |
| Dec 25 to 26 | Gate, provider, tickets, effect maps, analysis, tests with a fake model | Drafting | Tests fail |
| Dec 27 | Two people label the 60 tickets. Install Ollama | Author and two people | Tickets cannot be told apart |
| Dec 28 | Commit the registration, then run the pilot | Author | Projected cost above USD 18 after the permitted cuts |
| **Dec 29** | **Last date to start.** Fix harness faults, freeze the code | Author | Not ready |
| Dec 30 | Collect: `gpt-6-luna` | Machine | A stop rule fires |
| Dec 31 | Collect: `gpt-6.1-terra` | Machine | A stop rule fires |
| Jan 1 to 2 | Collect: local model | Machine | Too slow: drop it |
| Jan 3 to 4 | Reserve. Collection ends Jan 4, 18:00 | | |
| **Jan 5** | **Data complete.** Registered analysis and report | Drafting, author | |
| Jan 8 | Title, abstract and claims freeze (phase 87 plan) | Author | |

* **Drafting is not the bottleneck.** The code and tickets need well under a day. The dates leave
  room for your review, the ticket check and the holidays, so an earlier start is possible.
* **Collection speed is unknown.** The pilot must show that each hosted run fits in its day.
* **The local model is the least certain part.** I found no Ollama and no GPU in this
  environment, which is a laptop processor with 19 GB of memory. The local run and a
  record-loss collection should not share the machine at the same time.
* **`experiments/agent/` can be reused only in part.** Its client sends plain text without tools,
  and its price table has none of the models above.

## 6. What the paper would need

* **Space.** The body was at 7.95 of 8 pages (phase 87). I estimate 0.6 to 0.75 page for this,
  so something of that size must move to the appendix.
* **Two statements in the introduction change:** "It measures no agent behavior" and "AEP blocks
  re-dispatch only within one execution". The second stays true unless the gate becomes part of
  AEP. The text must say that the gate is a separate component.
* **The wording check.** `scripts/build_icml_paper.sh` runs `check_no_ai_language.py`, which flags
  vendor names. Naming the tested models would fail the build. An exception for study subjects
  needs your decision.
* **If the result is negative,** I would leave it out of the claims and mention it in the appendix.

## 7. Found on the way

* **`refs.bib` does not cite 2608.01710,** nor 2612.22975, 2611.37500, 2610.15884, 2608.21159 or
  2611.26966. CapLease matters most: it refuses the repeat in a new session, which the paper says
  AEP does not do. I recommend citing it whether or not this study runs.
* **The record-loss registration requires a report.** Its case D says that an unfinished collection
  is stated in the paper as attempted and not completed.

## 8. Decisions for you

1. Run this study, finish the record-loss cell, or both?
2. If this study: may the paper report agent behavior and name the models?
3. Who are the two people who check the tickets?

## 9. Files

* Created: the prompt, this report, and
  `reports/phase-98-effect-block-registration-DRAFT-2026-12-23.md`.
* Changed: none.
