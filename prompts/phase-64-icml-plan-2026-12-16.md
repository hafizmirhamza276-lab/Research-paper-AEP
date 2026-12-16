STANDING RULES (docs/26-journal-readiness-direction.md section 3; they apply to everything below)
- Do NOT run git add, git commit, git push, git stash, git reset, git checkout or git switch. Leave every change uncommitted; the author commits.
- This phase creates NEW files only (docs/, reports/, prompts/). Do not edit anything under paper/, scripts/, experiments/, aep_core/ or any existing file. Do not touch the untracked file reports/phase-report-63-n5-pilot-prediction-2026-12-16.md. No LLM API call.
- Never hand-edit paper/generated/*.tex. experiments/results/** is frozen.
- One bounded task per prompt. A defect or opportunity outside scope goes under "Findings outside scope".
- Environment: WSL Ubuntu, ~/aep, branch phase-64-icml-map. Public web pages may be fetched; paraphrase them, never quote more than 15 words.

# Phase <N> - ICML-2: map the AEP paper onto ICML 2027 (plan only, no paper edits)

## Read first
- The official ICML 2027 call for papers and author instructions on icml.cc (find them by search): extract EVERY formatting, page-limit, anonymity, content, ethics, reproducibility and submission requirement, the contribution types and which one fits this paper, deadlines (abstract and full paper, AoE), the template and style-file version, and what counts toward the 8-page main-text limit versus references and appendix. For each requirement record the source URL and the date you read it.
- paper/main.tex, every file in paper/sections/ and paper/supplementary.tex, paper/refs.bib, scripts/build_paper.sh, and the generated tables and macros under paper/generated/ (read only), including how the page count and the numbers gate work
- docs/38-negative-only-readback.md, reports/phase-report-61-n1-results-2026-12-16.md (especially its claims ledger and the list of claims the data does not support), reports/phase-report-57-n1-tla-2026-12-14.md
- docs/39-agent-in-the-loop-design.md, docs/40-roadmap-amendment-5-llm-evaluation.md and reports/phase-report-63-n5-impl-2026-12-16.md (N5, the LLM-in-the-loop pilot, is part of this paper but NOT yet run; plan for both cases)
- PAPER_ROADMAP.md, docs/26-journal-readiness-direction.md sections 3 and 4

## Context
The paper currently targets IEEE TSE and is about 24 to 25 pages. It is now going to ICML 2027 only (dual submission is not allowed): 8 pages of main text, double-blind. New material to place: N1 (the NEGATIVE_ONLY_READBACK class: model, TLA+ boundaries, pre-registered experiment with four NOT REFUTED hypotheses) and, if the pilot is positive, N5 (agent-in-the-loop evaluation). The author is a single author. The key reviewer question the paper must answer early is the machine-learning one: why does this belong at ICML.

## Bounds
- In scope: docs/<next free number>-icml-2027-paper-plan.md, reports/phase-report-<N>-icml-plan-2026-12-16.md, and the saved prompt.
- Out of scope: everything else.

## Steps
1. Find the next unused phase number <N>. Save this prompt verbatim to prompts/phase-<N>-icml-plan-2026-12-16.md. Do not commit it.
2. ICML requirements table (step-1 extraction), with a column for how each requirement is checked in this repository (a script, a manual check, or not checked). Note any requirement that conflicts with the repository's build gates (for example the numbers gate or the anonymity check) and what must change.
3. Current paper inventory: for every section and table and figure, its page count in the current PDF (build it if needed with the repository's own script into a scratch directory, not into paper/), its role in the argument, and the claim or contribution (C1 to C4 and N1) it carries.
4. The 8-page plan, two versions (with N5, without N5): a section-by-section page budget summing to at most 8 pages, what stays in the main text, what moves to the appendix, what is cut, and for each moved or cut item the sentence in the main text that points to it. Every number in the main text must remain backed by a generated macro. Include the contribution list as it would read at ICML, with each contribution tied to its evidence and to the limit that must be stated next to it (use the claims ledger from the N1 results report; do not exceed it).
5. The ICML framing: the first paragraph and the contribution statement that answer "what is the machine-learning question". State honestly what the paper can and cannot claim about LLM agents without N5, and what N5 adds.
6. Required content changes as a table: place in the paper, what changes, why. Include at least: Table 2 caption (the "ceiling on what any protocol can conclude" wording now holds per declared class), the capability-class count wherever it says three, the TLA+ configuration counts (they must come from generated macros), the non-claims table, the abstract (length limit), the related-work gap (arXiv 2609.29095, 2611.31554 and 2608.03836 are not yet cited; state what must be verified before citing), and the wording of "unsound refutation" versus "duplicate" (no retry happens after a refutation in the N1 harness, so the paper must say "would authorise a duplicate", not "duplicate measured").
7. Work breakdown and schedule from 2026-12-16 to the abstract deadline (14 January 2027) and the full-paper deadline (22 January 2027): ordered tasks with a day estimate each (template port, compression, N1 integration, related work, N5 decision point, figure work, anonymity pass, final checks), the critical path, and the latest date for the N5 go/no-go. Say plainly which tasks do not fit if the N5 full study is added.
8. For each future task, write the one-line scope of the Claude Code prompt that would execute it, in dependency order, so the author can run them one at a time.

## Acceptance criteria
- The requirements table cites a source and a read date for every row.
- The page budget sums to at most 8 for both versions, and every number in the main text is tied to a generated macro or marked as needing one.
- Nothing outside the three new files changed; git status --short shows only them (plus the untracked N5 prediction file that was already there).

## Report
reports/phase-report-<N>-icml-plan-2026-12-16.md: Asked / Done / Not done and why / Findings outside scope / Environment. In chat, at most 6 lines: the main ICML constraints found, the page budget with and without N5, the critical path and the N5 decision date, the biggest risk, and the exact list of files created.
