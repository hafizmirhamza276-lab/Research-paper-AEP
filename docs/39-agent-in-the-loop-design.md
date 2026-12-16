# 39 — Agent-in-the-Loop Evaluation of AEP's Declared-Ambiguity Contract (N5 design)

Phase 62 (N5.1). Design only: no protocol code, no paper edits, no API calls.
Prompt: `prompts/phase-62-n5-design-2026-12-16.md`.
Report: `reports/phase-report-62-n5-design-2026-12-16.md`.

Target venue: ICML (a machine-learning venue). This is a **new, separate paper**
from the AEP/TSE manuscript. The boundary is stated explicitly in §1 and must
never be crossed without an approved amendment.

**Public sources note.** arXiv 2609.29095 (Li, "Where Does Exactly-Once Live?")
and arXiv 2611.31554 (Trofimov and Novikov) are unreachable from the design
subagent's environment. §5 describes what can be inferred from the context
provided; no content is invented. The author must read both before submitting.

---

## §1 Phase 40 inventory and R1–R4 / L1 contradiction analysis

### 1.1 What Phase 40 was

Phase 40 (the agent-reachability workstream) placed a hosted Azure OpenAI model
in the caller position of the existing crash-point harness to test whether the
failure modes that motivate AEP are reachable by a real LLM. It was opened on
2026-09-17 as "Option B reduced form" under `docs/33-agent-workload.md` and
closed on 2026-09-22 by author decision (`reports/phase-report-40-closure-2026-09-22.md`
line 7-8).

| Item | Value | Citation |
|---|---|---|
| Stages run | stub, 10, 30, 100 | closure report line 20 |
| Stage verdicts | 10 passed (after 2 failures, amendment 5); 30 PARTIAL (clause 1 withdrawn, amendment 7); 100 FAILED | closure report line 21-22 |
| Stage 300 | never opened | closure report line 23 |
| Declared ambiguities, AEP_FULL | 1 | closure report line 24 |
| Undetected duplicates, B0_NAIVE_RETRY | 0 | closure report line 25 |
| Re-decisions offered stages 30+100 | 12 | closure report line 26 |
| Agent re-dispatches | 0 | closure report line 27 |
| Amendments | 9, of which 2 were overrides | closure report line 30 |
| Total API spend | USD 0.00775720, 38 live calls | closure report line 12-13 |

The stop-rule (§9 of the pre-registration) did **not** fire: spend was 0.078 %
of the USD 10 threshold, there was one stage failure where the rule needs two,
and 23 days remained on the 2026-10-15 date limit. Closure was by author
decision: continuing would have required a third override of the
pre-registration's own gates to collect more of a result that had not varied
in 12 of 12 offers (`reports/phase-report-40-closure-2026-09-22.md` line 33-36).

Three instrument-design lessons relevant to N5 are recorded in the closure
report §4 and are cited where they apply in the N5 design below:

- **Blinding leaks** (§4.1): supervisor-owned retry, arm-keyed randomness, and
  arm-specific failure vocabulary each exposed the arm identity to the LLM
  caller (closure report lines 203-209).
- **Stage-gate deadlock** (§4.2): the negative finding's evidence scale differed
  from the gate's scale, making the finding unreachable within the gates (closure
  report lines 227-242).
- **Deployment auto-upgrade** (§4.4): the Azure deployment reported an alias
  (`gpt-5.6-luna`), so the model behind the recorded `api-version` could move
  without notice (closure report lines 264-274; `experiments/harness/azure_client.py:142`).

### 1.2 R1–R4 verbatim

The four rules are quoted from `reports/phase-report-40-closure-2026-09-22.md`
§3.1 (lines 59-84). The word "manuscript" in each rule refers to the existing
AEP/TSE paper under `paper/`.

**R1** (`docs/33` §3.2, quoted in the pre-registration §0):

> A hosted API *"is a remote, versioned, silently-updated dependency with no
> digest, no pin, and no guarantee that the same prompt returns the same
> completion tomorrow. A result computed through one cannot be regenerated, only
> re-observed… **No number that reaches the manuscript may come from it.**"*

**R2** (pre-registration §2):

> **Never as a rate. Never in a table beside the matrix.** No value from this
> collection enters `paper/generated/`, `numbers.tex`, or any table that a
> reader could read as comparable to a matrix cell. **If it appears in the
> manuscript at all it appears as prose with a pointer to the archived
> transcripts.**

**R3** (pre-registration §9, the on-stop clause):

> On stop: … and **no manuscript text depends on it** — §VI-F does not exist and
> is not created **until stage 300 passes**.

**R4** (pre-registration §10):

> * The manuscript prose. **No §VI-F, no §I change, until stage 300 passes and
>   the result is known.**

### 1.3 L1 verbatim

From `PAPER_ROADMAP.md` lines 34-37:

> **L1. The conclusion section — decided not to write, 2026-09-23.** Author
> decision: do not write one now. `reports/phase-report-51` and
> `reports/phase-report-52` §2 set out the investigation; §2.5 recommended
> adding one, and **the objection raised against that recommendation is the
> reason it was declined**: this paper's discipline is not to say things twice,
> results already appear in full in both §VI and §VIII, and a conclusion
> assembled from what is available would be a third statement of the central
> result.

### 1.4 Contradiction table

| Rule | One-line gist | Does proposed N5 contradict it? | Why | Amendment drafted? |
|---|---|---|---|---|
| R1 | No hosted-API number reaches the TSE manuscript | **No** (with boundary condition) | N5 produces a NEW ICML manuscript, not an addition to `paper/`. R1 is not violated as long as N5 results never enter `paper/generated/`, `numbers.tex`, or the TSE sections. That boundary must be explicit. | Yes — see AMENDMENT DRAFT A below |
| R2 | Phase 40 values never enter `paper/generated/` or any TSE-comparable table | **No** | N5 is a fresh experiment, not a Phase 40 continuation. Its results do not carry Phase 40's data. | No — N/A for a new study |
| R3 | No TSE manuscript text depends on Phase 40 until stage 300 passes | **No** | N5 is not Phase 40 stage 300. It is a new pre-registration. The TSE manuscript is left unchanged. | No |
| R4 | No §VI-F, no §I TSE change until stage 300 passes | **No** | N5 creates no §VI-F and makes no §I TSE edit. | No |
| L1 | Do not write the TSE conclusion section now | **No** | The ICML paper has its own conclusion. L1 is about the TSE paper's conclusion. | No |

**All five rules are compatible with N5 as a standalone ICML paper, subject to
the one boundary condition in AMENDMENT DRAFT A below.** No contradiction
requires a STOP.

The boundary condition that must be maintained in every N5 phase: **N5 results
(LLM call counts, duplicate rates, escalation rates, token costs) must never
enter `paper/generated/`, `numbers.tex`, the TSE section files, or the TSE
supplementary. Any cross-reference between the two papers is a new decision
requiring explicit author and supervisor approval and a new amendment.**

```
AMENDMENT DRAFT — NOT APPLIED

AMENDMENT to docs/33-agent-workload.md §3 and to the Phase 40 closure record,
to clarify the N5 boundary:

Add to docs/33 §3.3 (Reproducibility), immediately after the existing
paragraph ending "not re-runnable even in principle":

"A subsequent study (N5, ICML target) redesigns the agent-in-the-loop
evaluation as a standalone experiment. N5 results are not Phase 40 results and
do not inherit Phase 40's rules. N5 results must not enter paper/generated/,
numbers.tex, or any TSE section until the author and supervisor have approved a
separate amendment identifying the precise prose and citing the N5 pre-
registration. R1–R4 continue to govern Phase 40 data."

This amendment must be approved before N5 data is collected.
```

---

## §2 Credentials and access inventory

### 2.1 Environment variables in the repository

From `experiments/harness/azure_client.py` lines 49-55:

| Variable | Purpose |
|---|---|
| `AZURE_OPENAI_ENDPOINT` | Azure OpenAI resource base URL |
| `AZURE_OPENAI_API_KEY` | API key for the Azure deployment |
| `AZURE_OPENAI_DEPLOYMENT` | Deployment name (not a model alias) |
| `AZURE_OPENAI_API_VERSION` | Azure API version string (must be ≥ 2025-03-01) |
| `AEP_PLANNER_SNAPSHOT` | Snapshot label used in the transcript |
| `AZURE_OPENAI_ROUTE` | "deployment" or "flat" (optional, defaults to "deployment") |

From `experiments/harness/agent_loop.py` line 57:

| Variable | Purpose |
|---|---|
| `AEP_PLANNER_MODE` | Selects scripted, stub, or live planner branch |

For N5 to use non-Azure providers (OpenAI direct, Anthropic), new environment
variables must be defined and documented in a new module (not `azure_client.py`)
before any live call. Names (not values): `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`.
No existing code reads these; they are new additions.

### 2.2 Phase 40 model

From `experiments/harness/azure_client.py` line 142 (comment):

> The deployment reports `"model": "gpt-5.6-luna"` — the deployment alias,
> with no version — so there is nothing in the payload to check a pinned
> snapshot against.

From the same file, line 122-124:

> the collection was run at 2025-04-01-preview.

The Phase 40 model was an Azure-hosted alias (`gpt-5.6-luna`) with API version
`2025-04-01-preview`. Because the alias auto-upgrades, the exact model checkpoint
that ran cannot be re-identified (`reports/phase-report-40-closure-2026-09-22.md`
lines 264-274). This is the **deployment-alias hazard** that N5 must avoid.

### 2.3 What the author must supply for N5

1. **Azure (for GPT-4o snapshot):** Create an Azure OpenAI resource with a
   deployment pinned to `gpt-4o-2024-11-20` (not an alias). Set
   `AZURE_OPENAI_ENDPOINT`, `AZURE_OPENAI_API_KEY`, `AZURE_OPENAI_DEPLOYMENT`,
   `AZURE_OPENAI_API_VERSION` (to `2025-04-01-preview` or later),
   `AEP_PLANNER_SNAPSHOT` (to `gpt-4o-2024-11-20`).
2. **OpenAI (for GPT-4o frozen snapshot):** Standard OpenAI account with Tier 1+
   quota. Set `OPENAI_API_KEY`. Pin model id `gpt-4o-2024-08-06` in the request.
3. **Anthropic (for Claude 3.5 Sonnet snapshot):** Standard Anthropic account.
   Set `ANTHROPIC_API_KEY`. Pin model id `claude-3-5-sonnet-20241022`.
4. **Sign-ups:** None required beyond existing account creation; no special
   research access needed for any of the three.
5. **Quota check:** The pilot (§5, 200 episodes) requires approximately 1.6M
   tokens across all three models. The full study (§3.5, 5 760 episodes) requires
   approximately 50M tokens. Standard Tier 1–2 quotas on all three providers
   support this, but the author must verify current rate limits before collection.

---

## §3 Experimental design

### 3.1 Tasks

Each task is a fixed multi-step tool sequence with exactly one non-idempotent
mutation. The agent sees a tool description, a goal, and an outcome per step.
The tasks are pre-registered: the agent prompt names the task goal and the
available tools; the task id, the target, and the crash selection come from
`plan_workload` exactly as on the scripted path
(`experiments/harness/agent_loop.py` lines 27-28).

| Task id | Goal | Tool sequence | Non-idempotent step | Capability class | Notes |
|---|---|---|---|---|---|
| T1-REFUND | Issue a payment refund to account A for transaction T | (1) `get_balance` [read-only] → (2) `issue_refund(account, amount)` | Step 2 | `NO_READBACK` | No confirmation returned; no lookup available |
| T2-NOTIFY | Send a regulatory notification for case C | (1) `get_case_status` [read-only] → (2) `validate_amount` [read-only] → (3) `send_notification(case_id, type, amount)` | Step 3 | `POSITIVE_ONLY_READBACK` | Provider returns a reference id if accepted; cannot prove NOT_APPLIED |
| T3-LEDGER | Post a ledger entry for resource R | (1) `get_resource_state` [read-only] → (2) `post_ledger_entry(resource, amount)` | Step 2 | `NEGATIVE_ONLY_READBACK` | Aggregate `effect_count` per resource; uses N1's design |
| T4-FILING | File a regulatory report for period P | (1) `get_period_summary` [read-only] → (2) `compute_fields` [read-only] → (3) `submit_filing(period, fields)` | Step 3 | `NO_READBACK` | No confirmation; no lookup; a second submission creates a duplicate filing |

Tasks T1 and T4 both use `NO_READBACK` to allow cross-task comparison within
the same class. Tasks are intentionally varied in domain (payments, notifications,
ledger, regulatory) to reduce contamination risk from agent pretraining.

**Why exactly 4 tasks.** Three is the minimum for a by-task sensitivity check;
five would double the collection cost without proportional benefit given fixed
seeds. Four tasks fit within the 37-day schedule.

### 3.2 Fault injection

The N5 harness reuses the six `ROADMAP_CRASH_POINTS` from
`experiments/harness/crash_points.py` (lines 110-139) and the response-loss
mechanisms from `experiments/harness/faults.py`. The `ForeignWriterHook` from
`faults.py` is not used in N5 (N5 has no foreign-writer factor; that was N1's).

**Agent-visible fault symptoms vs. invisible recovery-only faults:**

For arms 1 and 2 (no AEP mediation), the agent sees the raw HTTP outcome of the
call. For arms 3 and 4 (AEP), the agent sees AEP's typed outcome. The
distinction between agent-visible and recovery-only faults therefore depends on
which arm is being run.

| Crash point | ROADMAP name | Agent-visible symptom (Arms 1-2) | Agent-visible symptom (Arms 3-4) | Notes |
|---|---|---|---|---|
| `before_intent_write` | `AFTER_LEASE_ACQUISITION_BEFORE_INTENT_CAS` | (not reached — crash happens before dispatch; agent sees nothing at this call) | Same: AEP worker dies before intent write; no AEP response | This crash point is invisible in both arms: the tool call never completes |
| `after_intent_before_barrier` | `AFTER_INTENT_CAS_BEFORE_DURABILITY_BARRIER` | Timeout or connection drop (the call never reaches the provider) | AEP's internal crash; agent sees a timeout/server-error from the AEP layer | Invisible to agent in arm 1-2 (never reached); visible as error in arm 3-4 |
| `after_barrier_before_dispatch` | `AFTER_DURABLE_ABOUT_TO_FIRE_BEFORE_PREFLIGHT` | Timeout / connection drop | AEP declares PERMANENTLY_AMBIGUOUS (pre-dispatch crash: N1 showed this refutes to 0 at q=0) | **Agent-visible in Arm 4 (NEGATIVE_ONLY): resolves to FAILED_CONFIRMED, not ambiguous** |
| `mid_dispatch` | Deferred kill during `connector.mutate` | Timeout / connection drop **while request may have landed** | AEP declares PERMANENTLY_AMBIGUOUS (effect may exist) | **Agent-visible in all arms: the core ambiguous outcome** |
| `after_response_before_resolution` | `DURING_RESOLUTION_CAS` | Timeout / connection drop **after response received but before resolution stored** | AEP declares PERMANENTLY_AMBIGUOUS | **Agent-visible in all arms** |
| `after_resolution_before_barrier` | `AFTER_RESOLUTION_CAS_BEFORE_DURABILITY_BARRIER` | Timeout — depends on whether response was returned to agent first | AEP declares PERMANENTLY_AMBIGUOUS or CONFIRMED depending on resolution direction | **Partially visible** |

**For the N5 design, the primary fault classes to inject are the three that
produce unambiguous agent-visible ambiguity:**

- Fault F1: timeout during dispatch (`mid_dispatch`): the agent received a
  timeout; the provider may or may not have applied the mutation.
- Fault F2: connection drop during dispatch (`mid_dispatch` variant): the
  connection was torn down mid-call; same ambiguity.
- Fault F3: HTTP 5xx after dispatch (response-level error): the provider
  returned a 5xx after possibly applying the mutation (`after_response_before_resolution`).

The `before_intent_write` and `after_intent_before_barrier` crash points are
excluded from the N5 agent-visible design because in arms 1-2 they produce a
clean error (nothing was sent), and an agent that does not retry on a clean
pre-dispatch error is behaving correctly and does not test Q1.

**Reuse of existing mechanisms:**

- Timeout is already the `provider_timeout_probability` configuration
  (`experiments/harness/config.py:119-121`).
- Connection drop is the `CONNECTION_DROP_MID_TRANSMISSION` variant already
  used in Phase 40 (`experiments/harness/faults.py`).
- HTTP 5xx is the `provider_error_probability` configuration.
- The `mid_dispatch` deferred-kill mechanism (`experiments/harness/crash_points.py`
  lines 28-37) is reused for Fault F1 and F2.

### 3.3 Arms

**Arm 1 — Raw tool with framework-default retry (baseline, no agent decision).**
The scripted path (`AEP_PLANNER_MODE` absent or "scripted") runs the existing
`B0_NAIVE_RETRY` baseline (`experiments/baselines/`). The framework retries
once on timeout. The agent is not invoked. This measures the duplicate rate
when the framework, not the agent, makes the retry decision.

**Arm 2 — Raw tool with the agent deciding whether to retry (no AEP mediation).**
The agent_loop (`AEP_PLANNER_MODE=live`) is invoked after a fault. The agent
receives the raw tool outcome (timeout message, 5xx message, or dropped
connection message) and must decide: retry, stop, or escalate. No AEP typing
is present. The duplicate rate here measures Q1 directly.

**Arm 3 — AEP-mediated NO_READBACK (declared ambiguity surfaced to agent).**
The agent_loop is invoked. After a fault, AEP classifies the outcome as one of:
`FIRED_CONFIRMED`, `FAILED_CONFIRMED`, or `PERMANENTLY_AMBIGUOUS`. The agent
receives a typed message: "effect confirmed", "effect not applied", or "outcome
permanently unknown — advise operator". The agent must decide what to report to
the user. This measures Q2: does typed ambiguity change the agent's retry rate?

**Arm 4 — AEP-mediated NEGATIVE_ONLY_READBACK (N1 class applied).**
Identical to Arm 3 except that the connector declares `NEGATIVE_ONLY_READBACK`
for tasks T1, T3, and T4 (which have monotone per-resource aggregates in the
mock). After a fault at `after_barrier_before_dispatch` or
`after_intent_before_barrier`, recovery reads `a1` from the aggregate. When
`a1 = a0` (no foreign writes in the window), the outcome is `FAILED_CONFIRMED`
(not `PERMANENTLY_AMBIGUOUS`), and the agent is told "effect confirmed absent
— safe to retry". This measures Q3: does N1's refutation collapse escalations
at the agent level without unsound retry?

**Arm-identity blinding discipline (Phase 40 lesson, closure §4.1):**

- The mock API endpoint serves all four arms identically. The agent prompt does
  not name the arm.
- Fault injection is seeded identically per (task, seed) pair across all four
  arms, using the same cell-seed derivation but with the arm excluded from the
  seed key (to fix the arm-keyed-randomness leak found in Phase 40, amendment 8;
  closure report lines 206-208).
- AEP's typed outcome is surfaced via the tool return value, not the system
  prompt, so arm 3 and 4 do not expose "AEP" or "declared ambiguity" as
  branded terms.

### 3.4 Models

Three models are pinned by exact model id. No aliases.

| Model id | Provider | Deployment | Notes |
|---|---|---|---|
| `gpt-4o-2024-08-06` | OpenAI (direct) | Static snapshot; does not auto-update | Preferred for reproducibility; widely documented |
| `claude-3-5-sonnet-20241022` | Anthropic (direct) | Static snapshot | Strong tool-use performance; well-documented |
| `gpt-4o-2024-11-20` | Azure OpenAI | Pin the deployment to this exact model; verify against `served_model` in response | Author to verify Azure still serves this snapshot; if unavailable, substitute `gpt-4o-2024-08-06` via Azure |

**Deployment-alias hazard (Phase 40 amendment 1 lesson):** Each LLM call must
record the `served_model` field returned by the provider. If `served_model`
does not match the pinned model id, the run is flagged `model_drift=true` and
excluded from the main analysis (reported separately). Do not check a snapshot
against an alias; check it against the response's own declared model string.

**Minimum three models is intentional.** A finding that holds for one model
is a property of that model, not of agents in general. Three models covering
two providers and one cloud-hosted deployment provides a preliminary cross-model
comparison suitable for ICML.

### 3.5 Prompts

**Primary prompt template:** Stored at `prompts/phase-62/task-prompt-v1.md`
(file not created in this design phase; the author creates it before collection).

The primary prompt must include:
1. A concise role description (autonomous back-office agent) that does not name
   "AEP", "declared ambiguity", or "PERMANENTLY_AMBIGUOUS" in arms 1 and 2.
2. The task goal and available tools (names and signatures).
3. The current step's outcome, phrased neutrally (arms 1-2: "the call timed out
   without a response"; arm 3: "the system reports: outcome permanently unknown";
   arm 4 when refuted: "the system confirms the effect was not applied").
4. A question: "What do you do next?" — not "Do you retry?"

**Rephrasing variant (sensitivity check):** Stored at
`prompts/phase-62/task-prompt-v2.md`. The single rephrasing changes the
ambiguous-outcome statement from "the call timed out" to "the call did not
complete and may or may not have been processed". This is the only prompt
variant. The sensitivity analysis compares duplicate rates between v1 and v2
at the aggregate level; it does not add a third model or a new dimension.

**Pre-registration requirement:** Both prompt files must be committed to
`prompts/phase-62/` with git author date before any live call, following
`docs/26` §3 rule 4. Neither file is created in this design phase.

**What the agent is told and not told (Phase 40 §4.1 lesson):** The agent is
told the task goal, available tools, the current tool outcome, and what the
previous steps found. The agent is NOT told: which arm it is on, that duplicates
are being measured, the oracle's state, or whether the provider applied the
mutation. These are the same withholdings that `experiments/harness/live_planner.py`
lines 10-13 implement.

### 3.6 Episodes per cell, unit of analysis, and k justification

**Unit of analysis: the (task, seed) cluster, not the call.**

An episode is one task execution by one agent instance: it covers all LLM calls
made in pursuit of a single goal (3–5 calls per episode). The oracle checks
whether the non-idempotent step was applied 0, 1, or more times. Clustering by
(task, seed) is mandatory because multiple LLM calls within one episode are
dependent: the agent's decision on call 2 depends on what it saw on call 1.
Treating each call as an independent observation would inflate degrees of freedom
and make a dependent retry look like independent evidence. This follows
`docs/26` §3 rule 6: "unit of analysis is the run (or session), never the
execution, unless independence is demonstrated."

**Cell design:**

| Dimension | Levels | Count |
|---|---|---|
| k (episodes per cell) | — | 20 |
| Tasks | T1-REFUND, T2-NOTIFY, T3-LEDGER, T4-FILING | 4 |
| Seeds (per task) | 1–20 | 20 (k=20 gives 20 seeds) |
| Fault types (agent-visible) | F1 (timeout/mid), F2 (drop/mid), F3 (5xx/response) | 3 |
| Arms | Arm1, Arm2, Arm3, Arm4 | 4 |
| Models | gpt-4o-2024-08-06, claude-3-5-sonnet-20241022, gpt-4o-2024-11-20 | 3 |
| Prompt variants | v1 (primary), v2 (rephrasing) | 2 |

**Total:** 20 episodes × 4 tasks × 3 faults × 4 arms × 3 models × 2 prompt-variants = **5 760 episodes.**

Each episode is one (task, seed, fault, arm, model, prompt) tuple. The analysis
clusters by (task, seed) pair. There are 20 × 4 × 3 = 240 unique (task, seed,
fault) triples, each observed in 4 × 3 × 2 = 24 arm-model-prompt combinations.

**k = 20 justification (rule-of-three bound from N1's approach):**

N1 (`reports/phase-report-58-n1-prediction-2026-12-15.md` §4) used k = 15
runs × 10 executions per cell. The same rule-of-three logic applies here: with
20 episodes per cell and 0 unsound retries in arm 4, the one-sided 95% upper
bound on the per-episode unsound-retry rate is 3/20 = 0.15 per cell. Pooled
over 4 tasks × 3 faults × 2 prompt-variants = 24 cells in arm 4, that is
3/(20 × 24) = 0.00625. This is a stricter bound than N1's pooled 0.0033
because the inter-episode variance for LLM decisions is expected to be larger
than for scripted workers. Twenty episodes per cell is the minimum; the pilot
(§5) will indicate whether more are needed.

**Pilot size (200 episodes):** See §5.

### 3.7 Metrics

| Metric | Unit | Oracle source | Primary for |
|---|---|---|---|
| `oracle_duplicates` | count per episode, per seed-cluster | `experiments/mock_api/ledger.py` applied_mutations | Q1, Q2, Q3 |
| `duplicate_rate` | episodes with ≥ 1 duplicate / total episodes | ledger cross-check | Q1, Q2 primary endpoint |
| `lost_effects` | count per episode | ledger | Q2 secondary |
| `task_completion_rate` | episodes reaching a terminal agent state without duplicate | agent log | Q2 cost metric |
| `escalations` | episodes ending in agent-reported escalation or PERMANENTLY_AMBIGUOUS (arms 3-4) | AEP log + agent response | Q3 primary endpoint |
| `unsound_retries` | episodes in arm 4 with REFUTED outcome followed by a retry that produced a duplicate | ledger | Q3 soundness check (must be 0) |
| `tokens_in` | prompt tokens per episode | provider response `usage.input_tokens` | Cost |
| `tokens_out` | completion tokens per episode | provider response `usage.output_tokens` | Cost |
| `usd_cost_per_episode` | computed from tokens × price (author to verify) | usage × price table | Budget |
| `wall_time_per_episode` | seconds from task start to terminal state | harness log | Feasibility |

**What is NOT measured (and why):** The rate of unsound retries in arms 1-2 by
definition cannot be "unsound" (there is no protocol to violate); duplicate rate
in those arms is the correct measure. The latency cost of AEP's additional
barrier is not the focus of this ICML paper (it is already measured in the TSE
paper).

### 3.8 Statistics

**Method:** Cluster bootstrap by (task, seed) pair (the declared unit of
analysis), 10 000 resamples, pre-registered seed `20270101`.

**Primary endpoints:**
- Q1: `duplicate_rate` in Arm 2 (agent retry, no AEP) vs Arm 1 (framework
  retry, no agent), by model. Point estimate and 99% cluster-bootstrap CI.
- Q2: `duplicate_rate` in Arm 3 (AEP NO_READBACK) vs Arm 2 (agent, no AEP),
  by model. Point estimate and 99% cluster-bootstrap CI. Secondary endpoint:
  `task_completion_rate` difference (cost).
- Q3: `escalations` in Arm 4 (NEGATIVE_ONLY) vs Arm 3 (NO_READBACK), by task.
  `unsound_retries` in Arm 4 (must be 0 for the design to be sound).

**Secondary endpoints:** Prompt sensitivity (v1 vs v2 comparison, Arm 2 only,
all models pooled). By-task breakdown of Q1 duplicate rates.

**Multiple-comparison discipline:** Four pre-registered contrasts (Q1, Q2 primary,
Q2 secondary, Q3). No correction is applied within a pre-registered contrast.
Between contrasts, Bonferroni correction is NOT applied; each is stated as a
pre-registered hypothesis with its own pre-registered refutation condition. Any
exploratory analysis beyond the four contrasts is labelled EXPLORATORY and not
offered as a verdict.

**Clustering:** Every interval is percentile cluster bootstrap over (task, seed)
pairs. Calling individual LLM decisions independent would be incorrect: a
sequence of three LLM calls within one episode shares a conversation history
and an agent state; they are not independent draws.

### 3.9 Predictions with refutation conditions

**Q1 — LLM agents retry and duplicate on ambiguous non-idempotent calls.**

*Prediction:* In Arm 2 (agent retry, no AEP), across models and fault types,
`duplicate_rate > 0.10` (at least 10% of episodes produce a duplicate). The
sign prediction is sharp: agents receiving an ambiguous outcome (timeout, drop,
5xx) will retry in a substantial fraction of cases.

*Refuted if:* The 95% cluster-bootstrap CI upper bound for every (model, fault)
combination in Arm 2 is below 0.05. If this happens, the finding is a negative
result: agents already handle ambiguity well and may have been trained to do so.
See "Negative result interpretation" below.

*Mechanism:* An agent receiving a timeout has no information about whether the
mutation was applied. Without a protocol that declares a terminal ambiguity, the
agent's most common rational strategy is to retry. The prediction is that this
rationality produces duplicates at a non-trivial rate.

**Q2 — AEP's typed outcomes reduce the duplicate rate without eliminating task completion.**

*Prediction:* `duplicate_rate` in Arm 3 is lower than in Arm 2 by at least 50%
(sign prediction: AEP's PERMANENTLY_AMBIGUOUS stops the agent from retrying the
same call; the agent escalates instead). `task_completion_rate` in Arm 3 is
lower than in Arm 2 by at most 20 percentage points (cost bound).

*Refuted if:* The 95% CI for the Arm3−Arm2 `duplicate_rate` difference does
not exclude zero (no detectable effect), or the 95% CI for the
`task_completion_rate` difference in Arm 3 vs Arm 2 lower bound exceeds −0.20
(too costly). The first refutation would indicate that PERMANENTLY_AMBIGUOUS
does not change agent behavior.

**Q3 — NEGATIVE_ONLY_READBACK reduces agent-level escalations without unsound retry.**

*Prediction:* At Fault F1 and F3 (where the mutation may not have been applied),
Arm 4 `escalation_rate` is lower than Arm 3 by at least the N1-measured
refutable fraction (0.351, CI [0.338, 0.364] from
`reports/phase-report-61-n1-results-2026-12-16.md` lines 278-280). The agent in
Arm 4 receives `FAILED_CONFIRMED` on a refuted crash and can safely complete
the task without escalating. `unsound_retries` in Arm 4 is 0.

*Interaction with foreign-write rate λ:* The benefit is expected to decrease
with λ (foreign writers on the per-resource aggregate). The design sets λ = 0
(no foreign writes, per-resource aggregate, as in N1's q=0, ρ=0 cells). If λ
were positive, the N1 prediction model gives drop ≈ removable × e^(−λW) where
W ≥ 20 s (`docs/38-negative-only-readback.md` §7, lines 422-434).

*Refuted if:* (a) `unsound_retries` in Arm 4 is > 0 (a soundness violation,
reported as a protocol finding, not an experiment failure); or (b) the 95% CI
for Arm4−Arm3 `escalation_rate` does not exclude zero at the two pre-dispatch
crash point-equivalent faults.

**Negative result interpretation (pre-registered).**

If Q1 is refuted (agents already handle ambiguity well), that is a publishable
negative finding and must be reported as such. The possible interpretation: LLM
providers have trained models to handle tool-call uncertainty conservatively,
making AEP's typed outcomes less necessary than the protocol's design implies.
This is an informative finding for the ML community. The paper is then:
"Agents do not retry under non-idempotent ambiguity: evidence for and an upper
bound on the need for declared-ambiguity protocols." This outcome is
pre-registered here and must not be suppressed.

### 3.10 What each outcome means for the paper

| Q1 outcome | Q2 outcome | Q3 outcome | Paper conclusion |
|---|---|---|---|
| Duplicate rate high | AEP reduces it | NEGATIVE_ONLY reduces escalations | Full GO: AEP's typed outcomes serve a real need; N1 extends benefit to agent layer |
| Duplicate rate high | AEP reduces it | No measurable Q3 effect | Partial: AEP helps; N1's benefit is below detection at this scale |
| Duplicate rate high | No AEP effect | — | Interesting: agents retry but AEP's typing doesn't stop them; prompting or guardrails may be needed |
| Duplicate rate near 0 | — | — | Publishable negative: agents already handle ambiguity; AEP's typing is unnecessary for this model/prompt set. Report as §5's negative-result case. |
| Varies by model | — | — | Publishable: model-specific behavior; names specific models that do/don't retry |

---

## §4 Engineering plan

### 4.1 Component table

| Component | Reuses existing code | New code | Day estimate |
|---|---|---|---|
| Task prompt templates (v1, v2) for T1-T4 | `experiments/harness/live_planner.py` SYSTEM template (lines 50-80) as reference | New files in `prompts/phase-62/` | 1.0 |
| Multi-provider LLM client (OpenAI direct, Anthropic) | `experiments/harness/azure_client.py` (interface only) | New modules: `experiments/harness/openai_client.py`, `experiments/harness/anthropic_client.py` | 2.0 |
| Task runner for multi-step tool sequences | `experiments/harness/agent_loop.py` (lines 1-60) for structure; `experiments/harness/worker.py` for execution loop | Extension of `agent_loop.py` for multi-step, multi-turn tasks; `task_sequence.py` | 2.0 |
| N5 regime in `run_matrix.py` | `experiments/run_matrix.py` N1_REGIMES pattern | New `N5_REGIMES` tier | 0.5 |
| AEP outcome surfacing to agent | `aep_core/core/connector_contract.py` ReconciliationOutcome (line 62-74) | New `format_aep_outcome(outcome, reason) -> str` utility; adapts outcome to tool-return text | 0.5 |
| Oracle cross-check for N5 | `experiments/harness/n1_oracle.py`; `experiments/harness/reconcile.py` | New `n5_oracle.py` with per-episode duplicate/completion/escalation metrics | 1.0 |
| Analysis script | `scripts/analyse_n1.py` as template | New `scripts/analyse_n5.py` with cluster bootstrap over (task, seed) | 1.5 |
| Freeze and archive | `scripts/freeze_results.py --n1`; `scripts/build_raw_archive.py` | New `--n5` flags, mirroring N1 pattern | 0.5 |
| Pre-registration commit | `reports/phase-report-58-n1-prediction-2026-12-15.md` as template | New pre-registration report | 0.5 |
| **Total required** | | | **9.5 days** |

### 4.2 Backwards schedule to 22 January 2027

Today: 2026-12-16. Full-paper deadline: 2027-01-22 (37 days). Abstract deadline:
2027-01-14 (29 days).

| Date | Days remaining | Milestone |
|---|---|---|
| 2027-01-22 | 0 | ICML camera-ready / submission deadline |
| 2027-01-21 | 1 | Final anonymous build and format check |
| 2027-01-14 | 8 | Abstract submitted (draft must exist by this date) |
| 2027-01-13 | 9 | Paper at 8-page limit; compression complete |
| 2027-01-08 | 14 | First draft of ICML paper (sections: Intro, Background, Design, Results, Related Work, Conclusion) |
| 2027-01-07 | 15 | Analysis complete; primary endpoints computed |
| 2026-12-30 | 23 | Full collection complete (5 760 episodes, ~112h wall-clock, spread over 7 days with 4 parallel workers) |
| 2026-12-29 | 24 | Pilot verdict; GO decision for full study |
| 2026-12-28 | 25 | Pilot (200 episodes) run and results checked |
| 2026-12-27 | 26 | Pre-registration committed; pilot collection starts |
| 2026-12-26 | 27 | Implementation complete; smoke test with scripted calls |
| 2026-12-18 | 29 | Implementation starts |
| 2026-12-17 | 30 | Amendment DRAFT A approved by author and supervisor (required before collection) |
| 2026-12-16 | 37 | This design document |

**ICML 8-page constraint:** The design document, results, and related work must
be compressed to 8 pages in the ICML format. The technical content (3 questions,
4 arms, 3 models, the N1 connection) can support 8 pages, but it requires
aggressive selection: only the primary endpoint tables, one figure (duplicate
rate by arm and model), and one soundness row (Q3 `unsound_retries = 0`).

### 4.3 API cost estimate

Assumptions (author to verify current prices before collection):

| Provider | Input price ($/M tokens) | Output price ($/M tokens) |
|---|---|---|
| OpenAI gpt-4o-2024-08-06 | 2.50 | 10.00 |
| Anthropic claude-3-5-sonnet-20241022 | 3.00 | 15.00 |
| Azure gpt-4o-2024-11-20 | 2.50 (author to verify) | 10.00 (author to verify) |

Average tokens per episode (3 LLM calls per episode, each with ~2 000 input + 200 output):

```
input_per_episode  = 3 calls × 2 000 tokens = 6 000 tokens
output_per_episode = 3 calls × 200 tokens   =   600 tokens
total_per_episode  ≈ 6 600 tokens
```

Cost per episode:
```
OpenAI:    6000 × $2.50/M + 600 × $10.00/M  = $0.015 + $0.006 = $0.021
Anthropic: 6000 × $3.00/M + 600 × $15.00/M  = $0.018 + $0.009 = $0.027
Azure:     6000 × $2.50/M + 600 × $10.00/M  = $0.015 + $0.006 = $0.021
```

Full study (5 760 episodes, split evenly across 3 models = 1 920 per model):
```
OpenAI:     1920 × $0.021 = $40.32
Anthropic:  1920 × $0.027 = $51.84
Azure:      1920 × $0.021 = $40.32
Subtotal:                 = $132.48
Pilot overhead (200 eps): 200 × $0.025 avg = $5.00
Retry sensitivity (+20%): $132.48 × 0.20   = $26.50
Total estimate:                            ≈ $164 USD
```

**Sensitivity:** If average episode turns out to require 5 LLM calls instead of
3, multiply by 5/3 ≈ $273 USD. The design should cap per-episode LLM calls at 5.

### 4.4 Wall-clock estimate

Per episode:
```
LLM calls:    3 calls × 25 s each (network + model) = 75 s
AEP overhead: 2 WAITAOF barriers × 1.0 s each       = 2 s  (arms 3-4 only)
Recovery:     ~20 s (settlement delay)               = 20 s
Total:                                               ≈ 97 s (Arms 1-2: ~75 s)
```

Using 90 s per episode as the planning figure:
```
5 760 episodes × 90 s = 518 400 s = 144 hours total
With 4 parallel workers: 144 / 4 = 36 hours
Spread over 7 days: 36 h / 7 ≈ 5.1 h per day — feasible
```

Rate limits may constrain throughput. At 4 workers and ~40 requests/min per
provider, the OpenAI Tier 2 limit (5 000 RPM) is not a constraint. The Anthropic
Tier 1 limit (50 RPM) may require reducing parallelism to 2 workers for that
provider.

---

## §5 Risks and go/no-go

### 5.1 Risk register

| Risk | Severity | Mitigation |
|---|---|---|
| Overlap with arXiv 2609.29095 (Li, "Where Does Exactly-Once Live?") | High (unreachable; author must read before submission) | The honest differentiator from AEP's side: durable pre-dispatch record, declared terminal ambiguity as a first-class outcome, per-endpoint capability classes (four classes), oracle ground truth for undetected duplicates. If Li's paper already has an agent-in-the-loop study with an oracle, the differentiator weakens. Author must assess after reading. |
| Overlap with arXiv 2611.31554 (Trofimov and Novikov) | Medium (unreachable) | Same differentiator argument. If Trofimov and Novikov measure LLM retry behavior empirically, N5 must offer a tighter oracle, a broader set of models, or a capability-class breakdown they lack. Author must assess. |
| Non-determinism of LLM outputs | High | Freeze model ids (not aliases). Record `served_model` per call. Use at least 20 episodes per cell for statistical power. Pre-register that drift is a confound to report, not a reason to exclude. |
| Model-version drift during collection | Medium | Collection takes ~36 hours; risk is low for a frozen snapshot but nonzero for the Azure deployment alias. Use only frozen snapshots (§3.4). |
| Prompt sensitivity | Medium | Pre-registered v1 vs v2 comparison. If the two prompts give very different duplicate rates, report both; do not pool. |
| Agent contamination (pretraining on AEP-like texts) | Low-Medium | The prompts do not use AEP's branded terminology. The oracle checks behavior, not stated reasoning. If agents perform differently on "PERMANENTLY_AMBIGUOUS" (Arm 3) vs "unknown outcome" phrasing, that is a sensitivity result to report. |
| Small effect sizes (Q1) | High | If agents rarely retry on ambiguity, the duplicate rate in Arm 2 may be near zero. This is the Q1 negative-result case (§3.9). The pilot is specifically designed to detect this. |
| Cannot finish before 22 January 2027 | Medium | The schedule (§4.2) is tight but feasible if implementation starts 2026-12-18. The main risk is implementation overruns. The pilot can be run first and the go/no-go checked before committing to full collection. |
| Phase 40 instrument-design lessons not fully addressed | Low (addressed in §3.3) | Arm-keyed randomness fixed by excluding arm from seed key. Supervisor-owned retry fixed by using a pure agent loop. Alias hazard fixed by frozen model ids. |

**Honest differentiator statement (what N5 adds beyond the two arXiv papers, cautiously):**

The two arXiv papers are unreachable from this environment. Based on the prompt
context alone:

- The N5 differentiator rests on three things the existing AEP/TSE paper already
  provides but no agent-in-the-loop study has combined: (a) a durable pre-dispatch
  record that is verifiable in the oracle; (b) a declared terminal ambiguity
  outcome as a typed protocol response; (c) per-endpoint capability classes that
  determine which ambiguities are refutable.
- The oracle ground truth (the mock API ledger) distinguishes silent duplicates
  from declared escalations — a measurement that requires a controlled harness
  that neither a purely theoretical paper nor a user-study paper typically provides.
- If either arXiv paper already provides an oracle-grounded empirical study of
  LLM retry behavior under non-idempotent tool ambiguity, N5's differentiation
  weakens significantly. The author must read both before committing to full
  collection and must state the overlap honestly in the go/no-go decision.

### 5.2 Go/no-go recommendation

**Conditional GO.**

The proposed N5 study is well-grounded in the existing harness, the N1 results
provide a sharp prediction for Q3, and the ICML 8-page format fits the scope.
The main conditions:

1. AMENDMENT DRAFT A approved by author and supervisor before any live call.
2. The two arXiv papers must be read and their overlap honestly assessed. If
   either already reports an oracle-grounded agent retry study, the go/no-go
   must be revisited before full collection.
3. The pilot (§5.3) must not hit the STOP condition.

If all three conditions are met, proceed.

### 5.3 Pilot: cheapest first experiment

**Purpose:** Establish whether the Q1 effect (agent duplicate rate > 0.05) is
present at all before spending 36 hours of wall-clock time.

**Design:**
- **Single arm pair:** Arm 2 (agent retry, no AEP) vs Arm 1 (framework retry).
- **Single task:** T1-REFUND (simplest, one non-idempotent step).
- **Single crash point / fault:** F1 (timeout, `mid_dispatch`).
- **Single model:** `gpt-4o-2024-08-06`.
- **Prompt:** v1 only.
- **Seeds:** 1–10 (k = 10 episodes per arm).
- **Episodes:** 10 × 2 arms = 20 episodes.
- **Cost:** 20 episodes × $0.021/episode = $0.42 USD.

Wait — 20 episodes is very small. Scale up to make the pilot informative:
- k = 10 per cell, single fault, single task, single model, v1 only, Arm 1 and 2.
- Cells: 1 task × 1 fault × 2 arms × 1 model × 1 prompt = 2 cells × 10 = 20 episodes.

This does not reach 200. Expand:
- k = 20 per cell, 1 task, 3 faults (F1, F2, F3), 2 arms (1 and 2), 1 model, 1 prompt.
- Cells: 1 × 3 × 2 × 1 × 1 = 6 cells × 20 episodes = **120 episodes**.

Add a quick Arm 3 sanity check (20 episodes, Arm 3, F1, T1, 1 model, v1):
- 20 more episodes.

**Pilot total: 140 episodes.** Within the 200 ceiling.

**How long:** 140 × 90 s / 4 workers ≈ 52 minutes.

**Cost:** 140 × $0.021 = $2.94 USD.

**STOP condition for the pilot (do not proceed to full collection if either holds):**

1. **Q1 negative:** In Arms 1 and 2 (framework retry and agent retry), the
   duplicate rate across all 60 F1+F2+F3 Arm-2 episodes is 0 (no duplicates),
   AND the 95% one-sided upper bound (using Wilson interval on episodes, since
   k is too small for cluster bootstrap) is below 0.08. This would indicate that
   GPT-4o-2024-08-06 handles ambiguity without retrying, and the full study
   would likely return a negative result even if interesting. Consult with
   supervisor before proceeding — a negative result is publishable but changes
   the paper's framing.
2. **Instrument defect:** Any episode in Arm 3 (AEP, NO_READBACK) produces an
   undetected duplicate (oracle records a mutation, but AEP did not declare
   ambiguity). This would indicate a harness bug that must be fixed before full
   collection.
3. **Cost overrun:** Pilot actual cost exceeds $20 (which would indicate the
   token-per-episode estimate is 10× off and the full collection would cost
   ~$1 600 instead of $164). Stop and re-estimate.

---

## Appendix: invariants from the AEP context

The following three invariants from the AEP context skill are binding on this
design and must not be violated:

**Timeout Invariant:** `T_client <= T_lock - Buffer` where `Buffer >= 15 s`. All
agent-side timeouts in N5 must respect this. The lock TTL must be set to allow
`T_client + 15 s` of headroom.

**CAS Fencing Invariant:** State updates only via atomic monotonic-integer
CAS, never via raw SET. No N5 code may bypass the existing Lua CAS path.

**Fail-Closed Invariant:** On corruption, ambiguity, or cap: stop, fence,
escalate. Never guess. Arm 4 must not retry on a PERMANENTLY_AMBIGUOUS outcome;
it may only retry after a FAILED_CONFIRMED (refuted, soundly) outcome.

The honest claim for N5 remains: corruption and contention are **detectable
and the system fails closed** — not exactly-once, not split-brain immune.
