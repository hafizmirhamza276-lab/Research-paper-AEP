# Phase 87: ICML 2027 scouting report (ranked weaknesses and improvements)

1. Scope: scouting only. No paper, code or frozen result was changed; nothing is staged or committed.
2. As built, the paper is honest and well tested, but a hostile reviewer has three easy rejections: venue fit, "true by construction", and claims wider than their proofs.
3. Venue fit: the introduction itself says the problem is "not a learning problem". That sentence should go first.
4. Overclaim: the abstract and C2 promise a tightness result "per class" for "any protocol". Proposition 2 covers one class and one recovery record.
5. Contradiction: the abstract says detection does not come from the barrier, with no scope. Section 6.3.1 and our own TLA+ model limit that to faults that leave the record readable.
6. Contradiction: "AEP's two silent columns are empty, everywhere measured", yet RQ5 records 223 lost effects for AEP-full under stale reads.
7. Prior art: the "only AEP" sentence rests on a 14-row table that omits seven agent-era works our own appendix or Section 7 discusses.
8. Prior art: arXiv 2609.29095 states a proof close to our S4 condition; our appendix calls it a "framing".
9. Best value: a consistency pack (P1), an agent-tool reframing (P2), a four-class theorem (P3), an honest comparison table (P4), a protocol figure in the body (P5).
10. Cheap addition: a post hoc fit of the N1 benefit to exp(-rho W) (P6). The pooled fit holds; one crash point misses.
11. Higher risk, real upside: a survey of public API documentation (P7), and the already pre-registered record-loss cell (P8).
12. P8 is built but never rehearsed on a device. It needs root and may come out void, so it is time-boxed to 2027-01-08.
13. Drop: the N5 study, new baselines, real endpoints, larger TLA+ bounds. Keep the k-read corollary (P9) only if there is slack.
14. Space: the anonymous body is at 7.95 of 8 pages, so every addition is paired with a named cut.
15. Dates: title and abstract frozen 2027-01-08, abstract submitted by 01-12 (deadline 01-14), paper uploaded by 01-20 (deadline 01-22).

---

## 1. State checks and method

| Check | Result |
|---|---|
| `git fetch` | nothing new |
| `main` = `origin/main` = `HEAD` | yes, `f9f4e38` |
| Working tree before this phase | clean except the untracked phase-63 prediction file |
| Phase number | 87 (86 was the last used in `prompts/`) |
| "OPUS REVIEW" section | empty, so there was nothing to check |
| Anonymous body length | 7.95 pages (`scripts/check_icml_pages.py --sections paper-icml/main-anon.pdf`); 46 pages in total |

**What I read.** In full: the body sections and abstract, `docs/44`, and the phase-76 report. In part: `appendix.tex` (the figures, model, protocol, evaluation, N1 and prior-art parts closely; artifact and most of the threats section only by outline), `docs/41` to `docs/43`, the N1 results report, the N5 reports, `docs/38`, and the phase-54 plan, pre-registration and rehearsal.

**What I fetched.** The arXiv abstract pages of 2609.29095, 2611.31554, 2608.03836 and 2606.20520, on 2026-12-22. I read the abstracts only. Every statement below about those papers needs a full-text check by the author.

**What I computed.** One exploratory re-analysis of the frozen N1 `summary.json` files (P6), run from a scratch directory. The SQLite files were not opened.

**What is judgement.** Benefit and cost scores, author hours and page budgets are my estimates. Page budgets must be confirmed by the page gate.

---

## 2. The hostile review, in one paragraph

"The paper logs an intent before an API call, never retries, and says 'unknown' when it cannot tell. That such a system has no silent duplicates follows from its definition, and the authors' own ablation shows the expensive part (the fsync barrier) does not matter for the headline result. The new endpoint class is tested on a mock whose counter rises exactly when a call is applied, so the soundness and benefit results could only fail through a bug. No evidence is given that such endpoints exist. The abstract claims a per-class tightness result that the paper does not contain. The body sends me to the appendix 51 times and never shows the protocol. The introduction says this is not a learning problem. I agree, and suggest a systems venue."

Most of this can be answered with what the repository already holds.

---

## 3. Weaknesses, most decisive first

| # | Weakness | Evidence |
|---|---|---|
| W1 | **Venue fit.** The body denies being about learning. | `paper-icml/sections/01-introduction.tex`: "This is a systems fact, not a learning problem". The agent evaluation (C5) is switched off in this build. |
| W2 | **Claims wider than the proofs.** "Any protocol", "per class". | `main.tex:298`, `01-introduction.tex:61,75`. Proposition 2 (`04-protocol.tex`) covers only the negative-only class, and only rules that read one given record. |
| W3 | **Main text, appendix and model disagree.** | Eight items, listed under P1. |
| W4 | **Novelty against prior art.** The "only AEP" claim depends on which rows are in the table, and the closest ancestors of the new class are not cited. | `07-related.tex`; `supp:tab:related`; `docs/38` section 9 names three ancestors, none of them in `refs.bib`. |
| W5 | **The body does not show the protocol.** | Section 4 opens by pointing to the appendix for the eight steps. The body has 51 appendix pointer phrases (29 in Section 6), one table and two figures. The caption of Table 1 is 269 words. |
| W6 | **N1's H1 and H2 hold by construction.** | At q=0 and rho=0 the mock aggregate rises if and only if the call is applied. The removed share therefore equals the oracle's fraction (0.351 and 0.351). |
| W7 | **Mock only: does the class exist?** | `08-threats.tex`: "whether any production API exposes such an aggregate ... untested". |
| W8 | **The central decomposition is one-sided.** | `app:eval-scope`: the cell that would decide it "is pre-registered, and it has not been collected". |
| W9 | **S5 (fresh read) is fragile and cannot be bought with time.** | `docs/38` section 3.3. H3: 27 and 133 unsound refutations at q=0.1 and q=0.5. |

### Novelty against the three named papers (from abstracts only)

- **2609.29095 (Li).** This is the most dangerous overlap.
  - It has an effects ledger, twelve fault modes and 25,930 episodes. Its service contracts include *optional* keys and *missing read paths*, so "AEP addresses the case beneath, where no key is available" is weaker than our text suggests.
  - It also *proves* that no verification-only policy is exactly-once under late commits without a bound on in-flight time. Our S4 is such a bound. We should cite the proof as a proof and say that S4 is where we assume the bound.
  - What remains ours: the declared-ambiguity outcome, the negative-only class with soundness and tightness, and the record/barrier ablation under real process and store kills.
- **2611.31554 (Trofimov and Novikov).** It supports our motivation and competes little. The identifier result comes from a pilot of 17 episodes with one local model. Our body reports it without that caveat; our appendix has it.
- **2608.03836 (Khan).** It covers a different layer (persistence and resume). Its formal evidence is stronger than ours: a TLAPS proof with 196 obligations and a verified core. We should not compete on formal depth. We should say that our propositions are paper proofs, as the paper already does.

---

## 4. Proposals

Effort is split three ways. "Drafting" is my working time in a later phase, including builds and tests. "Author" is time only a person can spend. "Compute" is machine time.

### P1. Consistency pack (fixes W3)

**Items**

| | Where | Problem | Fix |
|---|---|---|---|
| a | Abstract, `main.tex` | "Detection comes from the record ... not from the durability barrier" has no scope. `formal/configs/b3-no-barrier-restart.cfg` is expected to fail `NoLostEffect`, and Section 6.3.1 scopes the claim. The IEEE abstract already carries the scope. | Add "for every fault that leaves the record readable". |
| b | `06-evaluation.tex:49` | "Everywhere measured" is false once RQ5 is counted: AEP-full has 223 lost effects at q>0 (`\NegOnlyDisagreeUnsound`). | "Empty across the matrix", plus a pointer to H3. |
| c | `06-evaluation.tex:82` | "The residual is set by the endpoint, not the protocol". `app:eval-residual` says the positive-only rate is a property of the protocol *and* of the read-back keying, and `supp:provable` says a third barrier would reduce it. | "The residual's floor is set by the endpoint". |
| d | Table 1 caption | It says Section 6.3.1 gives the [0, 4.77%] bound and Section 6.1 explains the unequal pooling. Neither does; both moved to the appendix. | Correct the two pointers and shorten the caption. |
| e | `06-evaluation.tex:61` | "Significant at p = 9.4e-155" uses an execution-level test that ignores run clustering, although Section 6.1 calls such tests descriptive. | Report the rates with the frozen run-clustered intervals and drop the p-value. |
| f | `07-related.tex` and appendix | The pilot caveat is missing for 2611.31554, and the proof in 2609.29095 is called a "framing". | Reword after the full-text read. |
| g | Appendix | `supp:negonly` cites `sec:threats` for an explanation that now sits in the appendix. The caption of `supp:tab:related` cites "three subsections" that no longer exist in the body. Appendices C and I largely repeat each other. | Fix the pointers and merge C with I. |
| h | `01-introduction.tex`, trilemma | "Exactly three things can happen" omits a correct resolution, which is what the authoritative class always reaches in Table 1. | "When the outcome cannot be resolved, exactly three things can happen". |

- **Claim it allows:** none new. It removes contradictions a reviewer could quote.
- **Evidence:** exists, in the files named above.
- **Effort:** drafting under 1 h; author about 1 h to review; compute is two paper builds and the test suite.
- **Risk:** low. The Table 1 caption is generated by `scripts/paper_tables.py` and shared with the IEEE paper, so it needs an ICML-only variant from the generator, never a hand edit.
- **Place and budget:** main text; frees about 0.10 page, mostly from the caption.
- **Removed to make room:** nothing needed.
- **Gate:** a wording check that fails on "everywhere measured", on "any protocol" without a theorem reference, and on an abstract detection sentence without its scope. Shown failing on today's text first.

### P2. Reframe for agent tool calls (fixes W1)

- **Change:** delete "not a learning problem". Open with the tool-calling setting and use *published* measurements as motivation. The abstract of 2609.29095 reports that frontier models duplicate in 56% and 74% of episodes when a read-back cannot reveal the outcome. Then state our question: *what can any caller, learned or scripted, soundly conclude at that point, and what should the tool interface return?*
- **Claim it allows:** "We characterise what a tool interface can soundly tell its caller after an ambiguous write, per endpoint capability." It makes no claim about how models react to our typed outcome.
- **Evidence:** external and citable; the numbers must be checked in the full text. Our own evaluation uses scripted callers, and the paper must keep saying so.
- **Effort:** drafting under 1 h; author 3 to 5 h, mostly reading the three papers; no compute.
- **Risk:** medium. A reviewer may say the framing promises an agent study, so the scripted-caller sentence must sit in the introduction. `scripts/check_no_ai_language.py` blocks some model-related terms outside cited titles, so the text should say "tool-calling agents". Cited percentages need entries in `paper-icml/prose-number-allowlist.txt`.
- **Place and budget:** abstract, Section 1 and the title if wanted; net zero pages.
- **Removed to make room:** the current opening paragraph and part of Section 1.4.
- **Gate:** the language, prose-number and page gates, plus a check that the introduction contains the scripted-caller sentence.
- **Deadline effect:** title and abstract must be final before 2027-01-14.

### P3. A four-class decidability theorem (fixes W2)

- **Statement to prove (draft):** *Consider any caller protocol with its own durable store that issues one mutation, where requests and responses can be lost and the caller can crash at any step.*
  - *No-readback: there are two executions with the same caller state and the same later observations, one with the call applied and one without.*
  - *Positive-only: the same holds whenever the lookup does not return "applied".*
  - *Negative-only: the same holds whenever a1 - a0 >= d and foreign writers exist (Proposition 2), and never when a1 - a0 < d (Proposition 1).*
  - *Authoritative: no such pair exists once the call has settled.*
  - *So a protocol that is never silently wrong must declare ambiguity on exactly those observations.*
- **Why it covers "any protocol":** the pair is "request dropped in the network" against "applied, response lost". No extra local write separates these two, including the third barrier. A third barrier changes *how often* the pair arises, not *whether* it exists. This also repairs item (c) of P1.
- **Claim it allows:** the abstract's "per class" sentence becomes true, and the title idea becomes a theorem.
- **Evidence:** mostly exists. `docs/38` sections 3, 4 and 4.1 have the negative-only proofs and the positive-only pair. `formal/configs/no-readback.cfg`, `positive-only.cfg`, `base.cfg` and `negative-only.cfg` cover soundness in the bounded model. The no-readback and authoritative cases still have to be written out.
- **Effort:** drafting 1 to 2 h; author 3 to 4 h to check the proof line by line; no compute.
- **Risk:** correctness is the main one. The argument is classical, so the text must present the *per-class frontier* and the new class as the contribution, not the indistinguishability method. It must also relate S4 to the proof in 2609.29095.
- **Place and budget:** statement in Section 4 (+0.20 page), proof in the appendix.
- **Removed to make room:** Section 2 reduced to two sentences inside Section 1 (about -0.13); Section 5 merged into the setup (about -0.07).
- **Gate:** a small script that builds the pair for each class and fails if the two observation sequences differ, or if it finds a pair for the authoritative class. `scripts/check_capability_lattice_matches_table.py` can be extended so that Figure 1 must agree with the theorem.

### P4. An honest comparison table in the body (fixes W4)

- **Change:** replace "only AEP answers no / yes" with a compact table. Rows: durable execution, idempotency keys, Olive, Verified Tool Calls, Sovereign Execution Broker, LogAct, 2609.29095, 2608.03836, testable operations, AEP. Columns: needs endpoint support, has a typed unknown outcome, sound negative evidence under foreign writers, evidence type.
- **Why the current sentence is unsafe:** our own appendix says the Sovereign Execution Broker "refuses retry after possible invocation absent durable or target-side evidence". A reviewer can read that as reporting *unknown*. It is not in the table. Neither are Verified Tool Calls, LogAct, ACRFence or the three 2026 studies.
- **Missing ancestors:** `docs/38` section 9 names testable non-undoable operations (Bernstein; Gray and Reuter), detectable objects (arXiv 2002.11378) and Aerospike's in-doubt generation re-read. None is in `paper-icml/refs.bib`. The first is the direct ancestor of the negative-only class. Our difference is that we drop the exclusive-device assumption and prove that only the negative direction survives.
- **Claim it allows:** "Among the compared designs, AEP is the one that gives sound negative evidence from a shared aggregate under foreign writers." Use it only if the reading confirms it.
- **Evidence:** partly in the repo (`supp:tab:related`, `app:related`, `docs/38` section 9). The new rows need a source check.
- **Effort:** drafting about 1 h; author 4 to 6 h of reading, shared with P2; no compute.
- **Risk:** misdescribing someone's work. Each cell needs a source line in a comment. The anonymity gate already handles the cited Khan.
- **Place and budget:** Section 7, +0.20 page.
- **Removed to make room:** the long 2026-studies paragraph, which the table replaces (about -0.20).
- **Gate:** `scripts/verify_refs.py`, plus a check that every row has a citation key and a source comment, and that the phrase "only AEP" does not appear.

### P5. Show the protocol in the body, cut the pointers (fixes W5)

- **Change:** one timeline figure with the eight steps, the two durable points, the six crash points, and what recovery concludes at each for each class. Fold most appendix pointers into one sentence per section.
- **Claim it allows:** none new. The reader can follow the paper without the appendix.
- **Evidence:** exists: `app:protocol-ordering`, `tab:crashpoints`, and `paper/generated/table-ambiguity-by-crashpoint.tex` for the per-crash-point values.
- **Effort:** drafting 1 to 2 h including layout rounds; author about 1 h; compute is paper builds.
- **Risk:** page limit. Low risk to correctness if the values come from the generated table.
- **Place and budget:** Section 4, +0.25 page.
- **Removed to make room:** RQ4 reduced to one sentence (about -0.10); the ratio argument in Section 9.1 (about -0.08); pointer sentences (about -0.10).
- **Gate:** a figure check modelled on `scripts/check_icml_crashpoint_figure.py` that compares the figure's data with the CSV, plus a pointer budget (for example at most 25 in the body) that today's text fails.

### P6. A benefit law for the new class (fixes W6)

- **Change:** say plainly that H1 and H2 at q=0 and rho=0 check the implementation. Move the weight to the informative result: foreign writers remove the benefit at a rate set by rho times the window W between the two reads.
- **Scouting result (post hoc, exploratory, not a frozen or pre-registered number):** arm N, q=0, rho=1/30 per second, executions with no applied effect and both reads recorded. Predicted value: the mean of exp(-rho W_i) from each execution's own two read timestamps. Interval: run-clustered bootstrap, 4,000 resamples.

| Crash point | n | runs | median W | observed refuted | predicted | 95% interval of the difference |
|---|---|---|---|---|---|---|
| after_intent_before_barrier | 150 | 15 | 26.6 s | 0.433 | 0.413 | [-0.060, 0.094] |
| after_barrier_before_dispatch | 150 | 15 | 27.3 s | 0.320 | 0.403 | [-0.157, -0.002] |
| all with both reads | 320 | 47 | 26.8 s | 0.381 | 0.408 | [-0.082, 0.030] |

- **How to read it:** the pooled data are consistent with the law. One of the two large cells falls below it, with an interval that just excludes zero. Both facts must be reported. The three smaller crash points have 5 to 8 executions each and say nothing alone. W hardly varies (25.5 to 29.6 s), so these data test *one point* on the curve, not its shape.
- **Second check, same status:** at rho=0, unsound refutations per applied call that was read back were 27/311 at q=0.1 and 133/298 at q=0.5, close to q itself.
- **Claim it allows:** "In a post hoc analysis, the pooled benefit under foreign writes is consistent with exp(-rho W)", which gives a design rule: the class pays off when rho W is well below 1. `docs/38` section 7 wrote this model down before collection, which helps, but it was not a registered hypothesis.
- **Evidence:** exists: `experiments/results/n1-negative-only-2026-12-15/*/summary.json`, fields `a0_read_wall_ms`, `a1_read_wall_ms`, `refuted_by_aggregate`, `applied_effects`.
- **Effort:** drafting about 1 h with a tracked script and macros; author under 1 h; compute is seconds.
- **Risk:** pre-registration discipline. It must be labelled post hoc and must not touch the four verdicts.
- **Place and budget:** one sentence in Section 6.6 (+0.05), table in the appendix.
- **Removed to make room:** the "H1's count is vacuous" passage, shortened (about -0.10).
- **Gate:** the script regenerates the macros from the frozen files and fails on drift, and a wording check requires "post hoc" next to the macro.

### P7. Survey of public API documentation (fixes W7)

- **Change:** classify a fixed list of public API documents (payments, messaging, ledgers) into the four classes: idempotency key offered, lookup semantics, and any documented monotone aggregate such as a sequence number or an append-only list.
- **Claim it allows:** "Of n surveyed public API documents, k describe an endpoint of class X." It says what the *documentation states*, never how production behaves.
- **Evidence:** does **not** exist. `docs/41` section 3.3 says the real-endpoint survey is not done. `paper-icml/refs.bib` has only two vendors' idempotency pages (Stripe and Adyen) and two AWS workflow pages.
- **Fit with this phase's rules:** a documentation survey is not on the list of allowed kinds by name. I read it as a comparison table, but the author should confirm.
- **Effort:** drafting about 1 h for the protocol and table; author 6 to 10 h for reading and a second pass; no API calls and no spend.
- **Risk:** the answer may be "no surveyed document offers the aggregate". That would be reported, and it would weaken C2. The list and the coding rules must be committed before reading. Vendor pages change, so each entry needs an access date.
- **Place and budget:** one sentence in Section 3 or 9 (+0.08), table in the appendix.
- **Removed to make room:** part of "The mock provider's realism" (about -0.08).
- **Gate:** a check that every row has a URL, an access date and a quoted sentence, and that the counts in the text equal the counts in the table file.

### P8. Collect the pre-registered record-loss cell (fixes W8)

- **What it is:** AEP-full against B3 with a device that fails writes honestly (`error_writes`), then a Redis kill and restart. 30 runs per arm, 300 executions per arm.
- **Status:** pre-registered on 2026-09-24 and pinned in `reports/prereg-blobs.json`. The code is built and unit-tested. It has **never run on a real device** (`reports/phase-54-build-and-rehearsal-2026-09-24.md`, sections 3.1 and 5). No `experiments/results/b1-record-loss-*` directory exists.
- **Claim if the prediction holds:** "Under a fault that destroys the record, B3 loses effects and AEP-full does not, because the barrier withholds dispatch." The decomposition becomes two-sided. Section 10 of the pre-registration already fixes the permitted wording for every outcome.
- **Effort:** compute about 1 h plus about 10 min of provisioning (the repository's estimate, from the earlier write-loss session); drafting 1 to 2 h for analysis and report; author 2 to 3 h at a terminal, because `sudo` needs a password.
- **Risk: a void cell.** One concern to settle in rehearsal, which I have not tested:
  - After an append-only-file error, Redis refuses further writes.
  - B3 still needs two Redis calls before it dispatches (`app:eval-irreducible`). If the refusal arrives first, B3 is blocked too, and both arms read zero.
  - Check 2 of the pre-registration requires a canary write to *fail*, which is the same condition that would block B3. The order of the canary and B3's calls therefore matters.
  - Any change must be a dated amendment, committed before data.
- **Other risks:** it runs on the same host as everything else, and the device must be restored after each run.
- **Place and budget:** two sentences in Section 6.3.1 (+0.08), detail in the appendix.
- **Removed to make room:** the sentence "a prediction we have not tested" and the one before it (about -0.05); the rest comes from P5's cuts.
- **Gate:** `scripts/check_prereg_order.py` already has the entry. The four delivery checks and the stop rule (more than 6 void runs of 60) are fixed in the pre-registration.
- **If void or not run:** the paper keeps today's honest wording. Nothing is lost except time.

### P9. A weaker freshness assumption (fixes W9)

- **Statement (draft):** *Let recovery take k reads after the settlement lag and use their maximum. If S0 to S4 hold and at least one of the k reads is fresh, then max - a0 < d still implies the call was not and will not be applied.* Proof idea: the maximum is at least the fresh read, so Proposition 1 applies; a stale value is an earlier value of a non-decreasing counter, so it can only be lower.
- **Claim it allows:** S5 can be relaxed from "the read is fresh" to "one of k reads is fresh". The error falls as q^k only if staleness is independent between reads, which replica lag usually is not.
- **Evidence:** the proof is short. A TLA+ pair is needed: at most one stale read of two must pass, two stale reads must fail. `formal/AEP.tla` has a single-read action today. The rule is **not implemented** in `aep_core/core/intent_recovery.py`, and the paper would have to say so.
- **Effort:** drafting 1 to 2 h including the model change; author about 2 h; compute is minutes per configuration (`negative-only` took 96 s on 4 workers, and an extra read enlarges the state space).
- **Risk:** it adds a rule the system does not run, and it changes the TLA+ configuration counts, which are generated macros.
- **Place and budget:** appendix, plus one clause in Section 4.3 (+0.03).
- **Removed to make room:** one pointer sentence in Section 4.3.
- **Gate:** the two configurations in `scripts/run_tlc.sh`, one expected to pass and one to fail.

---

## 5. Ranking

Benefit and cost run from 1 (low) to 5 (high). Cost combines effort and risk. The scores are judgement, not measurement.

| Rank | Proposal | Fixes | Benefit | Cost | Ratio | Body pages (net) | Decision |
|---|---|---|---|---|---|---|---|
| 1 | P1 Consistency pack | W3 | 4 | 1 | 4.0 | -0.10 | Do now |
| 2 | P2 Agent-tool reframing | W1 | 5 | 2 | 2.5 | 0.00 | Do |
| 3 | P3 Four-class theorem | W2 | 5 | 2 | 2.5 | 0.00 | Do |
| 4 | P4 Comparison table | W4 | 4 | 2 | 2.0 | 0.00 | Do |
| 5 | P5 Protocol figure, fewer pointers | W5 | 4 | 2 | 2.0 | -0.03 | Do |
| 6 | P6 Benefit law (post hoc) | W6 | 3 | 1.5 | 2.0 | -0.05 | Do |
| 7 | P7 API documentation survey | W7 | 4 | 3 | 1.3 | 0.00 | Do if the author agrees it is in scope |
| 8 | P8 Record-loss cell | W8 | 4 | 3.5 | 1.1 | +0.03 | Try, time-boxed |
| 9 | P9 k-read corollary | W9 | 2 | 2 | 1.0 | +0.03 | Only with slack |

The estimated net change is about -0.12 page, so the plan fits only if the listed cuts are really made. The order of work should be cuts first, additions second.

---

## 6. Recommended plan

| Dates | Work | Exit test |
|---|---|---|
| Dec 22 to 24 | P1. Author starts reading 2609.29095, 2611.31554 and 2608.03836 in full. | Both builds pass; the new wording check fails on the old text |
| Dec 25 to 29 | P3 statement and proof; P4 rows and references. On Dec 29, record the N5 no-go. | Author has signed off the proof; every table row has a source |
| By Dec 31 | Author: OpenReview account (`docs/44`, row OR). | Account active |
| Dec 30 to Jan 4 | Cuts, then P5 and P2. If P7 is approved: commit its protocol, then read. | Body at or below 8.00 pages in both builds |
| Jan 4 to 8 | P6. P8: one rehearsal run, then collect only if all four delivery checks pass. | P8 stops on Jan 8 whatever its state |
| Jan 8 | Freeze title, abstract and claims. | No new claim after this date |
| Jan 9 to 12 | Full read by a person outside the project; submit title and abstract. | Submitted by Jan 12 (deadline Jan 14) |
| Jan 13 to 19 | Fixes only. Rebuild the PDF and the anonymous supplement; run the readiness script. | `scripts/check_icml_submission_ready.sh` exits 0 |
| Jan 20 | Upload. | Two days before the Jan 22 deadline |

**If time runs short,** drop in this order: P9, P8, P7, P6. P1 to P5 are the plan.

### What to drop, and why

- **N5 agent study.** Not proposed.
  - The pilot has not run, and it needs paid API calls, which this project's current rules forbid.
  - The last safe go date is 2026-12-29 (`docs/41` section 6.3).
  - It would need 1.5 body pages (`docs/41` section 3.2), and the body has 0.05 free.
  - 2609.29095 already reports a ledger-graded study with 25,930 episodes, which reduces what N5 would add.
- **New baselines or a second production engine.** No time for a fair, pre-registered comparison.
- **A real endpoint.** It would need a provider agreement and would invite production claims.
- **Larger TLA+ bounds or a machine-checked proof.** High cost, and 2608.03836 is already stronger there.
- **More latency work.** Reviewers will not decide on RQ3.

---

## 7. Limits of this report

- The four arXiv papers were read as abstracts only. Any of them could change P2, P3 or P4.
- The P6 numbers are exploratory. The script lives in a scratch directory and must be rewritten as a tracked, tested script before any number enters the paper.
- The P8 concern about Redis refusing writes is reasoning from documented behaviour and our appendix, not a test.
- I did not run TLC, the test suite or a paper build in this phase.

## 8. Findings outside scope (not acted on)

1. `docs/44` row F6 tells the author to upload `paper-icml/main.pdf` to the paper checker, while row D2 submits `main-anon.pdf`. If the code is tied to a file, the anonymous build is the one to check.
2. `docs/44` still has one row marked BLOCKED. It must be resolved before the full-paper deadline.
3. `supp:provable` says a third barrier would convert "one crash point's" ambiguities. `docs/38` section 10 notes that it would also cover `after_intent_before_barrier`.
4. The comment at the top of `scripts/run_tlc.sh` still says nine of sixteen configurations must fail. The generated macros say 16 of 26.

## 9. Files

- Created: `prompts/phase-87-icml-scout-2026-12-22.md`, `reports/phase-report-87-icml-scout-2026-12-22.md`.
- Modified: none.
