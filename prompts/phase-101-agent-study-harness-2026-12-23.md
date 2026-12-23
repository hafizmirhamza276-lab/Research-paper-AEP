This is a task in the paper repository (branch phase-101-agent-study-harness). Ignore any AEP-build-orchestrator or "Phase 1 HLD" framing; it does not apply here.

Save this prompt verbatim to prompts/phase-101-agent-study-harness-2026-12-23.md.

TASK: make the effect-block agent study ready to run. NO real model API calls and no spend in this phase.
Read first: reports/phase-report-98-effect-block-design-2026-12-23.md, reports/phase-98-effect-block-registration-DRAFT-2026-12-23.md, prompts/phase-98-effect-block-design-2026-12-23.md.

1. One change to the design: there is one author and no independent ticket checkers. Generate tickets from fixed templates so that the correct answer (retry of the same request, or a separate new request) is true by construction, check it in code, and put all tickets in the supplement. State that there was no independent human validation. Do not use a model as a checker. Guard against a task so easy that every arm is at ceiling or floor: the surface wording must not give the answer away, while the facts in the ticket must still determine it. Show 6 example tickets in the report.
2. Implement the harness, the arms, the scoring against the mock provider's ledger, the analysis, and tests. Use a fake scripted model for all tests and a full dry run.
3. The API key is read only from the environment variable OPENAI_API_KEY. Never print, log, store or commit it. Add a hard spend cap that stops the run, and resume without repeating finished episodes.
4. Verify the model names and current prices from the official OpenAI pages, and give the expected and worst-case cost.
5. Finalize the registration (question, arms, metrics, predictions, analysis, what the paper will say for every outcome, including a null or negative one). It must be committed before any real model call, including the pilot.
6. Repeat the novelty search. If the narrowed claim is already published, say so plainly and stop.
7. Say which text would be cut to fit the result within 8 pages, but do not edit the paper.
8. Write reports/phase-report-101-agent-study-harness-2026-12-23.md: what was built, test results, cost, novelty result, the exact commands the author runs for the pilot and the main run, and the two strongest reviewer objections to this study.

RULES: Do NOT run git add, git commit, git push, git stash, git reset, git checkout or git switch (read-only git commands allowed). Leave every change uncommitted; the author commits. Do not touch reports/phase-report-63-n5-pilot-prediction-2026-12-16.md. Do not modify existing files under experiments/results/ or reports/raw/. Never use --update-blobs. Do not mention or add any AI-use statement anywhere.
