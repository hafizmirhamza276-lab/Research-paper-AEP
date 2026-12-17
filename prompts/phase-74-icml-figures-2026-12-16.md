STANDING RULES (docs/26-journal-readiness-direction.md section 3; they apply to everything below)
- Do NOT run git add, git commit, git push, git stash, git reset, git checkout or git switch. Leave every change uncommitted; the author commits.
- Do not modify anything under paper/ (except paper/generated/ through the repository's generator, and only if the figure data needs it), experiments/, aep_core/, formal/ or experiments/results/**. Do not touch the untracked file reports/phase-report-63-n5-pilot-prediction-2026-12-16.md.
- One bounded task per prompt. A defect outside scope goes under "Findings outside scope".
- A gate that cannot fail is decoration: show every new or changed check failing on a broken input.
- Every measured value shown in a figure or stated in a caption comes from the frozen data or a generated macro, through a script; never typed by hand.
- Never print or write any API key or token.
- Environment: WSL Ubuntu, ~/aep, branch phase-74-icml-figures (from phase-73-icml-anon-fix).

# Phase <N> - ICML-7: two figures for the ICML version (capability lattice, N1 outcomes)

## Read first
- docs/41-icml-2027-paper-plan.md (the figure items and the page budget), docs/42-icml-build.md
- reports/phase-report-72-icml-compress-2026-12-16.md (budget mapping and section lengths), reports/phase-report-61-n1-results-2026-12-16.md, paper/generated/numbers-n1.tex
- How the existing figures under paper/figures/ are produced and committed (script, data source, format) and how the ICML build reaches them
- paper-icml/sections/03-model.tex and 04-protocol.tex (the capability-class table and the recovery rule), paper-icml/sections/06-evaluation.tex (the N1 results)
- experiments/results/n1-negative-only-2026-12-15/analysis/n1-analysis.json (frozen, read only)

## Context
The main text is 7.89 pages against a limit of 8.0, so each figure must pay for its space: anything moved out of the body goes to the appendix with a pointer, nothing is deleted. Anonymity, the language gate and the prose-number gate apply to the figures' text as well.

## Bounds
- In scope: a figure script and its output files (follow the repository's convention for existing figures: location, whether outputs are committed, build reproducibility), paper-icml/sections/*.tex and appendix.tex (insert the figures, captions, pointers; move at most the blocks needed to make room), scripts/build_icml_paper.sh only if the build needs to find the figures, tests, docs/42-icml-build.md, prompts/, reports/.
- Out of scope: new claims or numbers, other wording changes, related work, the introduction and abstract, refs.bib, frozen results, Version B text.

## Steps
1. Find the next unused phase number <N>. Save this prompt verbatim to prompts/phase-<N>-icml-figures-2026-12-16.md. Do not commit it.
2. Figure 1, the capability lattice (TikZ, vector). Show the four declared classes (AUTHORITATIVE, POSITIVE_ONLY, NEGATIVE_ONLY_READBACK, NO_READBACK) and for each the outcomes recovery can conclude (APPLIED, REFUTED, PERMANENTLY_AMBIGUOUS), exactly as the capability-class table and the protocol section state them; mark that NEGATIVE_ONLY_READBACK can refute but never confirm, and that its refutation needs the assumptions S0-S5. If docs/41 specifies a different content for this figure, follow docs/41 and say so. The figure and the existing table must not disagree: add a check (script or test) that fails if the set of classes or outcomes in the figure source differs from the table's.
3. Figure 2, the N1 outcomes, from the frozen analysis through a script (never hand-typed values): (a) the share of ambiguous executions removed by NEGATIVE_ONLY_READBACK at rho=0 and at rho=1/30 per second, with the 95% interval, against the oracle removable fraction and the pre-registered bound where each applies; (b) unsound refutations by staleness level q (0, 0.1, 0.5). The values must be identical to the macros in numbers-n1.tex: add a check that reads both and fails when they differ, and show it failing on a changed scratch copy. State in the caption that an unsound refutation would authorise a duplicate and that no retry happens in the harness; state mock endpoints only.
4. Readability: vector output, text size not smaller than the caption text, legible in greyscale (distinct markers or hatching, not colour alone), colour-blind-safe palette, no identifying text. Describe the figure in the text of the body where it is referenced.
5. Make room. Insert the figures in the body, then rebuild and measure. If the main text exceeds 8.0 pages, move the least necessary blocks to the appendix with pointers (for example the table that Figure 1 makes redundant, keeping the table intact in the appendix) until it fits, never deleting content. List every moved block in the report. Keep all labels working.
6. Build both versions (switch false): bash scripts/build_icml_paper.sh and bash scripts/build_icml_paper.sh --anonymous. Both exit 0 with every gate passing, including the page gate (main text at most 8 pages), no undefined references, no overfull boxes caused by the figures, and the prose-number baseline not larger than before. Report total pages, main-text pages, and the figure sizes in pages. Render the figure pages to images and view them to check that nothing is clipped or overlapping; describe what you see.
7. Run the targeted tests with -q -ra (zero failures, justify any skip), then the full suite with the CI command; known pre-existing failures: test_the_corpus_is_not_empty, three tests in test_b5_collect_contract, flaky test_cumulative_counter tests. Any other failure is yours.

## Acceptance criteria
- Both figures are in the body, reproducible from a script and the frozen data; figure values equal the macros; the figure and the table agree, with checks that fail on a mismatch.
- Main text at most 8 pages in both PDFs; no content deleted; every gate passes; only in-scope files changed; no git write command was run.

## Report
reports/phase-report-<N>-icml-figures-2026-12-16.md: Asked / Done / Not done and why / Findings outside scope / Moved blocks / Raw outputs / Environment. In chat, at most 6 lines: figures added and their sizes, main-text pages after, blocks moved, gate and check results, test counts, any BLOCKED item, exact list of files created or modified.
