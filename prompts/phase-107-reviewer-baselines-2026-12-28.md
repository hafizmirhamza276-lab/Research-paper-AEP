This is a task in the paper repository (branch phase-107-reviewer-baselines). Ignore any AEP-build-orchestrator or "Phase 1 HLD" framing; it does not apply here.

Save this prompt verbatim to prompts/phase-107-reviewer-baselines-2026-12-28.md.

TASK: prepare the new evidence a skeptical reviewer asked for. Collect no registered data and do not edit the paper.

1. Record-loss cell: add B3 with appendfsync always (B3 and AEP-full under everysec already exist). Say whether the same fault really tests it, including what Redis does when the fsync fails.
2. Crash matrix: add two baselines: B4b recording a timeout as "unknown" instead of "failed", and a baseline that reads back before it retries. If either cannot be built fairly, say why.
3. Completion rate: from existing data only, report for every system the share of executions completed, crash-free and crashed, and the trilemma table restricted to the crash points all systems share. Say what existing data cannot answer.
4. Implement and test what items 1 and 2 need. Then write a registration with question, size, seed, prediction with reasons, analysis, all possible readings and the paper wording for each, including the readings that weaken our claims.
5. Give me the exact commands for stress, smoke and collection, with expected run time.
6. Write reports/phase-report-107-reviewer-baselines-2026-12-28.md.

RULES: Do NOT run git add, git commit, git push, git stash, git reset, git checkout or git switch (read-only git commands allowed). Leave every change uncommitted; the author commits. Do not touch reports/phase-report-63-n5-pilot-prediction-2026-12-16.md. Do not modify existing files under experiments/results/ or reports/raw/. Never use --update-blobs. Do not mention or add any AI-use statement anywhere.
