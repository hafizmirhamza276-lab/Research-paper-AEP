STANDING RULES (docs/26-journal-readiness-direction.md section 3; they apply to everything below)
- Do NOT run git add, git commit, git push, git stash, git reset, git checkout or git switch. Leave every change uncommitted; the author commits.
- Do not modify anything under paper/, experiments/results/**, aep_core/, experiments/ or formal/. Never hand-edit paper/generated/*.tex. Do not touch the untracked file reports/phase-report-63-n5-pilot-prediction-2026-12-16.md.
- One bounded task per prompt. A defect outside scope goes under "Findings outside scope".
- A gate that cannot fail is decoration: show every changed check failing on a broken input, and still passing on a good one.
- Never print or write any API key or token.
- Environment: WSL Ubuntu, ~/aep, branch phase-65-icml-port.

# Phase <N> - ICML-3c: clear the two build blockers (LLM check, anonymity check)

## Read first
- reports/phase-report-66-icml-build-fix-2026-12-16.md (section BLOCKED and its proposed fixes), docs/42-icml-build.md
- scripts/build_icml_paper.sh, scripts/check_icml_anonymity.py, scripts/check_no_ai_language.py and their tests
- paper-icml/main.tex and paper-icml/icml2027.sty (how the anonymous mode prints the author block and sets PDF metadata)

## Context
Both ICML builds compile cleanly but exit 1 and promote no PDF, for two reasons.
(a) check_no_ai_language.py rejects a cited reference title containing "LLM" because, in the two-column PDF text, the title wraps across lines, so the exemption (EXEMPT_CITATIONS) does not match it.
(b) On the anonymous PDF, check_icml_anonymity.py reports: title and keywords present in the PDF metadata; no "Anonymous Authors" line; and a false hit on the token "aep" (the protocol's own name, not an identifier).

## Decisions already made by the author
- The protocol name "AEP" is NOT identifying and must not be a forbidden token. The checker must still forbid: the repo slug (research-paper-aep and variants), the GitHub handle/organisation name (hafizmirhamza276-lab and variants), the author's name, the institution (FAST, NUCES, Islamabad), and any e-mail address or URL pointing at the repo.
- Do not loosen the LLM gate: a real use of the term in the paper's own prose must still fail; only exempt cited reference titles, matched robustly.

## Bounds
- In scope: scripts/check_no_ai_language.py, scripts/check_icml_anonymity.py, their tests, paper-icml/main.tex (ONLY the anonymous-mode author block and PDF metadata; no prose, no section content, no refs.bib content), scripts/build_icml_paper.sh (only if needed), docs/42-icml-build.md, prompts/, reports/.
- Out of scope: paper/ (the IEEE build must give the same result as before), paper-icml/sections content, refs.bib (the empty-year entry richardson-transactional-outbox goes under Findings outside scope).

## Steps
1. Find the next unused phase number <N>. Save this prompt verbatim to prompts/phase-<N>-icml-blockers-2026-12-16.md. Do not commit it.
2. LLM check: make the exemption matching robust to line wraps and hyphenation (normalise whitespace and soft hyphens before matching), exempting only text that matches a cited reference title in refs.bib or EXEMPT_CITATIONS. Add tests: a wrapped exempt title passes; the same term in body prose fails; the IEEE paper/ result is unchanged (run the gate on paper/ and show before/after output).
3. Anonymity, metadata: in anonymous mode make the PDF title and keywords metadata non-identifying (for example a neutral title such as "Anonymous submission" and empty keywords), without changing the non-anonymous build.
4. Anonymity, author block: find from icml2027.sty why "Anonymous Authors" is not printed on the anonymous PDF and fix it in main.tex (author list or the style's anonymous switch), without changing the text of the paper. State the cause.
5. Anonymity, checker: remove "aep" as a forbidden token per the decision above; keep or add the specific identifiers listed. Add tests for each: a PDF text containing each identifier fails; a PDF text containing only "AEP" passes.
6. Run bash scripts/build_icml_paper.sh and bash scripts/build_icml_paper.sh --anonymous. Both must exit 0 and promote main.pdf and main-anon.pdf. The anonymous PDF must pass the anonymity check and the non-anonymous one must still fail it. Report for each: exit status, total pages, main-text pages (pages before the references begin), pages before the "% ICML-APPENDIX-STARTS-HERE" marker, remaining warnings.
7. Run uv run --frozen pytest on the ICML test files and the check_no_ai_language tests with -q -ra: zero failures, and any skip must be justified. Then run the full suite with the CI command and paste counts. Known pre-existing failures: tests/test_scripted_plan_is_frozen.py::test_the_corpus_is_not_empty, three tests in test_b5_collect_contract (missing temporalio), a flaky test_cumulative_counter. Any other failure is yours. Say which tests were skipped only because Redis is not running.

## Acceptance criteria
- Both ICML builds exit 0 and promote their PDFs; the anonymous PDF passes the anonymity gate; the non-anonymous one fails it.
- Each changed check is shown failing on a broken input.
- paper/ untouched; git status --short lists only in-scope files and no build artefacts (PDFs and aux files stay ignored); no git command that writes was run.

## Report
reports/phase-report-<N>-icml-blockers-2026-12-16.md: Asked / Done / Not done and why / Findings outside scope / Raw outputs / Environment. In chat, at most 6 lines: causes and fixes, page numbers (total, main text, before appendix marker), both anonymity results, test counts, any BLOCKED item, exact list of files created or modified.
