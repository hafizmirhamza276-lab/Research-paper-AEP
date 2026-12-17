STANDING RULES (docs/26-journal-readiness-direction.md section 3; they apply to everything below)
- Do NOT run git add, git commit, git push, git stash, git reset, git checkout or git switch. Leave every change uncommitted; the author commits.
- Do not modify anything under experiments/results/**, aep_core/, experiments/ or formal/. paper/generated/ may change ONLY by running the repository's generator; show the diff. Do not touch paper/sections or paper/main.tex. Do not touch the untracked file reports/phase-report-63-n5-pilot-prediction-2026-12-16.md.
- One bounded task per prompt. A defect outside scope goes under "Findings outside scope".
- A gate that cannot fail is decoration: show every new or changed check failing on a broken input.
- Never print or write any API key or token.
- Environment: WSL Ubuntu, ~/aep, branch phase-71-icml-macros2 (from phase-70-icml-n1-prose).

# Phase <N> - ICML-5c: the requested macros, and an empty prose-number baseline

## Read first
- reports/phase-report-70-icml-n1-prose-2026-12-16.md (section "Macros requested", the claims ledger, and the list of the 22 hits still in the baseline)
- paper-icml/prose-number-baseline.txt, paper-icml/prose-number-allowlist.txt, scripts/check_prose_numbers.py
- scripts/paper_tables.py and paper/generated/numbers-n1.tex (how the existing 37 macros are sourced and documented)
- reports/phase-report-61-n1-results-2026-12-16.md, reports/phase-report-58-n1-prediction-2026-12-15.md, reports/phase-report-57-*, the frozen manifest/analysis files under experiments/results/n1-negative-only-2026-12-15/ (read only)

## Context
Phase 70 integrated N1 into the ICML text but 22 hand-typed measured values remain in the scanner baseline because no macro existed. The next phase will compress the paper heavily, moving and rewriting text; numbers must come from macros before that happens, so that no hand-typed number is copied around.

## Bounds
- In scope: scripts/paper_tables.py (extend), generator output under paper/generated/ (ONLY through the generator; put new macros in the same new file numbers-n1.tex or a sibling new file, not in numbers.tex, because the IEEE gate fails unused macros there), paper-icml/sections/*.tex and appendix.tex (ONLY replacing a typed literal by the corresponding macro, no wording changes), paper-icml/prose-number-baseline.txt and the allowlist, scripts/check_prose_numbers.py (only to make strict mode the default once the baseline is empty), tests, docs/42-icml-build.md, prompts/, reports/.
- Out of scope: any other wording change, the introduction and abstract content, refs.bib, frozen results.

## Steps
1. Find the next unused phase number <N>. Save this prompt verbatim to prompts/phase-<N>-icml-macros2-2026-12-16.md. Do not commit it.
2. For each item under "Macros requested" in the phase 70 report (q levels, rho levels, runs per cell, executions per run, the rho difference, three TLC step counts, matrix plan size, the two B4b counts, archive figures), add a macro whose value is read by the generator from a committed source file. Nothing hard-coded in the generator. If a value has no committed machine-readable source, do NOT invent one: report it as BLOCKED with the exact missing source and leave its baseline entry in place. A derived value (such as a difference) must be computed from the source values by the generator, not typed.
3. Verify every new macro against the authoritative report line and put the table (macro, value, source file, matching report line) in the report.
4. Regenerate once; show the diff of paper/generated/; run again and show byte-identical output. Show the drift gate failing for a new macro on a changed scratch source.
5. Replace the corresponding literals in paper-icml by the macros (literal for macro only, no other text change) and remove those entries from the baseline. Run the scanner after each file edit batch. Entries that remain must each have a one-line reason in the report. Keep the allowlist entries that are genuinely non-measured values (protocol constants, versions, years).
6. If the baseline becomes empty, make strict mode the default in scripts/check_prose_numbers.py (any unlisted literal fails) and show it failing on a scratch copy with a typed measured value. If entries remain, keep the current mode and say why.
7. Build both versions with bash scripts/build_icml_paper.sh and bash scripts/build_icml_paper.sh --anonymous (switch default false): exit 0, every gate passing, no undefined references, and the PDF text for the replaced numbers is identical to before (show a before/after comparison of the replaced values, for example via pdftotext on the sections that changed). Report total pages and pages before the references; they must not change by more than rounding.
8. Check that the IEEE numbers gate (scripts/check_paper_numbers.py default) did not get worse. Run the targeted tests with -q -ra (zero failures, justify any skip), then the full suite with the CI command; known pre-existing failures: test_the_corpus_is_not_empty, three tests in test_b5_collect_contract, flaky test_cumulative_counter tests. Any other failure is yours.

## Acceptance criteria
- Every requested macro is generated from a committed source or reported BLOCKED; regeneration deterministic; drift gate fails on a changed source.
- Baseline smaller than 22 (ideally empty and strict mode on); the PDF shows the same values as before.
- Only in-scope files changed; paper/ untouched except generator output; no git write command was run.

## Report
reports/phase-report-<N>-icml-macros2-2026-12-16.md: Asked / Done / Not done and why / Findings outside scope / Macro table / Raw outputs / Environment. In chat, at most 6 lines: macros added and any BLOCKED, baseline size before and after and scanner mode, determinism and drift result, build and page numbers, test counts, exact list of files created or modified.
