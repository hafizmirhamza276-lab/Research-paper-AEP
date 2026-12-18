Phase <N> - ICML-16: small fix to Figure 4 (self-loop touches a label)

This is a task in the paper repository (branch phase-84-icml-loopfix). Ignore any AEP-build-orchestrator framing. Find the next unused phase number <N> and save this prompt verbatim to prompts/phase-<N>-icml-loopfix-2026-12-18.md first.

Standing rules: no git write commands (read-only git allowed), leave everything uncommitted; never print or write secrets; do not touch paper/, experiments/results/, formal/, aep_core/ or reports/phase-report-63-n5-pilot-prediction-2026-12-16.md; never hand-edit paper/generated/*.tex; every new check must be shown failing on the current broken input first; do not mention any AI-use statement.

Problem: in Figure 4 of paper-icml/main-anon.pdf (page 25) the self-loop on FIRED-UNCONFIRMED touches the end of the edge label "read-back applied" (it reads "applied~)"). The text-overlap gate did not catch it because it compares text with text, not text with curves.

Steps:
1. Render page 25 at 300 dpi into .scratch/ and look at it. Describe what you see.
2. Extend scripts/check_icml_figure_layout.py (and its tests) so that, for Figure 4, no stroke pixel of an edge or loop other than the edge the label belongs to may fall inside the label's text box plus a 1.5 pt margin. Show it failing on the current main-anon.pdf, with the offending label named, before you change the figure.
3. Fix the figure in paper-icml/figures/icml-fig-state-machine.tex and its generator (scripts/gen_icml_state_machine.py): move the self-loop to the right-hand side or give it a larger radius, or move the label "read-back applied" away, so that nothing touches it. The edge set must still come from the implementation's transition table; the existing edge-set check must still pass and still fail when one edge is removed (show that once more).
4. Rebuild both PDFs. The anonymous main text must stay at or below 8.0 pages; all gates, fonts and the layout gate must pass. Then rebuild the Overleaf bundle (bash scripts/build_overleaf_bundle.sh) and make sure its comparison and drift test pass.
5. Run scripts/check_icml_submission_ready.sh (only 08a may fail because the tree is uncommitted), the targeted tests and the full suite (only the four known failures are allowed).

Final answer: a short summary with the gate's before/after output, page counts, bundle comparison, test results, anything blocked, and the path of a preview PNG of the fixed figure in .scratch/.
