This is a task in the paper repository (branch phase-91-benefit-law). Ignore any AEP-build-orchestrator or "Phase 1 HLD" framing; it does not apply here.

First save this prompt verbatim to prompts/phase-<N>-benefit-law-2026-12-22.md (N = next unused phase number).

Part A (fix first):
1. Propositions 1 and 2 are cited in the main text but no longer stated there (phase 89 replaced them). Restate both in Section 4.3, with the wording of Appendix J, as the paper's main formal result for the new class. Shrink the Proposition 3 paragraph to two or three lines that point to the appendix.
2. In Appendix J, the proof sketch of Proposition 2 covers only two of the ways an unresolved record arises, although the statement says every unresolved record. Add one sentence pointing to Step 1 of the proof of Proposition 3 for the remaining cases, and check that this is not circular (Step 1 must not depend on Proposition 2).

Part B (rank 6 of reports/phase-report-87-icml-scout-2026-12-22.md, the exp(-rho W) benefit law):
3. Derive from first principles what share of the removable ambiguity the negative-only class keeps when foreign writers arrive as a Poisson process of rate rho and the window between the two reads is W. State every assumption, and how the one-second delivery ticks of the harness change the window. Do not fit any parameter to the data.
4. Compare the prediction with the frozen N1 data, per crash point as well as pooled, using a tracked analysis script that reads only the frozen products. Label it exploratory and post hoc everywhere: it was not pre-registered. Report every cell that disagrees, including the crash point the scouting report found below the prediction, and investigate why; if you cannot explain it, say so. If the law does not hold well enough to state, do not put it in the main text.
5. Any number in the paper comes from a generated macro. Add a check that can fail (show it failing on a perturbed input).
6. Put the derivation and per-crash-point table in the appendix and at most 4 lines in Section 6.6.

The anonymous main text must stay at or below 8.0 pages (now 7.85): pair additions with cuts, and do not cut any limitation or scope statement to make room. Keep scripts/check_icml_consistency.py and check_capability_tightness.py passing. Rebuild with scripts/build_icml_paper.sh --anonymous, the Overleaf bundle and the anonymous supplement, run the affected tests and scripts/check_icml_submission_ready.sh (expect only 08a failing). Write reports/phase-report-<N>-benefit-law-2026-12-22.md.

Standing rules: never hand-edit paper/generated/*.tex; experiments/results/** is frozen; do not touch reports/phase-report-63-n5-pilot-prediction-2026-12-16.md; never print or write API keys; no real API call or spend. Do NOT run git add, git commit, git push, git stash, git reset, git checkout or git switch (read-only git commands allowed). Leave every change uncommitted; the author commits. Do not mention or add any AI-use statement anywhere.
