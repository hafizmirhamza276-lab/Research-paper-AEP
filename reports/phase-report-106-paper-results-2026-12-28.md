# Phase 106: the status check and the agent study in the paper (2026-12-28)

**Result.** Both studies are in the ICML paper with their registered wording. Both PDFs are
rebuilt and pass every build check. The review version has 7.96 pages of main text, the
author version 8.00, and the limit is 8. Nothing is committed.

**Still failing:**

* the pre-registration check, because of the phase 63 file (Section 6);
* readiness check 08a, because the tree is not committed;
* five tests, none of them through this work (Section 5).

## 1. The recounts, done before writing

Both agree with the registered analyses on every number they compare.

**Status check** (`scripts/recount_record_loss.py`, which existed):

| | AEP-full | Status check | B3 |
|---|---|---|---|
| **Fourth collection:** record destroyed | 300 | 300 | 300 |
| Calls sent | 0 | 300 | 300 |
| Refused by the provider | 0 | 18 | 18 |
| **Lost effects** | **0** | **282** | **282** |
| Failed deliveries | 0 | 0 | 0 |
| **Third collection, stopped:** record destroyed | 270 | 270 | 280 |
| Lost effects | 0 | 254 | 263 |

**Agent study** (`scripts/recount_effect_block.py`, new). It imports nothing from the
repository. It takes the right answer from the words of each ticket and the effects from the
transcripts, and only then compares with the ledger.

* All 1,560 planned episodes are there.
* Errors without any fault: gpt-6-luna 26 of 60, gpt-6.1-terra 3 of 60. The registered limit
  is a quarter, so the outcome is `CANNOT_DO_TASKS`.

## 2. What the paper now says

**Status check.** Section 6.3.2 has version A of the registered text and every passage
that the registration requires in all versions, including the stopped third collection and
its counts. It also says:

* AEP-full lost none because it sent no call;
* this is one machine, one Redis version and one fault at one point;
* in this cell no fsync was due between the intent and the call, so the check had almost no
  chance of a lucky one.

The abstract and contribution C1 each name the check in half a sentence, because the
registration asks that "detection needs the barrier" names it as tested and not sufficient.
Appendix N.10 has the table, the intervals and the limits.

**Agent study.** Section 9 has three sentences. The second is the registered one, word for
word. Nothing is in the abstract or the contributions. Appendix R has three tables, each marked "This
table supports no claim", and the three required statements.

**The post hoc limitation.** *Ask* gave the agent the facts only when it refused a write.
In 122 of its 300 primary episodes the agent never got them:

| | Never got the facts | Of these, tried no write |
|---|---|---|
| gpt-6-luna | 19 of 180 | 1 |
| gpt-6.1-terra | 103 of 120 | 100 |

All 62 of them that were separate requests ended in error. *Tell* gave the facts in all 300.
So the two arms differ in what the agent knew, and their difference would not measure asking
even if both models could do the tasks. The appendix says so.

**No exception in the AI-wording check was needed.** The two model names pass it as it is.
A different check, which rejects any main-text sentence that reads as if agents were
evaluated, now excuses the one paragraph that contains the registered sentence.

## 3. Sentences that had become untrue

| Where | Before | Now |
|---|---|---|
| Introduction | "Our evaluation uses scripted callers" | "Our evaluation of AEP uses …" |
| Abstract, C1, title of 6.3.2 | "When a fault destroys the record, detection needs the barrier" | "Under a fault that destroys the record, …", with the check |
| Section 5 | the evaluation harness, mock provider and baselines are 36,655 lines | the evaluation code is 38,666 lines, because the study code is now in the tree |
| Appendix, related work | another study "runs three model families, which we do not" | AEP's evaluation runs none, and our separate study supports no claim |
| Appendix, scope of detection | "Every other detection cell" left the record readable or never restarted the store | the other collections of that cell are named |
| Appendix, validity | B3 and AEP-full separate completely | the same, and the status check does not separate from B3 |
| Appendix, deployment | B3 loses the effect under this fault | the status check did not change that |
| Appendix, archive | "the two record-loss collections" | the four collections and the agent study |
| Appendix, platform and timing | sleep and hibernation were disabled | except in the third collection, when the computer was suspended |

## 4. What left the main text to make room

Please read this list. These are the changes you did not ask for by name.

* **Moved to the appendix:** the ambiguity difference and its interval; the paragraph on the
  control arm and the collection of RQ5; the sentence that preferring a declared incident is
  a normative claim.
* **Now only in the appendix table:** the four RQ5 verdicts.
* **Removed because they repeat other text:** the second mention of the effects lost to stale reads, and the
  reason why an endpoint with stale or decreasing reads must not be declared
  negative-only. The advice itself stays.
* **Shortened:** several headings and sentences in Sections 1, 4, 5, 6, 8 and 9.
* **Table 3** is declared before the heading of Section 7. Otherwise it slid to page 9,
  where the page count did not see it.

The author version has no line to spare at 8.00 pages.

## 5. Checks

| Check | Result |
|---|---|
| Review and author PDF builds, with all their checks | pass |
| Pages looked at | 1, 6 to 8, 38 and 54 to 56 of the review PDF |
| Generated numbers against the data | identical |
| ICML readiness | 23 pass; 08a fails until you commit |
| Reviewer supplement, scratch build | 0 identity hits; `numbers-n1.tex` regenerates identically inside it |
| Overleaf copy, rebuilt | compiles to the same text as the review PDF |
| `check_paper_numbers.py` | the numbers pass; 4 failures say that the old IEEE PDFs are out of date |

I did not rebuild the IEEE version. Two of the tables it is behind on did not change in this phase,
so it was out of date before.

**Test suite:** 3,799 passed, 39 skipped, 7 failed.

* Two failed because the Overleaf copy was old. They pass since I rebuilt it.
* Four are the ones that the phase 105 report lists: three need the package `temporalio`, which is not
  installed here, and one finds no tracked runs to read.
* One is in `test_cumulative_counter.py`, which depends on timing. In three repeats it
  passed twice. Neither the test nor `aep_core` was changed.

I did not rerun the whole suite after rebuilding the Overleaf copy, only the affected files.
New tests are in `tests/test_phase106_paper_results.py`: the recounts, the generator's
refusals, and eight altered statements that the consistency check must catch.

## 6. The phase 63 failure

**Why it fails.** `scripts/check_prereg_order.py` lists an agent pilot,
`experiments/results/n5-pilot-2026-12-16`, with the prediction file
`reports/phase-report-63-n5-pilot-prediction-2026-12-16.md`. That file was never committed,
so no fingerprint of it is recorded, and a later edit would not be noticed. The check is
right. It is the only failure; both studies of this phase pass.

**No result is affected.** The pilot has no data in the repository. The file still has two
unfilled "[AUTHOR: insert …]" places, and it says "Date committed: 2026-12-16".

**What would not be honest:** committing the file now as it is, because the date would be
false; or recording a fingerprint only to make the check pass.

**Proposal, not applied.** It depends on whether you still want the pilot:

* **If it is dropped, which I recommend** unless you plan to run it: remove its entry from the check, together with
  `experiments/agent/tests/test_prereg.py`, which demands the entry. Leave a dated note
  that the pilot was planned, never registered and never run. The `RETIRED` list does not
  fit: it needs a committed file and a successor, and the agent study asks a different
  question.
* **If it is still planned:** fill in the two places, put in the true date, commit the file
  before any call to a model, and add its fingerprint by hand.

Until then the check should keep failing.

## 7. Before you commit

1. **Do not use `git add -A`.** It would add the phase 63 file.
2. **Two earlier works are not cited.** The agent-study registration names
   doi 10.5281/zenodo.22945661 and 10.5281/zenodo.24165777 as earlier work on the question. The
   paper cites neither. I did not add them, because the registration does not ask for it and
   they need a check against double-blind review.
3. **Every wrong write in the agent study is a text message** that the model worded itself.
   The appendix says this. It is a property of those tickets.

## 8. Files

* **Paper:** `paper-icml/main.tex`, `appendix.tex`, `prose-number-allowlist.txt`, and
  sections 01, 04, 05, 06, 07, 08 and 09.
* **Written by the generator:** `paper/generated/numbers.tex`, `numbers-n1.tex`.
* **Scripts:** `scripts/paper_tables.py`, `check_icml_consistency.py`,
  `build_anonymous_supplement.py`; new: `recount_effect_block.py`.
* **Rebuilt copy:** `overleaf-icml/`, `overleaf-icml.zip`.
* **Other new files:** `reports/effect-block-recount-2026-12-28.json`,
  `tests/test_phase106_paper_results.py`, the prompt and this report.
* **Changed:** `docs/42-icml-build.md`, new Section 29.
