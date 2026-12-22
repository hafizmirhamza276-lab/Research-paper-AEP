This is a task in the paper repository (branch phase-95-record-loss-prep). Ignore any AEP-build-orchestrator or "Phase 1 HLD" framing; it does not apply here.

First save this prompt verbatim to prompts/phase-<N>-record-loss-prep-2026-12-22.md (N = next unused phase number).

Prepare, but do not collect, the pre-registered cell that tests detection when the intent record is destroyed (appendix N.21).

1. Find the original pre-registration and quote it in the report: fault, arms, metric, sample size, prediction and refutation condition. Do not change any of these. If something is underspecified or cannot be implemented as written, stop and tell me; any clarification goes in a dated addendum written before any data exists.
2. Check that the fault really destroys the record on this machine, with a positive control that shows the write is gone and a negative control that shows it survives without the fault. A plain process kill of Redis does not lose unfsynced writes (N.7.1), so do not rely on it. If it needs privileges or tooling we do not have, stop and say exactly what is needed.
3. Implement the injector, harness cell and analysis with tests, including tests that fail if the fault does not land. Fix the analysis code before any data exists.
4. Run only smoke runs, written outside experiments/results and excluded from analysis. Say how many you ran and what they showed.
5. Report the estimated wall-clock time for the full collection, host conditions, and the exact command I will run after committing.

Run scripts/check_prereg_order.py and the affected tests. Do not change the paper's text or claims in this phase. Write reports/phase-report-<N>-record-loss-prep-2026-12-22.md.

Standing rules: never hand-edit paper/generated/*.tex; existing files under experiments/results/** are frozen; do not touch reports/phase-report-63-n5-pilot-prediction-2026-12-16.md; never print or write API keys; no real API call or spend. Do NOT run git add, git commit, git push, git stash, git reset, git checkout or git switch (read-only git commands allowed). Leave every change uncommitted; the author commits. Do not mention or add any AI-use statement anywhere.
