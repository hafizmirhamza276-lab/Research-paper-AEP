# 41 — ICML 2027 paper plan: mapping the AEP paper onto an 8-page ML-venue submission

Phase 64 (ICML-2). Plan only, no paper edits. Prompt:
`prompts/phase-64-icml-plan-2026-12-16.md`. Report:
`reports/phase-report-64-icml-plan-2026-12-16.md`.

All ICML facts were extracted from the ICML 2027 site on **2026-12-16**; each
row of §1 cites its source URL and read date. Where this plan proposes a
schedule or a page budget, it is a proposal for the author to execute in later
phases, not a change applied here.

---

## 0. Context and non-negotiables

- **Target venue:** ICML 2027 (main track). The current paper
  (`paper/main.tex`, IEEE TSE, 25 pages + 7-page supplementary) is being
  mapped onto an ICML submission; the TSE manuscript is **not** being
  modified in this phase.
- **Dual submission is forbidden** (CFP, see §1 row DS). If the paper is sent
  to ICML, it must not be concurrently under TSE review. The decision to
  move to ICML is the author's; this plan assumes it has been taken.
- **New material to place:** N1 (NEGATIVE_ONLY_READBACK: `docs/38`, phase-57
  TLA+ work, phase-61 results) and, conditional on the pilot, N5 (agent-in-
  the-loop evaluation, `docs/39`, `docs/40`). N5's pilot is not yet run.
- **R1–R4 and L1 still apply** to Phase 40 data per `docs/40` §4. This plan
  does not change them. N5 numbers (if produced) go in the ICML paper only;
  they do not enter `paper/generated/`, `numbers.tex`, or any TSE file
  without a further amendment.
- **Single author.** All submission-quota and reciprocal-reviewing rules in
  §1 apply to one person on one submission.

---

## 1. ICML 2027 requirements extraction

Every row cites its source URL and the date read (2026-12-16 unless otherwise
noted). The **"Checked in repo"** column records how, or whether, this
repository currently enforces the requirement. **"Conflict with repo"** names
a gate or practice that must change.

| # | Requirement (paraphrased, never quoting > 15 words) | Source URL | Read date | Checked in repo | Conflict / action |
|---|---|---|---|---|---|
| F1 | Main body limit is 8 pages; references, appendix, impact statement, AI disclosure are **unlimited** and uncounted. Camera-ready gets one extra page. | `https://icml.cc/Conferences/2027/CallForPapers`; `https://icml.cc/Conferences/2027/AuthorInstructions` | 2026-12-16 | Not checked. `scripts/build_paper.sh` prints page count via `Output written ... (N pages`, but no gate. | Add a gate: fail build if main-text pages > 8 (excluding appendix after `\newpage`). |
| F2 | Single PDF ≤ 50 MB at submission; ≤ 20 MB at camera-ready. | AuthorInstructions | 2026-12-16 | Not checked. | Add a size check to the ICML build (trivial: `wc -c`). |
| F3 | Use the official `icml2027.zip` LaTeX class and example paper; no other typesetting supported. | AuthorInstructions | 2026-12-16 | **Not met.** Paper uses `IEEEtran` with `compsoc`. | Port to `icml2027.cls` in a new `paper-icml/` tree (Phase 65). |
| F4 | US letter paper size required. | AuthorInstructions | 2026-12-16 | Current PDF is US letter (`pdfinfo paper/main.pdf` → 612×792 pts). | None. |
| F5 | Use `\usepackage[accepted]{icml2027}` only for camera-ready; submission uses the unaccepted option. | AuthorInstructions | 2026-12-16 | N/A today. | Submission build must omit `[accepted]`. |
| F6 | Must pass automated ICML papercheck (`papercheck.icml.cc`) and obtain a 5-letter submission code before upload (camera-ready path; submission-time checker not stated). | AuthorInstructions | 2026-12-16 | Not checked. | Phase 74 runs the checker; keep the code with the submission artifact. |
| A1 | Double-blind: anonymize all identifying information, acknowledgements, grant numbers, and links to public code repos. | AuthorInstructions | 2026-12-16 | Partially met. `scripts/build_paper.sh --anonymous` already strips name, ORCID, GitHub URL, DOI, PDF metadata, figure paths, timestamps. See `paper/main.tex:115-205`. | **Reused as-is** — the existing anonymizer is stronger than ICML requires. Keep. |
| A2 | Submissions revealing identity are automatically rejected. | AuthorInstructions | 2026-12-16 | Enforced by anonymous build and `scripts/check_no_repo_paths.py`. | None (keep). |
| A3 | Authors may post on arXiv during review, but must not advertise the submission as an ICML submission. | CFP | 2026-12-16 | N/A — author's social-media discipline. | Make an author rule, not a repo change. |
| A4 | If a non-anonymized preprint exists, the submission must not refer to it. | AuthorInstructions | 2026-12-16 | N/A today; relevant if arXiv preprint is posted first. | Handle at submission. |
| DS | No dual or substantially overlapping submission. Submissions overlapping with others by the same authors treated as prior work. | CFP | 2026-12-16 | N/A; author decides. | **Author must withdraw/suspend the TSE plan** before ICML submission. |
| C1 | Must select exactly one Contribution Type: General / Theory / Application-driven / Concept and Feasibility / Negative Results / Datasets, Evaluations and Benchmarks / Position. | CFP; `https://icml.cc/Conferences/2027/ContributionTypes` | 2026-12-16 | N/A. | **Recommended primary type:** *Datasets, Evaluations and Benchmarks* (the paper's spine is an oracle-grounded fault-injection evaluation of a new capability class). Secondary elements: Theory (Prop 1 & 2), Application-driven (agents/legacy APIs). Author decides. |
| ET | Impact statement is required; separate section at end, uncounted toward the 8 pages. | CFP | 2026-12-16 | Not present in `paper/main.tex`. | Add in the ICML port (Phase 75). The IEEE paper has no equivalent. |
| AI | AI Disclosure Statement is required; unnumbered section next to Acknowledgements and Impact Statement, before References; uncounted. Covers substantive use of generative AI in ideation, reasoning, coding, drafting, etc. | CFP | 2026-12-16 | Project already has `reports/ai-use-disclosure-source-2026-09-25.md` and `reports/ai-disclosure-2026-09-24.md`. | Reuse disclosure wording in a new unnumbered §; align with ICML's examples, not IEEE's. |
| RW | Reciprocal reviewing: every submission must name one author as reciprocal reviewer; authors with ≥ 3 submissions must serve on PC. | CFP | 2026-12-16 | Author has one submission. | Author must designate self as reciprocal reviewer and meet reviewer eligibility criteria (CFP link). |
| SQ | Author may appear on at most 20 submissions; at most 2 if not reciprocal-reviewer-eligible. | CFP | 2026-12-16 | Author has one submission. | None. |
| FE | $20 USD submission fee per paper; nonrefundable; discount/waiver possible for low-income-country authors. Pay by Jan 28 AoE or paper is desk-rejected. | CFP | 2026-12-16 | N/A. | Budget task. |
| OR | OpenReview account recommended by **2026-12-31 AoE**; non-institutional email may take up to two weeks to activate. | CFP; AuthorInstructions | 2026-12-16 | N/A. | **Task for the author this week** (Phase 65 prerequisite). |
| D1 | Abstract submission deadline: **2027-01-14 23:59 AoE**. Title and complete author list fixed by this date; placeholder abstracts rewritten substantively may be removed. | CFP; `https://icml.cc/Conferences/2027/Dates` | 2026-12-16 | N/A. | Hard gate in the schedule (§6). |
| D2 | Full paper submission deadline: **2027-01-22 23:59 AoE**. | CFP; Dates | 2026-12-16 | N/A. | Hard gate. |
| D3 | First-stage rejection notification: 2027-02-23. Final decisions: 2027-05-03. | CFP; Dates | 2026-12-16 | N/A. | Plan-only. |
| CR | Camera-ready deadline: 2027-05-28 AoE. Body limit relaxes to 9 pages. | AuthorInstructions | 2026-12-16 | N/A. | Deferred; only matters if accepted. |
| LS | Accepted papers must submit a "lay summary" at camera-ready. | CFP | 2026-12-16 | N/A today. | Deferred. |
| RP | Reproducibility: code submission encouraged via **anonymous** repo or zipped supplementary; authors must not link to a non-anonymized repo. | AuthorInstructions | 2026-12-16 | Partially met. Repo is non-anonymized; `scripts/build_paper.sh --anonymous` replaces the URL with "available via the submission system" (`paper/main.tex:150-165`). | Submission can either (a) upload code zip as supplementary (allowed; unlimited pages/data) or (b) point to a fresh anonymous GitHub mirror on a frozen branch. **Author decides at Phase 74.** |
| AR | Supplementary material (zip/pdf) is allowed and anonymized; no size limit stated. | AuthorInstructions | 2026-12-16 | N/A. | The 7-page `paper/supplementary.pdf` can fold into the single-PDF appendix, since ICML allows unlimited appendix pages inside the same PDF. **Preferred: fold into appendix**, reducing the number of files to manage. |
| ER | Peer-review ethics: no plagiarism, no prompt injection, no advertising during review, no collusion. | CFP | 2026-12-16 | Author compliance. | None. |
| OP | Optional in-person attendance: accepted papers can be proceedings-only (virtual registration suffices). | CFP | 2026-12-16 | Deferred. | None. |
| IX | ICML abstract style: single paragraph, ideally 4–6 sentences. | AuthorInstructions | 2026-12-16 | Current abstract is ~400 words; also a single paragraph. | Rewrite (see §4 and §5). |

### 1.1 Conflicts between ICML requirements and repository gates

The existing build and numbers-discipline gates (`docs/26` §3 rule 1/3,
`scripts/check_paper_numbers.py`, `scripts/build_paper.sh`,
`scripts/paper_tables.py`) are mostly compatible with ICML: the "every number
has a CSV cell comment" discipline is strictly stronger than anything ICML
requires, and the frozen-results invariant does not conflict with the
venue change. The concrete conflicts are:

1. **Document class (F3).** `scripts/build_paper.sh` hardcodes neither `IEEEtran` nor `icml2027`; it is a generic `pdflatex` driver that respects the `\documentclass` in the input file. **No change needed to the driver.** The ICML paper lives in its own tree (proposed: `paper-icml/`) with its own `main.tex` using `\documentclass{icml2027}`, so the IEEE build is not disturbed.
2. **Anonymity check (A1/A2).** The existing `--anonymous` branch targets IEEE prose constructs (ORCID line, `\authorcontact` footnote, Zenodo DOI sentence). An ICML `\icmlaffiliation`/`\icmlauthor` block is a different surface that the author block in `paper/main.tex:216-220` does not cover. **Phase 65 must extend or replace the anonymizer for the ICML tree**, covering the ICML-specific author macros, `\icmlcorrespondingauthor`, and the `\printAffiliationsAndNotice{...}` call (AuthorInstructions, camera-ready instructions). A regression test that checks the anonymous PDF names nobody is required.
3. **Numbers gate (F3).** `scripts/check_paper_numbers.py` must learn the ICML tree root. Running it against both trees is safer than switching; the IEEE build still exists in the git history and may be needed for the comparison manuscript the author may keep for later venues.
4. **Page-count gate.** Nothing in the repo today enforces "≤ 8 main pages (not counting appendix)". A new gate must be added (Phase 68/75). The appendix boundary is made machine-readable by a single marker (e.g., a comment `% ICML-APPENDIX-STARTS-HERE` on its own line); the gate counts PDF pages up to that marker's rendered page.
5. **Impact statement (ET) and AI disclosure (AI).** The paper has neither as a numbered section. Both must be added in the ICML port, outside the 8-page body.
6. **No conflicts with:** TLA+ drift gate, prereg-order gate, freeze/manifest tooling, Lua CAS invariants, test suite.

### 1.2 Other requirements, considered and discarded

- **LLM-reviewer policy (CFP, "LLM use in Reviewing"):** governs reviewers, not authors. No author action.
- **Self-rankings (CFP):** required only for authors with multiple submissions. Single author with one submission: not applicable.
- **Conflict-of-interest paragraph (AuthorInstructions, camera-ready only):** mandatory in the camera-ready, not the submission.
- **Fee-waiver program (CFP):** author chooses. Pakistan is a lower-middle-income country per the World Bank, so the discounted $10 fee may apply; author verifies at payment time.
- **Prompt-injection prohibition (CFP, ER):** standard; no repo action.

---

## 2. Current paper inventory

Source: `paper/main.pdf` (built 2026-09-25, 25 pages, 439 330 bytes) and
`paper/sections/*.tex`. Section page spans were detected by scanning
`pdftotext --raw` output of each page for the heading pattern (reproduced below
for traceability). Word counts come from `wc -w` on the `.tex` source; they are
approximations because they count `\command` tokens too.

Section-start pages in the current PDF:

| Section (as rendered) | Starts at page | Ends at page | Pages | Source file | ~words (src) |
|---|---|---|---|---|---|
| 1 Introduction | 1 | 1 | 1 (shared with title/abstract) | `sections/01-introduction.tex` | ~900 |
| 2 Motivating Traces | 2 | 2 | ~1 | `sections/02-motivating.tex` | ~820 |
| 3 System and Failure Model | 3 | 3 | ~2 (with Table 2 & 4) | `sections/03-model.tex` | ~1 250 |
| 4 The AEP Protocol | 4 | 6 | ~3 | `sections/04-protocol.tex` | ~2 300 |
| 5 Implementation | 7 | 7 | ~1 | `sections/05-implementation.tex` | ~360 |
| 6 Evaluation | 8 | 15 | ~8 | `sections/06-evaluation.tex` | ~6 400 |
| 7 Related Work | 16 | 18 | ~3 | `sections/07-related.tex` | ~2 300 |
| 8 Artifact Availability | 19 | 19 | ~1 | `sections/09-artifact.tex` | ~770 |
| 9 Threats to Validity | 20 | 23 | ~4 | `sections/08-threats.tex` | ~2 800 |
| References | 23 | 25 | ~3 | `refs.bib` (34–40 refs) | — |
| **Main text total** | | | **~22 body + ~3 refs = 25** | | **~17 900** |

Note: the `\input` order in `paper/main.tex:284-285` puts `09-artifact` before
`08-threats`, so the filename numbers are not the rendered section numbers
(main.tex lines 272-283 document this deliberately).

Supplementary (`paper/supplementary.pdf`, 7 pages): proofs `supp:provable`,
`supp:provable-detail`; per-session tables for RQ1/RQ2; latency tables; the
third-barrier price (`\BarrierCostEach`, `\ThirdBarrierStepPct`).

### 2.1 Tables and figures, with role and claim mapping

Contributions are C1–C4 (`sections/01-introduction.tex:71-131`) and **N1** is
the new material from `docs/38` + `reports/phase-report-61`.

| Artifact | Source | Rendered in | Role | Carries claim |
|---|---|---|---|---|
| Table 1 (not in current build; was in older version) | — | — | removed earlier | — |
| Table 2 Endpoint reconciliation capability | `sections/03-model.tex` (begin{table}) | §3, page 4 | 3-class lattice; the caption's "ceiling on what any protocol can conclude" | **Scope of C1 and N1.** Needs update to 4 classes. |
| Table 3 Crash points | `sections/03-model.tex` | §3 | enumerates the 6 crash points `ROADMAP_CRASH_POINTS` | Fault model (C3) |
| Table 4 Non-claims | `sections/03-model.tex`, page 5 | §3 | the non-claims list | C1, honest scope |
| Table 5 Recovery classification | `sections/04-protocol.tex` | §4, page 6 | the transition decisions for each outcome class | C1, C2 |
| Table 6 (impl/protocol) | `sections/04-protocol.tex` | §4 | state-machine transition table | C1, C2 |
| Figure 1 Protocol sequence | `sections/04-protocol.tex` | §4 | the TikZ protocol diagram | C2 |
| Table 7 Outcomes (the trilemma, measured) | `paper/generated/table-outcomes.tex` (generated) | §6, page 10 | **the headline results table**: undetected duplicates, lost effects, declared ambiguity per system × capability | **C3** |
| Table 8/9 (ablation, by-crashpoint) | `paper/generated/table-ablation.tex`, `table-ambiguity-by-crashpoint.tex` | §6 | the barrier ablation (RQ2) and the per-crash-point breakdown | **C4** |
| Table 10 Deployment choice | `paper/generated/table-deployment-choice.tex` | §6 (supplementary cross-ref) | decomposition of detection vs prevention cost | **C4** |
| Table 11 Latency | `paper/generated/table-latency.tex` | §6 | RQ3 cost numbers (`\BarrierCostEach`, `\AepStepMedian`) | **C3 cost** |
| Figure 2 Recovery figure (in `06-evaluation.tex`) | `sections/06-evaluation.tex` | §6 | RQ4 recovery timing figure | **C3** |
| Supp. Table S1/S2 (proofs, per-session) | `paper/supplementary.tex` | Supplementary PDF | durable-state equivalence between crash points; per-session matrix detail | C1 (support), C3 (sensitivity) |

The current paper has **0 N1 artifacts** — N1 is new material not yet
integrated. The N1 claims ledger (`reports/phase-report-61-n1-results-2026-12-16.md`
§Claims ledger, lines 317-338) is the source of truth for what the N1 material
can claim.

### 2.2 How the build and numbers gate work (current)

- `scripts/build_paper.sh` (`bash scripts/build_paper.sh` or `--anonymous`)
  builds in `.scratch/paper-build/<job>.XXXXXX/`, runs pdflatex ×3 with
  bibtex, verifies the staged `.bbl` is the one just produced, runs
  `scripts/check_paper_numbers.py`, `scripts/check_no_repo_paths.py`, and
  `scripts/check_american_spelling.py` on the staged PDF, and atomically
  promotes to `paper/`. Any failure preserves the previous PDF.
- `scripts/check_paper_numbers.py` reads the two CSV sources listed in
  `main.tex:11-26` (per-cell-metrics.csv for rates; latency-and-throughput.csv
  for timings) and refuses to let any annotated number drift from its source.
- `paper/generated/numbers.tex` is **machine-written** from frozen CSVs
  via `scripts/paper_tables.py`; `docs/26` §3 rule 1 forbids hand-editing it.
- For the ICML tree, the same two scripts will work with a config knob for
  the new tree root (Phase 68).

---

## 3. The 8-page plan

Target: **8 pages of body text** (ICML F1), with references/appendix/impact
statement/AI disclosure unlimited (F1, ET, AI). For the budget below, "p"
means pages in the ICML single-column format; the ICML template typesets
~800–900 words/page (conservative), so 8 p ≈ 6 400–7 200 body words.

Both budgets start from the same opening spine (title block, §1, §2) and
diverge at the results.

Each line of the budget quotes the sentence in the main text that **points
to** the appendix item (where the main text keeps a one-sentence
reference to moved material); this is the "pointer sentence" the author
must retain so a reader can find the detail.

### 3.1 Version A — without N5 (8 pages)

| § | Section | Pages | What stays in main | What moves to appendix | What is cut |
|---|---|---|---|---|---|
| 1 | Introduction + Contributions | 1.00 | ICML framing paragraph (§4 below), trilemma in one sentence each, the 3-contribution list (§4), the non-claims table collapsed to 3 bullets | — | §1.3 ("What this paper does not claim") expanded version |
| 2 | Problem model | 0.75 | One paragraph on principals/clocks/endpoint; the **4-row** capability table (Table 2, now with NEGATIVE_ONLY); 1-paragraph failure model | Full S0–S5 statements; Table 3 (crash points) in full; Table 4 (non-claims) in full; Figure 1 (protocol sequence with crash points) | §3 bullets that just name a term |
| 3 | Protocol (P1 / P2 / P3) | 1.00 | One paragraph per property with its code-path citation; **one-sentence** mention of the state machine with reference to appendix Figure A1; Table 5 (recovery classification) collapsed to 4 rows | Full state machine (Table 6, Figure 1, §4.5); the dispatch-guard design in C2; the model-checking subsection pointing to TLA+ counts | §4's "Ordering" subsection (implicit) |
| 4 | **N1: NEGATIVE_ONLY_READBACK** (NEW) | 1.50 | Definition of the aggregate (`a0`, `a1`, `d`); Proposition 1 (soundness) stated, proof moved; Proposition 2 (tightness) stated, proof moved; **one** sentence naming the TLA+ 10/16 pass/fail configuration counts from a generated macro | Full S0–S5 assumption table; the 22-row interleaving enumeration (§3.2 of `docs/38`); full proofs; Prop 3 (POSITIVE+NEGATIVE composition); TLA+ config list | Row 20/21/22 extended discussion |
| 5 | Experimental design | 0.50 | The matrix: 6 crash points × 4 capability classes × N arms; oracle = mock ledger; unit = run (not execution); pre-registration pointer | Full regime list; `check_prereg_order` detail; fault-landing distribution; harness commits | Session-3B history |
| 6 | Results | 2.00 | **Table 7** (outcomes, headline, now with the fourth capability column); **the N1 verdict panel**: H1/H2/H2′/H3 verdicts with run-clustered CIs, each a single row; the ablation sentence (barrier does not change detection); 1 paragraph per RQ summary | `paper/generated/table-ablation.tex` in full; per-crash-point breakdown (`table-ambiguity-by-crashpoint.tex`); the prevention-vs-write-loss distinction detail; latency tables; RQ4 recovery figure | Per-session tables |
| 7 | Related work | 0.50 | **Compressed §7** around the three-question framework (what the endpoint must supply / can it report unknown / residual when the assumption fails); cite durable execution, idempotency-key practice, Testable Non-Undoable Operations, and the three arXiv papers listed in §5 below once the author has verified them | Full §7 subsections; the extended durable-orchestration positioning; the LangGraph/AutoGen/MCP comparison | — |
| 8 | Limitations + brief conclusion | 0.75 | Threats: construct (mock only), external (WSL + one host), conclusion (post-hoc margins); "where not to use": one paragraph | Full §VIII subsections; "An earlier draft" commentary (already gone); per-paragraph internal-validity list | — |
| — | **Impact statement** (uncounted) | 0.00 (not in budget) | Short paragraph; adopt the ICML "advances the field of ML..." default **only if the author judges no further discussion is warranted**, otherwise a 3–5 sentence paragraph on the agent-safety angle | — | — |
| — | **AI Disclosure** (uncounted) | 0.00 (not in budget) | Reuse `reports/ai-disclosure-2026-09-24.md` wording, trimmed | — | — |
| — | **References** (uncounted) | — | — | — | — |
| — | **Appendix** (uncounted) | — | Everything moved above; TLA+ configuration table; full fault-injection matrix per cell; the §VI-C3 write-loss cell; §VI-C2 prevention controlled-fault detail; the Phase 56 implementation deviation list from `docs/38` §12; the N1 interleaving enumeration | — | — |
| **Total** | | **8.00** | | | |

**Every number in the main text must be backed by a generated macro.** The
proposed main-text numbers are:

| Number in main text | Source macro / needed macro | Status |
|---|---|---|
| 6 crash points | `\NumCrashPoints` (verify exists; else add) | **needs verification** |
| 4 capability classes | `\NumCapabilityClasses` (does not exist) | **NEW MACRO NEEDED** |
| 1 080 N1 runs, 10 800 executions | needs generation from `experiments/results/n1-negative-only-2026-12-15/MANIFEST.csv` | **NEW MACRO NEEDED** |
| 72 N1 cells | same source | **NEW MACRO NEEDED** |
| 0 unsound refutations at q=0 (over 1800 executions) | `scripts/analyse_n1.py` output | **NEW MACRO NEEDED** |
| 0.351 [0.338, 0.364] removed-share | same | **NEW MACRO NEEDED** |
| 10 TLA+ configs pass, 16 must fail (26 total) | `formal/configs/*.cfg` and expectations | **NEW MACRO NEEDED** |
| RQ1 matrix numbers (per-cell duplicates, lost, ambiguity) | existing (`\AepStepMedian`, etc.) | **EXISTS** |
| `\BarrierCostEach` 983.3 ms | existing | **EXISTS** |
| `\ThirdBarrierStepPct` 24.6 % | existing (supplementary only; promote to main if used) | **EXISTS** |
| 1 080 runs settled; 0 undetected duplicates in arm C (all 36 cells) | needs macro from N1 analysis | **NEW MACRO NEEDED** |

**Note:** every "NEW MACRO NEEDED" row must be added by extending
`scripts/paper_tables.py`; `docs/26` §3 rule 1 forbids hand-edits to
`paper/generated/`.

### 3.2 Version B — with N5 (8 pages)

Version B is admissible only if the N5 pilot (140 episodes, cost ~$3,
~52 minutes wall-clock at 4 workers per `docs/39` §5.3) meets the pilot's
GO conditions and the full 5 760-episode study is collected and analysed
before the full paper deadline.

| § | Section | Pages | What stays in main | What moves to appendix | What is cut |
|---|---|---|---|---|---|
| 1 | Introduction + Contributions | 1.00 | As in Version A, but the ML-framing paragraph (§4) foregrounds LLM agents; contribution list is 3 items with N5 as C3 | — | — |
| 2 | Problem model | 0.50 | Shortened: the capability table, 2-paragraph failure model. S0–S5 moved | S0–S5, full non-claims, state-machine | — |
| 3 | Protocol (P1 / P2 / P3) | 0.75 | One paragraph per property, no transition detail | Transition table, state-machine figure | Dispatch-guard wording subtlety |
| 4 | **N1** (sketch) | 1.00 | Capability lattice figure (2×2); Proposition 1 statement; one sentence on Proposition 2; the TLA+ configuration counts | Proofs; interleaving; tightness; Prop 3 | — |
| 5 | **Experimental design** (matrix + N5 arms) | 0.75 | 2-paragraph description of both: matrix (1 080 runs) and N5 (5 760 episodes); unit of analysis = run (matrix) / (task, seed) (N5); pre-registration pointers to both | Full matrix regimes; full N5 design (arms, tasks, models, prompts); the pilot vs full-study distinction | — |
| 6 | **Matrix results** (N1 panel only) | 1.50 | Table 7 (outcomes with the 4th class); the N1 verdict panel (one row per hypothesis) | Full per-cell tables; ablation detail | — |
| 7 | **Agent-in-the-loop results** (NEW) | 1.50 | Q1 (does the agent retry?): duplicate rate by model × arm, 1 row per model; Q2 (does AEP typing change it?): the Arm3 − Arm2 difference; Q3 (does NEGATIVE_ONLY further reduce escalations?): one row per task; the soundness row: `unsound_retries = 0` (required); one figure (duplicate rate by model × arm) | Full 5 760-episode table; per-fault breakdown; prompt sensitivity (v1 vs v2); token/USD cost; Phase 40 lessons applied list | Per-task granular tables |
| 8 | Related + Limitations + Conclusion | 1.00 | Related work (same three-question framework, agents-reliability citations prioritised); limitations (model non-determinism, mock endpoint, Phase 40 alias hazard mitigated by frozen snapshots); 2-sentence conclusion | Full §VII; full §VIII | — |
| — | **Impact / AI / References / Appendix** | — (uncounted) | — | — | — |
| **Total** | | **8.00** | | | |

**Additional macros needed for Version B** (beyond Version A):

| Number | Source | Status |
|---|---|---|
| 5 760 episodes, 4 tasks, 3 models, 2 arms-vs-arms | from the N5 results root (not yet collected) | **CONDITIONAL** |
| Q1 duplicate rate per model (Arm 2) | `scripts/analyse_n5.py` output | **CONDITIONAL** |
| Q2 Arm3−Arm2 difference, per model | same | **CONDITIONAL** |
| Q3 escalation drop per task, Arm4 unsound_retries = 0 | same | **CONDITIONAL** |

### 3.3 Contribution list as it will read at ICML

Each contribution carries its evidence cell and the limit per the N1 claims
ledger (`reports/phase-report-61-n1-results-2026-12-16.md` §Claims ledger).

**Version A (without N5), three contributions:**

- **C1 — Declared-ambiguity formulation and a four-class capability
  lattice with a new refutable class.** We define the three-way trade
  (undetected duplicate / lost effect / declared ambiguity) that any
  protocol over a non-idempotent endpoint must choose a corner of, and we
  extend the endpoint-capability classification with
  NEGATIVE_ONLY_READBACK. Proposition 1 (soundness under S0–S5) and
  Proposition 2 (tightness by indistinguishability) delimit exactly what
  any protocol can decide per class. **Evidence:** docs/38 §3, §4;
  Prop 1 proof. **Limit:** assumptions are self-declared and S5 cannot
  be bought with time; the real-endpoint survey is not done.
- **C2 — An oracle-grounded, pre-registered evaluation of the four
  capability classes under six crash points.** 1 080 runs / 10 800
  executions on `NEGATIVE_ONLY_READBACK` × `NO_READBACK` × 6 crash
  points × 3 stale-read levels × 2 foreign-writer rates, with a
  ledger-backed oracle. All four pre-registered hypotheses NOT REFUTED.
  AEP-N1 shows 0 undetected duplicates, 0 lost effects at q = 0 across
  1 800 executions (both arms). The class removes 0.351 [0.338, 0.364]
  of declared ambiguity at the two pre-dispatch crash points. The
  mechanism is model-checked (TLA+, 10 passing / 16 must-fail
  configurations). **Evidence:** H1, H2, H2′, H3 from
  `phase-report-61-n1-results` §Verdicts. **Limit:** mock endpoint only;
  per-resource aggregate (λ = 0 by construction); one host;
  `appendfsync everysec`.
- **C3 — Decomposition of the pre-dispatch record from the durability
  barrier.** By ablation, detection comes from the pre-dispatch record +
  no-re-entry, not from the fsync barrier; the barrier contributes
  prevention under a narrower fault than it appears. This changes what
  a deployment must pay for: detection is nearly free, prevention is
  where the barrier cost lives. **Evidence:** matrix ablation cells;
  §VI-B/C/D of the current paper. **Limit:** prevention magnitude is
  one controlled-fault cell under the current harness.

**Version B (with N5), replace C3 with the pair:**

- **C3 — Agent-in-the-loop measurement of declared ambiguity.** In
  5 760 pre-registered episodes, three frozen LLM snapshots
  (`gpt-4o-2024-08-06`, `claude-3-5-sonnet-20241022`, Azure
  `gpt-4o-2024-11-20`), four tasks, we measure Q1 (do agents retry
  under a non-idempotent ambiguous outcome?), Q2 (does AEP's
  `PERMANENTLY_AMBIGUOUS` typed outcome change retry behaviour?), and
  Q3 (does NEGATIVE_ONLY_READBACK's refutation reduce escalations
  without unsound retry?). **Evidence:** full study verdicts (if
  collected). **Limit:** mock endpoint; three frozen snapshots; prompt
  sensitivity bounded by one v1/v2 comparison; no production LLM retry
  rate claim.
- **C4 — Decomposition of the record from the barrier.** As C3 of
  Version A.

---

## 4. ICML framing: the first paragraph and the contribution statement

**Reviewer question the paper must answer early:** *why does this belong at
ICML?*

### 4.1 The first paragraph of §1 (draft)

> Large-language-model agents are the new population of callers for
> enterprise APIs that were written years before autonomous software
> existed. Many such APIs are non-idempotent, accept no idempotency key,
> and cannot be queried afterwards to determine whether a mutation was
> applied; when the agent's execution crashes around the call, no
> protocol can guarantee exactly-once execution without the endpoint's
> cooperation. The agent's choice is which failure mode to accept — an
> undetected duplicate, a lost effect, or a declared ambiguity — and
> that choice is empirical: it depends on the endpoint's capability,
> on the protocol's state discipline, and (as this paper measures) on
> how the agent reacts to a typed ambiguity it has not been trained to
> expect. We study this as a machine-learning problem because the
> caller's retry decision is learned rather than specified, and the
> safety consequences compound across every tool call in an agent
> trajectory. We formalise what is possible per endpoint capability,
> prove soundness and tightness for a new fourth class that permits
> sound refutation of non-idempotent calls under a monotone aggregate,
> and measure what the protocol can decide and what agents do with that
> decision.

(Single paragraph, ~180 words, intended to meet the ICML "4–6 sentence"
abstract shape in spirit, and to land the ML framing before any protocol
detail.)

### 4.2 What the paper **can** claim about LLM agents without N5

Without N5, the paper cannot claim any empirical result about LLM retry
behaviour under declared ambiguity. What it can say honestly:

- The protocol framework and the capability lattice are motivated by
  the agent setting but **evaluated with scripted callers**.
- The claim "the choice of failure mode is where agent safety lives" is
  a **position** supported by the protocol design, not by LLM
  measurements.
- The paper can cite the Phase 40 agent-reachability finding as
  motivation only (a declaration that an Azure-hosted LLM did encounter
  the crash-point ambiguity), but **cannot quote any rate** (R1/R2 of
  the Phase 40 closure, `docs/40` §2, bar it).

### 4.3 What N5 adds

If N5 is collected and included (Version B), the paper adds:

- Q1: a measured retry rate per model under ambiguous non-idempotent
  calls (the headline empirical claim connecting agents to the problem).
- Q2: a measured difference in retry rate when the ambiguity is typed
  (AEP's `PERMANENTLY_AMBIGUOUS`) vs the raw tool outcome.
- Q3: a measured reduction in escalations when NEGATIVE_ONLY_READBACK's
  refutation is available, with `unsound_retries = 0` as a required
  soundness check.

Honesty note: if Q1 is refuted (agents already handle ambiguity
conservatively), the paper's ML framing becomes a **negative-results**
story — a publishable one that must be stated as such (see `docs/39`
§3.9 "Negative result interpretation"). This change in framing is
pre-registered.

---

## 5. Required content changes

Every change below is proposed; none is made in this phase. Each row cites
the current wording (where the paper has one) and the proposed change.

| # | Place in paper | What changes | Why |
|---|---|---|---|
| CC1 | Table 2 caption (`sections/03-model.tex`), currently "Endpoint reconciliation capability. The right-hand column is the ceiling on what any protocol can conclude, and Section 6.2 shows AEP's declared-ambiguity rate tracking it." | Keep the caption wording verbatim; it is now provably correct per declared class via Proposition 2's tightness result (`docs/38` §4). Add a cite: "Proposition 2 proves this ceiling tight per class." Add a 4th row for `NEGATIVE_ONLY_READBACK` ("No", "Yes, from a monotone aggregate under S0–S5"). | N1 fills the fourth cell of the 2×2 (prove-applied × prove-not-applied) lattice and makes the "ceiling" statement a theorem, not a design assertion. |
| CC2 | Every place the paper says "three capability classes" or "three classes" or "three reconciliation capabilities" | Change "three" → "four" and add N1 in the enumeration. Current occurrences likely in: §I contribution C3 (`sections/01-introduction.tex:94`), §III model, §VI setup, §VII related, §VIII threats. Grep: `grep -nE 'three (reconciliation|endpoint|capability|classes|response)' paper/sections/*.tex`. | N1 adds a class; failing to update is a factual error. |
| CC3 | TLA+ configuration counts, currently in `paper/sections/04-protocol.tex:259` ("Seven of the nine configurations that must fail") and :303 ("Nine configurations exist to fail"), also `scripts/run_tlc.sh:6` and `tests/test_run_tlc_expectations.py:4` | Replace with **generated macros**. Proposed names: `\NumTlcPassing` (= 10), `\NumTlcMustFail` (= 16), `\NumTlcTotal` (= 26). Generator reads `formal/configs/*.cfg` and counts `EXPECT fail` vs `EXPECT pass`. The paper then reads "$\NumTlcPassing{}$ of the $\NumTlcTotal{}$ configurations pass, $\NumTlcMustFail{}$ must fail." | Phase 57 added 10 configurations and `docs/26` §3 rule 1 forbids hand-edits. The script/test comments are findings-outside-scope per phase 57. |
| CC4 | Non-claims table (Table 4, `sections/03-model.tex`) | Add two rows for N1: "no claim for real endpoints (only the mock `ledger_postings_agg`)", "no production-rate benefit claim — 0.351 is the stratified share under crash probability 1.0". If Version B: add two rows for N5: "no production LLM retry rate claim", "pilot cost-level only, three frozen snapshots". | N1 claims ledger explicitly lists these; honesty rule in `docs/26` §3 rule 11. |
| CC5 | Abstract (`paper/main.tex:226-253`) | Rewrite to a single paragraph, 4–6 sentences, ~200 words. Lead with the agent framing and the trilemma; name the four-class lattice and N1 as the new result; name the fault-injection matrix as the method; end with the detection/prevention decomposition. No raw statistics except the counts (1 080 runs; 4 classes). | ICML requires 4–6 sentences, no cap on word count but the convention is tight. The current ~400-word abstract is too long and lists statistics. |
| CC6 | Related work (`sections/07-related.tex`) | **Cite arXiv 2609.29095, 2611.31554, 2608.03836** once the author has verified they exist and said what they say. The N5 design (`docs/39` §5.1) flags overlap risk with the first two; they were unreachable from that environment. Until the author has confirmed each paper's content: do not cite, do not characterise. If any one of them already provides an oracle-grounded empirical LLM study of non-idempotent retry, N5's differentiation changes and §VII must change too. | The design document declared these are the main related-work risks. |
| CC7 | The N1 result wording: never write "duplicate measured" where only an unsound refutation was observed | In the N1 section, use the phrase **"would authorise a duplicate on retry"** or **"an unsound refutation (a lost effect in this harness, a duplicate on a retrying caller)"**. Do not write "duplicate measured" or "duplicate occurred": `phase-report-61` §Claims ledger line 326 states explicitly that AEP-full is `NEXT_EXECUTION`, nothing retries a refuted execution in the N1 harness, and the 223 UNSOUND executions were lost effects, not realised duplicates. | Factual correctness; prevents an over-claim a reviewer will catch. |
| CC8 | §I first paragraph (`sections/01-introduction.tex:4-11`) | Replace with the ML-framing paragraph in §4.1 above. | Reviewer's first question is "why ML?" |
| CC9 | §I contribution list (`sections/01-introduction.tex:72-131`) | Replace C1–C4 with the 3-contribution list in §3.3. | ICML style is fewer, crisper contributions. |
| CC10 | §VIII "Threats to Validity", currently 4 pages | Reduce to ≤ 0.75 page in main; move the rest to the appendix. Keep: construct validity (mock), external (one host), conclusion (post-hoc margins), each one sentence. Remove references to "an earlier draft" (should already be gone per phase 27). | Length; ICML is terser than TSE. |
| CC11 | §IX Artifact Availability (currently §VIII in rendered order), 1 page | Reduce to one paragraph in the appendix. The DOI pointer remains; the anonymous reviewing path replaces the GitHub URL per A1/A2. | 1 page is too much; ICML supplementary covers it. |
| CC12 | Author block (`paper/main.tex:216-220`), ORCID, email, ICML affiliations | Delete entirely for submission; replace with ICML `\icmlauthor{}` + `\icmlaffiliation{}` macros, and anonymise them in the anonymous build. Correspondence footnote: remove for submission (A1). | Double-blind. |
| CC13 | Impact statement (NEW) | Add an unnumbered section "Impact Statement" between the conclusion and the references (ET). First draft: a 3–5 sentence paragraph on the agent-safety angle (prevents unsafe duplicates in financial/regulatory tools when an agent calls a non-idempotent API). If the author judges nothing beyond the default is warranted, use the CFP's default template verbatim. | ICML requirement (CFP, ET). Does not count against page budget. |
| CC14 | AI Disclosure (NEW) | Add an unnumbered section "AI Disclosure" next to Acknowledgements and Impact Statement, before References (CFP, AI). Reuse the wording in `reports/ai-disclosure-2026-09-24.md` and `reports/ai-use-disclosure-source-2026-09-25.md`, trimmed for ICML's wording on substantive AI use (ideation, code generation, drafting). | ICML requirement; existing content is a starting point. |
| CC15 | Figures | Add: **(a) the capability lattice** as a 2×2 square (can-prove-APPLIED × can-prove-NOT_APPLIED), with each cell naming its class (NO_READBACK / POSITIVE_ONLY / NEGATIVE_ONLY / AUTHORITATIVE) — `docs/38` §11 already sketched this. Figure must be TikZ (anonymizer-friendly). **(b) one bar figure** of the outcomes per capability × system (compressed from Table 7). If Version B: **(c) a duplicate-rate figure** of model × arm from the N5 full study. | ICML prefers figures to prose; the current paper has only one TikZ figure. |
| CC16 | Dispatch-guard discussion (C2, `sections/01-introduction.tex:80-89`, `sections/04-protocol.tex`) | Compress to one sentence in main; move the subtlety (in-process guard, non-cryptographic) to the appendix. | Length; this subtlety is for the TSE reviewer and not load-bearing for the ICML version. |

---

## 6. Schedule from 2026-12-16 to 2027-01-22

Today is 2026-12-16 (Tuesday). Abstract deadline **2027-01-14 AoE**
(Thursday, 29 days away). Full paper deadline **2027-01-22 AoE** (Friday, 37
days away). OpenReview account **by 2026-12-31 AoE** (suggested, 15 days
away).

Per-task day estimates below assume a focused solo author. "Days" means
effective working days, not calendar days; spans in parentheses are
calendar.

### 6.1 Ordered task list (both versions)

| # | Task | Days | Earliest start | Deadline | Blocks |
|---|---|---|---|---|---|
| T0 | **OpenReview account registration** (if not held) — must be done by Dec 31 AoE per OR | 0.1 | 2026-12-16 | **2026-12-31** | All submission-related steps |
| T1 | **Template port**: new `paper-icml/` tree; `main.tex` with `\documentclass{icml2027}`; `\input` the same section files initially; extend anonymizer and the numbers check to the new tree root | 2.0 | 2026-12-18 | 2026-12-22 | T2, T3 |
| T2 | **Abstract + §I rewrite**: ML framing paragraph (§4.1); the 3-contribution list (§3.3) | 1.0 | 2026-12-22 | 2026-12-23 | — |
| T3 | **N1 integration** (prose + Props 1 & 2 statements + verdict panel + new generated macros for the N1 numbers in §3.1 Table) | 2.5 | 2026-12-22 | 2026-12-26 | T6 |
| T4 | **Capability-lattice figure + outcomes bar figure** | 1.5 | 2026-12-23 | 2026-12-27 | T6 |
| T5 | **Compression pass**: cut §2, §3, §4, §5, §7, §8 to the Version-A page budget; move cut content to the appendix; verify every main-text number has a macro; run the page-count gate | 2.0 | 2026-12-27 | 2026-12-30 | T6 |
| T6 | **Numbers-gate + papercheck + anonymous build**, Version A (no-N5 path, keep in parallel as the fallback) | 1.0 | 2026-12-30 | 2026-12-31 | T9 (submission) |
| T7 | **N5 pilot**: run 140 episodes (3 arms, 1 task, 3 faults, 1 model, 1 prompt) per `docs/39` §5.3; verify the STOP conditions do not fire (per `phase-report-63-n5-impl` §6 the dry-run driver is ready) | 1.5 (0.5 prep + 0.5 collect + 0.5 analyse) | 2026-12-23 | **2026-12-28** | T8 only |
| T8 | **N5 go / no-go decision** (author + supervisor) | 0.1 | 2026-12-28 | **2026-12-29** | T9 and T10 |
| T9 | **N5 full collection**: 5 760 episodes, 36 h wall-clock at 4 parallel workers, spread over 7 days (per `docs/39` §4.4), analysis script `scripts/analyse_n5.py` (built in phase 63) | 7.0 (mostly unattended) | 2026-12-29 | 2027-01-05 | T10 |
| T10 | **N5 prose integration** (§6.x results subsection, N5 figure, extended related work, Version B compression) | 2.0 | 2027-01-05 | 2027-01-07 | T11 |
| T11 | **Related-work rewrite**: cite arXiv 2609.29095, 2611.31554, 2608.03836 after author verifies them (CC6); restructure around the three-question framework (`sections/07-related.tex`'s existing shape) | 1.0 | 2026-12-31 (verifications first) | 2027-01-08 | T12 |
| T12 | **Impact + AI disclosure sections** (CC13, CC14) | 0.25 | 2027-01-08 | 2027-01-09 | T13 |
| T13 | **Anonymity pass** (grep for identity; extend anonymizer for ICML author macros per §1.1 item 2; author-level audit of the anonymous PDF) | 0.5 | 2027-01-09 | 2027-01-10 | T14 |
| T14 | **Final numbers gate + papercheck + size check** (CC13 impact + CC14 disclosure in place) | 0.5 | 2027-01-10 | 2027-01-11 | T15, T16 |
| T15 | **Abstract submission on OpenReview** (title + author list + abstract fixed) | 0.1 | 2027-01-12 | **2027-01-14 AoE** | — |
| T16 | **Full paper submission on OpenReview** (PDF + optional code zip) | 0.1 | 2027-01-20 | **2027-01-22 AoE** | — |
| T17 | **$20 fee payment / waiver request on OpenReview** | 0.1 | 2027-01-22 | **2027-01-28 AoE** | — |

### 6.2 Critical path

**Version A (without N5):**
`T0 → T1 → T3 → T5 → T6 → T14 → T15 → T16`. **Longest chain: T1 (2.0) + T3
(2.5) + T5 (2.0) + T6 (1.0) + T14 (0.5) ≈ 8 effective working days**, with
~29 calendar days of headroom. Low risk.

**Version B (with N5):**
`T0 → T1 → T3 → T7 → T8 → T9 → T10 → T5 → T14 → T15 → T16`.
Longest chain: T1 (2) + T3 (2.5) + T7 (1.5) + T9 (7.0 wall) + T10 (2.0) + T5
(2.0) + T14 (0.5) ≈ **17.5 effective working days + 7 calendar days of
unattended N9 wall-clock**, against 29 calendar days to the abstract and 37
to the full paper. **Feasible but tight — N5 full study must start by 2026-12-29.**

### 6.3 Latest safe date for the N5 go/no-go

**2026-12-29**. This leaves:
- 7 days for the full study (ends 2027-01-05);
- 2 days for N5 prose + figure integration (ends 2027-01-07);
- 2 days for compression to 8 pages (ends 2027-01-09);
- 2 days for impact/AI/anonymity/final build (ends 2027-01-11);
- 3 days of slack before the abstract deadline (2027-01-14);
- 8 days of further slack before the full paper deadline (2027-01-22).

**One day later (2026-12-30)** eats the compression slack and leaves no
buffer for a re-collection. **2026-12-28 is the preferred date;
2026-12-29 is the last safe date; anything later makes Version B infeasible.**

### 6.4 Tasks that do not fit if Version B is chosen

- **Expanded related-work survey** beyond verifying and citing the three
  flagged arXiv papers (T11 reduces to a verify-and-cite task, not a
  survey).
- **Figure polish beyond minimum** (T4 produces the lattice and one bar
  figure; a sequence-figure-with-crash-points-overlaid is dropped).
- **A camera-ready-quality rewrite of §VIII** (compression to 0.75 page
  is forced; no stylistic sweep).
- **Reconciling L2/L3/L4 "deferred to the length pass" items from
  `PAPER_ROADMAP.md`** — these were for the TSE version and are
  effectively made moot by the ICML compression.
- **A controlled-fault re-collection** of the Phase 8 B2 cell on
  bare-metal Linux (`docs/26` §4 WS-0 ticked-off item; this stays
  deferred and is noted in §VIII as external-validity limit).

---

## 7. Future-task prompt scopes

One-line scope per follow-up phase, in dependency order. Each is a
Claude Code prompt the author can issue one at a time; they follow
`docs/26-journal-readiness-direction.md` §3 (prompt-provenance,
one-bounded-task, numbers-discipline, pre-registration where applicable)
and §6 (prompt template).

1. **Phase 65 — ICML template port**: create `paper-icml/` with
   `\documentclass{icml2027}` and the ICML author/anonymity macros;
   `\input` the existing section files; extend `scripts/build_paper.sh` or
   add `scripts/build_icml_paper.sh` to build the new tree; extend
   `scripts/check_paper_numbers.py` to know the new tree root; add an
   anonymous-build regression that fails if the author name appears in
   the output PDF. **Prerequisite: author has registered on OpenReview.**
2. **Phase 66 — ICML intro and contributions**: write the ML-framing
   paragraph (`docs/41` §4.1) and the three-contribution list
   (`docs/41` §3.3 Version A) into `paper-icml/sections/01-introduction.tex`;
   verify `\cref` references still resolve; do not rewrite other
   sections.
3. **Phase 67 — N1 prose integration**: add the N1 section
   (Definition + Prop 1 statement + Prop 2 statement + the H1/H2/H2′/H3
   verdict panel row) using the new generated macros proposed in
   `docs/41` §3.1; move Props 1 & 2 proofs to the appendix.
4. **Phase 68 — Compression to 8 pages, Version A**: produce an 8-page
   main-text version matching the `docs/41` §3.1 budget; add a
   `% ICML-APPENDIX-STARTS-HERE` marker and a page-count gate script;
   verify page count ≤ 8 excluding appendix.
5. **Phase 69 — Related work rewrite and reference verification**: have
   the author read arXiv 2609.29095, 2611.31554 and 2608.03836;
   decide which to cite and what each says in ≤ 15 words; restructure
   §7 around the three-question frame; add any other citations the ICML
   audience expects (durable execution, Testable Non-Undoable
   Operations, agent-safety literature).
6. **Phase 70 — N5 pilot collection**: run the 140-episode pilot per
   `reports/phase-report-63-n5-pilot-prediction-2026-12-16.md`, enforce
   the three STOP conditions, deliver a short pilot report with the Q1
   verdict and the author's recommended go/no-go.
7. **Phase 71 (CONDITIONAL on GO) — N5 go/no-go decision**: author +
   supervisor review of the pilot report; write the decision note;
   amend `docs/40` if N5 is incorporated into the ICML paper.
8. **Phase 72 (CONDITIONAL) — N5 full collection**: run 5 760 episodes
   per the N5 pre-registration; freeze and manifest the root
   `experiments/results/n5-full-<date>/` per the existing
   `scripts/freeze_results.py --n5` pattern.
9. **Phase 73 (CONDITIONAL) — N5 prose + figure integration (Version B)**: add §6.x LLM-agent results subsection; one figure of duplicate
   rate × arm × model; compress the matrix results to accommodate
   the N5 pages per `docs/41` §3.2.
10. **Phase 74 — Capability-lattice figure and outcomes bar figure**:
    TikZ figure for the 2×2 lattice; one bar figure of the matrix
    outcomes; both must be reproducible from `paper_tables.py`-level
    scripts, not hand-drawn.
11. **Phase 75 — Impact statement + AI Disclosure**: add the two
    unnumbered sections per CC13 and CC14; cross-check against the
    existing `reports/ai-disclosure-2026-09-24.md` text; verify ICML
    policy conformance.
12. **Phase 76 — Anonymity audit + papercheck + final numbers gate**:
    rebuild anonymous PDF; run the ICML papercheck tool
    (`papercheck.icml.cc`) and keep the 5-letter code; verify
    `scripts/check_paper_numbers.py` is green on `paper-icml/`.
13. **Phase 77 — Abstract submission on OpenReview** (2027-01-14 AoE).
14. **Phase 78 — Full paper submission on OpenReview** (2027-01-22 AoE).
15. **Phase 79 — Fee payment / waiver request** (2027-01-28 AoE).

---

## 8. Biggest risk

**The N5 pilot has not been run and the author must register on OpenReview
within 15 days.** The pilot (`phase-report-63-n5-pilot-prediction`) is
cheap (~$3, ~1 hour wall) but requires an API key and an author's
Q1-verdict judgment. If the pilot is delayed past 2026-12-29, Version B
becomes infeasible and the paper must go to ICML as Version A (which
honestly says what it cannot claim about LLM agents). That is a
publishable Version A, but it reduces the ML-venue fit and the overlap
risk against arXiv 2609.29095 and 2611.31554 (per `docs/39` §5.1) rises
because N5's measurement was going to be the differentiator.

Secondary risks:

- **The three flagged arXiv papers** may contain material that changes
  the differentiator. The author must read them before deciding
  between Version A and B.
- **The ICML template port (T1)** is 2 days but may be longer if
  IEEEtran-specific macros (`\IEEEtitleabstractindextext`,
  `\IEEEdisplaynontitleabstractindextext`) are hard to unwind. A fresh
  `icml2027.cls`-based `main.tex` is simpler than a port.
- **Dual submission (DS)** means moving to ICML is a one-way door for
  this manuscript. If ICML rejects, the author can submit to TSE
  afterwards — but during ICML review, no TSE submission.
