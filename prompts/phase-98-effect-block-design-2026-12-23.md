This is a task in the paper repository (branch phase-98-effect-block-design). Ignore any AEP-build-orchestrator or "Phase 1 HLD" framing; it does not apply here.

First save this prompt verbatim to prompts/phase-<N>-effect-block-design-2026-12-23.md (N = next unused phase number).

Design a candidate new contribution for the ICML 2027 paper (abstract 14 January, full paper 22 January). Idea: when a write's outcome is unknown, AEP does not only report ambiguity to an LLM agent; it blocks further writes with the same "effect scope", including new executions and other tools. Because a gate that sees only call arguments cannot tell a retry from a legitimate repeat, there should be a trade-off between duplicates and false blocks, and agents may evade by changing arguments or tools.

1. Novelty first. Read in full arXiv 2612.22975, 2611.37500, 2609.29095, 2612.02524, 2611.23353, 2610.15884, the ClawSentry work cited in 2611.37500, and anything closer you find. For each, say what it already covers, with quoted support. Give a plain GO, GO WITH A NARROWER CLAIM, or NO-GO, and if not GO, propose the best alternative.
2. If GO: state the proposition precisely with assumptions and proof, and say honestly whether a reviewer would call it trivial.
3. Design the experiment: scope functions compared, agent tasks including legitimate identical repeats and a second tool that reaches the same effect, metrics, models (OpenAI models and a small local Ollama model; check current names and prices), sample size with justification, cost estimate under USD 20, and a day-by-day timeline ending with data by 5 January. Say what result would make the contribution fail.
4. Draft the registration as a file, marked DRAFT, for me to review.

No implementation, no API calls, no spend, no paper changes. Write reports/phase-report-<N>-effect-block-design-2026-12-23.md.

Standing rules: never hand-edit paper/generated/*.tex; existing files under experiments/results/** and reports/raw/** are frozen; do not touch reports/phase-report-63-n5-pilot-prediction-2026-12-16.md; never print or write API keys. Do NOT run git add, git commit, git push, git stash, git reset, git checkout or git switch (read-only git commands allowed). Leave every change uncommitted; the author commits. Do not mention or add any AI-use statement anywhere.
