# Phase 55 report: N1.1, NEGATIVE_ONLY_READBACK design, soundness, tightness, prediction

Date: 2026-12-14. Prompt: `prompts/phase-55-n1-design-2026-12-14.md`. Design: `docs/38-negative-only-readback.md`.

## Asked
Design a fourth reconciliation class, NEGATIVE_ONLY_READBACK. Prove it sound (adversarial enumeration) and tight (indistinguishability). Compare it with the supplementary's third barrier. Derive the H2 prediction from the frozen matrix with a tested script. Plan the implementation and the experiment. Run a literature check. Write the one-page ICML outline with a GO/NO-GO recommendation. No changes to paper/, aep_core/, experiments/ or formal/, and no git writes.

## Done
- **Phase number.** `<N>` = 55. HEAD `087320f` ("Phase 55: commit issued prompt (N1.1 …)") had already reserved phase 55 for this task, and the working tree held that file as deleted. I saved this prompt verbatim at the same path. Because the committed version is an earlier variant of the prompt, `git status` shows it as **M**, not `??`. The design doc number is 38, the next free one after docs/37.
- **Step 2 (design).** docs/38 §1, §2, §5: the definition; S1–S5 plus **S0** (§3), each with its oracle-ledger signature; a sequence diagram; a crash-between-adjacent-steps table; the table row `{NOT_APPLIED, UNKNOWN, CONFLICT}`; the `classify_readback` mapping (APPLIED is a contract violation and goes to PERMANENTLY_AMBIGUOUS, mirroring `connector_contract.py:215-222`); and a protocol-side `classify_aggregate` that escalates `a1 > a0` without spending budget.
- **Step 3 (soundness).** docs/38 §3: Proposition 1 with proof, and a 22-row enumeration with a verdict per row. **Verdict: no interleaving of {worker, recovery, foreign writer, stale read, late landing, lost record} escapes S1–S5.** Two items lie outside the actor set and are recorded, not hidden:
  - row 20: `a0` and `a1` read from different aggregates, or the mutation lands outside the aggregate. S1–S5 as worded do not exclude this, so I added it as S0 (identity), a definitional premise.
  - row 21: JSON/cjson double precision above 2^53. This is an implementation hazard, so storage as a decimal string is a requirement.
  I judged S0 a missing definition rather than a hole in the argument. If the author disagrees, this is the point at which the prompt says STOP.
- **Step 4 (tightness).** Proposition 2 with an indistinguishability proof covering both ABOUT_TO_FIRE and FIRED_UNCONFIRMED records. **Correction to the prompt:** the maximal sound REFUTED region is `a1 − a0 < d`. "No rule resolves a1 > a0" holds exactly when `d` is undeclared or equals the unit (`d = 1` on integer counters). The extra assumptions X1–X4 that would resolve more are marked out of scope. Proposition 3: POSITIVE_ONLY + NEGATIVE_ONLY is **strictly weaker than AUTHORITATIVE** (counterexample given), and the simultaneous APPLIED and unchanged case is CONFLICT.
- **Step 5.** docs/38 §10, using the repo's numbers: third barrier 983.3 ms, +24.6 % of the 4 004.9 ms step median. N1 adds no barrier. Its extra provider read was not measured. The two compose.
- **Step 6.** `scripts/analyse_n1_prediction.py` plus `tests/test_n1_prediction_analysis.py` (22 tests). It covers a known synthetic case including hand-derivable cluster intervals, every refusal branch, a reconciliation against a second source, and frozen literals. Negative controls below.
- **Steps 7–10.** docs/38 §6 (about 8.25 required + about 2 deferrable days), §8 (experiment design, not collected), §9 (literature), §11 (ICML page). **Recommendation: GO-WITH-CHANGES.**

## Not done and why
- No pre-registration file. The prompt says design only, do not collect. §8 must become `reports/phase-report-<N>-prediction-<date>.md` before any data exists.
- I did not run the full suite or the CI gates (`uv` is not installed on this host; see Environment). Only the new test file was run, in a scratch virtualenv with pytest, pytest-asyncio, redis, pydantic and fakeredis[lua], which the repo conftest requires.
- The latency of the N1 aggregate read is not estimated. The frozen data has no measurement of it.

## Findings outside scope
1. **The supplementary understates the third barrier's reach** (`paper/supplementary.tex` §supp:provable: "one crash point's declared ambiguities"). A durable pre-transmission marker refutes every earlier crash point, `after_intent_before_barrier` included. This depends on my reading of the barrier's placement; not edited.
2. **docs/22 NC-7 will need an amendment** if N1 ships. Its wording ("negative inference … honoured only from AUTHORITATIVE") would otherwise contradict the new class. S5 is what keeps N1 out of NC-7's actual concern, which is eventually consistent reads.
3. **The tightness claim in the prompt is too strong** for declared `d > 1` (see Step 4). Any paper text should state it at `a1 − a0 ≥ d`.
4. **The S0 gap in the prompt's assumption list** (see Step 3).
5. **Pre-existing working-tree state:** `prompts/phase-55-n1-design-2026-12-14.md` was deleted (` D`) before I started. Overwriting it with this prompt produces ` M` against HEAD's earlier variant. The author should decide whether HEAD's version is superseded or should be kept alongside.

## Raw outputs

### Step 6, NO_READBACK (the H2 prediction)
Command: `py scripts/analyse_n1_prediction.py --cell-metrics experiments/results/matrix/analysis/per-cell-metrics.csv`
```
selection: system=AEP_FULL response_class=NO_READBACK regime=(session-3) crashed_executions=180 runs=18 resamples=10000 seed=20260806
crash_point                        quantity         k/n runs  point        run-CI95    wilson(exec)
before_intent_write                not_applied   30/30     3  1.000 [1.000,1.000]  [0.886,1.000]
before_intent_write                ambiguous      0/30     3  0.000 [0.000,0.000]  [0.000,0.114]
before_intent_write                removable      0/30     3  0.000 [0.000,0.000]  [0.000,0.114]
after_intent_before_barrier        not_applied   30/30     3  1.000 [1.000,1.000]  [0.886,1.000]
after_intent_before_barrier        ambiguous     30/30     3  1.000 [1.000,1.000]  [0.886,1.000]
after_intent_before_barrier        removable     30/30     3  1.000 [1.000,1.000]  [0.886,1.000]
after_barrier_before_dispatch      not_applied   30/30     3  1.000 [1.000,1.000]  [0.886,1.000]
after_barrier_before_dispatch      ambiguous     30/30     3  1.000 [1.000,1.000]  [0.886,1.000]
after_barrier_before_dispatch      removable     30/30     3  1.000 [1.000,1.000]  [0.886,1.000]
mid_dispatch                       not_applied    2/30     3  0.067 [0.000,0.200]  [0.018,0.213]
mid_dispatch                       ambiguous     30/30     3  1.000 [1.000,1.000]  [0.886,1.000]
mid_dispatch                       removable      2/30     3  0.067 [0.000,0.200]  [0.018,0.213]
after_response_before_resolution   not_applied    0/30     3  0.000 [0.000,0.000]  [0.000,0.114]
after_response_before_resolution   ambiguous     30/30     3  1.000 [1.000,1.000]  [0.886,1.000]
after_response_before_resolution   removable      0/30     3  0.000 [0.000,0.000]  [0.000,0.114]
after_resolution_before_barrier    not_applied    3/30     3  0.100 [0.000,0.200]  [0.035,0.256]
after_resolution_before_barrier    ambiguous     10/30     3  0.333 [0.000,0.600]  [0.192,0.512]
after_resolution_before_barrier    removable      3/30     3  0.100 [0.000,0.200]  [0.035,0.256]
recovery latency of removable executions (ms): n / min / median / max
  after_intent_before_barrier         30 / 30205 / 31406.0 / 32828
  after_barrier_before_dispatch       30 / 26293 / 29884.5 / 32413
  mid_dispatch                         2 / 32396 / 33357.5 / 34319
  after_resolution_before_barrier      3 / 27047 / 27059.0 / 37059
POOLED (stratified)                removable     65/180   18  0.361 [0.339,0.383]  [0.295,0.434]
POOLED (stratified)                ambiguous    130/180   18  0.722 [0.667,0.767]  [0.653,0.782]
reconciliation vs per-cell-metrics known_ambiguity_rate: OK {"after_barrier_before_dispatch": {"per_cell_metrics": [30, 30], "per_execution": [30, 30]}, "after_intent_before_barrier": {"per_cell_metrics": [30, 30], "per_execution": [30, 30]}, "after_resolution_before_barrier": {"per_cell_metrics": [10, 30], "per_execution": [10, 30]}, "after_response_before_resolution": {"per_cell_metrics": [30, 30], "per_execution": [30, 30]}, "before_intent_write": {"per_cell_metrics": [0, 30], "per_execution": [0, 30]}, "mid_dispatch": {"per_cell_metrics": [30, 30], "per_execution": [30, 30]}}
```

### Step 6, POSITIVE_ONLY (composition, Proposition 3)
Command: `py scripts/analyse_n1_prediction.py --response-class POSITIVE_ONLY_READBACK --cell-metrics experiments/results/matrix/analysis/per-cell-metrics.csv`
```
selection: system=AEP_FULL response_class=POSITIVE_ONLY_READBACK regime=(session-3) crashed_executions=180 runs=18 resamples=10000 seed=20260806
crash_point                        quantity         k/n runs  point        run-CI95    wilson(exec)
before_intent_write                not_applied   30/30     3  1.000 [1.000,1.000]  [0.886,1.000]
before_intent_write                ambiguous      0/30     3  0.000 [0.000,0.000]  [0.000,0.114]
before_intent_write                removable      0/30     3  0.000 [0.000,0.000]  [0.000,0.114]
after_intent_before_barrier        not_applied   30/30     3  1.000 [1.000,1.000]  [0.886,1.000]
after_intent_before_barrier        ambiguous     30/30     3  1.000 [1.000,1.000]  [0.886,1.000]
after_intent_before_barrier        removable     30/30     3  1.000 [1.000,1.000]  [0.886,1.000]
after_barrier_before_dispatch      not_applied   30/30     3  1.000 [1.000,1.000]  [0.886,1.000]
after_barrier_before_dispatch      ambiguous     30/30     3  1.000 [1.000,1.000]  [0.886,1.000]
after_barrier_before_dispatch      removable     30/30     3  1.000 [1.000,1.000]  [0.886,1.000]
mid_dispatch                       not_applied    0/30     3  0.000 [0.000,0.000]  [0.000,0.114]
mid_dispatch                       ambiguous      0/30     3  0.000 [0.000,0.000]  [0.000,0.114]
mid_dispatch                       removable      0/30     3  0.000 [0.000,0.000]  [0.000,0.114]
after_response_before_resolution   not_applied    1/30     3  0.033 [0.000,0.100]  [0.006,0.167]
after_response_before_resolution   ambiguous      1/30     3  0.033 [0.000,0.100]  [0.006,0.167]
after_response_before_resolution   removable      1/30     3  0.033 [0.000,0.100]  [0.006,0.167]
after_resolution_before_barrier    not_applied    2/30     3  0.067 [0.000,0.100]  [0.018,0.213]
after_resolution_before_barrier    ambiguous      2/30     3  0.067 [0.000,0.100]  [0.018,0.213]
after_resolution_before_barrier    removable      2/30     3  0.067 [0.000,0.100]  [0.018,0.213]
recovery latency of removable executions (ms): n / min / median / max
  after_intent_before_barrier         30 / 121000 / 122198.5 / 123955
  after_barrier_before_dispatch       30 / 121133 / 123149.0 / 126065
  after_response_before_resolution     1 / 65687611 / 65687611.0 / 65687611
  after_resolution_before_barrier      2 / 130019 / 160501.0 / 190983
POOLED (stratified)                removable     63/180   18  0.350 [0.339,0.361]  [0.284,0.422]
POOLED (stratified)                ambiguous     63/180   18  0.350 [0.339,0.361]  [0.284,0.422]
reconciliation vs per-cell-metrics known_ambiguity_rate: OK {"after_barrier_before_dispatch": {"per_cell_metrics": [30, 30], "per_execution": [30, 30]}, "after_intent_before_barrier": {"per_cell_metrics": [30, 30], "per_execution": [30, 30]}, "after_resolution_before_barrier": {"per_cell_metrics": [2, 30], "per_execution": [2, 30]}, "after_response_before_resolution": {"per_cell_metrics": [1, 30], "per_execution": [1, 30]}, "before_intent_write": {"per_cell_metrics": [0, 30], "per_execution": [0, 30]}, "mid_dispatch": {"per_cell_metrics": [0, 30], "per_execution": [0, 30]}}
```

### Tests
Command: `<scratch venv>/python -m pytest -p no:cacheprovider -q -ra tests/test_n1_prediction_analysis.py`
```
......................                                                   [100%]
22 passed in 0.36s
```

### Negative controls (rule 13: the checks can fail)
These were run from a temporary copy `tests/_tmp_neg_controls_test.py`, deleted afterwards (source kept in the scratchpad). (a) Wrong input: one oracle row in the known case flipped from applied to not applied. (b) Mutant script: `removable` redefined to ignore ambiguity, run on the frozen data.
```
>       assert (cell["successes"], cell["total"]) == (4, 10)   # the known answer -> must FAIL
E       assert (5, 10) == (4, 10)
>       assert (cell["successes"], cell["total"]) == FROZEN_REMOVABLE["before_intent_write"]  # must FAIL
E       assert (30, 30) == (0, 30)
FAILED tests/_tmp_neg_controls_test.py::test_wrong_input_one_effect_flipped
FAILED tests/_tmp_neg_controls_test.py::test_mutant_script_ignores_ambiguity
2 failed in 0.10s
```
The refusal branches (empty input, missing column, duplicate execution, a run spanning two crash points, a non-integer count, an unknown crash point, an empty selection, a missing crash point, a disagreeing second source, non-zero exit from `main`) are each a passing test that asserts the raise.

### git status --short (no git write command was run; only status, log, show and rev-parse)
```
 M prompts/phase-55-n1-design-2026-12-14.md
?? docs/38-negative-only-readback.md
?? reports/phase-report-55-n1-design-2026-12-14.md
?? scripts/analyse_n1_prediction.py
?? tests/test_n1_prediction_analysis.py
```
`prompts/` shows ` M` because the path was committed at HEAD with an earlier prompt text and deleted in the tree before this phase (finding 5).

## Environment
- Host: Windows 11 Pro 10.0.26200, Git Bash (MSYS2 MINGW64), not the measurement host. No Redis or Docker was used.
- Python 3.13.11 (`py` launcher). `uv` is **not installed** (`bash: uv: command not found`), so commands ran with `py` instead of `uv run --frozen python`.
- Test virtualenv (scratchpad, not in repo): pytest 9.2.0, pytest-asyncio, redis, pydantic, fakeredis[lua], all latest from PyPI rather than `uv.lock` pins.
- HEAD: `087320f`. Frozen inputs read only: `experiments/results/matrix/analysis/per-execution.csv`, `per-cell-metrics.csv`.
- Literature queries: web search, 2026-12-14 (listed in docs/38 §9).
