STANDING RULES (docs/26-journal-readiness-direction.md section 3; they apply to everything below)
- Do NOT run git add, git commit, git push, git stash, git reset, git checkout or git switch. Read-only git commands (ls-files, status, diff, log, rev-parse) are allowed. Leave every change uncommitted; the author commits.
- Do not modify anything under paper/ (the IEEE tree), experiments/, aep_core/, formal/ or experiments/results/**. Do not touch the untracked file reports/phase-report-63-n5-pilot-prediction-2026-12-16.md.
- One bounded task per prompt. A defect outside scope goes under "Findings outside scope".
- A gate that cannot fail is decoration: show every changed check failing on a broken input.
- NO new claims, NO new numbers, NO removed results. Every measured number stays a macro. Never invent a bibliographic field.
- Never print or write any API key or token.
- Environment: WSL Ubuntu, ~/aep, branch phase-80-icml-polish (from phase-79-icml-fonts).

# Phase <N> - ICML-13: remove venue and draft-history wording, fix reviewer-visible defects

## Read first
- reports/phase-report-78-icml-ready-2026-12-16.md, docs/42-icml-build.md, docs/43-icml-supplement.md
- paper-icml/main.tex, paper-icml/sections/*.tex, paper-icml/appendix.tex, paper-icml/refs.bib, scripts/gen_n1_outcomes_figure.py
- paper-icml/main-anon.pdf (the current anonymous PDF) for the page numbers below

## Context
The author read the current anonymous PDF and found these reviewer-visible defects. Page numbers refer to that PDF.
1. Appendix A (p.12) says the material is "submitted as supplemental material rather than as an appendix because IEEE Computer Society guidance ...", and that section names are given in words "because the two documents are compiled separately". Appendix B (p.12) says three floats live "rather than in the manuscript". None of this is true for the ICML paper (the appendix is part of the same PDF) and the venue mention must not appear.
2. Draft-history wording: "We introduce that margin in this revision" (p.5), "An earlier draft of this paper ..." (Appendix E and O), "B3 is not the negative control this paper previously reported" (Appendix D), "which the earlier version of this result was criticized for not reporting" (Appendix O.24), "an earlier draft" in O.20 and elsewhere. The paper must read as one self-contained paper.
3. Table 1's caption (p.6) contains two stray "´" characters (after "per-cell metrics.").
4. Figure 2 (p.8): the y-axis label of panel (a) is clipped on the left ("share of arm C ambiguity removec").
5. refs.bib: the three arXiv entries added in phase 76 (Li; Trofimov and Novikov; Khan) print no identifier, so a reader cannot find them; Richardson's entry prints no year.
6. Section 8 (Artifact Availability) says the raw run directories are carried by a separate archive "available via the submission system", but the anonymous supplement built in phase 77 does not contain raw run directories.
7. The body has dozens of "(see also Section X.n)" parentheticals that only point to the appendix.
8. Appendix P.2 has two consecutive paragraphs that open with "Three contemporaneous systems"; the body related work says only AEP answers no to the first question and yes to the second, which is a claim about the fourteen mechanisms of the appendix table, not about the literature.

## Bounds
- In scope: paper-icml/sections/*.tex, paper-icml/appendix.tex, paper-icml/refs.bib (the four entries named), paper-icml/main.tex only if needed, scripts/gen_n1_outcomes_figure.py and the figure PDF it writes, tests, docs/42-icml-build.md, prompts/, reports/.
- Out of scope: any new claim or number, the introduction's and abstract's content, other figures, the supplement script, the Version B text.

## Steps
1. Find the next unused phase number <N>. Save this prompt verbatim to prompts/phase-<N>-icml-polish-2026-12-17.md. Do not commit it.
2. Search all of paper-icml for the strings: IEEE, Computer Society, TSE, journal, manuscript, supplemental, supplementary, compiled separately, revision, earlier draft, earlier version, previously reported, prior draft, "this draft", "was criticized". List every hit with file and line in the report, with your decision for each (rewrite, keep with reason, or not applicable).
3. Fix items 1 and 2 with the smallest wording change that keeps every fact. Where a sentence reports a real lesson about an earlier partial collection (for example B4's AUTH cell first holding twenty executions from a single crash point), keep the lesson and state it as a fact about that partial collection, not as a draft. Use "the appendix" for material in this PDF's appendix; keep "supplementary material" only for the separate review supplement zip. Do not change numbers or conclusions. List every rewritten sentence (before and after) in the report.
4. Item 3: find the source of the stray characters, fix it, and show with pdftotext that they are gone. Add a check (a test or a gate) that fails if an isolated acute-accent character appears in the PDF text, and show it failing on a scratch string.
5. Item 4: fix the clipped label in the figure script (layout margin or a tight bounding box; keep the label wording unless it cannot fit), keep fonts embedded and the output deterministic (two runs, identical bytes), keep the agreement check with numbers-n1.tex passing. Render the page to an image and look at it before and after.
6. Item 5: give each arXiv entry a visible identifier using a field the ICML bibliography style prints (for example journal = {arXiv preprint arXiv:ID}) with only the identifiers given in the phase 76 notes (2609.29095, 2611.31554, 2608.03836); for Richardson use a year value that the style prints without inventing one (for example n.d.), and show that the empty-year warning is gone. Confirm the language gate and the anonymity gate still pass with the changed entries (the Khan exemption forms must still match).
7. Item 6: rewrite the sentences in Section 8 and in appendix Q so they are true of the review supplement: the supplement contains the code, the harness, the frozen derived analysis products and the paper source; the raw run directories are not part of it. Promise nothing about future release. Do not change the archive's description (counts, hashes) in appendix Q beyond what is needed for this.
8. Item 7: count the "(see also Section ...)" parentheticals in the body sections (not the appendix) before and after. Remove those that only point and carry no claim a reader needs; keep any that locates the evidence for a specific claim. List the removed ones in the report. Removing text must not break any label or leave a sentence incomplete.
9. Item 8: reword the second of the two "Three contemporaneous systems" paragraphs in appendix P.2 so the opening is not repeated; in the body related work, state that the "only AEP" comparison is over the fourteen mechanisms of the appendix table. Wording change only.
10. Build both versions (switch false): bash scripts/build_icml_paper.sh and --anonymous, both exit 0 with every gate passing (page, language, anonymity, repo-path, prose-number, fonts), no undefined references or citations, main text at most 8 pages (report the number). Run bash scripts/check_icml_submission_ready.sh and paste the result; if the working-tree check fails only because the changes are uncommitted, say so.
11. Run the targeted tests with -q -ra (zero failures, justify any skip), then the full suite with the CI command; known pre-existing failures: test_the_corpus_is_not_empty, three tests in test_b5_collect_contract, flaky test_cumulative_counter tests. Any other failure is yours.

## Acceptance criteria
- No hit for IEEE, Computer Society, "compiled separately", "this revision", "earlier draft", "previously reported" remains in the PDF text (or each remaining hit is justified in the report); no stray acute accent; Figure 2's label fully visible; three arXiv identifiers visible; Richardson has a printed year value; Section 8 and appendix Q are true of the supplement; body pointers reduced; both builds exit 0 with every gate passing and the main text at most 8 pages; only in-scope files changed; no git write command was run.

## Report
reports/phase-report-<N>-icml-polish-2026-12-17.md: Asked / Done / Not done and why / Findings outside scope / Search hits and decisions / Rewritten sentences (before and after) / Removed pointers / Raw outputs / Environment. In chat, at most 6 lines: hits fixed, figure and accent fixes, references fixed, Section 8 wording, pointers removed (counts before and after), main-text pages, gate and readiness results, test counts, any BLOCKED item, exact list of files created or modified.
