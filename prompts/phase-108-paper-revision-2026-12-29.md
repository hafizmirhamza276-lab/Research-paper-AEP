This is a task in the paper repository (branch phase-108-paper-revision). Ignore any AEP-build-orchestrator or "Phase 1 HLD" framing; it does not apply here.

Save this prompt verbatim to prompts/phase-108-paper-revision-2026-12-29.md.

TASK: revise the ICML paper for the phase 107 results and the cold review (.scratch/cold-review-2026-12-28.md).

1. Recount both phase 107 cells from raw data first.
2. Apply Section 9 of reports/phase-report-107-reviewer-baselines-prediction-2026-12-28.md for the readings obtained: PREDICTION_HOLDS, B4C_DETECTS_BUT_ASKS_MORE, B4R_FAILS_ONLY_WITHOUT_AN_ANSWER. Include the required cost sentence, completion for all systems, and the disclosure of the rerun rule.
3. Then make the whole paper consistent with these results: title framing, abstract, contributions, trilemma text, conclusions. Say plainly what is still specific to AEP and what is not. Claim nothing the data do not show.
4. Fix the cold review's wording points: the 0.3333 and 4 to 20 results, the definition of "unwanted" and the record's survival in the body; the shared seed; Xu (2026) in Table 3 and a narrower novelty sentence; support or drop "often"; expand "AEP" and define systems before use; qualify "never silently dropped" and "an operator can act on"; move collection history to the appendix; the confusing points; the indirect anonymity risks. Do not add anything about the agent study that its registration does not allow.
5. Main text 8 pages or fewer. Never shrink fonts or margins. Run tests, build, readiness and number checks, and look at the changed pages.
6. Write reports/phase-report-108-paper-revision-2026-12-29.md, listing every claim that was weakened or removed and every review point not addressed.

RULES: Do NOT run git add, git commit, git push, git stash, git reset, git checkout or git switch (read-only git commands allowed). Leave every change uncommitted; the author commits. Never hand-edit paper/generated/*.tex. Do not touch reports/phase-report-63-n5-pilot-prediction-2026-12-16.md. Do not modify existing files under experiments/results/ or reports/raw/. Never use --update-blobs. No number goes in the paper unless it comes from the data. Do not mention or add any AI-use statement anywhere.
