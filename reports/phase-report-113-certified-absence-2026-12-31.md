# Phase 113: is certified absence worth building? (2026-12-31)

**NO-GO, as a contribution and as a variant for this paper.** Three reasons:

1. **Most of it is published.** arXiv 2611.39728 (29 November 2026) certifies online how often a
   read-back misses an applied call, and acts on "absent" only once that is certified. What it does
   not have is our source of labels, the acknowledged calls.
2. **A fixed long wait does about as well.** In simulation, waiting 600 s had as few silent failures
   as the certificate, or fewer, in 6 of 8 conditions, without a warm-up. In the seventh (heavy
   tail) the certificate is better, because it refuses to answer. In the eighth both fail. What the
   certificate mainly saves is waiting time.
3. **It fails where it is needed most.** After a timeout, acknowledged calls say nothing about
   the open call. The certificate is then valid for the wrong calls and hides the failure.

The gain does not belong to AEP either: B4cr with the same audit gains as much.

**The stop rule was a close call.** You asked me to stop if the idea has been done. I read that as
this exact idea, with acknowledged calls as labels. I did not find that, so I went on. If you count
the certified gate itself as the idea, it has been done, and Section 1 is the whole answer.

**More urgent than this idea:** the text that phase 112's registration fixes for its results is not
in the paper yet (Section 7).

No system was built or run, AEP-full is unchanged, and no registered data were collected.
**Every number marked (sim) is simulated**; the lags and fault rates are our choices.

## 1. Prior work

I opened every page cited here. "Abstract" means that I read no more than that.

### The closest: AdaptiveCommitJIT, in arXiv 2611.39728 (Section 3 read in full)

| | AdaptiveCommitJIT | Our idea |
|---|---|---|
| What is certified | the chance that an applied call is still invisible after a wait *t*, for a grid of waits | the same, for a schedule of asks |
| Statistics | exact Clopper-Pearson, corrected for the grid and for every look | an e-process; no correction needed (Section 2) |
| If not certified | wait longer or hand over to a person | the same |
| **Labels** | **the unknown calls themselves, settled later by a person or an audit** | **acknowledged calls** |
| Stale answers | excluded: an answer "does not flip once the record is visible" | covered, by asking several times |
| Drift | an adaptive margin with a proved bound on duplicates | a sliding window, no proof |
| Tested | simulation; its live runs use simpler rules | simulation |

Its labels come from the calls that matter, so it needs no transfer assumption. Ours are free, but
biased exactly where the assumption fails. **That trade is all that is left as new.**

### The five papers you named

| arXiv | Relation to this idea |
|---|---|
| 2609.29095 (LIMBO) | Proves that no rule based on looking is exactly-once without a bound on the time in flight. Tests waiting for a given bound; does not estimate one |
| 2610.15884 (RetryBench) | Scores whether a retry was justified. "Not found" may be stale there. No calibration |
| 2612.22975 (SafeRetry-Bench) | Whether models use keys and look-ups. No calibration |
| 2608.02645 (Verified Tool Calls) | Looks before a retry, names delayed visibility and wrong negatives. No bound |
| 2610.41453 (Evidence-guided recovery) | "Absence is not automatically a certificate"; takes the delay as declared |

### Neighbours

- **Measuring staleness.** PBS (1204.6082) predicts the chance that a read *t* seconds after a write
  sees it. Wada et al. (CIDR 2011) measure it from the client. Pileus (SOSP 2013) has clients keep
  a sliding window, send active probes and estimate whether a node is fresh enough. Facebook
  (SOSP 2015) injects reads to all replicas to monitor consistency. So reading extra to learn how
  fresh reads are is old.
- **Practice.** Amazon's EC2 guide tells callers to repeat the look-up with growing waits, up to a
  few minutes. That is the fixed long wait.
- **Statistics (abstracts).** Learn then Test (2110.01052), its sequential version (2409.15844),
  risk-controlling prediction sets (2101.02703), conformal risk control (2208.02814), time-uniform
  confidence sequences (1810.08240), betting (2010.09686), covariate shift (1904.06019), adaptive
  conformal inference (2106.00170). Robust Learn-then-Test (2612.40035) covers agents whose test
  data are attacked.
- **Learning from positive and unlabeled data (1811.04820, abstract).** Our setting: acknowledged
  calls are labeled positives, unknown calls are unlabeled.
- **Failure detectors (Chen, Toueg, Aguilera 2002; abstract, from its OpenAlex record).** Choosing
  parameters to meet an error target when the delay behavior is unknown.

**Limits of the search:** arXiv and OpenAlex only. Semantic Scholar refused my requests. I did not
search patents or engineering blogs.

## 2. The guarantee

**Setting.** An unknown call is asked about at ages a₁ < … < a_m. For an applied call, L is the first
ask that shows it. Test *j* says "not applied" if asks 1 to *j* all did, so it is wrong when L > j.
Its false-absence rate is θ_j = P(L > j), which never grows with *j*.

**Assumptions**

- **A1.** An acknowledged call was applied.
- **A2.** The audited calls are independent and share one distribution of L.
- **A3 (transfer).** For an applied unknown call, independent of the audit, P(L > j) ≤ θ_j for
  every *j*. It may be easier to see than an acknowledged call, not harder.

**Procedure.** Take audited calls in the order they were *sent*, and count a call for test *j* only
when its ask *j* is due. Counting calls when they are *found* would count the fast ones first and
make the rate look too low. With S misses in n calls, and weights w on rates t < α,

  E_j(n) = Σ_t w_t (t/α)^S ((1−t)/(1−α))^(n−S).

Test *j* is certified once E_j has reached 1/δ. An unknown call is recorded as not applied at the
first ask *j* for which some test i ≤ j is certified. If there is none, it is recorded as unknown.

**Theorem.**
(a) Under A1 and A2, with probability at least 1−δ, no test with θ_j ≥ α is ever certified, however
many tests there are and however often one looks.
(b) With A3 as well, on that event, each applied unknown call is recorded as not applied with
probability below α. Over N such calls, the expected number of false records is at most (α+δ)N.

**Proof.** *(a)* If θ_j ≥ α, the expected factor per call is θt/α + (1−θ)(1−t)/(1−α). It is linear
and decreasing in θ and equals 1 at θ = α, so it is at most 1. E_j is then a nonnegative
supermartingale that starts at 1, and by Ville's inequality it ever reaches 1/δ with probability at
most δ. For several tests, let j* be the last with θ_j ≥ α. The bad tests are exactly 1 to j*. Any
call missed by test j* is missed by every shorter test, so S_j ≥ S_j* at every n. E falls as S grows,
so E_j ≤ E_j*. A wrong certificate of any test therefore requires E_j* to reach 1/δ: probability at
most δ, without a correction for m. *(b)* The ask J at which the rule stops depends only on the
audit, and L is independent of it. The record is wrong only if L > J. Some i ≤ J is certified, so
P(L > J) ≤ θ_J ≤ θ_i < α. Off the event at most all N are wrong. ∎

**What is random:** the lags of the audited and the unknown calls, not which calls are unknown.

**Warm-up.** No valid method can certify α from n clean calls unless (1−α)^n ≤ δ. At δ = 5% that is
**59 acknowledged calls for α = 5%, 299 for 1%, 2,995 for 0.1%**, per endpoint.

### What it does not say

**It bounds missed effects, not wrong records.** If a share *p* of the unknown calls was applied, the
share of "not applied" records that are wrong is pθ/(pθ + 1−p). If all were applied, as after a crash
that follows the reply, *every* such record is wrong, whatever the certificate says. Acknowledged
calls reveal nothing about *p*.

### When A3 holds

| Why the outcome is unknown | A3 |
|---|---|
| The caller crashed after the reply arrived | Plausible: the crash has nothing to do with the provider |
| The caller crashed while waiting | Only in part. A share *r* of these calls would have timed out, so the rate is bounded by θ_j + r, not θ_j. With the harness's 15% timeouts that is a weak bound |
| The call timed out, or the server failed | **Not plausible.** What delayed the reply can delay visibility. The call may also still be on its way |

**Without A3 there is no guarantee, and no cleverer rule repairs that.** Take two worlds with the
same acknowledged calls. In one, timed-out calls are never applied. In the other, they all are, and
show only after the last ask. All observations agree until then. A rule that says "not applied" in
the first world says it equally often in the second, where it is always wrong. This is LIMBO's
Proposition 1 with an audit added: the audit does not help.

### Standard or new

- **Standard:** the e-process, Ville's inequality, using that nested tests need no correction, and
  the gate itself (2611.39728).
- **New, as far as I found:** acknowledged calls as labels, the transfer assumption stated by cause,
  the bound θ + r, and stale answers handled by repeated asks. **None of this is a new method. It is
  an application with a caveat.**

## 3. Simulation

`scripts/simulate_certified_absence.py`; all numbers in
`reports/certified-absence-simulation-2026-12-31.json`. For each condition: 100 streams of 2,000
calls to one AUTH endpoint, one call every 30 s on average, with the harness's 15% timeouts
(applied) and 5% server errors (not applied), plus 5% crashes, half of them before sending. Asks at
20, 25, 30, 40, 60, 90, 120, 180, 300 and 600 s. α = 1%, δ = 5%.

**The basic error matches phase 112's registered runs.** Among applied, recovered AUTH calls,
AEP-full lost 58 of 58 at 60 s late (simulated rate 100%) and 13 of 59, 22%, with stale answers
(simulated rate 30%).

**(sim) Silent failures per 1,000 calls.** About 233 of 1,000 calls have an unknown outcome.

| Condition | AEP-full | Fixed 600 s | Uncertified | Certified + window | B4cr | B4cr, fixed 600 s | B4cr, certified |
|---|---|---|---|---|---|---|---|
| Prompt | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| 10 s late | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| 60 s late | 160.7 | **0** | 0 | 0 | 7.7 | 0 | 0 |
| 30% stale | 47.2 | **0** | 1.1 | 0.3 | 5.6 | 0 | 0.01 |
| Heavy tail | 52.3 | 3.3 | 0.2 | **0** | 9.1 | 3.4 | 0 |
| Drift, 5 to 60 s | 79.6 | **0** | 0.9 | 0.2 | 3.6 | 0 | 0.2 |
| Timed-out calls 60 s late | 139.6 | **0** | 138.0 | 108.5 | 150.6 | 0 | 116.8 |
| Timed-out calls 1 h late | 138.3 | 138.3 | 137.8 | 108.5 | 149.6 | 149.0 | 117.5 |

In the last two rows the certificate's lower count is only its warm-up, when it trusts nothing.

**(sim) What it costs, for AEP**

| | AEP-full | Fixed 600 s | Uncertified | Certified + window |
|---|---|---|---|---|
| Declared unknown per 1,000, prompt | 0 | 0 | 0.2 | 15.2 |
| the same, 60 s late | 0 | 0 | 0.4 | 15.8 |
| the same, heavy tail | 0 | 0 | 73.8 | 78.0, all it could not find |
| Reads per call, prompt | 0.2 | 0.9 | 1.0 | 1.1 |
| the same, 60 s late | 0.2 | 1.7 | 6.0 | 6.1 |
| Time until a true absence is settled, prompt | 22 s | 600 s | 27 s | 146 s, warm-up included |
| Acknowledged calls before the first certificate (median) | none | none | 20, by rule | 341 |

**Findings**

- **The fixed wait is the baseline to beat, and the certificate really beats it on silent failures
  only under the heavy tail**, where 2.2% of calls are still invisible after 600 s. There the
  certificate never opens, and the system declares everything it cannot find.
- **What the certificate buys is time**, and only for calls that were never applied. All others are
  found at the same ask either way.
- **With α = 5%** the median warm-up falls to 67 calls. Under the heavy tail the certificate then
  has 3.2 silent failures against 3.5 for the fixed wait (sim): no real gain.
- **Certifying is better than guessing, but the difference is small here.** With a test slightly
  too bad (rate 1.2α) and 5,000 looks, the plain estimate was trusted at some point in 93% of
  streams and the certificate in 2% (sim). In the table above that is 1.1 against 0.3.
- **Without the window, drift defeats it:** 79.6 silent failures, as many as AEP-full (sim).
- **The certificate itself held:** wrong in at most 2% of streams in any stationary condition; 5%
  was allowed (sim).
- **Certifying only crashed calls** left 2.9 silent failures with timed-out calls 60 s late, about
  12% of applied crashed calls (sim). That is the *r* of Section 2.

**Does the gain belong to AEP? No.** The audit helps B4cr as much. What stays AEP's own is what
phase 112 already says: it never applies an effect twice.

## 4. Can the system see that the assumption is violated?

**Partly: only if the effect becomes visible while the system still asks.**

**The check.** Keep asking about every unknown call until 600 s, whatever was recorded. A call that is
found was applied, so it is a labeled call of the kind that matters. If found calls of one cause fail
the certified test more often than α explains, stop trusting that test for that cause.

| (sim) | Certified, no check | With the check |
|---|---|---|
| Timed-out 60 s late: wrong when first recorded | 108.5 | 0.7 |
| the same, still wrong at the end | 108.5 | 0 |
| Timed-out 1 h late: wrong at the end | 108.5 | **108.5** |
| Streams with a false alarm, where the assumption holds | | 0 |
| Reads per call, timed-out 60 s late | 1.3 | 2.4 |

- **It mostly works before harm is done**, because unknown calls found during the warm-up already
  show the difference.
- **It is blind beyond the last ask**, and Section 2 shows that any check must be. The only trace is
  many unknown calls that are never found, which looks the same as calls that were never applied.
- **Most of its benefit needs no certificate.** AEP-full that records as it does today, keeps asking
  and corrects the record ends with the same silent failures as the fixed wait in every condition
  (sim). Until the correction, the record is wrong.

## 5. Design

The simulation does not support building the certified variant, so there is no full design. If you
decide otherwise, this is the smallest honest experiment:

- **Variant:** a new recovery module beside AEP-full with the ask schedule, the window, the check,
  and the audit counts kept in Redis per endpoint. Timed-out calls are trusted only after the check.
- **Arms:** AEP-full; AEP with a fixed 600 s wait; the certified variant. **B4cr with the fixed wait
  must be a fourth arm**, or a reviewer will ask for it.
- **Conditions:** 60 s late, 30% stale, timed-out calls 60 s late, timed-out calls 1 h late. The
  last two need a new fault in the mock provider: today it delays all calls alike.
- **Size:** a certificate needs one long stream, not runs of 10 executions. At α = 5%: 120
  executions per stream, 3 streams per arm and condition, 48 streams.
- **Run time: about 15 to 19 hours**, from 4.4 to 7 s per execution in phase 112's AEP-full runs
  (one short run; the average of 54) plus a 10-minute tail per stream. At α = 1% (500 executions)
  37 to 55 hours. B4cr waits inside its worker and would take longer; that is not included.

**The cheaper alternative**, if you want AEP to improve here at all, is the late look of Section 4:
keep asking after "not applied" and correct the record. It is ordinary engineering, needs no
theorem, and is no contribution.

## 6. The strongest objection

> "Waiting ten minutes gives the same result with no warm-up and no assumption about acknowledged
> calls. Your certificate differs from it mainly after timeouts, and there your own assumption fails
> and the certificate is wrong without a sign. The gate is AdaptiveCommitJIT's, and your baseline
> gains as much from it as your system."

I have no good answer. The partial one is that nobody knows in advance that ten minutes is enough,
and the certificate can say when it is not (the heavy tail). That is true of the acknowledged calls
only.

## 7. What can be finished

**By 14 January (abstract)**

- **Put phase 112's registered text into the paper.** The readings were `COMBINED_MATCHES_AEP`,
  `NEITHER_FAILS` (10 s), `AEP_FAILS_MORE` (60 s) and `BOTH_FAIL` (stale). For these the registration
  requires a sentence in the abstract, C1 and Section 1. Three passages are now out of date or wrong: "We did not build
  a workflow with both" (`01-introduction.tex`, line 121, and `appendix.tex`, line 2500) and "AEP is
  for the case where these cannot be relied on" (`08-threats.tex`, lines 42 and 43). B4cr appears
  nowhere in `paper-icml` today. The abstract has a limit of 250 words.
- No claim about certified absence.

**By 22 January (paper)**

- **Cite 2611.39728**, which the paper does not do yet. It is the closest work on when to believe an
  empty read-back.
- At most a short paragraph in the limits: a longer settlement time or repeated asks repair the
  late and stale cases for AEP and B4cr alike; the lag of acknowledged calls can be measured, but it
  does not carry over to timed-out calls. If simulated numbers are used, they must be labeled so.
- The experiment of Section 5 would fit into the time, but I advise against it: it would add a
  mechanism that a fixed wait matches.

## 8. Limits of this phase

- Lags are independent between calls. A real outage makes them late together, which breaks A2 and
  favors every method shown here.
- The fixed wait and the last ask are both 600 s, and most simulated lags are far below that.
- With so many timeouts and errors the counts per 1,000 calls say nothing about real endpoints.
- The simulator has no unit tests, and nobody recounted its results independently.
- The check's 1% level is not corrected for repeated looks. A false alarm costs only an "unknown".

## 9. Files

New, all uncommitted: `prompts/phase-113-certified-absence-2026-12-31.md`,
`scripts/simulate_certified_absence.py`, `reports/certified-absence-simulation-2026-12-31.json`, this
report. No existing file was changed. `check_prereg_order.py` reports `failing: 0` and only the known
phase 63 file. I did not run the test suite, because no existing code changed. The simulation takes
under two minutes:

```
.venv/bin/python scripts/simulate_certified_absence.py --json OUT.json
```
