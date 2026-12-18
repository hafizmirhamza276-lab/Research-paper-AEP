Phase <N> - ICML-15: fix layout defects in Figure 1 and Figure 4 of the ICML paper

This is a task in the paper repository (branch phase-83-icml-figfix). Ignore any AEP-build-orchestrator or "Phase 1 HLD" framing; it does not apply here. Find the next unused phase number <N> and save this prompt verbatim to prompts/phase-<N>-icml-figfix-2026-12-18.md before doing anything else.

## Standing rules
- Do NOT run git add, git commit, git push, git stash, git reset, git checkout or git switch (read-only git commands allowed). Leave every change uncommitted; the author commits.
- Never print, log or write any API key or credential.
- Do not touch paper/, experiments/results/, formal/, aep_core/, or reports/phase-report-63-n5-pilot-prediction-2026-12-16.md.
- Never hand-edit paper/generated/*.tex. A gate that cannot fail is decoration: every new check must be shown failing on the CURRENT broken figures before the fix.
- Do not mention or add any AI-use statement anywhere.

## Problem (found by reading paper-icml/main-anon.pdf)
The previous phase checked data and edges but not layout. Looking at the rendered pages shows real defects.

Figure 1 (anonymous PDF page 3, paper-icml/figures/capability-lattice.tex):
- The italic note under AUTHORITATIVE ("evidence sufficient both ways") touches the border of the POSITIVE-ONLY box below it, and the note under NEGATIVE-ONLY-READBACK ("REFUTED only under S0-S5: a rise proves nothing") is clipped by the NO-READBACK box below it.
- The upper and lower boxes of each column touch each other; the figure is small, with unused blank space below its caption.

Figure 4 (anonymous PDF page 25, paper-icml/figures/icml-fig-state-machine.tex):
- The label "read-back applied" collides with the self-loop label "unknown; budget left".
- The labels "declared success" and "declared failure" are struck through by their own edges.
- The two edges entering FIRED-CONFIRMED end at the same point, so the two arrowheads coincide and the edge looks bidirectional.

Figures 2, 3 and 5 are acceptable: do not restyle them.

## Steps
1. Render the pages holding Figures 1 and 4 of the current paper-icml/main-anon.pdf to PNG (pdftoppm, at least 150 dpi) into .scratch/ and LOOK at them with the Read tool to confirm the defects above. Report what you see in your own words.
2. Write the gate first, as scripts/check_icml_figure_layout.py. It must fail on the current PDFs for both figures. Use pdftotext -bbox-layout (or another tool already available) to get word boxes for the figure region and fail when two words from different lines overlap beyond a small tolerance. Also detect text clipped or crossed by a node border or edge: if word-box overlap does not detect the Figure 1 note clipping, add a rendered-pixel check (crop each note's box from a 300 dpi render and require that no border or edge line crosses it). Show the gate failing on the current main-anon.pdf, with the failing words listed, and record that output.
3. Fix Figure 1 in capability-lattice.tex: more vertical space between the rows, notes placed with explicit padding inside or clearly below their box without touching the next box, text at least 7 pt at final size, the S0-S5 marker kept. If the figure needs more room, make it figure* (two columns wide) and move something else out of the body into the appendix with a pointer (nothing deleted). The existing table-agreement gate must still pass.
4. Fix Figure 4 in icml-fig-state-machine.tex and its generator: the edge set must still come from the implementation's transition table, and the existing edge-set check must still pass and still fail when an edge is removed (show that again). Give the two edges entering FIRED-CONFIRMED distinct anchor points, move the self-loop label to the other side so it cannot meet "read-back applied", and give every edge label a white background (fill=white, small inner sep) so no edge strikes through text.
5. Two text fixes in paper-icml/sections only: (a) in the Introduction sentence "Automated callers - data pipelines, workflow orchestrators, retrying batch jobs, are the new population ..." make the punctuation consistent (a closing dash or commas); (b) in Section 9, "run at the delay, timeout and error rates Section 6.1 states" becomes "... rates that Section 6.1 states". Grep paper-icml/sections for any other sentence with an unpaired em dash and list them in the report; fix only the obvious ones.
6. Rebuild both PDFs (scripts/build_icml_paper.sh and --anonymous). The anonymous main text must stay at or below 8.0 pages; all existing gates must pass; every font embedded, no Type 3. Run the new layout gate on both PDFs and show it passing.
7. Add the new gate script to the supplement include list and to scripts/check_icml_submission_ready.sh only if that is consistent with how the other figure gates are wired. Then rebuild the Overleaf bundle: after main-anon.pdf is rebuilt, run bash scripts/build_overleaf_bundle.sh and make sure its compile comparison and drift test pass.
8. Run scripts/check_icml_submission_ready.sh (only 08a may fail, because the tree is uncommitted), the targeted tests, and the full suite (only the four known failures are allowed).

## Final answer
A short summary: what you saw in the renders before and after, the gate's failing output on the old figures and passing output on the new ones, page counts of both PDFs, bundle comparison result, test results, anything blocked. Put preview PNGs of the fixed Figures 1 and 4 in .scratch/ and give their paths.
