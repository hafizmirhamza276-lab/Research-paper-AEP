STANDING RULES (docs/26-journal-readiness-direction.md section 3; they apply to everything below)
- Do NOT run git add, git commit, git push, git stash, git reset, git checkout or git switch. Read-only git commands (ls-files, check-ignore, status, diff, log) are allowed. Leave every change uncommitted; the author commits.
- Do not modify tracked files outside the scope below: nothing under paper/ (the IEEE tree), experiments/, aep_core/, formal/ or experiments/results/**; all packaging happens on COPIES. Do not touch the untracked file reports/phase-report-63-n5-pilot-prediction-2026-12-16.md.
- One bounded task per prompt. A defect outside scope goes under "Findings outside scope".
- A gate that cannot fail is decoration: show every new check failing on a broken input.
- Never print or write any API key or token.
- Environment: WSL Ubuntu, ~/aep, branch phase-77-icml-supplement (from phase-76-icml-related).

# Phase <N> - ICML-10: anonymous supplementary package and identifier audit

## Read first
- docs/41-icml-2027-paper-plan.md (the reproducibility and supplementary-material rows, size limits, anonymity rows), docs/42-icml-build.md
- paper-icml/main.tex (the non-anonymous author settings and \artifacturl), paper-icml/sections/09-artifact.tex, scripts/check_icml_anonymity.py and scripts/check_no_repo_paths.py (the identifier sources they derive)
- The repository root listing (git ls-files at depth 1-2), pyproject.toml, LICENSE, README, CITATION and CI files, docs/29-archive-deposit.md, the frozen N1 files under experiments/results/n1-negative-only-2026-12-15/ (sizes only)

## Context
ICML reviewers get an anonymous PDF and may get supplementary material. The repository contains the author's name, institution, GitHub handle, host name and user name, internal planning documents and working reports. This phase builds, by script and from tracked files only, an anonymous supplementary zip that lets a reviewer inspect the code, the formal model and the frozen N1 numbers, and re-generate the paper's generated macros, with no identifying string anywhere in it.

## Bounds
- In scope: new scripts (for example scripts/build_anonymous_supplement.sh and scripts/check_anonymous_supplement.py), a template for the package README written for reviewers, tests, docs/42-icml-build.md (or a new docs file for the supplement), prompts/, reports/. Output goes under .scratch/ (ignored); add an ignore rule if needed.
- Out of scope: editing any existing tracked file other than docs, rewriting git history, uploading anything anywhere, the N5 agent code (exclude experiments/agent by default; provide a flag to include it for the later Version B), the paper text (record in Findings what the anonymous PDF says about the artifact; do not change it).

## Steps
1. Find the next unused phase number <N>. Save this prompt verbatim to prompts/phase-<N>-icml-supplement-2026-12-16.md. Do not commit it.
2. Inventory: list tracked files by top-level area with sizes; decide an explicit INCLUDE list (aep_core, the experiment harness and scripts needed to regenerate the macros and figures, formal/ with the TLA+ model and configurations, tests that run without Redis, paper-icml sources with paper/generated and paper/figures only as needed to rebuild the paper, the frozen N1 analysis and manifest files small enough to ship, pyproject and lock file) and an explicit EXCLUDE list (.git, prompts/, reports/, docs/ except what you justify, PAPER_ROADMAP, the IEEE paper sources, CI files, raw run directories, large archives, anything not needed). Justify each decision in the report. Respect the size limit found in docs/41; if none, keep the zip under 50 MB and say so.
3. Build script: create the package from tracked files only (git ls-files), copy to a scratch directory, anonymise the COPY (author field in pyproject, license holder, any README or header naming the author or repository, absolute paths, host and user names), write a reviewer README (what is in the package, how to re-generate the macros and the figures, how to run the TLA+ model if TLC is available, how to run the tests that need no Redis, an honest note that raw run directories are not included and why), and zip it deterministically (fixed timestamps and permissions, sorted entries). Two builds must give identical hashes; show it.
4. Audit gate scripts/check_anonymous_supplement.py: take the identifier list from the same source the PDF anonymity gate uses (author name, institution, GitHub handle and organisation, repository slug, e-mail addresses) plus host name A300704, user name demo_account, home paths, the string github.com, and also scan zip metadata (entry names, comments, extra fields), text files, and, where possible, the contents of binary or compressed files you ship. Exit non-zero with file and match for every hit. Allow nothing silently: every exemption must be a named entry with a reason (the same discipline as the PDF gate; for example a cited third party who shares a surname).
5. Show the gate failing on a scratch package with an injected identifier in (a) a text file, (b) a file name, (c) the zip comment, and passing on the real package.
6. Smoke test of the package: unzip into a scratch directory outside the repository, create a fresh environment as the reviewer README says, run the documented regeneration of the macros and show the generated file is identical to the one shipped, and run the documented Redis-free tests. Report what ran and what did not (for example if TLC is not available, say so).
7. Run the PDF anonymity checks again on main-anon.pdf and report whether the artifact sentence in the paper matches what the package offers (for example "supplementary material" versus a URL); do not change the paper.
8. Run the targeted tests with -q -ra (zero failures, justify any skip), then the full suite with the CI command; known pre-existing failures: test_the_corpus_is_not_empty, three tests in test_b5_collect_contract, flaky test_cumulative_counter tests. Any other failure is yours.

## Acceptance criteria
- A reproducible deterministic zip is built from tracked files; the audit gate finds no identifier in it and fails on each injected one; the smoke test regenerates the macros identically; only in-scope files changed and no tracked file outside docs was modified; no git write command was run.

## Report
reports/phase-report-<N>-icml-supplement-2026-12-16.md: Asked / Done / Not done and why / Findings outside scope / Inventory and decisions / Raw outputs / Environment. In chat, at most 6 lines: zip size and file count, hash stability, audit result and injected-identifier checks, smoke-test result, what the paper's artifact sentence says, test counts, any BLOCKED item, exact list of files created or modified.
