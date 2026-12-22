# Phase 92: protocol figure and comparison table (2026-12-22)

Prompt: `prompts/phase-92-figure-table-2026-12-22.md`. Branch:
`phase-92-figure-table`, on top of `e6e1d36`. Nothing is staged or committed.

## 1. Result

* **Both fit in the main text.** The protocol figure is Figure 2 and the
  comparison is Table 2. The anonymous main text is 7.94 pages (7.95 before).
* **The "only AEP" sentence is gone.** Ten cells of the new table print a dash
  because nothing in the repository supports them. Section 4 lists them for you.
* **The old Figure 2 (N1 outcomes) moved to the appendix.** Every value in it is
  also in the text of Section 6.6.
* The readiness check fails on 08a only.

**Before you commit,** see Section 8: 15 bundle tests fail until the new figure
files are committed, and one file from phase 91 was never committed.

## 2. Small fix (Section 6.6)

Added after the benefit-law numbers: "The harness's foreign writer is Poisson by
construction, so this agreement is no evidence about real writers."

## 3. Figure 2: the path of one call

Lease, intent, barrier, authorization, preflight, call, resolution, second
barrier, with recovery below. The six crash points carry the state each leaves.

| Element | Where it comes from |
|---|---|
| Steps and their order | the main path of `WriteAheadRunner.execute`, parsed from the source |
| Crash points and their place | the checkpoints on that path, through `ROADMAP_CRASH_POINTS` |
| State at each crash point | the rows of the crash-point table, word for word |
| Prevention (dashed orange) | the authorization takes the barrier's acknowledgment, and the preflight takes the authorization |
| Detection (solid blue) | no transition returns to about-to-fire, recovery never calls the mutation, and B3 answers as AEP-full does in the trilemma table |

The script types only labels and layout, and refuses to draw if a source
disagrees. `scripts/check_icml_protocol_figure.py` repeats this in every build.
The figure says that detection needs no barrier "while the record stays
readable", and the caption calls prevention partial, as Section 6.3 does.

**Which table is "Table 7"?** The numbers moved in phase 91. The prompt's Table 7
could be the crash-point table (its number before that phase) or the trilemma
table (its number at the start of this one). The figure is checked against both.
They are now Tables 9 and 8.

**Layout gate.** It now covers Figure 2. It also rejects text past the right edge
on the pages of Figure 2 and Table 2: my first Table 2 ran off the page and every
existing gate passed. For Figure 2 the gate trims text boxes to the height of the
glyphs, because the embedded font reports taller ones. The 1.0 pt threshold is
unchanged.

## 4. Table 2: cells for you to check

In `sections/07-related.tex` every printed cell has a comment quoting the
sentence of Appendix O that supports it. The build fails if the quotation is not
there, or if a dash is filled without one.

### 4.1 Unverified: a dash is printed, no claim is made

| # | Work | Column | What to look for |
|---|---|---|---|
| 1 | Olive (OSDI 2016) | Evidence | How it was evaluated; any crash injection |
| 2 | Sovereign Execution Broker (2606.20520) | Endpoint must offer | Whether it needs a token or a target-side query. The 2026-08-11 review lists both as accepted evidence |
| 3 | Sovereign Execution Broker | Evidence | Prototype, proof or measurement |
| 4 | LogAct (2604.07988) | Endpoint must offer | Any assumption about the called service |
| 5 | LogAct | If still unknown | What happens to a logged intention with no result |
| 6 | LogAct | Evidence | How it was evaluated |
| 7 | Li (2609.29095) | Endpoint must offer | Which contracts were tested. The phase-87 abstract read mentions optional keys and missing read paths |
| 8 | Trofimov and Novikov (2611.31554) | Endpoint must offer | Whether the APIs could be queried or took keys |
| 9 | Khan (2608.03836) | Endpoint must offer | What effect exactly-once assumes of the called service |
| 10 | Khan | If still unknown | Whether the contract has an outcome for an unresolved effect |

The most important question is whether the Broker, LogAct or Khan's contract
records a typed *unknown* outcome. The text now says that the Broker also refuses to retry without
evidence, and claims no uniqueness for AEP.

### 4.2 Printed, but resting on abstracts

The printed cells for Li, Trofimov and Novikov, and Khan rest on Appendix O, which
was written from abstract-level notes (phase 76). Please confirm these eight:

* Li: "studies retries", "keys reduce duplicates", "sandbox with ledger"
* Trofimov and Novikov: "studies rerun code", "harm can remain", "recorded runs"
* Khan: "resume contract", "TLA+, test harness"

### 4.3 The older appendix table (now Table 4)

Its column "can report *unknown*" says "no" for 13 designs. I found explicit
support only for the two Temporal rows (one engine, measured) and for Olive (the
2026-08-11 review). I left the cells and added to the caption that the column is
our reading and supports no claim that AEP alone can report it.

ACRFence is not in Table 2: Appendix O calls it adjacent.

## 5. What moved or was cut, and why

| Item | Now | Why |
|---|---|---|
| N1 outcomes figure (old Figure 2) | Appendix N, Figure 6 | Repeats numbers that are in the text |
| Why no factor is put on the barrier's cost (Section 9.1) | Appendix N, beside the interval it uses | The interval was already there |
| Paragraph on the three agent studies (Section 7) | Table 2 and two sentences | The table replaces it. The detail, with the small-pilot caveat, was already in Appendix O |
| Section roadmap at the end of Section 1 | Deleted | Carried no claim |
| Heading of Section 2.1 | Deleted | It was the only subsection |
| H1 paragraph (Section 6.6) | Three lines shorter | Repeated wording. "Vacuous" and "no duplicate was measured" stay |

No limitation, scope statement or proposition was cut.

**Pointers to the appendix: 77 to 48**, counting each reference from a section
file to a label in `appendix.tex`. The build now fails above 48. Removed: "see
also" pointers, second pointers to the same place, and pointers to short remarks
(stopping rule, paired seeds, B1/B2 against B0, B4b, latency medians). Those
remarks are still in Appendix N, which Section 6 now introduces once. Kept:
pointers to limits, negative results, proofs, the engine comparison and the
write-loss cell.

## 6. Gates shown failing

| Broken input | Caught by |
|---|---|
| Steps reordered, a crash point moved, a state or mechanism changed, a label not printed | protocol-figure gate |
| The runner no longer passes the acknowledgment or the authorization, or skips a checkpoint | protocol-figure gate |
| Crash-point table or B3's row changed | protocol-figure gate |
| "Only AEP ..." restored; a dash filled; a cell without a source; a source not in Appendix O; a missing row; too many pointers | `check_icml_consistency.py` |
| Text past the margin; a stroke touching a label; lines too close | layout gate |

The rule that *required* AEP to be the one no/yes row was removed.

## 7. Builds and checks

| Item | Result |
|---|---|
| `build_icml_paper.sh --anonymous` | all gates pass; main text 7.94 pages, 49 in total |
| `build_icml_paper.sh` | all gates pass; main text 8.00 pages, no room left |
| Overleaf bundle | text identical to `main-anon.pdf`; sha256 `2d6d29b5c709f12b82f8eaf64768e8e2207daab37ef334b04d46988adfd59b50` |
| Anonymous supplement | `.scratch/phase-92/supplement.zip`, built with `--include-working-tree`: 407 files; sha256 `adf02e8aa535ca468ad9b7f8c6fdf2ed4769d80f8e888bceecf4efa99a01b17a` |
| `check_icml_submission_ready.sh` | only 08a fails (uncommitted tree) |
| Affected tests (58 files) | 1,572 passed, 19 failed, 2 skipped |

The 19 failures:

* **15 in `test_overleaf_bundle.py`**, because the two new figure files are
  untracked. With a scratch wrapper that makes `git ls-files` list them, all 36
  tests in that file pass.
* **4 listed as known since phase 76**: three in `test_b5_collect_contract.py`
  (`temporalio` is not installed) and `test_the_corpus_is_not_empty` (no tracked
  run directories).

The full test suite was not run.

## 8. For you to do

1. **Commit `reports/raw/phase91-n1-benefit-law.json` too.** It is not in `HEAD`,
   although the benefit-law gate reads it, so a clean clone cannot pass that gate.
2. Commit the two new files in `paper-icml/figures/` and their copies in
   `overleaf-icml/figures/`. Then run `bash scripts/build_overleaf_bundle.sh
   --check` without extra flags; it should pass.
3. Rebuild the supplement after the commit, without `--include-working-tree`.
4. Read the sources for Section 4.

**A change you may want to review.** The Overleaf builder refuses untracked files,
and I could not add them to Git. I added `--allow-untracked PATH`, which accepts
one named file at a time. The default still refuses, and a name that excuses
nothing is an error.

## 9. Found, not changed

* Appendix O says AEP addresses "the case beneath" Li's study, an endpoint with no
  key. If that study also tested endpoints without keys (item 7), the sentence
  is too strong.
* Three ancestors named in `docs/38` section 9 are still not cited: testable
  operations, detectable objects, and Aerospike's in-doubt re-read. The prompt
  limited the table to works the paper already cites.

## 10. Files

* Paper: `paper-icml/appendix.tex`; sections 01, 02, 03, 04, 06, 07 and 08
* New: `paper-icml/figures/icml-fig-protocol.pdf` and `.data.json`;
  `scripts/gen_icml_protocol_figure.py`; `scripts/check_icml_protocol_figure.py`;
  `tests/test_icml_protocol_figure.py`; the prompt; this report
* Scripts: `build_icml_paper.sh`, `check_icml_consistency.py`,
  `check_icml_figure_layout.py`, `build_overleaf_bundle.py`
* Tests: `test_check_icml_consistency.py`, `test_check_icml_figure_layout.py`,
  `test_overleaf_bundle.py`
* Docs: `docs/42-icml-build.md` (section 25)
* Rebuilt: `overleaf-icml/`, `overleaf-icml.zip`

`paper/`, `experiments/`, `aep_core/` and `formal/` are unchanged, and so is
`reports/phase-report-63-n5-pilot-prediction-2026-12-16.md`. No API call was made
and no git write command was run.
