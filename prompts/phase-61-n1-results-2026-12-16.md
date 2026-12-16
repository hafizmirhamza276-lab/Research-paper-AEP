STANDING RULES (docs/26-journal-readiness-direction.md section 3; they apply to everything below)
- Do NOT run git add, git commit, git push, git stash, git reset or git checkout. Leave every change uncommitted; the author commits.
- The pre-registration (reports/phase-report-58-n1-prediction-2026-12-15.md) is locked. Never edit it. Analyse only in the pre-registered order; anything extra is labelled EXPLORATORY and is not a verdict.
- Do not modify or delete any run directory under the N1 results root. Do not start collection or any container. A verdict that contradicts the prediction would be reported as such; here all four came out NOT REFUTED and must be reported exactly as computed.
- One bounded task per prompt. A defect outside scope goes under "Findings outside scope". Do not edit paper/.
- Environment: WSL Ubuntu, ~/aep, on branch phase-61-n1-results. If something cannot run, try the obvious fix once, then write BLOCKED with the exact error.

# Phase <N> - N1.4b-3: freeze the N1 results, verify, and write the results report (no commits by you)

## Read first
- reports/phase-report-58-n1-prediction-2026-12-15.md (all) and reports/phase-report-58-n1-experiment-2026-12-15.md
- scripts/freeze_results.py, docs/29-archive-deposit.md (the raw-archive manifest), docs/25-collection-tooling-rules.md, docs/24-revision-backlog.md B15
- scripts/analyse_n1.py and the file ~/n1-analysis.txt (the analysis output already produced from the collected data, written by the author's shell)
- how earlier results roots are tracked in git (look at which paths under experiments/results/ are tracked versus ignored, and why), and the size of the N1 root

## Context
The N1 collection finished: 1 080 runs in experiments/results/n1-negative-only-2026-12-15, 9.94 h. The pre-registered analysis gave: H1 NOT REFUTED (0 unsound refutations, 0 undetected duplicates, 0 lost effects at q=0 over 180 runs), H2 NOT REFUTED (removed share 0.351 [0.338, 0.364], equal to the oracle removable fraction), H2' NOT REFUTED (rho=1/30: 0.136 [0.113, 0.158], bound 0.200), H3 NOT REFUTED (UNSOUND refutations 27 at q=0.1, 133 at q=0.5). The log of the collection is in ~/n1-collect.log~ (the trailing tilde is part of the file name). 94 runs printed agrees=False.

## Bounds
- In scope: the N1 results root (analysis/ outputs and freeze artefacts only, never the run data), scripts/ only if the freeze or manifest tooling needs a documented, tested option, the raw-archive manifest, reports/, prompts/.
- Out of scope: paper/, aep_core/, experiments/ code, the prediction file, every other results root.

## Steps
1. Find the next unused phase number <N>. Save this prompt verbatim to prompts/phase-<N>-n1-results-2026-12-16.md. Do not commit it.
2. Inventory (read-only): number of run directories (expect 1 080), total size, whether the root is git-ignored and which parts the repository tracks for earlier roots, any run directory without summary.json, and any file larger than 50 MB. If committing the data as the repository does for earlier roots would exceed GitHub limits, STOP and report options.
3. Re-run the pre-registered analysis from the data into a temporary location (not the results root) with the same seed and show that every verdict and the per-cell table are identical to ~/n1-analysis.txt. If anything differs, STOP: that is a finding.
4. Freeze with scripts/freeze_results.py ON LINUX per docs/29, verify SHA256SUMS, and extend the raw-archive manifest so every run directory is covered (B15: no unattested raw evidence). Paste the raw output.
5. Classify the 94 agrees=False runs: for each, its arm, q, rho and crash point, and whether it contains an UNSOUND refutation. State how many are in arm N at q>0 (expected by the pre-registration) and whether any lies elsewhere. Any run outside that set is a finding and must be explained from the run data.
6. Tooling checks from the pre-registration section 3: count runs with foreign_delivery_agrees = false, foreign-hook call failures, and runs with rho>0 and zero delivered increments outside before_intent_write. Report non-delivery per arm as a first-class number. Report coordinator_restarted_unexpectedly and settled=false runs by id.
7. Write reports/phase-report-<N>-n1-results-2026-12-16.md: the per-cell table, the four verdicts exactly as computed, the tooling checks, the step-5 classification, the host and environment block (machine, WSL kernel, Docker version, redis_storage_backing, AEP_HARNESS_SUSPEND_DISABLED and the power settings the author set on 2026-12-15), and a "Claims ledger" table with three columns: a claim the paper may make, the evidence cell it rests on, and the limit that must be stated next to it. Also a list of claims the data does NOT support (real endpoints, liveness with foreign writers, realised duplicates, endpoint-wide aggregates). Mark anything not pre-registered as EXPLORATORY.
8. Propose, do not execute, the git commit grouping for the author: the prompt first, then the data, then the freeze files and manifest, then the report, and the exact check_prereg_order command to run after the data commit.

## Acceptance criteria
- Verdicts reproduced identically from the data; SHA256SUMS verifies; manifest covers all 1 080 runs.
- The 94 runs are all accounted for, and the report says so with counts.
- The claims ledger exists and nothing in it exceeds what the data shows.
- No run data changed; no git command that writes was run; git status --short lists only in-scope paths.

## Report
Standard sections (Asked / Done / Not done and why / Findings outside scope / Raw outputs / Environment). In chat, at most 6 lines: the reproduction result, the freeze/manifest result, the 94-run classification in one line, the tooling-check result, any BLOCKED item, the proposed commit grouping.
