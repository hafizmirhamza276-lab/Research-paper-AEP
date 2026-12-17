STANDING RULES (docs/26-journal-readiness-direction.md section 3; they apply to everything below)
- Do NOT run git add, git commit, git push, git stash, git reset, git checkout or git switch. Leave every change uncommitted; the author commits.
- Do not modify anything under paper/ (including paper/generated/ and paper/sections), experiments/, aep_core/, formal/ or experiments/results/**. Do not touch the untracked file reports/phase-report-63-n5-pilot-prediction-2026-12-16.md.
- One bounded task per prompt. A defect outside scope goes under "Findings outside scope".
- A gate that cannot fail is decoration. Every measured number in the text comes from a generated macro; never type one by hand. If a number you need has no macro, do not type it: list it under "Macros requested" and write the sentence without it.
- Never print or write any API key or token.
- Environment: WSL Ubuntu, ~/aep, branch phase-70-icml-n1-prose (from phase-69-icml-macros).

# Phase <N> - ICML-5b: integrate the N1 result (NEGATIVE_ONLY_READBACK) into the ICML text

## Read first
- docs/41-icml-2027-paper-plan.md (page budget Version A, "required content changes", non-claims table, claims-ledger idea), docs/42-icml-build.md
- reports/phase-report-61-n1-results-2026-12-16.md (AUTHORITATIVE for every N1 statement), reports/phase-report-58-n1-prediction-2026-12-15.md (pre-registered hypotheses and bounds), the N1 design doc, reports/phase-report-57-* (TLA+ results and boundary configurations)
- paper/generated/numbers-n1.tex and its documentation in scripts/paper_tables.py (the 37 macros you may use), paper/generated/numbers.tex
- paper-icml/main.tex, all of paper-icml/sections/*.tex, paper-icml/appendix.tex, paper-icml/prose-number-baseline.txt and prose-number-allowlist.txt
- reports/phase-report-69-icml-macros-2026-12-16.md

## Context
The ICML text in paper-icml/ is still the IEEE text plus the new introduction/abstract. It describes three capability classes and none of the N1 work. This phase integrates N1 into the text. It is NOT the compression phase: do not shorten existing material, only add N1 content, correct wording, and replace hand-typed numbers by macros. Total length will grow; the next phase compresses to 8 pages.

## Bounds
- In scope: paper-icml/main.tex (add \input{generated/numbers-n1} and nothing else beyond what is needed), paper-icml/sections/*.tex, paper-icml/appendix.tex, paper-icml/prose-number-baseline.txt (it may only shrink), docs/42-icml-build.md if needed, prompts/, reports/.
- Out of scope: refs.bib and related work content (rewritten later; do not cite arXiv 2609.29095, 2611.31554, 2608.03836), the introduction and abstract (already written; edit only to fix a factual inconsistency, and report it), Version B text, any frozen result.

## Steps
1. Find the next unused phase number <N>. Save this prompt verbatim to prompts/phase-<N>-icml-n1-prose-2026-12-16.md. Do not commit it.
2. Include the new macro file in main.tex and make sure the appendix sees it.
3. Capability classes: replace every "three capability classes" style statement in paper-icml with the four-class statement (AUTHORITATIVE, POSITIVE_ONLY, NEGATIVE_ONLY_READBACK, NO_READBACK); search all sections and the appendix, show the grep before and after. Fix the Table 2 caption so that "ceiling on what any protocol can conclude" is stated per declared class, not globally; add the new class to the table.
4. Model section: define NEGATIVE_ONLY_READBACK (the endpoint exposes a monotone aggregate; baseline {aggregate_key, a0, d} recorded before dispatch under the durability barrier; a1 read after settlement lag) and state the assumptions S0 (identity), S1 (monotone), S2 (increment at least d), S3 (a0 durably recorded before the barrier acknowledges), S4 (read after settlement lag), S5 (non-stale reads) in a compact form.
5. Protocol section: the recovery rule. REFUTED if and only if a1 minus a0 is less than d; a missing baseline or aggregate-key mismatch gives PERMANENTLY_AMBIGUOUS; a1 below a0 is a violation that escalates; an aggregate never yields APPLIED. Put long derivations or pseudo-code in the appendix, a short statement in the body.
6. Formal section: the TLA+ counts come from the \NumTlc* macros (total, passing, must-fail), and the new-class configuration's states and depth from the generated macros. State the four boundary configurations (stale a1 breaks S5, wrong aggregate breaks S0, no barrier breaks S3, nonmonotone breaks S1) and which invariant each violates, exactly as in the Phase 57 report. State that liveness with foreign writers is argued, not model-checked.
7. Evaluation section: the N1 experiment (design: arms, crash points, q, rho, runs and executions via macros), the four pre-registered verdicts H1, H2, H2', H3 with their macros, each reported as pre-registered and NOT REFUTED where the report says so. Required wording: an unsound refutation "would authorise a duplicate"; never write that duplicates were measured, because the harness issues no retry after a refutation. H1's zero undetected duplicates is vacuous in this harness: say that the operative criterion is zero unsound refutations at q=0. Explain in one sentence why some runs disagree with the oracle (arm N, q greater than 0, unsound refutations), using the macros. Compare H2 with H2' to show that foreign writers cut the benefit; use only existing macros and write no derived percentage that has no macro.
8. Threats and limits: mock endpoints only, no production deployment; the stale-read knob also hits the a0 read (safe direction, inert at rho=0); non-delivery runs all at before_intent_write; foreign writers reduce the benefit; N1 gives no benefit on endpoints that are not monotone or whose reads can be stale. Add or update the non-claims table with these limits.
9. Hand-typed numbers: for each of the 25 baseline hits, replace it with an existing macro where one covers it, and remove it from the baseline file. For each hit that remains, write one line in the report saying why (no macro exists, with the macro name you would need). The baseline must shrink and must not grow.
10. Claims ledger: in the report, a table with one row per new or changed N1 sentence group: claim, section/line, macro or source file, the matching line in reports/phase-report-61 (or 57/58). Any sentence you cannot tie to a source is deleted, not softened.
11. Build both versions: bash scripts/build_icml_paper.sh and bash scripts/build_icml_paper.sh --anonymous (switch default false) must exit 0 with all gates passing (language, anonymity, prose-number scanner), no undefined references or citations. Report total pages, pages before the references, and the length of each section in pages (this feeds the compression phase). Show the scanner failing on a scratch copy with one hand-typed measured value.
12. Run the targeted tests with -q -ra (zero failures, justify any skip), then the full suite with the CI command; known pre-existing failures: test_the_corpus_is_not_empty, three tests in test_b5_collect_contract, flaky test_cumulative_counter tests. Any other failure is yours.

## Acceptance criteria
- "four capability classes" everywhere; Table 2 caption per-class; N1 described with S0-S5 and the recovery rule; TLA+ counts and N1 results only through macros; the required wording on unsound refutation; the limits stated.
- Both builds exit 0 with every gate passing; baseline smaller than before; no undefined references.
- paper/ untouched; only in-scope files changed; no git write command was run.

## Report
reports/phase-report-<N>-icml-n1-prose-2026-12-16.md: Asked / Done / Not done and why / Findings outside scope / Macros requested / Claims ledger / Raw outputs / Environment. In chat, at most 6 lines: sections changed, total/before-references pages and per-section lengths, gate results, baseline size before and after, macros requested, test counts, any BLOCKED item, exact list of files created or modified.
