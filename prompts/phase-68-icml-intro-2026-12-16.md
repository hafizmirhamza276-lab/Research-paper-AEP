STANDING RULES (docs/26-journal-readiness-direction.md section 3; they apply to everything below)
- Do NOT run git add, git commit, git push, git stash, git reset, git checkout or git switch. Leave every change uncommitted; the author commits.
- Do not modify anything under paper/, experiments/results/**, aep_core/, experiments/ or formal/. Never hand-edit paper/generated/*.tex. Do not touch the untracked file reports/phase-report-63-n5-pilot-prediction-2026-12-16.md.
- One bounded task per prompt. A defect outside scope goes under "Findings outside scope".
- A gate that cannot fail is decoration. Every number in the paper text comes from a generated macro or an existing cited result; never type a measured value by hand.
- Never print or write any API key or token.
- Environment: WSL Ubuntu, ~/aep, branch phase-68-icml-intro (created from phase-65-icml-port).

# Phase <N> - ICML-4: introduction, contributions and abstract for the ICML version

## Read first
- docs/41-icml-2027-paper-plan.md (requirements table, page budget Version A and Version B, "required content changes", non-claims table), docs/42-icml-build.md
- paper-icml/main.tex (abstract), paper-icml/sections/01-introduction.tex, 02-motivating.tex, 03-model.tex (to keep terminology consistent)
- reports/phase-report-61-n1-results-2026-12-16.md and docs/37-* or the N1 design doc (for what N1 does and does not show)
- reports/phase-report-62-n5-design-2026-12-16.md and docs/39-agent-in-the-loop-design.md (only to understand the conditional N5 contribution; N5 has NO data yet)

## Context
The ICML 2027 version of the paper lives in paper-icml/ (copied from paper/, template ported, builds and anonymity gate working). The current introduction is written for a systems/IEEE audience. ICML reviewers are machine-learning researchers, so the introduction must state, in the first paragraph, why a learning/ML-systems audience should care, without overclaiming. Whether the LLM-agent study (N5) will be in the paper is decided on 2026-12-29, so the introduction must support two versions: Version A (no N5) and Version B (with N5).

## Bounds
- In scope: paper-icml/sections/01-introduction.tex, the abstract in paper-icml/main.tex, a version switch in paper-icml/main.tex, docs/42-icml-build.md (document the switch), prompts/, reports/.
- Out of scope: all other sections, refs.bib, paper/, generated macros. Do not regenerate numbers.tex. Do not add new numeric claims; numbers from N1 and the TLA+ counts are added in the next phase via generated macros. The introduction may only use numbers that already exist as macros in paper/generated/ and that are about results already in the paper.

## Steps
1. Find the next unused phase number <N>. Save this prompt verbatim to prompts/phase-<N>-icml-intro-2026-12-16.md. Do not commit it.
2. Add a boolean switch in paper-icml/main.tex (for example \newif\ifagentstudy, default false = Version A). Text that only applies to Version B goes in the true branch of the switch. Both settings must build. Document how to flip it in docs/42-icml-build.md.
3. Rewrite the introduction (Version A target: at most 1.0 page of the 8-page budget; measure it and report) with this structure:
   a. Problem and why it matters to ML systems: automated callers (pipelines, workflows and, in Version B only, LLM agents) call non-idempotent legacy APIs (payments, messaging, ledgers) that offer no idempotency key; after a timeout or crash the outcome is ambiguous and a blind retry can duplicate an effect. State this as a systems fact; make NO empirical claim about how often ML or agent callers retry unless the sentence is in the Version B branch and marked as to be backed by the N5 results.
   b. The trilemma (undetected duplicate / lost effect / declared ambiguity) and why no protocol can avoid it without server support.
   c. What AEP does: fenced state, detectable ambiguity, fail-closed liveness; typed outcomes with four capability classes (AUTHORITATIVE, POSITIVE_ONLY, NEGATIVE_ONLY_READBACK, NO_READBACK). Say "four" everywhere; check that no "three capability classes" wording remains in the files you own.
   d. Contributions as a numbered list, each verifiable in the paper: (1) the trilemma and the fail-closed contract; (2) the protocol and its capability lattice, including the NEGATIVE_ONLY_READBACK class with its soundness assumptions (S0-S5) stated in one sentence; (3) machine-checked model (TLA+) including the new class and the boundary configurations that show each assumption is necessary; (4) a pre-registered evaluation on mock endpoints with a falsifiable prediction, and a result of the form "unsound refutations would authorise a duplicate" (NOT "duplicates measured": no retry happens after a refutation in the harness); (5) Version B only: an agent-in-the-loop evaluation, written as a placeholder paragraph with no numbers.
   e. An explicit limits sentence: mock endpoints only, no production deployment, foreign writers reduce the benefit of the new class.
   f. A roadmap sentence listing sections.
4. Rewrite the abstract: at most 250 words (report the word count, computed by a command), same claims as the contributions, no number that is not a macro, no AI-related wording in the Version A text.
5. Do not claim novelty relative to specific prior work: related work is rewritten in a later phase. Do not cite arXiv 2609.29095, 2611.31554 or 2608.03836.
6. Build both versions (switch false and true) with bash scripts/build_icml_paper.sh and bash scripts/build_icml_paper.sh --anonymous. With the switch false, both PDFs must pass every gate (the language gate and the anonymity gate). With the switch true, report what the language gate says and do NOT change the gate; just report. Restore the default (false) afterwards.
7. Run the numbers gate on paper-icml (scripts/check_paper_numbers.py with the --paper, --generated and --figures options as in docs/42) and report its output; the known red baseline items (\CoreLoc, \HarnessLoc) are not yours. Show that the numbers gate fails when you temporarily type a hand-written number into the introduction in a scratch copy.
8. Run the tests that cover the ICML build and the language gate with -q -ra, then the full suite with the CI command; known pre-existing failures: test_the_corpus_is_not_empty, three tests in test_b5_collect_contract, flaky test_cumulative_counter tests. Any other failure is yours.

## Acceptance criteria
- Version A introduction is at most 1.0 page (report the measured length), abstract at most 250 words, "four capability classes" consistent in owned files, contributions each point to a section of the paper.
- Both switch settings build; Version A passes all gates; no hand-typed measured values; no undefined references.
- paper/ untouched; git status --short lists only in-scope files; no git write command was run.

## Report
reports/phase-report-<N>-icml-intro-2026-12-16.md: Asked / Done / Not done and why / Findings outside scope / Raw outputs / Environment. In chat, at most 6 lines: intro length in pages, abstract word count, gate results for switch false and true, test counts, any BLOCKED item, exact list of files created or modified.
