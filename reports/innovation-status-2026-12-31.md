# Innovation status (2026-12-31)

**None of the four is STRONG. Two are small but real. Two are not innovations.**

| Rank | Innovation | Verdict | Reason in one line |
|---|---|---|---|
| 1 | (b) What an opaque aggregate can prove | **SMALL BUT REAL** | The idea is known informally. The exact limit, the proof and the test are ours, as far as we found |
| 2 | (c) Never re-send, or look again | **SMALL BUT REAL** | A careful, registered measurement of something the designs already imply |
| 3 | (d) Detection when the record is lost | **NOT AN INNOVATION** | Solid data for a textbook rule |
| 4 | (a) Tagged amounts | **NOT AN INNOVATION** | Known practice, simple arithmetic, nothing built or measured |

**Status of phase 115.** The original prompt is not on this machine, so steps 1 to 5 were **not done**
and their rules are unknown to me. This report covers only the new step 6. If steps 1 to 5 produce
results on tagged amounts, section (a) must be revised. `paper-issre/` was never created. No paper text
was changed.

**Two things to act on**

1. **The paper omits prior work that this project already found.** `docs/38`, Section 9 (14 December),
   lists "testable operations" and an Aerospike article as the closest work to (b). Neither is cited in
   the ICML or the IEEE version. The "output commit" rule, the closest to (d), is not cited either.
2. **`docs/38` has an error in its note on tagged amounts** (option X2). See section (a). The paper does
   not contain it.

---

## 1. (b) What an opaque aggregate can prove, and its limit

**Claim.** If a provider shows only a running total that others also change, a total that rose by less
than our call would add proves that our call did not happen, and a larger rise proves nothing either way.

**Example.** A counter shows 100. We send a call that would add 1, and crash. Later it still shows 100:
our call did not happen. If it shows 101, that may be our call or someone else's. No clever rule can
tell, because both stories produce the same number.

This needs six assumptions (S0 to S5). In short: the same total is read twice, it never goes down, our
call always moves it, the first reading was saved before the call, we waited long enough, and the second
reading is up to date.

**Closest prior work**

| Work | What it has | What is different here |
|---|---|---|
| [Aerospike, "Resolving uncertain transactions"](https://aerospike.com/blog/resolving-uncertain-transactions-in-aerospike/) (opened) | Reads a record's version counter after an unknown write. With no later updates it shows the outcome. With later updates "there is no way of knowing the outcome" | **The intuition is the same.** It states no assumptions, proves nothing, and does not turn it into a one-way rule |
| Testable operations: save a device's state before acting, compare after a crash | According to `docs/38`, it assumes that nobody else uses the device, so it decides both ways | We allow other writers; only the negative answer survives. **I did not open a source for this** (see Limits) |
| [XRP Ledger, reliable submission](https://xrpl.org/docs/concepts/transactions/reliable-transaction-submission) (opened) | Saves state before sending and can later conclude that the transaction failed | That ledger can be searched for the transaction. Ours shows one number |
| [Wang, 2612.02524](https://arxiv.org/abs/2612.02524) (Proposition 1 read) | If two histories look the same and need different actions, no rule is safe | Proposition 2 is this argument applied to one case |

**Evidence we have**

- Proofs of both propositions: `paper-icml/appendix.tex` (`supp:negonly`) and `docs/38-negative-only-readback.md`.
- A bounded model check, with a counterexample for each of S0, S1, S3 and S5: `docs/22-formal-model.md`, `formal/`.
- A registered experiment of 1,080 runs: `reports/phase-report-61-n1-results-2026-12-16.md`.
  - No wrong "did not happen" with up-to-date reads. Only 616 executions in 83 runs could have shown
    one (`reports/n1-exposure-count-2026-12-29.json`).
  - "Unknown" fell from 69.0% to 33.9% of executions. With another writer it fell only from 70.1% to 56.6%.
  - With outdated reads the rule was wrong 27 times (10% outdated) and 133 times (50% outdated).

**Evidence missing**

- **Any real API with such a total.** The paper says this is untested.
- A registered test of how the benefit shrinks as other writers get busier. The existing comparison was
  made after the data were seen.

**Weakest point.** "Both proofs are a few lines, the intuition is in a vendor's blog, and you name no
real service where it applies."

**What would complete it**

| Step | Machine time |
|---|---|
| Literature: open and cite testable operations, Aerospike and detectable objects (2002.11378) | none |
| Survey: read the documentation of about 20 real APIs and record which expose such a total, how fresh it is, and who else moves it. **This matters most** | none |
| Experiment: 4 write rates, 3 crash points, 15 runs each, registered first (180 runs) | about 1.7 h |

**Verdict: SMALL BUT REAL.** A survey that finds real cases would make it clearly more useful. It would
still be a small theorem.

---

## 2. (c) Never re-sending against looking again

**Claim.** When the provider's answers are late, a system that never re-sends misses real effects without
noticing, while one that re-sends and looks again causes duplicates but reports almost all of them.

**Example.** You pay a bill and the app crashes. The bank shows no payment, because its list is a minute
behind. System A writes "not paid" and stops: the money is gone and nobody is told. System B pays again,
looks once more, sees two payments and raises an alarm: you paid twice, but you know.

**Closest prior work**

| Work | What it has | What is different here |
|---|---|---|
| [Li, 2609.29095](https://arxiv.org/abs/2609.29095) (Propositions 1 and 2 and the wait-then-verify text read) | Proves that looking before a retry can duplicate when the first call lands late. Also measures what waiting costs | It covers half of our result. We add the system that never re-sends, and the look *after* a second call |
| [Xu, 2611.23353](https://arxiv.org/abs/2611.23353) (abstract and searched passages) | Shows that avoiding duplicates and learning the outcome are separate | We make the answers late or outdated |
| [Abrich, 2611.39728](https://arxiv.org/abs/2611.39728) (Section 3, read in phase 113) | Retries only if a late commit is unlikely enough | A policy for the same choice, not this comparison |

The choice between "at most once" and "at least once" is much older than all of these.

**Evidence we have.** `reports/combined-baseline-analysis-2026-12-30.json`, registered before collection
in `reports/phase-report-112-combined-baseline-prediction-2026-12-30.md`. Counts out of 180 executions:

| Answers | System | Silent failures | Effects applied twice | Declared unknown |
|---|---|---|---|---|
| 10 s late | AEP-full | 0 | 0 | 3 |
| | B4cr | 0 | 0 | 10 |
| 60 s late | AEP-full | **64** | 0 | 11 |
| | B4cr | **1** | **60** | 72 |
| 30% outdated | AEP-full | 14 | 0 | 4 |
| | B4cr | 4 | 15 | 18 |

- With prompt, truthful answers there was no difference in silent failures: none in 360 crashed
  executions for either system.
- With 30% outdated answers, the paper rightly says we cannot tell which fails silently less often.

**Evidence missing**

- **A curve.** We have two delays, both chosen by us, and one waiting time (20 s). AEP fails at 60 s
  because it was told that 20 s is enough.
- The same systems told to wait longer. In phase 113's *simulation*, a long fixed wait removed the
  problem for both.
- The cost in time, how late real services are, and a public copy of the raw runs. They are only on this
  machine.

**Weakest point.** "You broke the assumption your own system relies on, and it failed. The other system
won because of a last look that you designed for this case." The paper admits both. Without that look,
B4cr fails silently 60 times.

**What would complete it**

| Step | Machine time |
|---|---|
| Experiment: AEP-full and B4cr, 4 delays, 2 waiting times, 18 runs each (288 runs), registered first | about 14 to 22 h |
| Literature: read Li's waiting experiment in full, to be sure the curve is not already there | none |
| Archive the raw runs | none |

**Verdict: SMALL BUT REAL**, as a measurement only. It is not a new principle, and it favors the other
system on silent failures. With the curve it becomes a useful design guide. Without it, it is close to
the line.

---

## 3. (d) Detection when the record is lost

**Claim.** If a crash can destroy the note saying "I am about to act", you detect the lost effect only if
the note was safely on disk before you acted.

**Example.** You write "sending payment" on a whiteboard, send it, and the board is wiped. Nobody knows
that you paid. If you may send only after the note is in the safe, that cannot happen. But when the safe
is broken, you send nothing at all.

**Closest prior work**

| Work | What it has | What is different here |
|---|---|---|
| [Elnozahy et al., rollback-recovery survey](https://www.cs.utexas.edu/~lorenzo/papers/SurveyFinal.pdf) (Section 2.3 read) | The "output commit problem": before a message goes to the outside world, the system must ensure its state "will be recovered despite any future failure". It credits Strom and Yemini, 1985 | **Little. It is the same rule** |
| [Rebello et al., ATC 2020](https://www.usenix.org/system/files/atc20-rebello.pdf) (Redis part read; already cited) | Failed disk flushes make Redis 5.0.7 lose data that it had confirmed | We count the effect on an outside call, on a newer Redis |
| [Promptly Crashed, 2612.18011](https://arxiv.org/abs/2612.18011) (abstract and searched passages) | Agents act on data that a power loss then removes | Files, not outside calls |

**Evidence we have**

- AEP-full lost 0 of 300 effects; the version without the disk check lost 282 of 300. Registered, and
  repeated in a later session with the same counts: `reports/record-loss-v2-analysis-2026-12-23.json`,
  `reports/record-loss-v4-analysis-2026-12-28.json`.
- **A standard Redis setting does as well.** With `appendfsync always`, that version lost 0 of 300:
  `reports/record-loss-v5-analysis-2026-12-28.json`.
- A pilot on real engines lost no record with DBOS on PostgreSQL at its shipped settings (0 of 20), and
  the follow-up survey advised against a full study: `reports/phase-report-111-engine-pilot-2026-12-30.md`,
  `reports/phase-report-111b-engine-survey-2026-12-30.md`.

**Evidence missing.** A real power cut, other fault timings, and a production system that fails this way
at its default settings.

**Weakest point.** "This is write-ahead logging. AEP-full lost nothing because it sent nothing: it
completed 0 of 300 calls. A one-line Redis setting gives the same protection."

**What would complete it**

| Step | Machine time |
|---|---|
| Literature: cite the output commit problem and present the result as a confirmation of it | none |
| Optional: 5 fault timings, 2 systems, 300 executions each | about 4.3 h |

**Verdict: NOT AN INNOVATION.** Keep it as evaluation: it shows what the disk check is for. No experiment
listed here would change the verdict.

---

## 4. (a) Tagged amounts

**What I took it to mean.** The definition is in the missing prompt. I used the meaning suggested by the
branch name and by option X2 in `docs/38`: the caller chooses an amount that other writers cannot
produce, so that a change in the total reveals its own call.

**Claim.** If our call adds an amount that other writers' amounts can never imitate, a shared total can
prove that our call happened, and not only that it did not.

**Example.** Everyone else pays whole rupees into an account. We pay 500.07. The balance goes from
10,000.00 to 12,500.07: the 7 paise show that our payment arrived. If one other person also pays amounts
with paise, the 7 proves nothing.

**The exact condition.** Suppose others may add any number of amounts from a set F, our call adds exactly
t, and both readings are exact and up to date. Every possible rise can then be decided **if and only if
the greatest common divisor of F does not divide t**.

*Proof.* A rise is undecidable when it equals both t + f and f′, for two totals f and f′ that others can
produce, that is, when t = f′ − f. The differences of such totals are exactly the multiples of gcd(F). ∎

I also checked 7,152 small cases by computer without a mismatch. In practice, **one other writer who uses
arbitrary amounts is enough to break it**: Proposition 2 then applies again. Tagging does not beat
Proposition 2. It replaces one of its assumptions.

**Error in `docs/38`, option X2.** It asks only that t is not a *sum* of the others' amounts. That is not
enough. If others add 2 or 3 and we add 1, a rise of 3 is either "3 by others" or "ours plus 2". Of 2,330
small cases that X2's wording accepts, 1,498 cannot always be decided. Its own example, multiples of a
fixed amount, is right.

**Closest prior work**

| Work | What it has | What is different here |
|---|---|---|
| ["Kode unik" in Indonesian e-commerce](https://doi.org/10.30641/dejure.2019.v19.503-516) (abstract only) | Shops add a unique code to the amount of a bank transfer, or subtract it | **Little.** There the payee uses it; here the caller would, after a crash |
| [Stripe, micro-deposits](https://docs.stripe.com/payments/ach-direct-debit/set-up-payment) (opened) | Two small deposits whose amounts the customer confirms, to verify an account | Amounts carry the proof there too |
| Aerospike, as above (opened) | Recommends tagging a write with a unique id, and asks whether a client can identify its update "in another way" | We would put the tag in the number itself |
| [Signature codes, 2206.10735](https://arxiv.org/abs/2206.10735) (abstract only) | Codewords chosen so that a sum reveals which ones were added | The general theory for several calls at once |
| `docs/38`, option X2 (14 December) | Our own note, which put the idea out of scope: "one unknown writer breaks it" | The same idea |

**Evidence we have.** The proof above. Nothing else: no code, no experiment.

**Evidence missing**

- Everything measured. The mock provider adds a fixed step per call, and other writers add 1 each, so
  neither can carry a tag today.
- A real service that shows a total, lets the caller choose the amount, and whose other writers are known.
- Whether changing an amount is acceptable at all. The abstract on "kode unik" reports legal uncertainty,
  because the buyer pays a different sum.

**Weakest point.** "You must know every other writer's amounts, and you must change how much money moves.
Anyone who controls that much can put a reference in the payment instead." An outdated reading also still
gives a wrong "did not happen".

**What would complete it**

| Step | Machine time |
|---|---|
| Proof: write the condition out with S0 to S5, for one call and for several | none |
| Literature: a proper search in payments and patents, which I did not do | none |
| Experiment: 3 versions (no reading, plain total, tagged), 6 crash points, 3 kinds of other writers, 15 runs each (810 runs), after adding amounts to the mock provider | about 7.5 h |

**Verdict: NOT AN INNOVATION.** With the experiment and one real service it could become small but real,
as an extension of (b). I do not see it becoming more.

---

## Limits of this report

- **Not opened:** the literature on testable operations. The usual source (Bernstein, Hsu and Mann, 1990)
  was not accessible to me; its catalogue abstract does not mention the idea, and a course page I tried
  requires a login. What I say about it comes from `docs/38`, which also had not confirmed the wording.
  **Read it before submitting (b).**
- **The search was short:** arXiv, OpenAlex and a few public pages. Some OpenAlex queries were refused.
  "Not found" does not mean "not done".
- **Run times** come from measured sessions: 33.2 s per run in the experiment on (b); 89 s (AEP-full) and
  254 s (B4cr) per run with answers 60 s late; 5.1 s per execution for (d). They cover collection only.
  The upper figure for (c) allows for a waiting time of 90 s instead of 20 s.
- **I ran no experiment and did not repeat any analysis.** I read the counts for (c) and (d) from the
  analysis files named above, and those for (b) from its count file and the generated paper numbers.
