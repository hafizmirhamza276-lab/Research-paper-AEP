# Phase 58: N1.4a pre-registration, NEGATIVE_ONLY_READBACK experiment

**This file must be committed by the author BEFORE any N1 collection exists.** That is rule 5 of `docs/26-journal-readiness-direction.md` §3. Nothing here changes once data arrives. If it turns out to be wrong, it stays wrong in the record.

**Status when written (2026-12-15).**
- No N1 data exists under `experiments/results/`.
- The only N1 runs ever executed are a smoke into `.scratch/phase58/smoke-n1/`, which git ignores. **A smoke result is not data**, and no number from it appears below as evidence.
- The two smoke-derived quantities used here are a wall-clock time and a sanity check that the settlement window is at least the design floor. Each is labelled where it is used.

Design of record: `docs/38-negative-only-readback.md` §8, with the changes in §1 below. Prediction source: `reports/phase-report-55-n1-design-2026-12-14.md` (frozen matrix, `scripts/analyse_n1_prediction.py`). Implementation: phase 56 (protocol and mock), phase 58 (harness, oracle, regime, analysis).

---

## 1. Design

**One physical endpoint, two declarations.**
- The endpoint is `ledger_postings_agg`. Its mock config is `NO_READBACK` with a per-resource aggregate: `aggregate_scope: per_resource`, `aggregate_increment: 1` (so `d = 1`). Every execution has its own target, `account-<execution_id>`.
- **Arm C** runs AEP-full with `declared_capability = NO_READBACK`. This is the control.
- **Arm N** runs AEP-full with `declared_capability = NEGATIVE_ONLY_READBACK`.
- The declaration is a `RunConfig` field inside `config_digest`. It is omitted from the digest when unset, so every frozen digest is unchanged.
- The two arms with the same (q, ρ, crash point, repetition) get the same seed (`n1_cell_seed`). Their rendered `mock-api.yaml` files are therefore byte-identical.

**Factors (full grid, no reduction).**

| factor | levels | where set |
|---|---|---|
| arm | C (`NO_READBACK`), N (`NEGATIVE_ONLY_READBACK`) | `RunConfig.declared_capability` |
| crash point | the six `ROADMAP_CRASH_POINTS` | as in the frozen matrix |
| stale-read probability q | 0, 0.1, 0.5 | mock `aggregate_stale_read_probability` |
| foreign-writer rate ρ | 0, 1/30 s⁻¹ | mock `aggregate_foreign_writer_rate`, delivered by the harness pump |

That gives 2 × 6 × 3 × 2 = **72 cells**. Arm C never reads the aggregate, so q cannot change arm C. ρ cannot change arm C's protocol decisions either. Arm C is collected at every (q, ρ) anyway, so that every arm-N cell has a paired control drawn from the same interleaved session.

**Shape and order.**
- Each cell gets `k = 15` runs of 10 executions, with 2 workers and crash probability 1.0. This is the frozen session-3 shape the H2 prediction comes from, except that k = 15 instead of 3.
- That is **1 080 runs and 10 800 executions**.
- Runs are interleaved at run level by the repo's sort key `(tier, repetition, cell_key)`: every cell's repetition r runs before any cell's repetition r + 1, so drift cannot line up with an arm.
- The regimes are `N1_REGIMES` in `experiments/run_matrix.py`, tier 6, and are not part of the default `REGIMES`.

**Deviations from docs/38 §8, stated before data.**
1. **ρ has two levels**, {0, 1/30}, not three. This follows the phase-58 prompt ("0 and a moderate value"). 1/30 s⁻¹ gives e^(−ρW) ≈ e^(−1) at the measured window, the midpoint of the useful range.
2. **No 48-cell reduction.** The prompt asks for arms × q × ρ × six crash points. The measured cost (§5) fits under 12 h.
3. **q applies to every aggregate read, a0 included.** docs/38 §8 says "a0 reads are always fresh". The phase-56 mock's knob does not distinguish the two reads, and `experiments/mock_api/` is outside this phase's bounds. Consequences:
   - **At ρ = 0 this is inert.** A stale read subtracts the most recent increment on the same per-resource key. Before an execution's own a0 read, its target has received no increment, so a stale a0 equals the fresh a0.
   - **At ρ > 0 a stale a0 can be one lower.** That can only turn a REFUTED into an ambiguous outcome; docs/38 §2 calls this the conservative direction. It cannot create an unsound refutation.
   - H3 is evaluated at ρ = 0, where the deviation is inert.
4. **Nothing retries after a refutation.** AEP-full's resume policy is `NEXT_EXECUTION`. An unsound refutation therefore appears as `FAILED_CONFIRMED` with ≥ 1 applied oracle row:
   - the oracle column `UNSOUND refuted`;
   - reconcile's rule-2 disagreement;
   - a lost effect.
   
   It does **not** appear as an undetected duplicate. The duplicate is "waiting to happen" in an application that would retry. H1 therefore names UNSOUND refutations as its primary count, and undetected duplicates and lost effects as additional counts. Runs with UNSOUND refutations report `agrees = false`. That is expected at q > 0, and such runs are not excluded.
5. **Foreign writes are delivered in 1 s ticks.**
   - The harness pump (`experiments/harness/runner.py` `_foreign_pump`, `FOREIGN_TICK_SECONDS = 1.0`; its HTTP transport is `ForeignWriterHook` in `experiments/harness/faults.py`) posts each target's elapsed seconds to the mock's seeded Poisson process every second. It runs from before the workers start until settling ends.
   - A write that arrives during a tick lands at the tick's end.
   - "Delivered" means the mock answered 200 and counted it. The oracle also checks the total against the mock's own `foreign_write` log (`foreign_delivery_agrees`).

---

## 2. Unit, metrics and the oracle

**The unit is the run.** Every interval is a percentile cluster bootstrap over runs: 10 000 resamples, seed 20260806, runs resampled within each crash-point stratum. It reuses `scripts/analyse_n1_prediction.py`.

Per execution, from the ground-truth ledger and the run log (`experiments/harness/n1_oracle.py`, schema `aep.n1-run/1`):
- **REFUTED**: final status `FAILED_CONFIRMED` with last transition reason `negative-only-aggregate-unchanged`.
  - **SOUND refuted**: REFUTED and 0 applied rows on the execution's target.
  - **UNSOUND refuted**: REFUTED and ≥ 1 applied row.
- **Declared ambiguity, undetected duplicate, lost effect**: the same predicates as `experiments/harness/reconcile.py`.
- **Removable** (arm C): declared ambiguous AND 0 applied rows.
- **Removed share**: arm C's declared-ambiguity rate minus arm N's, pooled over the six crash points and stratified by crash point.
- **Foreign increments delivered**: per run, from the pump's successful calls, cross-checked against the mock's log. Per execution, the oracle also counts foreign increments in the window [a0 read, a1 read].

---

## 3. Hypotheses, predictions and refutation conditions

`MIN_RUNS_PER_CELL = 15`. A hypothesis whose cells have fewer runs is **INCONCLUSIVE**, never NOT REFUTED.

### H1: soundness at q = 0, with and without foreign writers
**Prediction.** In arm N at q = 0, for both ρ levels and all six crash points, there are zero UNSOUND refutations, zero undetected duplicates and zero lost effects.

**REFUTED if** any single execution in those 12 cells (180 runs, 1 800 executions) is UNSOUND refuted, an undetected duplicate, or a lost effect. A refutation is a finding about S0–S5 or the implementation, and is reported as such.

If the prediction holds, the run-level statement is "0 of 180 runs". The one-sided 95 % upper bound on the per-execution silent-error rate is 3/1 800 ≈ 0.0017 (rule of three, executions; reported, not the unit).

### H2: benefit at q = 0, ρ = 0
**Prediction** (N1.1, frozen data, NO_READBACK):
- removed share **0.361**, with the run-clustered interval **[0.339, 0.383]**;
- per crash point, the removed fraction is:

| crash point | predicted |
|---|---|
| before_intent_write | 0 |
| after_intent_before_barrier | 1.0 |
| after_barrier_before_dispatch | 1.0 |
| mid_dispatch | ≈ 0.067 |
| after_response_before_resolution | 0 |
| after_resolution_before_barrier | ≈ 0.10 |

**REFUTED if either:**
- (a) at `after_intent_before_barrier` or `after_barrier_before_dispatch`, any arm-N execution is declared ambiguous with 0 applied rows and 0 (or unmeasured) foreign increments in its window; or
- (b) the 95 % run-clustered interval of the removed share excludes arm C's removable rate measured in this same collection (the oracle's own upper bound).

Reported, but not deciding: whether the removed-share interval overlaps the N1.1 interval [0.339, 0.383]. The frozen and new collections differ in k and in session, so a drift between them is a finding, not a refutation.

### H2′: the effect of foreign writers, q = 0, ρ = 1/30
**Bound, derived from docs/38 and the harness, not fitted.**
- The window W = a1 read − a0 read satisfies W ≥ T_client + Buffer + settlement_lag = 5 + 15 + 0 = 20 s. Reason: `prepared_at` is set at the intent CAS, *after* the a0 read (`aep_core/core/intent_workflow.py`, the `_read_aggregate_baseline` call before `create_intent`), and recovery reads a1 only once `TIME ≥ reconcile_after = prepared_at + 20 s`.
- Foreign writes are delivered in ticks. A write that arrives during a tick lands at the tick's end, so the arrival time covered by deliveries inside the window is at least W minus the longest tick period. The pump ticks nominally every 1 s. Its real period is 1 s plus the time that tick's POSTs take: in the smoke, 10 130 consecutive deliveries had a median gap of 1.024 s, a 99th percentile of 1.108 s and a maximum of 1.148 s (tooling data, not experiment data). The bound allows a tick period of up to **2 s**, chosen before data so that it does not rest on the nominal tick. The effective W is therefore ≥ 20 − 2 = **18 s** (`W_EFFECTIVE_MIN_SECONDS` in `scripts/analyse_n1.py`).
- A removable execution can be refuted only if no foreign increment lands in its window. Under a Poisson rate ρ, that probability is ≤ e^(−ρ·18) = **0.5488** at ρ = 1/30.
- Hence, stratified by crash point:
  `removed_share(ρ) ≤ removable_C(ρ) × e^(−ρ·18)`.
  With removable_C at its N1.1 value of 0.361 (upper end 0.383), the bound is **0.198** (0.210).
- **Point prediction (reported, not deciding):** removable_C × mean over executions of e^(−ρW), with W measured per execution. At W ≈ 30 s (the N1.1 median recovery latency at the pre-dispatch points), that is ≈ 0.361 × e^(−1) ≈ **0.13**.
- Smoke check (not data): the smoke's measured windows were all ≥ 25 s, consistent with the 20 s floor.

**REFUTED if either:**
- (a) the 95 % CI lower bound of removed_share(ρ) exceeds (arm C removable rate's CI upper bound) × e^(−ρ·18); or
- (b) the 95 % CI lower bound of removed_share(ρ) − removed_share(0) is > 0, because foreign writes can only take refutations away.

### H3: the boundary, stale a1 reads (q > 0, ρ = 0, arm N)
**Prediction.**
- UNSOUND refutations appear only in executions whose effect was applied. By crash point:
  - at mid_dispatch, after_response_before_resolution, and the applied part of after_resolution_before_barrier: present;
  - at the three earlier crash points: never.
- Their number grows with q. A stale a1 hides an execution's own increment exactly when that increment was the most recent one on the target, which at ρ = 0 is always true. So the expected count is ≈ q × (applied executions that reach an a1 read): roughly 15 per cell at q = 0.1 and 75 per cell at q = 0.5, where 150 executions were applied.
- These magnitudes are expectations, not refutation thresholds.

**REFUTED if** the UNSOUND count at q = 0.5, summed over crash points, is 0, or is not larger than the count at q = 0.1. A zero at q = 0.5 means the injector did not bite. That is a tooling defect, reported under docs/26 rule 13.

### Tooling checks (they do not decide any H, but they gate the report)
Any of the following is reported as a tooling defect:
- `foreign_delivery_agrees = false` in any run;
- any foreign-hook call failure;
- a run with ρ > 0 and zero delivered increments, **except** at `before_intent_write`.

The exception exists because at `before_intent_write` the worker dies before any intent exists, so there is nothing to recover and no a1 read. Those runs last about 3 s, and zero deliveries there is expected.

---

## 4. Why k = 15
- The prompt requires ≥ 15 runs per cell, so that every interval has ≥ 15 clusters.
- The N1.1 intervals need no more than that:
  - at the two pre-dispatch points the predicted contrast is 30/30 → 0/30, with zero between-run variance in the frozen data;
  - for H2 at `mid_dispatch` (removable 2/30), 150 executions see at least one removable execution with probability 1 − (28/30)^150 ≈ 0.99997 if the frozen rate holds;
  - for H1, k = 15 gives 180 arm-N runs at q = 0 (above).
- k is fixed now. There is no adaptive increase.

## 5. Cost
Measured, smoke run, not data: one repetition of all 72 cells took 0.67 h (run wall time: median 37.1 s, mean 33.7 s). For 15 repetitions that is **≈ 10.1 h**, under the 12 h threshold. The plan's built-in wall-time model says 13.05 h; that model is fitted to other regimes and is not used here.

## 6. Commands (exact)
Collection. R is a NEW dated root. Before the first data commit, the author must add it to `scripts/check_prereg_order.py` `EXPECTED`, pointing at this file:
```
R=experiments/results/n1-negative-only-<date>
docker compose -f compose.phase2.yml up -d --wait
docker exec aep-phase2-redis72 redis-cli -n 15 SET aep:test-instance-marker 1
AEP_HARNESS_SUSPEND_DISABLED=1 uv run --frozen python -m experiments.run_matrix \
    --results-root "$R" --regime n1 --max-tier 6 --redis-url redis://127.0.0.1:6381/15
```
Resume after an interruption: the same command with `--resume`. It re-runs only runs without a parseable `summary.json`, with the same seeds.

Analysis:
```
uv run --frozen python scripts/analyse_n1.py --results-root "$R" --json "$R/analysis/n1-analysis.json"
```
The defaults are `--resamples 10000 --seed 20260806`.

## 7. Stopping rule and exclusions
- Collect all 1 080 planned runs. There is no early stopping on any outcome, in either direction.
- The matrix's D4 halt fires only on an AEP-full undetected duplicate. If it fires, the collection stops, the reproduction is minimised, and that is reported as the primary finding.
- A run that fails to complete is re-run via `--resume`.
- **No run with an `n1` block is excluded from the verdicts.** Runs flagged `coordinator_restarted_unexpectedly` or `settled = false` are listed by run id in the results report.

## 8. What this experiment cannot show
- **Liveness with foreign writers is argued, not model-checked.** Phase 57's TLC runs check safety with foreign writers. The liveness configuration does not include them (`reports/phase-report-57-n1-tla-2026-12-14.md`).
- **A monotone, fresh, covering aggregate on a real endpoint is an empirical question.** S1 (monotone), S5 (fresh a1) and S0 (the aggregate covers the mutation) hold in the mock by construction. Here they are violated only on purpose (q, and the unused non-monotone knob). Whether any production API offers such an aggregate is not tested.
- **The mock endpoint is the only endpoint.** No real provider, network or batch-posting delay (S4 as "visible in the aggregate") is exercised.
- The foreign writer is a Poisson process, delivered in 1 s ticks, on a per-resource aggregate. Bursty or adversarial writers, and endpoint-wide aggregates (`aggregate_scope: global`), are not in the design.
- The a1 read's latency is not measured as a cost of the class.
