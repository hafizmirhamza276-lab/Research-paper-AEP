STANDING RULES (docs/26-journal-readiness-direction.md section 3; they apply to everything below)
- Do NOT run git add, git commit, git push, git stash, git reset, git checkout or git switch. Leave every change uncommitted; the author commits.
- Do not modify anything under experiments/results/**, aep_core/, experiments/ or formal/. Never hand-edit paper/generated/*.tex: the ONLY way paper/generated/ may change in this phase is by running the repository's generator script, and the diff must be shown. Do not touch paper/sections, paper/main.tex or paper-icml/sections. Do not touch the untracked file reports/phase-report-63-n5-pilot-prediction-2026-12-16.md.
- One bounded task per prompt. A defect outside scope goes under "Findings outside scope".
- A gate that cannot fail is decoration: show every new check failing on a broken input.
- Never print or write any API key or token.
- Environment: WSL Ubuntu, ~/aep, branch phase-69-icml-macros (from phase-68-icml-intro).

# Phase <N> - ICML-5a: generated macros for the N1 and TLA+ results, and a prose-number scanner

## Read first
- docs/41-icml-2027-paper-plan.md (the seven proposed generated macros, the "required content changes" list, the numbers rules), docs/42-icml-build.md
- scripts/paper_tables.py (the generator), scripts/check_paper_numbers.py, paper/generated/numbers.tex and how existing macros are sourced from frozen data
- reports/phase-report-61-n1-results-2026-12-16.md (AUTHORITATIVE for every N1 value), experiments/results/n1-negative-only-2026-12-15/analysis/n1-analysis.json (frozen source), reports/phase-report-57-*.md and the formal/ configs (source for the TLA+ counts)
- scripts/build_icml_paper.sh and scripts/check_icml_anonymity.py (to see how gates are wired into the build)

## Context
The ICML paper must state N1 and TLA+ numbers, and every measured value must come from a generated macro, never typed by hand. Today the numbers gate only checks that the CSV and the generated file agree (drift); nothing scans prose for hand-typed numbers. This phase prepares the macros and the scanner; the prose that uses them is written in the next phase (ICML-5b), so do not edit any section text here.

## Bounds
- In scope: scripts/paper_tables.py (extend), the generated output it writes (paper/generated/ ONLY through the generator), a new scripts/check_prose_numbers.py, an allowlist file for it under paper-icml/, scripts/build_icml_paper.sh (wire the scanner in as a build gate), tests, docs/42-icml-build.md, prompts/, reports/.
- Out of scope: any prose edit, any frozen result, anything under formal/ or experiments/.

## Steps
1. Find the next unused phase number <N>. Save this prompt verbatim to prompts/phase-<N>-icml-macros-2026-12-16.md. Do not commit it.
2. Macro set. Start from the seven macros proposed in docs/41 and reconcile with the list below; implement the union and say which docs/41 item each corresponds to. Every value is read by the generator from a committed source file (the frozen analysis JSON; for TLA+, a committed file such as the config headers or a stored report/log). Nothing is hard-coded in the generator. If a TLA+ value has no machine-readable committed source, do NOT invent one: implement the macros that do have a source and report the rest as BLOCKED with the exact missing source.
   Needed values (cross-check each against reports/phase-report-61 and the Phase 57 report, which are authoritative; the numbers in parentheses are the author's recollection and must be verified, not trusted):
   - N1 design: number of cells (72), runs (1,080), executions (10,800), collection wall time in hours (9.94).
   - H1: unsound refutations at q=0 (0), runs at q=0 (180), executions at q=0 (1,800), undetected duplicates (0), lost effects (0), and the rule-of-three bound (about 0.0017) as a computed value, not typed.
   - H2 (rho=0, q=0): removed share with its 95% interval (0.351 [0.338, 0.364]) and the oracle removable fraction (0.351).
   - H2' (rho=1/30 per second): removed share with interval (0.136 [0.113, 0.158]) and the pre-registered upper bound (0.200).
   - H3: unsound refutations at q=0.1 (27) and q=0.5 (133); number of runs with agrees=False (94) and unsound executions in them (223).
   - Verdicts: one macro per hypothesis giving the pre-registered verdict word as it appears in the report (NOT REFUTED).
   - TLA+: number of configurations (26), configurations unchanged from before the N1 work (16), the new-class configuration's states and depth (5,861,174 and 29), if sourced.
   Use the repository's macro naming convention and formatting convention (decimal places, thousands separators) and document each macro in the generator.
3. Regenerate once with the repository's generator; show the diff of paper/generated/. Run it a second time and show the output is byte-identical (determinism). Report whether \CoreLoc and \HarnessLoc are now defined; if the generator does not cover them, record that as a finding and do not fix it here.
4. Show that the numbers gate (drift check) fails for the new macros when a source value changes: use a scratch copy of the frozen JSON or of the generated file, never the real ones.
5. Prose-number scanner scripts/check_prose_numbers.py: scan paper-icml/main.tex (abstract), paper-icml/sections/*.tex and paper-icml/appendix.tex after stripping comments, \cite/\ref/\label arguments and macro names. Flag measured-value-like literals: decimals, percentages, numbers with thousands separators, and integers of two or more digits, unless the line is covered by an entry in an allowlist file (paper-icml/prose-number-allowlist.txt). Each allowlist entry must carry a file, a short context string and a written reason (for example: protocol constant, software version, citation year, section count). Exit non-zero with the file, line and literal for every unlisted hit.
   - First run it on the current paper-icml and report the number of hits by file. Convert nothing in sections (out of scope). If there are 80 or fewer hits, allowlist only those that are genuinely not measured values, each with its reason, and list the remaining hits under Findings outside scope for ICML-5b to turn into macros. If there are more than 80 hits, do NOT bulk-allowlist: report the grouped counts, make the scanner run in a report-only mode for the existing sections, and keep it enforcing for new text through a clear mechanism that you describe.
   - Show it failing on a scratch copy of a section with a hand-typed measured value, and passing on a clean one.
6. Wire the scanner into scripts/build_icml_paper.sh as a gate in the same way as the other gates, consistent with step 5's mode. Both bash scripts/build_icml_paper.sh and bash scripts/build_icml_paper.sh --anonymous must still exit 0 and pass every gate (switch default false). Document the scanner and the allowlist in docs/42-icml-build.md.
7. Run the IEEE numbers gate (scripts/check_paper_numbers.py default) before and after and show it did not get worse; the known red items are the baseline. Run the tests for the new and changed scripts with -q -ra (zero failures, justify any skip), then the full suite with the CI command; known pre-existing failures: test_the_corpus_is_not_empty, three tests in test_b5_collect_contract, flaky test_cumulative_counter tests. Any other failure is yours.

## Acceptance criteria
- Every value above is either produced by the generator from a committed source or listed as BLOCKED with the missing source; no value is typed by hand anywhere.
- Regeneration is deterministic; the drift check fails on a changed source; the scanner fails on a hand-typed number and passes on clean text; both ICML builds still exit 0.
- Only generator output changed under paper/generated/; no prose changed; git status --short lists only in-scope files.

## Report
reports/phase-report-<N>-icml-macros-2026-12-16.md: Asked / Done / Not done and why / Findings outside scope / Raw outputs / Environment. Include a table: macro name, value, source file, matching sentence in the authoritative report. In chat, at most 6 lines: macros added (count) and any BLOCKED value, determinism and drift result, scanner hit count and mode, state of \CoreLoc/\HarnessLoc, test counts, exact list of files created or modified.
