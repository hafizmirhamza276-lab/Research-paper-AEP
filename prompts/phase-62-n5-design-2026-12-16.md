STANDING RULES (docs/26-journal-readiness-direction.md section 3; they apply to everything below)
- Do NOT run git add, git commit, git push, git stash, git reset, git checkout or git switch. Leave every change uncommitted; the author commits.
- Do not modify any existing file and do not touch experiments/results/**. This phase creates NEW files only, under docs/, reports/ and prompts/. Reading files and fetching public web pages is allowed. Do not start any container.
- No LLM API calls and no API spend in this phase. Never print, log or write an API key or token; for credentials, report only variable NAMES that exist in config or env templates.
- One bounded task per prompt. A defect or opportunity outside scope goes under "Findings outside scope".
- If the design contradicts PAPER_ROADMAP.md or the Phase 40 closure, STOP and report exactly which rule it contradicts; do not paper over it.
- Environment: WSL Ubuntu, ~/aep, branch phase-62-n5-design.

# Phase <N> - N5.1: design an agent-in-the-loop evaluation of declared ambiguity (design only)

## Read first
- PAPER_ROADMAP.md (L1-L4 and every statement about Phase 40 or LLMs), reports/phase-report-40-closure-2026-09-22.md and every Phase 40 prompt and report (grep prompts/ and reports/ for "phase-40", "R1", "R4", "planner", "luna"), docs/26-journal-readiness-direction.md sections 3 and 6
- docs/38-negative-only-readback.md, reports/phase-report-58-n1-prediction-2026-12-15.md and reports/phase-report-61-n1-results-2026-12-16.md (the new capability class, its pre-registered experiment and its results)
- paper/sections/06-evaluation.tex, 07-related.tex, 08-threats.tex
- experiments/harness/ (runner, oracle, faults, crash_points, reconcile, n1_oracle), experiments/mock_api/ (ledger, service, config), and wherever the Phase 40 planner/agent code lives
- Public sources, paraphrase only, nothing over 15 words quoted: arXiv 2609.29095 (Li, "Where Does Exactly-Once Live?") and arXiv 2611.31554 (Trofimov and Novikov); read abstract, introduction and related work of each

## Context
The target venue (ICML) asks for a machine-learning question. The question proposed here:
- Q1: when an LLM agent receives an ambiguous outcome from a non-idempotent tool call (timeout or connection loss after a possible dispatch), how often does it retry and cause a duplicate effect, across models and prompts?
- Q2: does exposing AEP's typed outcomes (declared ambiguity, refuted, applied) change that rate, and what does it cost in task completion?
- Q3: does the NEGATIVE_ONLY class from N1 reduce escalations at the agent level without any unsound retry?
The oracle ledger gives ground truth for every outcome. The differentiator from the two public papers must be stated precisely and honestly (durable pre-dispatch record, declared terminal ambiguity, per-endpoint capability classes, oracle ground truth), including where they already did something similar.

## Bounds
- In scope (new files only): docs/<next free number>-agent-in-the-loop-design.md, reports/phase-report-<N>-n5-design-2026-12-16.md, and the saved prompt.
- Out of scope: all code, all existing files, all results.

## Steps
1. Find the next unused phase number <N>. Save this prompt verbatim to prompts/phase-<N>-n5-design-2026-12-16.md. Do not commit it.
2. Phase 40 inventory: what was built, what was run, why it was closed, and the exact text of rules R1-R4 and roadmap L1. State for each rule whether the proposed study contradicts it, and draft (do not apply) the minimal amendment text the author and supervisor would have to approve. If a contradiction cannot be resolved by an amendment, STOP and say so.
3. Credentials and access inventory: which model providers the repository's configuration expects (variable names only), which models Phase 40 used, and what the author must supply. Do not call anything.
4. Design: tasks (a small fixed set of multi-step tool tasks, each with one non-idempotent mutation, using the existing endpoint classes), fault injection (reuse crash points and response-loss mechanisms; say which are reachable by an agent-visible symptom such as a timeout), arms (raw tool with framework-default retry; raw tool with the agent deciding; AEP-mediated NO_READBACK; AEP-mediated NEGATIVE_ONLY), models (at least three, pinned by exact model id and date), prompts (fixed, pre-registered, with a sensitivity check on one rephrasing), episodes per cell and the unit of analysis (cluster by task and seed, not by call), metrics (oracle duplicates, lost effects, completion rate, escalations, tokens and cost), statistics (cluster bootstrap), predictions with refutation conditions for each of Q1-Q3, and a plain statement of what each outcome would mean for the paper, including the case where agents already handle ambiguity well (that is a publishable negative result and must be pre-registered as such).
5. Engineering plan: which parts reuse existing code (file and line), which are new, a day estimate per component, and a backwards schedule to a full-paper deadline of 22 January 2027 (abstract 14 January) that leaves time for compression to 8 pages. State the total API cost estimate in USD with the arithmetic, and the wall-clock time.
6. Risks, stated plainly: overlap with the two public papers, non-determinism and model-version drift of hosted models, prompt sensitivity, contamination, small effect sizes, and the possibility that this study cannot be finished before the deadline. Give a go / no-go recommendation with the cheapest first experiment that would show whether the effect exists at all (a pilot of at most 200 episodes), and what result of that pilot would mean stop.

## Acceptance criteria
- The design document answers every item in steps 2 to 6, with file:line citations for every claim about existing code.
- The amendment text is drafted but not applied; the contradiction table for R1-R4 and L1 is complete.
- git status --short shows only new files under docs/, reports/ and prompts/; no existing file changed.

## Report
reports/phase-report-<N>-n5-design-2026-12-16.md: Asked / Done / Not done and why / Findings outside scope / Environment. In chat, at most 6 lines: the R1-R4 verdict, the recommended pilot and its cost, the total cost and days estimate, the go/no-go, and the exact list of files created.
