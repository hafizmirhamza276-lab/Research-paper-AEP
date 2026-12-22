# Facts only the author can supply (phase 88, 2026-12-22)

Each item below is a conflict that the repository cannot settle. The paper text is unchanged for items 1 to 4 and 6, and neutral for item 5. Line numbers are those of the uncommitted phase-88 tree.

**Appendix letters moved.** Appendix I was merged into Appendix C in this phase, so every later appendix moved up one letter: old Q is now **P** (artifact), old R.2 is now **Q.2** (internal validity). Appendix **H** (RQ4: recovery) keeps its letter.

**Suggested order.** Answer item 1 first. Items 2 and 3 depend on it.

---

## 1. Is the Zenodo record 10.5281/zenodo.22766567 published?

**Sentences in conflict**

| Where | Text |
|---|---|
| `paper-icml/main.tex:178` | `\newcommand{\archivedoistate}{RESERVED}` |
| `paper-icml/main.tex:209-211`, printed by `sections/09-artifact.tex:12` in the non-anonymous build | "prepared and verified, with the Zenodo record reserved under DOI ...; the identifier is fixed and begins resolving when the record is published" |
| `paper-icml/appendix.tex:3332-3334` (Q.2) | "the voided run's raw directory (...) is in the **published** archive under `voided/`" |
| `paper-icml/appendix.tex:3020-3024` (P) | "Both were extracted and checked file-by-file before **deposit** ... recorded with the **deposit**" |

The first two say it is not published. The third says it is. `ARTIFACT.md:350-353` and `docs/29-archive-deposit.md:23` say it is a draft, but both were written in September 2026.

**Question.** Does https://doi.org/10.5281/zenodo.22766567 resolve to a published record today?

| Answer | Wording to use |
|---|---|
| Yes | In `main.tex:178`, change `RESERVED` to `PUBLISHED` (any value other than `PENDING` or `RESERVED` selects "deposited at https://doi.org/..."). Q.2 can stay as it is. |
| No, but it will be before 2027-01-20 | Change nothing now. Make the edit above on the day it resolves, and rebuild. |
| No, and it will not be before submission | Leave `main.tex` as it is. In Q.2, replace "is in the published archive under `voided/`, so the disagreement can be read rather than taken on trust" with "is in the raw evidence archive under `voided/`". In P, replace "before deposit" with "after they were built" and "recorded with the deposit" with "recorded with the archive". |

The anonymous build never prints the DOI, but it does print the P and Q.2 sentences.

---

## 2. Which is true about the voided run: Appendix H or Appendix Q.2?

**Sentences in conflict**

| Where | Text |
|---|---|
| `paper-icml/appendix.tex:640-642` (H) | "the voided attempt **must ship** in the external raw archive, in a directory reserved for voided runs, with this explanation beside it; it is not present in the current Git repository" |
| `paper-icml/appendix.tex:3331-3335` (Q.2) | "the voided run's raw directory (its event log, its ledger and a README giving the reason) **is in** the published archive under `voided/`" |

What the repository shows: `reports/raw/phase11-archive-build.json` lists `voided` as a root of the 2026-09-03 archive, and `experiments/results/voided/` is not in Git. It does not show what the archive you will deposit contains.

**Question.** Does the 2026-09-03 archive, as it will be deposited, contain `voided/` with the event log, the ledger and the README?

| Answer | Wording to use in H |
|---|---|
| Yes, and the record is published | "the voided attempt is in the published archive under `voided/`, with this explanation beside it; it is not present in the current Git repository" |
| Yes, and the record is not published | "the voided attempt is in the raw evidence archive under `voided/`, with this explanation beside it; it is not present in the current Git repository" (and use the matching Q.2 wording from item 1) |
| No | H: "the voided attempt was not retained; the repository keeps only the aggregate record of the exclusion". Q.2: delete from "and the voided run's raw directory" to "taken on trust". P, line 3015: delete "the voided oracle-disagreement run,". |

---

## 3. Should Appendix P describe a third archive (2026-09-24), and a fourth for N1?

**Sentences in conflict**

| Where | Text |
|---|---|
| `paper-icml/appendix.tex:3008-3017` (P) | "**Two** archives under one DOI: the 2026-09-03 build ... and a 2026-09-15 extension ... Between them they carry ... **the deployment sweep** of Section 6.4" |
| `docs/29-archive-deposit.md:19` | "One record. **THREE** archives. NINE files. One DOI" |
| `docs/29-archive-deposit.md:49` | the third archive "carries the WS-5 deployment sweep behind Section 6.4's barrier cost and phase 53's re-collected crash point" |
| `docs/29-archive-deposit.md:409` | an earlier claim that the 2026-09-15 extension held the deployment sweep: "It did not." |
| `docs/29-archive-deposit.md:263` | whether the N1 archive becomes part of this record "is an author decision" |

If `docs/29` is right, P is wrong twice: in the count, and in saying the deployment sweep is in the first two archives. P also never says where the raw N1 runs are, although N1 is the fourth class's only measurement.

**Questions.** (a) Will the deposit contain two archives or three? (b) Will the N1 archive be in the same record, in a separate one, or in neither?

| Answer | Wording to use in P |
|---|---|
| (a) Three | "Three archives under one DOI: the 2026-09-03 build (...), a 2026-09-15 extension (...) and a 2026-09-24 part covering the trees neither reached (...)." Move "the deployment sweep of Section 6.4" to a sentence on the third part: "The third carries the deployment sweep of Section 6.4 and the re-collected crash point (`\cref{sec:eval-abd}`)." Change "the two share no path" and "Both were extracted" only if that was checked for all three. |
| (a) Two | Delete "the deployment sweep of Section 6.4," and add: "The deployment sweep of Section 6.4 and the re-collected crash point are not in either archive." |
| (b) Same record | Add: "A further part carries the raw N1 runs." |
| (b) Separate record | Add: "The raw N1 runs are in a separate record." |
| (b) Neither | Add: "The raw N1 runs are not deposited." |

Counts for the third part (roots, run directories, files) are in `docs/29-archive-deposit.md:407`; its digest is in row 7 of that file's table. The totals in P would change. They should come from the archive's own `ARCHIVE-METADATA.json` through the generator, because the prose-number gate rejects new typed numbers.

---

## 4. Where are the three raw archives today?

**Why it matters.** Items 1 to 3 can only be carried out from the archives themselves.

**What the repository says.** `docs/29-archive-deposit.md:206-209` puts the 2026-09-03 and 2026-09-15 archives in `/root/aep-raw-archive*` (WSL) and `D:\personal\AEP\` (Windows). `reports/zenodo-deposit-plan-2026-09-24.md:519` puts the third in `D:\personal\AEP\aep-raw-archive-p3\`.

**What I could see.** On this machine (`A300704`) only `/home/demo_account/aep-raw-archive-n1` is visible. `/mnt/d/personal` does not exist here, and I have no permission to read `/root`.

**Question.** Does a verified copy of each of the three archives still exist, and on which machine?

| Answer | What to do in the paper |
|---|---|
| All three exist | Nothing. The text names no location. Verify them with `scripts/verify_published_archive.py --local ... --skip-rederive` before uploading. |
| One is lost | In P, remove it from the count and from the "Between them they carry" list, and say which collections have no raw copy. |

---

## 5. What do the cited 2026 studies say in full?

The scouting phase read the abstracts only.

| Where | Current wording | Status |
|---|---|---|
| `paper-icml/appendix.tex:2872-2874` (O) | "the study states that verification alone cannot guarantee exactly-once under late commits without a bound on in-flight time (S4 is where the negative-only class assumes such a bound)" | Neutral. It used to say "the paper's framing is". The scouting report says the abstract claims a proof. |
| `paper-icml/sections/07-related.tex:20-23` and `appendix.tex` (O) | "in a small pilot, no measurable reduction from model-supplied operation identifiers" | Body and appendix now agree. |

**Question (a).** Does the full text of arXiv 2609.29095 prove that statement?

| Answer | Wording to use |
|---|---|
| Yes, a proof | "the study proves that verification alone cannot guarantee exactly-once under late commits without a bound on in-flight time" |
| No, an argument or a measurement | "the study argues that ..." or "the study reports that ..." |

**Question (b).** Is the operation-identifier result in arXiv 2611.31554 from a pilot only?

| Answer | Wording to use |
|---|---|
| Yes | Keep the current text. |
| No, also from the main study | Remove "in a small pilot," in the body and "in a small pilot" in the appendix. `scripts/check_icml_consistency.py` requires the word "pilot" in both places, so change that rule in the same commit. |

---

## 6. Which two measurement defects favored AEP?

This one is not in the scouting report. I found it while fixing a pointer.

**Sentences in conflict**

| Where | Text |
|---|---|
| `paper-icml/appendix.tex:1615-1617` (M) | "three defects the suite had missed ... **two of them would have biased results in AEP's favor**" |
| `paper-icml/appendix.tex:437-440` (F.2) and `:3309-3311` (Q.2) | the supervisor and seeding defects were "biasing **against** our own hypothesis" |
| `paper-icml/appendix.tex:453-455` (F.3) | the destructive test suite's bias "points **toward** our own hypothesis" |
| `paper-icml/appendix.tex:421-428` (F.1) | the resume defect over-counts; no direction is given |

F gives one defect in AEP's favor. M's "two" is right only if the resume defect also favored AEP.

**Question.** In which direction did the resume defect bias the comparison?

| Answer | Wording to use |
|---|---|
| Toward AEP | Keep M. In F.1, after "a resumed run over-counts", add: "which inflates a baseline's duplicates and so favors our own hypothesis". |
| Against AEP, or no fixed direction | In M, replace "because two of them would have biased results in AEP's favor" with "because one of them would have biased results in AEP's favor". |
