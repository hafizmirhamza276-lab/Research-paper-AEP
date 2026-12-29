# Phase 109: polish of the ICML paper (2026-12-29)

**The abstract is down from 359 to 250 words, the garbled sentence is fixed, and the appendix
has 55 subsections instead of 92.** Main text: 7.92 pages (anonymous) and 7.97 (with names).
No result, claim or experiment was added. Nothing is committed.

**For the author to check:**

1. **One registered sentence was changed.** The registration's template reads "lost one in
   [k]". With k = 0 that was the garbled text. The paper now says "lost an effect in 0 of
   them". The gate and this report record the change.
2. **Two statements left the abstract.** "No production deployment is claimed" is still in
   Section 1 and the impact statement. The opaque aggregate, and that we found no earlier
   treatment of it, are in C2 and Section 7. No registration asks for either in the abstract.
3. **One wrong statement was corrected.** Appendix N.11 called the plain kill of Redis the only
   fault under which AEP-full and B3 diverge. The record-loss cell separates them too, so the
   sentence now names it as the exception.

## 1. Abstract and metadata

The abstract keeps the four conditions on detection, the fault that destroys the record with
both counts, that the barrier did not save the record and AEP completed none of the calls,
`appendfsync always` as an alternative, "one machine, one Redis version and a fault placed
where it does the most harm", both closer baselines, scripted callers, and that prevention is
partial. The OpenReview metadata was rebuilt in `.scratch/openreview-metadata.txt` and matches
the anonymous PDF. The abstract has no words to spare: an added word breaks the limit, and no
gate counts them.

## 2. Main text

| Place | Change |
|---|---|
| C1 | Defines detection and prevention first, then gives conditions, results and limits in short sentences |
| "What is specific to AEP" | Names what each of the two closer workflows did |
| 6.2.1 | Fixed sentence. The completion paragraph now states the changed re-run rule before the numbers that depend on it |
| 6.3 | Says what the record and the barrier are before comparing them. Defines "unwanted" more plainly. Says what "no delivery failed" means |
| 6.6 | The bound per run and the oracle's share are separate sentences |
| Figure 2 caption | Says "detection" and "prevention" in place of "the first" and "the second" |

Every number macro is used as often as before in every file, except that the abstract now
gives the 300 executions once instead of twice.

## 3. Appendix

- Section N went from 43 subsections to 19, L from 13 to 6, K from 8 to 6, Q from 7 to 6. The
  three headings of Section B became paragraphs.
- Text was moved by a script that compared all words outside headings before and after: none
  was lost. All labels remain. Small edits by hand then fixed openings that depended on the old
  place, and removed one pointer to the next paragraph and one sentence that repeated its
  heading.
- Headings that had only a table under them now have a sentence that introduces it.
- "B5" and "E5-gated" were already gone after phase 108. What was left was "gated" and
  "ungated", never defined. The text now defines the timing gate and says which runs pass it.

## 4. The false-success test

The new file is `reports/raw/phase109-false-success-2026-12-29.json`; the old one is untouched.
The only difference is the phase 107 session: 1,350 executions, 0 false successes. A new test
checks that both files give the same macros, so no paper number changes. The paper's generator
still reads the old file, so nothing in `paper/generated/` changed.

## 5. Checks

| Check | Result |
|---|---|
| Normal and anonymous build | both clean, 58 pages (59 before), same fonts, margins unchanged |
| `check_icml_submission_ready.sh` | 23 pass, 1 fail: 08a, uncommitted changes |
| Consistency, hand-typed numbers, spelling, repository paths, citations | pass |
| `check_paper_numbers.py` | 37 pass, 4 fail: stale PDFs of the IEEE paper, as before |
| `check_prereg_order.py` | fails on the phase 63 file, as before |
| Overleaf copy | rebuilt, matches the anonymous PDF |
| Full test suite | 3,960 passed, 42 skipped, 5 failed |

The five failures:

- Three in `test_b5_collect_contract.py` and one in `test_scripted_plan_is_frozen.py` failed
  before this phase.
- `test_cumulative_counter.py::test_sigkill_mid_flight_loses_nothing_and_double_counts_nothing`:
  the child process ended before the kill reached it. The file is known to be flaky (phases
  105 to 108). In an earlier full run of this phase another of its tests failed,
  `test_the_probe_detects_loss_when_it_is_injected`; in the run between, all passed. On its own
  the file passed 6 of 6 times.

Thirteen test fixtures quoted wording that changed. Only the quoted text was updated; what each
test breaks and the complaint it expects are the same.

**Pages looked at:** 1 to 8, 11, 12, 17, 24 to 46 of the anonymous PDF. Pages 3, 4, 24 and 38
to 42 were seen in the final PDF, the others before the last small edits. The rest were not
looked at.
**Not checked:** the supplement with these changes, because it is built from HEAD.

## 6. Files

- Changed: `main.tex`, `appendix.tex` and Sections 1, 4 and 6 in `paper-icml/`, with their
  copies in `overleaf-icml/` and the zip; `scripts/check_icml_consistency.py` (one sentence);
  five test files; `docs/42-icml-build.md` (new Section 31).
- New: this report, the prompt, and the count file.
