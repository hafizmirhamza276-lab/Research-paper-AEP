# 38 — NEGATIVE_ONLY_READBACK: a fourth reconciliation class (design, soundness, tightness)

Phase 55 (N1.1). Design only: no protocol code, no paper edits. The prompt is
`prompts/phase-55-n1-design-2026-12-14.md`; the report is
`reports/phase-report-55-n1-design-2026-12-14.md`. All numbers below come from
`scripts/analyse_n1_prediction.py` (test: `tests/test_n1_prediction_analysis.py`)
or from `paper/generated/numbers.tex`, and are quoted with their source.

---

## 1. Definition

Today a connector declares one of three classes
(`aep_core/core/connector_contract.py:36-45`), and
`PERMITTED_READBACK_RESULTS` (`:78-97`) fixes what each may assert:

| Class | Can prove APPLIED | Can prove NOT_APPLIED |
|---|---|---|
| `AUTHORITATIVE_READBACK` | yes | yes |
| `POSITIVE_ONLY_READBACK` | yes | no (`:215-222`: named contract violation) |
| `NO_READBACK` | no | no (never queried, `:189-192`) |
| **`NEGATIVE_ONLY_READBACK` (new)** | **no** | **yes, from an unchanged monotone aggregate** |

**Definition (aggregate).** A NEGATIVE_ONLY connector cannot look a request up.
It exposes, for each request it may receive, an *aggregate identity* `g` (a
ledger, an account statement, an append-only log, a counter) and a read
`read_aggregate(g)` returning a value in a totally ordered set (in practice a
non-negative integer). Examples: a ledger's last sequence number, a statement's
line count, an append-only log's length, a cumulative posting counter.

**Definition (the rule).** Under the lease and before the intent CAS, the
runner reads `a0 = read_aggregate(g)` and stores `(g, a0)` in the
`NONE → ABOUT_TO_FIRE` record, so the barrier acknowledgment that authorizes
dispatch also covers `a0`. After a crash, recovery waits for `reconcile_after`
(the existing settlement mechanism) and reads `a1 = read_aggregate(g)`:

| comparison | conclusion | intent target |
|---|---|---|
| `a1 == a0` (more generally `a1 - a0 < d` when `d` is declared, §4 Prop. 1′) | REFUTED: this mutation has no effect | `FAILED_CONFIRMED` |
| `a1 > a0` (`a1 - a0 >= d`) | cannot separate own effect from foreign writes | `PERMANENTLY_AMBIGUOUS` |
| `a1 < a0` | impossible under S1 and S5: an assumption is violated | `PERMANENTLY_AMBIGUOUS`, reason names the violation |
| read failed / unparseable / no baseline recorded | no evidence | budgeted `RETRY` (UNKNOWN), as today |

APPLIED is never asserted from the aggregate.

**Who compares.** The *protocol* compares `a1` with the recorded `a0`. The
connector returns a raw value and never a `ReadbackResult`. That way a connector
cannot claim NOT_APPLIED on its own; it can only report a number, and the
conclusion follows from the declared assumptions plus the durable record. The
assumptions are still self-declared, as the class is today (docs/22 R2-5).

---

## 2. Assumptions S0–S5 and how a violation shows in the oracle ledger

Notation: real time `t`; `A_g(t)` is the committed value of aggregate `g` at
time `t` (right-continuous step function); `A_g(t⁻)` is its left limit. `σ` is
the instant this intent's first request byte leaves the worker. `t_m` is the
instant this mutation becomes visible in `A_g` if it is applied. `ρ0` is the
response time of the `a0` read; `ι1` is the invocation time of the `a1` read.

**S0 is new: it is not in the prompt's list.** §3 explains why it was added and
why the addition is a definitional premise, not a rescue.

| # | Assumption (precise form) | Violation shows in the oracle ledger as |
|---|---|---|
| **S0 — identity** | `a0` and `a1` are reads of the same aggregate `g`, and every place this mutation can take effect is covered by `g`. `g` is bound into the immutable intent record. | an intent REFUTED by N1 whose fingerprint has ≥ 1 row in `applied_mutations` on a resource **outside** the aggregate's scope (for example another shard or target). |
| **S1 — monotone** | `A_g` is non-decreasing under every writer: `s ≤ t ⇒ A_g(s) ≤ A_g(t)`. No reset, wrap, compaction, rollback or delete. Read-visible values are committed values. | any two oracle snapshots of the aggregate with a later value below an earlier one. In the mock, `simulated_state.effect_count` only grows (`experiments/mock_api/ledger.py:424-428`), so a violation has to be injected on purpose. |
| **S2 — positive step** | If this mutation is applied, then `A_g(t_m) ≥ A_g(t_m⁻) + d` for some declared `d > 0`. In words: application always moves the aggregate (no zero-amount postings, no no-op upserts). | an applied row for the intent's fingerprint, with the aggregate snapshot before `t_m` equal to the one after. |
| **S3 — baseline before dispatch** | `a0 = A_g(τ0)` for some `τ0 ≤ ρ0 < σ`. `(g, a0)` is in the record that the dispatch-authorizing barrier acknowledges. If that record is lost, there is no acknowledgment, so there is no dispatch (the existing chain: docs/22 §3.2 B). `(g, a0)` is immutable after creation. | an applied row whose `applied_at_ms` precedes the intent's recorded baseline read time. A dispatch with no durable baseline would show as an applied row for an intent whose record has no `aggregate_baseline`. |
| **S4 — settled** | `t_m < ι1`: every effect of this intent is visible in `A_g` before the `a1` read is issued. This is the existing `reconcile_after` mechanism (`aep_core/core/intents.py:836-841`; `formal/AEP.tla:477-487`, `ReconcileDelayCovers`). It must also cover the provider's own delay in *reflecting* an applied effect in the aggregate (batch posting), not only the request's landing. | an applied row with `applied_at_ms` later than the recovery's `a1` read time, or a row applied before the read but reflected in the aggregate only after it. |
| **S5 — fresh `a1`** | The `a1` read reflects every effect committed before it was invoked: `a1 ≥ A_g(t)` for all `t < ι1` (read-your-writes or stronger, measured against all writers). | an N1 REFUTED intent with ≥ 1 applied row (all other assumptions intact). The retry that follows then shows as an **undetected duplicate**: two applied rows for the step. |

**Asymmetry.** Only `a1` must be fresh. A stale `a0` (lagging, so
`a0 ≤ A_g(ρ0)`) makes the rule *more* conservative: `a1 > a0` becomes more
likely. Only a read that returns an *uncommitted* value that is later rolled back
can push `a0` too high, and that already violates S1 on read-visible values.

---

## 3. Soundness, adversarially

### 3.1 Proposition 1 (soundness)

> **Proposition 1.** Under S0–S5, if recovery observes `a1 = a0` (or more
> generally `a1 - a0 < d`), then this intent's mutation has not been applied,
> and it will not be applied later.

*Proof.* Suppose the mutation is applied, with visibility instant `t_m`.
Causality gives `σ < t_m`, and S3 gives `τ0 ≤ ρ0 < σ`, so `τ0 < t_m`. S4 gives
`t_m < ι1`, so S5 gives `a1 ≥ A_g(t_m)`. Then

`a1 ≥ A_g(t_m) ≥ A_g(t_m⁻) + d ≥ A_g(τ0) + d = a0 + d`,

using S2 for the second inequality and S1 (with `τ0 < t_m`) for the third. All
reads are of the same `g` (S0). So `a1 - a0 ≥ d > 0`, which contradicts
`a1 - a0 < d`. "Not later" follows from S4: no effect of this intent lands after
`ι1`. ∎

Two by-products of the proof:

- **The lease is not used.** Soundness does not depend on mutual exclusion.
  Any other writer, including another AEP intent on the same aggregate, enters
  only through S1, which lets it increase `A_g` and nothing else. The lease is
  still needed for P1. It is not needed for Proposition 1.
- **`a1 < a0` is a detector.** Under S1 and S5, `a1 ≥ A_g(ρ0) ≥ a0`. Observing
  `a1 < a0` therefore proves that an assumption failed, and the rule escalates
  rather than refutes.

### 3.2 Enumeration: every way to get `a1 = a0` while the mutation was applied

Actors: AEP worker (W), recovery (R), foreign writer (F), stale read (SR),
late-landing in-flight request (L), lost intent record (LR). The question for
each row: can this produce `a1 = a0` with the mutation applied, and if not, what
excludes it?

| # | Interleaving | Can it give `a1 = a0` ∧ applied? | Excluded by |
|---|---|---|---|
| 1 | W reads `a0`, dispatches; m lands; R reads `a1` after `reconcile_after` (the normal case) | No: `a1 ≥ a0 + d` | S1, S2, S4, S5 (Prop. 1) |
| 2 | F writes between the `a0` read and the dispatch | No: F only raises `A_g` | S1 |
| 3 | F writes between the dispatch and the `a1` read, any number of times, concurrently with `t_m` | No: increases add up | S1 |
| 4 | F *decrements* (refund as delete, reversal, compaction, counter reset or wrap, epoch rollover) cancelling m's `+d` | **Yes** if allowed | **S1** |
| 5 | m applied, then the provider rolls it back by decrementing (compensation, failed commit that had been visible) | **Yes** if allowed | **S1** (read-visible values are committed and never decrease) |
| 6 | m applied with zero step (zero-amount posting under a sum aggregate, no-op upsert) | **Yes** if allowed | **S2** |
| 7 | SR on `a1`: a lagging replica or cache returns a value from before `t_m` | **Yes** | **S5**. This is the dangerous case: REFUTED, then the retry duplicates |
| 8 | SR on `a0`: lagging value | No: `a0` lower makes `a1 > a0` more likely (conservative) | S1 (no assumption on `a0` freshness needed) |
| 9 | Read-uncommitted `a0`: speculative high value that is later rolled back, after which m adds `+d` and `a1 = a0` | **Yes** if allowed | **S1** on read-visible values (the observed sequence decreased) |
| 10 | L: request in flight when R reads `a1`; it lands after the read | **Yes** | **S4** (`reconcile_after` covers the dispatch window plus the settlement lag; formal model `no-reconcile-delay` shows what breaks without it) |
| 11 | L': provider accepted m before `ι1` but reflects it in the aggregate only after `ι1` (batch or deferred posting) | **Yes** | **S4**, read as "visible in `A_g`" (§2) |
| 12 | F5 pause: W passes preflight, stalls past the lease, then transmits after `reconcile_after` | **Yes** | **S4**. This is the *existing* declared F5 residual (`docs/06-phase2-design.md:249-252`, docs/22 F5). AUTHORITATIVE `NOT_APPLIED` has exactly the same exposure, so N1 adds no new exposure |
| 13 | W crashes between the `a0` read and the intent CAS | No: no record, so no dispatch | (no conclusion is drawn; S3) |
| 14 | LR before ack: the intent (with `a0`) is lost in the pre-ack window | No: no ack, so no authorization and no dispatch (docs/22 R2-1) | **S3** |
| 15 | LR after ack (catastrophic storage loss, docs/22 R2-2 / NC-6) | No *unsound REFUTED*: with no record there is no `a0` and N1 draws no conclusion. (A re-execution may duplicate; that is NC-6 and predates N1.) | S3 (N1 never refutes without a durable baseline) |
| 16 | AOF rewind (R1-3) restores an older ledger version | No: the baseline is immutable per intent, and a rewind loses whole newer intents (case 15) rather than rewriting `a0` | S3 (immutability in the Lua `immutable` list is an implementation requirement, §6) |
| 17 | R runs twice or concurrently on the same intent | No: each run reads its own `a1 ≥` the true value; the claim CAS fences the second resolver | S1, S5 (plus P1 fencing, not needed for soundness) |
| 18 | Retry after a sound REFUTED: attempt 2 records its own `a0' ≥ a1`; attempt 1's late effect lands during attempt 2 | Not possible: attempt 1 cannot land after its `ι1` | S4 |
| 19 | Two AEP intents (different executions) share one aggregate | No: each is a foreign writer to the other | S1 |
| 20 | `a0` and `a1` read from different aggregates (configuration or profile change between dispatch and recovery; m lands on a shard `g` does not cover) | **Yes** | **Not S1–S5 as worded → S0** |
| 21 | Precision loss: sequence numbers above 2^53 stored as JSON numbers decode to the same double in Lua `cjson`, so distinct `a0` and `a1` compare equal | **Yes** in an implementation | Not a model case: values must be stored as decimal strings and compared as exact integers (§6). Recorded as an implementation hazard, not an assumption |
| 22 | Clock: `reconcile_after` is Redis `TIME`, landing is provider time | **Yes** if the settlement lag under-covers skew | S4 (the same real-time assumption the model imports; `formal/README.md` §5 exclusion 4) |

**Verdict.** Every interleaving of the listed actors (rows 1–19, 22) that can
yield `a1 = a0` with the mutation applied is excluded by exactly one or two of
S1–S5. **No interleaving of those actors escapes.**

Row 20 is not an interleaving of the listed actors. It is a mismatch between
what was recorded and what is read. S1–S5 as worded in the prompt silently
assume that both reads are of one aggregate that covers the mutation. I make
that premise explicit as **S0** and do not count it as a gap in the soundness
argument, for two reasons. The proposition's terms (`a0`, `a1`, "the aggregate")
are undefined without it. And the existing protocol enforces the analogous
premise for request identity in exactly this way: the request binding is
immutable and re-checked (`aep_core/core/intents.py:303-336`). The finding to
carry forward is that **the prompt's S1–S5 list is incomplete without S0**, and
any paper statement of Proposition 1 must include it. Row 21 is an
implementation hazard that would make the code unsound while the model stays
sound, so it is a requirement in §6.

### 3.3 What S5 costs to establish

S5 is the one assumption the protocol cannot buy with time: waiting longer
helps S4, not S5. A lagging replica can lag by any amount. S5 therefore has to
be a property of the read path: the leader, a linearizable read, a quorum read,
or a read carrying a session token issued after `σ`. The experiment (§8) probes
it as the stale-read level `q`, and H3 predicts the failure.

---

## 4. Tightness

**Observation model.** At decision time recovery has the durable intent record
`ρ` (status, timestamps, binding, `(g, a0)`) and the sequence of reads
`a1 ≤ a2 ≤ …` it chooses to make after `reconcile_after`. Nothing else
(the class's evidence is `a0` and the reads, and nothing more).

> **Proposition 2 (tightness).** Fix `d`, the largest step S2 guarantees. Assume
> S0–S5 and that foreign writers may increase `A_g` by any positive amount (or by
> any multiple of a granularity `γ` that divides `a1 - a0 - d`). For every
> unresolved record `ρ` and all values `a0` and `a1 ≥ a0 + d`, there are two
> executions `E_app` and `E_not`, both satisfying S0–S5, that produce the same
> observation `(ρ, a0, a1, a2, …)`, where the mutation is applied in `E_app` and
> not in `E_not`. Hence no sound recovery rule can output CONFIRMED or REFUTED
> on any observation with `a1 - a0 ≥ d`, and the sound REFUTED region
> `{a1 - a0 < d}` of Proposition 1 is maximal.

*Proof (indistinguishability).* Take the worker's trace up to the last durable
write that produced `ρ`, identical in both executions.

- If `ρ` is ABOUT_TO_FIRE (authorized or not), then in `E_not` the worker dies
  before transmission (crash point `after_barrier_before_dispatch`), and in
  `E_app` it dies after transmission (`mid_dispatch`), with the request landing
  before `reconcile_after`. The supplementary proves these leave identical
  durable state (`paper/supplementary.tex`, `supp:provable`: "identical in
  everything durable"). The authorization key is not barriered and expires by
  TTL before `reconcile_after` (docs/22 R2-7), so it does not separate them
  either.
- If `ρ` is FIRED_UNCONFIRMED (the response was lost or unclassified), then in
  `E_not` the request was transmitted and dropped before the provider applied it
  (F4, `CONNECTION_DROP_MID_TRANSMISSION`), and in `E_app` it was applied and the
  response was lost. Both leave the same `FIRED_UNCONFIRMED` record.

Now the aggregate. In `E_app`, m lands with step `d` and foreign writers add
`a1 - a0 - d` (zero foreign writes if `a1 - a0 = d`). In `E_not`, foreign
writers add `a1 - a0`. Both satisfy S1 (only increases), S2 (in `E_app`; it is
vacuous in `E_not`), S3, S4 (all writes complete before `ι1`) and S5 (reads
exact). Both give `a1`. Any later reads `a2, a3, …` are matched by identical
foreign writes after `ι1` in both executions. The observations coincide.
A rule that outputs REFUTED errs on `E_app` (silent duplicate on retry). One
that outputs CONFIRMED errs on `E_not` (lost effect). So a sound rule must
output neither. ∎

**Corollaries.**

- *With `d` undeclared* (S2 only says "some `d > 0`"), take `E_app` with step
  `a1 - a0` itself: the region is exactly `{a1 = a0}`. That is the rule the
  prompt states. **Correction to the prompt's wording.** The prompt says no
  sound rule can resolve "any execution with `a1 > a0`". That holds when `d` is
  undeclared or equals the aggregate's unit (integer counters, `d = 1`). When a
  larger `d` is declared (a sum aggregate whose mutation adds a known minimum
  amount), `0 < a1 - a0 < d` is also soundly REFUTED (Proposition 1 covers it).
  Tightness then holds at `a1 - a0 ≥ d`, not at `a1 > a0`. The implementation
  recommended in §6 uses `d = 1` on integer aggregates, where the two
  statements coincide.
- *Repeated reads do not help.* Monotonicity makes `a1 > a0` permanent, so
  re-reading is futile. That is why the rule escalates on `a1 > a0` at once
  instead of spending the P3 budget.

**What would resolve `a1 ≥ a0 + d` (all out of scope).**

| Extra assumption | Resolves | Why out of scope |
|---|---|---|
| X1 **Exclusive writer**: no foreign increments on `g` during `[τ0, ι1]`, at most one AEP intent in flight per `g` (a per-aggregate lease), and m's step exactly `d` | `a1 - a0 = d ⇒ APPLIED`, `= 0 ⇒ REFUTED`. The class becomes authoritative for that aggregate | Not checkable from outside; it holds only for a dedicated sub-account or device (the "testable device" setting, §9) |
| X2 **Arithmetic separation**: m's step `d` is not reachable as a sum of foreign steps (for example foreign steps are multiples of `γ` and `d mod γ ≠ 0`) | `(a1 - a0) mod γ` reveals m | Requires knowing every foreign writer's step set; one unknown writer breaks it |
| X3 **Known foreign rate** `λ` | Nothing *soundly*. Gives a posterior `P(applied | a1 - a0)`, usable only as an operator risk acceptance (the record already carries `risk_acceptance_id`) | Probabilistic, not sound; contradicts fail-closed |
| X4 **Per-request witness** | That is POSITIVE_ONLY or AUTHORITATIVE | A different class |

### 4.1 Proposition 3 (composition with POSITIVE_ONLY)

> **Proposition 3.** A connector offering both a positive-only lookup and an
> aggregate (call it `POSITIVE_ONLY + NEGATIVE_ONLY`) soundly concludes
> CONFIRMED when the lookup returns APPLIED and REFUTED when `a1 - a0 < d`. When
> both fire at once, at least one assumption (POSITIVE_ONLY truthfulness or
> S0–S5) is violated, and the result must be CONFLICT → PERMANENTLY_AMBIGUOUS.
> **The combination is strictly weaker than AUTHORITATIVE.**

*Proof of "strictly weaker".* The defining weakness of POSITIVE_ONLY is that
its lookup may fail to find an applied mutation (docs/06:352; docs/22 NC-7), so
UNKNOWN is a legal answer in `E_app`, and it is the only answer in `E_not`. Take
Proposition 2's pair with `a1 ≥ a0 + d` and the lookup returning UNKNOWN in
both. The combined observation is identical, so the combination leaves the pair
unresolved. An AUTHORITATIVE endpoint must answer NOT_APPLIED in `E_not` and
APPLIED in `E_app` (`connector_contract.py:81-88`, `:208-214`). So the two
classes are not equivalent. They coincide only under X1 (no foreign increments),
or when the lookup is complete, which would make it AUTHORITATIVE on its own. ∎

What the combination does buy, measured on the frozen POSITIVE_ONLY cells (§7):
every POSITIVE_ONLY execution still ambiguous in the frozen matrix was *not*
applied (63/63), so absent foreign writes the composition would have resolved
all of them.

---

## 5. The protocol change

### 5.1 Sequence diagram (runner)

`→` is a call, `⇒` a durable write. Brackets name the existing checkpoint
(`experiments/harness/crash_points.py:59-100`). **Bold** marks what is new.

```
Worker W                 Redis (AEP store)            Provider P (aggregate g)
   |  acquire lease ---------> SET NX PX aep:lock     |
   |        [AFTER_LEASE_ACQUISITION_BEFORE_INTENT_CAS]   (= before_intent_write)
   |  prepare + vault binding                          |
   |  **read_aggregate(g) --------------------------->|  returns a0  (τ0 ≤ ρ0)
   |  **[AFTER_AGGREGATE_READ_BEFORE_INTENT_CAS]   (new crash boundary)
   |        [DURING_INTENT_CAS]                         |
   |  CAS NONE→ABOUT_TO_FIRE ⇒ record incl. **(g,a0)** (immutable)
   |        [AFTER_INTENT_CAS_BEFORE_DURABILITY_BARRIER]  (= after_intent_before_barrier)
   |  WAITAOF 1 0 (barrier) -> ack covers (g,a0)       |
   |  authorize_dispatch (consumes ack) -> aep:dispatch-auth
   |        [AFTER_DURABLE_ABOUT_TO_FIRE_BEFORE_PREFLIGHT]  (= after_barrier_before_dispatch)
   |  preflight (lease, PTTL, version, status, binding, auth)
   |  verify -> VerifiedDispatch                        |
   |        [AFTER_PREFLIGHT_BEFORE_REQUEST_TRANSMISSION] (= mid_dispatch, deferred kill)
   |  mutate ---------------------------------------->| σ ... applies at t_m: A_g += ≥d
   |  <------------------------------------------------| response (maybe lost)
   |        [DURING_RESOLUTION_CAS]  (= after_response_before_resolution)
   |  CAS → FIRED_CONFIRMED / FAILED_CONFIRMED / FIRED_UNCONFIRMED
   |        [AFTER_RESOLUTION_CAS_BEFORE_DURABILITY_BARRIER] (= after_resolution_before_barrier)
   |  WAITAOF                                           |
   |  release lease                                     |

Recovery R (after now ≥ reconcile_after = prepared_at + T_client + B + settlement_lag)
   |  acquire lease; re-read; eligible?                 |
   |  if ABOUT_TO_FIRE: claim CAS → FIRED_UNCONFIRMED ⇒ + WAITAOF
   |  **read_aggregate(g) ---------------------------->|  returns a1 (ι1 ≥ reconcile_after; S5 read path)
   |  **compare(a0, a1) in protocol code:
   |      a1 - a0 < d  → NOT_APPLIED  → FAILED_CONFIRMED  (reason negative-only-aggregate-unchanged)
   |      a1 - a0 ≥ d  → PERMANENTLY_AMBIGUOUS (negative-only-aggregate-advanced, no budget spent)
   |      a1 <  a0     → CONFLICT → PERMANENTLY_AMBIGUOUS (negative-only-aggregate-regressed: S1/S5 alarm)
   |      read failed / baseline null → UNKNOWN → RETRY within the P3 budget
   |  CAS ⇒ resolution + WAITAOF; release lease
```

**Why the read sits before the CAS and not after.** Placing it after the CAS
would need a second CAS to add `a0`, plus either a second barrier or the
argument that the first barrier also covers the second write. Reading it before
the CAS puts `(g, a0)` in the one record the existing barrier already
acknowledges, so S3 costs **no extra barrier and no extra Redis write**. It sits
after the lease so that a crashed worker's baseline is always that worker's own
attempt's. Soundness does not need this (Proposition 1 does not use the lease),
but it keeps one baseline per attempt.

**If the aggregate read fails** (timeout, error): record
`aggregate_baseline = {g, value: null, status: UNAVAILABLE}` and dispatch
anyway. Recovery then treats the intent exactly as NO_READBACK
(PERMANENTLY_AMBIGUOUS, no query). This is sound, because no baseline means no
refutation, and it leaves today's availability unchanged. The alternative,
refusing to dispatch, is also sound but changes availability. It is not
recommended.

### 5.2 What a crash between each adjacent pair of steps leaves behind

| Crash between | Durable state | Effect possible? | Recovery with N1 |
|---|---|---|---|
| lease and aggregate read | lease only (expires) | no | nothing to recover (as today's `before_intent_write`) |
| **aggregate read and intent CAS** (new boundary) | lease only; `a0` exists only in process memory | no | nothing to recover; the next attempt reads a fresh `a0` |
| intent CAS and barrier | ABOUT_TO_FIRE with `(g, a0)`, maybe not on disk | no (no ack, no authorization) | record lost: nothing. Record survives: `a1 = a0` unless F wrote, then REFUTED |
| barrier and authorization | ABOUT_TO_FIRE + `(g, a0)` durable | no | REFUTED if `a1 = a0` |
| authorization and preflight | the same + auth key (TTL) | no | REFUTED if `a1 = a0` |
| preflight and transmission | the same | no | REFUTED if `a1 = a0` |
| during transmission | the same | **maybe** | REFUTED if it did not land and `a1 = a0`; otherwise AMBIGUOUS |
| response and resolution CAS | the same | maybe | as above |
| resolution CAS and barrier | resolution in memory, maybe not on disk | maybe | survives → as resolved. Lost → falls back to the ABOUT_TO_FIRE row |
| after the resolution barrier | resolved | — | nothing to do |

### 5.3 The `PERMITTED_READBACK_RESULTS` row and `classify_readback`

```python
ReconciliationCapability.NEGATIVE_ONLY_READBACK: frozenset(
    {ReadbackResult.NOT_APPLIED, ReadbackResult.UNKNOWN, ReadbackResult.CONFLICT}
),
```

| Result reaching `classify_readback` with NEGATIVE_ONLY | Outcome | Reason string |
|---|---|---|
| `APPLIED` | **PERMANENTLY_AMBIGUOUS: contract violation**, exactly mirroring POSITIVE_ONLY + NOT_APPLIED (`connector_contract.py:215-222`) | `negative-only-positive-evidence-contract-violation` |
| `NOT_APPLIED` | REFUTED | `negative-only-aggregate-unchanged` |
| `UNKNOWN` | RETRY (budgeted) | `reconciliation-unknown-scheduled-backoff` (unchanged) |
| `CONFLICT` | PERMANENTLY_AMBIGUOUS | `negative-only-aggregate-regressed` |

The fifth case, `a1 - a0 ≥ d`, is terminal and needs no budget. It does not
pass through the four-letter alphabet. A new protocol-side function
`classify_aggregate(baseline, a1, d) -> ReconciliationDecision` returns
PERMANENTLY_AMBIGUOUS with reason `negative-only-aggregate-advanced` and
evidence class `AGGREGATE_ADVANCED` directly, and returns the
NOT_APPLIED/CONFLICT/UNKNOWN results above otherwise. Mapping the advance to
`UNKNOWN` would also be sound, but it would spend up to
`max_reconciliation_attempts` (8) reads over up to 24 h
(`ConnectorPolicy`, `intent_workflow.py:79-80`) on a question monotonicity has
already answered.

---

## 6. Implementation plan (for a later phase; nothing here is built)

The estimates are in focused days for one person familiar with the repository.
"Required" means the experiment in §8 cannot run without it.

| File | Change | Days | Required? |
|---|---|---|---|
| `aep_core/core/connector_contract.py` | enum member; table row; APPLIED-violation branch; `classify_aggregate` | 0.5 | yes |
| `aep_core/core/intents.py` | `AggregateBaseline` model (`aggregate_id` safe text, `value` **decimal string**, `read_at`, `status`); optional field on `IntentRecord`; `create_intent` parameter; add `aggregate_baseline` to the Lua `immutable` list (`:533-536`); Python mirror | 1.0 | yes |
| `aep_core/core/storage.py` | `CURRENT_SCHEMA_VERSION` `1.0.0 → 1.1.0` and a no-op migrator (`:279-298` registry) adding `aggregate_baseline: null`. The intent CAS rejects any transition that changes `schema_version` (`intents.py:403`), so a migration must go through the storage path, not the CAS | 0.5 | yes (the record shape changes, and `extra="forbid"` makes old readers reject new records) |
| `aep_core/core/intent_workflow.py` | `read_aggregate` before the CAS, the new checkpoint, the degrade-on-failure path | 0.5 | yes |
| `aep_core/core/intent_recovery.py` | NEGATIVE_ONLY branch: read `a1`, compare in Python with exact ints, persist the decision; extend the literal-free regression (`tests/test_connector_contract.py:318-330`) | 1.0 | yes |
| `experiments/harness/crash_points.py` | `AFTER_AGGREGATE_READ_BEFORE_INTENT_CAS` in `CrashPoint`; **not** added to `ROADMAP_CRASH_POINTS`, so the paper's six stay six | 0.25 | yes (the checkpoint name must resolve, `crash_points.py:138-150`) |
| `experiments/mock_api/config.py`, `service.py`, `ledger.py` | NEGATIVE_ONLY response class; `GET /v1/endpoints/{e}/aggregate?target=`, backed by `simulated_state.effect_count` (per-target) or its sum (per-endpoint); stale-read injection `q` (return a value snapshotted before the last `k` writes, seeded); foreign-writer process at rate `λ`, writing rows marked `foreign=1` so the oracle never counts them as this execution's | 1.5 | yes |
| `experiments/harness/` (connector adapter, `composition.py`, `reconcile.py`) | adapter exposing `read_aggregate`; outcome class `REFUTED_BY_AGGREGATE`; oracle check "REFUTED ∧ applied ≥ 1 ⇒ unsound refutation" | 1.0 | yes |
| `formal/AEP.tla`, `formal/README.md`, `scripts/check_tla_transitions.py` | aggregate variable, foreign increments, `StaleRead` switch; property `NoUnsoundRefutation`; must-fail configs `stale-read`, `non-monotone`, and a vacuity witness for REFUTED | 1.5 | **deferrable** (the experiment does not need it; the paper's formal claim does) |
| `docs/22-formal-model.md` | class row, S0–S5, residuals, and an NC-7 amendment (N1 is not "negative inference from an eventually consistent API": S5 excludes exactly that) | 0.5 | deferrable |
| Tests | `test_connector_contract.py` (table, APPLIED violation, totality); `test_phase2_recovery.py` (unchanged → FAILED_CONFIRMED; advanced → AMBIGUOUS without budget; regressed → CONFLICT; null baseline → NO_READBACK path); `test_phase2_state_machine.py` (baseline immutable: Lua rejects the edit, the failing branch exercised); `test_get_migration.py` (1.0.0 → 1.1.0); `test_crash_point_mapping.py`; a 2^53+1 vs 2^53 precision test that must fail under float storage; mock tests for stale/foreign injection, each shown to fire | 2.0 | yes |

**Total: about 10 days**, of which about 8.25 are required for the experiment
and about 2 (TLA+ and docs/22) are deferrable. A collection on top of that
(§8) is about 1–2 days of machine time on the existing harness.

---

## 7. H2: the prediction from frozen data

Source: `uv run --frozen python scripts/analyse_n1_prediction.py --cell-metrics
experiments/results/matrix/analysis/per-cell-metrics.csv` (run as `py` on this
host; raw output in the report). Selection: AEP_FULL, NO_READBACK, regime
`(session-3)`, crashed executions only, 3 runs × 10 executions per crash point.
"Removable" means declared ambiguous **and** oracle zero applied effects: the
most N1 can convert. Run-clustered intervals are percentile cluster bootstrap
(10 000 resamples, seed 20260806).

| Crash point | not applied | ambiguous today | **removable (H2 upper bound)** | run-CI95 |
|---|---|---|---|---|
| before_intent_write | 30/30 | 0/30 | **0/30** | [0, 0] |
| after_intent_before_barrier | 30/30 | 30/30 | **30/30** | [1, 1] |
| after_barrier_before_dispatch | 30/30 | 30/30 | **30/30** | [1, 1] |
| mid_dispatch | 2/30 | 30/30 | **2/30** | [0.000, 0.200] |
| after_response_before_resolution | 0/30 | 30/30 | **0/30** | [0, 0] |
| after_resolution_before_barrier | 3/30 | 10/30 | **3/30** | [0.000, 0.200] |
| pooled, stratified by crash point | | 130/180 | **65/180 = 0.361** | [0.339, 0.383] |

The `[1, 1]` intervals are degenerate: all three runs agree. That says there is
no between-run variation, not that the rate is known exactly. The
execution-level Wilson bound, which is not the unit, is [0.886, 1.000].

**H2 expected drop.** Absent foreign writes in the window, known ambiguity on
NO_READBACK falls from 130/180 (0.722) to 65/180 (0.361), a drop of 65/180.
**The drop is 100 % of the ambiguity at the two pre-dispatch crash points and
2/30 and 3/30 at the two others.** (`known_ambiguity_rate` per cell reconciles
exactly with `per-cell-metrics.csv`.)

**The window, and why foreign writes matter.** N1 refutes only if no foreign
increment lands in `[τ0, ι1]`. That window is at least
`T_client + B + settlement_lag` = 5 + 15 + 0 = 20 s in the matrix configuration
(`experiments/harness/config.py:119-121`). Measured recovery latency of the
removable executions has median 31.4 s and 29.9 s at the two pre-dispatch
points (script output). With foreign increments arriving as a Poisson process
at rate `λ` on `g`, the expected refutable share is
`removable × P(no foreign write in W) ≈ removable × e^(−λW)`. This is a
*prediction model* for H2 under foreign load, not part of soundness. On a
per-endpoint aggregate with even one foreign write every few seconds, the share
approaches zero. **N1 is useful exactly when `g` is fine-grained**: per account,
per counterparty, per resource. In the frozen workload every execution has its
own target (`experiments/harness/workload.py`, `target = f"account-{execution_id}"`),
so a per-target `effect_count` has λ = 0 by construction.

**On POSITIVE_ONLY** (same script, `--response-class POSITIVE_ONLY_READBACK`):
ambiguous 63/180 and removable 63/180 (pooled stratified 0.350, [0.339, 0.361]).
Every residual POSITIVE_ONLY ambiguity was a non-effect. That is the measured
content of Proposition 3's composition.

---

## 8. Experiment design (not collected; pre-registration to follow before any data)

**Arms.** One physical mock endpoint `ledger_postings_agg` whose aggregate is
the per-target `effect_count`. Arm C: AEP-full declares it `NO_READBACK`
(control). Arm N: AEP-full declares it `NEGATIVE_ONLY_READBACK`. Same seeds and
the same cell identity apart from the declaration.

**Factors.**
- Crash points: the six `ROADMAP_CRASH_POINTS`.
- Stale-read level `q ∈ {0, 0.1, 0.5}`: the probability that an `a1` read
  returns the snapshot from before the most recent write on that target (S5
  violated with probability `q`). `a0` reads are always fresh, so that only S5
  on `a1` is varied.
- Foreign-writer rate `λ ∈ {0, 1/30 s⁻¹, 1/5 s⁻¹}` on the same target, with
  foreign rows marked in the oracle.

The full grid is 6 × 3 × 3 × 2 = 108 cells. Proposed reduction: `q > 0` only at
`λ = 0` and only at the two pre-dispatch points plus `mid_dispatch` (where H3 is
observable), giving 6×3×2 (q = 0) + 3×2×2 (q > 0) = 48 cells.

**Runs.** `k = 5` runs × 10 executions per cell per arm (the frozen design used
3). Justification from §7: at the two pre-dispatch points the effect is 30/30
vs 0/30 with zero between-run variance, so `k = 3` already separates the arms.
The binding constraint is H1's zero-error claim. With 50 crashed executions per
cell and 0 silent errors, the one-sided 95 % upper bound on the per-execution
silent-error rate is 3/50 = 0.06 (rule of three, executions). Pooled over the
18 `q = 0` N-arm cells (900 executions), it is about 0.0033. The run-level
statement is "0 of 90 runs". For H2 at `mid_dispatch` (2/30, run-CI [0, 0.2]),
`k = 5` gives 50 executions, enough to see a non-zero removable count with
probability ≈ 1 − (28/30)^50 ≈ 0.97 if the frozen rate holds.

**Hypotheses and refutation conditions** (unit: the run).

- **H1 (soundness).** At `q = 0`, for every `λ`, arm N has **zero** silent
  errors: no REFUTED intent with ≥ 1 applied oracle row and no undetected
  duplicate. *Refuted by* one such execution in any run. A refutation is a
  finding about S1–S5 or the implementation, to be reported as such.
- **H2 (benefit).** At `q = 0`, `λ = 0`, arm N's known-ambiguity rate per crash
  point equals arm C's minus the oracle not-applied-and-ambiguous rate. The
  per-cell prediction from §7 is a drop of 1.0, 1.0, ≈ 0.067, 0, ≈ 0.10 at
  after_intent_before_barrier, after_barrier_before_dispatch, mid_dispatch,
  after_response_before_resolution, after_resolution_before_barrier, and 0 at
  before_intent_write. *Refuted* if, at either pre-dispatch point, any run of
  arm N leaves an execution ambiguous whose oracle shows no effect and no
  foreign write in its window, or if the pooled drop's run-clustered 95 %
  interval excludes the oracle's removable fraction measured in the same
  collection. At `λ > 0`, the secondary prediction is drop ≈ removable × e^(−λW)
  with `W` measured per execution.
- **H3 (boundary).** At `q > 0`, arm N shows unsound refutations (REFUTED ∧
  applied) that grow with `q`, and only in executions whose effect was applied
  (`mid_dispatch`). At the pre-dispatch points no effect exists, so a stale
  read cannot hurt there. *Refuted* if `q = 0.5` produces zero unsound
  refutations at `mid_dispatch` across all runs (then the injector did not bite,
  and the result is a tooling defect to report, docs/26 rule 13), or if the
  count at `q = 0.5` is not larger than at `q = 0.1`.

---

## 9. Literature check (this claim only)

Claim: using a monotone aggregate, read before and after a non-idempotent call,
as **one-directional negative evidence** that is sound under uncoordinated
foreign writers, together with a tightness result for the positive direction.

Queries (2026-12-14, web search):
1. `testable real actions device counter determine whether operation performed after crash recoverable requests`
2. `monotone counter read before and after request to infer non-idempotent operation not applied crash recovery`
3. `"in-doubt" outcome resolution "sequence number" external system non-idempotent API ambiguous timeout verification paper`
4. `Bernstein Hsu Mann 1990 "Implementing recoverable requests using queues" testable device`
5. `Aerospike in-doubt write record generation re-read ambiguous later updates`

Closest three:
1. **Testable non-undoable operations** (transaction-processing course
   material by P. A. Bernstein, UW CSEP545, "Non-Undoable Operations"; the
   concept traces to Gray & Reuter's *Transaction Processing*. The exact
   original wording was **not confirmed in these queries**, and Bernstein, Hsu &
   Mann, SIGMOD 1990, did not surface the term). It records device state before
   the action and compares afterwards. It assumes the device is **exclusive**
   (X1), so it decides both directions. N1 drops exclusivity and proves that,
   without it, only the negative direction survives (Prop. 2).
2. **Detectable objects in persistent memory** (Ben-Baruch, Hendler &
   Rusanovsky, "Upper and lower bounds on the space complexity of detectable
   objects", arXiv:2002.11378; detectability as defined by Friedman et al.).
   After a crash the object itself must say whether an in-flight operation took
   effect. That requires the object's cooperation and per-operation auxiliary
   state. N1 assumes an uncooperative external endpoint and only a shared
   aggregate.
3. **Aerospike's in-doubt write flag and generation re-read** (vendor blog,
   "Resolving uncertain transactions in Aerospike"). It re-reads a per-record
   generation counter to resolve an in-doubt write and notes that this "can be
   ambiguous if later updates occurred". This is the same one-directional
   intuition, stated informally and resting on the store's own generation
   check. It has no stated assumptions, no proof, and no tightness result.

**A sound one-directional refutation rule over a shared monotone aggregate,
with an indistinguishability tightness result, was not found in these
queries.** Five queries are a check, not a survey.

---

## 10. Comparison with the supplementary's "third barrier"

Source: `paper/supplementary.tex` (`supp:provable`, `supp:provable-detail`);
`paper/generated/numbers.tex:80-86`.

| | Third barrier (durable "about to transmit" marker + WAITAOF just before the socket write) | N1 (aggregate baseline) |
|---|---|---|
| Resolves `after_barrier_before_dispatch` | yes: the marker is absent, so nothing was transmitted | yes, **if** no foreign write in the window |
| Resolves `after_intent_before_barrier` | yes, on this design's reading (see note) | yes, **if** no foreign write |
| Resolves `mid_dispatch` when the request did not land (2/30 in the frozen data) | **no**: the marker is present | **yes** |
| Resolves `after_resolution_before_barrier` non-effects (3/30) | no | yes |
| Residual | crash between the marker barrier and the socket write, which is still ambiguous ("narrows rather than closes", supp.) | any foreign increment in `[τ0, ι1]` (≈ 30 s measured); S5 dependence |
| Endpoint assumptions | none | S0–S5 (a monotone, fresh, covering aggregate) |
| Latency cost | one more WAITAOF: 983.3 ms, **+24.6 %** of AEP-full's step median 4 004.9 ms (`\BarrierCostEach`, `\ThirdBarrierStepPct`, `\AepStepMedian`) | **zero extra barriers or Redis writes.** One provider read on the critical path, which the frozen data **did not measure**. Not estimated here |
| Protocol change | new intent status or marker, new transition edges, TLA+ transition table | an optional immutable field; no new state, no new edge |

**Note on the third barrier's reach.** The supplementary prices it as
converting "one crash point's declared ambiguities". If the marker is barriered
before any transmission, its absence after `reconcile_after` proves
non-transmission for **every** earlier crash point, `after_intent_before_barrier`
included. I record this as a finding on the paper's wording (report, Findings
outside scope). It does not change any number above.

**They compose.** The marker's absence refutes regardless of foreign writers.
N1 additionally refutes non-landed requests after the marker. The union covers
all 65 removable executions in the frozen data, and the marker alone would make
the two pre-dispatch cells robust to foreign load. The cost of the union is the
third barrier's +24.6 %.

---

## 11. The 8-page ICML version (one page)

**Claim.** For an agent calling a non-idempotent API with no idempotency key and
no per-request lookup, a monotone aggregate read once before dispatch (covered
by the existing durability barrier) and once after the settlement delay gives
**sound negative evidence and nothing more**. "Unchanged" proves "not applied"
even with arbitrary concurrent writers. "Changed" is provably uninformative
unless the caller is the aggregate's exclusive writer. On the authors' frozen
fault-injection matrix this removes all declared ambiguity at the two crash
points where no effect exists and 36 % of all crash ambiguity on a no-readback
endpoint, at no added barrier cost.

**Two propositions.** Proposition 1 (soundness under S0–S5, with the
interleaving enumeration as a lemma table). Proposition 2 (tightness by
indistinguishability, with the X1–X4 boundary). Proposition 3 (POSITIVE_ONLY +
NEGATIVE_ONLY is strictly weaker than AUTHORITATIVE) as a corollary.

**One figure.** The capability lattice as a 2×2 square (prove-applied ×
prove-not-applied: NO / POS / NEG / AUTH), overlaid with the per-crash-point
ambiguity bars: arm C vs arm N vs oracle removable, at `q = 0`, `λ = 0`, plus
an inset of the drop against `λW` and of unsound refutations against `q` (H3).

**One table.** Per crash point: ambiguity C → N, oracle removable, silent errors
(H1: must be 0), unsound refutations at `q = 0.1/0.5`.

**Appendix.** Full S0–S5 with oracle signatures; the 22-row enumeration; the
sequence diagram and crash table; the third-barrier comparison; the
implementation and the schema migration; the TLA+ extension and its must-fail
configurations; the literature queries.

**Recommendation: GO-WITH-CHANGES.**
- *Step 3 verdict:* sound under S1–S5 **plus S0** (identity), which must be
  added to the stated assumptions. No interleaving of the listed actors escapes.
- *Step 6 interval:* the expected drop is large where it matters (30/30 → 0 at
  both pre-dispatch points; pooled 65/180, run-CI [0.339, 0.383]), but it is an
  upper bound that holds only at `λ ≈ 0`, which needs a fine-grained aggregate.
- *Step 7 estimate:* about 8 required days plus about 2 deferrable, against a
  deadline of 22 Jan 2027 (39 days from 2026-12-14). That is feasible.

The changes: (1) add S0 and the exact-integer storage requirement; (2) state
tightness at `a1 - a0 ≥ d`, not at `a1 > a0`; (3) make the foreign-writer rate
a first-class factor of the experiment and of the claim, because on a busy
endpoint-wide aggregate the benefit goes to zero; (4) do not present it as
replacing the third barrier: they compose, and the barrier needs no endpoint
assumptions.

---

## 12. Deviations recorded by the implementation (phase 56, 2026-12-14)

Phase 56 (N1.2) built §5 and the required rows of §6. Where the code differs
from this document, the difference is recorded here; the rest of the document
stands as the design of record. Full account:
`reports/phase-report-56-n1-impl-2026-12-14.md`, section "Deviations from
docs/38".

1. **The schema version lives on the baseline, not on the envelope.** §6
   bumps `CURRENT_SCHEMA_VERSION` 1.0.0 → 1.1.0 in `storage.py`. That file
   was outside phase 56's bounds, and the author chose an intent-level
   version: the baseline is a sub-document carrying its own
   `baseline_schema_version = "aep.aggregate-baseline/1"`, written only for a
   negative-only intent and omitted from the serialization when absent. A
   record of any other class is byte-identical to one written before the
   field existed. The cost: a reader older than phase 56 still rejects a
   record that carries a baseline (`extra="forbid"`), so a negative-only
   connector must not be enabled while an older reader can see its records.
2. **A failed `a0` read refuses dispatch.** §5.1 recommended "record
   UNAVAILABLE and dispatch anyway". The phase-56 prompt requires "if the read
   fails or the key is missing, do not dispatch", so the runner raises before
   any intent exists. Both rules are sound (§5.1 says so); this one gives up
   availability for a recovery that always has a baseline.
3. **The baseline's shape.** §6 lists `aggregate_id`, `value`, `read_at`,
   `status`. As built it is `{baseline_schema_version, aggregate_key, a0, d}`.
   `d` is recorded, so a later change to the connector's declared increment
   cannot change how an existing intent is decided. There is no `status`,
   because with deviation 2 an unavailable baseline is never written. There is
   no `read_at`, because no decision uses it.
4. **The recovery diagram in §5.1 conflicts with its own text and with §6 on a
   null baseline.** The diagram says "baseline null → UNKNOWN → RETRY", but the
   text and §6 say "treated exactly as NO_READBACK". The implementation follows
   the text: a negative-only intent with no baseline goes to
   `PERMANENTLY_AMBIGUOUS` with no query (`negative-only-baseline-missing`). A
   failed `a1` read is `UNKNOWN` → retry within the budget, as the diagram
   says.
5. **Mock endpoint.** §6 describes stale reads as "a value from before the
   last `k` writes" and foreign writes as ledger rows marked `foreign=1`. As
   built, a stale read returns the value from before the most recent increment
   (`k = 1`). Foreign writes are a seeded Poisson process that the harness
   advances explicitly (`POST /v1/endpoints/{e}/aggregate/foreign-writes`).
   They are kept out of the oracle ledger entirely and are logged as
   `foreign_write` events. A non-monotone fault knob was added as a negative
   control for S1.
6. **Not built in phase 56:** the harness adapter, the
   `REFUTED_BY_AGGREGATE` outcome class and its oracle check in
   `experiments/harness/` (out of bounds), and the TLA+ model (`formal/`, the
   next phase).
