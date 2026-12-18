Phase <N> - ICML-12: self-contained Overleaf bundle

This is a task in the paper repository (branch phase-82-overleaf). Ignore any AEP-build-orchestrator or "Phase 1 HLD" framing; it does not apply here. Find the next unused phase number <N> and save this prompt verbatim to prompts/phase-<N>-overleaf-bundle-2026-12-18.md before doing anything else.

## Standing rules
- Do NOT run git add, git commit, git push, git stash, git reset, git checkout or git switch (read-only git commands allowed). Leave every change uncommitted; the author commits.
- Never print, log or write any API key or credential.
- Do not touch paper/, experiments/results/, formal/, aep_core/, or reports/phase-report-63-n5-pilot-prediction-2026-12-16.md.
- Never hand-edit paper/generated/*.tex. A gate that cannot fail is decoration: every new check must be shown failing on a broken input.
- Do not mention or add any AI-use statement anywhere.

## Goal
The author wants to open the ICML paper in Overleaf and compile it there. Build a self-contained, anonymous Overleaf project from the current paper-icml/ tree, commit-ready, so the author can download a zip from GitHub (or upload the folder) and compile it with pdfLaTeX and main.tex without TEXINPUTS, BSTINPUTS or any local script.

## Deliverables
1. scripts/build_overleaf_bundle.sh and scripts/build_overleaf_bundle.py (deterministic, tracked-files-only, no timestamps).
2. A committed folder overleaf-icml/ and a deterministic overleaf-icml.zip with the same content. Layout is flat and relative: main.tex, appendix.tex, refs.bib, icml2027.sty, icml2027.bst, fancyhdr.sty, algorithm.sty, algorithmic.sty (whatever the build needs), sections/, figures/ (all ICML figure PDFs, TikZ .tex figures, data files the TikZ needs), and the generated macro files (numbers.tex, numbers-n1.tex and any other \input file) placed so that every \input, \includegraphics and \bibliography path resolves from the project root.
3. Anonymous mode by default: the author block and artifact URL must be the anonymous form used in main-anon.pdf; no repository slug, organisation or author name anywhere in the bundle (reuse the identifier audit logic of scripts/check_anonymous_supplement.py). An optional private flag may build a non-anonymous variant into .scratch/ only, never into overleaf-icml/.
4. overleaf-icml/README.txt: Overleaf settings (compiler pdfLaTeX, main document main.tex, TeX Live version note), how to recompile, and that the bundle is generated (do not edit by hand; regenerate with the script).
5. Standalone compile check inside the script: copy the bundle to a scratch directory outside the repo, compile with plain pdflatex + bibtex + pdflatex x2 with NO TEXINPUTS/BSTINPUTS and with max_print_line=10000, then compare against paper-icml/main-anon.pdf: same total page count, same page on which References starts, same main-text page count, and pdftotext -raw text equality after whitespace normalisation (report any diff). Fail non-zero on any mismatch.
6. A drift test in tests/: the committed overleaf-icml/ must equal a fresh build from the current paper-icml/ sources, and the test must fail when one source file or one figure changes (show that on a scratch copy).
7. Docs: add a short section to docs/42-icml-build.md (how to regenerate, how the equality check works, Overleaf settings). Add the new scripts to the supplement include list only if they are not author-identifying (check with the supplement audit).
8. Report: reports/phase-report-<N>-overleaf-bundle-2026-12-18.md with the comparison numbers (pages, References page, text diff result), file counts, zip size and sha256, and anything blocked.

## Checks before finishing
- Build both PDFs (scripts/build_icml_paper.sh and --anonymous) and confirm they still pass every gate; the anonymous main text must stay at or below 8.0 pages.
- scripts/check_icml_submission_ready.sh: only the working-tree item (08a) may fail, because the tree is uncommitted.
- Targeted tests for the new files, then the full suite; only the four known failures (test_the_corpus_is_not_empty and three test_b5_collect_contract) are allowed.
- Open the overleaf-icml.zip listing and confirm there is no .git, .scratch, __pycache__, .DS_Store, absolute path or username inside any file.

## Final answer
A short summary: files created or changed, the comparison numbers, gates shown failing, test results, anything blocked.
