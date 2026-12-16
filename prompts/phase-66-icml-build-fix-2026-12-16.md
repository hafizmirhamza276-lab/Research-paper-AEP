STANDING RULES (docs/26-journal-readiness-direction.md section 3; they apply to everything below)
- Do NOT run git add, git commit, git push, git stash, git reset, git checkout or git switch. Leave every change uncommitted; the author commits.
- Do not modify anything under paper/, experiments/results/**, aep_core/, experiments/ or formal/. Never hand-edit paper/generated/*.tex. Do not touch the untracked file reports/phase-report-63-n5-pilot-prediction-2026-12-16.md. No prose or content changes to the paper.
- One bounded task per prompt. A defect outside scope goes under "Findings outside scope".
- A gate that cannot fail is decoration: show every changed check failing on a broken input.
- Environment: WSL Ubuntu, ~/aep, branch phase-65-icml-port. TeX Live is now installed (pdflatex, bibtex).

# Phase <N> - ICML-3b: fix the ICML build script, make the real-build tests pass

## Read first
- reports/phase-report-65-icml-port-2026-12-16.md, docs/42-icml-build.md, scripts/build_icml_paper.sh, scripts/check_icml_anonymity.py, tests/test_icml_anonymity.py, tests/test_check_paper_numbers_icml.py, paper-icml/main.tex
- How the IEEE build (scripts/build_paper.sh) reports LaTeX failures and how .gitignore treats build artefacts under paper/

## Context
The first real build failed silently: scripts/build_icml_paper.sh exited with status 2 and printed nothing, and the two real-build tests failed. The author found the cause by hand: main.tex inputs generated/numbers.tex, so the TeX search path must contain paper/ (so that paper/generated/numbers.tex resolves); the script's TEXINPUTS does not. With TEXINPUTS=".:../paper:" run from paper-icml/, a manual build produces a 37-page US-letter PDF with no undefined references after the second pass; remaining warnings are the T1/ptm/m/scit font shape and an empty year in the bib entry richardson-transactional-outbox. The author's manual run also left build artefacts (main.aux, main.log, main.bbl, main.blg, main.out, main.pdf and similar) inside paper-icml/.

## Bounds
- In scope: scripts/build_icml_paper.sh, scripts/check_icml_anonymity.py and the two test files only if needed, .gitignore (build artefact patterns for paper-icml/ only), docs/42-icml-build.md, reports/, prompts/.
- Out of scope: everything else, including paper-icml/sections content and refs.bib content (record the empty-year entry under Findings outside scope; do not fix it).

## Steps
1. Find the next unused phase number <N>. Save this prompt verbatim to prompts/phase-<N>-icml-build-fix-2026-12-16.md. Do not commit it.
2. Fix TEXINPUTS in the script so the build resolves generated/numbers.tex and the figures from paper/, still without copying anything into paper-icml/.
3. Make failures loud: when pdflatex or bibtex fails, the script must print the first LaTeX errors (lines starting with "!") and the path of the retained log, and exit non-zero. Show the old silent behaviour is gone by deliberately breaking an \input in a scratch copy and showing the error is printed.
4. Remove the author's stray artefacts from paper-icml/ (aux, log, bbl, blg, out, toc, pdf and similar; keep only source files) and add .gitignore patterns so paper-icml/ build artefacts and the built PDFs are not tracked; follow whatever convention paper/ uses for its PDFs, and state it.
5. Run bash scripts/build_icml_paper.sh and bash scripts/build_icml_paper.sh --anonymous. Report for each: exit status, total pages, file size, page size, undefined references or citations (must be none), all remaining warnings. Also report how many pages precede the "% ICML-APPENDIX-STARTS-HERE" marker (the main-text page count, which is the number the 8-page limit applies to; the references must be placed so the report says clearly where they fall).
6. Run the anonymity gate on both PDFs: the anonymous PDF must pass and the non-anonymous one must fail. Run uv run --frozen pytest tests/test_icml_anonymity.py tests/test_check_paper_numbers_icml.py -q -ra and show zero skips and zero failures.
7. Run the full suite with the CI command and paste the counts. Known pre-existing failures: tests/test_scripted_plan_is_frozen.py::test_the_corpus_is_not_empty, three tests in test_b5_collect_contract (missing temporalio), and a flaky test_cumulative_counter test; any other failure is yours.

## Acceptance criteria
- Both builds succeed with no undefined references or citations; the anonymity tests pass with zero skips; the numbers gate works on paper-icml/.
- A deliberately broken build prints its LaTeX error.
- git status --short lists only in-scope files and no build artefacts; paper/ untouched; no git command that writes was run.

## Report
reports/phase-report-<N>-icml-build-fix-2026-12-16.md: Asked / Done / Not done and why / Findings outside scope / Raw outputs / Environment. In chat, at most 6 lines: the cause and fix, total pages and main-text pages before the appendix marker, the anonymity result, the test counts, any BLOCKED item, and the exact list of files created or modified.
