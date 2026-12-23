This is a task in the paper repository (branch phase-97-record-loss-registration). Ignore any AEP-build-orchestrator or "Phase 1 HLD" framing; it does not apply here.

First save this prompt verbatim to prompts/phase-<N>-record-loss-registration-2026-12-22.md (N = next unused phase number).

The control script passed (reports/raw/phase96-control-20261222T152606Z.log). Now write a new registration that replaces phase 54, and build the cell. Collect no data.

1. Registration: keep phase 54's question, arms, metric and predictions unless a change is necessary, and list every change with its reason. Every execution must be exposed to the fault: 300 exposed executions per arm, with unmount and remount before restart, fault proved armed by behaviour, and the provider's ledger on a device the fault cannot touch. State the refutation conditions, exclusion rules, what happens to failed deliveries (never silently replaced), the analysis, and what the paper will say under each possible outcome, including the one where AEP's detection claim fails.
2. Retire phase 54 openly: keep its file, state that it was never collected and why, and propose the change to check_prereg_order.py without weakening the check.
3. Implement the injector, harness and analysis with tests, including tests that fail if the fault does not land, the record survives, or the two arms differ in anything but the barrier. Reuse the control script's safety checks. Root commands are run only by me with sudo; keep the privileged part as small as you can, and give me one short smoke command to run.
4. Report estimated wall-clock time and what I must check before committing.

No paper changes. Write reports/phase-report-<N>-record-loss-registration-2026-12-22.md.

Standing rules: never hand-edit paper/generated/*.tex; existing files under experiments/results/** are frozen; do not touch reports/phase-report-63-n5-pilot-prediction-2026-12-16.md; never print or write API keys; no real API call or spend. Do NOT run git add, git commit, git push, git stash, git reset, git checkout or git switch (read-only git commands allowed). Leave every change uncommitted; the author commits. Do not mention or add any AI-use statement anywhere.
