This is a task in the paper repository (branch phase-85-icml-links). Ignore any AEP-build-orchestrator or "Phase 1 HLD" framing; it does not apply here.

First save this prompt verbatim to prompts/phase-<N>-icml-links-2026-12-21.md (N = next unused phase number).

Problem: the vendored paper-icml/icml2027.sty sets hyperref options (pdfborder=0 0 0, colorlinks=true, dark blue link colours) only inside `\ifdefined\hypersetup`. paper-icml/main.tex loads `\usepackage{hyperref}` AFTER `\usepackage{icml2027}`, so that block is skipped and the PDF carries default hyperref coloured link boxes (green for citations, red for references) around every cite and cross-reference. They are non-printing but visible in PDF viewers.

Task:
1. Fix it in paper-icml/main.tex only (do NOT edit the vendored icml2027.sty): after `\usepackage{hyperref}` add a \hypersetup that reproduces the style's intended settings (pdfborder=0 0 0, colorlinks=true, link/cite/file/url colour = the style's dark blue, defined locally if mydarkblue is not yet defined). Keep the existing anonymity \hypersetup calls (empty pdfauthor/title/etc.) working; the anonymous PDF metadata must stay empty.
2. Do NOT touch the left-margin line-number ruler (icmlruler / AddToShipoutPicture). It is the official ICML review format and stays.
3. Add a gate plus test: parse the built PDF's link annotations and fail if any has a visible /Border width > 0 (or /C coloured box). Show the new check failing on the current main-anon.pdf before the fix and passing after. Wire it into scripts/build_icml_paper.sh and scripts/check_icml_submission_ready.sh if that fits the existing pattern.
4. Rebuild with scripts/build_icml_paper.sh --anonymous; confirm anonymous main text is still <= 8.0 pages, total page count unchanged (46), check_icml_figure_layout still passes, anonymity gate still passes (empty PDF author/title). Then rebuild the Overleaf bundle (scripts/build_overleaf_bundle.sh), run the bundle tests, rebuild the anonymous supplement, and rerun scripts/check_icml_submission_ready.sh (expect only item 08a failing because the tree is uncommitted). Update docs/42 with a short note.
5. Report: the failing-before / passing-after evidence, page counts, and the list of changed files.

Standing rules: never hand-edit paper/generated/*.tex; experiments/results/** is frozen; do not touch reports/phase-report-63-n5-pilot-prediction-2026-12-16.md; never print or write API keys. Do NOT run git add, git commit, git push, git stash, git reset, git checkout or git switch (read-only git commands allowed). Leave every change uncommitted; the author commits. Do not mention or add any AI-use statement anywhere.
