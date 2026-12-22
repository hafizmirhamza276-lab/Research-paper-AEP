This is a task in the paper repository (branch phase-92-figure-table). Ignore any AEP-build-orchestrator or "Phase 1 HLD" framing; it does not apply here.

First save this prompt verbatim to prompts/phase-<N>-figure-table-2026-12-22.md (N = next unused phase number).

Execute ranks 4 and 5 of reports/phase-report-87-icml-scout-2026-12-22.md, plus one small fix.

1. Small fix: in Section 6.6, the benefit-law sentences must say that the harness's foreign writer is Poisson by construction, so the agreement is no evidence about real writers.
2. Rank 5: add one protocol figure to the main text that shows the path of a single call (lease, fenced write-ahead intent, durability barrier, dispatch authorization, call, resolution or recovery) and marks the six crash points and which mechanism gives detection and which gives prevention. Every element must match the code and Table 7; generate it from a script in the style of scripts/aep_figure_style.py and cover it with the figure layout gate. Reduce the number of pointers from the main text to the appendix, keeping those a reader needs.
3. Rank 4: replace the "only AEP" claim with an honest comparison table that includes the closest works the paper already cites (including the three contemporaneous agent-reliability papers). Each cell must be supported by what the paper's own related-work text says or by the cited source; where you cannot verify a cell from material in the repository, mark it unverified in the report and do not print a claim for it. List every such cell for the author to check by reading the source.

Page limit: anonymous main text at or below 8.0 pages (now 7.95). Decide what to move to the appendix to make room, for example whichever existing main-text figure or table carries the least; do not cut limitations, scope statements or Propositions 1 and 2. If both the figure and the table cannot fit without that, do the figure in the main text, put the table in the appendix, and say so.

Rebuild with scripts/build_icml_paper.sh --anonymous (all gates pass), the Overleaf bundle and the anonymous supplement, run the affected tests and scripts/check_icml_submission_ready.sh (expect only 08a failing). Write reports/phase-report-<N>-figure-table-2026-12-22.md, listing what moved and why.

Standing rules: never hand-edit paper/generated/*.tex; experiments/results/** is frozen; do not touch reports/phase-report-63-n5-pilot-prediction-2026-12-16.md; never print or write API keys; no real API call or spend. Do NOT run git add, git commit, git push, git stash, git reset, git checkout or git switch (read-only git commands allowed). Leave every change uncommitted; the author commits. Do not mention or add any AI-use statement anywhere.
