# Phase 108: the paper revised for the phase 107 results and the cold review (2026-12-29)

**The ICML paper now says what the phase 107 cells showed, and both PDFs build within the
page limit.** Main text: 7.92 pages (anonymous) and 7.97 (with names). Nothing is committed.

**The results weaken the paper in three places, and it now says so in the abstract, the
introduction and Section 6:**

1. Detection under a destroyed record needs a record on disk before the call. It does not
   need the barrier: `appendfsync always` did the same, and was cheaper here.
2. Declaring an unknown outcome is not specific to AEP. B4c does it too.
3. AEP-full has no detection advantage over a baseline that looks before it retries (B4r)
   where the endpoint can answer.

**For the author to decide:**

- **The title changed.** It was "AEP: Declared Ambiguity for Non-Idempotent APIs Without
  Idempotency Keys". It is now "AEP: Resolve or Declare Unknown Outcomes of Non-Idempotent
  API Calls Without Idempotency Keys", because declared ambiguity alone is no longer what
  sets AEP apart. To reverse it, edit `\icmltitle` and `\icmltitlerunning` in `main.tex`.
- **The abstract grew from 255 to 359 words**, mostly from the limits on the new claims.

## 1. The recounts

| Cell | Reading | Recount from raw data |
|---|---|---|
| A: B3 with `appendfsync always`, 300 executions per arm | `PREDICTION_HOLDS` | agrees |
| B: B4c, B4r and AEP-full, 360 crashed executions per system | `B4C_DETECTS_BUT_ASKS_MORE`, `B4R_FAILS_ONLY_WITHOUT_AN_ANSWER` | agrees |

Cell B had no recount script. `scripts/recount_reviewer_baselines.py` is new, uses only the
standard library and shares no code with the analysis. Its output is
`reports/reviewer-baselines-recount-2026-12-28.json`.

| | Main numbers |
|---|---|
| Cell A, effects lost | 0 of 300 with `always`, 282 of 300 with `everysec` |
| Median step, crash-free, separate sessions | 2.09 s for B3 with `always`, 4.01 s for AEP-full with `everysec` |
| Declared ambiguous on AUTH and POS-ONLY | B4c 57.92%, AEP-full 1.25% |
| Declared ambiguous on NONE | B4c 57.5%, AEP-full 62.5% |
| B4r on NONE | 67 of 120 undetected duplicates, 0 lost effects |
| Completed, crashed executions | AEP-full 76.9%, B4c 42.2%, B4r 81.4% |
| AEP-full under the matrix's re-run rule | 53.6% |

## 2. Claims weakened or removed

### Because of the phase 107 results

| Before | Now |
|---|---|
| "Under a fault that destroys the record, detection needs the barrier" (abstract, C1, Section 6.3.2) | It "needs a record that is on disk before the call". The barrier is one way, `always` another, with the required cost sentence |
| "What distinguishes AEP is an outcome class in which it can decline to decide" (trilemma table) | Removed. "Declining to decide is not what sets AEP apart" |
| "No baseline queries the endpoint ... we did not run one" | True of the matrix only. B4r ran later and had no silent failure on AUTH and POS-ONLY |
| AEP-full and B3 are the only systems with empty silent columns (Table 1) | B4c is named with them |
| B4b "has no outcome class" for not knowing | "B4b as documented does not say that it does not know; B4c shows that it could" |
| AEP is for the case where a key or a transaction cannot be had | Also not where a truthful look-up is possible, or where `always` is enough for a failing disk |

A new paragraph in Section 1 says what is specific to AEP: the combination of declaring and
looking, with a rule per endpoint class for what an answer may prove. It says that we built
no workflow with both halves and claim no advantage over one.

### Because of the cold review

| Before | Now |
|---|---|
| The APIs agents call are "often" non-idempotent, keyless and unqueryable | "Some of the APIs". "We have no data on how common they are" |
| Lead example: charging a card | Posting a ledger entry. The paper says that large payment APIs accept keys |
| A class "new to our knowledge" | "We found no earlier treatment" of an opaque aggregate that other writers also move |
| Ambiguity "an operator can act on" | Removed. No evidence that an operator can act on a declaration |
| An intent is "never silently dropped" (Property 2) | "Not dropped before its retention floor has passed", and nothing alerts |
| "Declared, durable, bounded ambiguity" (abstract) | "Declared ambiguity" |
| Prevention at 0.0112 against 0.9778, alone | With 0.3333 under a plain kill, and 4 to 20 of 30 in four more sessions |
| The uncontrolled cell "replicates the direction" | Replaced by those numbers |
| Prevention "needs the right fault" | "It is partial". "A call withheld, not a harm shown to be avoided" |
| Two results of 282 of 300, with no comment | All sessions share one seed: "one draw repeated, not independent agreement" |

### Shortened for space

Moved to the appendix or already there: the record-loss table, the history of the five
collections, the full status-check text, the crash points behind the H2 share, the ledger
settings, and parts of the out-of-model list. Removed from the body only: the sentence on
CapLease and the sentence that these designs "give the stronger guarantee" where a key is
honored (Section 9 still says this for durable execution). Removed altogether: "we make no
claim about how an agent would react". The paper still says that it measures no agent
behavior.

## 3. The cold review, point by point

### Addressed

| Point | Where |
|---|---|
| W1: completion, the two missing baselines | Section 6.2.1, Table 1, Appendix N.27 and N.28 |
| W2: `always`, shared seed | Section 6.3.2, Appendix N.11 |
| W4: 0.3333, the range, "unwanted", the record's survival | Section 6.3.3 |
| W5: Xu (2026) in the comparison table, narrower novelty | Table 2 (it was Table 3), Section 7, abstract |
| Claims 1 to 5 | Section 2 above |
| Confusing 1, 2, 4 to 7 | "AEP" expanded, systems defined in Section 2, history moved, 223 explained against 27 and 133, "that cost is optional" answered |
| Confusing 10: voided run | One wording: kept in the raw archive |
| Anonymity: archive details, `aep_core`, `aep:*` | Withheld or removed in the anonymous PDF |

### Not addressed, or only in part

| Point | Why |
|---|---|
| Claim 6: give the direction of the agent study | Its registration allows only that the study supports no claim |
| W3: a real endpoint, a real agent workload, an operator study | Needs new evidence. The framing is more modest |
| W1: the zeros follow largely from the design | The paper does not call them a conformance check. The new baselines make the comparison fairer |
| W1: Table 1 pools different crash points per system | The caption says so. The new rows and the completion tables use the four common points |
| W2: AEP-full with `always` under the fault, and `always` under load | Not run. The paper says so |
| W2: the result is nearly deterministic | Not discussed beyond the reason for 282 |
| W5: the theory is short, S0, S1 and S5 hold by construction | Stated as a limit. No new theory |
| A workflow with both B4c's word and B4r's look | Not built. The paper says so |
| Confusing 3: "detection" is a misleading word | Kept, defined at first use, and the zero completion is stated beside it |
| Confusing 8: too many pointers to the appendix | "Unwanted" is now in the body, but the body still leans on the appendix |
| Confusing 9: the appendix is hard to use | "B5" and "E5-gated" are gone. Its size, the 43 subsections of Section N and a few headings with no text (J.5, K.7) remain |
| Anonymity: `main.tex` holds the author's details | Upload only the PDF. I did not change that branch |

I read Xu (2026) in full, version 2. The other cited papers were not checked again.

## 4. Checks

| Check | Result |
|---|---|
| Normal and anonymous build | both clean, 59 pages, fonts and margins unchanged |
| Hand-typed numbers, consistency, anonymity, layout | pass |
| `check_icml_submission_ready.sh` | 23 pass, 1 fail: 08a, uncommitted changes |
| `check_paper_numbers.py` | 37 pass, 4 fail: the PDFs of the old IEEE paper are stale, as before. The failing line count is fixed |
| `check_prereg_order.py` | fails on the phase 63 file, as before |
| Overleaf copy | rebuilt, matches the anonymous PDF |
| Full test suite | 3,958 passed, 42 skipped, 6 failed. One was mine and is fixed. The other five are below |

The five tests that still fail:

- Three in `test_b5_collect_contract.py` and one in `test_scripted_plan_is_frozen.py` failed
  before this phase.
- `test_count_false_success.py::test_the_stored_counts_are_what_the_data_give` fails since the
  phase 107 data were committed. The stored list of sessions lacks the new one, which has
  1,350 executions and 0 false successes. No number in the paper changes. The fix rewrites a
  file under `reports/raw/`, which this task forbids:
  `python scripts/count_false_success.py --json reports/raw/phase94-false-success.json`.

`test_cumulative_counter.py` passed in the full run and failed once in a later run. It was
already known to be flaky. The full run overlapped with the last edits, so I ran the
paper-related tests again on the final text: all pass.

**Pages looked at:** 1 to 9, 17, 25, 37, 38, 40, 41 and 43 to 45. This found two tables that no
gate had flagged: Table 21 ran off the page and Table 18 touched the next column. Both are
fixed.

**Not checked:** the anonymous supplement with the five new input files. It is built from
HEAD, so it can be tested only after a commit. All five files are tracked, and a search for
the author's name, institution and home path in them found nothing.

## 5. What changed in the code

- `scripts/paper_tables.py`: the new macros and rows. It refuses to write if a reading of
  either cell changes.
- `scripts/check_icml_consistency.py`: holds the registered text of both cells in place and
  rejects the claims they made untrue. The checks for the first record-loss collection and
  the status check now look in the appendix, where that text moved.
- `scripts/make_openreview_metadata.py`: an older bug left `{}` after each number in the
  abstract for the submission form ("300{} executions"). Fixed, with a test.
- `scripts/check_icml_figure_layout.py`: the comparison table is Table 2 again.
- `scripts/build_anonymous_supplement.py`: the five new input files and three flags.
- `tests/test_phase108_paper_results.py` is new. Fixtures in four older test files follow the
  new wording, and `docs/42-icml-build.md` has a Section 30.
- `paper-icml/prose-number-allowlist.txt`: one new entry, for the columns of a table rule.
