This is a task in the paper repository (branch phase-114-paper-correction). Ignore any AEP-build-orchestrator or "Phase 1 HLD" framing; it does not apply here.

Phase 114: correct the ICML version of the paper so that every claim matches the evidence. Certified absence is NO-GO; do not add it as a contribution.

Rules: do NOT run git add, commit, push, stash, reset, checkout or switch. Save this prompt verbatim to prompts/phase-114-paper-correction-2026-12-31.md. Never hand-edit paper/generated/*.tex; numbers come from the generator. Do not modify existing files under experiments/results/** or reports/raw/**, and never use --update-blobs. No sudo, no paid API, no credentials.

1. Phase 112: insert the text that Section 9 of reports/phase-report-112-combined-baseline-prediction-2026-12-30.md fixes for the observed readings (prompt: COMBINED_MATCHES_AEP; delay10: NEITHER_FAILS; delay60: AEP_FAILS_MORE; stale30: BOTH_FAIL), in every place it names, including the abstract and C1. Do not soften it. Add B4cr to the tables it names and the full results to the appendix.
2. Reframe the contribution around what the evidence supports: AEP never applies an effect twice, and the price is that it cannot notice when a read-back misled it, while a workflow that resends and looks again can. Do not call this a new impossibility result. Remove or condition every sentence that implies better detection. Propose three titles in the report; do not change the title.
3. From ~/aep-review/repo-readiness.md: replace icml2027.sty with the official file (record URL and SHA-256), withdraw the claim that the read-back key raised ambiguity from 35% to 44%, and report the full repeat of the matrix, including the AEP kill count outside the stated range. Check each finding against the data first and say so if one is wrong.
4. Open arXiv 2611.39728 and cite it for what it does. Cite only what you read.
5. Update the tests, build both PDFs, keep the main text within 8 pages by cutting words, not type size or spacing, and list what was cut.
6. Write reports/phase-report-114-paper-correction-2026-12-31.md: each changed claim before and after, checks run, and what remains open.
