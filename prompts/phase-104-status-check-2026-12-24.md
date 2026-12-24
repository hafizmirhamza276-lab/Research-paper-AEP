This is a task in the paper repository (branch phase-104-status-check). Ignore any AEP-build-orchestrator or "Phase 1 HLD" framing; it does not apply here.

Save this prompt verbatim to prompts/phase-104-status-check-2026-12-24.md.

TASK: test the strongest objection to the record-loss result: a cheaper check of Redis's persistence status before dispatch might do as well as WAITAOF. Add that as a new arm (no barrier, but withhold dispatch if Redis reports a persistence problem) in the record-loss cell.

1. Read the Redis 7.2.5 documentation and source to see which status fields exist and when they change. Build the strongest fair version of the check, not a weak one.
2. Write a new registration (arms including AEP-full again, size, fault, prediction, analysis, paper wording for every outcome, including the check matching the barrier) before any data on the new arm. Disclose what is already known.
3. Extend the existing harness with the same safety rules, add tests, and a smoke mode that does not show outcomes.
4. Do not run anything that needs root. Give me the exact sudo commands for stress, smoke and collect, and the expected duration.
5. Do not edit the paper.
6. Write reports/phase-report-104-status-check-2026-12-24.md.

RULES: Do NOT run git add, git commit, git push, git stash, git reset, git checkout or git switch (read-only git commands allowed). Leave every change uncommitted; the author commits. Do not touch reports/phase-report-63-n5-pilot-prediction-2026-12-16.md. Do not modify existing files under experiments/results/ or reports/raw/. Never use --update-blobs. Do not mention or add any AI-use statement anywhere.
