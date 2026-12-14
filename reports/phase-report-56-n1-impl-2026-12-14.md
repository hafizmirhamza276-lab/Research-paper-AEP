# Phase 56 report: N1.2, implement NEGATIVE_ONLY_READBACK (protocol + mock endpoint)

Date: 2026-12-14. Prompt: `prompts/phase-56-n1-impl-2026-12-14.md`. Design of record: `docs/38-negative-only-readback.md` (phase 55). Branch `phase-56-n1-impl`, HEAD `c38da2f`. Nothing is committed or staged.

## Asked
Implement the N1.1 design, opt-in, with failing tests first:
- the enum member and its table row;
- `classify_readback`;
- the intent-record fields, with a version bump and a migration test;
- the Lua write path;
- the runner's `a0` read;
- the recovery decision.

Also: a mock aggregate endpoint with five seeded knobs, each shown to change the answer; the new crash boundary; the four gates; a fixed-seed before/after smoke on the three existing classes; and a docs/22 update. Existing classes must stay byte-identical. No edits to `paper/` or `formal/`, and no git writes.

## Done

**Step 1.** `<N>` = 56: phase 55 was the last in `prompts/` and `reports/`. The prompt is saved verbatim at `prompts/phase-56-n1-impl-2026-12-14.md`, uncommitted.

**Bounds decision (author, before code).** The envelope schema bump lives in `aep_core/core/storage.py`, which is outside the listed bounds. I asked, and the author chose an intent-level version. That is deviation 1 below. `storage.py` is untouched.

**Step 2, failing tests first.** `tests/test_negative_only_readback.py` was written before the code: 79 tests, plus 7 added after the coverage run showed four new branches no test reached, for 86 in all. Red runs, raw, are below:
1. a collection error on the missing names;
2. after blocks a–d were built, 21 failures for blocks e–f and the crash boundary;
3. 15 failures for the mock.

What was built:
- **a, b.** `connector_contract.py`:
  - `NEGATIVE_ONLY_READBACK` and its row `{NOT_APPLIED, UNKNOWN, CONFLICT}`.
  - In `classify_readback`, APPLIED from this class is the named violation `negative-only-positive-evidence-contract-violation` → PERMANENTLY_AMBIGUOUS, mirroring the POSITIVE_ONLY branch. NOT_APPLIED → REFUTED, UNKNOWN → RETRY, CONFLICT → PERMANENTLY_AMBIGUOUS.
  - New: `exact_decimal` (accepts `str` only, no float path) and `classify_aggregate`, the decision rule. Key mismatch → ambiguous. `a1 < a0` → CONFLICT → ambiguous. `a1 − a0 < d` → REFUTED. Otherwise → ambiguous, with no budget spent. An unusable read → UNKNOWN.
  - New: `AGGREGATE_READBACK_CAPABILITIES`, so the mock asks the contract instead of spelling a member name. The mock's literal-vocabulary guard caught the first draft doing exactly that.
- **c.** `intents.py`:
  - `AggregateBaseline {baseline_schema_version: "aep.aggregate-baseline/1", aggregate_key, a0, d}`, strict and frozen. `a0` and `d` are exact decimal strings of at most 64 digits.
  - `IntentRecord.aggregate_baseline`, which defaults to `None` and is *omitted from serialization* when absent (`exclude_if`).
  - Migration test: a previous-version record parses with no baseline, and re-serializes with no new key.
- **d.** The intent CAS Lua:
  - `valid_aggregate_baseline` validates any present baseline: exact key set, version, key length, and digit patterns by `string.match`. There is **no `tonumber`**.
  - With `ARGV[13] == '1'`, a NEGATIVE_ONLY runner's intent without a baseline is refused (`-14` → `AggregateBaselineError`). The ledger stays empty.
  - `aggregate_baseline` joined the immutable-field list.
  - Tests:
    - a cjson probe showing `9007199254740992 == 9007199254740993` is `true` as doubles;
    - the CAS refusing an edit of `a0` from 2^53 to 2^53 + 1;
    - Lua refusing a numeric `a0` that bypassed Python validation.
- **e.** `intent_workflow.py`:
  - For a declared NEGATIVE_ONLY connector only, `a0` is read under the lease, after the request is prepared, before the intent CAS and the barrier.
  - Any of the following raises `WriteAheadWorkflowError("aggregate-baseline-…")` before any intent exists, and there is no mutate:
    - the read raises;
    - the key is missing or empty, or cannot be persisted safely;
    - the value is not a string or not an exact decimal;
    - `aggregate_increment` is not an integer, or is `< 1`;
    - the connector has no `read_aggregate`.
  - An undeclared capability takes exactly the old path.
- **f.** `intent_recovery.py`, NEGATIVE_ONLY branch:
  - No baseline → PERMANENTLY_AMBIGUOUS with no query (`negative-only-baseline-missing`).
  - `a1` is read only once Redis `TIME ≥ reconcile_after`. This is re-checked on a fresh clock even though eligibility already implies it; the test monkeypatches eligibility to show the second check holds alone.
  - Decision by `classify_aggregate` with Python `int` arithmetic; `read_back` is never called.
  - The existing read-back code moved verbatim into `_readback_decision`.

**Step 3, mock endpoint** (`experiments/mock_api/`):
- The route `GET /v1/endpoints/{e}/aggregate?target=` returns `{aggregate_key, value: "<decimal>", aggregate_scope}`.
- Knobs: `aggregate_scope` (`per_resource` | `global`), `aggregate_increment` (`d`), `aggregate_stale_read_probability` (returns the value from before the most recent increment), `aggregate_foreign_writer_rate` (ρ), and `aggregate_non_monotone_probability` (negative control).
  - ρ is a seeded Poisson process. The harness advances it with `POST …/aggregate/foreign-writes {target, seconds}`; it never touches the oracle ledger.
  - The aggregate's knobs draw from generators of their own. A test shows reads leave the mutation fault stream unchanged.
- A NEGATIVE_ONLY endpoint answers its per-request readback route with 409, because answering NOT_APPLIED there would be a lie.
- The echo carries an `aggregate` block only when one is in force, so every existing config digest is unchanged.
- The client gained `read_aggregate` and `aggregate_increment`.
- `config.example.yaml` gained a fourth endpoint, `ledger_balances`, because an existing test requires the example to cover every class.
- One test per knob shows it changes the answer (`test_aggregate.py`, 23 tests).

**Step 4, crash boundary.**
- `CrashPoint.AFTER_AGGREGATE_READ_BEFORE_INTENT_CAS`, between the lease checkpoint and `DURING_INTENT_CAS`. The anti-drift gate parses it out of `aep_core` and passes.
- New opt-in mapping `N1_CRASH_POINTS = {"after_aggregate_read_before_intent": …}`, kept apart from `ROADMAP_CRASH_POINTS`, which stays exactly six.
- Baselines raise `CrashPointNotApplicable` ("reads no aggregate").
- The runner test shows a crash there leaves one read, no mutate and no intent.
- No existing assertion was weakened. `test_per_endpoint_response_classes_are_independent` gained a fourth endpoint so its `== set(ReconciliationCapability)` assertion still holds.

**Every new check shown failing.** A mutation harness broke 28 checks in place, ran the tests aimed at each, and restored each file. File hashes were verified identical before and after. **28/28 killed.** M25–M28 cover the four branches the first coverage run found unreached:
- `classify_aggregate` refusing a corrupt recorded baseline;
- the runner refusing a connector with no `read_aggregate`;
- the runner refusing a key that fails the persisted-value rule;
- recovery letting a `BaseException` from the `a1` read propagate instead of turning it into UNKNOWN.

Raw output is below.

**Step 5, gates.** See Raw outputs:
- pytest + coverage: 91.55%. No new failures that are mine.
- `validate_citations`: OK, 403 citations.
- `check_tla_transitions`: OK.
- `make reproduce-figures`: **BLOCKED**, because `make` is not installed and WSL is not installed. Its steps were run by hand: all data tables are identical, the state-machine check is OK, and **`numbers.tex` differs in the two code-size macros only**. See Findings 1.

**Step 6, no-regression smoke.** The three existing classes are **byte-identical** before and after: two crash points each, a fixed seed, and the real harness with worker kills. In addition, all 249 collected provider configs keep their digests. See Raw outputs.

**Step 7, docs/22.**
- §1.5 (b) gained a fourth row, and a new §1.5 (e) has a step/where/rule table plus S0–S5.
- §3.2 A gained ordering step 3a.
- §3.2 D gained eight rows for the new class.
- New residuals: R2-9 (stale or non-monotone aggregate refutes silently), R2-10 (self-asserted `d`), R2-11 (older readers).
- NC-7 is amended and two evidence-index rows were added.
- Every `file:line` citation into the four changed modules was re-anchored:
  - `intents.py` and `intent_workflow.py` by an exact difflib line map from HEAD (159 citations, none flagged);
  - `intent_recovery.py` and `connector_contract.py` by hand, by meaning (60 citations). Many of these were already wrong at HEAD; see Findings 2.

## Deviations from docs/38
Also recorded in docs/38 §12.
1. **The version is on the baseline, not the envelope.** This was the author's choice, because `storage.py` was out of bounds. `CURRENT_SCHEMA_VERSION` stays `1.0.0`; the baseline carries `baseline_schema_version`. Consequence: a reader that predates this phase rejects a record with a baseline (`extra="forbid"`). This is declared as R2-11. Records of the three existing classes are byte-identical to before.
2. **A failed `a0` read refuses dispatch.** docs/38 §5.1 recommended "record UNAVAILABLE and dispatch". The prompt requires no dispatch.
3. **The baseline's shape** is `{baseline_schema_version, aggregate_key, a0, d}`, not `{aggregate_id, value, read_at, status}`. Recording `d` freezes the rule per intent. There is no `status`, because an unavailable baseline is never written.
4. **Null baseline at recovery → ambiguous with no query**, following docs/38's text and §6. Its §5.1 diagram says "UNKNOWN → RETRY", which contradicts them.
5. **Mock.**
   - A stale read lags one increment (`k = 1`).
   - Foreign writes are harness-advanced, not a background process.
   - Foreign writes live outside the oracle ledger instead of being rows marked `foreign=1`.
   - A non-monotone knob was added.

## Not done and why
- **The experiment cannot run yet.** The harness adapter, the `REFUTED_BY_AGGREGATE` outcome class and its oracle check (`experiments/harness/` beyond crash points) are out of bounds by the prompt. This is docs/38 §6's "required" harness row, about 1 day.
- **`formal/`** (TLA+ aggregate, `NoUnsoundRefutation`) is the next phase, per the prompt.
- **`make reproduce-figures` did not run** (BLOCKED, see above). Neither did CI's Linux-only parts. The full suite ran on Windows, where 12 tests fail for host reasons: 11 failed identically at baseline, and the twelfth is a flaky race in an untouched file (Findings 3).
- **Zero skipped tests is not met on this host.** The same 3 skips exist at baseline: archived collections are outside the repo, and two parameter sets are empty. None is in a file this phase touched.
- The evidence scripts (`mutants.py`, `smoke_compare.py`, `digest_cross.py`, `digest_frozen.py`, `remap_citations.py`) are in the session scratchpad, not in `scripts/`, which is outside this phase's bounds. Their outputs are pasted below. If the author wants the mutation harness or the smoke projector kept as a gate, that belongs to a phase whose bounds include `scripts/`.

## Findings outside scope
1. **`reproduce-figures` will fail in CI after any change to `aep_core/` or `experiments/`.** `paper/generated/numbers.tex` embeds `\CoreLoc` and `\HarnessLoc`, the Python line counts of those trees. HEAD's own tree gives exactly the committed 6 862 and 30 445; this phase makes them 7 241 and 31 217. Fixing it means regenerating `numbers.tex`, which is a `paper/` change and therefore the author's. Any later code phase will hit the same gate.
2. **docs/22's `intent_recovery.py` citations were already semantically stale at HEAD**, by up to about 35 lines. For example, "budget exhausted :478-487" pointed into the `ReconciliationContext` builder, and "declared_capability :404" pointed at the eligibility check. `validate_citations` checks range only (its docstring says so), so it could not see this. Because docs/22 was in scope and the module was changed, I re-anchored all of them by meaning. Other files' citations were accurate at HEAD and were mapped exactly.
3. **`tests/test_cumulative_counter.py::…[2]` is flaky on Windows**: 1 pass in 5 reruns (raw below). Its `[4]` and `[8]` variants already failed at baseline, and neither the test nor `experiments/harness/planner.py` is in this diff. It counted 119 of 120 increments, which is the same lost-increment race.
4. **CI syncs `--extra analysis --extra b5` as well** (`.github/workflows/ci.yml`). The prompt's sync line omits them. I used the prompt's line.
5. A Pydantic serializer warning in `test_lua_refuses_a_numeric_a0_even_if_python_validation_is_bypassed` is expected: the test builds a malformed baseline with `model_construct` on purpose.

## Raw outputs

### Red runs: failing tests before the code (step 2)
1. Before any code (`red_1_collection.txt`):
```
E   ImportError: cannot import name 'classify_aggregate' from 'aep_core.core.connector_contract' (C:\Users\hamza.khan\Research\Research-paper-AEP\aep_core\core\connector_contract.py)
ERROR tests/test_negative_only_readback.py
!!!!!!!!!!!!!!!!!!! Interrupted: 1 error during collection !!!!!!!!!!!!!!!!!!!!
1 error in 0.14s
```
2. After blocks a–d, before e–f and the crash point (`red_2_runner_recovery.txt`):
```
FAILED tests/test_negative_only_readback.py::test_runner_reads_a0_under_the_lease_before_the_intent_exists
FAILED tests/test_negative_only_readback.py::test_runner_does_not_dispatch_without_a_usable_baseline[read-raises]
FAILED tests/test_negative_only_readback.py::test_runner_does_not_dispatch_without_a_usable_baseline[key-none]
FAILED tests/test_negative_only_readback.py::test_runner_does_not_dispatch_without_a_usable_baseline[key-empty]
FAILED tests/test_negative_only_readback.py::test_runner_does_not_dispatch_without_a_usable_baseline[value-int]
FAILED tests/test_negative_only_readback.py::test_runner_does_not_dispatch_without_a_usable_baseline[value-not-exact]
FAILED tests/test_negative_only_readback.py::test_runner_does_not_dispatch_without_a_usable_baseline[no-observation]
FAILED tests/test_negative_only_readback.py::test_runner_does_not_dispatch_without_a_declared_increment[0]
FAILED tests/test_negative_only_readback.py::test_runner_does_not_dispatch_without_a_declared_increment[-1]
FAILED tests/test_negative_only_readback.py::test_runner_does_not_dispatch_without_a_declared_increment[1]
FAILED tests/test_negative_only_readback.py::test_runner_does_not_dispatch_without_a_declared_increment[None]
FAILED tests/test_negative_only_readback.py::test_runner_does_not_dispatch_without_a_declared_increment[True]
FAILED tests/test_negative_only_readback.py::test_a_crash_between_the_a0_read_and_the_intent_cas_leaves_no_effect
FAILED tests/test_negative_only_readback.py::test_recovery_refutes_an_unchanged_aggregate
FAILED tests/test_negative_only_readback.py::test_recovery_escalates_an_advanced_aggregate_without_spending_budget
FAILED tests/test_negative_only_readback.py::test_recovery_2_53_successor_is_not_refuted
FAILED tests/test_negative_only_readback.py::test_recovery_records_a_non_monotone_aggregate_and_escalates
FAILED tests/test_negative_only_readback.py::test_recovery_key_mismatch_is_ambiguous_never_refuted
FAILED tests/test_negative_only_readback.py::test_recovery_retries_a_failed_read_within_budget
FAILED tests/test_negative_only_readback.py::test_recovery_without_a_recorded_baseline_never_reads_and_escalates
FAILED tests/test_negative_only_readback.py::test_recovery_never_reads_a1_before_reconcile_after
21 failed, 58 passed, 1 warning in 1.05s
```
3. Mock, before the endpoint (`red_3_mock.txt`):
```
FAILED experiments/mock_api/tests/test_aggregate.py::test_knobs_parse_and_are_echoed
FAILED experiments/mock_api/tests/test_aggregate.py::test_a_negative_only_endpoint_without_knobs_gets_the_neutral_profile
FAILED experiments/mock_api/tests/test_aggregate.py::test_the_aggregate_starts_at_zero_and_counts_applications
FAILED experiments/mock_api/tests/test_aggregate.py::test_a_negative_only_endpoint_refuses_a_per_request_readback
FAILED experiments/mock_api/tests/test_aggregate.py::test_an_endpoint_without_an_aggregate_has_no_aggregate_route
FAILED experiments/mock_api/tests/test_aggregate.py::test_the_route_requires_a_target
FAILED experiments/mock_api/tests/test_aggregate.py::test_scope_changes_the_answer
FAILED experiments/mock_api/tests/test_aggregate.py::test_increment_changes_the_answer
FAILED experiments/mock_api/tests/test_aggregate.py::test_stale_reads_return_the_previous_value
FAILED experiments/mock_api/tests/test_aggregate.py::test_the_foreign_writer_advances_the_aggregate_at_its_seeded_rate
FAILED experiments/mock_api/tests/test_aggregate.py::test_a_zero_rate_foreign_writer_writes_nothing
FAILED experiments/mock_api/tests/test_aggregate.py::test_foreign_writes_never_enter_the_oracle_ledger
FAILED experiments/mock_api/tests/test_aggregate.py::test_the_non_monotone_fault_lowers_the_answer
FAILED experiments/mock_api/tests/test_aggregate.py::test_reads_do_not_shift_the_mutation_fault_stream
FAILED experiments/mock_api/tests/test_aggregate.py::test_the_client_reads_the_aggregate_as_an_exact_string
15 failed, 8 passed, 1 warning in 1.14s
```

### Every new check broken on purpose (mutation harness, final run)
Command: `uv run --frozen python <scratchpad>/mutants.py`. Each mutant edits one file in place, runs `pytest -x` on the tests aimed at that check, and restores the file. A `sha256sum` of every touched source file before and after the whole run matched (`RESTORED-IDENTICAL`). M24's label in the first run was "the new boundary joins the roadmap six"; it was renamed to say what it actually does, which is to stop the opt-in name resolving.
```
M01 contract row permits APPLIED: KILLED rc=1 | 1 failed in 0.17s
M02 compare as floats: KILLED rc=1 | 1 failed in 0.17s
M03 key identity not checked (S0): KILLED rc=1 | 1 failed in 0.15s
M04 regression not detected (S1): KILLED rc=1 | 1 failed in 0.16s
M05 refute rule uses <= d: KILLED rc=1 | 1 failed in 0.17s
M06 Lua accepts any baseline shape: KILLED rc=1 | 1 failed, 1 warning in 0.18s
M07 Lua does not require the baseline: KILLED rc=1 | 1 failed in 0.18s
M08 baseline not immutable: KILLED rc=1 | 1 failed in 0.21s
M09 runner dispatches when the a0 read fails: KILLED rc=1 | 1 failed in 0.20s
M10 runner reads a0 after the intent CAS: KILLED rc=1 | 1 failed in 0.20s
M11 runner accepts an undeclared increment: KILLED rc=1 | 1 failed in 0.18s
M12 recovery reads a1 before reconcile_after (S4): KILLED rc=1 | 1 failed in 0.20s
M13 recovery refutes without a recorded baseline: KILLED rc=1 | 1 failed in 0.20s
M14 recovery falls back to per-request read-back: KILLED rc=1 | 1 failed in 0.19s
M15 mock scope ignored: KILLED rc=1 | 1 failed, 1 warning in 0.52s
M16 mock increment ignored: KILLED rc=1 | 1 failed, 1 warning in 0.50s
M17 mock stale reads ignored: KILLED rc=1 | 1 failed, 1 warning in 0.47s
M18 mock foreign writer ignored: KILLED rc=1 | 1 failed, 1 warning in 0.52s
M19 mock non-monotone fault ignored: KILLED rc=1 | 1 failed, 1 warning in 0.48s
M20 mock aggregate shares the fault generator: KILLED rc=1 | 1 failed, 1 warning in 0.56s
M21 mock answers per-request readback on a negative-only endpoint: KILLED rc=1 | 1 failed, 1 warning in 0.44s
M22 mock echoes the aggregate on every endpoint: KILLED rc=1 | 1 failed, 1 warning in 0.37s
M23 baselines silently map the new boundary: KILLED rc=1 | 1 failed, 22 passed in 0.15s
M25 an inexact recorded baseline is decided on: KILLED rc=1 | 1 failed in 0.16s
M26 runner does not check that an aggregate can be read: KILLED rc=1 | 1 failed in 0.22s
M27 runner lets an unpersistable key escape as a validation error: KILLED rc=1 | 1 failed, 6 passed in 0.29s
M28 recovery turns process death during the a1 read into UNKNOWN: KILLED rc=1 | 1 failed in 0.17s
M24 the opt-in crash-point name stops resolving: KILLED rc=1 | 1 failed, 24 passed in 0.12s

28/28 mutants killed; survivors: none
RESTORED-IDENTICAL
```

### Gate: pytest + coverage (final tree)
Command: `uv run --frozen pytest -q -ra --strict-markers --cov=aep_core --cov-fail-under=90` (with `REDIS_URL`, `AEP_PHASE2_REDIS_INTEGRATION=1` and `AEP_PHASE2_REDIS_CONTAINER` as in CI).
```
Name                                  Stmts   Miss  Cover   Missing
aep_core\core\connector_contract.py     107      1    99%   168
aep_core\core\intent_recovery.py        263     29    89%   115, 137, 145, 157, 190-192, 218, 231, 254, 287, 289, 319-321, 324-325, 334-339, 377, 388, 398, 403, 406, 411, 523, 605
aep_core\core\intent_workflow.py        291     23    92%   263, 267, 271, 305-306, 326-332, 406, 412, 429, 455, 594-611, 625, 638, 692-693
aep_core\core\intents.py                411     47    89%   175, 178-179, 305, 311, 317, 320-321, 329-330, 332, 341, 348, 351-352, 372, 375, 378, 389, 391, 406, 411, 414, 418, 774, 782, 788, 805, 836, 877, 1013, 1117-1120, 1128, 1132, 1138, 1173, 1205, 1219, 1241-1242, 1251, 1279, 1308-1309
TOTAL                                  2640    223    92%
Required test coverage of 90% reached. Total coverage: 91.55%
SKIPPED [1] tests\test_planner_cost_criterion.py:154: archived collections live outside the repository
SKIPPED [1] tests\test_scripted_plan_is_frozen.py:110: got empty parameter set for (run)
SKIPPED [1] tests\test_scripted_plan_is_frozen.py:141: got empty parameter set for (run)
FAILED tests/test_american_spelling.py::test_no_build_carries_a_british_spelling[main.pdf]
FAILED tests/test_american_spelling.py::test_no_build_carries_a_british_spelling[main-anon.pdf]
FAILED tests/test_american_spelling.py::test_no_build_carries_a_british_spelling[supplementary.pdf]
FAILED tests/test_american_spelling.py::test_no_build_carries_a_british_spelling[supplementary-anon.pdf]
FAILED tests/test_cumulative_counter.py::test_no_increment_is_lost_under_concurrent_writers[2]
FAILED tests/test_cumulative_counter.py::test_no_increment_is_lost_under_concurrent_writers[4]
FAILED tests/test_cumulative_counter.py::test_no_increment_is_lost_under_concurrent_writers[8]
FAILED tests/test_cumulative_counter.py::test_sigkill_mid_flight_loses_nothing_and_double_counts_nothing
FAILED tests/test_cumulative_counter.py::test_sigkill_with_concurrent_writers_loses_nothing
FAILED tests/test_cumulative_counter.py::test_the_collection_cap_fires_at_its_boundary_under_load
FAILED tests/test_scripted_plan_is_frozen.py::test_the_corpus_is_not_empty - ...
FAILED experiments/harness/tests/test_kill_latency_provenance.py::test_the_default_cache_path_is_inside_the_repository
12 failed, 2850 passed, 3 skipped, 8 warnings in 193.34s (0:03:13)
exit=1
```
Baseline, the same command on HEAD's code before this phase:
```
TOTAL                                  2528    223    91%
Required test coverage of 90% reached. Total coverage: 91.18%
SKIPPED [1] tests\test_planner_cost_criterion.py:154: archived collections live outside the repository
SKIPPED [1] tests\test_scripted_plan_is_frozen.py:110: got empty parameter set for (run)
SKIPPED [1] tests\test_scripted_plan_is_frozen.py:141: got empty parameter set for (run)
FAILED tests/test_american_spelling.py::test_no_build_carries_a_british_spelling[main.pdf]
FAILED tests/test_american_spelling.py::test_no_build_carries_a_british_spelling[main-anon.pdf]
FAILED tests/test_american_spelling.py::test_no_build_carries_a_british_spelling[supplementary.pdf]
FAILED tests/test_american_spelling.py::test_no_build_carries_a_british_spelling[supplementary-anon.pdf]
FAILED tests/test_cumulative_counter.py::test_no_increment_is_lost_under_concurrent_writers[4]
FAILED tests/test_cumulative_counter.py::test_no_increment_is_lost_under_concurrent_writers[8]
FAILED tests/test_cumulative_counter.py::test_sigkill_mid_flight_loses_nothing_and_double_counts_nothing
FAILED tests/test_cumulative_counter.py::test_sigkill_with_concurrent_writers_loses_nothing
FAILED tests/test_cumulative_counter.py::test_the_collection_cap_fires_at_its_boundary_under_load
FAILED tests/test_scripted_plan_is_frozen.py::test_the_corpus_is_not_empty - ...
FAILED experiments/harness/tests/test_kill_latency_provenance.py::test_the_default_cache_path_is_inside_the_repository
11 failed, 2727 passed, 3 skipped, 6 warnings in 229.17s (0:03:49)
```
The failure sets differ by exactly one test, `test_cumulative_counter.py::test_no_increment_is_lost_under_concurrent_writers[2]`. It reran five times in isolation (Finding 3):
```
1 passed in 1.82s
1 failed in 1.51s
1 failed in 4.23s
1 failed in 1.81s
1 failed in 1.84s
```
All 12 failures are Windows host conditions in files this phase does not touch: the PDFs are not built; `signal.SIGKILL` is absent, plus the counter race; the archived corpus is outside the repo; and a cache path. So are the 3 skips. **The coverage gate passes: 91.55% ≥ 90%.** The zero-failure and zero-skip criteria cannot be met on this host, before or after this phase.

### Gates: validate_citations and check_tla_transitions (final tree)
```
$ uv run --frozen python scripts/validate_citations.py
docs/22-formal-model.md: 403 citations (254 explicit, 149 continuation)
OK: 403 citations, 0 invalid
exit=0
$ uv run --frozen python scripts/check_tla_transitions.py --all
OK: AEP.tla matches aep_core.core.intents -- 10 transitions, 6 statuses, 19 protocol definitions free of the oracle
exit=0
```

### Gate: make reproduce-figures (BLOCKED), then its steps by hand
```
=== make reproduce-figures (attempt) ===
/usr/bin/bash: line 1: make: command not found
=== substitute: recipe steps run by hand from Git Bash ===
wrote C:\Users\hamza.khan\AppData\Local\Temp\claude\s\095708632852\scratchpad\figroot\generated\table-deployment-choice.tex
wrote C:\Users\hamza.khan\AppData\Local\Temp\claude\s\095708632852\scratchpad\figroot\generated\table-latency.tex
wrote C:\Users\hamza.khan\AppData\Local\Temp\claude\s\095708632852\scratchpad\figroot\generated\table-outcomes.tex
paper_tables exit=0
  DIFFERS   numbers.tex
  IDENTICAL table-ablation.tex
  IDENTICAL table-ambiguity-by-crashpoint.tex
  IDENTICAL table-deployment-choice.tex
  IDENTICAL table-latency.tex
  IDENTICAL table-outcomes.tex
tables differing or missing: 1
OK: paper\figures\state-machine.tex matches aep_core.core.intents
state-machine check exit=0
```
The single difference:
```
--- paper/generated/numbers.tex (committed)
+++ regenerated
@@ -664,11 +664,11 @@
 % lines of Python under aep_core/, excluding __pycache__
 % 14 files; regenerated on every run of this script
-\newcommand{\CoreLoc}{6\,862}
+\newcommand{\CoreLoc}{7\,241}
 % lines of Python under experiments/, excluding __pycache__
-% 108 files; regenerated on every run of this script
-\newcommand{\HarnessLoc}{30\,445}
+% 109 files; regenerated on every run of this script
+\newcommand{\HarnessLoc}{31\,217}

HEAD tree line counts (scratch check): aep_core (14 files, 6862 lines); experiments (108 files, 30445 lines)
```

### Step 6: no-regression smoke, three existing classes, fixed seed
Driver: `<scratchpad>/smoke_compare.py`. Per class (payments = AUTHORITATIVE, notifications = POSITIVE_ONLY, ledger_postings = NO_READBACK), two crash points were run: `after_intent_before_barrier` and `after_barrier_before_dispatch`. Each run had seed 20260805, 2 workers × 3 executions and crash probability 1, through the real harness (`experiments.harness.orchestrate.run_once`: its own provider process, Redis, recovery subprocess, and worker kills via TerminateProcess). Each run was projected onto the fields that do not depend on wall-clock time:
- the provider configuration echo, with its digest;
- the workload;
- every `final_classification` minus its uuid4 `intent_id`;
- the reconciliation report;
- the oracle's per-target effect counts.

"Before" is `git archive HEAD aep_core experiments ':(exclude)experiments/results'`, run from its own directory. The script asserts the code under test is that tree's, and its subprocesses (provider, recovery, workers) import from it; a check printed `before_tree/...connector_contract.py`, with `NEGATIVE_ONLY` absent.

First attempt, with different output directories: the only changed lines were 12 `config_digest` pairs and 6 `source_path` pairs. Both embed the run's own output path. There were 0 other changed lines out of 164 diff lines (`smoke_diff.txt`). Two independent checks showed the digest function itself is unchanged:
- The 12 rendered configs give identical digests under the HEAD loader and the working-tree loader (`digest_cross.py`).
- All **249** collected provider configs under `reports/raw/**/mock-api.yaml` load under both loaders with identical digests. For the **248** that recorded a digest at collection time, the working-tree loader reproduces it exactly (`digest_frozen.py`: `configs=249 loaded=249 load_errors=0 with_recorded_digest=248 working_tree_digest_equals_recorded=248`).

Final comparison, both trees run at the same output path, one after the other:
```
code under test: C:\Users\hamza.khan\AppData\Local\Temp\claude\s\095708632852\scratchpad\before_tree | has NEGATIVE_ONLY: False
n1-smoke-payments-after_intent_before_barrier settled= True
n1-smoke-payments-after_barrier_before_dispatch settled= True
n1-smoke-notifications-after_intent_before_barrier settled= False
n1-smoke-notifications-after_barrier_before_dispatch settled= False
n1-smoke-ledger_postings-after_intent_before_barrier settled= True
n1-smoke-ledger_postings-after_barrier_before_dispatch settled= True
exit=0
code under test: C:\Users\hamza.khan\Research\Research-paper-AEP | has NEGATIVE_ONLY: True
n1-smoke-payments-after_intent_before_barrier settled= True
n1-smoke-payments-after_barrier_before_dispatch settled= True
n1-smoke-notifications-after_intent_before_barrier settled= False
n1-smoke-notifications-after_barrier_before_dispatch settled= False
n1-smoke-ledger_postings-after_intent_before_barrier settled= True
n1-smoke-ledger_postings-after_barrier_before_dispatch settled= True
exit=0
$ diff -u smoke_same_before/projection.json smoke_same_after/projection.json
diff exit=0
a69551a8214ba4271dd421a080504dbb90e2cdcf8804bf2a4acf84fa76b45610 *smoke_same_before/projection.json
a69551a8214ba4271dd421a080504dbb90e2cdcf8804bf2a4acf84fa76b45610 *smoke_same_after/projection.json
```
**Byte-identical: empty diff, and the same sha256 for both projections.** Outcomes per class were identical before and after:

| Class | Outcome (6 of 6 executions) | Oracle effects | Reconciliation disagreements |
|---|---|---|---|
| AUTHORITATIVE | `FAILED_CONFIRMED` | 0 | 0 |
| POSITIVE_ONLY | `FIRED_UNCONFIRMED`, still in the read-back budget at settle time | 0 | 0 |
| NO_READBACK | `PERMANENTLY_AMBIGUOUS` | 0 | 0 |

### docs/22 citation re-anchoring
`intents.py` and `intent_workflow.py`: 159 citations mapped by an exact difflib alignment of HEAD to the working tree, 0 flagged. `intent_recovery.py` and `connector_contract.py`: 60 citations re-anchored by hand to the code they describe. The script asserted that every citation into those two files was handled.

### git status --short (final)
```
 M aep_core/core/connector_contract.py
 M aep_core/core/intent_recovery.py
 M aep_core/core/intent_workflow.py
 M aep_core/core/intents.py
 M docs/22-formal-model.md
 M docs/38-negative-only-readback.md
 M experiments/baselines/crash_points.py
 M experiments/harness/crash_points.py
 M experiments/harness/tests/test_crash_points.py
 M experiments/mock_api/client.py
 M experiments/mock_api/config.example.yaml
 M experiments/mock_api/config.py
 M experiments/mock_api/service.py
 M experiments/mock_api/tests/test_config.py
 M tests/test_crash_point_mapping.py
?? experiments/mock_api/tests/test_aggregate.py
?? prompts/phase-56-n1-impl-2026-12-14.md
?? reports/phase-report-56-n1-impl-2026-12-14.md
?? tests/test_negative_only_readback.py
```
Every entry is in bounds:
- `aep_core/core/{connector_contract,intents,intent_workflow,intent_recovery}.py`;
- `experiments/mock_api/**`;
- the two crash-point mapping files;
- `tests/**`, and the mock and harness tests;
- `docs/22`;
- `docs/38`, deviation record only;
- this report and the prompt.

`paper/`, `formal/`, `experiments/results/`, `reports/raw/` and `storage.py` are untouched.

## Environment
- **Host:** Windows 11 Pro 10.0.26200; Git Bash for every command. **WSL is not installed** ("The Windows Subsystem for Linux is not installed"), and `make` is not installed. The obvious fix was tried once by calling `make` and `mingw32-make`; both are absent.
- **uv:** absent on the host at the start. Fixed once with `pip install uv` into a scratch virtualenv: `uv 0.13.15`. The environment was then set up as the prompt says: `uv sync --frozen --extra dev --extra cov --extra experiments`. Python 3.13.0 is in `.venv`.
- **Redis:** `docker compose -f compose.phase2.yml up -d --wait` (Docker 29.10.1) started `aep-phase2-redis72` (Redis 7.2.5) and toxiproxy, both healthy. The suite ran with `REDIS_URL=redis://127.0.0.1:6381/15`, `AEP_PHASE2_REDIS_INTEGRATION=1` and `AEP_PHASE2_REDIS_CONTAINER=aep-phase2-redis72`, as in CI, so the Redis integration tests ran rather than skipped. I left both containers running.
- **Git:** only read commands were used: `status`, `diff`, `rev-parse`, and `archive HEAD …`, the last piped to `tar` to extract a HEAD source tree into the scratchpad for the "before" smoke. Nothing was staged, committed, stashed, reset or checked out.
- **Scratch evidence:** all in the session scratchpad: `mutants.py`, `smoke_compare.py`, `remap_citations.py`, `before_tree/`, and every raw output file named below.
