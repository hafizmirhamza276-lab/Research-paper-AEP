This is a task in the paper repository (branch phase-99-record-loss-v2). Ignore any AEP-build-orchestrator or "Phase 1 HLD" framing; it does not apply here.

First save this prompt verbatim to prompts/phase-<N>-record-loss-v2-2026-12-23.md (N = next unused phase number).

The first record-loss collection stopped: after four B3 executions the test device stayed open and could not be removed (see reports/raw/record-loss-2026-12-22, its device logs, and reports/record-loss-analysis-2026-12-23.json). fuser showed no holder; one process (PID 129800) had the mount in its mountinfo.

1. Find the cause from evidence. Reproduce it in a test if possible. Say what is proven and what is inferred.
2. Fix it without weakening any safety or exposure check.
3. Write a new registration for a second collection in a new results directory. State that one collection was stopped, what was seen in it (AEP 0 of 10 lost, B3 3 of 4), that its data are kept and not pooled, and every change since. Do not change the question, arms, metrics, prediction or size unless necessary, and say why.
4. Give me one smoke command and a repeated-cycle stress command (no protocol outcomes) that would have caught this failure, then the collection command.

No data collection and no paper changes. Write reports/phase-report-<N>-record-loss-v2-2026-12-23.md.

Standing rules: never hand-edit paper/generated/*.tex; existing files under experiments/results/** and reports/raw/** are frozen; do not touch reports/phase-report-63-n5-pilot-prediction-2026-12-16.md; never print or write API keys; no real API call or spend. Do NOT run git add, git commit, git push, git stash, git reset, git checkout or git switch (read-only git commands allowed). Leave every change uncommitted; the author commits. Do not mention or add any AI-use statement anywhere.
