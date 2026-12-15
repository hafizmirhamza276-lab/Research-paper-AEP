# Phase 57 report: N1.3, TLA+ for NEGATIVE_ONLY_READBACK

Date: 2026-12-15 (file dated 2026-12-14, as the prompt names it). Prompt: `prompts/phase-57-n1-tla-2026-12-14.md`. Design of record: `docs/38-negative-only-readback.md`; implementation: phase 56. Branch `phase-56-n1-impl`, HEAD `b3dde2d`. Nothing is committed or staged.

**The prompt arrived truncated**, mid-way through step 6 ("the counts (how many must pass, how many"). Its Acceptance and Report sections are missing. I followed the shape of phases 55 and 56 for the rest: finish the README counts, then write this report with Asked / Done / Deviations / Not done / Findings outside scope / Raw outputs / Environment. If the missing part asked for something else, this report does not cover it.

## Asked

- Model `NEGATIVE_ONLY_READBACK` in `formal/AEP.tla`, exactly as the phase-56 code implements it:
  - a baseline `{aggregate_key, a0, d}` in the intent, behind the barrier;
  - a failed `a0` read refuses dispatch;
  - a missing baseline or a key mismatch → PA;
  - `a1 < a0` → PA;
  - `a1 − a0 < d` → REFUTED;
  - never APPLIED.
- Switches for S0, S1 and S5, plus foreign writers, with the class off by default.
- Configurations:
  - must pass: `negative-only` (H1) and `negative-only-delta2`;
  - must fail: `-stale` (S5), `-nonmonotone` (S1, "find out which property; do not guess") and `-wrong-aggregate` (S0);
  - a vacuity witness for the refutation.
- Regression evidence: with the class off, every existing configuration gives the same result, count and depth.
- Run the whole suite, paste the table and the counterexamples, and report the runtime against the CI budget.
- Run the drift gate, and update `formal/README.md`.
- No git writes. No edits under `paper/`, `aep_core/`, `experiments/` or `.github/`.

## Done

**Step 1.** N = 57: phase 56 was the last in `prompts/` and `reports/`. The prompt is saved verbatim, truncated as received, at `prompts/phase-57-n1-tla-2026-12-14.md`. It is uncommitted.

**Step 2, the model** (`formal/AEP.tla`, 732 → 1,066 lines; 329 → 476 lines that are not blank, comment or separator).

- **Switches.** `AggMax`, `D`, `StaleReads`, `ForeignWriters`, `AggDecreases` and `IdentityChecked` are **definitions** with the class's values off. A configuration overrides them in `CONSTANTS`, which TLC accepts for a zero-arity definition (I probed that before relying on it). That keeps the sixteen existing `.cfg` files byte-identical to HEAD (deviation 1).
- **New state:**
  - `store.base` / `disk.base` hold the baseline;
  - `agg` and `aggPrev` are the endpoint's aggregate and its value before the last write;
  - `a0Read` is worker-local;
  - `refutedBy` is history, read only by properties;
  - the location `BASELINED` and the capability `NEGATIVE_ONLY_READBACK` are new.
- **Runner:**
  - `ReadBaseline` (PREPARED → BASELINED; a stale `a0` is always allowed, the conservative direction);
  - `ReadBaselineFails` (→ IDLE, nothing written);
  - `CreateIntent` writes the baseline in the same CAS, so the existing barrier acknowledges it.
- **Endpoint:**
  - `Transmit` raises `agg` by `D` when it applies;
  - `ForeignIncrement` adds +1, bounded by `AggMax` minus room reserved for every intent's own step;
  - `AggregateDecrease` adds −1, only when `AggDecreases` is on.
- **Recovery:** `RecoveryAggregate`, with `AggregateDecision` and `AggregateTarget`, transcribes `classify_aggregate` (`connector_contract.py:314-372`) branch for branch, plus the missing-baseline branch (`intent_recovery.py:473-490`) and the retry budget (`:520-538`). No branch writes APPLIED; I saw no reason to enable it.
- **`A1Answers`:**
  - the fresh value;
  - the stale value, only if `StaleReads` is on;
  - a misrouted read from aggregate `h` with any value;
  - an unusable read.
  
  The misrouted read is available in every configuration of the class. With `IdentityChecked` on it is a key mismatch and escalates, so H1 itself covers the S0 check.
- **New properties:**
  - `NoUnsoundRefutation`: a refuted intent was not, and never becomes, applied;
  - `S3_BaselineDurableBeforeDispatch`;
  - two witness invariants that must fail: `NoAggregateRefutation` and `NoRefutationAfterAdvance`.
- **Fairness:** `RecoveryAggregate` shares an SF conjunct with `RecoveryReadback` (deviation 6, which explains why).
- **Code citations:** every `file:line` in the new comments was checked against the code. Three were wrong on the first draft and were corrected.

**Step 3, configurations.** Ten new; all 26 match their declared expectation (raw table below).

| Configuration | EXPECT | Result | Distinct states | Depth | Time |
|---|---|---|---|---|---|
| `negative-only` (H1) | pass | pass | 5,861,174 | 29 | 98s |
| `negative-only-delta2` | pass | pass | 10,373,382 | 30 | 169s |
| `negative-only-liveness` | pass | pass | 90,028 | 26 | 35s |
| `negative-only-stale` (S5) | fail `NoUndetectedDuplicate` | same | 512,602 | 19 | 4s |
| `negative-only-wrong-aggregate` (S0) | fail `NoUndetectedDuplicate` | same | 512,785 | 19 | 5s |
| `negative-only-nonmonotone` (S1) | fail `NoLostEffect` | same | 29,162 | 13 | 1s |
| `negative-only-no-barrier` (S3) | fail `S3_BaselineDurableBeforeDispatch` | same | 275 | 7 | 0s |
| `vacuity-negative-only` | fail `NoAggregateRefutation` | same | 702 | 8 | 0s |
| `vacuity-negative-only-delta2` | fail `NoRefutationAfterAdvance` | same | 1,251 | 9 | 0s |
| `vacuity-negative-only-liveness` | fail `NoDurableIntentExists` | same | 27 | 5 | 0s |

Passing counts and times come from the final 4-worker suite run. Failing counts and depths come from single-worker runs, which are deterministic; the 4-worker suite gives the same verdicts with run-to-run counts.

- **The S1 expectation was found, not guessed.** `negative-only-nonmonotone` lists the full invariant set. TLC's first violation is `NoLostEffect` at depth 13:
  1. the mutation applies, so `g` goes 0 → 1;
  2. `AggregateDecrease` takes `g` back to 0;
  3. `a1 = a0`, and the rule refutes an applied effect.
  
  `NoUnsoundRefutation` is false in the same state: `refutedBy[i1] = "unchanged"` and `effect[i1] = TRUE`. TLC names `NoLostEffect` because it is listed first. This matches `docs/38` §3.2 row 4, so there is no contradiction to stop on. The regression detector (`a1 < a0`) cannot see a decrease that lands *exactly* on `a0`.
- **Stale and wrong-aggregate list only `NoUndetectedDuplicate`, as the prompt asks.** With the full set, both fail first on `NoLostEffect` at depth 12 (scratch runs below), at the wrong `FAILED_CONFIRMED`. That is the `untruthful-endpoint-duplicate` precedent. Their traces are the same shape; which `a1` answer was drawn is not a state variable, but the state fixes it:
  - at the refutation, `agg = 1`, `aggPrev = 0`, `a0 = 0` and the reason is "unchanged", so `r.val = 0`;
  - under `-stale`, the identity check rules out key `h`, so the 0 is the stale value;
  - under `-wrong-aggregate`, there are no stale reads, so the 0 came from `h`.
- **The delta2 refinement is reached by two routes.** TLC's shortest witness gets `a1 > a0` through a stale `a0`: a foreign write lands before the baseline read. The case that matters is a foreign write *after* the baseline. A scratch copy of the model with `a0` forced fresh still reaches it, with baseline 0, foreign write, `a1 = 1` and REFUTED "advanced", against an effect never applied (trace below).
- **Extra configurations beyond the prompt's list** (deviation 2):
  - `negative-only-liveness` and its witness (deviation 3);
  - `negative-only-no-barrier`, so that `S3_BaselineDurableBeforeDispatch` is a property that can fail.
  
  With every other invariant listed and S3 removed, the no-barrier constants pass: 35,800,038 states, depth 35, 428s, by hand. So its comment's claim that S3 is the only break there is TLC's result, not mine.

**Step 4, regression.** The 16 existing `.cfg` files are byte-identical to HEAD. HEAD's model and the final model, the same jar:

| Configuration | HEAD | Final | |
|---|---|---|---|
| `aof-rewind-invariants` | pass 52,940 / 28 | pass 52,940 / 28 | = |
| `b3-no-barrier` | pass 182,056 / 28 | pass 182,056 / 28 | = |
| `base` | pass 31,484 / 22 | pass 31,484 / 22 | = |
| `no-readback` | pass 10,568 / 22 | pass 10,568 / 22 | = |
| `positive-only` | pass 16,012 / 22 | pass 16,012 / 22 | = |
| `undeclared-capability` | pass 10,568 / 22 | pass 10,568 / 22 | = |
| `write-loss-no-restart` | pass 200,400 / 28 | pass 200,400 / 28 | = |
| `aof-rewind` (1 worker) | fail P1 19 / 4 | fail P1 19 / 4 | = |
| `b3-no-barrier-restart` (1 worker) | fail NoLostEffect 577 / 8 | 577 / 8 | = |
| `no-reconcile-delay` (1 worker) | fail NoLostEffect 1,786 / 10 | 1,786 / 10 | = |
| `operator` (1 worker) | fail NoLostEffect 3,436 / 12 | 3,436 / 12 | = |
| `untruthful-endpoint` (1 worker) | fail NoLostEffect 714 / 9 | 714 / 9 | = |
| `untruthful-endpoint-duplicate` (1 worker) | fail NoUndetectedDuplicate 16,812 / 16 | 16,812 / 16 | = |
| `vacuity-b3` (1 worker) | fail NoDurableIntentExists 17 / 4 | 17 / 4 | = |
| `vacuity-base` (1 worker) | fail NoDurableIntentExists 14 / 4 | 14 / 4 | = |
| `write-loss` (1 worker) | fail NoLostEffect 677 / 8 | 677 / 8 | = |

- The failing nine are compared single-worker because their 4-worker counts vary run to run on *either* model. `README` §4.2 already documents that for counts, and I saw it for depths too (Findings, item 5).
- Their counterexample traces, condensed to per-step changes, are identical to HEAD's step for step (md5 of the condensed text).
- `base` is 31,484 / 22, as the prompt's known baseline says.

**One regression was found here, in runtime, and removed (deviation 6).** The first full suite matched every count but `b3-no-barrier` took 110s against 43s, and `write-loss-no-restart` 135s against 44s. Their liveness phase alone went from 27s to 90s on an identical 364,112-node behaviour graph. I timed `b3-no-barrier` alone on four copies of the model, alternating:

| Model | Liveness phase | Total |
|---|---|---|
| HEAD | 48s, 49s | 73s, 68s |
| as first written (`SF_vars(RecoveryAggregate)` its own conjunct) | 95s, 88s | 118s, 112s |
| that conjunct deleted (measurement only) | 42s | 63s |
| merged: `SF_vars(RecoveryReadback \/ RecoveryAggregate)` | 44s | 69s |

The two actions are guarded on disjoint `Capability` values, so in any configuration at most one can be enabled. `SF(A ∨ B)` is then equivalent to `SF(A) ∧ SF(B)`. With the class off the merged conjunct *is* HEAD's. The final model uses the merged form. All tables above, and the full suite, are on the final model.

**Step 5, the suite and the budget.** `bash scripts/run_tlc.sh` on the final tree: **all 26 match their declared expectation, exit 0, 515s wall.** HEAD's sixteen, run immediately after on the same host, took 176s. The original sixteen take about the same on both: `b3-no-barrier` 64 → 66s and `write-loss-no-restart` 69 → 75s, within this laptop's drift. So the ten new configurations add about **340s**:
- `negative-only-delta2` 169s;
- `negative-only` 98s;
- `negative-only-liveness` 35s;
- the other seven about 10s together, plus JVM starts.

Against CI's budget (`ci.yml` model-check job: `timeout-minutes: 20`, `TLC_TIMEOUT: "900"` per configuration):
- the slowest configuration is 169s, under a fifth of its 900s cap;
- this host's sweep of the original sixteen has measured 127s and 176s against the 137s `ci.yml` records, so scaling gives roughly 400–560s for all 26, inside 1,200s.

**I could not measure it on a CI runner**, and that is the uncertainty. If the runner is much slower, the levers, ordered by what each costs the claim:
1. raise `timeout-minutes`;
2. run `negative-only-delta2` by hand and keep its witness in CI;
3. lower `negative-only`'s `AggMax` to 3 (26s instead of 62s for its invariants; one foreign increment of room instead of two).

I applied none of them.

**The bound I did choose, stated.** I measured what fits before writing any expectation:
- `P2_EventuallyResolved` is not in `negative-only` or `negative-only-delta2`. With foreign writers on, the liveness check did not finish: stopped after 10 minutes at `AggMax 4`, and timed out at 900s even at `AggMax 3`, where the safety search alone takes 26s.
- Liveness for the class is `negative-only-liveness`: foreign writers off, every invariant, all ten properties, 35s.
- That foreign writers cannot break liveness is an argument, not a TLC result. Foreign increments are finite and carry no fairness, and no recovery action's enabledness reads `agg`. Every outcome of `RecoveryAggregate` is terminal or spends a bounded retry. README §4.4 and §7 say so.
- `negative-only-delta2` uses `AggMax 5` (one foreign increment of room), not 6. At 6 it passes too, but in 413s against 204s. One increment is all the refinement's witness needs.

**Step 6, the drift gate and the README.**
- `uv run --frozen python scripts/check_tla_transitions.py --all`: `OK: AEP.tla matches aep_core.core.intents -- 10 transitions, 6 statuses, 19 protocol definitions free of the oracle`, exit 0, against the N1.2 code.
- `pytest tests/test_check_tla_transitions.py tests/test_run_tlc_expectations.py`: 22 passed.
- The gate's list of 19 does not include the six new protocol definitions, and `scripts/` other than `run_tlc.sh` is out of bounds (Findings, item 2). So I ran a scratch script that imports the gate unmodified, adds the six names (25 in all), and additionally fails any of them that reads `agg` or `aggPrev`.
  - The real spec passes both checks.
  - A copy with `RecoveryAggregate` guarded on `effect` is rejected by the gate.
  - A copy with `AggregateDecision` reading `agg` directly passes the gate but is caught by the aggregate check. That is why the check is needed if the gate is extended.

**`formal/README.md` changes:**
- counts: twenty-six configurations, ten pass, sixteen must fail;
- the variables table (`store.base`, `agg`, `aggPrev`, `a0Read`, `refutedBy`);
- the oracle-discipline paragraph, which says the six new definitions are not yet in the gate;
- the properties table;
- the §4.3 CI paragraph, with the version-bound table marked as measured over the first fifteen;
- a new **§4.4**: the transcription table, the switches mechanism, S0–S5 → switch → boundary, both configuration tables, the three findings above, the bounds and trade-off table, the regression and the fairness merge, and the cost against CI;
- §5 item 10, for what this model assumes rather than checks;
- §7's line counts and its "does not establish" list.

`scripts/run_tlc.sh` and `tests/test_run_tlc_expectations.py` needed no row. The runner discovers every `configs/*.cfg` and reads each expectation line generically.

## Deviations

1. **The switches are definitions, not `CONSTANTS`.** As constants, every one of the sixteen existing `.cfg` files would have needed six new lines, which edits configurations the standing rules say not to touch. As overridable definitions those files are byte-identical, so the regression compares two models on the same files. TLC accepts `Name = value` for a zero-arity definition; I verified that with a probe first.
2. **Four configurations the prompt did not list.**
   - `negative-only-liveness` and `vacuity-negative-only-liveness` (deviation 3).
   - `negative-only-no-barrier`: S3 is a property, so it needs a configuration where it can fail.
   - `vacuity-negative-only-delta2`: it turns delta2's "the trace set must include REFUTED with `a1 > a0`" into a must-fail witness. A passing configuration cannot show that something is reachable.
3. **Liveness for the class is checked with foreign writers off.** These are new configurations, so no existing bound changed, but this is a bound and it is stated in the cfg comments, README §4.4 and §7, and above.
4. **`negative-only-delta2` has `AggMax 5`**, one foreign increment of room where `negative-only` has two. It is measured and stated in its comment.
5. **A stale `a0` is always allowed**, in every configuration of the class, not only under `StaleReads`. It is the conservative direction (`docs/38` §3.2 row 8), so including it makes H1 stronger. `StaleReads` switches only the `a1` read, which is S5.
6. **The fairness merge** (step 4). It is equivalent in every configuration, it was found because the suite's times were compared and not only its counts, and it is documented in the spec and README §4.4.
7. **Environment.** The gates ran on Windows with Git Bash, not WSL; see Environment.

## Not done and why

- **No CI-runner measurement.** No runner is available from here; the projection and the levers are above.
- **The drift gate's list is not extended.** `scripts/check_tla_transitions.py` is out of bounds. The scratch extension is evidence; the change itself is Findings item 2.
- **The `MaxVersion=6` and third-worker probes** were not re-run over the new configurations.
- **Not modelled** (README §5 item 10): S2 as a switch (the step is exactly `D`), S4's delayed-visibility half, lag beyond one write, the misrouted-`a0` half of S0, exact-decimal precision, and the baseline schema version.
- **S4 is not re-run for this class.** `no-reconcile-delay` covers the shared guard for the other classes.

## Findings outside scope

1. **`.github/workflows/ci.yml`:**
   - the model-check comments say "NINE CONFIGURATIONS THAT MUST FAIL", "Six of the fifteen" and "all 15 configurations … 137s", and the step is named "Model-check all 15 configurations";
   - it is now 26, of which 16 must fail;
   - the runtime comment should carry the measured ~515s and the note that it was not measured on a runner.
   
   The job needs no change to *run* them, because `run_tlc.sh` with no arguments runs every file.
2. **`scripts/check_tla_transitions.py` `PROTOCOL_DEFS`** should gain `ReadBaseline`, `ReadBaselineFails`, `IntentBaseline`, `AggregateDecision`, `AggregateTarget` and `RecoveryAggregate`. It should also gain a check that protocol definitions do not read `agg`/`aggPrev` except through `A0Answers`/`A1Answers`, as `effect` is checked now. The scratch run shows the six pass, and that the oracle check alone would miss a direct read of `agg`.
3. **Stale counts in two out-of-bounds files:**
   - `scripts/run_tlc.sh:6` says "Nine of the sixteen configurations exist to demonstrate";
   - `tests/test_run_tlc_expectations.py:4` says "of the fifteen configurations". Both are comments or docstrings.
4. **`docs/38`:**
   - line 381 names the configurations `stale-read` and `non-monotone`; they are `negative-only-stale` and `negative-only-nonmonotone`, as this prompt named them;
   - line 668 still describes the TLA+ as a later phase.
5. **`formal/README.md`, pre-existing** (left as found, because I changed only what this phase made stale):
   - the status line says "The CI job (WS-7 task 7.2) is deliberately not written yet", but `ci.yml` has a `model-check` job that runs `run_tlc.sh`;
   - §4.2 says failing-run "*depths* are stable", but under 4 workers I saw `aof-rewind` at 4 and 5 and `vacuity-b3` at 4 and 5 across runs of the same files on both models (single-worker depths are stable);
   - §7's quotable summary says "the nine assumptions".
6. **`paper/sections/04-protocol.tex:259,303`:** "Seven of the nine configurations that must fail" and "Nine configurations exist to fail" are still true of the original classes. Whether the paper's formal claim extends to the fourth class is the author's decision.
7. **`scripts/run_tlc.sh` output:** the EXPECTED/ACTUAL columns are 28 characters wide, so `fail S3_BaselineDurableBeforeDispatch` pushes its row out of alignment. This is cosmetic; the verdict is unaffected.

## Raw outputs

### Full suite, final tree: `TLA_TOOLS=<jar> TLC_LOGDIR=<scratch> bash scripts/run_tlc.sh`

```
TLC TLC2 Version 2.19 of 08 August 2024 (rev: 5a47802)
logs: /c/Users/hamza.khan/AppData/Local/Temp/claude/s/170767747118/scratchpad/tlc-final2

CONFIG                         EXPECTED                     ACTUAL                         STATES      DEPTH  VERDICT
aof-rewind                     fail P1_VersionMonotone      fail P1_VersionMonotone            29          5  OK
aof-rewind-invariants          pass                         pass                            52940         28  OK
b3-no-barrier                  pass                         pass                           182056         28  OK
b3-no-barrier-restart          fail NoLostEffect            fail NoLostEffect                 616          8  OK
base                           pass                         pass                            31484         22  OK
negative-only                  pass                         pass                          5861174         29  OK
negative-only-delta2           pass                         pass                         10373382         30  OK
negative-only-liveness         pass                         pass                            90028         26  OK
negative-only-no-barrier       fail S3_BaselineDurableBeforeDispatch fail S3_BaselineDurableBeforeDispatch      352          8  OK
negative-only-nonmonotone      fail NoLostEffect            fail NoLostEffect               30940         13  OK
negative-only-stale            fail NoUndetectedDuplicate   fail NoUndetectedDuplicate     419582         19  OK
negative-only-wrong-aggregate  fail NoUndetectedDuplicate   fail NoUndetectedDuplicate     513383         19  OK
no-readback                    pass                         pass                            10568         22  OK
no-reconcile-delay             fail NoLostEffect            fail NoLostEffect                2171         10  OK
operator                       fail NoLostEffect            fail NoLostEffect                3708         12  OK
positive-only                  pass                         pass                            16012         22  OK
undeclared-capability          pass                         pass                            10568         22  OK
untruthful-endpoint            fail NoLostEffect            fail NoLostEffect                 864          9  OK
untruthful-endpoint-duplicate  fail NoUndetectedDuplicate   fail NoUndetectedDuplicate      15842         16  OK
vacuity-b3                     fail NoDurableIntentExists   fail NoDurableIntentExists         28          5  OK
vacuity-base                   fail NoDurableIntentExists   fail NoDurableIntentExists         18          4  OK
vacuity-negative-only          fail NoAggregateRefutation   fail NoAggregateRefutation       1107          9  OK
vacuity-negative-only-delta2   fail NoRefutationAfterAdvance fail NoRefutationAfterAdvance     1706         10  OK
vacuity-negative-only-liveness fail NoDurableIntentExists   fail NoDurableIntentExists         40          5  OK
write-loss                     fail NoLostEffect            fail NoLostEffect                 706          8  OK
write-loss-no-restart          pass                         pass                           200400         28  OK

all 26 configuration(s) matched their declared expectation
exit=0 wall=515s
```

Per-configuration time, from each log's `Finished in` line (4 workers):

```
aof-rewind                       Finished in 00s
aof-rewind-invariants            Finished in 01s
b3-no-barrier                    Finished in 01min 06s
b3-no-barrier-restart            Finished in 00s
base                             Finished in 05s
negative-only                    Finished in 01min 38s
negative-only-delta2             Finished in 02min 49s
negative-only-liveness           Finished in 35s
negative-only-no-barrier         Finished in 00s
negative-only-nonmonotone        Finished in 01s
negative-only-stale              Finished in 04s
negative-only-wrong-aggregate    Finished in 05s
no-readback                      Finished in 03s
no-reconcile-delay               Finished in 00s
operator                         Finished in 01s
positive-only                    Finished in 04s
undeclared-capability            Finished in 03s
untruthful-endpoint              Finished in 00s
untruthful-endpoint-duplicate    Finished in 01s
vacuity-b3                       Finished in 00s
vacuity-base                     Finished in 00s
vacuity-negative-only            Finished in 00s
vacuity-negative-only-delta2     Finished in 00s
vacuity-negative-only-liveness   Finished in 00s
write-loss                       Finished in 00s
write-loss-no-restart            Finished in 01min 15s
```

An earlier full run, before the fairness merge (deviation 6), gave the same 26 verdicts (`diff` of the verdict columns: identical) in 654s.

### HEAD's sixteen, re-timed back to back with the final run (same host, same jar)

```
CONFIG                         EXPECTED                     ACTUAL                         STATES      DEPTH  VERDICT
aof-rewind                     fail P1_VersionMonotone      fail P1_VersionMonotone            25          4  OK
aof-rewind-invariants          pass                         pass                            52940         28  OK
b3-no-barrier                  pass                         pass                           182056         28  OK
b3-no-barrier-restart          fail NoLostEffect            fail NoLostEffect                 646          8  OK
base                           pass                         pass                            31484         22  OK
no-readback                    pass                         pass                            10568         22  OK
no-reconcile-delay             fail NoLostEffect            fail NoLostEffect                2076         10  OK
operator                       fail NoLostEffect            fail NoLostEffect                3737         12  OK
positive-only                  pass                         pass                            16012         22  OK
undeclared-capability          pass                         pass                            10568         22  OK
untruthful-endpoint            fail NoLostEffect            fail NoLostEffect                 814          9  OK
untruthful-endpoint-duplicate  fail NoUndetectedDuplicate   fail NoUndetectedDuplicate      16968         16  OK
vacuity-b3                     fail NoDurableIntentExists   fail NoDurableIntentExists         34          4  OK
vacuity-base                   fail NoDurableIntentExists   fail NoDurableIntentExists         17          4  OK
write-loss                     fail NoLostEffect            fail NoLostEffect                 832          8  OK
write-loss-no-restart          pass                         pass                           200400         28  OK

all 16 configuration(s) matched their declared expectation
exit=0 wall=176s
b3-no-barrier            Finished in 01min 04s
write-loss-no-restart    Finished in 01min 09s
base                     Finished in 05s
```

### Regression, single worker: the nine failing configurations on the final model

```
CONFIG                         EXPECTED                     ACTUAL                         STATES      DEPTH  VERDICT
aof-rewind                     fail P1_VersionMonotone      fail P1_VersionMonotone            19          4  OK
b3-no-barrier-restart          fail NoLostEffect            fail NoLostEffect                 577          8  OK
no-reconcile-delay             fail NoLostEffect            fail NoLostEffect                1786         10  OK
operator                       fail NoLostEffect            fail NoLostEffect                3436         12  OK
untruthful-endpoint            fail NoLostEffect            fail NoLostEffect                 714          9  OK
untruthful-endpoint-duplicate  fail NoUndetectedDuplicate   fail NoUndetectedDuplicate      16812         16  OK
vacuity-b3                     fail NoDurableIntentExists   fail NoDurableIntentExists         17          4  OK
vacuity-base                   fail NoDurableIntentExists   fail NoDurableIntentExists         14          4  OK
write-loss                     fail NoLostEffect            fail NoLostEffect                 677          8  OK

all 9 configuration(s) matched their declared expectation
```

HEAD, same command on `git archive HEAD formal scripts/run_tlc.sh`: identical rows (`/c/Users/hamza.khan/AppData/Local/Temp/claude/s/170767747118/scratchpad/regress_w1.txt`). Condensed traces, final vs HEAD:

```
aof-rewind  head=68e06525fd4d final=68e06525fd4d identical
b3-no-barrier-restart  head=06db7f7e9a75 final=06db7f7e9a75 identical
no-reconcile-delay  head=59780d7455f0 final=59780d7455f0 identical
operator  head=a01b78994b3a final=a01b78994b3a identical
untruthful-endpoint  head=9fdd405cd90c final=9fdd405cd90c identical
untruthful-endpoint-duplicate  head=12ac1d477f6d final=12ac1d477f6d identical
vacuity-b3  head=60f25649d536 final=60f25649d536 identical
vacuity-base  head=45a2d51a5c5a final=45a2d51a5c5a identical
write-loss  head=06db7f7e9a75 final=06db7f7e9a75 identical
```

The nine existing counterexamples, as action sequences (single worker, final model):

```
aof-rewind (Action property P1_VersionMonotone): Init → AcquireLease → CreateIntent → Restart
b3-no-barrier-restart (Invariant NoLostEffect): Init → AcquireLease → CreateIntent → Barrier → Authorize → Preflight → Transmit → Restart
no-reconcile-delay (Invariant NoLostEffect): Init → AcquireLease → CreateIntent → Barrier → Authorize → Preflight → LeaseExpires → RecoveryClaim → RecoveryReadback → Transmit
operator (Invariant NoLostEffect): Init → AcquireLease → CreateIntent → Barrier → Authorize → Preflight → Transmit → Receive → Resolve → LeaseExpires → RecoveryReadback → OperatorResolve
untruthful-endpoint (Invariant NoLostEffect): Init → AcquireLease → CreateIntent → Barrier → Authorize → Preflight → Transmit → Receive → Resolve
untruthful-endpoint-duplicate (Invariant NoUndetectedDuplicate): Init → AcquireLease → CreateIntent → Barrier → Authorize → Preflight → Transmit → Receive → Resolve → LeaseExpires → AcquireLease → CreateIntent → Barrier → Authorize → Preflight → Transmit
vacuity-b3 (Invariant NoDurableIntentExists): Init → AcquireLease → CreateIntent → BackgroundFsync
vacuity-base (Invariant NoDurableIntentExists): Init → AcquireLease → CreateIntent → Barrier
write-loss (Invariant NoLostEffect): Init → AcquireLease → CreateIntent → Barrier → Authorize → Preflight → Transmit → Restart
```

### Counterexamples of the seven new must-fail configurations (single worker, condensed to per-step changes; `auth`/`lock` fields dropped)

```
===== negative-only-stale
Error: Invariant NoUndetectedDuplicate is violated.
Error: The behavior up to this point is:
 1 Initial predicate
 2 AcquireLease: pc=(w1 :> "PREPARED" @@ w2 :> "IDLE")
 3 ReadBaseline: pc=(w1 :> "BASELINED" @@ w2 :> "IDLE")
 4 CreateIntent: ctx=( w1 :> [i |-> i1, v |-> 1, ev |-> "none"] @@ w2 :> [i |-> "none", v |-> 0, ev |-> "none"] ); minted={i1}; store.version=1; store.status=(i1 :> "ABOUT_TO_FIRE" @@ i2 :> "NONE"); store.base[i1]=(g,a0=0,d=1); pc=(w1 :> "INTENT" @@ w2 :> "IDLE")
 5 Barrier: pc=(w1 :> "ACKED" @@ w2 :> "IDLE"); disk.version=1; disk.status=(i1 :> "ABOUT_TO_FIRE" @@ i2 :> "NONE"); disk.base[i1]=(g,a0=0,d=1)
 6 Authorize: pc=(w1 :> "AUTHZ" @@ w2 :> "IDLE")
 7 Preflight: pc=(w1 :> "READY" @@ w2 :> "IDLE")
 8 Transmit: pc=(w1 :> "INFLIGHT" @@ w2 :> "IDLE"); effect=(i1 :> TRUE @@ i2 :> FALSE); agg=1
 9 Receive: ctx=( w1 :> [i |-> i1, v |-> 1, ev |-> "AMBIGUOUS"] @@ w2 :> [i |-> "none", v |-> 0, ev |-> "none"] ); pc=(w1 :> "ANSWERED" @@ w2 :> "IDLE")
10 Resolve: ctx=( w1 :> [i |-> "none", v |-> 0, ev |-> "none"] @@ w2 :> [i |-> "none", v |-> 0, ev |-> "none"] ); store.version=2; store.status=(i1 :> "FIRED_UNCONFIRMED" @@ i2 :> "NONE"); pc=(w1 :> "IDLE" @@ w2 :> "IDLE"); disk.version=2; disk.status=(i1 :> "FIRED_UNCONFIRMED" @@ i2 :> "NONE"); 
11 LeaseExpires: 
12 RecoveryAggregate: refutedBy=(i1 :> "unchanged" @@ i2 :> "none"); store.version=3; store.status=(i1 :> "FAILED_CONFIRMED" @@ i2 :> "NONE"); disk.version=3; disk.status=(i1 :> "FAILED_CONFIRMED" @@ i2 :> "NONE")
13 AcquireLease: ctx=( w1 :> [i |-> "none", v |-> 3, ev |-> "none"] @@ w2 :> [i |-> "none", v |-> 0, ev |-> "none"] ); pc=(w1 :> "PREPARED" @@ w2 :> "IDLE")
14 ReadBaseline: pc=(w1 :> "BASELINED" @@ w2 :> "IDLE")
15 CreateIntent: ctx=( w1 :> [i |-> i2, v |-> 4, ev |-> "none"] @@ w2 :> [i |-> "none", v |-> 0, ev |-> "none"] ); minted={i1, i2}; store.version=4; store.status=(i1 :> "FAILED_CONFIRMED" @@ i2 :> "ABOUT_TO_FIRE"); store.base=(i1:a0=0,d=1; i2:a0=0,d=1); pc=(w1 :> "INTENT" @@ w2 :> "IDLE")
16 Barrier: pc=(w1 :> "ACKED" @@ w2 :> "IDLE"); disk.version=4; disk.status=(i1 :> "FAILED_CONFIRMED" @@ i2 :> "ABOUT_TO_FIRE"); disk.base=(i1:a0=0,d=1; i2:a0=0,d=1)
17 Authorize: pc=(w1 :> "AUTHZ" @@ w2 :> "IDLE")
18 Preflight: pc=(w1 :> "READY" @@ w2 :> "IDLE")
19 Transmit: pc=(w1 :> "INFLIGHT" @@ w2 :> "IDLE"); effect=(i1 :> TRUE @@ i2 :> TRUE); aggPrev=1; agg=2
===== negative-only-wrong-aggregate
Error: Invariant NoUndetectedDuplicate is violated.
Error: The behavior up to this point is:
 1 Initial predicate
 2 AcquireLease: pc=(w1 :> "PREPARED" @@ w2 :> "IDLE")
 3 ReadBaseline: pc=(w1 :> "BASELINED" @@ w2 :> "IDLE")
 4 CreateIntent: ctx=( w1 :> [i |-> i1, v |-> 1, ev |-> "none"] @@ w2 :> [i |-> "none", v |-> 0, ev |-> "none"] ); minted={i1}; store.version=1; store.status=(i1 :> "ABOUT_TO_FIRE" @@ i2 :> "NONE"); store.base[i1]=(g,a0=0,d=1); pc=(w1 :> "INTENT" @@ w2 :> "IDLE")
 5 Barrier: pc=(w1 :> "ACKED" @@ w2 :> "IDLE"); disk.version=1; disk.status=(i1 :> "ABOUT_TO_FIRE" @@ i2 :> "NONE"); disk.base[i1]=(g,a0=0,d=1)
 6 Authorize: pc=(w1 :> "AUTHZ" @@ w2 :> "IDLE")
 7 Preflight: pc=(w1 :> "READY" @@ w2 :> "IDLE")
 8 Transmit: pc=(w1 :> "INFLIGHT" @@ w2 :> "IDLE"); effect=(i1 :> TRUE @@ i2 :> FALSE); agg=1
 9 Receive: ctx=( w1 :> [i |-> i1, v |-> 1, ev |-> "AMBIGUOUS"] @@ w2 :> [i |-> "none", v |-> 0, ev |-> "none"] ); pc=(w1 :> "ANSWERED" @@ w2 :> "IDLE")
10 Resolve: ctx=( w1 :> [i |-> "none", v |-> 0, ev |-> "none"] @@ w2 :> [i |-> "none", v |-> 0, ev |-> "none"] ); store.version=2; store.status=(i1 :> "FIRED_UNCONFIRMED" @@ i2 :> "NONE"); pc=(w1 :> "IDLE" @@ w2 :> "IDLE"); disk.version=2; disk.status=(i1 :> "FIRED_UNCONFIRMED" @@ i2 :> "NONE"); 
11 LeaseExpires: 
12 RecoveryAggregate: refutedBy=(i1 :> "unchanged" @@ i2 :> "none"); store.version=3; store.status=(i1 :> "FAILED_CONFIRMED" @@ i2 :> "NONE"); disk.version=3; disk.status=(i1 :> "FAILED_CONFIRMED" @@ i2 :> "NONE")
13 AcquireLease: ctx=( w1 :> [i |-> "none", v |-> 3, ev |-> "none"] @@ w2 :> [i |-> "none", v |-> 0, ev |-> "none"] ); pc=(w1 :> "PREPARED" @@ w2 :> "IDLE")
14 ReadBaseline: pc=(w1 :> "BASELINED" @@ w2 :> "IDLE")
15 CreateIntent: ctx=( w1 :> [i |-> i2, v |-> 4, ev |-> "none"] @@ w2 :> [i |-> "none", v |-> 0, ev |-> "none"] ); minted={i1, i2}; store.version=4; store.status=(i1 :> "FAILED_CONFIRMED" @@ i2 :> "ABOUT_TO_FIRE"); store.base=(i1:a0=0,d=1; i2:a0=0,d=1); pc=(w1 :> "INTENT" @@ w2 :> "IDLE")
16 Barrier: pc=(w1 :> "ACKED" @@ w2 :> "IDLE"); disk.version=4; disk.status=(i1 :> "FAILED_CONFIRMED" @@ i2 :> "ABOUT_TO_FIRE"); disk.base=(i1:a0=0,d=1; i2:a0=0,d=1)
17 Authorize: pc=(w1 :> "AUTHZ" @@ w2 :> "IDLE")
18 Preflight: pc=(w1 :> "READY" @@ w2 :> "IDLE")
19 Transmit: pc=(w1 :> "INFLIGHT" @@ w2 :> "IDLE"); effect=(i1 :> TRUE @@ i2 :> TRUE); aggPrev=1; agg=2
===== negative-only-nonmonotone
Error: Invariant NoLostEffect is violated.
Error: The behavior up to this point is:
 1 Initial predicate
 2 AcquireLease: pc=(w1 :> "PREPARED" @@ w2 :> "IDLE")
 3 ReadBaseline: pc=(w1 :> "BASELINED" @@ w2 :> "IDLE")
 4 CreateIntent: ctx=( w1 :> [i |-> i1, v |-> 1, ev |-> "none"] @@ w2 :> [i |-> "none", v |-> 0, ev |-> "none"] ); minted={i1}; store.version=1; store.status=(i1 :> "ABOUT_TO_FIRE" @@ i2 :> "NONE"); store.base[i1]=(g,a0=0,d=1); pc=(w1 :> "INTENT" @@ w2 :> "IDLE")
 5 Barrier: pc=(w1 :> "ACKED" @@ w2 :> "IDLE"); disk.version=1; disk.status=(i1 :> "ABOUT_TO_FIRE" @@ i2 :> "NONE"); disk.base[i1]=(g,a0=0,d=1)
 6 Authorize: pc=(w1 :> "AUTHZ" @@ w2 :> "IDLE")
 7 Preflight: pc=(w1 :> "READY" @@ w2 :> "IDLE")
 8 Transmit: pc=(w1 :> "INFLIGHT" @@ w2 :> "IDLE"); effect=(i1 :> TRUE @@ i2 :> FALSE); agg=1
 9 Receive: ctx=( w1 :> [i |-> i1, v |-> 1, ev |-> "AMBIGUOUS"] @@ w2 :> [i |-> "none", v |-> 0, ev |-> "none"] ); pc=(w1 :> "ANSWERED" @@ w2 :> "IDLE")
10 Resolve: ctx=( w1 :> [i |-> "none", v |-> 0, ev |-> "none"] @@ w2 :> [i |-> "none", v |-> 0, ev |-> "none"] ); store.version=2; store.status=(i1 :> "FIRED_UNCONFIRMED" @@ i2 :> "NONE"); pc=(w1 :> "IDLE" @@ w2 :> "IDLE"); disk.version=2; disk.status=(i1 :> "FIRED_UNCONFIRMED" @@ i2 :> "NONE"); 
11 LeaseExpires: 
12 AggregateDecrease: aggPrev=1; agg=0
13 RecoveryAggregate: refutedBy=(i1 :> "unchanged" @@ i2 :> "none"); store.version=3; store.status=(i1 :> "FAILED_CONFIRMED" @@ i2 :> "NONE"); disk.version=3; disk.status=(i1 :> "FAILED_CONFIRMED" @@ i2 :> "NONE")
===== negative-only-no-barrier
Error: Invariant S3_BaselineDurableBeforeDispatch is violated.
Error: The behavior up to this point is:
 1 Initial predicate
 2 AcquireLease: pc=(w1 :> "PREPARED" @@ w2 :> "IDLE")
 3 ReadBaseline: pc=(w1 :> "BASELINED" @@ w2 :> "IDLE")
 4 CreateIntent: ctx=( w1 :> [i |-> i1, v |-> 1, ev |-> "none"] @@ w2 :> [i |-> "none", v |-> 0, ev |-> "none"] ); minted={i1}; store.version=1; store.status=(i1 :> "ABOUT_TO_FIRE" @@ i2 :> "NONE"); store.base[i1]=(g,a0=0,d=1); pc=(w1 :> "INTENT" @@ w2 :> "IDLE")
 5 Barrier: pc=(w1 :> "ACKED" @@ w2 :> "IDLE")
 6 Authorize: pc=(w1 :> "AUTHZ" @@ w2 :> "IDLE")
 7 Preflight: pc=(w1 :> "READY" @@ w2 :> "IDLE")
===== vacuity-negative-only
Error: Invariant NoAggregateRefutation is violated.
Error: The behavior up to this point is:
 1 Initial predicate
 2 AcquireLease: pc=(w1 :> "PREPARED" @@ w2 :> "IDLE")
 3 ReadBaseline: pc=(w1 :> "BASELINED" @@ w2 :> "IDLE")
 4 CreateIntent: ctx=( w1 :> [i |-> i1, v |-> 1, ev |-> "none"] @@ w2 :> [i |-> "none", v |-> 0, ev |-> "none"] ); minted={i1}; store.version=1; store.status=(i1 :> "ABOUT_TO_FIRE" @@ i2 :> "NONE"); store.base[i1]=(g,a0=0,d=1); pc=(w1 :> "INTENT" @@ w2 :> "IDLE")
 5 Crash: ctx=( w1 :> [i |-> "none", v |-> 0, ev |-> "none"] @@ w2 :> [i |-> "none", v |-> 0, ev |-> "none"] ); pc=(w1 :> "IDLE" @@ w2 :> "IDLE")
 6 LeaseExpires: 
 7 RecoveryClaim: store.version=2; store.status=(i1 :> "FIRED_UNCONFIRMED" @@ i2 :> "NONE"); disk.version=2; disk.status=(i1 :> "FIRED_UNCONFIRMED" @@ i2 :> "NONE"); disk.base[i1]=(g,a0=0,d=1)
 8 RecoveryAggregate: refutedBy=(i1 :> "unchanged" @@ i2 :> "none"); store.version=3; store.status=(i1 :> "FAILED_CONFIRMED" @@ i2 :> "NONE"); disk.version=3; disk.status=(i1 :> "FAILED_CONFIRMED" @@ i2 :> "NONE")
===== vacuity-negative-only-delta2
Error: Invariant NoRefutationAfterAdvance is violated.
Error: The behavior up to this point is:
 1 Initial predicate
 2 AcquireLease: pc=(w1 :> "PREPARED" @@ w2 :> "IDLE")
 3 ReadBaseline: pc=(w1 :> "BASELINED" @@ w2 :> "IDLE")
 4 CreateIntent: ctx=( w1 :> [i |-> i1, v |-> 1, ev |-> "none"] @@ w2 :> [i |-> "none", v |-> 0, ev |-> "none"] ); minted={i1}; store.version=1; store.status=(i1 :> "ABOUT_TO_FIRE" @@ i2 :> "NONE"); store.base[i1]=(g,a0=0,d=2); pc=(w1 :> "INTENT" @@ w2 :> "IDLE")
 5 Crash: ctx=( w1 :> [i |-> "none", v |-> 0, ev |-> "none"] @@ w2 :> [i |-> "none", v |-> 0, ev |-> "none"] ); pc=(w1 :> "IDLE" @@ w2 :> "IDLE")
 6 LeaseExpires: 
 7 RecoveryClaim: store.version=2; store.status=(i1 :> "FIRED_UNCONFIRMED" @@ i2 :> "NONE"); disk.version=2; disk.status=(i1 :> "FIRED_UNCONFIRMED" @@ i2 :> "NONE"); disk.base[i1]=(g,a0=0,d=2)
 8 ForeignIncrement: agg=1
 9 RecoveryAggregate: refutedBy=(i1 :> "advanced" @@ i2 :> "none"); store.version=3; store.status=(i1 :> "FAILED_CONFIRMED" @@ i2 :> "NONE"); disk.version=3; disk.status=(i1 :> "FAILED_CONFIRMED" @@ i2 :> "NONE")
===== vacuity-negative-only-liveness
Error: Invariant NoDurableIntentExists is violated.
Error: The behavior up to this point is:
 1 Initial predicate
 2 AcquireLease: pc=(w1 :> "PREPARED" @@ w2 :> "IDLE")
 3 ReadBaseline: pc=(w1 :> "BASELINED" @@ w2 :> "IDLE")
 4 CreateIntent: ctx=( w1 :> [i |-> i1, v |-> 1, ev |-> "none"] @@ w2 :> [i |-> "none", v |-> 0, ev |-> "none"] ); minted={i1}; store.version=1; store.status=(i1 :> "ABOUT_TO_FIRE" @@ i2 :> "NONE"); store.base[i1]=(g,a0=0,d=1); pc=(w1 :> "INTENT" @@ w2 :> "IDLE")
 5 Barrier: pc=(w1 :> "ACKED" @@ w2 :> "IDLE"); disk.version=1; disk.status=(i1 :> "ABOUT_TO_FIRE" @@ i2 :> "NONE"); disk.base[i1]=(g,a0=0,d=1)
```

### The delta2 refinement with `a0` forced fresh (scratch copy: `A0Answers == IF TruthfulEndpoint THEN {agg} ELSE AggValues`)

```
fresh-a0-vacuity-negative-only-delta2 | rc=12 | Error: Invariant NoRefutationAfterAdvance is violated. | 2104 distinct states found | last-liveness - | total 2s
Error: Invariant NoRefutationAfterAdvance is violated.
Error: The behavior up to this point is:
 1 Initial predicate
 2 AcquireLease: pc=(w1 :> "PREPARED" @@ w2 :> "IDLE")
 3 ReadBaseline: pc=(w1 :> "BASELINED" @@ w2 :> "IDLE")
 4 CreateIntent: minted={i1}; store.version=1; store.status=(i1 :> "ABOUT_TO_FIRE" @@ i2 :> "NONE"); store.base[i1]=(g,a0=0,d=2); pc=(w1 :> "INTENT" @@ w2 :> "IDLE")
 5 LeaseExpires: 
 6 BarrierFails: pc=(w1 :> "IDLE" @@ w2 :> "IDLE")
 7 ForeignIncrement: agg=1
 8 RecoveryClaim: store.version=2; store.status=(i1 :> "FIRED_UNCONFIRMED" @@ i2 :> "NONE"); disk.version=2; disk.status=(i1 :> "FIRED_UNCONFIRMED" @@ i2 :> "NONE"); disk.base[i1]=(g,a0=0,d=2)
 9 RecoveryAggregate: refutedBy=(i1 :> "advanced" @@ i2 :> "none"); store.version=3; store.status=(i1 :> "FAILED_CONFIRMED" @@ i2 :> "NONE"); disk.version=3; disk.status=(i1 :> "FAILED_CONFIRMED" @@ i2 :> "NONE")
```

### Full invariant set on the boundary constants (scratch configs = `negative-only.cfg` with one switch flipped, liveness dropped; single worker)

```
stale-full | rc=12 | Error: Invariant NoLostEffect is violated. | 10755 distinct states found | depth 12 | 2s
wrongagg-full | rc=12 | Error: Invariant NoLostEffect is violated. | 10756 distinct states found | depth 12 | 2s
nonmono-full | rc=12 | Error: Invariant NoLostEffect is violated. | 29162 distinct states found | depth 13 | 3s
```

### `negative-only-no-barrier` constants, every invariant except S3 (scratch, 4 workers)

```
nobarrier-others | rc=0 | Model checking completed. No error has been found. | 35800038 distinct states found | depth 35 | 428s
```

### Bounds exploration (4 workers; scratch configs; `rc=124` is the 900s timeout)

```
neg-safety-am3 | rc=0 | Model checking completed. No error has been found. | 2383060 distinct states found | depth 28 | 26s
neg-safety-am4 | rc=0 | Model checking completed. No error has been found. | 5861174 distinct states found | depth 29 | 62s
neg-noLive-am4 | rc=0 | Model checking completed. No error has been found. | 5861174 distinct states found | depth 29 | 96s
neg-safety-nofw | rc=0 | Model checking completed. No error has been found. | 90028 distinct states found | depth 26 | 5s
neg-full-nofw | rc=0 | Model checking completed. No error has been found. | 90028 distinct states found | depth 26 | 42s
neg-full-am3 | rc=124 | NO RESULT | 060 distinct states found | depth - | 902s
d2-am5 | rc=0 | Model checking completed. No error has been found. | 10373382 distinct states found | depth 30 | 204s
d2-am6 | rc=0 | Model checking completed. No error has been found. | 22658495 distinct states found | depth 31 | 413s
neg-full-am3 log tail:
Progress(28) at 2026-12-15 05:39:38: 13,282,813 states generated, 2,383,060 distinct states found, 0 states left on queue.
Checking 2 branches of temporal properties for the complete state space with 4766120 total distinct states at (2026-12-15 05:39:38)
```

Key: `neg-safety-am3/4` = `negative-only` invariants only at AggMax 3/4; `neg-noLive-am4` = invariants + action properties (the committed `negative-only`); `neg-safety-nofw` / `neg-full-nofw` = foreign writers off, without / with liveness (the latter has the committed `negative-only-liveness`'s constants); `neg-full-am3` = foreign writers on, with liveness, AggMax 3; `d2-am5/6` = `negative-only-delta2` at AggMax 5/6. The first attempt at `negative-only` with liveness at AggMax 4 was stopped by hand after 10 minutes at 1.9M distinct states, depth 22, 548k on the queue.

### Fairness timing experiment (`b3-no-barrier` alone, 4 workers, run in this order)

```
head-b3-no-barrier | rc=0 | Model checking completed. No error has been found. | 182056 distinct states found | last-liveness 48s at 2026 | total 73s
cur-b3-no-barrier | rc=0 | Model checking completed. No error has been found. | 182056 distinct states found | last-liveness 01min 35s at 2026 | total 118s
nosf-b3-no-barrier | rc=0 | Model checking completed. No error has been found. | 182056 distinct states found | last-liveness 42s at 2026 | total 63s
merged-b3-no-barrier | rc=0 | Model checking completed. No error has been found. | 182056 distinct states found | last-liveness 44s at 2026 | total 69s
head-b3-no-barrier | rc=0 | Model checking completed. No error has been found. | 182056 distinct states found | last-liveness 49s at 2026 | total 68s
cur-b3-no-barrier | rc=0 | Model checking completed. No error has been found. | 182056 distinct states found | last-liveness 01min 28s at 2026 | total 112s
```

### Drift gate and tests (final tree)

```
$ uv run --frozen python scripts/check_tla_transitions.py --all
OK: AEP.tla matches aep_core.core.intents -- 10 transitions, 6 statuses, 19 protocol definitions free of the oracle
exit=0
$ uv run --frozen pytest -q tests/test_check_tla_transitions.py tests/test_run_tlc_expectations.py
......................                                                   [100%]
22 passed in 13.86s
```

### The gate extended to the new definitions (scratch script, the repo's gate imported unmodified)

```
== real spec, 25 protocol definitions
OK: AEP.tla matches aep_core.core.intents -- 10 transitions, 6 statuses, 25 protocol definitions free of the oracle
aggregate-read check: OK
== mutant 1: RecoveryAggregate guarded on the oracle
FAIL: AEP_mutant.tla does not match the implementation
  - protocol definition RecoveryAggregate reads the oracle 'effect'; no protocol participant can observe whether the endpoint applied the mutation
aggregate-read check: OK
== mutant 2: AggregateDecision reads the aggregate directly
OK: AEP_mutant.tla matches aep_core.core.intents -- 10 transitions, 6 statuses, 25 protocol definitions free of the oracle
aggregate-read check: ['AggregateDecision reads agg directly']
ALL OK
```

### git status --short (final)

```
 M formal/AEP.tla
 M formal/README.md
?? formal/configs/negative-only-delta2.cfg
?? formal/configs/negative-only-liveness.cfg
?? formal/configs/negative-only-no-barrier.cfg
?? formal/configs/negative-only-nonmonotone.cfg
?? formal/configs/negative-only-stale.cfg
?? formal/configs/negative-only-wrong-aggregate.cfg
?? formal/configs/negative-only.cfg
?? formal/configs/vacuity-negative-only-delta2.cfg
?? formal/configs/vacuity-negative-only-liveness.cfg
?? formal/configs/vacuity-negative-only.cfg
?? prompts/phase-57-n1-tla-2026-12-14.md
?? reports/phase-report-57-n1-tla-2026-12-14.md
 formal/AEP.tla   | 356 +++++++++++++++++++++++++++++++++++++++++++++++++++++--
 formal/README.md | 259 +++++++++++++++++++++++++++++++++++++---
 2 files changed, 586 insertions(+), 29 deletions(-)
```

## Environment

- **Not WSL.** The prompt says WSL Ubuntu, `~/aep`, Java 21 and `/opt/tla/tla2tools.jar`. This host is Windows 11 (10.0.26200) with no WSL distribution, no Java and no TLC jar. The one obvious fix: a portable Temurin JRE and the pinned jar, downloaded into a session scratch directory, with `TLA_TOOLS` pointing at the jar. Everything ran under Git Bash (`MINGW64_NT-10.0-26200 3.6.12-d25c02bd.x86_64`) with `bash scripts/run_tlc.sh`, unmodified.
- Java: `OpenJDK Runtime Environment Temurin-21.0.13.1+2 (build 21.0.13.1+2-LTS)`.
- TLC: `TLC2 Version 2.19 of 08 August 2024 (rev: 5a47802)`, from `tla2tools.jar` v1.7.4, SHA-256 `936a262061c914694dfd669a543be24573c45d5aa0ff20a8b96b23d01e050e88`, which equals `TLA_SHA256` in `ci.yml`.
- `uv 0.13.15 (4beab0863 2026-12-12 x86_64-pc-windows-msvc)`; repository venv `Python 3.13.0`.
- Host: 13th Gen Intel Core i5-1335U (12 logical CPUs), 40 GB RAM. TLC with 4 workers, `-XX:+UseParallelGC`, `-metadir` on local disk. It is a laptop and its clock drifts: HEAD's sixteen measured 127s and 176s on two sweeps, and `b3-no-barrier` alone measured 43–73s on HEAD. Compare only runs made back to back (deviation 6, step 5).
- **Line endings.** `formal/README.md` is stored CRLF in the index. One `sed -i` of mine rewrote the working copy as LF, which made a whole-file diff. I converted it back to CRLF (744/744 lines), so `git diff --stat` shows only the changed lines (259). `AEP.tla` is LF in the index and CRLF in the working tree under `core.autocrlf=true`, as before. The new `.cfg` files are LF.
- Scratch evidence (configs, logs, model variants, scripts) is under `/c/Users/hamza.khan/AppData/Local/Temp/claude/s/170767747118/scratchpad`. It is not part of the repository and may be cleared.
