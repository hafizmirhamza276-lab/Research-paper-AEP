STANDING RULES (docs/26-journal-readiness-direction.md section 3; they apply to everything below)
- Do NOT run git add, git commit, git push, git stash, git reset or git checkout. Leave every change uncommitted; the author commits.
- One bounded task per prompt. A defect or opportunity outside scope goes under "Findings outside scope" in the report; do not fix it.
- A gate that cannot fail is decoration: exercise the failing branch of every new check or fault knob and show that it fails.
- Pre-registration order is load-bearing (scripts/check_prereg_order.py): this phase writes the prediction file but collects NOTHING. No data of any kind goes into experiments/results/ in this phase.
- experiments/results/** from earlier collections is frozen and read-only. Never hand-edit paper/generated/*.tex. Do not touch paper/.
- If the design in docs/38 cannot be implemented as written, or the smoke run contradicts it, STOP and report that as the finding. Do not adjust the design until it passes.
- Environment: WSL Ubuntu, repo at ~/aep, Docker Engine native, Redis from compose. Never claim a result a command did not produce; if something cannot run, try the obvious fix once, then write BLOCKED with the exact error.

# Phase <N> - N1.4a: build and pre-register the NEGATIVE_ONLY_READBACK experiment (no collection)

## Read first
- docs/38-negative-only-readback.md (all; S0-S5, section 12 deviations, the H1/H2/H3 definitions and the design in its experiment section)
- reports/phase-report-55-n1-design-2026-12-14.md (the H2 derivation: expected ambiguity under NO_READBACK 130/180 -> 65/180, removed share 0.361, run-clustered interval [0.339, 0.383]; the per-crash-point split; the foreign-writer caveat)
- reports/phase-report-56-n1-impl-2026-12-14.md (what exists: the class, the mock aggregate route, the stale-read knob, the foreign-writer hook, and the explicit "not done" item: harness adapter and oracle check)
- reports/phase-report-57-n1-tla-2026-12-14.md (boundaries confirmed in TLC: S0, S1, S3, S5; liveness with foreign writers is argued, not checked)
- scripts/analyse_n1_prediction.py and tests/test_n1_prediction_analysis.py (the frozen-data derivation; reuse its cluster-bootstrap, do not reimplement it)
- experiments/run_matrix.py (Regime dataclass, REGIME_CRASH_ALWAYS, the interleaved build_plan sort key, --resume semantics, and the --plan-only warning in prompts/phase-8-b2.md)
- docs/25-collection-tooling-rules.md (R1-R16; follow them), docs/27-measurement-host.md, docs/29-archive-deposit.md
- experiments/harness/ (the adapter and oracle code that classifies each execution: find where undetected duplicate / lost effect / declared ambiguity are computed) and experiments/mock_api/{ledger,service,config,client}.py
- reports/phase-report-17-ws5-analysis-2026-09-14.md and prompts/phase-13-controlled-prevention.md as the shape of a pre-registered analysis

## Context
Compare, on the SAME physical mock endpoint (ledger_postings), AEP-full declared NO_READBACK (control) versus AEP-full declared NEGATIVE_ONLY_READBACK. Crash points: all six. Factors: stale-read probability q in {0, a low value, a high value}; foreign-writer rate rho in {0, a moderate value}. The N1.1 report says the H2 expected drop is an upper bound that is valid only if no other writer moves the aggregate during the settlement window, so rho is part of the main design, not a robustness extra, and the aggregate must be per-resource.

## Bounds
- In scope: harness adapter and oracle check for the new class (experiments/harness/**), a NEW Regime (or Regimes) in experiments/run_matrix.py (do not modify any existing Regime), scripts/analyse_n1.py with tests/test_analyse_n1.py, reports/, prompts/, and .scratch/ for smoke output.
- Out of scope: aep_core/ (if the experiment cannot be run without changing it, STOP and report), formal/, paper/, existing regimes, experiments/results/**.

## Steps
1. Find the next unused phase number <N>. Save this prompt verbatim to prompts/phase-<N>-n1-experiment-2026-12-15.md. Do not commit it.
2. Run the host check and record its raw output: uv run --frozen python scripts/verify_measurement_host.py --canary-wsl-dir "$HOME/aep-phase10-canary". The dm-flakey assertion is expected to fail on this host and is not needed for N1 (no storage fault is injected); record it as such and do not work around it. Any other failing gate: STOP.
3. Harness adapter: wire the NEGATIVE_ONLY connector declaration into the harness so that the same endpoint can be declared NO_READBACK or NEGATIVE_ONLY per arm, with the declaration part of the run configuration and its digest. Aggregates are exact decimal strings in every read and comparison.
4. Oracle check, the load-bearing part: for every execution that ends REFUTED (and therefore retried) under NEGATIVE_ONLY, the oracle must classify it from the ledger as SOUND (the effect was not applied) or UNSOUND (the effect was applied: this is a silent duplicate waiting to happen). Report both as separate columns. Also count foreign increments the hook actually delivered, per run, as a first-class number; a foreign write that did not land is not a foreign write.
5. Fault delivery: the stale-read knob and the foreign-writer hook must each be shown to fire (rule 13): a test that proves a q > 0 arm returns a stale a1 at the configured rate within a stated tolerance, and that a rho > 0 arm moves the aggregate between a0 and a1; and a test that fails when the knob is disabled.
6. Regime: arms x q x rho x six crash points, interleaved at run level via the repo's sort key. Propose k per cell from the N1.1 intervals, with at least 15 runs per cell so that every interval has >= 15 clusters; state the total number of executions and an estimate of wall-clock time from the smoke run. If the estimate exceeds 12 hours, propose a reduced design and STOP for the author instead of choosing silently.
7. scripts/analyse_n1.py with tests: per-cell table (runs, executions, undetected duplicates, lost effects, declared ambiguity, SOUND refuted, UNSOUND refuted, foreign increments delivered, non-delivery), run-clustered intervals, and the H1/H2/H3 verdicts as REFUTED / NOT REFUTED / INCONCLUSIVE. Validate it against a synthetic input whose verdicts you know, including one input that must come out REFUTED (rule 13).
8. Smoke run into .scratch/ only (a few runs per cell is enough to exercise every path; confirm .scratch/ is not tracked and nothing is written under experiments/results/). Paste the smoke per-cell table. A smoke result is NOT data and must not be quoted as evidence anywhere.
9. Write the pre-registration file reports/phase-report-<N>-n1-prediction-2026-12-15.md, to be committed by the author BEFORE any collection: H1 (zero UNSOUND refuted and zero undetected duplicates and zero lost effects at q = 0, with and without foreign writers); H2 (removed share at rho = 0 close to 0.361 with the N1.1 interval; at rho > 0 the removed share is lower, with a stated formula or bound derived from docs/38, not a fit); H3 (UNSOUND refuted appear for q > 0 and grow with q); k per cell; unit = run; the exact analysis command; the stopping rule; and the exact REFUTATION condition for each hypothesis. Also state, in a section titled "What this experiment cannot show": liveness with foreign writers is argued not model-checked; a monotone aggregate on real endpoints is an empirical question; the mock endpoint is the only endpoint.
10. Run: uv run --frozen pytest on the new tests, then the full suite with the same command CI uses (uv run --frozen pytest -q -ra --strict-markers --cov=aep_core --cov-fail-under=90) and paste the pass/fail/skip counts. The two known failures (test_no_increment_is_lost_under_concurrent_writers[8], test_the_corpus_is_not_empty) are pre-existing; any other failure is yours.

## Acceptance criteria
- Host check output pasted; dm-flakey recorded as expected-fail and unused.
- Oracle reports SOUND and UNSOUND refuted separately; both knobs proven to fire; synthetic-input verdict test includes a REFUTED case.
- Prediction file exists, is complete, and names a refutation condition for H1, H2, H3. No data exists under experiments/results/ from this phase.
- No existing Regime changed; the three existing classes' byte-identical smoke behaviour is unchanged (state how you checked).
- git status --short lists only in-scope files; no git command that writes was run.

## Report
reports/phase-report-<N>-n1-experiment-2026-12-15.md: Asked / Done / Not done and why / Findings outside scope / Raw outputs / Environment. In chat, at most 6 lines: the host-check result, the chosen k and total executions with the wall-clock estimate, the smoke result in one line (clearly marked not data), the test counts, any BLOCKED item, and the exact list of files created or modified.
