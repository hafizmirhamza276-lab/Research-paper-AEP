STANDING RULES (docs/26-journal-readiness-direction.md section 3; they apply to everything below)
- Do NOT run git add, git commit, git push, git stash, git reset, git checkout or git switch. Read-only git commands (ls-files, status, diff, log, rev-parse) are allowed. Leave every change uncommitted; the author commits.
- Do not modify anything under paper/, experiments/, aep_core/, formal/ or experiments/results/**, and do not change the wording of paper-icml. Do not touch the untracked file reports/phase-report-63-n5-pilot-prediction-2026-12-16.md.
- One bounded task per prompt. A defect outside scope goes under "Findings outside scope".
- A gate that cannot fail is decoration: show every changed check failing on a broken input.
- Every figure value comes from the frozen data through the script; never typed by hand.
- Never print or write any API key or token.
- Environment: WSL Ubuntu, ~/aep, branch phase-79-icml-fonts (from phase-78-icml-ready).

# Phase <N> - ICML-11b: embed all fonts in the N1 outcomes figure

## Read first
- reports/phase-report-78-icml-ready-2026-12-16.md (checks 04c and 04d, the font findings), scripts/check_icml_submission_ready.sh
- scripts/gen_n1_outcomes_figure.py, scripts/check_n1_figure_matches_macros.py, tests/test_gen_n1_outcomes_figure.py, paper-icml/figures/n1-outcomes.pdf and n1-outcomes.data.json
- docs/41-icml-2027-paper-plan.md (the font and PDF requirement rows), docs/42-icml-build.md

## Context
The readiness check fails on the anonymous PDF for two reasons, both from paper-icml/figures/n1-outcomes.pdf (made with matplotlib): four Type 3 fonts (DejaVuSans variants) and one Type 1 Times-Roman font that is not embedded. Submission PDFs must have every font embedded and, per the requirement rows, no Type 3 font.

## Bounds
- In scope: scripts/gen_n1_outcomes_figure.py, the committed figure PDF it writes (only through the script), the figure's tests, scripts/check_icml_submission_ready.sh only if a check is wrong (not to weaken it), docs, prompts/, reports/.
- Out of scope: the figure's data, values, layout and caption wording; other figures; any paper text.

## Steps
1. Find the next unused phase number <N>. Save this prompt verbatim to prompts/phase-<N>-icml-fonts-2026-12-17.md. Do not commit it.
2. Reproduce: run pdffonts on paper-icml/figures/n1-outcomes.pdf and on main-anon.pdf and show which entries are Type 3 or not embedded, and which come from the figure and which (if any) from the LaTeX run.
3. Fix in the script: make matplotlib embed TrueType (Type 42) fonts instead of Type 3, and make sure no standard-14 font is referenced without embedding (for example do not use the core-font mode; choose an installed serif font that matplotlib can embed and that looks close to the paper's body font, and say which). Keep the figure's size, data, labels and layout unchanged. Make the output deterministic (no creation date or other varying metadata): two runs must give byte-identical PDFs; show it.
4. Show before and after images of the figure (render to PNG and view them) and describe any visible difference; there should be none beyond the font shape.
5. Rebuild both ICML PDFs (bash scripts/build_icml_paper.sh and --anonymous): exit 0, every gate passing, the main-text page count unchanged within rounding. Run pdffonts on both PDFs: every font embedded, no Type 3. Show the font check failing on the old figure PDF (use a scratch copy of the old file) and passing on the new one.
6. Run scripts/check_icml_submission_ready.sh and report every line. Expect the working-tree check to complain about the uncommitted figure PDF until the author commits; if it does, say exactly that, and do not change the check.
7. Run the targeted tests with -q -ra (zero failures, justify any skip), then the full suite with the CI command; known pre-existing failures: test_the_corpus_is_not_empty, three tests in test_b5_collect_contract, flaky test_cumulative_counter tests. Any other failure is yours.

## Acceptance criteria
- pdffonts on main-anon.pdf and main.pdf shows every font embedded and no Type 3; the figure PDF is deterministic; its values still match numbers-n1.tex (the existing agreement check passes); both builds exit 0 with every gate passing; only in-scope files changed; no git write command was run.

## Report
reports/phase-report-<N>-icml-fonts-2026-12-17.md: Asked / Done / Not done and why / Findings outside scope / Raw outputs (pdffonts before and after) / Environment. In chat, at most 6 lines: the cause, the fix and the font used, pdffonts result for both PDFs, determinism result, readiness run result, main-text pages, test counts, any BLOCKED item, exact list of files created or modified.
