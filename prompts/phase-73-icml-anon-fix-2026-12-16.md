STANDING RULES (docs/26-journal-readiness-direction.md section 3; they apply to everything below)
- Do NOT run git add, git commit, git push, git stash, git reset, git checkout or git switch. Leave every change uncommitted; the author commits.
- Do not modify anything under paper/, experiments/, aep_core/, formal/ or experiments/results/**. Do not touch the untracked file reports/phase-report-63-n5-pilot-prediction-2026-12-16.md. No wording changes to paper-icml/sections and no refs.bib changes.
- One bounded task per prompt. A defect outside scope goes under "Findings outside scope".
- A gate that cannot fail is decoration: show every changed check failing on a broken input.
- Never print or write any API key or token.
- Environment: WSL Ubuntu, ~/aep, branch phase-73-icml-anon-fix (from phase-72-icml-compress).

# Phase <N> - ICML-6b: make the anonymous build pass (repo-path gate false positive)

## Read first
- reports/phase-report-72-icml-compress-2026-12-16.md (the BLOCKED item), docs/42-icml-build.md, scripts/build_icml_paper.sh
- The script that implements the "repository paths" gate (find it from build_icml_paper.sh), its tests, and tests/test_icml_anonymity.py (test_real_anonymous_build_names_nobody)

## Context
bash scripts/build_icml_paper.sh --anonymous exits 1 because the repository-path gate flags "docs/latest/operate/oss_and_stack/", which is half of a cited redis.io URL that pdftotext splits across two lines in the compressed layout. main-anon.pdf is therefore still the old 41-page file and the test test_real_anonymous_build_names_nobody fails. The anonymous PDF is the file that will be submitted, so this must be fixed.

## Bounds
- In scope: the repo-path gate script and its tests, scripts/build_icml_paper.sh (only if needed), docs/42-icml-build.md, prompts/, reports/.
- Out of scope: paper-icml text and refs.bib (a URL must not be shortened or moved to dodge the gate), every other gate.

## Steps
1. Find the next unused phase number <N>. Save this prompt verbatim to prompts/phase-<N>-icml-anon-fix-2026-12-16.md. Do not commit it.
2. Reproduce the failure and show the exact text the gate sees around the hit.
3. Fix the gate so that text belonging to a URL is not treated as a repository path, including when the URL is wrapped across lines or hyphenated in the PDF text (rejoin wrapped URL fragments before matching, or match by the URL's scheme and host). Keep detecting real repository paths in prose: the gate must still fail on a path such as docs/41-icml-2027-paper-plan.md, experiments/results/, scripts/ or reports/phase-report-..., and on the repository slug and the GitHub organisation, in prose and also inside a URL whose host is github.com (an identifying repository link must still fail).
4. Add tests: a wrapped redis.io URL passes; each real path example above fails; a github.com URL naming the repository or the organisation fails. Show the gate failing on a scratch PDF or text that contains a real path and passing on the real anonymous PDF.
5. Run bash scripts/build_icml_paper.sh --anonymous and bash scripts/build_icml_paper.sh: both exit 0 with every gate passing, main-anon.pdf and main.pdf promoted. Report total pages and main-text pages for both (the page gate must pass for the anonymous PDF too) and show that the anonymous PDF's text contains no author name, affiliation or repository identifier (reuse the anonymity gate output).
6. Run the targeted tests with -q -ra (zero failures, justify any skip), then the full suite with the CI command; known pre-existing failures: test_the_corpus_is_not_empty, three tests in test_b5_collect_contract, flaky test_cumulative_counter tests. Any other failure is yours.

## Acceptance criteria
- The anonymous build exits 0 and promotes main-anon.pdf at 8 main-text pages or fewer; test_real_anonymous_build_names_nobody passes.
- The gate still fails on every real-path and identifying-URL example; only in-scope files changed; no git write command was run.

## Report
reports/phase-report-<N>-icml-anon-fix-2026-12-16.md: Asked / Done / Not done and why / Findings outside scope / Raw outputs / Environment. In chat, at most 6 lines: cause and fix, both builds' exit status and page numbers, anonymity result, test counts, any BLOCKED item, exact list of files created or modified.
