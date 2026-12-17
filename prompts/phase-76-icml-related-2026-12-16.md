STANDING RULES (docs/26-journal-readiness-direction.md section 3; they apply to everything below)
- Do NOT run git add, git commit, git push, git stash, git reset, git checkout or git switch. Leave every change uncommitted; the author commits.
- Do not modify anything under paper/, experiments/, aep_core/, formal/ or experiments/results/**. Do not touch the untracked file reports/phase-report-63-n5-pilot-prediction-2026-12-16.md.
- One bounded task per prompt. A defect outside scope goes under "Findings outside scope".
- A gate that cannot fail is decoration: show every new or changed check failing on a broken input.
- Every measured number stays a macro; never type one. Never invent a bibliographic field; an unknown field is left out and reported.
- Never print or write any API key or token.
- Environment: WSL Ubuntu, ~/aep, branch phase-76-icml-related (from phase-75-icml-impact).

# Phase <N> - ICML-9: related work for the ICML version

## Read first
- docs/41-icml-2027-paper-plan.md (related-work rows and the page budget), docs/42-icml-build.md
- paper-icml/sections/07-related.tex (the body version) and the appendix section that holds the full previous related-work text (find it from reports/phase-report-72-icml-compress-2026-12-16.md), paper-icml/refs.bib
- scripts/check_no_ai_language.py and docs/42 section 9 (how cited titles are exempted and what the gate does with the term "LLM")
- reports/phase-report-61-n1-results-2026-12-16.md and the contribution list in paper-icml/sections/01-introduction.tex (what AEP claims; do not claim more)

## Context
Three recent third-party papers must be cited and positioned. Claude Code could not open them earlier. The notes below are abstract-level summaries retrieved from the arXiv listing pages by the author's assistant; the author has NOT yet read the full texts. Treat them as the only permitted source for statements about these papers, and list every statement about them in the report under "Author must verify against the full text".

1. arXiv 2609.29095, "Where Does Exactly-Once Live? Model, Harness, and Tool-Contract Effects on Duplicate Side Effects in LLM Agents", Jiapeng Li (Microsoft), v1 stamped 24 Sep 2026. Asks where exactly-once should be enforced when agents retry tool calls whose writes may already have happened; a simulated service sandbox ("Limbo", twelve fault modes) graded against a ledger of committed effects; about 26,000 episodes. When an immediate read-back can reveal the outcome the model's behaviour mostly decides; when the request is in flight or delivered twice, only the tool contract, especially idempotency keys, substantially reduces duplicates. Proves that verification alone cannot guarantee exactly-once under late commits without a bound on in-flight time. The harness matters little; agents usually report success even after duplicating an effect.
2. arXiv 2611.31554, "Agent Recovery Gone Wrong: Measuring Harm Beyond Duplicate Calls", Artem Trofimov and Boris Novikov. Studies what happens when an agent's generated code fails partway after some API writes took effect and the code is rewritten and rerun; recorded AppWorld trajectories; harm remained at the end of the run in 30 of 143 confirmed cases with a determinable outcome (weighted estimate about 24.6%); about two thirds of the harm was duplicated effects, the rest deleted data or a wrong first-time write; model-supplied operation identifiers did not measurably reduce harm in a small pilot.
3. arXiv 2608.03836, "Resume Means Resume: A Machine-Checked Conformance Contract for Checkpoint, Interrupt, and Resume Semantics in Workflow Persistence Layers", Sajjad Khan, v3 stamped 8 Aug 2026. Proposes a six-property contract (including effect exactly-once), a TLA+ model of a reference semantics with parts proved in TLAPS, and a deterministic harness testing five agent frameworks at pinned releases; reports differences between frameworks including duplicate firing of a gated effect when two processes resume the same interrupt.

## Bounds
- In scope: paper-icml/sections/07-related.tex, the appendix related-work section, paper-icml/refs.bib (add the three entries; correct nothing else), scripts/check_no_ai_language.py only if a cited-title exemption is needed and cannot be satisfied by the existing refs.bib mechanism, its tests, other sections ONLY to make room (moving blocks to the appendix with pointers, nothing deleted), docs/42-icml-build.md, prompts/, reports/.
- Out of scope: new claims about AEP, numbers, the introduction and abstract, figures, Version B text, any change to the language gate that would permit the term "LLM" in the paper's own prose.

## Steps
1. Find the next unused phase number <N>. Save this prompt verbatim to prompts/phase-<N>-icml-related-2026-12-16.md. Do not commit it.
2. Add the three bib entries using only the fields given above (authors, title, year 2026, arXiv identifier as eprint with archivePrefix arXiv); leave out any field not listed. The titles contain the term "LLM" or similar: make sure the language gate passes through the existing exemption for cited titles in refs.bib, matched across line wraps; show the gate still failing on the same term in the paper's own prose.
3. Body related work (at most the budgeted length in docs/41, about 0.5 page): organise by what the closest work does, and state in neutral wording how AEP differs, each difference tied to something AEP actually contributes: (a) AEP targets endpoints that have no idempotency key and declares ambiguity instead of guessing, where the cited work measures or relies on tool contracts and keys; (b) the NEGATIVE_ONLY_READBACK class refutes but never confirms, under stated assumptions, and is model-checked; (c) the workflow-resume contract paper addresses persistence layers, AEP addresses the call boundary to a legacy endpoint. Do NOT write "first", "novel to our knowledge" or any priority claim. In Version A prose do not use the term "LLM"; write "tool-calling agents" or "agent callers". Keep the existing non-agent related work (outbox, idempotency, sagas, durability, and so on) that the old text covers, shortened.
4. Appendix related work: keep the fuller previous text and add the three papers with a short paragraph each, at the same fidelity as the notes above and no more.
5. If the body exceeds the budget, move the least necessary blocks to the appendix with pointers (nothing deleted) and list them. Keep all labels working.
6. Build both versions (switch false): bash scripts/build_icml_paper.sh and bash scripts/build_icml_paper.sh --anonymous. Both exit 0 with every gate passing (page, language, anonymity, repo-path, prose-number), no undefined citations; main text at most 8 pages; no empty-field bibliography warning for the three new entries. Report total and main-text pages.
7. Run the targeted tests with -q -ra (zero failures, justify any skip), then the full suite with the CI command; known pre-existing failures: test_the_corpus_is_not_empty, three tests in test_b5_collect_contract, flaky test_cumulative_counter tests. Any other failure is yours.

## Acceptance criteria
- The three papers are cited and positioned without priority claims; every statement about them is within the notes and listed for author verification; the language gate still fails on "LLM" in prose; main text at most 8 pages in both PDFs; both builds exit 0 with every gate passing; only in-scope files changed; no git write command was run.

## Report
reports/phase-report-<N>-icml-related-2026-12-16.md: Asked / Done / Not done and why / Findings outside scope (include the empty-year warning for richardson-transactional-outbox, not fixed) / Author must verify against the full text / Moved blocks / Raw outputs / Environment. In chat, at most 6 lines: body related-work length, how AEP is positioned in one sentence, gate results, main-text pages, blocks moved, test counts, any BLOCKED item, exact list of files created or modified.
