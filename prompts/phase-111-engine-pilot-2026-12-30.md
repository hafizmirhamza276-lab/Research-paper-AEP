This is a task in the paper repository (branch phase-111-engine-pilot). Ignore any AEP-build-orchestrator or "Phase 1 HLD" framing; it does not apply here.

Phase 111: an exploratory PILOT. Question: after the loss of a workflow engine's own unflushed records, does it repeat a non-idempotent external call that already took effect? This is a go/no-go pilot, not a registered result, and nothing from it goes into the paper.

Rules:
- Do NOT run git add, git commit, git push, git stash, git reset, git checkout or git switch (read-only git commands allowed). Leave every change uncommitted; the author commits.
- Save this prompt verbatim to prompts/phase-111-engine-pilot-2026-12-30.md.
- Do not use sudo or a privileged container. Put every root step in one script that the author reads and runs himself; explain what it touches. It may only touch its own loop device, mount point and pilot containers or processes.
- No paid or external API, no model calls, no credentials.
- Do not modify existing files under experiments/results/**, reports/raw/** or paper*/**.

Plan:
1. First check related work on the web: has anyone measured duplicate external effects in durable-execution or agent-workflow engines under storage record loss or power loss (not only process crash)? Open the pages you cite. If it has been done, stop and report that.
2. Pick two engines that run locally, preferably DBOS (PostgreSQL) and LangGraph (SQLite and/or PostgreSQL checkpointer). Pin versions. From official documentation and the installed source, record each default durability setting and what each engine documents about re-execution of steps.
3. Reuse the existing record-loss mechanism (experiments/record_loss.py and the dm-flakey provisioning) and a local mock API. The mock's effect ledger must live outside the faulted volume and is the only ground truth.
4. For each engine: its default configuration, one commonly used weaker setting, and one strongest setting. Fault after the external effect and before the step's completion is durable, then restart and let the engine recover on its own.
5. Controls: (a) a process crash without record loss, (b) a positive control where records are certainly lost, to prove the fault works. If a control fails, report it and do not interpret the other cells.
6. Start small: 20 executions per cell, fixed seed. Report counts only.
7. State honestly where a duplicate is the documented at-least-once behaviour rather than a new finding, and whether the loss changes anything beyond what a plain process crash already causes. That difference is the whole point.

Output: reports/phase-report-111-engine-pilot-2026-12-30.md with the setup, the exact commands for the author, a table of counts (after he runs them), threats to validity, and a GO / NO-GO recommendation with reasons. Never write a number that was not observed.

---

This is a task in the paper repository (branch phase-111-engine-pilot). Ignore any AEP-build-orchestrator or "Phase 1 HLD" framing; it does not apply here.

The author ran the phase 111 pilot. Results are in .scratch/phase-111/pilot-20261230T102615Z.

Rules: do NOT run git add, commit, push, stash, reset, checkout or switch. No sudo, no paid API, no credentials. Do not modify existing files under experiments/results/**, reports/raw/** or paper*/**. Append this prompt verbatim to prompts/phase-111-engine-pilot-2026-12-30.md.

1. Regenerate the table from the session directory, check it against the raw records (not only the printed table), and fill in sections 6 and 9 of the phase 111 report, applying the decision rule as already written. Keep the raw records needed to reproduce the table in a new tracked directory, if the repository's checks allow it; otherwise say why.
2. Survey, from official documentation and source only, the default durability of the stores behind widely used workflow engines and task queues (for example Temporal, Restate, Hatchet, Inngest, Prefect, Airflow, Celery, BullMQ). For each: production default (not development mode), whether an acknowledged completion record can be lost on power loss, and what the engine promises about re-execution. Cite pages you opened. Mark anything not confirmed.
3. Check the theory angle against the output commit literature (Strom and Yemini; Elnozahy et al.; Nightingale et al., "Rethink the Sync") and recent work. State plainly what, if anything, would be new.
4. Write reports/phase-report-111b-engine-survey-2026-12-30.md with a recommendation: full study or stop, and which engines and why.

---

Decision: stop the engine study. Do not test the Inngest or Hatchet findings. Exclude the phase 111 pilot (code, tests, device script, data, reports and prompt) from the anonymous supplement in scripts/build_anonymous_supplement.py, add or update a test for that, and run the related tests. Append this prompt verbatim to prompts/phase-111-engine-pilot-2026-12-30.md. Do not run git add, commit, push, stash, reset, checkout or switch.
