# 44 — ICML 2027 submission checklist (Version A)

Phase 78 (ICML-11). This document maps every requirement row in
`docs/41-icml-2027-paper-plan.md` to the readiness check that covers it,
or to a plain-English **author action** the human must take outside this
repository. Dates are from `docs/41` §1 and §6.1; the single source for
all dates is `docs/41`, not this file.

Run the one-command readiness check:

```bash
bash scripts/check_icml_submission_ready.sh
```

Exit 0 means every mechanical check passed; **the author-action rows
below still need to be carried out by hand.**

## Legend

* **gate:** a scripted check runs on every invocation of
  `scripts/check_icml_submission_ready.sh` (or is invoked by it).
  Nothing for the author to do beyond resolving a FAIL.
* **author action:** must be done by the author on the OpenReview site,
  on `papercheck.icml.cc`, or with the payment provider. The readiness
  check cannot simulate this.
* **deferred:** an item that is relevant only at a later stage (camera-
  ready, acceptance) and is not addressed at submission time.

## Rows (one per requirement in `docs/41` §1)

| Row | Requirement (paraphrase) | Covered by | Notes / date |
|-----|--------------------------|------------|--------------|
| **F1** | Main body ≤ 8 pages; references / appendix / impact / AI disclosure uncounted. | **gate 03** (`scripts/check_icml_pages.py` via `build_icml_paper.sh` and via the readiness script). | Phase 93: 7.96 main-text pages anonymous, 8.00 non-anonymous (`.scratch/phase-78/page-gate.txt`). |
| **F2** | Single PDF ≤ 50 MB at submission. | **gate 04b** (readiness script, `stat -c%s`). | Currently 0.53 MiB for `main-anon.pdf`. |
| **F3** | Use the official `icml2027.cls` / `.sty` / `.bst`. | **gate 01 + 02** (build must succeed with the vendored files under `paper-icml/`). | Vendor provenance in `docs/42` §1–§2 (SHA-256s recorded). |
| **F4** | US letter paper size. | **gate 04a** (readiness script, `pdfinfo \| grep 'Page size'`). | 612 × 792 pts (letter) on the current build. |
| **F5** | Submission uses the unaccepted `\usepackage{icml2027}`, not `[accepted]`. | **gate 04h** (anonymous byline present) and **gate 04g** (metadata empty). | `paper-icml/main.tex` never passes `[accepted]`; the anonymous byline "Anonymous Authors" is what `icml2027.sty` prints only in submission mode. |
| **F6** | Pass `papercheck.icml.cc`; get the 5-letter submission code. | **author action**. | Visit `https://papercheck.icml.cc`, upload `paper-icml/main.pdf`, save the 5-letter code with the submission artifact. The readiness script cannot run the papercheck service. |
| **A1** | Double-blind: strip identifying information, acknowledgements, grant numbers, non-anonymous repo links. | **gate 02** (which runs `scripts/check_icml_anonymity.py` and `scripts/check_no_repo_paths.py --anonymous` on `main-anon.pdf`). | Current build: `anonymous PDF names nobody`. |
| **A2** | Submissions revealing identity are automatically rejected. | **gate 02** (same as A1). | Enforced by the anonymity gate; documented in `docs/42` §6–§8. |
| **A3** | Author may post on arXiv, but must not advertise the submission as ICML. | **author action**. | Social-media / mailing-list discipline; not a repo gate. |
| **A4** | If a non-anonymous preprint exists, the submission must not refer to it. | **author action** (in the current paper there is no preprint reference). | Verify before upload. |
| **DS** | No dual or substantially overlapping submission. | **author action**. | The author must not have the paper under review at any other venue. |
| **C1** | Pick exactly one Contribution Type. | **author decision** (listed in `.scratch/openreview-metadata.txt` `## Contribution Type`). | The metadata script lists the seven options from `docs/41` row C1; the author ticks one on the OpenReview form. The script does NOT pick one. |
| **ET** | Impact statement is required, separate section, uncounted. | **gate 01 + 02** (the section is in `paper-icml/main.tex`, phase-75; `check_icml_pages.py` recognises `Impact Statement` as a body-end heading). | Current build: heading on page 8 right column. |
| **AI** | AI Disclosure statement is required. | **BLOCKED** — the paper does not yet carry an "AI Disclosure" unnumbered section matching the ICML requirement. | See "Findings outside scope" in the phase-78 report. The author adds this before upload (CC14 of `docs/41` §5). |
| **RW** | Reciprocal reviewing: every submission names one reciprocal reviewer; ≥ 3 submissions ⇒ PC service. | **author action**. | Single author with one submission: author designates self. |
| **SQ** | At most 20 submissions per author; at most 2 if not reciprocal-reviewer-eligible. | **author action** (trivial — one submission). | None. |
| **FE** | $20 USD submission fee; deadline **2027-01-28 AoE**. | **author action**. | Pay on OpenReview after submission. |
| **OR** | OpenReview account recommended by **2026-12-31 AoE**; non-institutional email may take up to two weeks. | **author action**. | Register at `https://openreview.net/signup`. Use an institutional e-mail if possible. |
| **D1** | Abstract deadline **2027-01-14 23:59 AoE**. Title and author list fixed. | **author action** using the file produced by **gate 09** (`.scratch/openreview-metadata.txt`). | Paste the title, abstract, keywords and (if present) TL;DR from `openreview-metadata.txt`. |
| **D2** | Full paper deadline **2027-01-22 23:59 AoE**. | **author action** (upload `paper-icml/main-anon.pdf` + the anonymous supplement from `.scratch/phase-78/supplement.zip`). | Both artifacts come from a green readiness run. |
| **D3** | First-stage rejection 2027-02-23. Final decisions 2027-05-03. | **deferred**. | Nothing to do until notification. |
| **CR** | Camera-ready deadline 2027-05-28 AoE; body limit becomes 9 pages. | **deferred**. | Only if accepted. |
| **LS** | Accepted papers submit a lay summary at camera-ready. | **deferred**. | Only if accepted. |
| **RP** | Reproducibility: anonymous repo or zipped supplementary. | **gate 07** (supplement built from HEAD and audited). | `.scratch/phase-78/supplement.zip`; audit result in `.scratch/phase-78/supplement-audit.txt`. Author uploads with the paper. |
| **AR** | Supplementary material (zip or pdf) allowed; anonymised; no size limit stated. | **gate 07a + 07b** (build + audit). | 1.66 MiB; audit finds no identifier. |
| **ER** | Peer-review ethics: no plagiarism, no prompt injection, no advertising during review, no collusion. | **author action**. | Discipline, not code. |
| **OP** | Optional in-person attendance. | **deferred**. | Author choice at acceptance time. |
| **IX** | ICML abstract style: single paragraph, ideally 4–6 sentences. | **gate 09** (`scripts/make_openreview_metadata.py` reports word and character count). | Current abstract: see the count the script prints; limit 5 000 chars (OpenReview default). |

## Author-action timeline

| By date | Author step | Preparation command |
|---------|-------------|---------------------|
| **2026-12-31 AoE** (OR) | Register the OpenReview account; use an institutional e-mail if possible (non-institutional e-mails may take up to two weeks to activate). | — |
| **Any time before D1** | Run `papercheck.icml.cc` on `paper-icml/main.pdf`; save the 5-letter submission code with the submission artifact. | `bash scripts/check_icml_submission_ready.sh` first (so you upload a known-good PDF). |
| **2027-01-14 23:59 AoE** (D1) | On the OpenReview submission form, paste the title, abstract and keywords from `.scratch/openreview-metadata.txt`; choose one Contribution Type from the same file; fix the author list. | `bash scripts/check_icml_submission_ready.sh` (step 09 regenerates the metadata file). |
| **Before D2** | Add the "AI Disclosure" unnumbered section to `paper-icml/main.tex` (CC14 of `docs/41` §5) and re-run the readiness script until green. | Phase 78's scope does not add the AI Disclosure; a follow-up phase does. |
| **2027-01-22 23:59 AoE** (D2) | Upload `paper-icml/main-anon.pdf` (as the paper) and `.scratch/phase-78/supplement.zip` (as the anonymous supplementary material). Record the 5-letter papercheck code if the form asks. | `bash scripts/check_icml_submission_ready.sh` MUST exit 0. |
| **2027-01-28 AoE** (FE) | Pay the $20 USD submission fee, or request the low-income-country waiver if eligible. | — |

## What this checklist is NOT

* **Not an author-decisions ledger.** Items like "which Contribution
  Type" and "whether to post on arXiv" are the author's call and are not
  recorded here.
* **Not a replacement for `docs/41`.** `docs/41` is the single source of
  truth for every requirement row, including dates; this file maps each
  row to a check or an action but does not re-state the facts.
* **Not a substitute for reading the live CFP.** The author re-reads
  `https://icml.cc/Conferences/2027/CallForPapers` before submission;
  the rules read on 2026-12-16 are recorded in `docs/41` row by row with
  the source URL and the read date.
