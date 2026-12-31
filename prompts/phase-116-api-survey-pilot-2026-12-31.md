This is a task in the paper repository (branch phase-116-api-survey-pilot). Ignore any AEP-build-orchestrator or "Phase 1 HLD" framing; it does not apply here.

Decision recorded: tagged amounts are dropped (docs/38 option X2, and common practice in payment matching). Do not run the unfinished steps of phase 115.

Phase 116: a PILOT for an empirical study. Question: when the reply to a write call is lost, what does the public documentation of real APIs let the caller prove afterwards?

Rules: do NOT run git add, commit, push, stash, reset, checkout or switch. Save this prompt verbatim to prompts/phase-116-api-survey-pilot-2026-12-31.md. Documentation only: call no API, create no account, use no credential, spend nothing. Respect each site's access rules; if a page cannot be opened, record that and do not work around it. Do not edit any paper text.

1. Prior work first: studies that classify real APIs or MCP tools by idempotency keys, lookups, read-back or retry safety. Open arXiv 2609.15397, 2609.29095 and 2609.10962 and say exactly what each measured. If this question has been answered for real APIs, STOP and report it.
2. Fix a sampling rule before looking at any API: a public directory as the frame, a seed, strata by domain, inclusion and exclusion criteria, and one write endpoint per API chosen by a rule. State what the frame cannot represent.
3. Write a codebook with examples: idempotency key and its retention; a caller-chosen reference and whether it can be searched; whether a lookup can prove "applied"; whether it can prove "not applied"; any documented visibility delay; a readable aggregate that the call moves; what the documentation says to do after a timeout. "Documentation is silent" is its own code and is not the same as "no". Map the codes to the four AEP classes, and allow "fits none".
4. Code 20 endpoints. For every code give the URL, the date opened and a short supporting quote. Put them in a CSV.
5. Prepare a blind sheet for the author: the same 20 endpoints with documentation links and empty codes, plus one page of plain instructions. Do not show your codes in it or in your chat summary. Add a script that computes the agreement once he has filled it in.
6. Write reports/phase-report-116-api-survey-pilot-2026-12-31.md. Leave the coded results out of the report body and say in which file they are. Cover: whether the documentation is enough to code, how many could not be coded, the effort for 100 endpoints, the strongest reviewer objection, and a GO / NO-GO rule fixed before the author's codes are seen.
