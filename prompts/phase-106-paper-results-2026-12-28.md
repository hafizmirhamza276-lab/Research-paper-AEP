This is a task in the paper repository (branch phase-106-paper-results). Ignore any AEP-build-orchestrator or "Phase 1 HLD" framing; it does not apply here.

Save this prompt verbatim to prompts/phase-106-paper-results-2026-12-28.md.

TASK: put two finished studies into the ICML paper, exactly as each was registered.

1. Before writing, recount both studies independently from raw data.
2. Status check: follow reports/phase-report-105-status-check-v2-prediction-2026-12-28.md, including its paper wording and its disclosure of the stopped third collection (not pooled). State the limitation that AEP-full lost no effect because it sent no call, and do not claim more than the tested fault shows.
3. Agent study: follow Section 9 of reports/phase-101-effect-block-registration-2026-12-23.md. The registered outcome is CANNOT_DO_TASKS: 1 to 3 sentences in the main text with the registered wording, no claim in either direction, nothing in the abstract or contributions; the full table in the appendix, marked as supporting no claim, with the required statements. Disclose as a post hoc limitation, with counts, that facts in the ASK arm were delivered only after a write attempt. You may make a narrow exception in the wording check so the two model names can appear.
4. Fix every sentence that these results make untrue.
5. Main text stays at 8 pages or fewer and double-blind. Run the tests, build the PDF, run the readiness and number checks, and look at the changed pages.
6. scripts/check_prereg_order.py fails on the never-committed phase 63 prediction. Explain the failure and propose an honest fix; do not apply it.
7. Write reports/phase-report-106-paper-results-2026-12-28.md.

RULES: Do NOT run git add, git commit, git push, git stash, git reset, git checkout or git switch (read-only git commands allowed). Leave every change uncommitted; the author commits. Never hand-edit paper/generated/*.tex. Do not touch reports/phase-report-63-n5-pilot-prediction-2026-12-16.md. Do not modify existing files under experiments/results/ or reports/raw/. Never use --update-blobs. No number goes in the paper unless it comes from the data. Do not mention or add any AI-use statement anywhere.
