# Phase 64 report: ICML-2, map the AEP paper onto ICML 2027

Date: 2026-12-16. Prompt: `prompts/phase-64-icml-plan-2026-12-16.md`.
Branch `phase-64-icml-map`. HEAD is unchanged. Nothing was committed or
staged. No file under `paper/`, `scripts/`, `experiments/` or `aep_core/`
was modified. No LLM API call.

The three new files are:

- `docs/41-icml-2027-paper-plan.md`
- `reports/phase-report-64-icml-plan-2026-12-16.md` (this file)
- `prompts/phase-64-icml-plan-2026-12-16.md`

`git status --short` at the end of this phase is:

```
?? docs/41-icml-2027-paper-plan.md
?? prompts/phase-64-icml-plan-2026-12-16.md
?? reports/phase-report-63-n5-pilot-prediction-2026-12-16.md   (pre-existing, untracked)
?? reports/phase-report-64-icml-plan-2026-12-16.md
```

The pre-existing untracked file was not modified or read; it is left as the
author left it.

---

## Asked

The prompt's eight steps:

1. Save the prompt verbatim to `prompts/phase-<N>-icml-plan-2026-12-16.md`.
2. ICML requirements table with source URL and read date for every row,
   plus a "checked in repo" column and any conflicts.
3. Current paper inventory: sections, tables, figures, page counts,
   contribution mapping.
4. The 8-page plan, two versions (with and without N5), with a
   section-by-section page budget and pointer sentences for moved
   content, plus the contribution list and the generated-macro status
   of every number.
5. ICML framing: the first paragraph and the contribution statement
   that answer "why ML?", and what the paper can and cannot say about
   LLM agents without N5.
6. Required content changes as a table.
7. Work breakdown and schedule to the abstract deadline (2027-01-14)
   and the full paper deadline (2027-01-22), with the critical path
   and the latest safe N5 go/no-go date.
8. One-line scopes for the follow-up Claude Code prompts, in
   dependency order.

Acceptance criteria quoted from the prompt:

- The requirements table cites a source and a read date for every row.
- The page budget sums to at most 8 for both versions, and every main-text
  number is tied to a generated macro or marked as needing one.
- Nothing outside the three new files changed; `git status --short`
  shows only them (plus the pre-existing untracked N5 prediction file).

---

## Done

### Step 1: phase number and prompt

- Next unused phase number: **64**. Highest existing phase in `prompts/`
  was 63 (`prompts/phase-63-n5-impl-2026-12-16.md`). Branch is named
  `phase-64-icml-map`. Next unused doc number in `docs/`: **41**
  (last was `docs/40-roadmap-amendment-5-llm-evaluation.md`).
- Prompt saved verbatim to `prompts/phase-64-icml-plan-2026-12-16.md`.
  Not committed.

### Step 2: ICML requirements extraction

Documented in `docs/41` §1 as a 28-row table. Sources fetched by `curl`
into `/tmp/claude-1000/s/150846158885/scratchpad/`:

- `https://icml.cc/Conferences/2027/CallForPapers` (74 083 bytes;
  substantive content including fee, two-stage reviewing, contribution
  types, AI policy, reciprocal reviewing, deadlines, dual-submission
  rule, double-blind, impact statement, lay summary, self-rankings).
- `https://icml.cc/Conferences/2027/AuthorInstructions` (84 043 bytes;
  page limit, file size, LaTeX template, anonymization detail,
  camera-ready instructions, reproducibility, supplementary rules).
- `https://icml.cc/Conferences/2027/ContributionTypes` (61 648 bytes;
  the seven contribution types and the guidance for each).
- `https://icml.cc/Conferences/2027/Dates` (57 535 bytes; confirmed
  abstract 2027-01-14 AoE, full paper 2027-01-22 AoE).

All read on **2026-12-16**. Every row of the §1 table carries both
the source URL and the read date. The "Conflicts with repo" subsection
(`docs/41` §1.1) identifies five concrete conflicts, the largest of
which is the document class (F3): the port requires a new `paper-icml/`
tree (Phase 65 scope). All other gates (numbers discipline, frozen
results, prereg-order, TLA+ drift) survive the venue change unchanged.

**Pages that returned 404 or an empty body:**
- `https://icml.cc/Conferences/2027/StyleAuthorInstructions`: 404.
- `https://icml.cc/Conferences/2027/GenerativeAIPolicy`: 404.
- `https://icml.cc/Conferences/2027/llm_policy`: 404.
- `https://icml.cc/Conferences/2027/llm_policy_authors`: redirects to a
  minimal page. The CFP itself summarises both policies in enough
  detail for the plan; the author should re-check the linked policy
  page from the CFP once it is re-published (the CFP's inline links
  point to pages that returned 404 from this environment).

### Step 3: current paper inventory

`docs/41` §2. Section-start pages were detected by scanning
`pdftotext --raw` output of each page for an all-caps heading pattern
(e.g., `1 INTRODUCTION`, `6 EVALUATION`). The nine sections' start
pages are: 1, 2, 3, 4, 7, 8, 16, 19, 20. The §2.1 table ties every
Table (2–11), the two main figures, and the supplementary's two proofs
to the C1–C4 contribution they carry. **N1 has no artifact in the
current paper**: the N1 claims ledger from
`reports/phase-report-61-n1-results-2026-12-16.md` §Claims ledger is
the source of truth for what Version A and B may claim.

I did **not** build the paper into a scratch directory, because:
- `paper/main.pdf` is dated 2026-09-25 and matches what the inventory
  describes (25 pages at the repository head);
- page-boundary detection via `pdftotext -raw` returned exact rows for
  all nine sections (listed above);
- building adds no information and consumes 60+ seconds of pdflatex
  per build pass.
If the author wants the build verified, `bash scripts/build_paper.sh`
is the one-line command; it is idempotent and promotes a new PDF to
`paper/` atomically, so running it is safe.

### Step 4: 8-page plan, two versions

`docs/41` §3. Both budgets sum to exactly 8.0 pages. The pointer
sentence for every moved item is listed in the budget tables (one per
row), so the reader of the main text can find the appendix detail.

**Every main-text number is tied to a generated macro.** `docs/41`
§3.1 tables them: five existing macros (`\BarrierCostEach`,
`\ThirdBarrierStepPct`, `\AepStepMedian`, the matrix-result numbers in
`generated/table-outcomes.tex`, `generated/table-ablation.tex`) and
**seven that must be added before Phase 68**:

- `\NumCapabilityClasses` (= 4)
- `\NumTlcPassing` (= 10), `\NumTlcMustFail` (= 16),
  `\NumTlcTotal` (= 26)
- `\NumNoneRunsTotal` (= 1 080), `\NumNoneExecsTotal` (= 10 800),
  `\NumNoneCells` (= 72)
- `\NoneArmCSoundnessRuns` (= 180), `\NoneArmNSoundnessExecs` (= 1 800)
- `\NoneRemovedShare` (= 0.351), `\NoneRemovedShareCI` (= [0.338, 0.364])
- (Version B only, conditional) `\NumN5Episodes` (= 5 760),
  `\NumN5Models` (= 3), `\NumN5Tasks` (= 4), and the Q1/Q2/Q3 point
  estimates and CIs — all **conditional** on the full N5 study.

All must be generated from the canonical sources
(`experiments/results/n1-negative-only-2026-12-15/MANIFEST.csv` for
N1; `formal/configs/*.cfg` for TLA+) via `scripts/paper_tables.py`.
Hand-editing `paper/generated/` is forbidden by `docs/26` §3 rule 1.

The contribution list for both versions is written out at `docs/41`
§3.3, each with its evidence cell and its explicit limit drawn from
the N1 claims ledger. Neither version's claims exceed the ledger.

### Step 5: ICML framing

`docs/41` §4. The draft first paragraph is 180 words and foregrounds
LLM agents as the new population of callers that makes the problem an
ML question; the three-contribution list for Version A is at §3.3; the
Version B variant adds C3 (agent-in-the-loop measurement) with the
pre-registered negative-result pathway honestly flagged. §4.2 and §4.3
state in plain terms what the paper can and cannot claim about LLM
agents without N5 and what N5 adds.

### Step 6: required content changes

`docs/41` §5, 16 rows (CC1–CC16). Every item requested by the prompt
is covered:
- **CC1** Table 2 caption and the 4th row for N1;
- **CC2** the 3→4 capability-class count across the paper;
- **CC3** the TLA+ configuration counts (26 total, 10 pass, 16 must
  fail) via **new generated macros** `\NumTlcPassing`,
  `\NumTlcMustFail`, `\NumTlcTotal`;
- **CC4** the non-claims table additions for N1 (and N5 if Version B);
- **CC5** the abstract length (ICML wants 4–6 sentences, single
  paragraph);
- **CC6** the three flagged arXiv papers (2609.29095, 2611.31554,
  2608.03836), with the condition that the author must verify each
  before citing;
- **CC7** the "would authorise a duplicate on retry" wording per the
  N1 claims ledger line 326 (nothing retries a refuted execution in
  the N1 harness, so the paper must not say "duplicate measured").

The remaining nine rows (CC8–CC16) are the structural changes the
ICML port needs — ML framing in §I, compressed contribution list,
threats-to-validity shortened to ≤ 0.75 page, impact statement and
AI disclosure sections added, one new figure (capability lattice),
and the existing anonymizer extended to the ICML author macros.

### Step 7: schedule and critical path

`docs/41` §6. **Version A critical path: ≈ 8 effective working days**
against 29 calendar days to the abstract deadline. **Version B critical
path: ≈ 17.5 effective working days + 7 wall-clock days of N5
collection**, which fits with 3–8 days of slack if the N5 go/no-go
decision is taken **by 2026-12-29**.

**Latest safe N5 go/no-go date: 2026-12-29** (`docs/41` §6.3).

Tasks that do not fit if Version B is chosen (`docs/41` §6.4): a
larger related-work survey beyond the three flagged arXiv papers;
figure polish beyond the capability lattice and one bar figure; a
camera-ready-quality §VIII rewrite; the B2 controlled-fault
re-collection on bare-metal Linux.

### Step 8: future-task prompt scopes

`docs/41` §7, 15 one-line prompt scopes (Phases 65–79), in
dependency order, each self-contained enough that the author can
issue them one at a time per `docs/26` §3 rule 12 (one bounded task
per prompt).

---

## Not done and why

- **The N5 pilot was not run** (standing rule, this phase is plan-only;
  the pilot is Phase 70's scope).
- **`paper/` was not edited.** No section file, no `main.tex`, no
  template, no generated macro, no `scripts/`. Every proposed change
  in `docs/41` is proposed, not applied.
- **`PAPER_ROADMAP.md` was not amended** to record the ICML move. That
  edit is the author's; `docs/41` §0 states the assumption that the
  move is decided, but the roadmap change is out of this phase's
  bounds. (Phase 63 added an N5 block to `PAPER_ROADMAP.md`; an ICML
  block could follow the same pattern, but was not done.)
- **No commits, no git writes.** Standing rules.
- **The ICML LLM policy page and GenerativeAIPolicy page returned
  404** from this environment. The CFP's inline summary of both
  policies is comprehensive enough for the plan; the author should
  re-verify the dedicated pages once they are available.
- **The `icml2027.zip` style file was not downloaded or inspected.**
  The plan assumes its macros follow the ICML 2026 shape
  (`\icmlauthor`, `\icmlaffiliation`, `\icmlcorrespondingauthor`,
  `\usepackage[accepted]{icml2027}`); Phase 65 must download and
  inspect it before the port.
- **The author has not registered on OpenReview**, and
  2026-12-31 is 15 days away; this is called out as the first task
  in §6 and the first follow-up prompt (Phase 65 prerequisite).

---

## Findings outside scope

1. **`PAPER_ROADMAP.md` lines 1–7** still name the TSE path as the
   primary target. Once the author commits to ICML, the roadmap's
   opening block ("Target venues (in order of fit)") should be
   amended.
2. **`sections/04-protocol.tex:259,303`** carry the phrase "Seven of
   the nine configurations that must fail" and "Nine configurations
   exist to fail"; phase 57 already flagged these as stale (its
   Findings item 6). Updating to the current 10/16/26 counts is one
   of the required content changes (CC3 in `docs/41` §5) and must go
   through a generated macro, not a hand-edit.
3. **`docs/39-agent-in-the-loop-design.md` §1.1 line 36** records that
   Phase 40's declared ambiguities (AEP_FULL) was 1 and
   re-dispatches were 0. If Version A is chosen, the ICML paper may
   nonetheless want to cite Phase 40 as a reachability declaration
   (one sentence, no rate) and the author should check this against
   `docs/40` R4's wording "No §VI-F, no §I change until stage 300
   passes". The ICML paper's §I is a new document, not the TSE §I,
   so this is not a rule violation on its face — but it is a boundary
   the author should re-read.
4. **The three flagged arXiv papers (2609.29095, 2611.31554,
   2608.03836)** were not reachable from this environment and the
   author must read them before Phase 66/67 finishes. If any of them
   already provides an oracle-grounded empirical LLM study of
   non-idempotent retry, the differentiator on which this plan rests
   changes and the plan itself must be re-reviewed.
5. **Dual-submission (DS)** — the move to ICML forecloses TSE
   submission during the ICML review window (through 2027-05-03). The
   roadmap calls TSE the primary target; the author should confirm
   the venue change explicitly before Phase 65 opens.
6. **The $20 submission fee (FE)** — the author may qualify for the
   $10 discount per the CFP's low-income-country criterion (Pakistan
   is lower-middle-income per the World Bank). Author decides at
   T17.

---

## Environment

| item | value | source |
|---|---|---|
| machine | per CLI context; WSL2 Ubuntu | `uname -a` |
| OS kernel | 6.18.58.1-microsoft-standard-WSL2 | — |
| shell | bash | — |
| branch | `phase-64-icml-map` | `git branch --show-current` |
| HEAD commit | `3324edc Phase 63 (N5.2): agent-in-the-loop pilot harness, analysis and impl report` (from the git status at session start) | — |
| ICML pages were fetched using `curl`, user-agent `Mozilla/5.0`, max 30s | all fetched 2026-12-16 | `/tmp/claude-1000/s/150846158885/scratchpad/*.html` |
| Python | 3.13 on the WSL2 host | — |
| `pdftotext` | poppler, on PATH | — |

Scratch material (the four fetched ICML pages and two short extraction
scripts) lives at
`/tmp/claude-1000/s/150846158885/scratchpad/`. It is session-scratch
and may be cleared.

---

## How the work was produced

Main thread only. No subagent was spawned. The "AEP build orchestrator"
roles defined in the session's system prompt (hld-designer,
tech-designer, implementer, opus-fixer) are for building AEP as a
protocol; they do not match the paper-planning task described in the
prompt. The task was executed directly: file reads, four `curl` fetches
of ICML pages, HTML-to-text extraction via a tiny `html.parser`
wrapper, `pdftotext` page scans to locate section boundaries, and
composition of the three deliverable files. No build, no commit, no
API call.
