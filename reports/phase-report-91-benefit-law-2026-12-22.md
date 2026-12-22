# Phase 91: Propositions 1 and 2 restored, and the benefit law (2026-12-22)

Prompt: `prompts/phase-91-benefit-law-2026-12-22.md`. Branch:
`phase-91-benefit-law`, on top of `5fb8309`. Nothing is staged or committed.

## 1. Result

* **Part A.** Section 4.3 states Propositions 1 and 2 again, word for word as the
  appendix proves them. The Proposition 3 paragraph is three lines. The proof
  sketch of Proposition 2 now covers every unresolved record, and is not circular.
* **Part B.** The law is derived without data: a removable execution keeps its
  refutation with probability exp(-rho W). Pooled, the N1 data are consistent with
  it (0.381 kept, 0.408 predicted). One crash point of five falls below it, and so
  do arrival-free windows over all arm-N cells together. Both are in the paper.
* The anonymous main text is 7.95 pages (7.85 before). The readiness check fails
  on 08a only.

**One premise of the prompt needs a correction.** "It was not pre-registered" is
true of the comparison, not of the formula. The phase-58 pre-registration
(`reports/phase-report-58-n1-prediction-2026-12-15.md`, H2') has the pooled point
prediction `removable_C x mean exp(-rho W)`, marked "reported, not deciding", and
the frozen `n1-analysis.json` holds it per crash point. The phase-87 report missed
this. The paper labels the comparison exploratory and post hoc everywhere, and
the appendix also states what was registered.

## 2. Part A

| Item | Change |
|---|---|
| 1 | Both statements are in Section 4.3, introduced as the main formal result for the class. |
| 2 | One sentence in the proof sketch points to Step 1 of the proof of Proposition 3 for the two missing cases: a response with no declared meaning, and a record written by recovery. |

**Circularity.** Step 1 argues from the protocol's writes (`supp:provable`) and
the endpoint's possible responses (`sec:model-endpoint`). It uses neither
proposition. Only Step 2 uses Propositions 1 and 2. The dependency is Step 1 ->
Proposition 2 -> Step 2, and the text now says so.

`scripts/check_icml_consistency.py` has a new group that compares the statements
and rejects a Step 1 that argues from a proposition. On the text of `5fb8309`:

```
  FAIL  Propositions 1 and 2 are stated in the body as they are proved
        Section 4.3 cites Proposition 1 and does not state it
        Section 4.3 cites Proposition 2 and does not state it
        appendix: the proof sketch of Proposition 2 covers two ways an unresolved record arises and does not say where the others are
```

The prompt's "Appendix J" is Appendix I in the current PDF.

## 3. The derivation

Take a removable execution: ambiguous without the aggregate, call not applied.
W is the time between its two reads. Beyond S0 to S4:

* **B1** both reads are usable and exact (stronger than S5);
* **B2** foreign increments are a Poisson process of constant rate rho;
* **B3** arrivals are independent of the read times and of whether the call applied;
* **B4** every foreign increment is at least d.

The rule refutes if and only if nothing arrived between the reads, so the kept
share is exp(-rho W), and for a group the mean of exp(-rho W_i). If increments can
be smaller than d it is a lower bound. If arrivals are bursty, nothing is claimed.

**Ticks.** A tick delivers what arrived since the previous tick. The law then
holds exactly with C, the time from the last tick before the first read to the
last tick before the second, in place of W. |C - W| is below one tick period. In
the data C - W averages 0.07 s and is at most 0.96 s, which moves the pooled
prediction from 0.408 to 0.407.

## 4. The comparison (exploratory, post hoc)

Arm N, q = 0, rho = 1/30 per second, removable executions. rho is the configured
rate; nothing is fitted. Intervals: 10,000 resamples of runs within cell.

| Crash point | Refuted | Runs | Median W | Kept | Law | Ticks | 95% interval of kept - law |
|---|---|---|---|---|---|---|---|
| after_intent_before_barrier | 65/150 | 15 | 26.6 s | 0.433 | 0.413 | 0.411 | [-0.060, +0.094] |
| **after_barrier_before_dispatch** | 48/150 | 15 | 27.3 s | 0.320 | 0.403 | 0.403 | **[-0.157, -0.002]** |
| mid_dispatch | 2/5 | 5 | 29.1 s | 0.400 | 0.387 | 0.389 | [-0.384, +0.416] |
| after_response_before_resolution | 3/8 | 7 | 27.1 s | 0.375 | 0.404 | 0.404 | [-0.277, +0.262] |
| after_resolution_before_barrier | 4/7 | 5 | 26.7 s | 0.571 | 0.415 | 0.414 | [-0.192, +0.585] |
| pooled | 122/320 | 47 | 26.8 s | 0.381 | 0.408 | 0.407 | [-0.079, +0.026] |

`before_intent_write` has no intent and no second read, so nothing to compare.

### The cell that disagrees

| Where | Finding |
|---|---|
| The rule | In all 320 executions recovery refuted exactly when no increment was delivered between the reads. The shortfall is in arrivals, not in refutations. |
| The delivery | Replaying the provider's seeded generator over the recorded ticks reproduces all 76,200 arm-N deliveries. Two arrivals fall within the 20 ms timing tolerance at a tick's end. |
| The seeds | With the same ticks and read times and fresh seeds, 1,000 repetitions average 60.2 arrival-free windows (law: 60.4). 2.4% give 48 or fewer, as the real seeds did. |

**What is explained:** the shortfall comes from the arrivals these seeds drew.
**What is not:** why they drew more than expected. It is not confined to that cell.
Over every arm-N execution with two reads (stale-read levels and applied calls
included) 710 of 1,881 windows have no arrival where the law expects 757. The
interval of that difference, [-0.046, -0.004], also excludes zero, and 2.0% of
fresh seed sets fall as low. An unlucky seed set is the reading left; one
collection cannot confirm it.

The disagreement is marginal: the exact two-sided probability is 0.045,
uncorrected for five cells, and with 49 refutations instead of 48 the interval
would include zero. This last fact is not in the paper.

### Why it is in the main text

The pooled interval contains zero, every outcome is accounted for, and the
sentence names the crash point that falls short. This is my judgment, made after
seeing the data. Two limits are stated in the appendix:

* W spans only 25.5 to 29.6 s at one rate, so one point of the curve is tested,
  not its shape.
* The harness's foreign writer is a Poisson generator. B2 to B4 hold by
  construction, so the comparison says nothing about real foreign writers.

## 5. Numbers and the gate

`scripts/analyse_n1_benefit_law.py` reads the frozen run directories and writes
`reports/raw/phase91-n1-benefit-law.json`. `scripts/paper_tables.py` turns that
into the `\NegOnlyLaw*` macros in `numbers-n1.tex`; the table's rows are a macro
too. `scripts/check_n1_benefit_law.py` runs in every ICML build.

On a copy of the JSON with one execution flipped from ambiguous to refuted:

```
  FAIL  results follow from the rows
        outcomes_not_decided_by_deliveries: 0, recomputed 1
        per_crash_point.after_barrier_before_dispatch.observed: 48, recomputed 49
        (six more lines)
  FAIL  rows agree with the pre-registered analysis's own prediction
        after_barrier_before_dispatch: 49 refutations, the frozen analysis has [48]
  FAIL  rows and replay follow from the frozen runs
        rows[151][3]: 1, recomputed 0
  PASS  macros follow from the JSON
  PASS  every quotation is labeled, and the disagreement is named
```

The tests also show it failing on an edited macro, a shifted window, a missing
label, and a main-text sentence that leaves out the crash point that disagrees.
The raw-run check says SKIP where the run directories are absent (a clone, the
supplement).

## 6. Space

Added to the main text: the two propositions and four lines in Section 6.6. Cut:

* the Proposition 3 paragraph, from ten lines to three;
* Section 6.2: "Three readings, in the order they matter.";
* Section 6.3: "The assignment is not the one we expected" (the rest is kept);
* Section 6.6: the pointers to the verdict table and the full design, merged.

**For the author to check:** shortening Proposition 3 removed one scope sentence
from Section 4.3, "Observations that break a contract or an assumption are
escalated by design, outside this claim." The word "reachable" still carries the
scope there, the rule paragraph above it still says that such observations
escalate, and the full paragraph is in the appendix.

## 7. Builds and checks

| Item | Result |
|---|---|
| `build_icml_paper.sh --anonymous` | all gates pass; main text 7.95 pages, 49 in total |
| `build_icml_paper.sh` | all gates pass; main text 8.00 pages (7.91 before), no room left |
| Overleaf bundle | text identical to `main-anon.pdf`; sha256 `11b12f21b547112d4261925be61b21afe69c06d90f112c8e43d2f8000a0cf8f7` |
| Anonymous supplement | built with `--include-working-tree`: 404 files, 0 identifier hits; `numbers-n1.tex` regenerates byte for byte from the unpacked zip; sha256 `6b8b8675147c8070c1cbb7e3aabf91d478a6de1c9c244c9af1281717b81dd14c` |
| Affected tests | 791 passed (36 files) |
| `check_icml_submission_ready.sh` | 23 pass, 1 fail: 08a, uncommitted tree |

* The full test suite was not run.
* The supplement the readiness script builds leaves out untracked files, so until
  the commit it lacks the new JSON and scripts. Rebuild it after committing.
* `scripts/check_paper_numbers.py` (the IEEE gate) passes its drift checks and
  reports four stale IEEE PDFs. They are stale against `numbers.tex` and
  `table-outcomes.tex`, which this phase did not change. Not rebuilt.

## 8. Files

* Paper: `paper-icml/appendix.tex`, `paper-icml/sections/04-protocol.tex`,
  `paper-icml/sections/06-evaluation.tex`
* Generated by script: `paper/generated/numbers-n1.tex`,
  `reports/raw/phase91-n1-benefit-law.json` (new)
* Scripts: `analyse_n1_benefit_law.py` and `check_n1_benefit_law.py` (new);
  `paper_tables.py`, `check_icml_consistency.py`, `build_icml_paper.sh`,
  `build_anonymous_supplement.py`
* Tests: `test_n1_benefit_law.py` (new), `test_check_icml_consistency.py`
* Docs: `docs/42-icml-build.md` (section 24)
* Rebuilt: `overleaf-icml.zip`, `overleaf-icml/`
* New: the prompt and this report

`experiments/results/`, `aep_core/` and `formal/` are unchanged, and so is
`reports/phase-report-63-n5-pilot-prediction-2026-12-16.md`. No API call was made
and no git write command was run.
