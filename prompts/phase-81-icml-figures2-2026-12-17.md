STANDING RULES (docs/26-journal-readiness-direction.md section 3; they apply to everything below)
- Do NOT run git add, git commit, git push, git stash, git reset, git checkout or git switch. Read-only git commands (ls-files, status, diff, log, rev-parse) are allowed. Leave every change uncommitted; the author commits.
- Do not modify anything under paper/ (the IEEE tree: its figures stay as they are), experiments/, aep_core/, formal/ or experiments/results/**. Do not touch the untracked file reports/phase-report-63-n5-pilot-prediction-2026-12-16.md.
- One bounded task per prompt. A defect outside scope goes under "Findings outside scope".
- A gate that cannot fail is decoration: show every new or changed check failing on a broken input.
- NO new claims, NO new numbers. Every value shown in a figure comes from the frozen data or a generated macro through a script, never typed by hand.
- Never print or write any API key or token.
- Environment: WSL Ubuntu, ~/aep, branch phase-81-icml-figures2.

# Phase <N> - ICML-14: redesign all five figures of the ICML version in one consistent, readable style

## Read first
- reports/phase-report-74-icml-figures-2026-12-16.md, reports/phase-report-79-icml-fonts-2026-12-17.md, the ICML-13 polish report, docs/42-icml-build.md, docs/43-icml-supplement.md
- The scripts and sources of each figure: Figure 1 (capability lattice, scripts/gen_capability_lattice.py), Figure 2 (N1 outcomes, scripts/gen_n1_outcomes_figure.py), Figure 3 (the trade per system, appendix B.1), Figure 4 (the intent state machine, appendix M.5), Figure 5 (undetected duplicate rate by crash point, appendix O.3). For Figures 3-5 find how paper/figures/ produces them today (script, data source, checks) and how the ICML build reaches them.
- paper-icml/main-anon.pdf pages 3, 8, 12, 24 and 30 (the five figures as they look now)

## Context
The author judged the figures too weak for a machine-learning venue. Problems seen in the current PDF: Figure 5 is tiny, uses default matplotlib styling, tilted labels and a crowded legend; Figure 4's text is too small and its edge labels are rotated along curves; Figure 1 is small and cramped; Figure 2's left axis label is clipped; the five figures do not look like one set. Figures 4 and 5 come from the IEEE version; the IEEE tree must not change, so the ICML versions are new files under paper-icml/figures/ with names that cannot be confused with the IEEE ones (for example icml-fig-*.pdf), and the ICML sections must include them explicitly.

## Design brief (follow it; deviations need a reason in the report)
- One shared style module for all matplotlib figures: the embedded TrueType serif font chosen in phase 79 (or a TrueType font if you find the CID warning needs one; say which), minimum text size 7 pt at final printed size, line widths of at least 0.8 pt, light grid on the value axis only, no top or right spines, direct labels in place of legends where possible, no text overlapping a mark or another label, no clipped text.
- One colour-blind-safe palette (for example the Okabe-Ito colours) plus a second cue that survives greyscale (hatch or marker). The same system keeps the same colour in every figure (AEP-full, B3, B0, B1, B2, B4, B4b).
- Figure 1 (body): redraw the four-class lattice in TikZ larger and cleaner: a 2 x 2 grid with labelled axes (can prove APPLIED, can prove REFUTED), each cell naming the class and listing the outcomes it can conclude as small labelled boxes; make NEGATIVE-ONLY-READBACK visibly the class whose REFUTED edge holds only under S0-S5 and which never confirms APPLIED. Keep the content identical to the capability table; the existing agreement check must still pass.
- Figure 2 (body): panel (a) removed share with 95% intervals and the two reference lines labelled directly (oracle removable fraction and the pre-registered bound), value labels that do not collide with bars or lines; panel (b) unsound refutation counts by q. Fully visible axis labels. Keep the agreement check with numbers-n1.tex passing.
- Figure 3 (appendix): restyle only (same data, Wilson intervals, same bars), consistent with the set.
- Figure 4 (appendix): keep the state machine generated from the implementation's transition table; relayout it with node text of at least 7 pt, horizontal edge labels placed on straight or orthogonal edges, thick border on terminal states, dashed operator edges explained in the caption, no overlaps. The check that the figure's edge set equals the implementation's transition set must still pass and must be shown failing when one edge is removed in a scratch copy.
- Figure 5 (appendix): replace the grouped bar chart by a heatmap: rows are the systems in the order of Table 1, columns the six crash points with horizontal two-line labels, each cell annotated with the rate to two decimals, a sequential scale that reads in greyscale, and cells that were excluded or not run drawn hatched and labelled n/a. Data from the same frozen per-cell metrics the tables use, through the script; add a check that fails when a cell value differs from the value the table generator derives from the same source, and show it failing on a changed scratch copy. Shorten the caption by moving explanatory detail into the paragraph around it in the same appendix section; no fact may be deleted.
- Page budget: Figures 1 and 2 are in the body, which is at 8.00 pages. If they need more room, move the least necessary blocks to the appendix with pointers (nothing deleted) and list them.

## Bounds
- In scope: new figure scripts and their outputs under paper-icml/figures/, a shared style module, paper-icml/sections/*.tex and appendix.tex (only to include the new files, adjust figure environments and captions without losing facts), scripts/check_*figure* checks, scripts/build_icml_paper.sh only if the build needs the new files, scripts/build_anonymous_supplement.py (its include list must carry the new scripts, style module and figure files so the supplement can regenerate them), tests, docs, prompts/, reports/.
- Out of scope: paper/ (IEEE), any claim, number or wording of the argument, the introduction and abstract content, related work.

## Steps
1. Find the next unused phase number <N>. Save this prompt verbatim to prompts/phase-<N>-icml-figures2-2026-12-17.md. Do not commit it.
2. Build the style module and redraw the figures in the order 2, 5, 4, 1, 3. After each figure render the PDF page to a PNG at 150 dpi, look at it, and fix every defect you can see before moving on. Save before and after PNGs of every figure under .scratch/phase-<N>/previews/ and list their paths in the report.
3. For every figure report the smallest text size at its final printed size (measure it from the PDF, for example with pdftotext -bbox or the font sizes in the content), and confirm it is at least 7 pt. Convert each rendered figure to greyscale and confirm every series and every state is still distinguishable.
4. Fonts and determinism: pdffonts on main.pdf and main-anon.pdf must show every font embedded and no Type 3; every figure file regenerates byte-identically on two runs (show the hashes).
5. Include the new figures from the ICML sources. Both bash scripts/build_icml_paper.sh and bash scripts/build_icml_paper.sh --anonymous must exit 0 with every gate passing, no undefined references, no new overfull boxes, main text at most 8 pages (report the number), and the prose-number baseline not larger.
6. Rebuild the anonymous supplement from the working tree (a scratch build is enough while changes are uncommitted) and run its audit gate; show that the new figure scripts and files are in it and that the macros and figures regenerate from the unzipped package.
7. Run bash scripts/check_icml_submission_ready.sh and paste its result (a working-tree failure caused only by uncommitted changes is expected; say so).
8. Run the targeted tests with -q -ra (zero failures, justify any skip), then the full suite with the CI command; known pre-existing failures: test_the_corpus_is_not_empty, three tests in test_b5_collect_contract, flaky test_cumulative_counter tests. Any other failure is yours.

## Acceptance criteria
- Five figures in one consistent style, all text at least 7 pt at final size, no clipped or overlapping text, readable in greyscale; Figure 5 is a heatmap with annotated cells; Figure 4 still equals the implementation's transition set; every value comes from frozen data or macros with checks that fail on a changed copy; fonts embedded and no Type 3; deterministic outputs; main text at most 8 pages; both builds exit 0 with every gate passing; supplement still audits clean; paper/ untouched; only in-scope files changed; no git write command was run.

## Report
reports/phase-report-<N>-icml-figures2-2026-12-17.md: Asked / Done / Not done and why / Findings outside scope / Per-figure table (design, smallest text size, check added) / Moved blocks / Preview paths / Raw outputs / Environment. In chat, at most 6 lines: what each figure became, smallest text size, greyscale and font results, main-text pages, supplement and readiness results, test counts, any BLOCKED item, exact list of files created or modified, and the preview folder path.
