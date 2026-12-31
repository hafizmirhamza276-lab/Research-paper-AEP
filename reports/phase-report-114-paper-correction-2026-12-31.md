# Phase 114: correcting the ICML paper

Date: 2026-12-31. Branch: `phase-114-paper-correction`. Nothing is staged or committed.
Prompt: `prompts/phase-114-paper-correction-2026-12-31.md`.

## 1. Result

- The registered text of phase 112 is in the abstract, C1, Section 1, Section 6 and Section 8. The new
  baseline, B4cr (a durable workflow that records "unknown" and also reads back), is in the outcomes
  and trilemma tables, and its full results are in the appendix.
- C1 now says what the data support: AEP never applies an effect twice, and it cannot notice when a
  read-back misled it. The paper says that both follow from the designs and that this is no new
  impossibility result.
- The style file is the current official one. The keying claim is withdrawn. The full repeat of
  the matrix and all ten later kill sessions are reported.
- Both PDFs build and pass every gate of the build script. The main text is 7.96 pages (limit 8).
- Certified absence is not in the paper. The title is unchanged.

## 2. Claims, before and after

| Where | Before | After |
|---|---|---|
| Abstract | A workflow that declares unknowns had "far more ambiguity where the endpoint can answer"; one that looks first "failed silently only where it cannot" | The registered B4cr text: 0 silent failures in 360 crashed executions; 21.9% ambiguous for both; completed 78.1% (B4cr) and 75.3% (AEP-full); "We found no advantage of AEP-full over it" |
| Abstract | Detection needs "evidence" that is truthful and fresh | It needs "a read-back that is truthful and fresh" |
| Abstract | No price stated | "AEP never applies an effect twice, but cannot notice when a read-back misled it; B4cr often can" |
| C1 | "Central result: detection and prevention come from different mechanisms" | "Central result: what never re-sending buys, and what it costs", with the B4cr text and the 60 s result (AEP-full 64 of 180 silent, B4cr 1). The old result follows as a second paragraph |
| Section 1, what is specific to AEP | "We did not build a workflow with both and claim no advantage over one" | The registered B4cr text. What is left to AEP: one call per execution, and a rule per endpoint class for what an answer may prove |
| Section 6.1 | (nothing) | AEP-full's zero counts were the same in a full repeat with the same seeds |
| Section 6.1 | The ambiguity rate depends on "how the read-back is keyed" | Withdrawn |
| Section 6.2 | B4c and B4r only | New subsection on B4cr and misleading read-backs, at 10 s, 60 s and 30% stale |
| Section 6.3, plain kill | "In 4 more sessions AEP-full's count ranged from 4 to 20" | "In 10 later sessions AEP-full's ranged from 0 to 20"; B3 had 28 each time |
| Section 8 | "AEP is for the case where these cannot be relied on" | The registered replacement: AEP does not help where an endpoint is declared authoritative and its read-back is late or stale |
| Section 8 | Its value is "a declared residual, not a better guarantee" | "at most one effect per execution and a declared residual, not better detection" |
| Impact Statement | An explicit outcome instead of a silent artifact | Adds: with a late or stale read-back, AEP records a real effect as not applied, without a sign |
| Table 1 | Three systems declare ambiguity and have zero silent columns | Four, with B4cr. The caption says the read-back was prompt and truthful |
| Appendix, trilemma table | No B4cr | Row added |
| Appendix, B4c and B4r | "We did not build a workflow that records 'unknown' and also reads back" | The registered B4cr text |
| Appendix, B4cr | (nothing) | New section: two tables by class and condition, crashed and crash-free, with intervals |
| Appendix, keying | "It refuted its own prediction"; the rate is "a property of the protocol and of how the recovering worker phrases its question" | "No conclusion", with the confound. Coverage gaps: four closed and two open, not five and one |
| Appendix, repeat | (nothing) | New section with a table of the matrix beside its repeat |
| Appendix, kill sessions | Four sessions, 4 to 20, mean difference 17.2 [6.1, 28.4] | All ten in a table, 0 to 20, mean 16.6 [12.0, 21.2], marked post hoc. The old interval stays, labelled as four sessions |
| Appendix, conservatism | AEP's errors are "never toward silence" | True for a truthful read-back only; the exception is stated |
| Appendix, value of declaring | (nothing) | "It is not an argument for AEP over B4cr" |
| Appendix, non-claims | (nothing) | New row: better detection than a durable workflow |
| Appendix, artifact | The transcript of the citation lookups is in no archive or repository | It is tracked; corrected. New: B4cr's raw runs are in neither |

**One placement to check.** The registered 10 s paragraph is whole in the appendix. Section 6.2 has
one sentence on it: neither failed silently in 180 executions each, AEP-full shows no advantage, and
B4r failed in 13. The 60 s and stale paragraphs are whole in Section 6.2. In the 10 s paragraph I
left out "AEP-full's failures were ...", because there were none.

## 3. Findings of the review, checked against the data

| Finding | Verdict |
|---|---|
| B-1, style file | **Right that ours was out of date, wrong about why.** The review calls it last year's file, relabelled. Ours was byte-identical to the archive ICML served on 16 December. ICML replaced that archive on 18 December. Only comments, the date and the proceedings notice differ |
| B-2, keying | **Right.** 35.00% and 44.33% come from different sessions. The gap is at `mid_dispatch`: 0 of 30 and 89 of 150 ambiguous. Elsewhere the rates are 42.0% and 41.3%. On `auth`, where the key cannot matter, the share of applied calls also moved, from 29 of 30 to 68 of 150. Every ambiguous execution in both sessions is a call that was not applied. Why the timing moved is unknown |
| B-6, repeat of the matrix | **Right.** 126 cells, 432 runs, 3,780 executions. AEP-full again had 0 silent failures and 193 ambiguous of 540. The seeds are the same, so this is not an independent sample, and the paper says so. 102 of 126 cells have identical counts |
| B-6, kill count | **Right.** AEP-full had 0 of 30 in the repeat, outside the stated 4 to 20. There were ten complete later sessions, not four |

Style file source: `https://media.icml.cc/Conferences/ICML2027/styles/icml2027.zip`, downloaded 2026-12-31.

- zip SHA-256: `c0e73471172b87e63511fb402efa7aa705fe485942c206648d670304a63d8f31`
- `icml2027.sty` SHA-256: `ae6767d55ac414ed7dcfa51d6c2cd14e4a29ca19f02e9d300e60549639905844`

Both are recorded in `docs/42-icml-build.md`, and a test holds the second.

## 4. arXiv 2611.39728

Richard Abrich, "Screenshots Are Not State: Transactional Verification and Compilation for GUI
Agents", v3, 14 December 2026. Section 7 cites it for one rule: after an empty read-back it retries only
if a late commit is unlikely enough, and escalates if the delay is unknown. The parts I read are listed
in the comment on its entry in `refs.bib`.

## 5. Three title proposals (title not changed)

Now: "AEP: Resolve or Declare Unknown Outcomes of Non-Idempotent API Calls Without Idempotency Keys".

1. "At Most One Effect, and Its Price: Unknown Outcomes of API Calls Without Idempotency Keys". This is
   my choice: it states the result and the cost.
2. "What a Read-Back Can Prove: Unknown Outcomes of Non-Idempotent API Calls". It puts the endpoint
   classes first.
3. "Never Re-Send or Look Again? Recovering API Calls Without Idempotency Keys". It puts the comparison
   with B4cr first.

## 6. What was cut from the main text

Words only. Type size and spacing are unchanged.

- **Abstract:** "automation"; the sentence on retrying or not after a crash; model checking; process
  kills; the results of B4c and B4r alone; the rule against re-entry. It has 250 words.
- **Section 1:** C1's crash-matrix counts, stale-read count and prevention rates; C4's counts of unsound
  refutations and its foreign-writer rates; "We argue for asking first and declaring what is left".
- **Sections 3 to 5:** one example of an aggregate; the list of what the appendix on P2 holds; what the
  evaluation code consists of.
- **Section 6, comparisons:** B4's execution count; the counts at the two crash points that not all
  systems share; the matrix's completion figures; the remark that no baseline in the matrix looks first.
- **Section 6, detection and record loss:** the equivalence margin; the sentence that detection comes
  from the record under these faults; counts of the stopped first collection; the number of calls the
  provider refused; the remark that B3's equal counts share one seed.
- **Section 6, prevention:** the pre-registered bound; the probe behind "the kill destroyed no records".
- **Section 6, cost and RQ5:** why the barrier waits; the cell count; "H1's zero duplicates are
  vacuous"; that no larger fall in ambiguity was possible.
- **Section 7:** Li's result on writes with no read-back; how XRP clients refute a call; details of XA
  and of evidence-guided recovery.
- **Section 8:** the mock provider's missing features; the design of the agent study; that
  `appendfsync always` did as well as the barrier (still in the abstract and Section 6.3); the
  sentence on aggregates that can decrease.
- **Section 9:** the list of what the repository contains.

The counts and limits of the experiments in this list are in the appendix or in another section.

## 7. Checks

| Check | Result |
|---|---|
| `build_icml_paper.sh`, named and `--anonymous` | Both pass all gates. 7.96 pages of main text, 64 pages in total |
| Consistency gate | 0 problems. It now holds the registered text and refuses the withdrawn claims |
| B4cr recount from the raw ledgers (`scripts/recount_combined_baseline.py`, new) | Agrees with the phase 112 analysis on every count |
| Phase 112 analysis, run again | Byte-identical to the committed JSON; readings as given in the prompt |
| Generated files | Identical to a fresh run of the generator. None was edited by hand |
| False successes, with the B4cr session added | 0 in 3,420 executions. New file: `reports/raw/phase114-false-success-2026-12-31.json` |
| Full test suite | 3,462 passed, 15 skipped, 4 failed. The 4 were known: three need the package `temporalio`, one needs tracked run directories that this repository does not have |
| `check_paper_numbers.py` (IEEE paper) | 37 passed, 4 failed, as before this phase: the IEEE PDFs are older than their sources |
| `check_prereg_order.py` | Fails, as before, on the untracked phase 63 prediction, which I did not touch |
| Anonymous supplement, built in the scratchpad | 0 identifiers; its README's command gives the same `numbers-n1.tex` |
| Existing files under `experiments/results/`, `reports/raw/` | None changed |

New tests are in `tests/test_phase114_paper_correction.py`. In four older test files I replaced
quotes of sentences that no longer exist and the name of the false-success file. In the phase 106 test, the planted defect now adds two sentences, because
the paragraph is shorter.

I also rebuilt `overleaf-icml/` and `overleaf-icml.zip` with their script. The prompt does not ask for
it, but a test requires the bundle to match the sources.

## 8. What remains open

1. **The IEEE version still has the withdrawn keying claim** (`paper/sections/06-evaluation.tex`, from
   line 261). Its statements on the kill sessions also need the ten-session range.
2. **B4cr's raw runs are not tracked and not in the archive.** They exist only on this machine.
   Readers can check the analysis file but cannot recount it.
3. **The effect of the read-back key is unmeasured.** It needs both keys interleaved in one session.
4. **Why the repeat of the matrix was not reported earlier** is not recorded anywhere I looked.
5. **References.** A comment in `refs.bib` (line 382) says that the author has not yet verified some full
   texts. It is older than this phase, and I did not check whether that has been done since.
6. **Style file.** Check the URL for a newer version just before submitting.
7. **Other findings of the review** (the public repository, identity details, fit for the venue) were
   not part of this phase.
8. **Length.** 0.04 pages are left. An added sentence may fail the page gate.
9. **Nothing is committed.** The new files must be added with the commit, or the supplement, which is
   built from tracked files, will lack them.
