STANDING RULES (docs/26-journal-readiness-direction.md section 3; they apply to everything below)
- Do NOT run git add, git commit, git push, git stash, git reset, git checkout or git switch. Leave every change uncommitted; the author commits.
- Do not modify anything under paper/, experiments/, aep_core/, formal/ or experiments/results/**. Do not touch the untracked file reports/phase-report-63-n5-pilot-prediction-2026-12-16.md.
- One bounded task per prompt. A defect outside scope goes under "Findings outside scope".
- A gate that cannot fail is decoration: show every new or changed check failing on a broken input.
- Every measured number stays a macro; never type one.
- Never print or write any API key or token.
- Environment: WSL Ubuntu, ~/aep, branch phase-75-icml-impact (from phase-74-icml-figures).

# Phase <N> - ICML-8: the impact statement

## Read first
- docs/41-icml-2027-paper-plan.md (the row about the impact statement and the page limit), docs/42-icml-build.md
- paper-icml/main.tex and icml2027.sty / any template example text that mentions the impact statement, its placement and whether it counts toward the page limit
- paper-icml/sections/08-threats.tex and 03/04/06 (limits and non-claims already stated), reports/phase-report-61-n1-results-2026-12-16.md

## Context
ICML requires a short statement of the impact of the work, placed according to the template. Main text is 7.97 pages (normal) and 7.93 (anonymous) against the limit of 8, so a statement that counts toward the limit needs room. This phase writes only the impact statement; any other item listed for the same phase in docs/41 is out of scope here.

## Bounds
- In scope: the impact statement in paper-icml/main.tex (or the place the template requires), paper-icml/sections/*.tex and appendix.tex only for making room, the page gate configuration if the template excludes the statement from the count (with the rule cited from the template or the call for papers), tests, docs/42-icml-build.md, prompts/, reports/.
- Out of scope: new claims or numbers, related work, abstract and introduction, refs.bib, any other statement or section.

## Steps
1. Find the next unused phase number <N>. Save this prompt verbatim to prompts/phase-<N>-icml-impact-2026-12-16.md. Do not commit it.
2. Establish from the template files and docs/41 (and, if reachable, the official ICML 2027 call for papers) where the statement goes, its required heading, and whether it counts toward the 8 pages. Quote the rule with its source in the report. If you cannot establish it, say so and treat it as counting.
3. Write the statement, specific to this paper and honest, no more than about 150 words unless the template says otherwise. Content: the intended benefit (fewer duplicated or silently lost side effects when automated callers use legacy APIs without idempotency keys); the risks and limits stated in the paper: fail-closed declared ambiguity can delay or block legitimate operations; a refutation made under stale reads or a violated assumption (S0-S5) would authorise a duplicate, which for payments or messages means real financial or communication harm if deployed carelessly; evidence is from mock endpoints only; no deployment claim. Do not use the template's generic boilerplate sentence as the whole statement. No numbers that are not macros; avoid numbers entirely if possible.
4. Insert it. If it counts toward the 8 pages, make room by moving the least necessary blocks to the appendix with pointers (nothing deleted), and list them. If the template excludes it from the count, configure the page gate accordingly and show it still fails when the body exceeds 8 pages.
5. Build both versions (switch false): bash scripts/build_icml_paper.sh and bash scripts/build_icml_paper.sh --anonymous. Both exit 0 with every gate passing (page, language, anonymity, repo-path, prose-number), no undefined references. Report total pages and main-text pages, and render the page holding the statement to an image and check it visually.
6. Run the targeted tests with -q -ra (zero failures, justify any skip), then the full suite with the CI command; known pre-existing failures: test_the_corpus_is_not_empty, three tests in test_b5_collect_contract, flaky test_cumulative_counter tests. Any other failure is yours.

## Acceptance criteria
- A paper-specific statement is in the PDF at the place the template requires; the page gate reflects the rule found; both builds exit 0 with every gate passing; only in-scope files changed; no git write command was run.

## Report
reports/phase-report-<N>-icml-impact-2026-12-16.md: Asked / Done / Not done and why / Findings outside scope / Rule and source / Moved blocks / Raw outputs / Environment. In chat, at most 6 lines: the rule found and its source, statement length, main-text pages after, blocks moved, gate results, test counts, any BLOCKED item, exact list of files created or modified.
