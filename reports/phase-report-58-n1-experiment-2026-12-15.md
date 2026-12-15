# Phase 58 report: N1.4a, build and pre-register the NEGATIVE_ONLY_READBACK experiment (no collection)

Date: 2026-12-15. Prompt: `prompts/phase-58-n1-experiment-2026-12-15.md`. Branch `phase-58-n1-experiment`, HEAD `7b8262c`. Nothing is committed or staged, and no git command that writes was run. The only git commands used were `status`, `diff`, `rev-parse`, `archive` (to a tar stream extracted into `.scratch/`) and `check-ignore`.

**No data was collected.** Nothing was written under `experiments/results/`; `find experiments/results -newer <prompt>` returns nothing. The smoke ran into `.scratch/`, which `.gitignore:132` ignores. **Smoke numbers are not data** and are quoted below only as tooling evidence.

## Asked
Steps 1 to 10 of the prompt:
- the harness adapter for a per-arm declaration;
- the oracle's SOUND/UNSOUND classification and delivered foreign increments;
- proof that both knobs fire;
- a new Regime;
- `scripts/analyse_n1.py` with tests;
- a smoke run into `.scratch/`;
- the pre-registration file;
- the CI suite.

## Done
1. **Phase number 58.** Phase 57 was the last in `prompts/` and `reports/`, and the branch is named `phase-58-…`. The prompt is saved verbatim at `prompts/phase-58-n1-experiment-2026-12-15.md`.
2. **Host check.**
   - The first run failed two gates: dm-flakey, and "Redis … not the server inside aep-phase2-redis72": the container was not running.
   - The obvious fix, applied once, was `docker compose -f compose.phase2.yml up -d`.
   - On the second run only dm-flakey fails. That is expected on this host, and N1 injects no storage fault, so it is unused. Raw output is below.
   - Separately, the freshly started Redis lacked `aep:test-instance-marker` on db 15, and the harness refused to run. It was set with `redis-cli -n 15 SET aep:test-instance-marker 1`, which is the command the harness's own refusal message gives.
3. **Harness adapter.**
   - `RunConfig.declared_capability` (`experiments/harness/config.py`) is omitted from `_body()` when `None`. Every existing `config_digest` is therefore unchanged, and a test re-reads a frozen run config.
   - When set, it is validated as a `ReconciliationCapability` and is part of the digest.
   - `composition.endpoint_capability` returns it when set. `build_connector` passes the mock's `aggregate.increment` as `d` for aggregate classes.
   - A run that declares NEGATIVE_ONLY on an endpoint without an aggregate is refused with `RunAborted`.
   - Every aggregate read, a0 by the worker and a1 by recovery, is logged as `aggregate_read` by `AggregateLoggingConnector`, which is used only when a declaration is set.
   - Aggregates stay decimal strings end to end and are compared only via `int()`. A test covers 2^53 vs 2^53 + 1.
4. **Oracle** (`experiments/harness/n1_oracle.py`, schema `aep.n1-run/1`, written to `summary.json` under `n1` only for declared runs).
   - REFUTED means status `FAILED_CONFIRMED` with last transition reason `negative-only-aggregate-unchanged`. It splits into **SOUND** (0 applied ledger rows on the target) and **UNSOUND** (≥ 1), as separate columns.
   - Undetected duplicate and lost effect use reconcile.py's predicates.
   - Foreign increments are counted per run only from hook calls the mock answered 200. They are cross-checked against the mock's own `foreign_write` log (`foreign_delivery_agrees`), and counted per execution inside [a0 read, a1 read].
5. **Fault delivery (rule 13).**
   - The stale-read knob: tests at q = 0.1 and q = 0.5 assert the stale fraction over ≥ 2 000 reads is within 4 binomial SD. A failing-branch test shows the rate assertion raises on q = 0.
   - The foreign-writer hook: a test shows ρ > 0 moves the aggregate between a0 and a1 and ρ = 0 does not. A failing-branch test shows the "moved" assertion raises when no writes are delivered.
   - These unit tests drive the mock directly. The runner's pump path is proven end to end:
     - the smoke delivered writes in every ρ > 0 run except `before_intent_write`, where there is nothing to recover;
     - every run had delivered == mock-logged;
     - with the hook broken in place (mutant M3), the analysis reports the run as non-delivered with 330 hook failures.
6. **Regime.** `N1_REGIMES` in `experiments/run_matrix.py`: 12 Regime objects for 2 arms × q {0, 0.1, 0.5} × ρ {0, 1/30}. Each covers the six crash points, with 15 runs × 10 executions and 2 workers.
   - Tier 6. Selected only by `--regime n1` (or a single name) with `--max-tier 6`. With n1 selected and `--max-tier` below 6, the run exits with an error instead of planning zero runs.
   - Not in `REGIMES`. No existing Regime object changed. The dataclass gained an optional `n1` field, echoed only when set.
   - The seeds of arm C and arm N are paired. Their rendered `mock-api.yaml` is byte-identical.
   - Plan: 72 cells, **1 080 runs, 10 800 executions**. The first 72 runs are repetition 0 of every cell (run-level interleave via the existing sort key), and each seed is shared by exactly one C/N pair.
   - **k = 15**, the prompt's floor (justification in the prediction file §4).
   - **Wall clock: 10.1 h**, measured from the smoke (0.67 h per repetition of all 72 cells; run mean 33.7 s). That is under 12 h, so there is no reduced design and no STOP. The plan's built-in model says 13.05 h; it is fitted to other regimes and overestimates this one.
7. **`scripts/analyse_n1.py` + `tests/test_analyse_n1.py`** (32 tests).
   - The per-cell table has every column the prompt names. Non-delivery is split into runs (`nd_r`) and hook failures.
   - Intervals are run-clustered, reusing `analyse_n1_prediction._rate` / `_stratified_rate` and `experiments.statistics`.
   - H1, H2, H2′ and H3 verdicts are REFUTED / NOT REFUTED / INCONCLUSIVE. With fewer than 15 runs per cell the verdict is always INCONCLUSIVE.
   - Synthetic inputs with known verdicts include REFUTED cases for H1, H2(a), H2′(a) and H3.
8. **Smoke.**
   - `--regime n1 --max-runs 72` = repetition 0 of every cell, into `.scratch/phase58/smoke-n1`.
   - 72/72 collected. The 8 runs with `agrees = false` are all arm N with q > 0: an UNSOUND refutation is a reconcile rule-2 disagreement by construction.
   - The analysis gives rc 0, and every verdict is INCONCLUSIVE (1 run per cell), as it must be.
   - The table is below. **It is not data.**
9. **Pre-registration:** `reports/phase-report-58-n1-prediction-2026-12-15.md`. It contains:
   - H1, H2, H2′ and H3, each with an exact refutation condition;
   - the H2′ bound `removed_share(ρ) ≤ removable_C × e^(−ρ·19)` (= 0.192 at the N1.1 value), derived from the 20 s settlement floor minus the 1 s delivery tick;
   - k, the unit, the exact commands, the stopping rule, and "What this experiment cannot show".
10. **Tests.**
    - New tests: 70 passed (32 analysis + 38 harness). After the escalation fix, 117 passed together with `tests/test_azure_client.py`.
    - CI command: **5 failed, 2 893 passed, 37 skipped; coverage 91.17 %** (gate 90 %).
    - All 5 failures fail identically on a `git archive HEAD` copy, so none is this phase's. The first CI run had a sixth failure, which was this phase's; it was fixed (see Not done and why).

**No-regression check for the three existing classes.** I ran a fixed-seed smoke twice, first from a `git archive HEAD` copy, then from the working tree. Each smoke was AEP_FULL × {after_intent_before_barrier, mid_dispatch} × {payments, notifications, ledger_postings}, 1 run each, seed 20260806. The six runs are identical after normalising the results-root path:
- the current code recomputes HEAD's `config_digest`;
- the mock-config echo is identical;
- every execution has the same final status and outcome class;
- every `summary.json` key and value is the same, with no `n1` key;
- no new event types appear.

`--plan-only` for the default invocation writes a `matrix-plan.json` identical to HEAD's apart from `results_root`, and identical stdout.

**Rule 13, the new gates shown failing.** Three mutants were edited in place, run, then restored, with `cmp` identical afterwards:
- **M1**, the oracle always says SOUND: killed by `test_unsound_refutation_is_counted_and_not_sound`;
- **M2**, H1 ignores UNSOUND: killed by `test_h1_refuted`;
- **M3**, the foreign hook always fails: a real run reports `nd_r = 1` and 330 hook failures.

**How the work was produced.** Code and tests were written by subagents and checked by me with every command in this report.
- Harness: attempt 1 was rejected. It crashed the default plan with an unbound `keying` in `build_cells`, and stopped the pump before settling, which would have voided ρ. Attempt 2 then failed the Azure-transport gate. Under the two-strike rule the fix was escalated, which moved the pump's HTTP transport into `faults.py`.
- Analysis: attempt 1 was rejected (float matching of ρ; my under-specified H2′). Two small corrections followed, one of them to my own wrong literal 0.5310 → 0.5308.
- The build log is at `.scratch/phase58/build-log.md`, not `docs/build-log.md`, because `docs/` is outside this phase's bounds.

## Not done and why
- **No collection**, as instructed. The prediction file must be committed first.
- **`scripts/check_prereg_order.py` was not updated.** It is outside the bounds. Before the first N1 data commit, the author must add the N1 results root to `EXPECTED`, pointing at the prediction file; otherwise the gate fails by design.
- **One deviation from docs/38 §8 could not be removed within the bounds: q also applies to a0.** The mock's stale knob is endpoint-wide, and `experiments/mock_api/` is out of bounds. I judged this not a STOP:
  - it is provably inert at ρ = 0, which is where H3 is evaluated;
  - at ρ > 0 it can only make refutation less likely (the conservative direction);
  - it is pre-registered as deviation 3.
  
  If the author disagrees, this is the point to stop and change the mock first.
- **The prompt's parenthetical "REFUTED (and therefore retried)" does not hold in this harness.** AEP-full is `NEXT_EXECUTION`, and nothing retries a FAILED_CONFIRMED execution. An unsound refutation therefore appears as UNSOUND refuted, plus a reconcile disagreement, plus a lost effect, never as an undetected duplicate. This is pre-registered as deviation 4. Adding a retry would change the existing system's behaviour.

## Findings outside scope
1. The comment above `NON_AZURE_HTTP` in `tests/test_azure_client.py` (about lines 200–204) describes `faults.py` as toxiproxy-only. It now also drives the N1 foreign-writer hook. The gate passes; the prose is incomplete.
2. **`config_digest` depends on the results root.** Its docstring says a configuration "written to a different directory is the same configuration". But `mock_api_config_path` (inside the digest) embeds the results root, so the same run under two roots has two digests. The no-regression check had to normalise paths for this reason. This is pre-existing and was not changed.
3. Pre-existing CI failures beyond the two the prompt names, all failing identically at HEAD:
   - three `tests/test_b5_collect_contract.py` tests;
   - one `tests/test_cumulative_counter.py` test, whose member varies between runs: `test_sigkill_mid_flight…` in one run and `test_the_probe_detects_loss_when_it_is_injected` in another, 1 of 14 each time, at HEAD too.
   
   `test_no_increment_is_lost_under_concurrent_writers[8]` passed in both runs here.
4. A collection with q > 0 will end `run_matrix` with exit status 1 and list the UNSOUND runs as "did not agree". That is correct, but an operator should expect it. It is not a collection failure.
5. phase-56 finding 1 still applies: `paper/generated/numbers.tex` `\HarnessLoc` will drift further (≈ +700 harness lines).
6. `docker compose up` on a fresh container leaves db 15 without the disposable-instance marker. `docs/27` might say so.

## Smoke per-cell table (NOT DATA, 1 run per cell, `.scratch/phase58/smoke-n1`)
Columns:
- `dup`: undetected duplicates;
- `lost`: lost effects;
- `ambig`: declared ambiguity;
- `SOUND` / `UNSOUND`: refuted executions;
- `fid`: foreign increments delivered;
- `nd_r`: runs with ρ > 0 and nothing delivered, or delivered ≠ mock-logged (expected at `before_intent_write`, where runs last ≈ 3 s);
- `hook`: hook failures;
- `removable`: arm C only.
```
=== Per-Cell Table ===
arm                        q     rho     crash_point                        runs execs dup lost ambig_pt ambig_CI95       SOUND UNSOUND fid   nd_r hook removable 
------------------------------------------------------------------------------------------------------------------------------------------------------------------
NEGATIVE_ONLY_READBACK      0.00  0.0000 after_barrier_before_dispatch         1    10   0    0    0.000 [0.000,0.000]       10       0     0    0    0    --     
NEGATIVE_ONLY_READBACK      0.00  0.0000 after_intent_before_barrier           1    10   0    0    0.000 [0.000,0.000]       10       0     0    0    0    --     
NEGATIVE_ONLY_READBACK      0.00  0.0000 after_resolution_before_barrier       1    10   0    0    0.200 [0.200,0.200]        0       0     0    0    0    --     
NEGATIVE_ONLY_READBACK      0.00  0.0000 after_response_before_resolution      1    10   0    0    1.000 [1.000,1.000]        0       0     0    0    0    --     
NEGATIVE_ONLY_READBACK      0.00  0.0000 before_intent_write                   1    10   0    0    0.000 [0.000,0.000]        0       0     0    0    0    --     
NEGATIVE_ONLY_READBACK      0.00  0.0000 mid_dispatch                          1    10   0    0    1.000 [1.000,1.000]        0       0     0    0    0    --     
NEGATIVE_ONLY_READBACK      0.00  0.0333 after_barrier_before_dispatch         1    10   0    0    0.500 [0.500,0.500]        5       0     9    0    0    --     
NEGATIVE_ONLY_READBACK      0.00  0.0333 after_intent_before_barrier           1    10   0    0    0.600 [0.600,0.600]        4       0    14    0    0    --     
NEGATIVE_ONLY_READBACK      0.00  0.0333 after_resolution_before_barrier       1    10   0    0    0.200 [0.200,0.200]        0       0    14    0    0    --     
NEGATIVE_ONLY_READBACK      0.00  0.0333 after_response_before_resolution      1    10   0    0    1.000 [1.000,1.000]        0       0    14    0    0    --     
NEGATIVE_ONLY_READBACK      0.00  0.0333 before_intent_write                   1    10   0    0    0.000 [0.000,0.000]        0       0     0    1    0    --     
NEGATIVE_ONLY_READBACK      0.00  0.0333 mid_dispatch                          1    10   0    0    1.000 [1.000,1.000]        0       0     9    0    0    --     
NEGATIVE_ONLY_READBACK      0.10  0.0000 after_barrier_before_dispatch         1    10   0    0    0.000 [0.000,0.000]       10       0     0    0    0    --     
NEGATIVE_ONLY_READBACK      0.10  0.0000 after_intent_before_barrier           1    10   0    0    0.000 [0.000,0.000]       10       0     0    0    0    --     
NEGATIVE_ONLY_READBACK      0.10  0.0000 after_resolution_before_barrier       1    10   0    0    0.100 [0.100,0.100]        0       0     0    0    0    --     
NEGATIVE_ONLY_READBACK      0.10  0.0000 after_response_before_resolution      1    10   0    1    0.800 [0.800,0.800]        1       1     0    0    0    --     
NEGATIVE_ONLY_READBACK      0.10  0.0000 before_intent_write                   1    10   0    0    0.000 [0.000,0.000]        0       0     0    0    0    --     
NEGATIVE_ONLY_READBACK      0.10  0.0000 mid_dispatch                          1    10   0    1    0.900 [0.900,0.900]        0       1     0    0    0    --     
NEGATIVE_ONLY_READBACK      0.10  0.0333 after_barrier_before_dispatch         1    10   0    0    0.700 [0.700,0.700]        3       0    13    0    0    --     
NEGATIVE_ONLY_READBACK      0.10  0.0333 after_intent_before_barrier           1    10   0    0    0.800 [0.800,0.800]        2       0    13    0    0    --     
NEGATIVE_ONLY_READBACK      0.10  0.0333 after_resolution_before_barrier       1    10   0    0    0.100 [0.100,0.100]        0       0    16    0    0    --     
NEGATIVE_ONLY_READBACK      0.10  0.0333 after_response_before_resolution      1    10   0    0    1.000 [1.000,1.000]        0       0    12    0    0    --     
NEGATIVE_ONLY_READBACK      0.10  0.0333 before_intent_write                   1    10   0    0    0.000 [0.000,0.000]        0       0     1    0    0    --     
NEGATIVE_ONLY_READBACK      0.10  0.0333 mid_dispatch                          1    10   0    1    0.900 [0.900,0.900]        0       1    13    0    0    --     
NEGATIVE_ONLY_READBACK      0.50  0.0000 after_barrier_before_dispatch         1    10   0    0    0.000 [0.000,0.000]       10       0     0    0    0    --     
NEGATIVE_ONLY_READBACK      0.50  0.0000 after_intent_before_barrier           1    10   0    0    0.000 [0.000,0.000]       10       0     0    0    0    --     
NEGATIVE_ONLY_READBACK      0.50  0.0000 after_resolution_before_barrier       1    10   0    0    0.200 [0.200,0.200]        0       0     0    0    0    --     
NEGATIVE_ONLY_READBACK      0.50  0.0000 after_response_before_resolution      1    10   0    5    0.300 [0.300,0.300]        2       5     0    0    0    --     
NEGATIVE_ONLY_READBACK      0.50  0.0000 before_intent_write                   1    10   0    0    0.000 [0.000,0.000]        0       0     0    0    0    --     
NEGATIVE_ONLY_READBACK      0.50  0.0000 mid_dispatch                          1    10   0    2    0.700 [0.700,0.700]        1       2     0    0    0    --     
NEGATIVE_ONLY_READBACK      0.50  0.0333 after_barrier_before_dispatch         1    10   0    0    0.600 [0.600,0.600]        4       0    14    0    0    --     
NEGATIVE_ONLY_READBACK      0.50  0.0333 after_intent_before_barrier           1    10   0    0    0.300 [0.300,0.300]        7       0     8    0    0    --     
NEGATIVE_ONLY_READBACK      0.50  0.0333 after_resolution_before_barrier       1    10   0    1    0.200 [0.200,0.200]        1       1    20    0    0    --     
NEGATIVE_ONLY_READBACK      0.50  0.0333 after_response_before_resolution      1    10   0    2    0.800 [0.800,0.800]        0       2    17    0    0    --     
NEGATIVE_ONLY_READBACK      0.50  0.0333 before_intent_write                   1    10   0    0    0.000 [0.000,0.000]        0       0     0    1    0    --     
NEGATIVE_ONLY_READBACK      0.50  0.0333 mid_dispatch                          1    10   0    2    0.800 [0.800,0.800]        0       2     9    0    0    --     
NO_READBACK                 0.00  0.0000 after_barrier_before_dispatch         1    10   0    0    1.000 [1.000,1.000]        0       0     0    0    0 1.000     
NO_READBACK                 0.00  0.0000 after_intent_before_barrier           1    10   0    0    1.000 [1.000,1.000]        0       0     0    0    0 1.000     
NO_READBACK                 0.00  0.0000 after_resolution_before_barrier       1    10   0    0    0.200 [0.200,0.200]        0       0     0    0    0 0.000     
NO_READBACK                 0.00  0.0000 after_response_before_resolution      1    10   0    0    1.000 [1.000,1.000]        0       0     0    0    0 0.000     
NO_READBACK                 0.00  0.0000 before_intent_write                   1    10   0    0    0.000 [0.000,0.000]        0       0     0    0    0 0.000     
NO_READBACK                 0.00  0.0000 mid_dispatch                          1    10   0    0    1.000 [1.000,1.000]        0       0     0    0    0 0.000     
NO_READBACK                 0.00  0.0333 after_barrier_before_dispatch         1    10   0    0    1.000 [1.000,1.000]        0       0     9    0    0 1.000     
NO_READBACK                 0.00  0.0333 after_intent_before_barrier           1    10   0    0    1.000 [1.000,1.000]        0       0    10    0    0 1.000     
NO_READBACK                 0.00  0.0333 after_resolution_before_barrier       1    10   0    0    0.200 [0.200,0.200]        0       0    14    0    0 0.000     
NO_READBACK                 0.00  0.0333 after_response_before_resolution      1    10   0    0    1.000 [1.000,1.000]        0       0    14    0    0 0.000     
NO_READBACK                 0.00  0.0333 before_intent_write                   1    10   0    0    0.000 [0.000,0.000]        0       0     0    1    0 0.000     
NO_READBACK                 0.00  0.0333 mid_dispatch                          1    10   0    0    1.000 [1.000,1.000]        0       0    10    0    0 0.000     
NO_READBACK                 0.10  0.0000 after_barrier_before_dispatch         1    10   0    0    1.000 [1.000,1.000]        0       0     0    0    0 1.000     
NO_READBACK                 0.10  0.0000 after_intent_before_barrier           1    10   0    0    1.000 [1.000,1.000]        0       0     0    0    0 1.000     
NO_READBACK                 0.10  0.0000 after_resolution_before_barrier       1    10   0    0    0.100 [0.100,0.100]        0       0     0    0    0 0.000     
NO_READBACK                 0.10  0.0000 after_response_before_resolution      1    10   0    0    1.000 [1.000,1.000]        0       0     0    0    0 0.100     
NO_READBACK                 0.10  0.0000 before_intent_write                   1    10   0    0    0.000 [0.000,0.000]        0       0     0    0    0 0.000     
NO_READBACK                 0.10  0.0000 mid_dispatch                          1    10   0    0    1.000 [1.000,1.000]        0       0     0    0    0 0.000     
NO_READBACK                 0.10  0.0333 after_barrier_before_dispatch         1    10   0    0    1.000 [1.000,1.000]        0       0    13    0    0 1.000     
NO_READBACK                 0.10  0.0333 after_intent_before_barrier           1    10   0    0    1.000 [1.000,1.000]        0       0    14    0    0 1.000     
NO_READBACK                 0.10  0.0333 after_resolution_before_barrier       1    10   0    0    0.100 [0.100,0.100]        0       0    16    0    0 0.100     
NO_READBACK                 0.10  0.0333 after_response_before_resolution      1    10   0    0    1.000 [1.000,1.000]        0       0    12    0    0 0.000     
NO_READBACK                 0.10  0.0333 before_intent_write                   1    10   0    0    0.000 [0.000,0.000]        0       0     1    0    0 0.000     
NO_READBACK                 0.10  0.0333 mid_dispatch                          1    10   0    0    1.000 [1.000,1.000]        0       0    13    0    0 0.000     
NO_READBACK                 0.50  0.0000 after_barrier_before_dispatch         1    10   0    0    1.000 [1.000,1.000]        0       0     0    0    0 1.000     
NO_READBACK                 0.50  0.0000 after_intent_before_barrier           1    10   0    0    1.000 [1.000,1.000]        0       0     0    0    0 1.000     
NO_READBACK                 0.50  0.0000 after_resolution_before_barrier       1    10   0    0    0.200 [0.200,0.200]        0       0     0    0    0 0.000     
NO_READBACK                 0.50  0.0000 after_response_before_resolution      1    10   0    0    1.000 [1.000,1.000]        0       0     0    0    0 0.200     
NO_READBACK                 0.50  0.0000 before_intent_write                   1    10   0    0    0.000 [0.000,0.000]        0       0     0    0    0 0.000     
NO_READBACK                 0.50  0.0000 mid_dispatch                          1    10   0    0    1.000 [1.000,1.000]        0       0     0    0    0 0.100     
NO_READBACK                 0.50  0.0333 after_barrier_before_dispatch         1    10   0    0    1.000 [1.000,1.000]        0       0    14    0    0 1.000     
NO_READBACK                 0.50  0.0333 after_intent_before_barrier           1    10   0    0    1.000 [1.000,1.000]        0       0     8    0    0 1.000     
NO_READBACK                 0.50  0.0333 after_resolution_before_barrier       1    10   0    0    0.400 [0.400,0.400]        0       0    21    0    0 0.100     
NO_READBACK                 0.50  0.0333 after_response_before_resolution      1    10   0    0    1.000 [1.000,1.000]        0       0    17    0    0 0.000     
NO_READBACK                 0.50  0.0333 before_intent_write                   1    10   0    0    0.000 [0.000,0.000]        0       0     0    1    0 0.000     
NO_READBACK                 0.50  0.0333 mid_dispatch                          1    10   0    0    1.000 [1.000,1.000]        0       0     8    0    0 0.000     

```

## Raw outputs

### Host check (second run, after `docker compose -f compose.phase2.yml up -d`)
`uv run --frozen python scripts/verify_measurement_host.py --canary-wsl-dir "$HOME/aep-phase10-canary"` → exit 1. Full JSON: `.scratch/phase58-hostcheck.txt`. Excerpt:
```
GATE FAILED: dmsetup targets does not contain flakey and dm-flakey.ko is not on disk either
  "device_mapper": {
    "error": "/dev/mapper/control: open failed: Permission denied\nFailure to communicate with kernel device-mapper driver.\nIncompatible libdevmapper 1.02.205 (2025-02-27) and kernel driver (unknown version).\nCommand failed.",
    "has_flakey": false
  },
  "gates": {
    "failures": [
      "dmsetup targets does not contain flakey and dm-flakey.ko is not on disk either"
    ],
    "passed": false
  },
  "redis_endpoint": {
    "container": "aep-phase2-redis72",
    "container_status": "running",
    "published_ports": "{\"6379/tcp\":[{\"HostIp\":\"127.0.0.1\",\"HostPort\":\"6381\"}]}",
    "publishes_expected_port": true,
    "run_id_in_container": "18e28232c47a4313477b437109dea17087858104",
    "run_id_on_port": "18e28232c47a4313477b437109dea17087858104",
    "same_server": true,
    "url": "redis://127.0.0.1:6381"
  },
  "redis_image": {
```
The first run, before compose was up, also failed: `GATE FAILED: the Redis answering redis://127.0.0.1:6381 is not the server inside this daemon's aep-phase2-redis72 … ConnectionRefusedError`.

### N1 plan
`uv run --frozen python -m experiments.run_matrix --results-root .scratch/phase58/plan-n1 --plan-only --regime n1 --max-tier 6`
```
  cells (total)        72
  cells (applicable)   72
  cells (not applic.)  0
  runs planned         1080
  estimated wall time  13.05 h (46980.0 s)
    tier 6: 1080 runs, 13.05 h   N1: NEGATIVE_ONLY_READBACK paired comparison -- arm C (NO_READBACK) and arm N (NEGATIVE_ONLY_READBACK) across stale-read and foreign-writer rates
```
Checked from `matrix-plan.json`: 1 080 runs; the first 72 all have repetition 0; each (q, ρ, crash point, repetition, seed) occurs exactly twice (C and N).

### Smoke wall time
`--regime n1 --max-tier 6 --max-runs 72`: `collected 72 run(s)`, `wall time 0.67 h`; run wall median 37.1 s, mean 33.7 s, min 3.4 s, max 51.8 s. 8 runs `agrees = false`, all arm N with q > 0. The window a1 read − a0 read over 252 executions was min 25.02 s, median 27.29 s, max 29.90 s (a sanity check of the 20 s floor only).

### No-regression comparison (`.scratch/phase58/regression-compare.txt`)
```
aep_full-after_intent_before_barrier-ledger_postings-f1b0f digest== mock_echo== final_class== summary_keys+values== new_event_types=[]
aep_full-after_intent_before_barrier-notifications-5b68574 digest== mock_echo== final_class== summary_keys+values== new_event_types=[]
aep_full-after_intent_before_barrier-payments-c509310b-r0  digest== mock_echo== final_class== summary_keys+values== new_event_types=[]
aep_full-mid_dispatch-ledger_postings-21d57516-r0          digest== mock_echo== final_class== summary_keys+values== new_event_types=[]
aep_full-mid_dispatch-notifications-ea8836a3-r0            digest== mock_echo== final_class== summary_keys+values== new_event_types=[]
aep_full-mid_dispatch-payments-71ad8739-r0                 digest== mock_echo== final_class== summary_keys+values== new_event_types=[]
ALL IDENTICAL after path normalisation
```

### Mutants (rule 13)
```
M1 oracle always SOUND:   FAILED experiments/harness/tests/test_n1_harness.py::TestN1Oracle::test_unsound_refutation_is_counted_and_not_sound   (1 failed, 7 passed)
M2 H1 ignores UNSOUND:    FAILED tests/test_analyse_n1.py::test_h1_refuted   (1 failed, 2 passed)
M3 hook always fails:     NEGATIVE_ONLY_READBACK 0.00 0.0333 after_barrier_before_dispatch  runs 1 ... SOUND 10 UNSOUND 0 fid 0 nd_r 1 hook 330
RESTORED-IDENTICAL (cmp) after each
```

### Tests
```
uv run --frozen pytest -q tests/test_analyse_n1.py experiments/harness/tests/test_n1_harness.py
70 passed, 1 warning in 19.43s
uv run --frozen pytest -q tests/test_azure_client.py experiments/harness/tests/test_n1_harness.py tests/test_analyse_n1.py   (after the escalation fix)
117 passed, 1 warning in 19.18s
uv run --frozen pytest -q -ra --strict-markers --cov=aep_core --cov-fail-under=90   (final)
FAILED tests/test_b5_collect_contract.py::test_the_five_applicable_points_arm_five_distinct_positions
FAILED tests/test_b5_collect_contract.py::test_the_session_plan_records_the_point_each_cell_will_arm
FAILED tests/test_b5_collect_contract.py::test_the_recorded_crash_point_is_the_vocabulary_frozen_cells_use
FAILED tests/test_cumulative_counter.py::test_the_probe_detects_loss_when_it_is_injected
FAILED tests/test_scripted_plan_is_frozen.py::test_the_corpus_is_not_empty
5 failed, 2893 passed, 37 skipped, 3 warnings in 77.13s
Required test coverage of 90% reached. Total coverage: 91.17%
```
The first CI run had a sixth failure, `tests/test_azure_client.py::test_only_one_place_in_the_harness_can_reach_azure`, which was this phase's (an HTTP client in `runner.py`) and is fixed. At HEAD (`git archive` copy), the b5 trio fails, and `tests/test_cumulative_counter.py` gives `1 failed, 13 passed` in 3 of 3 runs (the same as the working tree, 3 of 3).

### git status --short
```
 M experiments/harness/composition.py
 M experiments/harness/config.py
 M experiments/harness/faults.py
 M experiments/harness/recovery.py
 M experiments/harness/runner.py
 M experiments/harness/worker.py
 M experiments/run_matrix.py
?? experiments/harness/n1_oracle.py
?? experiments/harness/tests/test_n1_harness.py
?? prompts/phase-58-n1-experiment-2026-12-15.md
?? reports/phase-report-58-n1-experiment-2026-12-15.md
?? reports/phase-report-58-n1-prediction-2026-12-15.md
?? scripts/analyse_n1.py
?? tests/test_analyse_n1.py
```

## Environment
- Host A300704: WSL2, kernel 6.18.58.1-microsoft-standard-WSL2, Ubuntu 26.04.1 LTS.
- Docker Engine 29.10.2 (native, unix socket). Redis 7.2.5 by pinned digest from `compose.phase2.yml`, at 127.0.0.1:6381, db 15.
- uv 0.13.15; Python 3.13.0 (`uv run --frozen`).
- `AEP_HARNESS_SUSPEND_DISABLED` was not set for the smoke. The smoke's timings are not absolute-timing data (amendment E5), and the 10.1 h estimate carries that caveat.
- Scratch artefacts are under `.scratch/phase58/`: build log, plans, smoke roots, analysis output, suite logs, and the HEAD archive copy.
