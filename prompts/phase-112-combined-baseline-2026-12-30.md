This is a task in the paper repository (branch phase-112-combined-baseline). Ignore any AEP-build-orchestrator or "Phase 1 HLD" framing; it does not apply here.

Phase 112: design, implement and pre-register the combined baseline B4c+B4r. Do NOT collect any registered data in this phase.

Rules: do NOT run git add, commit, push, stash, reset, checkout or switch. Save this prompt verbatim to prompts/phase-112-combined-baseline-2026-12-30.md. No sudo, no paid API, no credentials. Do not modify existing files under experiments/results/** or reports/raw/**, and never use --update-blobs.

1. Read the current definitions and code of B4c, B4r and AEP, and reports/phase-report-107*. Define the combined baseline as the strongest reasonable version of the two together, not a weakened one. List every design choice where it could favour either side.
2. Implement it with tests, without changing the behaviour of existing systems.
3. Design the comparison against AEP, B4c and B4r, including read-back answers that are delayed or stale, not only prompt and correct ones. Fix the cells, seed, number of executions, outcome measures (duplicates, silent failures, declared ambiguity, completion) and the analysis before any run.
4. Write the pre-registration with predictions and the readings that would count against AEP. State where the result follows from the design and is therefore not informative.
5. Smoke-check the machinery only, clearly labelled, with a different seed; report no comparison from it.
6. Write reports/phase-report-112-combined-baseline-2026-12-30.md with the exact commands the author runs after committing, the expected run time, and what must be committed before collection so that scripts/check_prereg_order.py accepts the order.
