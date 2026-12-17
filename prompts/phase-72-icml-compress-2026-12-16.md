STANDING RULES (docs/26-journal-readiness-direction.md section 3; they apply to everything below)
- Do NOT run git add, git commit, git push, git stash, git reset, git checkout or git switch. Leave every change uncommitted; the author commits.
- Do not modify anything under paper/ (except nothing: the generator is not run in this phase), experiments/, aep_core/, formal/ or experiments/results/**. Do not touch the untracked file reports/phase-report-63-n5-pilot-prediction-2026-12-16.md.
- One bounded task per prompt. A defect outside scope goes under "Findings outside scope".
- A gate that cannot fail is decoration: show every new or changed check failing on a broken input.
- Every measured number stays a macro; never type one. The prose-number baseline may only shrink and must never be edited by hand.
- Never print or write any API key or token.
- Environment: WSL Ubuntu, ~/aep, branch phase-72-icml-compress (from phase-71-icml-macros2).

# Phase <N> - ICML-6: compress the ICML main text to 8 pages by moving material to the appendix

## Read first
- docs/41-icml-2027-paper-plan.md (the requirements table row on the page limit and what counts toward it; the page budget for Version A; the non-claims table), docs/42-icml-build.md
- reports/phase-report-70-icml-n1-prose-2026-12-16.md (per-section page lengths, claims ledger) and reports/phase-report-71-icml-macros2-2026-12-16.md
- paper-icml/main.tex (including the % ICML-APPENDIX-STARTS-HERE marker), paper-icml/sections/*.tex, paper-icml/appendix.tex, scripts/build_icml_paper.sh, scripts/check_prose_numbers.py

## Context
The ICML main text is about 29 pages before the references; ICML allows 8 pages of main text, with references and appendix unlimited. Current section lengths in pages: title and abstract 0.59, Introduction 1.00, Motivating 1.19, Model 1.76, Protocol 4.65, Implementation 0.55, Evaluation 10.88, Related 3.76, Artifact 1.02, Threats 4.35. The Version A budget in docs/41 sums to exactly 8.0 pages. The rule of this phase: MOVE, do not delete. Every result, proof and table that leaves the body stays in the appendix, with a pointer from the body.

## Bounds
- In scope: paper-icml/sections/*.tex, paper-icml/appendix.tex, paper-icml/main.tex (structure only: where the appendix marker and the references sit), scripts/build_icml_paper.sh and a new page-count gate script plus its tests, paper-icml/prose-number-baseline.txt (shrink only, through the scanner's own mechanism), docs/42-icml-build.md, prompts/, reports/.
- Out of scope: new claims, new numbers, new experiments, the related-work rewrite (a later phase: do not add citations and do not cite arXiv 2609.29095, 2611.31554, 2608.03836), figures redesign (a later phase), the Version B text, refs.bib content, frozen results.

## Steps
1. Find the next unused phase number <N>. Save this prompt verbatim to prompts/phase-<N>-icml-compress-2026-12-16.md. Do not commit it.
2. Page-count gate first. Read docs/41 and the ICML call for papers text it cites to define precisely what counts toward the 8 pages (main text up to where the references begin). Implement scripts/check_icml_pages.py (or equivalent) that measures, from the built PDF, the page and position at which the References heading starts and fails if the main text exceeds 8 pages. Wire it into scripts/build_icml_paper.sh as a gate. Show it failing on the current 29-page PDF before any compression.
3. Budget mapping. Map the docs/41 Version A budget to the actual section files, and state the mapping and the target length of each section in the report before editing.
4. Compress section by section in this order, rebuilding and measuring after each: Evaluation, Protocol, Threats, Related, Model, Motivating, Artifact, Implementation, Introduction (the introduction was written for the 1.0-page budget; change it only if a forward reference needs it). For each section: keep in the body the argument needed to follow the contributions, the headline result with its macros, and every limit and non-claim; move to the appendix proofs, long derivations, full tables, secondary experiments, extended discussion; leave a one-sentence pointer such as "Full derivation: Appendix X". Keep all labels working; do not leave an orphan reference. Keep the retained body text in the author's existing wording as far as possible; shorten by cutting sentences and moving blocks, and flag any sentence you had to rewrite.
5. Honesty rules for the body. The limits stay in the body: mock endpoints only, no production deployment, foreign writers reduce the N1 benefit, unsound refutations "would authorise a duplicate" (no duplicate was measured), the vacuity of H1's undetected-duplicates count. The non-claims table stays in the body or has a one-line pointer plus the limits sentence. The claims about the 2026-09-15 archive extension (its metadata and build output are not committed and its run counts disagree with the text) must NOT be in the 8-page body: keep them in the appendix only, unchanged, and list them in the report as "author must verify".
6. Related work: move the current related-work text to the appendix and keep in the body a version of at most the budgeted length using only text that already exists. Say clearly in the report that the related-work rewrite is still to do.
7. Prose-number scanner: moved text may change baseline keys. The baseline must not grow and must not be hand-edited. Use the scanner's own mechanism; if it has none that supports relocation, implement a relocate mode that proves the set of literals is unchanged except for location and fails otherwise, and show it failing when a literal is added. Report the baseline size before and after.
8. Build both versions (switch false): bash scripts/build_icml_paper.sh and bash scripts/build_icml_paper.sh --anonymous. Both exit 0 with every gate passing, including the new page gate, the language gate, the anonymity gate and the prose-number gate; no undefined references or citations. Report total pages, pages before the references, and each section's length. Also build with the Version B switch true and report what changes; the language gate is allowed to fail there as documented.
9. Content-preservation check. Produce a table in the report that lists every table, figure, theorem, lemma and proof label of the version before this phase and where it is now (body or appendix label). Show with a script that no label disappeared. Show with pdftotext that every number that was in the body before is still present somewhere in the PDF.
10. Run the targeted tests with -q -ra (zero failures, justify any skip), then the full suite with the CI command; known pre-existing failures: test_the_corpus_is_not_empty, three tests in test_b5_collect_contract, flaky test_cumulative_counter tests. Any other failure is yours.

## Acceptance criteria
- Main text (up to the references) is at most 8 pages in both the normal and the anonymous PDF; the page gate fails when it is not.
- No label, theorem, table or figure disappeared; every body number is still in the PDF; all limits and non-claims remain in the body; the archive-extension claims are appendix only.
- Both builds exit 0 with every gate passing; baseline did not grow; no hand-typed measured values; no git write command was run; paper/ untouched.

## Report
reports/phase-report-<N>-icml-compress-2026-12-16.md: Asked / Done / Not done and why / Findings outside scope / Budget mapping / Preservation table / Sentences rewritten / Author must verify / Raw outputs / Environment. In chat, at most 6 lines: main-text pages and each section's length, gate results including the page gate, preservation result, baseline before and after, test counts, any BLOCKED item, exact list of files created or modified.
