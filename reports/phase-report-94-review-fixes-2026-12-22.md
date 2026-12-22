# Phase 94: fixes after the critical review (2026-12-22)

Prompt: `prompts/phase-94-review-fixes-2026-12-22.md`. Branch:
`phase-94-review-fixes`, on top of `8cd3746`. Nothing is staged or committed. No
experiment was run and no paid API was called.

## 1. Result

* The points of the review inside the five items hold, with small corrections
  (Section 4). All five items are done.
* Main text: **7.92 pages** anonymous, 7.96 with authors.
* The readiness check fails on 08a only (uncommitted tree).

**Please look at four things:**

1. **The production-engine runs contain 37 false successes that no report
   mentioned.** They come from our own activity code, not from the engine
   (Section 3).
2. **An appendix claim was unsupported and is gone.** It said that a read-back would
   not rescue B4. B4 never queries the endpoint, so nothing measured that.
3. The benefit-law numbers left the main text to make room (Section 5).
4. The review's main reasons to reject (R1 to R3) need experiments and stand
   (Section 6).

## 2. Each point

| Item | Verdict | What the paper says now |
|---|---|---|
| 1. Detection claim | Right | Four conditions (readable record; truthful and fresh evidence; settlement within a known bound; a single store timeline) in the abstract, C1, Section 6.3.1 and N.22. C1 and 6.3.1 give the 223 lost effects. The older scopes ("wherever the record survives" and similar) are gone everywhere |
| 2. Trilemma | Right | Section 1.1 gives four choices, three of them silent, and defines *false success*. Table 15 counts it. The Proposition 2 sketch calls a wrong confirmation a false success. The appendix says that no TLA+ invariant covers it |
| 3. Related work | Right | All eight sources cited. Unknown outcomes are presented as database practice. The overlap with Li's classes is in Section 7. Li's Table 2 cell is now "escalate or report it". Novelty is limited to refutation from an opaque aggregate and the barrier ablation |
| 4a. Two-phase commit row | Right | "yes, in doubt", plus rows for XA heuristic completion and for unknown-commit errors |
| 4b. H1 bound | Right | 0.017 per run (3/180) beside 0.0017 per execution (3/1,800) |
| 4c. "Machine-checked" | Right | "Model-checked within small bounds". C3 gives two workers, two intents and one step, and says that the propositions are paper proofs and that refinement to the code is not shown |
| 4d. Impossibility citation | Right | Halpern and Moses replace the two older citations |
| 4e. "C2" in Q.2 | Right, stale | Now the prevention half of C1 |
| 4f. 3 of 269 | Explained | The harness refused one AEP-full run in session 3: the kill had not landed (same server process), so there was no fault. Not scored, not replaced. In N.25; the main text says one run was void |
| 5a. Who queries the endpoint | Checked in code | Only AEP-full and B3. B0, B1, B2, B4, B4b and our engine activity never do. Section 6.1 says so, and that no look-before-retry baseline was run |
| 5b. Re-dispatch scope | Checked in code | State, lock and authorization keys all use the execution identifier. Section 4.2, the scope paragraph and the non-claims table say that a new execution is not stopped |

## 3. False success, counted from existing data

`scripts/count_false_success.py` writes `reports/raw/phase94-false-success.json`.
The generator recounts the matrix part and refuses to run if the two differ.

| Data | False successes | Executions |
|---|---|---|
| Crash matrix, all 117 cells | 0 | 3,510 |
| Negative-only experiment | 0 | 10,800 |
| Engine, unlimited attempts | **20** | 590 |
| Engine, one attempt | **17** | 590 |

The provider refuses 5% of requests with a 503 before applying anything. The
activity we wrote for the engine returns the status code instead of raising, so the
engine records a completed step. No run has more false successes than 503 answers.
The published duplicate and lost-effect rates are still what was measured. With a
correct activity the engine would have retried those calls, so its duplicate rate
could have been different. The appendix says this.

I did not add a column to Table 1, because it would hold only zeros. The caption
states the zero and N.3 has the table.

## 4. Where the review needed correcting

* It calls the crashpoint repository undated. It was created on 27 August 2026; the
  commit we cite is from 24 September.
* It says XA hazards are "resolved by hand". I did not find that in the XA
  specification, so the paper does not say it. The Red Hat page it cites returned
  403; I used the X/Open specification instead.
* It lists a single store timeline as a plain requirement. In our model a shorter
  replay breaks version monotonicity, and it loses an effect only without the
  barrier. N.22 says exactly that.

How far I read the sources:

| Source | Read |
|---|---|
| CockroachDB, FoundationDB | The entries on unknown results |
| XRPL | The submission and recovery procedure and its failure cases |
| XA specification | Heuristic completion, the return codes, recovery |
| Li | The write classes, the in-flight bound, the recommendation |
| Xu | The protocol and the ablations; searched the rest |
| Wang | About 40% |
| Das Internet-Draft | Abstract and definitions |
| crashpoint | README only |

"We found no earlier treatment" in the paper rests on this reading and the review's
search, not on a systematic survey.

## 5. What left the main text

* The benefit-law numbers (kept and predicted shares). They were already in I.7.
  The main text keeps the formula, the words exploratory and post hoc, the crash
  point that fell short, and the caveat about our own writer.
* The reason why both parts of the fence are needed, now in the appendix.
* Repeated wording in Sections 1, 3, 4, 5, 6 and 7. In the abstract: how writes are
  fenced, and the examples of APIs.

Table 2 is now declared at the start of Section 7. Otherwise it floats to page 9
and the page count looks shorter than it is.

## 6. Not done

These points of the review are outside the five items or need experiments:

* R1, no learned agent; R2a, detection with the record destroyed; R2b, no fault
  where the barrier changes a duplicate, loss or ambiguity outcome.
* R3, thin propositions, no real API, one foreign-writer rate.
* O3, a look-before-retry baseline, a one-attempt-then-review baseline, and scoring
  B4b's timeouts as unknown. The last needs no new run.
* P1, the main text still leans on the appendix (48 pointers at most).

## 7. Gates and tests

* `check_icml_consistency.py` has new rules for the four conditions, the four
  choices, the proof sketch, the missing invariant, the per-run bound, who queries,
  and the one-execution scope. Each fails on a broken copy.
* `check_n1_benefit_law.py` now also reads the formula in the main text.
* `check_no_ai_language.py` exempts two more cited titles, by exact string.
* `docs/42-icml-build.md` has a new Section 27.

| Check | Result |
|---|---|
| Both PDF builds | all gates pass, 52 pages |
| `main-anon.pdf` | sha256 `aea8f56579e8bc0b92613b5b1f8a3fc92523f2a848f574e5458945f9daf9bdc5` |
| Overleaf bundle | text identical to `main-anon.pdf`; sha256 `bb7dd6c150900eb4d8b0145c4e59f360c908ec69da0b738afc8c29f3136b6e98` |
| Anonymous supplement | `.scratch/phase-94/supplement.zip`, built with `--include-working-tree`: 410 files, no identifier found; sha256 `ed0077c4e069a36628e7ad2a5fe953139b9592f2660e9b254be19546e4ab15e9` |
| Regenerating `paper/generated` | identical to the files in the tree |
| `check_icml_submission_ready.sh` | only 08a fails |
| All of `tests/` | 2,890 passed, 5 failed, 12 skipped |

The five failures:

* Three in `test_b5_collect_contract.py` and `test_the_corpus_is_not_empty` failed
  before this phase too.
* `test_cumulative_counter.py` is flaky: its child process can finish before the
  kill arrives. On the unchanged commit it failed 4 of 6 runs.

After that run I changed two comments in `refs.bib`, rebuilt the PDFs and the
bundle, and re-ran the bundle, metadata, consistency and anonymity tests (179
passed). `verify_refs.py` ran offline only. `check_paper_numbers.py` still reports
stale IEEE PDFs; I did not rebuild them.

The crashpoint reference names the repository in words, without a link. The bundle
audit rejects any `github.com` address, because ours is one.

## 8. Next

1. Read Sections 1.1, 6.3.1 and 7, and N.3.
2. Commit, including the four new files (the prompt, the count script, its JSON and
   its test) and this report.
3. Rebuild the supplement without `--include-working-tree`.
4. Decide on R2a. It is the cell that could overturn the central result, and it is
   already pre-registered.
