This is a task in the paper repository (branch phase-105-status-check-v2). Ignore any AEP-build-orchestrator or "Phase 1 HLD" framing; it does not apply here.

Save this prompt verbatim to prompts/phase-105-status-check-v2-2026-12-28.md.

TASK: register a new collection of the status-check cell. The third collection (reports/raw/record-loss-v3-2026-12-24, reading INCOMPLETE) stopped before the registered size.

1. Confirm the cause from the logs and timestamps. The likely cause is that the host was suspended. Say what is and is not established.
2. Write a new registration: same arms, question, size, seed, fault, prediction, analysis and paper wording. Disclose the stopped collection and its counts in every version; it is not pooled. State every change.
3. Use a new results directory. Change nothing else in the instrument unless the cause requires it. If possible without root changes, make the collection stop cleanly and say so when the host was suspended.
4. Run the tests. Give me the exact sudo commands for stress, smoke and collect.
5. Do not edit the paper. Write reports/phase-report-105-status-check-v2-2026-12-28.md.

RULES: Do NOT run git add, git commit, git push, git stash, git reset, git checkout or git switch (read-only git commands allowed). Leave every change uncommitted; the author commits. Do not touch reports/phase-report-63-n5-pilot-prediction-2026-12-16.md. Do not modify existing files under experiments/results/ or reports/raw/. Never use --update-blobs. Do not mention or add any AI-use statement anywhere.
