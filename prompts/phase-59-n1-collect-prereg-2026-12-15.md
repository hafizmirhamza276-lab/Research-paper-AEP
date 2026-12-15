STANDING RULES (docs/26-journal-readiness-direction.md section 3; they apply to everything below)
- Do NOT run git add, git commit, git push, git stash, git reset or git checkout. Leave every change uncommitted; the author commits.
- One bounded task per prompt. A defect or opportunity outside scope goes under "Findings outside scope" in the report; do not fix it.
- A gate that cannot fail is decoration: show the failing branch of every check you touch.
- This phase collects NOTHING. Do not run run_matrix.py, do not create or write anything under experiments/results/, do not start or stop any container. Do not use --plan-only.
- Environment: WSL Ubuntu, ~/aep. If something cannot run, try the obvious fix once, then write BLOCKED with the exact error.

# Phase <N> - N1.4b-1: register the N1 results root with the pre-registration order gate (no collection)

## Read first
- scripts/check_prereg_order.py (all) and the tests that cover it (grep tests/ for check_prereg_order)
- reports/phase-report-58-n1-prediction-2026-12-15.md (section 6, the exact collection command, and section 7)
- docs/25-collection-tooling-rules.md (the rules that mention pre-registration or the results root)
- how existing results roots are listed in EXPECTED in scripts/check_prereg_order.py, and which prediction file each points at

## Context
The N1 prediction file is committed (commit bb44175 on branch phase-58-n1-experiment). Before the first data commit, the results root for the N1 collection has to be registered in EXPECTED in scripts/check_prereg_order.py, pointing at that prediction file, otherwise the check will fail when the data is committed. The results root name is fixed now as: experiments/results/n1-negative-only-2026-12-15

## Bounds
- In scope: scripts/check_prereg_order.py (add the one EXPECTED entry, nothing else), its test file (add a test for the new entry), prompts/, reports/.
- Out of scope: everything else, including aep_core/, experiments/, formal/, paper/, and any existing EXPECTED entry or exemption.

## Steps
1. Find the next unused phase number <N>. Save this prompt verbatim to prompts/phase-<N>-n1-collect-prereg-2026-12-15.md. Do not commit it.
2. Add the single EXPECTED entry for experiments/results/n1-negative-only-2026-12-15, pointing at reports/phase-report-58-n1-prediction-2026-12-15.md, in exactly the form the existing entries use.
3. Add a test that fails if the entry is removed or points at a different file, and show that it fails when you remove the entry temporarily (then restore it and show it passes).
4. Run uv run --frozen python scripts/check_prereg_order.py and paste the raw output. Expected: the new root is recognised, there is no data yet, and the order check passes for it. The known pre-existing failures about history rewritten under reports/phase-report-9-prediction-2026-08-21.md and reports/phase-report-ws6-prediction-corrected-2026-09-08.md are NOT yours: record them under "Findings outside scope" and do not touch them.
5. Show that the gate can fail for this root: in a throwaway copy or temporary git repository (never in this repository's history), create a data file under the new root committed BEFORE the prediction file, and show that check_prereg_order reports it. Paste the output. Remove the throwaway afterwards.
6. Confirm and paste: ls experiments/results/ shows no n1-negative-only-2026-12-15 directory; git status --short shows only the in-scope files.

## Acceptance criteria
- One EXPECTED entry added, with a test that fails without it.
- The gate demonstrably fails when data precedes the prediction (step 5) and passes for the real tree (step 4), apart from the two known pre-existing failures.
- No directory for the results root exists; no collection ran; no git command that writes was run.

## Report
reports/phase-report-<N>-n1-collect-prereg-2026-12-15.md: Asked / Done / Not done and why / Findings outside scope / Raw outputs / Environment. In chat, at most 4 lines: what was added, the step-4 verdict, the step-5 verdict, and the list of files created or modified.
