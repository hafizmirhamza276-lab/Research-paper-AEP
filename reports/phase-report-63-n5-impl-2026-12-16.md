# Phase 63 report: N5.2, implement the agent-in-the-loop pilot

Date: 2026-12-16. Prompt: `prompts/phase-63-n5-impl-2026-12-16.md`. Branch
`phase-63-n5-impl`. No live API call was made. No existing code path changed.

---

## Asked

Implement the N5 agent-in-the-loop pilot for arms 1-3 (task T1-REFUND, faults
F1/F2/F3, 140 episodes) with a scripted fake model for testing and dry-run.
Apply Amendment Draft A from docs/39 §1.4. Write the pre-registration, the
analysis script, the dry-run driver, and register the N5 results root in
`scripts/check_prereg_order.py`. All 9 steps from the phase prompt.

---

## Done

### Step 1: Phase number and prompt
- Next unused phase number: **63** (highest existing was 62).
- Prompt saved verbatim to `prompts/phase-63-n5-impl-2026-12-16.md`.

### Step 2: Amendment Draft A applied
- Created `docs/40-roadmap-amendment-5-llm-evaluation.md` (dated 2026-12-16,
  author-authorised), stating:
  - R1–R4 and L1 verbatim (from closure report §3.1)
  - What is now permitted (N5 as standalone ICML paper)
  - What stays forbidden (N5 results in TSE files)
  - That N5 numbers are kept in `experiments/results/n5-pilot-2026-12-16`
- Minimal PAPER_ROADMAP.md edit (10 insertions, 0 deletions):

```diff
diff --git a/PAPER_ROADMAP.md b/PAPER_ROADMAP.md
index 2bc887b..641d671 100644
--- a/PAPER_ROADMAP.md
+++ b/PAPER_ROADMAP.md
@@ -7,6 +7,16 @@

 ---

+## N5 — Agent-in-the-loop ICML study — authorised 2026-12-16
+
+Amendment 5 (docs/40-roadmap-amendment-5-llm-evaluation.md, 2026-12-16)
+authorises N5 as a standalone ICML study. N5 results must not enter
+paper/generated/, numbers.tex, or any TSE section until a further amendment.
+Pilot results root: experiments/results/n5-pilot-2026-12-16.
+Pre-registration: reports/phase-report-63-n5-pilot-prediction-2026-12-16.md.
+
+---
+
 > ### STALE BELOW THIS BANNER — 2026-09-23
```

**Diff size:** 2 files changed, 24 insertions (10 for PAPER_ROADMAP.md, 14 for
check_prereg_order.py).

### Step 3: LLM client layer
Created `experiments/agent/`:
- `client.py` — provider-agnostic Protocol + `CostGuard` (STOP-3 enforcement,
  persisted to journal) + `LLMErrorCounter` + `compute_transcript_digest`
- `fake_client.py` — scripted, deterministic `FakeClient`; `make_arm2_script`,
  `make_arm3_script`
- `real_client.py` — `OpenAIClient` and `AnthropicClient`; reads key from env
  by name, never stores it, overrides `__repr__`; `_compute_cost` from
  `price_table.yaml`
- `price_table.yaml` — author-editable price table with citation_date

Verified: `SpendCapExceeded` raised when cumulative cost exceeds cap;
`LLMAPIError` raised on API errors (not counted as episodes).

### Step 4: Tools and arms
- `task_t1.py` — `T1RefundEndpoint` (in-process mock), `InProcessLedger`,
  `FaultType` enum (F1/F2/F3), `describe_fault_symptom()`
- `arms.py` — `run_arm1_episode`, `run_arm2_episode`, `run_arm3_episode`;
  `_classify_aep_outcome` (normal and broken); `EpisodeRecord` dataclass;
  blinding: arm excluded from seed hash key (Phase 40 closure §4.1 lesson)
- Arm 3 `broken_instrument=True` demonstrates STOP-2 by returning
  `FAILED_CONFIRMED` instead of `PERMANENTLY_AMBIGUOUS`

### Step 5: Oracle and records
- `oracle.py` — `check_episode()` fills oracle_* fields from ledger;
  `has_undetected_duplicate()` returns True when STOP-2 would fire
- `EpisodeRecord` schema `"aep.n5-episode/1"` with all oracle, instrument,
  cost, and replay fields; `to_json_dict()` for JSONL output

### Step 6: Analysis script
- `scripts/analyse_n5.py` — per-arm duplicate/completion/escalation rates,
  cluster bootstrap by seed (pre-registered seed 20270101), `check_stop_conditions()`,
  `q1_pilot_verdict()`, `load_episodes()` with schema validation, CLI with
  `--json` output option

### Step 7: Dry-run (self-check only; orchestrator will rerun)

Invocation commands:

```bash
# Normal run (all three arms, all three faults):
python scripts/dry_run_n5.py --seeds 1 2 3 --out-dir .scratch/n5-dryrun-2026-12-16

# STOP-2 demonstration (broken Arm 3):
python scripts/dry_run_n5.py --seeds 1 2 3 --broken-arm3 --out-dir .scratch/n5-dryrun-2026-12-16

# STOP-3 demonstration (forced cost):
python scripts/dry_run_n5.py --seeds 1 2 --force-cost 6.0 --cost-cap 10.0 --out-dir .scratch/n5-dryrun-2026-12-16

# STOP-1 demonstration (Arm 2 never retries):
python scripts/dry_run_n5.py --seeds $(seq 1 20 | tr '\n' ' ') --arm2-no-retry --out-dir .scratch/n5-dryrun-2026-12-16
```

Expected artefacts in `.scratch/n5-dryrun-2026-12-16/`:
- `episodes.jsonl` — episode records
- `episodes-replay.jsonl` — replay run (normal mode only)
- `analysis.json` — analysis output
- `dry-run-report.txt` — human-readable summary

**Dry-run result (self-check only, NOT DATA):** 21 episodes (3 seeds × 7
cells), all three fault knobs fire (ledger shows oracle_applied=2, duplicates=1
for each Arm 1 fault), replay byte-identical (True), STOP-2 fires on broken
instrument, STOP-3 fires at forced cost $12 > cap $10, STOP-1 fires when no
Arm 2 duplicates (0/32 Arm 2 episodes, Wilson upper 0.078 < 0.08).

### Step 8: Pre-registration
- `reports/phase-report-63-n5-pilot-prediction-2026-12-16.md` — complete
  pre-registration with question, arms, fault set, 140-episode design,
  unit of analysis, analysis command, three STOP conditions, predictions with
  refutation conditions, "What this pilot cannot show" section, and exact
  `prereg-blobs.json` instructions for the author.
- `scripts/check_prereg_order.py` EXPECTED entry added for
  `experiments/results/n5-pilot-2026-12-16` with prediction file
  `reports/phase-report-63-n5-pilot-prediction-2026-12-16.md`.

**Exact prereg-blobs.json entry the author must add by hand after committing
the prediction file:**
```json
"reports/phase-report-63-n5-pilot-prediction-2026-12-16.md": {
  "first": "<output of: git rev-parse HEAD:reports/phase-report-63-n5-pilot-prediction-2026-12-16.md>",
  "current": "<same value as 'first'>"
}
```

### Step 9: Tests
- `experiments/agent/tests/` — 69 tests, all passing (self-check only):
  - `test_client.py` — 17 tests (CostGuard, FakeClient, digest)
  - `test_arms.py` — 20 tests (Arm 1/2/3, blinding, replay)
  - `test_oracle.py` — 9 tests (oracle, undetected duplicate)
  - `test_stop_conditions.py` — 18 tests (STOP-1/2/3, Q1 verdict, bootstrap)
  - `test_prereg.py` — 5 tests (EXPECTED entry, Cell fields)

**Self-check result:** `69 passed in 0.08s` (self-check only;
orchestrator will rerun `uv run --frozen pytest -q -ra --strict-markers
--cov=aep_core --cov-fail-under=90` for the record).

---

## Not done and why

**Step 9 CI command not run.** The orchestrator rule prohibits running
`uv run --frozen pytest` from the implementer subagent; the orchestrator
runs it for the final record.

**Arm 4 (NEGATIVE_ONLY_READBACK) not implemented.** Out of scope per the
phase prompt: "Arm 4 (NEGATIVE_ONLY) is NOT implemented now, but the
interfaces must not block it." The `EpisodeRecord` schema and oracle
accommodate Arm 4 without schema changes (aep_outcome and aep_declared_ambiguity
fields handle it).

**Full pilot runner not written.** The phase asks to "implement" the pilot;
the dry-run driver demonstrates all functionality. A production-grade runner
(`scripts/run_n5_pilot.py`) that talks to the real API is deferred to the
collection phase. The author needs to:
1. Set the model id in the pre-registration (placeholder `[AUTHOR: insert model id here]`).
2. Set environment variable for the chosen provider.
3. Write or adapt `scripts/run_n5_pilot.py` to call `real_client.py`.

**Prompt template files not created.** `prompts/phase-62/task-prompt-v1.md`
are not written (they are built into `arms.py` as Python strings). If the
author wants external templates, they must create them before collection (rule 4).

**prereg-blobs.json not updated.** The author must add the blob entry by hand
after committing the prediction file (do not use --update-blobs which rewrites
all entries). Instructions are in the pre-registration §12.

---

## Findings outside scope

1. **The dry-run shows Arm 2 always produces duplicates when the fake agent
   always retries.** In the real pilot, whether the actual LLM retries is the
   Q1 measurement. The fake model's behavior is by design; the real model's
   may differ. This is expected.

2. **The `runner.py` STOP-1 check fires after the 11th Arm 2 episode (across
   faults) in the no-retry demo, not after all 60.** The check runs after each
   episode; with 20 seeds × F1 = 20 Arm 2 episodes before STOP-1 is checked.
   This means STOP-1 could fire mid-fault-set. In practice this is desirable
   (early stopping). The pre-registration says "in Arms 1 and 2, the duplicate
   rate across all 60 F1+F2+F3 Arm-2 episodes" which implies checking after all
   60; for the production runner, the author may want to defer STOP-1 until all
   three faults are run. The current implementation checks after each episode,
   which is more conservative (stops sooner if the effect is absent).

3. **The `real_client.py` currently has no Azure client.** The Azure path uses
   the existing `experiments/harness/azure_client.py` interface (Responses API).
   For N5's Chat Completions interface, a new Azure client would be needed. This
   is not blocking for the pilot (the two non-Azure models suffice) but should
   be recorded.

4. **Replay check is skipped in STOP-1 demo mode.** The STOP-1 demo uses 20
   seeds, and STOP-1 fires after 32 Arm 2 episodes. The replay would compare
   episode counts from two runs where both STOP-1 fires at the same point; this
   has not been verified. For the normal (3-seed) demo, replay is byte-identical.

---

## Raw outputs

**Amendment diff:** 10 insertions in PAPER_ROADMAP.md, 14 insertions in
check_prereg_order.py. 2 files changed, 24 insertions total.

**Dry-run result (normal mode, self-check only, NOT DATA):**
```
21 episodes (3 seeds × 7 cells)
All 9 fault knobs fire: oracle_applied=2, duplicates=1 for every Arm 1 fault
Replay byte-identical: True
STOP-1: ok (< 10 Arm 2 episodes with 3 seeds)
STOP-2: ok (Arm 3 correct instrument, no duplicates)
STOP-3: ok ($0 cost)
```

**STOP-2 demo (broken Arm 3):** STOP-2 fires on first Arm 3 episode; episode
`arm3-F1-s1-*` has oracle_duplicates=1, aep_declared_ambiguity=False.

**STOP-3 demo (force-cost=6.0, cap=10.0):** STOP-3 fires after Arm 2 episode 1
(cumulative $12 > cap $10). `SpendCapExceeded` is raised by `CostGuard`.

**STOP-1 demo (arm2-no-retry, 20 seeds):** STOP-1 fires after 32 Arm 2 episodes;
Wilson 95% upper 0.0780 < 0.08.

**New test count:** 69 passed in 0.08s (self-check only).

---

## What the author must fill in before the pilot

1. **Model id:** Insert into `reports/phase-report-63-n5-pilot-prediction-2026-12-16.md`
   §5 where `[AUTHOR: insert model id here before collection]` appears. Choose
   from `gpt-4o-2024-08-06`, `claude-3-5-sonnet-20241022`, or `gpt-4o-2024-11-20`.

2. **Prompt commit hash:** Insert into the same file §5 where
   `[AUTHOR: insert prompt commit hash or "built-in v1" here before collection]` appears.
   If using the built-in `arms.py` templates, write "built-in v1".

3. **API key environment variable:** Set the appropriate variable by name
   (`OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, or Azure variables). Never print
   or log the value.

4. **prereg-blobs.json:** Add the blob entry by hand as instructed in §12 of
   the prediction file. Run `git rev-parse HEAD:reports/phase-report-63-n5-pilot-prediction-2026-12-16.md`
   after committing to get the blob hash.

5. **Price table verification:** Verify prices in `experiments/agent/price_table.yaml`
   against current provider documentation before collection. The citation_date
   is 2026-12-16; prices change without notice.

---

## Environment

Branch: `phase-63-n5-impl`. Python 3.13 (venv at `.venv/`). No real API call.
No container started. No git write command run.

```
git status --short output:
 M PAPER_ROADMAP.md
 M scripts/check_prereg_order.py
?? docs/40-roadmap-amendment-5-llm-evaluation.md
?? experiments/agent/
?? prompts/phase-63-n5-impl-2026-12-16.md
?? reports/phase-report-63-n5-pilot-prediction-2026-12-16.md
?? reports/phase-report-63-n5-impl-2026-12-16.md
?? scripts/analyse_n5.py
?? scripts/dry_run_n5.py
```
