STANDING RULES (docs/26-journal-readiness-direction.md section 3; they apply to everything below)
- Do NOT run git add, git commit, git push, git stash, git reset, git checkout or git switch. Leave every change uncommitted; the author commits.
- Do not modify anything under paper/ (the IEEE tree stays exactly as it is), experiments/results/**, aep_core/, experiments/ or formal/. Never hand-edit paper/generated/*.tex. Do not touch the untracked file reports/phase-report-63-n5-pilot-prediction-2026-12-16.md.
- No prose or content changes to the paper in this phase: this is a mechanical port. Compression, new sections and new figures are later phases.
- One bounded task per prompt. A defect or opportunity outside scope goes under "Findings outside scope".
- A gate that cannot fail is decoration: every new check must be shown to fail on a deliberately broken input.
- If TeX Live is missing, write BLOCKED with the exact apt command the author must run; do not run sudo yourself.
- Environment: WSL Ubuntu, ~/aep, branch phase-65-icml-port.

# Phase <N> - ICML-3: port the manuscript to the ICML 2027 template (mechanical, no content changes)

## Read first
- docs/41-icml-2027-paper-plan.md (all; especially the requirements table rows F1-F6 and A1-A4, section 1.1 on the document class, anonymity check, numbers gate and page-count gate, and the Phase 65 entry in the task list)
- paper/main.tex (all, especially the author block and the anonymous-build constructs around lines 115-220), paper/sections/*.tex, paper/supplementary.tex, paper/refs.bib
- scripts/build_paper.sh (all), scripts/check_no_ai_language.py, scripts/check_paper_numbers.py and its tests, scripts/check_no_repo_paths.py, scripts/paper_tables.py (how generated macros reach the paper), and the anonymity tests (grep tests/ for anonymous)
- The official ICML 2027 author instructions on icml.cc (find the page by search) and the official icml2027 LaTeX package and example paper it links to

## Context
The paper is moving from IEEEtran to the official icml2027 class. The plan chose a fresh paper-icml/ tree with its own main.tex rather than editing the IEEE tree. Section files are copied into paper-icml/sections/ as the starting point (later phases edit them there; the IEEE tree must not be disturbed). Numbers must keep coming from the one generated source, never from copies.

## Bounds
- In scope: a new paper-icml/ tree, scripts/build_icml_paper.sh, the ICML-specific anonymizer, small documented changes to scripts/check_paper_numbers.py so it can be pointed at either tree (with tests), new tests, docs/<next free number>-icml-build.md, reports/, prompts/.
- Out of scope: paper/, all content edits, the 8-page compression, new figures, the impact statement and any other new sections.

## Steps
1. Find the next unused phase number <N>. Save this prompt verbatim to prompts/phase-<N>-icml-port-2026-12-16.md. Do not commit it.
2. Fetch the official ICML 2027 style package from the official link on the author-instructions page. Record URL, retrieval date and SHA256 of the archive in docs/<next>-icml-build.md. Place the unmodified style files in paper-icml/. Never edit them.
3. Write paper-icml/main.tex with the icml2027 class: title, author and affiliation macros (icmlauthor, icmlaffiliation, icmlcorrespondingauthor as the template defines), the abstract, and \input of the copied section files in paper-icml/sections/. Use the submission option, never [accepted]. Make the main text and the appendix boundary machine-readable with a single line "% ICML-APPENDIX-STARTS-HERE" placed where the appendix will start (put the existing supplementary content after it, inside the same PDF, since the plan prefers folding it into the appendix). Do not rewrite prose; replace only IEEE-specific commands that do not compile, listing each replacement in the report.
4. Numbers: the ICML tree must read the same generated macros as the IEEE tree (reference paper/generated/ by path; do not copy it). Make scripts/check_paper_numbers.py accept a tree root argument and keep its default behaviour for paper/ unchanged; add tests including one that fails when a number in paper-icml/ disagrees with the generated source.
5. Build script scripts/build_icml_paper.sh: a normal build and an --anonymous build, both into a scratch or build directory (not into paper/), running the same AI-language gate and path gate the IEEE build runs. The anonymous build must name nobody: author name, affiliation, email, ORCID, GitHub URL, DOI and PDF metadata. Reuse the existing anonymizer logic where it applies and extend it for the ICML author macros and the affiliations call.
6. Anonymity regression test: a test that builds the anonymous PDF and fails if the author's name, the affiliation or the repository owner name appears anywhere in its text or metadata; show it failing on a deliberately non-anonymous build (rule 13).
7. Build both PDFs. Report: page count of the ported paper (expected about 24 to 25 in the new style; the compression is a later phase), all LaTeX errors and warnings, every undefined reference or citation (there must be none), the file size, and the letter paper size (pdfinfo).
8. Prove the IEEE tree is untouched: git status --short lists nothing under paper/; and, if the IEEE build runs cleanly here, its page count is the same as before.
9. Run the relevant tests and the full suite with the CI command (uv run --frozen pytest -q -ra --strict-markers --cov=aep_core --cov-fail-under=90). Known pre-existing failures: tests/test_scripted_plan_is_frozen.py::test_the_corpus_is_not_empty, three tests in test_b5_collect_contract (missing temporalio), and a flaky test_cumulative_counter test; any other failure is yours.

## Acceptance criteria
- The ICML normal and anonymous builds produce PDFs with no undefined references or citations; the anonymity regression passes on the real build and fails on the deliberately non-anonymous one.
- check_paper_numbers.py works on both trees and fails on a deliberately wrong number in paper-icml/.
- paper/ is untouched; no prose changed; the appendix marker is present exactly once.
- git status --short lists only in-scope files; no git command that writes was run.

## Report
reports/phase-report-<N>-icml-port-2026-12-16.md: Asked / Done / Not done and why / Findings outside scope / Raw outputs / Environment. In chat, at most 6 lines: the page count and size of the ported PDF, the anonymity result, the numbers-gate result, any BLOCKED item (TeX missing, template fetch failed), the test counts, and the exact list of files created or modified.
