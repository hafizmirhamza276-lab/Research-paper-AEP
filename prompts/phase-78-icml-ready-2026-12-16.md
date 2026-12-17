STANDING RULES (docs/26-journal-readiness-direction.md section 3; they apply to everything below)
- Do NOT run git add, git commit, git push, git stash, git reset, git checkout or git switch. Read-only git commands (ls-files, status, diff, log, rev-parse) are allowed. Leave every change uncommitted; the author commits.
- Do not modify anything under paper/, experiments/, aep_core/, formal/ or experiments/results/**, and do not edit paper-icml text. Do not touch the untracked file reports/phase-report-63-n5-pilot-prediction-2026-12-16.md.
- One bounded task per prompt. A defect outside scope goes under "Findings outside scope".
- A gate that cannot fail is decoration: show every new check failing on a broken input.
- Never print or write any API key or token.
- Environment: WSL Ubuntu, ~/aep, branch phase-78-icml-ready (from phase-77-icml-supplement).

# Phase <N> - ICML-11: submission readiness check and OpenReview metadata

## Read first
- docs/41-icml-2027-paper-plan.md (every requirement row F1-F6, A1-A4, DS, C1, SQ, FE, OR, RP, AR and the dates), docs/42-icml-build.md, docs/43-icml-supplement.md
- scripts/build_icml_paper.sh and every gate it calls; scripts/build_anonymous_supplement.sh and scripts/check_anonymous_supplement.py; paper-icml/main.tex (title, abstract, keywords, the contribution-type options if present)

## Context
Version A of the ICML paper (no agent study) is built, gated and has an anonymous supplement. Before the author submits, one command must tell whether the submission package is ready and why not, and the OpenReview form fields must be produced from the paper itself so that they cannot drift from the PDF. Dates from docs/41: OpenReview account recommended by 2026-12-31; abstract deadline 2027-01-14 23:59 AoE; full paper 2027-01-22; fee deadline as in docs/41.

## Bounds
- In scope: new script(s) (for example scripts/check_icml_submission_ready.sh and scripts/make_openreview_metadata.py), tests, docs (a short docs/44-icml-submission-checklist.md that maps each docs/41 requirement row to the check that covers it, or to "author action" with the instruction), prompts/, reports/. Outputs go under .scratch/ (ignored).
- Out of scope: any paper text change, uploading anything, contacting any site except to read the ICML call for papers pages if you need to verify a rule (say which page you read). Do not use the papercheck service; the author does that himself.

## Steps
1. Find the next unused phase number <N>. Save this prompt verbatim to prompts/phase-<N>-icml-ready-2026-12-16.md. Do not commit it.
2. Readiness script. Run, in order, and print a PASS/FAIL line for each, exiting non-zero if any fails: both PDF builds (normal and anonymous); the page gate; every existing gate; PDF properties of main-anon.pdf (US letter page size, file size under the limit in docs/41, all fonts embedded and no Type 3 font if the template or call forbids it, total page count, page where the references start, PDF metadata anonymous, the anonymous byline present); no leftover markers in the sources or the PDF text (TODO, FIXME, AUTHOR, placeholder, "??" from unresolved references); no undefined citation or reference; the supplement built from the current HEAD passes the audit and its hash is printed; the working tree state: read-only git status and rev-parse; FAIL if tracked files under paper-icml, scripts, formal or aep_core are modified or if the supplement/PDF were built from a different commit than HEAD, and print the commit hash used so the author can see what was checked.
3. OpenReview metadata from the paper: produce .scratch/openreview-metadata.txt with the title, the abstract as plain text (macros expanded to their generated values, no LaTeX commands, within the form's character limit; state the limit and its source), keywords, and a TL;DR line if the form has one (write it only from the paper's own contribution list; no new claims). List the contribution-type options from docs/41 or the call for papers WITHOUT choosing one; mark it "author decision". Add a check that the plain-text abstract equals the abstract in the PDF text after whitespace normalisation, failing when they differ, and show it failing on a changed scratch copy. Also report the abstract word count.
4. Show each new check failing on a broken input (for example a scratch PDF copy with an embedded identifier, a leftover TODO in a scratch source, a changed abstract, a dirty tree), without touching the real files.
5. Write docs/44-icml-submission-checklist.md: one row per requirement in docs/41 with the covering check or the author's own action (OpenReview account, institutional e-mail, papercheck.icml.cc upload and the 5-letter code, the contribution type, entering title and abstract by 2027-01-14, uploading the PDF and the supplement by 2027-01-22, the fee). Write the author actions as plain steps with the dates. Do not mention the author's decisions about other items.
6. Run the readiness script end to end on the current tree and paste its full output in the report. If it fails because the new files are uncommitted, say exactly which check and why, and show a second run's result after you remove that cause only in a scratch copy of the tree, not in the real tree.
7. Run the targeted tests with -q -ra (zero failures, justify any skip), then the full suite with the CI command; known pre-existing failures: test_the_corpus_is_not_empty, three tests in test_b5_collect_contract, flaky test_cumulative_counter tests. Any other failure is yours.

## Acceptance criteria
- One command reports the readiness of the Version A submission with a PASS/FAIL per check and the commit it checked; each check fails on a broken input; the OpenReview metadata file matches the PDF abstract; the checklist maps every requirement row; only in-scope files changed; no git write command was run.

## Report
reports/phase-report-<N>-icml-ready-2026-12-16.md: Asked / Done / Not done and why / Findings outside scope / Checklist mapping / Raw outputs / Environment. In chat, at most 6 lines: result of the readiness run (which checks pass or fail), PDF facts (pages, main-text pages, size, fonts), abstract word and character counts, author-action items with dates, test counts, any BLOCKED item, exact list of files created or modified.
