# Phase 62 report: N5.1, design an agent-in-the-loop evaluation of declared ambiguity

Date: 2026-12-16. Prompt: `prompts/phase-62-n5-design-2026-12-16.md`. Branch
`phase-62-n5-design`. HEAD `41d219191ea51de6971fd6a50ae472deb6815e41`.
No live call was made. No existing file was modified. No container was started.

---

## Asked

Design an agent-in-the-loop evaluation (N5) of AEP's declared-ambiguity
contract, targeting ICML. Three research questions: Q1, whether LLM agents
retry and cause duplicates on ambiguous non-idempotent tool outcomes; Q2,
whether AEP's typed outcomes change that rate and at what task-completion cost;
Q3, whether the NEGATIVE_ONLY_READBACK class (N1 result) reduces escalations
at the agent level without unsound retry. Produce a Phase 40 inventory and
R1–R4 / L1 contradiction analysis, a credentials inventory, a fully
pre-registrable experimental design, an engineering plan with backwards
schedule to 22 January 2027, and a risk and go/no-go assessment with a pilot
specification of at most 200 episodes.

---

## Done

Two new files created:

1. `docs/39-agent-in-the-loop-design.md` — the design of record. Contains §1
   Phase 40 inventory and R1–R4 / L1 contradiction table (all five rules NOT
   CONTRADICTED with one boundary condition; Amendment DRAFT A drafted but not
   applied); §2 credentials and access inventory (variable names only); §3 full
   experimental design (4 tasks, 3 fault types, 4 arms, 3 models, 2 prompt
   variants, 5 760 total episodes, cluster bootstrap by (task, seed), predictions
   with refutation conditions for Q1-Q3 including the pre-registered negative
   result); §4 engineering plan (component table with file:line citations, 37-day
   backwards schedule, USD 164 cost estimate with arithmetic, 36h wall-clock
   estimate); §5 risks and go/no-go (Conditional GO, 140-episode pilot at ≈$3
   with three STOP conditions).

2. `reports/phase-report-62-n5-design-2026-12-16.md` — this file.

---

## Not done and why

**arXiv papers not read.** arXiv 2609.29095 (Li, "Where Does Exactly-Once
Live?") and arXiv 2611.31554 (Trofimov and Novikov) are unreachable from the
design subagent's environment, which has no HTTP fetch capability. §5.1 of the
design document states this explicitly and describes the differentiator argument
based on what the prompts provide. The author must read both papers before the
go/no-go decision and before writing the ICML related-work section. If either
paper already reports an oracle-grounded empirical study of LLM retry behavior,
the go/no-go must be revisited.

**Prompt files not created.** `prompts/phase-62/task-prompt-v1.md` and
`prompts/phase-62/task-prompt-v2.md` are named in the design but not written
in this phase. Creating them is a collection-phase task. The standing rule
(docs/26 §3 rule 4) requires them to be committed before any live call.

**Amendment DRAFT A not applied.** It is drafted in `docs/39` §1.4 and must be
approved by the author and supervisor before any live API call or N5 collection
begins. This design phase does not apply amendments.

---

## Findings outside scope

1. **R1–R4 contain implicit scope: "the manuscript" is never explicitly defined
   as "the TSE paper under `paper/`".** The rules were written when only one
   paper existed. If N5 results are ever cited in the TSE paper, R1 would be
   violated. The amendment DRAFT A addresses this boundary, but the core ambiguity
   in the original rule text is a finding worth recording for a future phase that
   reviews the standing rules.

2. **Phase 40's `gpt-5.6-luna` alias is unidentifiable.** The closure report
   confirms the deployment reported an alias and the actual model checkpoint
   cannot be re-identified (`azure_client.py:142`, closure report §4.4). Any
   future comparison between Phase 40 behavior and N5 behavior is therefore not
   apple-to-apple. The N5 design avoids aliases; this finding does not need to
   be fixed but should be stated in the ICML paper's limitations.

3. **The existing `experiments/harness/azure_client.py` has no equivalent for
   OpenAI-direct or Anthropic clients.** N5 requires two new client modules. The
   structural gate in `tests/test_azure_client.py` will need to be extended to
   cover the new clients or the gate's scope will silently narrow. This is an
   implementation-phase finding, not a design defect.

4. **The N5 schedule (§4.2) has no slack for unexpected implementation overruns.**
   The 9.5-day implementation estimate must start 2026-12-18 to meet the
   2026-12-26 implementation-complete milestone. Any slip beyond 2026-12-24
   requires either dropping one model from the full study or compressing the
   analysis window. The author should assess this before starting implementation.

5. **The 2026-01-14 ICML abstract deadline (29 days from today) is very close
   to the analysis-complete milestone (2027-01-07 in the schedule).** The abstract
   can be drafted before all analysis is complete — it may need to describe the
   design and report only the pilot results at time of abstract submission, with
   the full results following in the camera-ready. The author should check whether
   ICML permits this.

---

## Environment

- Platform: WSL Ubuntu 26.04.1 LTS, kernel 6.18.58.1-microsoft-standard-WSL2.
- Branch: `phase-62-n5-design`.
- HEAD commit: `41d219191ea51de6971fd6a50ae472deb6815e41` (read from
  `.git/refs/heads/phase-62-n5-design`).
- No container started. No git command run. No API call made.
- Working directory: `/home/demo_account/aep`.
