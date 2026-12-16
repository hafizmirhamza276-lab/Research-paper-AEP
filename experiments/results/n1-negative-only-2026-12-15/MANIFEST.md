# Results manifest -- N1 NEGATIVE_ONLY_READBACK, 2026-12-15

Run counts per cell, keyed by `(regime, system, crash point, response class, read-back keying, declared capability, stale-read probability q, foreign-writer rate rho)`. The first five dimensions are as in the standard freeze (see `scripts/freeze_results.py` docstring for the reason each is in the key). The three N1 dimensions are loaded from the `n1` block in each run's `summary.json` via `scripts.analyse_n1.load_results`, the same loader the pre-registered analysis uses, so this manifest and the N1 analysis (analysis/n1-analysis.json) are produced by the same loader as the pre-registered analysis.

Produced by `scripts/freeze_results.py --n1`, which loads each run through both `experiments.analyze.load_run` and `scripts.analyse_n1.load_results`, so these counts and the N1 analysis (analysis/n1-analysis.json) are produced by the same loader as the pre-registered analysis.

## Totals

- completed runs: **1080**
- executions: **10800**
- of which crashed: **10800**
- cells: **72**
- directories with no parsing log (interrupted, not counted): **0**

## By regime

| regime | cells | runs |
|---|---|---|
| `crashed` | 72 | 1080 |

## Cells

| regime | system | crash point | response class | keying | declared capability | q | rho | runs |
|---|---|---|---|---|---|---|---|---|
| `crashed` | AEP_FULL | `after_barrier_before_dispatch` | NO_READBACK | CALLER_REFERENCE | NEGATIVE_ONLY_READBACK | 0.0 | 0.000000 | 15 |
| `crashed` | AEP_FULL | `after_barrier_before_dispatch` | NO_READBACK | CALLER_REFERENCE | NEGATIVE_ONLY_READBACK | 0.0 | 0.033333 | 15 |
| `crashed` | AEP_FULL | `after_barrier_before_dispatch` | NO_READBACK | CALLER_REFERENCE | NEGATIVE_ONLY_READBACK | 0.1 | 0.000000 | 15 |
| `crashed` | AEP_FULL | `after_barrier_before_dispatch` | NO_READBACK | CALLER_REFERENCE | NEGATIVE_ONLY_READBACK | 0.1 | 0.033333 | 15 |
| `crashed` | AEP_FULL | `after_barrier_before_dispatch` | NO_READBACK | CALLER_REFERENCE | NEGATIVE_ONLY_READBACK | 0.5 | 0.000000 | 15 |
| `crashed` | AEP_FULL | `after_barrier_before_dispatch` | NO_READBACK | CALLER_REFERENCE | NEGATIVE_ONLY_READBACK | 0.5 | 0.033333 | 15 |
| `crashed` | AEP_FULL | `after_barrier_before_dispatch` | NO_READBACK | CALLER_REFERENCE | NO_READBACK | 0.0 | 0.000000 | 15 |
| `crashed` | AEP_FULL | `after_barrier_before_dispatch` | NO_READBACK | CALLER_REFERENCE | NO_READBACK | 0.0 | 0.033333 | 15 |
| `crashed` | AEP_FULL | `after_barrier_before_dispatch` | NO_READBACK | CALLER_REFERENCE | NO_READBACK | 0.1 | 0.000000 | 15 |
| `crashed` | AEP_FULL | `after_barrier_before_dispatch` | NO_READBACK | CALLER_REFERENCE | NO_READBACK | 0.1 | 0.033333 | 15 |
| `crashed` | AEP_FULL | `after_barrier_before_dispatch` | NO_READBACK | CALLER_REFERENCE | NO_READBACK | 0.5 | 0.000000 | 15 |
| `crashed` | AEP_FULL | `after_barrier_before_dispatch` | NO_READBACK | CALLER_REFERENCE | NO_READBACK | 0.5 | 0.033333 | 15 |
| `crashed` | AEP_FULL | `after_intent_before_barrier` | NO_READBACK | CALLER_REFERENCE | NEGATIVE_ONLY_READBACK | 0.0 | 0.000000 | 15 |
| `crashed` | AEP_FULL | `after_intent_before_barrier` | NO_READBACK | CALLER_REFERENCE | NEGATIVE_ONLY_READBACK | 0.0 | 0.033333 | 15 |
| `crashed` | AEP_FULL | `after_intent_before_barrier` | NO_READBACK | CALLER_REFERENCE | NEGATIVE_ONLY_READBACK | 0.1 | 0.000000 | 15 |
| `crashed` | AEP_FULL | `after_intent_before_barrier` | NO_READBACK | CALLER_REFERENCE | NEGATIVE_ONLY_READBACK | 0.1 | 0.033333 | 15 |
| `crashed` | AEP_FULL | `after_intent_before_barrier` | NO_READBACK | CALLER_REFERENCE | NEGATIVE_ONLY_READBACK | 0.5 | 0.000000 | 15 |
| `crashed` | AEP_FULL | `after_intent_before_barrier` | NO_READBACK | CALLER_REFERENCE | NEGATIVE_ONLY_READBACK | 0.5 | 0.033333 | 15 |
| `crashed` | AEP_FULL | `after_intent_before_barrier` | NO_READBACK | CALLER_REFERENCE | NO_READBACK | 0.0 | 0.000000 | 15 |
| `crashed` | AEP_FULL | `after_intent_before_barrier` | NO_READBACK | CALLER_REFERENCE | NO_READBACK | 0.0 | 0.033333 | 15 |
| `crashed` | AEP_FULL | `after_intent_before_barrier` | NO_READBACK | CALLER_REFERENCE | NO_READBACK | 0.1 | 0.000000 | 15 |
| `crashed` | AEP_FULL | `after_intent_before_barrier` | NO_READBACK | CALLER_REFERENCE | NO_READBACK | 0.1 | 0.033333 | 15 |
| `crashed` | AEP_FULL | `after_intent_before_barrier` | NO_READBACK | CALLER_REFERENCE | NO_READBACK | 0.5 | 0.000000 | 15 |
| `crashed` | AEP_FULL | `after_intent_before_barrier` | NO_READBACK | CALLER_REFERENCE | NO_READBACK | 0.5 | 0.033333 | 15 |
| `crashed` | AEP_FULL | `after_resolution_before_barrier` | NO_READBACK | CALLER_REFERENCE | NEGATIVE_ONLY_READBACK | 0.0 | 0.000000 | 15 |
| `crashed` | AEP_FULL | `after_resolution_before_barrier` | NO_READBACK | CALLER_REFERENCE | NEGATIVE_ONLY_READBACK | 0.0 | 0.033333 | 15 |
| `crashed` | AEP_FULL | `after_resolution_before_barrier` | NO_READBACK | CALLER_REFERENCE | NEGATIVE_ONLY_READBACK | 0.1 | 0.000000 | 15 |
| `crashed` | AEP_FULL | `after_resolution_before_barrier` | NO_READBACK | CALLER_REFERENCE | NEGATIVE_ONLY_READBACK | 0.1 | 0.033333 | 15 |
| `crashed` | AEP_FULL | `after_resolution_before_barrier` | NO_READBACK | CALLER_REFERENCE | NEGATIVE_ONLY_READBACK | 0.5 | 0.000000 | 15 |
| `crashed` | AEP_FULL | `after_resolution_before_barrier` | NO_READBACK | CALLER_REFERENCE | NEGATIVE_ONLY_READBACK | 0.5 | 0.033333 | 15 |
| `crashed` | AEP_FULL | `after_resolution_before_barrier` | NO_READBACK | CALLER_REFERENCE | NO_READBACK | 0.0 | 0.000000 | 15 |
| `crashed` | AEP_FULL | `after_resolution_before_barrier` | NO_READBACK | CALLER_REFERENCE | NO_READBACK | 0.0 | 0.033333 | 15 |
| `crashed` | AEP_FULL | `after_resolution_before_barrier` | NO_READBACK | CALLER_REFERENCE | NO_READBACK | 0.1 | 0.000000 | 15 |
| `crashed` | AEP_FULL | `after_resolution_before_barrier` | NO_READBACK | CALLER_REFERENCE | NO_READBACK | 0.1 | 0.033333 | 15 |
| `crashed` | AEP_FULL | `after_resolution_before_barrier` | NO_READBACK | CALLER_REFERENCE | NO_READBACK | 0.5 | 0.000000 | 15 |
| `crashed` | AEP_FULL | `after_resolution_before_barrier` | NO_READBACK | CALLER_REFERENCE | NO_READBACK | 0.5 | 0.033333 | 15 |
| `crashed` | AEP_FULL | `after_response_before_resolution` | NO_READBACK | CALLER_REFERENCE | NEGATIVE_ONLY_READBACK | 0.0 | 0.000000 | 15 |
| `crashed` | AEP_FULL | `after_response_before_resolution` | NO_READBACK | CALLER_REFERENCE | NEGATIVE_ONLY_READBACK | 0.0 | 0.033333 | 15 |
| `crashed` | AEP_FULL | `after_response_before_resolution` | NO_READBACK | CALLER_REFERENCE | NEGATIVE_ONLY_READBACK | 0.1 | 0.000000 | 15 |
| `crashed` | AEP_FULL | `after_response_before_resolution` | NO_READBACK | CALLER_REFERENCE | NEGATIVE_ONLY_READBACK | 0.1 | 0.033333 | 15 |
| `crashed` | AEP_FULL | `after_response_before_resolution` | NO_READBACK | CALLER_REFERENCE | NEGATIVE_ONLY_READBACK | 0.5 | 0.000000 | 15 |
| `crashed` | AEP_FULL | `after_response_before_resolution` | NO_READBACK | CALLER_REFERENCE | NEGATIVE_ONLY_READBACK | 0.5 | 0.033333 | 15 |
| `crashed` | AEP_FULL | `after_response_before_resolution` | NO_READBACK | CALLER_REFERENCE | NO_READBACK | 0.0 | 0.000000 | 15 |
| `crashed` | AEP_FULL | `after_response_before_resolution` | NO_READBACK | CALLER_REFERENCE | NO_READBACK | 0.0 | 0.033333 | 15 |
| `crashed` | AEP_FULL | `after_response_before_resolution` | NO_READBACK | CALLER_REFERENCE | NO_READBACK | 0.1 | 0.000000 | 15 |
| `crashed` | AEP_FULL | `after_response_before_resolution` | NO_READBACK | CALLER_REFERENCE | NO_READBACK | 0.1 | 0.033333 | 15 |
| `crashed` | AEP_FULL | `after_response_before_resolution` | NO_READBACK | CALLER_REFERENCE | NO_READBACK | 0.5 | 0.000000 | 15 |
| `crashed` | AEP_FULL | `after_response_before_resolution` | NO_READBACK | CALLER_REFERENCE | NO_READBACK | 0.5 | 0.033333 | 15 |
| `crashed` | AEP_FULL | `before_intent_write` | NO_READBACK | CALLER_REFERENCE | NEGATIVE_ONLY_READBACK | 0.0 | 0.000000 | 15 |
| `crashed` | AEP_FULL | `before_intent_write` | NO_READBACK | CALLER_REFERENCE | NEGATIVE_ONLY_READBACK | 0.0 | 0.033333 | 15 |
| `crashed` | AEP_FULL | `before_intent_write` | NO_READBACK | CALLER_REFERENCE | NEGATIVE_ONLY_READBACK | 0.1 | 0.000000 | 15 |
| `crashed` | AEP_FULL | `before_intent_write` | NO_READBACK | CALLER_REFERENCE | NEGATIVE_ONLY_READBACK | 0.1 | 0.033333 | 15 |
| `crashed` | AEP_FULL | `before_intent_write` | NO_READBACK | CALLER_REFERENCE | NEGATIVE_ONLY_READBACK | 0.5 | 0.000000 | 15 |
| `crashed` | AEP_FULL | `before_intent_write` | NO_READBACK | CALLER_REFERENCE | NEGATIVE_ONLY_READBACK | 0.5 | 0.033333 | 15 |
| `crashed` | AEP_FULL | `before_intent_write` | NO_READBACK | CALLER_REFERENCE | NO_READBACK | 0.0 | 0.000000 | 15 |
| `crashed` | AEP_FULL | `before_intent_write` | NO_READBACK | CALLER_REFERENCE | NO_READBACK | 0.0 | 0.033333 | 15 |
| `crashed` | AEP_FULL | `before_intent_write` | NO_READBACK | CALLER_REFERENCE | NO_READBACK | 0.1 | 0.000000 | 15 |
| `crashed` | AEP_FULL | `before_intent_write` | NO_READBACK | CALLER_REFERENCE | NO_READBACK | 0.1 | 0.033333 | 15 |
| `crashed` | AEP_FULL | `before_intent_write` | NO_READBACK | CALLER_REFERENCE | NO_READBACK | 0.5 | 0.000000 | 15 |
| `crashed` | AEP_FULL | `before_intent_write` | NO_READBACK | CALLER_REFERENCE | NO_READBACK | 0.5 | 0.033333 | 15 |
| `crashed` | AEP_FULL | `mid_dispatch` | NO_READBACK | CALLER_REFERENCE | NEGATIVE_ONLY_READBACK | 0.0 | 0.000000 | 15 |
| `crashed` | AEP_FULL | `mid_dispatch` | NO_READBACK | CALLER_REFERENCE | NEGATIVE_ONLY_READBACK | 0.0 | 0.033333 | 15 |
| `crashed` | AEP_FULL | `mid_dispatch` | NO_READBACK | CALLER_REFERENCE | NEGATIVE_ONLY_READBACK | 0.1 | 0.000000 | 15 |
| `crashed` | AEP_FULL | `mid_dispatch` | NO_READBACK | CALLER_REFERENCE | NEGATIVE_ONLY_READBACK | 0.1 | 0.033333 | 15 |
| `crashed` | AEP_FULL | `mid_dispatch` | NO_READBACK | CALLER_REFERENCE | NEGATIVE_ONLY_READBACK | 0.5 | 0.000000 | 15 |
| `crashed` | AEP_FULL | `mid_dispatch` | NO_READBACK | CALLER_REFERENCE | NEGATIVE_ONLY_READBACK | 0.5 | 0.033333 | 15 |
| `crashed` | AEP_FULL | `mid_dispatch` | NO_READBACK | CALLER_REFERENCE | NO_READBACK | 0.0 | 0.000000 | 15 |
| `crashed` | AEP_FULL | `mid_dispatch` | NO_READBACK | CALLER_REFERENCE | NO_READBACK | 0.0 | 0.033333 | 15 |
| `crashed` | AEP_FULL | `mid_dispatch` | NO_READBACK | CALLER_REFERENCE | NO_READBACK | 0.1 | 0.000000 | 15 |
| `crashed` | AEP_FULL | `mid_dispatch` | NO_READBACK | CALLER_REFERENCE | NO_READBACK | 0.1 | 0.033333 | 15 |
| `crashed` | AEP_FULL | `mid_dispatch` | NO_READBACK | CALLER_REFERENCE | NO_READBACK | 0.5 | 0.000000 | 15 |
| `crashed` | AEP_FULL | `mid_dispatch` | NO_READBACK | CALLER_REFERENCE | NO_READBACK | 0.5 | 0.033333 | 15 |
