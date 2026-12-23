# Phase 100: the record-loss result in the paper (2026-12-23)

Prompt: `prompts/phase-100-record-loss-paper-2026-12-23.md`. Branch
`phase-100-record-loss-paper`, on top of `220de54`. Nothing is staged or committed.

## 1. Result

* **The counts are confirmed.** An independent recount of the raw data agrees with the
  analysis on every count compared, for both collections.
* **The result is in the abstract, contribution C1 and a new Section 6.3.2 with
  Table 2.** The text is version A plus every sentence that Section 9 requires in all
  versions. Appendix N.9 has the method, the intervals and the stopped collection.
* **Main text: 7.93 pages** anonymous, 7.97 with the author. 53 pages in all. Fonts,
  margins and spacing are unchanged.
* **All ICML gates pass** except 08a, which fails because the tree is uncommitted.

**Please look at three things:**

1. The IEEE version (`paper/`) still says this case is untested, in three places
   (Section 4). I did not change it.
2. `\HarnessLoc` moves from 35,847 to 36,655 lines. The committed value was already out
   of date, because the record-loss harness was added after it was generated.
3. The exploratory check of the foreign-writer law left the main text. It is still in
   the appendix with all its caveats (Section 5).

## 2. Verification

`scripts/recount_record_loss.py` reads the raw events, the provider's ledger and the
provider's log. It imports nothing from this repository and stops if the ledger and the
log disagree.

| Second collection | AEP-full | B3 |
|---|---|---|
| Exposed, of 300 attempted | 300 | 300 |
| Calls sent | 0 | 300 |
| Effects applied | 0 | 282 |
| **Lost effects** | **0** | **282** |
| Undetected duplicates | 0 | 0 |
| Failed deliveries | 0 | 0 |

The first collection also agrees: 0 of 10 and 3 of 4 lost.

**Why 282 and not 300.** B3 sent all 300 calls. The provider refused 18 with its
injected 503 before applying anything, so there was no effect to lose. The other 282
all took effect: 240 were answered and 42 timed out after the effect was applied. All
282 are lost. So 94% is the share of calls that take effect at this provider, not a
property of B3. The registration expected about 95%.

**Also seen in the raw data:**

* In all 600 executions Redis reported a failed log write (`aof_last_write_status: err`)
  when it was checked before the kill.
* In B3 the worker was alive. It had received 240 answers and then stopped with an error
  from Redis. Appendix N.9 says this, without the count, because the analysis JSON does
  not contain it.

## 3. Where the numbers come from

`record_loss_macros` in `scripts/paper_tables.py` builds 19 macros, with the rows of
Table 2 as one of them, from the two analysis files. It refuses to write if the analysis
stops supporting the text. `paper/generated/` was written only by the generator.

One number is not in the registration: AEP-full's bound with the run as the unit, 8.3%.
The paper uses that unit elsewhere, and N.9 says that this figure was not registered.

## 4. Sentences that were untrue or stale

| Where | Old | New |
|---|---|---|
| Abstract | Detection comes from the record, "not from the durability barrier", under four conditions | Unchanged, followed by the record-loss result, its cost and its scope |
| C1 | No mention of record loss | "When a fault destroys the record, detection needs the barrier", with counts |
| Figure 2 caption | B3 "keeps the first and loses the second" | "keeps the first under those conditions and loses the second; when the record is destroyed it loses both" |
| 6, opening | "RQ1--RQ4 use the fault-injection matrix" | "... and, for RQ2, separate Redis faults" |
| 6.3.1 | "under a fault that destroys the record our model predicts that detection without the barrier fails, a prediction we have not tested" | Removed. Section 6.3.2 gives the test |
| 6.3.1 | "This reassigns our own headline claim. The property ... comes from the pre-dispatch record" | "Under these faults, then, the property ... comes from the pre-dispatch record" |
| 6.3.3, write loss | "neither arm withheld" | Now says why: the barrier withholds only if the failure is reported |
| App. G, twice in effect (also N.10) | The barrier's cost is "the price of one of the protocol's two guarantees" | "the price of prevention, and of detection when the record is destroyed" |
| App. G | "What B3-mode forfeits is the prevention result" | "... and detection when the record is destroyed", with counts |
| App. G | "do we need prevention, and at which fsync policy" | "do we need prevention, or detection when the record is lost, and at which fsync policy" |
| App. G | Cost measured under `always` "and not the prevention itself" | "and neither the prevention nor the record-loss result" |
| Deployment table (generated) | All rows "make the same detection claim under the faults measured here"; B3-mode: "detection only" | "while the record stays readable", in both places and in the note |
| N.8 | "no run exercised withholding" | "no run of this cell exercised withholding; the cell of N.9 does" |
| N.8 | `EIO` "would let the acknowledgment fail"; the result "says nothing about storage that does not" report failures | `EIO` "lets the acknowledgment fail ... and there it withheld every call" |
| N.10 | "it would buy detection as well, which [6.3.1] predicts and we have not tested" | "it bought detection as well, at the price of completing no call" |
| N.23, first condition | "This is the untested case below" | "Without the barrier the effect is then lost" |
| N.23 | "Every detection cell we collected either left the record readable or never restarted the store" | "Every other detection cell ..." |
| N.23 | "We have not tested that prediction. ... it has not been collected" | It was registered and tested, and it held, with counts and scope |
| O, the ablation | "The Redis-kill experiment isolates a prevention effect" | "... and the record-loss cell a detection effect" |
| P, archives | Raw data described as being in the two archives | The record-loss files are in neither; they are tracked with the code |
| Q.1, title | "The barrier is evaluated under crash faults only" | "The barrier is evaluated under two faults, a race and a dead disk" |
| Q.1 | "a fault that guarantees WAITAOF cannot return also blocks the two Redis calls B3 makes" | "a kill or a freeze that guarantees ...". This fault lets those calls through |
| Q.1 | Where durability is unavailable "is untested" | The record-loss cell covers it, with its limits |
| Q.1, write loss | "this paper contains no evidence about storage that does not" report failures | The two cells are on the two sides of that bound |
| Q.2 | Detection rests on the log and the state machine | "... while the record stays readable", and on the barrier too when it is destroyed |

No sentence said that the barrier never changed an outcome. The nearest were "Everything
in Section 6.2 survives the barrier's removal" and "no observed difference" in the crash
matrix. Both are still true, because they are about the matrix.

**Not changed: the IEEE version.** The same statements are in
`paper/sections/06-evaluation.tex` (lines 478 and 833) and
`paper/sections/08-threats.tex` (line 80), and `paper-overleaf/` mirrors that tree. If
that version is still going out, it needs this result too.

## 5. What was cut from the main text

| Cut | Where it still is |
|---|---|
| Section 3.5, Non-claims | The introduction points to the full table. Mock endpoints and no deployment: Section 1. Foreign writers: 1 and 6.6. No duplicate measured and no rate claimed: 6.6 |
| "Scripted callers" and "the paper quantifies the loss" in the scope paragraph | Abstract, Section 1, 6.6 |
| How the systems of Table 1 record success; "a designer can choose which corner" | The false-success appendix has the first |
| "At-most-once dispatch is available off the shelf" | Section 2 shows it with B4b |
| The state-machine paragraph in 4.4 | Merged into 4.2 |
| Lists of what the appendix holds, in 4.5, 5, 6, 6.4 and 8 | The pointers remain |
| Six zero rates written out in 6.2 | Table 1 |
| "It is not ablated on durability" (B4); per-class ambiguity "tracks" | Appendix; Table 1 |
| Wording of the ambiguity margin | Still post hoc, stipulated, not preregistered, and for this design only |
| "The rest is not distinguishable from zero under either pre-registered reading" | The bold sentence of 6.4 and the appendix |
| **The exploratory check of the foreign-writer law** | Appendix I.7, with the crash point that fell short and the caveat about our own writer |
| What the barrier withholds, at the start of 6.3.3 | 6.3.2 and 6.3.3 |
| "No production deployment" in Section 9, and "never its truthfulness" | Section 1; Section 3.3 |
| The two-barrier cost in "Where the protocol should not be used" | 6.4 |

No limitation or condition was dropped from the paper.

## 6. CapLease

Checked against the arXiv page and the text of v1 (3 August 2026). The title is "Beyond
Single-Use Tokens: Durable Authorization State for Replay-Resistant LLM Agent Actions",
by Jinghan Xu, Longze Fan, Zeyuan Wang, Xinjin Li and Hankai Liu.

* **What it does:** keeps a durable budget for each user confirmation and action, so a
  fresh token does not buy a second execution. It records admission before the call.
* **What it needs:** the authors say that without an endpoint that honors a stable
  idempotency key, it bounds admission but cannot guarantee exactly-once effects. It also
  assumes a ledger that does not roll back.
* **In the paper:** one sentence in Section 7 and a paragraph in Appendix O. The
  paragraph also says what CapLease has and AEP does not: its budget spans re-issued
  requests. We did not run CapLease.

## 7. Checks

| Check | Result |
|---|---|
| Both PDF builds, with all their gates | pass |
| `check_icml_submission_ready.sh` | only 08a fails (uncommitted tree) |
| `check_prereg_order.py` | both record-loss collections ok. One failure: the phase 63 file has no recorded blob, as before |
| AI-language, repository-path, prose-number and consistency checks | pass |
| `check_american_spelling.py` on the ICML PDF | 4 hits, "authorise" three times and "organised", all in wording that was there before. The build does not run this check |
| `check_paper_numbers.py` | the numbers match. It fails on out-of-date IEEE PDFs, as in phases 91 and 94 |
| `check_archive_covers_macros.py` | could not run: an archive manifest is not on this machine |
| Overleaf bundle | rebuilt; its PDF text is identical to `main-anon.pdf` |
| Anonymous supplement, from the working tree | 421 files, no identifier found |
| All of `tests/` | 3,027 passed, 4 failed, 12 skipped |

The 4 failures were there before this phase: three in `test_b5_collect_contract.py` and
`test_the_corpus_is_not_empty`. `test_cumulative_counter.py` is flaky. It passed in the
last full run and failed in 3 of 3 separate runs. It also failed in the run started
before the paper was edited.

`main-anon.pdf` has sha256
`55321fa15e1ecdd39467bcd9b1aa15ad4de292edfeca46f0b9cf9147866e9d8f`, and
`overleaf-icml.zip` has
`e3acc5610d621150d80411e3580169a612308b27181a482755918d236d9db3a9`.

**Changes to checks and tests:**

* `check_icml_consistency.py` has a new rule. The result must keep its cost, its scope
  and the first collection, and the old "untested" statements may not return.
* `check_icml_figure_layout.py`: the comparison table is now Table 3.
* `make_openreview_metadata.py`: the abstract now runs into the second column, and the
  script stopped at the footnote between the two parts. The comparison is as strict as
  before.
* `check_no_ai_language.py` exempts the CapLease title, by exact string.
* Four cases in `test_n1_benefit_law.py` now add the removed sentence themselves, so the
  rule about it is still tested.

## 8. The two strongest objections left

**1. "AEP-full wins by doing nothing, and that follows from its design."** The fault
makes the acknowledgment impossible, and AEP-full is built to stop without one. A system
that never sends a call would also score 0 of 300. The paper reports no benefit to set
against the 300 calls that were not completed. A cheaper guard might also do: Redis was
reporting the failed write before every kill, so checking its status before the call
could perhaps stop B3 without a two-second wait. We did not run such a baseline and did
not record that status at the moment of the call.

*What we can say:* the paper states the cost in the abstract, C1 and 6.3.2. The test
could have failed: one lost effect in AEP-full would have refuted the prediction, and the
write-loss cell did refute ours. *What would answer it:* a B3 variant that checks the
Redis write status before it sends.

**2. "The 94% is built into the setup and says little about real failures."** An
execution counts only if the record was destroyed, the fault is placed just before the
intent is written, and the worker of B3 is alive and has usually seen the answer. Given
that, B3 loses every effect it applies, and 282 of 300 only measures how often the mock
provider refuses. It is one emulated I/O error on one machine and one Redis version. When
storage hides the error, our own earlier cell shows that the barrier does not help. So
the benefit is limited to disks that fail and say so, at one point in time.

*What we can say:* the paper says that this is not a real-world rate, gives the reason
for 282, and puts the write-loss cell right after it. *What would answer it:* the fault
at random times, a worker that dies as well, and a second machine or store.

## 9. Files

New: the prompt, this report, `scripts/recount_record_loss.py`,
`tests/test_record_loss_paper.py`.

Changed: `paper-icml/` (main, appendix, bibliography, all nine sections),
`paper/generated/` (three files, by the generator), `overleaf-icml/` and its zip, the five
scripts named above plus `build_icml_paper.sh` (a comment) and
`build_anonymous_supplement.py` (ships the two analysis files), three test files, and
`docs/42-icml-build.md` (Section 28).

Do not use `git add -A`. It would add the phase 63 file.
