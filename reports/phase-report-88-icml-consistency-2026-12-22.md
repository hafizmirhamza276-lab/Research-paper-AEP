# Phase 88: ICML consistency pack

1. All eight contradictions of the scouting report's rank 1 (items a to h) are resolved, except where the answer needs a fact only the author has.
2. The "any protocol, per class" claims now say what Proposition 2 proves: one class, and rules that read the intent record and the aggregate. No proof was added.
3. A new check, `scripts/check_icml_consistency.py`, guards all of this. It reports 56 problems on the old text and 0 on the new text.
4. The anonymous main text is 7.88 pages (was 7.95). The non-anonymous one is 7.94 (was 8.00).
5. Six questions need the author: `reports/author-facts-needed-2026-12-22.md`.
6. The readiness script fails only on 08a, because the tree is uncommitted.

---

## 1. The contradictions, one by one

"Check" names the rule group in `scripts/check_icml_consistency.py`. Every rule is shown failing in `tests/test_check_icml_consistency.py`.

| Item | What it was | What changed | Check |
|---|---|---|---|
| a | The abstract said detection does not come from the barrier, with no scope. The TLA+ configuration `b3-no-barrier-restart` is expected to lose an effect. | Added "for every fault that leaves the record readable", the wording the IEEE abstract already uses. | Scoped claims. The rule applies while that configuration's first line expects `NoLostEffect` to fail. |
| b | "AEP's two silent columns are empty, everywhere measured", but AEP-full lost effects under stale reads in RQ5. | "Empty across the matrix", and the paragraph now gives the RQ5 count (`\NegOnlyDisagreeUnsound`) with a pointer. Section 9's "never substitutes a silent failure" had the same fault and is now limited to the matrix. | Scoped claims, tied to that macro being above zero. |
| c | "The residual is set by the endpoint, not the protocol", but the appendix shows the read-back keying moves it. | "The residual's floor is set by the endpoint", plus a sentence on what else the rate depends on. | Scoped claims, and one pointer rule. |
| d | The Table 1 caption sent readers to Section 6.1 and 6.3.1 for text that had moved to the appendix. | A shorter ICML caption (264 to 113 words) with correct pointers. See section 2. | Pointers: the target must contain the promised text. |
| e | "Significant at p = ..." used a test that ignores run clustering. | The body now gives AEP-full's run-clustered upper bound. The p-value moved to the statistics appendix, labeled descriptive. | Scoped claims. |
| f | The body left out that the operation-identifier result came from a small pilot. The appendix called a result of arXiv 2609.29095 a "framing". | Added "in a small pilot". "Framing" is now the neutral "the study states", with a note that S4 is where our class assumes such a bound. Whether it is a proof is author question 5. | Scoped claims. |
| g | Appendix pointers led to body sections whose content had moved. Appendices C and I repeated each other. | Appendix I merged into C. The two reported pointers were fixed, and so were the others of the same kind that I found. Across the appendix, 23 references were removed and 44 added; the added ones include pointers that used to be written only in words. | Pointers: 19 followed; no section may be named only in words; no two appendix sections may share a title. |
| h | "Exactly three things can happen" left out a correct resolution. | "When the outcome cannot be resolved, exactly three things can happen". | Scoped claims. |

**Rank 3, wording only.** The abstract, the introduction, contribution C2, Proposition 2's last sentence (body and appendix), the capability table's caption, the Figure 1 caption and two appendix sentences were narrowed. The check rejects "any protocol", a tightness claim that does not name its class, and "no sound rule" without the evidence the rule may read.

**Section 8 of the scouting report (listed there as outside scope)**

| Finding | Result |
|---|---|
| 3: a third barrier was priced as covering "one crash point" | Fixed. It covers every crash before that barrier, as `docs/38` section 10 notes. Guarded by a rule. |
| 1: `docs/44` row F6 names `main.pdf`, row D2 submits `main-anon.pdf` | Left. This phase's edits were limited to `paper-icml/`, the generator and the checks. |
| 2: one row of `docs/44` is still BLOCKED | Left, for the author. |
| 4: the header of `scripts/run_tlc.sh` says nine of sixteen configurations must fail | Left, for the same reason as finding 1. The generated macros say 16 of 26. |

---

## 2. Choices worth knowing

- **Table 1 has two captions in one generated file.** `scripts/paper_tables.py` writes both into `table-outcomes.tex`, and the ICML section selects its own by defining two pointer macros. The crash-point counts in the new caption are read from the data. I first used a separate file, but the Overleaf builder rejects untracked inputs, and it was right to.
- **The IEEE paper is unaffected.** I compiled it in a scratch directory with the old and the new table. The extracted text is identical.
- **Item e differs slightly from the scouting report.** It asked for run-clustered intervals on the B0 to B2 rates. The frozen files hold such intervals only per crash point, not pooled, so I used the pooled run-level bound that already exists for AEP-full.
- **The abstract lost two phrases to stay in one column:** "not the protocol's price", and "The evaluation is on mock endpoints" (the abstract already says so one paragraph earlier). When it was longer, it ran into the second column and the OpenReview abstract check failed.
- **The main text is about 100 words shorter,** counting the abstract and the Table 1 caption.

---

## 3. Evidence

| Check | Result |
|---|---|
| New check on the old text (`git archive HEAD`) | 56 problems, exit 1 |
| New check on the new text | 0 problems, exit 0 |
| New tests | each rule shown failing on one restored defect |
| Affected tests (paper, figures, bundle, supplement, gates) | 599 passed |
| Anonymous and normal builds | all gates pass |
| Overleaf bundle | rebuilt; its PDF text matches `main-anon.pdf` |
| Anonymous supplement | `.scratch/phase-88/supplement.zip`, 0 identifier hits |
| Readiness script | 22 pass, 1 fail (08a) |
| IEEE number gate | the same 4 stale-build failures as before this phase |

The rules on counts and on the model tables (contribution C3, the two must-fail tables, the number of compared mechanisms) passed on the old text too. They guard against future drift and are shown failing only on edited copies.

**What the check cannot do.** It matches wording and pointers. It does not judge whether a sentence is true, and a new contradiction in different words would pass.

I did not run TLC or the Redis-backed tests. No model, protocol code or frozen result changed.

---

## 4. After committing

- Rebuild the supplement. It ships tracked files only, so today's zip lacks the new check and its test. A trial build with both included had 0 identifier hits.
- Appendix letters after H moved up by one. Old Q is now P, and old R is now Q.

---

## 5. Files

**Created**
- `prompts/phase-88-icml-consistency-2026-12-22.md`
- `reports/phase-report-88-icml-consistency-2026-12-22.md`
- `reports/author-facts-needed-2026-12-22.md`
- `scripts/check_icml_consistency.py`
- `tests/test_check_icml_consistency.py`

**Modified**
- `paper-icml/main.tex`, `paper-icml/appendix.tex`
- `paper-icml/sections/`: `01-introduction`, `03-model`, `04-protocol`, `06-evaluation`, `07-related`, `08-threats`
- `scripts/paper_tables.py`, `scripts/build_icml_paper.sh`, `scripts/check_icml_submission_ready.sh`
- `tests/test_paper_tables.py`
- Written by their generators: `paper/generated/table-outcomes.tex`, `overleaf-icml/`, `overleaf-icml.zip`
