# WS-7 — the TLA+ specification

**Status.** Design and specification complete; model-checked in twenty-six
configurations — sixteen for the original reconciliation classes, and ten
added in phase 57 (N1.3) for `NEGATIVE_ONLY_READBACK` (§4.4).
**The CI job (WS-7 task 7.2) is deliberately not written yet**,
and neither is the new §IV-D (task 7.3). This pass is the specification and the
evidence about what it does and does not establish.

**Files.**

| Path | Role |
|---|---|
| `AEP.tla` | The specification. |
| `configs/*.cfg` | Twenty-six configurations. Each declares, on its first line, whether it must pass or must fail and why. |
| `../scripts/run_tlc.sh` | Runs every configuration and holds it to its declared expectation. |
| `../scripts/check_tla_transitions.py` | Holds `AEP.tla` to the implementation it claims to model. |
| `../tests/test_check_tla_transitions.py` | Exercises that gate on the branches where it fails. |

---

## 1. What this is, and what it is derived from

The state machine, the guards on every write, the creation fence, the recovery
classification table and the dispatch-authorization chain are transcribed from
the **implementation** — `aep_core/core/intents.py`,
`intent_workflow.py`, `intent_recovery.py`, `connector_contract.py`,
`durability.py` — and from `docs/22-formal-model.md`, which is itself a
code-derived document with `file:line` citations. They are **not** transcribed
from §IV of the manuscript. §6 below records the four places where the two
differ.

That ordering is not pedantry. WS-4 and WS-6 both found the code and its
description disagreeing, and a specification written from prose would have
reproduced the prose and then certified it. A model checker asked about the
wrong state machine does not complain; it reports success.

Because a transcription is a copy and a copy drifts,
`scripts/check_tla_transitions.py` re-derives the transition table and the
status alphabet from `aep_core.core.intents` and fails if `AEP.tla` disagrees.
This follows the precedent `scripts/gen_state_machine.py` already set for the
paper's state-machine figure, for the reason stated in that file: *"A hand-drawn
figure is a claim about the protocol that nothing checks, and this repository's
audit history is largely a history of documents that claimed properties the code
did not have."*

## 2. Running it

```sh
# needs a JRE and tla2tools.jar (TLA_TOOLS=/path/to/tla2tools.jar to override)
scripts/run_tlc.sh                  # all twenty-six configurations
scripts/run_tlc.sh base aof-rewind  # named ones

python scripts/check_tla_transitions.py --all   # the drift gate
```

## 3. The model

### 3.1 Principals and state

One execution, one step, `Workers` workers, one recovery service, one
non-cooperative endpoint.

| Variable | Meaning |
|---|---|
| `store` | Committed Redis state: version, lock holder, per-intent status, per-intent reconciliation attempts, the dispatch-authorization key. |
| `disk` | The fsynced prefix — what survives a restart. |
| `minted` | Intent ids ever created. Models UUID freshness, and is deliberately **not** rewound by `Restart`: a crashed Redis does not cause a UUID to be drawn twice. |
| `effect` | **God view.** Whether the endpoint really applied intent *i*. |
| `pc`, `ctx` | Worker location and local context; `ctx` is lost on crash. |
| `store.base` | `NEGATIVE_ONLY_READBACK` only: the baseline `{key, a0, d}` the intent CAS records with `ABOUT_TO_FIRE`, so it is in the record the barrier acknowledges. `NoBase` for every other class. |
| `agg`, `aggPrev` | `NEGATIVE_ONLY_READBACK` only. **Endpoint state**, not the god view: the committed value of aggregate *g*, and the value before its most recent change (what a stale read returns). The caller can read it, but only through `A0Answers` / `A1Answers`, the endpoint deciding what it says. |
| `a0Read` | Worker-local `a0` between the read and the intent CAS; lost on crash. |
| `refutedBy` | **History.** Why intent *i* was refuted by the aggregate rule (`unchanged`, `advanced`). Written by the recovery decision, read only by properties. |

The four `NEGATIVE_ONLY` variables are constant in every configuration where the
class is off, which is why those state graphs are unchanged (§4.4).

`disk` and `store` together give append-only-file semantics: `Barrier` and
`BackgroundFsync` advance `disk` to `store`, and `Restart` sets `store` back to
`disk`. A write is lost exactly when it falls after the last flush — which is
what `appendfsync everysec` means, and why a lock release can be lost while the
state write that preceded it survives. That is the mechanism R1-3 turns on.

### 3.2 The endpoint is not cooperative

This is the modelling decision the paper's claim rests on, so it is made in one
place and enforced mechanically.

1. **It cannot be enrolled.** `Transmit` reads nothing — not the ledger, not
   `minted`, not any earlier effect. No modelled action lets AEP change the
   endpoint's behaviour, so no idempotency key, nonce or coordinator exists to
   be offered. If `Transmit` runs twice, two effects exist.
2. **It fails indistinguishably.** `AllowedEvidence` puts `"AMBIGUOUS"` in
   *every* set, on every path, so the caller can never rely on a definitive
   answer and can never separate "no effect" from "effect, answer lost".
3. **The protocol cannot see `effect`.** No worker or recovery action reads it.
   `check_tla_transitions.py --check-oracle` enforces this textually across
   nineteen protocol definitions, and
   `test_a_protocol_action_reading_the_oracle_is_rejected` exercises the
   rejection. If a guard could branch on `effect`, the model would verify a
   protocol strictly stronger than the implementation and every property would
   still come back green — the one failure mode a formal artifact must not have.

`effect` is read by `Transmit` (the endpoint deciding what it did), by
`AllowedEvidence` / `AllowedReadback` (the endpoint deciding what it *says* —
an endpoint does know what it did), and by the invariants. Nowhere else.

The same discipline holds for the negative-only aggregate. The six protocol
definitions phase 57 added (`ReadBaseline`, `ReadBaselineFails`,
`IntentBaseline`, `AggregateDecision`, `AggregateTarget`, `RecoveryAggregate`)
read neither `effect` nor `agg`/`aggPrev`: the aggregate reaches the protocol
only as an answer drawn from `A0Answers` or `A1Answers`, and the decision is a
function of that answer and the durable baseline alone. **They are not yet in
the gate's list of nineteen** — `scripts/` was outside phase 57's bounds — so
that phase checked them with a scratch copy of the gate extended to 25
definitions plus an `agg`/`aggPrev` check, and showed both checks rejecting a
deliberately broken copy (`reports/phase-report-57-n1-tla-2026-12-14.md`).

### 3.3 Faults

`Crash(w)` is enabled at **every** worker location, which is strictly more
adversarial than the six crash points the harness injects at and covers the 22
named in `tests/mock_connector.py:59`. `LeaseExpires` is enabled at any moment.
`Restart` is the AOF rewind. These are F1, F5 and F3 of §III.

---

## 4. Properties, configurations, and results

### 4.1 The properties checked

| Property | Kind | What it says |
|---|---|---|
| `TypeOK` | invariant | Nothing leaves its declared domain. |
| `P1_VersionMonotone` | action | The fencing counter never goes backwards — P1's "one monotonic Redis timeline". |
| `P1_NoStatusRegression` | action | No status is superseded and then resurrected. |
| `P2_LegalEdgesOnly` | action | Every status change follows one of the code's ten edges. |
| `P2_NoReentry` | action | Nothing re-enters `ABOUT_TO_FIRE`. This is what "never silently re-dispatched" means. |
| `P2_AtMostOneUnresolved` | invariant | At most one unresolved intent at a time — "never silently dropped", safety half. |
| `P2_EventuallyResolved` | temporal | A durable `ABOUT_TO_FIRE` reaches a terminal automated state. Liveness half. |
| `P3_BoundedAttempts` | invariant | Reconciliation stays inside its attempt budget and escalates at exhaustion. |
| `NoUndetectedDuplicate` | invariant | If more than one effect exists, the ledger declares ambiguity. |
| `NoLostEffect` | invariant | An effect is never recorded as `FAILED_CONFIRMED`, and never has no record at all. |
| `NoUnsoundRefutation` | invariant | `NEGATIVE_ONLY`: an intent refuted by the aggregate was not applied, and is not applied later. docs/38 Proposition 1, stated directly. |
| `S3_BaselineDurableBeforeDispatch` | invariant | `NEGATIVE_ONLY`: no worker transmits until the baseline it will be judged by is on disk. |
| `NoAggregateRefutation`, `NoRefutationAfterAdvance` | invariant, **must fail** | Non-vacuity witnesses, not properties: a refutation by the aggregate is reachable; one with `a1 > a0` is reachable (at `D = 2`; at `D = 1` the second holds). |

An unsound refutation writes `FAILED_CONFIRMED` for an applied effect, so
wherever `NoUnsoundRefutation` breaks, `NoLostEffect` breaks in the same state.
It is kept separate because it names the class's own claim, and because it is
the oracle check the experiment's H1 uses.

`NoUndetectedDuplicate` and `NoLostEffect` are the trilemma's first two horns.
The third — declared ambiguity — is not a violation, and that asymmetry is the
protocol's entire position stated formally.

`NoLostEffect` permits the transient `ABOUT_TO_FIRE` and `FIRED_UNCONFIRMED`
statuses, because an invariant holds at every state including mid-flight ones.
That those statuses do not persist is `P2_EventuallyResolved`'s job. **The two
properties are only meaningful together**, and neither alone should be quoted as
the safety result.

### 4.2 The configuration matrix

Sixteen of the twenty-six configurations exist to show that a stated assumption
is *load-bearing*, or that a liveness antecedent or a conclusion is reachable —
nine of the original sixteen, and seven of the ten `NEGATIVE_ONLY_READBACK`
configurations, which have their own tables in §4.4. The tables below are the
original sixteen. Each declares the
outcome it must produce on its own first line, and `run_tlc.sh` reports a
configuration that fails for the wrong reason, or that passes when it should
fail, as an error. A model checker run only where everything passes is the same
shape as a gate that cannot fail (`docs/26` §3 rule 13).

That mechanism has already earned itself once. `untruthful-endpoint` was
committed expecting `NoUndetectedDuplicate`; it fails `NoLostEffect` instead,
because the lost effect is seven steps cheaper. The runner reported
`WRONG-REASON` rather than a green tick, the expectation was corrected to what
the model actually does, and the duplicate horn got its own configuration —
which is the outcome an expectation-free runner would have missed entirely.

All twenty-six matched their declared expectation. TLC 2.19,
pinned by digest; `scripts/run_tlc.sh`.

**Assumptions hold — the protocol's claims (7 configurations).**

| Configuration | Switched | Distinct states | Depth | Result |
|---|---|---|---|---|
| `base` | — (all assumptions hold) | 31,484 | 22 | **pass** |
| `b3-no-barrier` | `BarrierEnabled=FALSE` | 182,056 | 28 | **pass** |
| `write-loss-no-restart` | `TruthfulFsync=FALSE` | 200,400 | 28 | **pass** |
| `no-readback` | `Capability=NO_READBACK` | 10,568 | 22 | **pass** |
| `positive-only` | `Capability=POSITIVE_ONLY_READBACK` | 16,012 | 22 | **pass** |
| `undeclared-capability` | `Capability=UNDECLARED` | 10,568 | 22 | **pass** |
| `aof-rewind-invariants` | `SingleTimeline=FALSE`, properties dropped | 52,940 | 28 | **pass** |

The first six check all ten properties. These counts are complete state spaces
and reproduce exactly run to run.

**`aof-rewind-invariants` checks only the invariants, and that is its
purpose.** Section VI-C-1 of the manuscript states a matched pair: with the
barrier ablated and an AOF rewind, `no lost effect` fails (that is
`b3-no-barrier-restart`, 8 steps); with the barrier enabled under the same
rewind, only P1 breaks and `no lost effect` holds. Nothing checked the second
half. `aof-rewind` lists the invariants but `P1_VersionMonotone` is an **action
property** (`AEP.tla:637`), which TLC evaluates during state generation, and
`run_tlc.sh` passes no `-continue` — so that run halts at P1's counterexample
around depth 4–5 with states still on the queue, well short of the depth 8 at
which the barrier-off violation lives. Dropping the `PROPERTIES` block lets the
search complete: 52,940 states, depth 28, no invariant violated. It differs
from `b3-no-barrier-restart` in one constant, `BarrierEnabled`, which is what
makes the two an ablation. Found by an external audit, 2026-09-25.

Three of them carry most of the weight. **`no-readback` is the configuration
that matters most for the paper's framing**: the endpoint supplies nothing, can
be enrolled in nothing and answers no question, and the trilemma invariants
still hold — because the protocol takes the third horn every time.
**`b3-no-barrier` is what `docs/26:211` asks for** and it comes out as
predicted: P2 survives the ablation entirely, because the barrier does not
defend the state machine, it defends the record's existence, and nothing in that
configuration destroys records. **`write-loss-no-restart` is WS-4's fault with
the restart removed**, and it too passes — the lie costs nothing until the
moment it costs everything.

**Assumptions removed — what each one was holding up (9 configurations).**

| Configuration | Switched | Breaks | Depth | What it shows |
|---|---|---|---|---|
| `aof-rewind` | `SingleTimeline=FALSE` | `P1_VersionMonotone` | 4 | R1-3, probe-confirmed in `docs/22`, now also a model counterexample. `docs/26:214` asks for this figure. |
| `write-loss` | `TruthfulFsync=FALSE`, `SingleTimeline=FALSE` | `NoLostEffect` | 8 | WS-4. The barrier answered yes and the effect has no record. |
| `b3-no-barrier-restart` | `BarrierEnabled=FALSE`, `SingleTimeline=FALSE` | `NoLostEffect` | 8 | The ablation is harmless until a restart, and then is not. This pairing is the ablation's whole point. |
| `untruthful-endpoint` | `TruthfulEndpoint=FALSE` | `NoLostEffect` | 9 | The endpoint applies the mutation, reports failure, and the runner believes it. |
| `untruthful-endpoint-duplicate` | as above, duplicate horn only | `NoUndetectedDuplicate` | 16 | The wrong `FAILED_CONFIRMED` reopens the creation fence and a second effect follows. |
| `no-reconcile-delay` | `ReconcileDelayCovers=FALSE` | `NoLostEffect` | 10 | The F5 scheduling gap `docs/06-phase2-design.md:249-252` already declares. |
| `operator` | `OperatorEnabled=TRUE` | `NoLostEffect` | 12 | `docs/22` §5.3: an unauthenticated operator can convert declared ambiguity into a lost effect. |
| `vacuity-base` | — | `NoDurableIntentExists` | 4 | **Must fail.** Witness that a durable `ABOUT_TO_FIRE` is reachable, so `base`'s liveness result is not vacuous. |
| `vacuity-b3` | `BarrierEnabled=FALSE` | `NoDurableIntentExists` | 4 | The same witness for the ablation, whose durable prefix advances only on the background flush. |

**Do not quote a state count from this second table.** A failing run stops at
its first counterexample, so its count reflects the search order, not the model:
`write-loss` was observed at 705, 667 and 729 distinct states on three runs of
the identical configuration, while every passing configuration reproduced its
count exactly. The *depths* are stable and are the useful number —
they say how many steps of ordinary protocol behaviour it takes to reach the
violation, and the answer is between 4 and 16 in every case.

Two of these deserve emphasis. The `untruthful-endpoint` pair shows that **both**
trilemma horns open when the endpoint lies, and that the cheaper one is the lost
effect (9 steps) rather than the duplicate (16) — the creation fence is doing
real work, and a duplicate has to get past it. And the `vacuity-*` pair exists
because `P2_EventuallyResolved` is an implication: had its antecedent been
unreachable it would have passed while meaning nothing, and a liveness result
that cannot fail is the thing this whole file is trying not to produce.

### 4.3 Bounds, cost, and what runs where

2 workers, 2 intent slots, 5 versions, attempt budget 2, one execution, one
step. The bounds are small, and §7 says what that costs.

**All twenty-six configurations run in CI, at exactly these bounds.** The
original sixteen sweep in 137s on a 4-worker TLC; with the ten
`NEGATIVE_ONLY_READBACK` configurations, which add the aggregate bounds of §4.4,
the whole sweep measured 515s on the phase-57 host (§4.4 has the per-row
times, and what that leaves of CI's budget). There is still no CI-only model
and no subset: `run_tlc.sh` with no arguments runs every file in `configs/`,
so the repository ships one set of configurations and CI checks all of them,
including the sixteen that must fail. `scripts/run_tlc.sh` reads each
configuration's declared expectation and exits non-zero if one passes when it
should fail, or fails for a property other than the one it declares.

**`docs/26:212` suggests "2 workers, 3 versions". Three versions is too
shallow, and the job does not use it.** At `MaxVersion=3` the `operator`
configuration cannot reach `PERMANENTLY_AMBIGUOUS` at all, so the operator edge
out of it is unreachable, the counterexample does not exist, and the
configuration *passes* — silently converting one of the nine into a check that
cannot fail. It was found because the runner reported `UNEXPECTED` rather than
a green tick.

| version bound | wall clock | outcome |
|---|---|---|
| 3 (as `docs/26` suggests) | 58s | **14/15** — `operator` passes; the bound is below its counterexample |
| 4 | 93s | 15/15 |
| **5 (as committed, and what CI runs)** | **137s** | **15/15** |
| 6 | 242s | 15/15 |

This table was measured over the first fifteen configurations and has not been
re-measured since; phase 57 did not run the `MaxVersion` probe over the
`NEGATIVE_ONLY` configurations.

**Run by hand before submission, not on every push.** Small-scope bounds are
the model's main limitation (§7), so the probes that stretch them are worth
running deliberately:

```sh
TLC_MAX_VERSION=6 scripts/run_tlc.sh                 # 242s over the first 15; now runs all 26, not timed
TLC_WORKER_SET='{w1, w2, w3}' scripts/run_tlc.sh base   # 188s, 373,944 states
```

A third worker across all sixteen configurations exceeds ten minutes and is not
part of the routine; `base` alone at three workers passes, which is the useful
part of that probe. This is the same shape as `verify_refs`' offline/online
split: the cheap complete check runs per push, the expensive deeper one runs
deliberately and is recorded when it does.

**A measurement warning, because it cost a wrong decision here.** TLC keeps its
fingerprint and state files under `-metadir`. An earlier revision of this file
justified splitting the barrier ablation into separate safety and liveness
configurations, on the strength of a liveness run that took 19 minutes and one
that did not finish inside 40. Both numbers were the `/mnt/d` 9p mount, not the
model: with `-metadir` on local disk the same configuration completes all ten
properties in 53 seconds. The split has been removed. Put the log directory on
a local filesystem, or you are measuring the filesystem.

### 4.4 `NEGATIVE_ONLY_READBACK` (phase 57)

`docs/38` designs a fourth reconciliation class: the endpoint cannot be asked
whether *this* mutation landed, but it exposes a monotone aggregate `g` (a
counter, a sum, a balance) that every application raises by at least `d`. Read
`a0` before dispatch and `a1` after it can no longer land; if `a1 − a0 < d`,
the mutation did not land. Phase 56 implemented it. This section is the model
of **that implementation**, transcribed from the code rather than from
`docs/38`'s prose, with each assumption S0–S5 a switch whose removal must
produce a counterexample.

**What is modelled, and where it comes from.**

| Implementation | Model |
|---|---|
| `a0` read under the lease, before the intent CAS (`intent_workflow.py:352-398`) | `ReadBaseline`: `PREPARED → BASELINED`. A stale `a0` is always allowed — it is conservative (`docs/38` §3.2 row 8). |
| A failed or unusable `a0` read refuses dispatch, before any intent exists (same lines) | `ReadBaselineFails`: back to `IDLE`, nothing written |
| `{aggregate_key, a0, d}` written in the intent CAS; an intent without one is refused under this class (`intents.py:550-558`) | `CreateIntent` writes `store.base[i]`, so the record the existing barrier acknowledges carries it |
| Missing baseline → `PERMANENTLY_AMBIGUOUS` (`intent_recovery.py:473-490`) | `store.base[i] = NoBase` branch; unreachable here, since the CAS cannot create one |
| `classify_aggregate` (`connector_contract.py:314-372`): unusable → retry (`:346-349`); key mismatch → PA (`:350-355`); `a1 < a0` → PA, regressed (`:356-361`); `a1 − a0 < d` → `FAILED_CONFIRMED` (`:362-367`); otherwise → PA, advanced, at once (`:368-372`) | `AggregateDecision` + `AggregateTarget`, in that order; a retry spends one unit of the attempt budget and escalates when it is gone, as `intent_recovery.py:520-538` does (its duration limit is real time, exclusion 3) |
| `APPLIED` is never concluded from the aggregate | no branch writes it |

**The switches, and why they are definitions rather than constants.**
`AggMax`, `D`, `StaleReads`, `ForeignWriters`, `AggDecreases` and
`IdentityChecked` are ordinary definitions in `AEP.tla` with the class's
values *off*, and a configuration overrides them in its `CONSTANTS` block,
which TLC accepts for a zero-arity definition. Declaring them as `CONSTANTS`
would have forced a value into every existing configuration file; this way
those sixteen files are **byte-identical** to their pre-phase-57 state, and the
regression below compares the same files against two models.

| Assumption (`docs/38` §3) | Modelled as | Removed by | Boundary configuration |
|---|---|---|---|
| S0 identity: `a0` and `a1` are the same aggregate | the key in the baseline vs the key on the `a1` answer; a misrouted read reaches `OtherAggKey` with any value | `IdentityChecked = FALSE` | `negative-only-wrong-aggregate` |
| S1 monotone | `agg` only rises | `AggDecreases = TRUE` | `negative-only-nonmonotone` |
| S2 positive step | an applied mutation raises `agg` by exactly `D` | not switchable (§5 item 10) | — |
| S3 baseline durable before dispatch | the baseline rides in the barrier-acknowledged CAS | `BarrierEnabled = FALSE` | `negative-only-no-barrier` |
| S4 settled | `ReconcileDelayCovers` (as for every class) | not re-run for this class | — |
| S5 fresh `a1` | `A1Answers` offers only the current value | `StaleReads = TRUE` (lag one write) | `negative-only-stale` |

**Must pass — 3 configurations.** Every invariant of §4.1 that applies, plus
`NoUnsoundRefutation` and `S3_BaselineDurableBeforeDispatch`.

| Configuration | What it is | Bounds | Distinct states | Depth | Time |
|---|---|---|---|---|---|
| `negative-only` | **H1**: S0–S5 hold, foreign writers on, `D = 1`. Invariants and action properties; also `NoRefutationAfterAdvance` (at `D = 1` a refutation means `a1 = a0`). | `AggMax 4` | 5,861,174 | 29 | 98s |
| `negative-only-delta2` | `D = 2`, foreign increments of 1: refutations with `a1 > a0` exist and are sound. | `AggMax 5` | 10,373,382 | 30 | 169s |
| `negative-only-liveness` | `P2_EventuallyResolved` for the class, with every invariant. Foreign writers off (below). | `AggMax 2` | 90,028 | 26 | 35s |

**Must fail — 7 configurations.** Depths from single-worker runs, which are
deterministic and give the shortest counterexample (the four-worker depths in
CI's log can differ by one, as the original rows' do).

| Configuration | Removed | Breaks | Depth | The counterexample |
|---|---|---|---|---|
| `negative-only-stale` | S5 | `NoUndetectedDuplicate` | 19 | Applied, `g` moves 0 → 1; the `a1` read returns the old 0 = `a0`; refuted; the wrong `FAILED_CONFIRMED` reopens the creation fence; a second intent is dispatched and applied. |
| `negative-only-wrong-aggregate` | S0 | `NoUndetectedDuplicate` | 19 | The same shape, the `a1` read answering 0 from aggregate `h`. |
| `negative-only-nonmonotone` | S1 | `NoLostEffect` | 13 | Applied, `g` 0 → 1; a decrease takes it back to 0; `a1 = a0`; refuted. |
| `negative-only-no-barrier` | S3 | `S3_BaselineDurableBeforeDispatch` | 7 | A worker reaches `READY` while the baseline exists only in memory. |
| `vacuity-negative-only` | — | `NoAggregateRefutation` | 8 | Witness: a refutation by the aggregate is reachable (crash before transmit, `a1 = a0`). |
| `vacuity-negative-only-delta2` | — | `NoRefutationAfterAdvance` | 9 | Witness: a refutation with `a1 > a0` is reachable at `D = 2`. |
| `vacuity-negative-only-liveness` | — | `NoDurableIntentExists` | 5 | Witness: `negative-only-liveness`'s antecedent is reachable. |

Three things in these tables were found, not assumed.

- **Which property S1 breaks.** `negative-only-nonmonotone` lists the full
  invariant set and its expectation is what TLC reported. The decrease that
  hurts is not the one the regression detector catches: a decrease landing
  *exactly* on `a0` cancels the mutation's step, and nothing can see it. That
  is `docs/38` §3.2 row 4, now a trace.
- **Why stale and wrong-aggregate check only the duplicate horn.** With the
  full set both fail first on `NoLostEffect`, at depth 12, in the state where
  the wrong `FAILED_CONFIRMED` is written; `NoUnsoundRefutation` is false in
  that same state. As with `untruthful-endpoint-duplicate`, the isolated
  configuration exists so that the duplicate horn — the S5 boundary the paper
  states — is a counterexample too.
- **What the `D = 2` witness actually uses.** TLC's shortest trace gets
  `a1 > a0` through a stale `a0` (a foreign write before the baseline read).
  The case the tightness refinement is about — a foreign write *after* the
  baseline — is also reachable: with `a0` forced fresh, in a scratch copy of the
  model, the witness is baseline `a0 = 0`, foreign write, `a1 = 1`, refuted
  (`reports/phase-report-57-n1-tla-2026-12-14.md`).
- **That S3 is the only thing the missing barrier breaks.** With every other
  invariant listed and `S3_BaselineDurableBeforeDispatch` removed,
  `negative-only-no-barrier`'s constants pass: 35,800,038 states, depth 35,
  428s, run by hand. As in `b3-no-barrier`, a single timeline never loses the
  record, so the non-durable baseline costs nothing until a restart — which
  is `b3-no-barrier-restart`'s point, not re-run for this class.

**Bounds, measured, and the trade-off taken.** Safety is cheap at these
bounds; liveness with foreign writers is not:

| Variant (4-worker TLC, phase-57 host) | Distinct states | Depth | Time | Outcome |
|---|---|---|---|---|
| `negative-only`, invariants only, `AggMax 3` | 2,383,060 | 28 | 26s | pass |
| `negative-only`, invariants only, `AggMax 4` | 5,861,174 | 29 | 62s | pass |
| `negative-only`, + action properties, `AggMax 4` (committed) | 5,861,174 | 29 | 96s | pass |
| `negative-only`, + liveness, `AggMax 4` | > 1.9M, depth 22, when stopped | — | > 10 min | stopped, no result |
| `negative-only`, + liveness, `AggMax 3` | 2,383,060; liveness over a 4,766,120-node graph | — | > 900s | timed out, no result |
| foreign writers off, + liveness (committed as `negative-only-liveness`) | 90,028 | 26 | 42s | pass |
| `negative-only-delta2`, `AggMax 5` (committed) | 10,373,382 | 30 | 204s | pass |
| `negative-only-delta2`, `AggMax 6` | 22,658,495 | 31 | 413s | pass; by hand, not in CI |

So `P2_EventuallyResolved` is checked for this class **with foreign writers
off**, and with them on only safety and the action properties are. That is
argued, not checked: foreign increments are finite, carry no fairness, and
write only `agg`/`aggPrev`; no recovery action's enabledness reads either
(`A1Answers` is never empty), and every outcome of `RecoveryAggregate` either
reaches a terminal status or spends one unit of a bounded retry budget. A
foreign writer can change *which* terminal status, never whether one is
reached.

**Regression: with the class off the model is the one it was.** The four new
variables are constant there and the new actions are never enabled, so the
claim is that every existing configuration's state graph is unchanged. TLC on
`HEAD` and on this model, same jar, same files:

- The seven passing configurations: identical counts and depths (`base`
  31,484 / 22, `b3-no-barrier` 182,056 / 28, `write-loss-no-restart`
  200,400 / 28, `aof-rewind-invariants` 52,940 / 28, `positive-only`
  16,012 / 22, `no-readback` and `undeclared-capability` 10,568 / 22).
- The nine failing ones, single-worker so the comparison is exact: identical
  counts, depths and counterexample traces, step for step.

**One cost regression was found and removed.** As its own fifth fairness
conjunct, `SF_vars(RecoveryAggregate)` — never enabled with the class off —
roughly doubled the liveness phase of the existing configurations on an
identical graph (`b3-no-barrier`: 48–49s on `HEAD`, 88–95s). `RecoveryReadback`
and `RecoveryAggregate` are guarded on disjoint capabilities, so at most one is
ever enabled and `SF_vars(RecoveryReadback \/ RecoveryAggregate)` is equivalent
to the two conjuncts; with the class off it is exactly the conjunct `HEAD` had.
Merged, `b3-no-barrier`'s liveness phase is back to 44s.

**Cost against CI's budget.** On the phase-57 host the whole sweep took 515s;
`HEAD`'s sixteen, run back to back with it, 176s — so the ten new
configurations add about 340s, nearly all of it `negative-only` (98s),
`negative-only-delta2` (169s) and `negative-only-liveness` (35s). CI's job
allows 20 minutes and each configuration 900s; the slowest is 169s. This
host's sweep of the original sixteen has measured 127–176s against the 137s
`ci.yml` records, so scaling gives roughly 400–560s for all twenty-six.
**It has not been measured on a CI runner.** If the job's runner turns out to be much slower than
this host, the levers, in order of what they cost the claim: raise
`timeout-minutes`; run `negative-only-delta2` by hand and keep its witness in
CI; lower `negative-only`'s `AggMax` to 3 (one foreign increment of room
instead of two). None of those has been applied.

## 5. What is **not** checked, and why

A model checker that verifies only what is easy is the same shape as a gate that
cannot fail. These are the exclusions, each with the reason it is an exclusion
rather than an oversight.

1. **The request binding, the vault, and every cryptographic construction.**
   AES-GCM, the HMAC, the binding digest, the create-once vault. TLA+ models
   control flow; an uninterpreted function standing in for a hash proves
   nothing about the real construction, and modelling it as unforgeable would
   *assume* the property the code is supposed to have. Excluded entirely rather
   than modelled badly.

2. **The in-process `DurabilityAck` chain (R2-7).** The implementation's link
   from "a real fsync happened" to "dispatch is authorised" is a Python object
   guard: non-constructible, non-copyable, single-use, scope-bound. `docs/22`
   R2-7 already states plainly that this is *"an ordinary control-flow guard
   under trusted-code assumptions, not a cryptographic capability"* and that
   arbitrary same-process code can call the module-internal issuer without
   running the barrier. Modelling it as sound would assume exactly what R2-7
   says is not proven. So the model checks the part that is real and atomic —
   the Redis-visible authorization key, written by one script and re-checked by
   the preflight — and **assumes** the in-process link. `Authorize` carries this
   caveat inline.

3. **Real time.** The lease TTL budget $T_{client} \le T_{lock} - B$, the
   `PTTL` floor, backoff durations, the 31-day retention floor. The model is
   untimed. Where this cuts *for* the protocol it is neutralised — `LeaseExpires`
   fires at any moment, which is more adversarial than the real budget. Where it
   cuts *against*, it is named: see exclusion 4.

4. **The reconciliation delay, which is assumed rather than derived.**
   `reconcile_after = prepared_at + client_timeout + buffer_margin +
   settlement_lag` (`aep_core/core/intents.py:836-841`) keeps recovery from
   classifying an intent whose worker may still be about to transmit. Untimed,
   that becomes the constant `ReconcileDelayCovers` and the `InFlightAt` guard,
   plus weak fairness on `WorkerStep` so a stalled worker does not block
   recovery for ever. Both halves are assumptions the model imports, not results
   it produces. The `no-reconcile-delay` configuration removes the first half
   and shows what it was buying. **This is the single most important entry in
   this list**: `NoLostEffect` depends on it, and the dependency is not visible
   in §IV.

5. **Recovery crash interleaving.** Each recovery write is one atomic action
   that takes the lease and gives it back. The abstraction is sound here because
   every recovery write is independently fenced by the same CAS and separately
   barriered, and recovery is read-only with respect to the endpoint, so a crash
   between two recovery writes is observationally identical to not performing
   the later one — which the model already allows. What it costs: a *partial*
   recovery write is not modelled, and could not be, because the Lua script that
   performs it is atomic in Redis.

6. **Unbounded liveness.** `P2_EventuallyResolved` carries the disjunct
   `store.version = MaxVersion`, because the version bound makes the state space
   finite and a behaviour that exhausts it deadlocks for a reason belonging to
   the model. What the property establishes is therefore narrower than it looks:
   *no reachable state leaves a durable intent unresolved for a reason internal
   to the protocol, within the version budget*. It is not a termination proof.

7. **Assumption A1 — that the recovery loop runs at all.** `run_forever` is a
   library coroutine and the repository ships no supervisor (`docs/22` §1.1).
   The model gives recovery strong fairness, which asserts A1 rather than
   establishing it.

8. **Byzantine Redis, direct socket writers (R1-1, NC-4), memory bounds
   (R3-6), multi-step executions, and duplicate provider *responses*
   (F4, still unmodelled in the code's own test suite).** Out of model in
   `docs/22` §2 and out of model here, for the same reasons.

9. **That the model is the implementation.** See §7.

10. **What the `NEGATIVE_ONLY_READBACK` model assumes rather than checks**
    (phase 57). Each of these is a choice, made in one place in `AEP.tla`:
    - **S0's coverage half.** The a0 read always returns the aggregate this
      mutation increments. A key comparison cannot check that half of S0 —
      two reads of the *same wrong* aggregate agree with each other — so it is
      a premise about the connector's declaration. The half the key *can*
      check, that a1 reads the aggregate a0 read, is modelled and is the
      `negative-only-wrong-aggregate` boundary.
    - **S2 is not switchable.** An applied mutation moves the aggregate by
      exactly `D`, S2's worst case. A zero step (docs/38 §3.2 row 6) is not
      modelled, so there is no S2 boundary configuration.
    - **S4's visibility half.** The step lands in the aggregate at the instant
      the effect is applied. An effect the provider reflects only later
      (row 11) is not modelled. S4's timing half is `ReconcileDelayCovers`,
      exclusion 4, unchanged.
    - **Stale reads lag one write** (the phase-56 mock's `k = 1`). A replica
      that lags by more is not modelled; one write is enough to produce the
      S5 counterexample.
    - **Foreign writers.** Increments of size 1 only, bounded by `AggMax`
      through `Reserved`, which reserves room for every intent's own step so
      the bound never restricts the endpoint's `applied` choice. Decreases are
      of size 1 and exist only when `AggDecreases` removes S1.
    - **A misrouted a1 read** reaches one other aggregate, with any value.
    - **Liveness with foreign writers** is argued, not checked (§4.3).
    - **Not modelled at all:** exact-decimal precision (docs/38 row 21 is an
      implementation hazard, tested in `tests/test_negative_only_readback.py`),
      the schema version on the baseline, and readers older than phase 56
      (`docs/22` R2-11).

---

## 6. Findings — where the code and the description differ

The instruction for this pass was to specify what the implementation does and
report divergences rather than specify the paper's version. Four, in descending
order of consequence. **None of them changes a measured number**; three are
completeness or precision defects in the description, and one is a framing
observation.

### F1 — `docs/26`'s own state-machine sketch is missing four of the ten edges

`docs/26:211` describes the machine as
`NONE → ABOUT-TO-FIRE → FIRED-UNCONFIRMED → {FIRED-CONFIRMED, FAILED-CONFIRMED,
PERMANENTLY-AMBIGUOUS}`. The code's `LEGAL_INTENT_TRANSITIONS` has ten edges,
and the sketch omits `ABOUT_TO_FIRE → FIRED_CONFIRMED` and
`ABOUT_TO_FIRE → FAILED_CONFIRMED` — **the ordinary path every non-crashed
dispatch takes** — as well as the `FIRED_UNCONFIRMED` self-loop that the
reconciliation budget counts on, and the two operator edges out of
`PERMANENTLY_AMBIGUOUS`.

The sketch also implies a direct `ABOUT_TO_FIRE → PERMANENTLY_AMBIGUOUS` edge.
There is none: escalation must pass through `FIRED_UNCONFIRMED` via the recovery
claim, which is what advances the version and consumes the lease, and which is
therefore what stops a late original worker from persisting its own resolution.

The manuscript is **not** affected: §IV defers to
`scripts/gen_state_machine.py`, which imports the edge set from the code. This
is a defect in the direction document, which is what a reader working from the
handoff would build from. `test_the_specification_has_exactly_the_code_s_ten_edges`
pins both absences.

### F2 — §IV describes one pre-dispatch failure path; the code has two

§IV (`04-protocol.tex:25-29`) documents the barrier-failure path:
`FAILED_CONFIRMED` with evidence `LOCAL_NO_DISPATCH`
(`intent_workflow.py:454-476`). The code has a second, at `:505-526`: a rejected
**preflight**, when the worker still owns the lease, also persists
`FAILED_CONFIRMED` — with reason `pre-dispatch-preflight-failure`, and with **no
evidence class at all**, where the barrier path sets `LOCAL_NO_DISPATCH`.

Both are sound: the preflight is before transmission, so no bytes were sent.
Neither reason string, and no consumer of `LOCAL_NO_DISPATCH`, exists anywhere
outside the line that writes it — `experiments/baselines/intent_classifier.py`
maps on **status**, not reason, so both paths classify identically and **no
measured number moves**. The defect is that §IV says *"this is the path that
produces the measured result of §VI"* about one of two paths that produce it.
Both are modelled (`BarrierFails`, `PreflightRejects`).

### F3 — the B3 ablation and the WS-4 write-loss regime are the same model state

`NoBarrierDurabilityBarrier.confirm_durable` returns `True` without issuing any
command (`experiments/baselines/b3_no_barrier.py:78-90`).
`RealWaitAofDurabilityBarrier.confirm_durable` returns `True` when Redis reports
`local_fsyncs >= 1` (`durability.py:332`) — which, under `dm-flakey
drop_writes`, it does on every request while the kernel discards the write.

Their *durability* behaviour is the identical model state — the barrier said yes
and `disk` did not advance — and in `AEP.tla` it is literally the same
expression: `Fsync(s) == IF BarrierEnabled /\ TruthfulFsync THEN s ELSE disk`.

**They are not, however, the same system, and the model checker is what makes
the difference measurable.** Compare the two configurations that explore a
*complete* state space, `write-loss-no-restart` and `b3-no-barrier`: 200,400
against 182,056 distinct states, both at depth 28. The 18,344-state gap is one
action. `BarrierFails` is guarded by `BarrierEnabled`, so the ablated barrier
*cannot report failure* — it returns `True` without asking anything — while the
real barrier under write loss still raises on a `WAITAOF` timeout or a malformed
response.

(The comparison is drawn between two *passing* configurations deliberately.
A failing configuration stops at its first counterexample, so its state count
reflects the search order rather than the model — `write-loss` was observed at
705, 667 and 729 distinct states on three runs of the identical config, while
every passing configuration reproduced its count exactly. §4.2 says so, and no
argument here rests on a failing run's count.)

So the precise statement is sharper than "AEP-full degrades into B3", and better
for the paper:

> Write loss removes the barrier's ability to **inform** while leaving its
> ability to **fail**. It keeps the failure mode that does not matter — Redis
> did not answer — and silently removes the only one that does: the write was
> not durable. The barrier is not a durability guarantee; it is a *query* about
> durability, and it inherits the truthfulness of whatever answers it.

That also explains why the ablation and the fault are not interchangeable as
evidence, which matters because `b3_no_barrier.py` already warns that *"any
B3-versus-AEP claim must say which fault was in force"*.

### F4 — the reconciliation delay is stated as politeness and used as a precondition

§III states the delay under F4 — *"recovery waits out a reconciliation delay
before drawing any conclusion"* — and separately declares the residual under
Clocks — *"a scheduling gap remains between a successful preflight and
transmission, and we declare it as such"*. So the paper does not hide it.

What the model adds is its **role**. `NoLostEffect` does not merely become
tidier with the delay; it is *false without it*, in eight steps
(`no-reconcile-delay`). The delay is a precondition of P2's soundness, not a
courtesy about late effects, and §IV's P2 argument — four links, barrier to
preflight — does not mention it. This is a reclassification of an existing
statement rather than a missing one, and it is the thing §IV-D should say when
it is written.

### A precision note on P2's wording

§IV's P2 reads *"eventually assigned **exactly one** of `FIRED_CONFIRMED`,
`FAILED_CONFIRMED` or `PERMANENTLY_AMBIGUOUS`"*. The code permits
`PERMANENTLY_AMBIGUOUS → FIRED_CONFIRMED` and `→ FAILED_CONFIRMED`
(`intents.py:87-94`), so an intent can be assigned two of the three over its
life. §IV's P3 paragraph does say the operator transition is the only exit, so
the manuscript is consistent with itself; the property *statement* is loose.
The model checks `store.status[i] ∈ Terminal`, i.e. reaches a terminal
**automated** state, and the `operator` configuration shows what the word
"automated" is doing: an unauthenticated operator (`docs/22` §5.3) can convert a
declared ambiguity into a lost effect, and nothing in the protocol checks the
assertion.

---

## 7. What a model-checked property does and does not establish

This section exists to be lifted into §VIII, scoped the way WS-4's and WS-6's
results are scoped.

**It is a statement about the model, not about the deployment.** TLC explored
every reachable state of `AEP.tla` under the bounds in §4.3 and found no state
violating the listed properties. That is a fact about a 476-line mathematical
object (`AEP.tla` is 1,066 lines, of which the rest is the commentary tying each
action to the `file:line` it was transcribed from; 329 and 732 before phase 57
added `NEGATIVE_ONLY_READBACK`, counting lines that are not blank, comment or
a separator rule), and it transfers to the running system only as far as the
object resembles it. The aggregate bounds of §4.4 are part of "the bounds" here.

Specifically, a green run here does **not** establish:

- **That the Python implements the model.** Nothing connects them but a
  transcription performed by hand and one gate over the transition table and
  status alphabet. `check_tla_transitions.py` closes the drift that matters
  most and closes nothing else: it cannot tell whether `Resolve` still matches
  `WriteAheadRunner.execute`. Refinement is not proven and is not claimed.
- **That the Lua is correct.** The scripts are modelled by their *guards*, as
  read from the source. A defect in the Lua's JSON handling, its deep-equality
  check, or its arithmetic is invisible here.
- **That Redis behaves as assumed.** Script atomicity, expiry, `WAITAOF`
  semantics and AOF prefix behaviour are assumptions. WS-4 is the standing
  demonstration that one of them can be false in a way nothing detects — and
  it is modelled as an assumption switch precisely because it *was* false.
- **Anything at a larger scale.** Two workers, two intents, five versions, one
  step. Small-scope arguments are an empirical heuristic, not a theorem; a bug
  needing three workers or a second step would not appear.
- **Anything about the properties not checked.** §5 is ten items long and
  includes every cryptographic claim the implementation makes.
- **That `NEGATIVE_ONLY_READBACK` is live when foreign writers are active.**
  Liveness for that class is checked with them off and argued with them on
  (§4.4).
- **Anything about liveness in an unbounded run.** §5 exclusion 6.

What it *does* establish is narrower and still worth having:

- The state machine, the fences and the classification table **compose** into
  the trilemma properties. That was previously an argument over code paths;
  `docs/22` NC-12 says so in as many words — *"Argued from code paths, not
  model-checked"* — and NC-12 is the non-claim this workstream retires.
- **Which assumptions are load-bearing, and what each one costs.** This is the
  part an argument over code paths is worst at. Nine configurations each remove
  one stated assumption and produce a concrete counterexample trace: the AOF
  rewind un-fences a writer in 36 states; an untruthful endpoint produces an
  undetected duplicate; the ablated barrier is harmless until a restart, and
  then is not. Four more do the same for `NEGATIVE_ONLY_READBACK`'s S0, S1, S3
  and S5 (§4.4): a stale or a misrouted `a1` read turns the one-directional
  refutation into a lost effect and then an undetected duplicate; a decrease
  landing exactly on `a0` turns it into a lost effect; without the barrier a
  worker dispatches before its baseline is durable.
- **That two residuals already declared from probes have a second, independent
  derivation.** R1-3 and the F5 scheduling gap were confirmed by executable
  probes against the code; they now also fall out of a model built from the
  guards, which is a different kind of evidence for the same claim.

The honest summary for §VIII: *model checking moved AEP's safety argument from
"we read the code paths" to "the code paths, as transcribed, compose — and here
are the nine assumptions they compose under". It did not verify the
implementation, and no claim here is a claim about the deployed system.*
