# Phase 55 — issued prompt (N1.1, NEGATIVE_ONLY_READBACK design)

Committed verbatim before any other work, as rule 4 requires. Resolved
placeholders: `<N>` = 55 (highest phase number in `prompts/` and `reports/`
was 54); `<next free number>` for the design document = 38 (highest in
`docs/` was 37). Corrections to the prompt, if any, are recorded below the
prompt, never applied silently.

---

STANDING RULES (docs/26-journal-readiness-direction.md section 3; they apply to everything below)
- Commit this prompt to prompts/phase-<N>-n1-design-2026-12-14.md BEFORE doing anything else. <N> is the next unused phase number (check prompts/ and reports/).
- One bounded task per prompt. A defect or opportunity outside scope goes under "Findings outside scope" in the report; do not fix it.
- Never hand-edit paper/generated/*.tex. experiments/results/** from earlier collections is frozen and read-only.
- Pre-register before collecting; the unit of analysis is the run; no skipped tests; "a gate that cannot fail is decoration": exercise the failing branch of every new check.
- A script whose output is load-bearing lives in scripts/ with a test.
- Never write "novel", "first" or "state of the art" without a cited comparison. Say "not found in these queries".
- If something cannot be reached (network refused, no sudo, no docker socket), write BLOCKED with the exact error and continue with the rest. Never simulate a result.
- If your own soundness argument turns out to be wrong, STOP and report that as the finding. A refuted prediction is a finding. Do not rescue it.
- Do not edit anything under paper/, aep_core/, experiments/ or formal/ in this phase.

# Phase <N> - N1.1: design NEGATIVE_ONLY_READBACK, prove it sound and tight, and derive its prediction from frozen data (no protocol code, no paper edits)

## Read first (do not skip)
- docs/26-journal-readiness-direction.md sections 3 and 6; docs/22-formal-model.md (all, especially P2, the residual windows and the non-claims)
- aep_core/core/connector_contract.py (ReconciliationCapability at :36, PERMITTED_READBACK_RESULTS at :78, classify_readback at :171; read how POSITIVE_ONLY rejects NOT_APPLIED around :200-215)
- aep_core/core/intent_workflow.py (the runner flow around the barrier and dispatch; ConnectorPolicy at :70, settlement_lag_seconds at :74), aep_core/core/intents.py (IntentRecord, LEGAL_INTENT_TRANSITIONS, settlement_lag_seconds at :236, the Lua at ~:449-461 and :535-601), aep_core/core/intent_recovery.py
- formal/README.md and formal/AEP.tla (how InFlightAt and ReconcileDelayCovers model the settlement lag)
- experiments/mock_api/service.py (readback routes ~:590-645), config.py, ledger.py (SimulatedResource.effect_count), experiments/mock_api/config.example.yaml (payments = AUTHORITATIVE, notifications = POSITIVE_ONLY, ledger_postings = NO_READBACK)
- paper/sections/03-model.tex (capability classes and Table 2), 04-protocol.tex (the "false-positive ambiguity" discussion in 4.3), 06-evaluation.tex sections 6.2.1 and 6.2.2, and paper/supplementary.tex labels supp:provable and supp:provable-detail (the "third barrier"). READ ONLY.
- experiments/results/matrix/analysis/ (read-only: per-execution.csv, per-cell-metrics.csv)

## Context
Today a connector declares one of three classes, and PERMITTED_READBACK_RESULTS fixes what each may assert: AUTHORITATIVE can prove both applied and not-applied; POSITIVE_ONLY can prove applied only; NO_READBACK can prove neither. The proposal is a fourth class, NEGATIVE_ONLY_READBACK, the dual of POSITIVE_ONLY: the endpoint cannot look a request up but exposes a MONOTONE AGGREGATE (ledger sequence number, high-water mark, append-only log length, cumulative counter).

Mechanism: under the lease, read the aggregate a0 BEFORE dispatch and record it in the intent record, durably, under the same barrier acknowledgment that authorizes dispatch. After a crash and after the settlement lag, read a1. If a1 == a0, the mutation cannot have been applied: REFUTED (soundly, even with uncoordinated foreign writers). If a1 > a0, the increase could be this request's or a foreign writer's: stay PERMANENTLY_AMBIGUOUS. APPLIED is never asserted from the aggregate.

Soundness conditions, each a declared and testable assumption: S1 the aggregate is monotone non-decreasing under every writer; S2 a successful application of this mutation increases it by at least some d > 0; S3 a0 is read strictly before dispatch and is durably recorded before the barrier acknowledgment, and if the record is lost dispatch must not happen; S4 a1 is read after the settlement lag so no in-flight request can still land (reuses the existing mechanism); S5 reads are not stale (read-your-writes or better). S5 is the dangerous one: a stale a1 == a0 yields an unsound REFUTED and therefore a silent duplicate on retry.

Why it matters for the paper: the manuscript reports ambiguity at its maximum (30/30 under NO_READBACK and POSITIVE_ONLY) at the two crash points where no effect can exist (after_intent_before_barrier, after_barrier_before_dispatch), and says nothing durable separates "died before sending" from "died during transmission". N1 resolves exactly the first kind. The target is an ICML-quality contribution: a general, formal, tight characterization, not only an engineering addition. The deadline is the ICML 2027 full-paper deadline of 22 Jan 2027, so scope this for a few days of work, not weeks.

## Bounds
- In scope: a NEW docs/<next free number>-negative-only-readback.md, a NEW reports/phase-report-<N>-n1-design-2026-12-14.md, the prompt file in prompts/, and read-only analysis scripts in scripts/ with tests if a derivation needs one.
- Out of scope: ALL changes to paper/, aep_core/, experiments/, formal/. experiments/results/** is read-only.

## Steps
1. Commit this prompt first.
2. Write the design document: the definition; S1-S5 as assumptions, each with how a violation would show up in the oracle ledger; the exact protocol change as a text sequence diagram (where the aggregate read sits relative to the lock, the intent CAS and the barrier, and what a crash between each adjacent pair of steps leaves behind); the new PERMITTED_READBACK_RESULTS row; and how classify_readback treats APPLIED, NOT_APPLIED, UNKNOWN and CONFLICT for this class (APPLIED must be rejected as a contract violation, exactly as POSITIVE_ONLY rejects NOT_APPLIED).
3. Soundness, adversarially. Enumerate every interleaving of {AEP worker, recovery, foreign writer, stale read, late-landing in-flight request, lost intent record} that could give a1 == a0 while this mutation was applied. For each, say which of S1-S5 excludes it. If one is not excluded, STOP and report it as the finding. State the soundness result as a precise proposition: under S1-S5, REFUTED implies no effect of this mutation.
4. Tightness. State and argue, as a proposition with an indistinguishability proof, that under S1-S4 and the evidence this class provides (a0, a1 and nothing else), no sound recovery rule can resolve any execution with a1 > a0, because there exist two executions, one where this mutation applied and one where a foreign writer incremented the aggregate, that produce identical observations. Then state exactly which extra assumption (for example an exclusive writer, or d-granular increments with a known foreign rate) would be needed to resolve it, and mark it as out of scope. Also state how this class composes with POSITIVE_ONLY (sound REFUTED plus sound APPLIED), and whether the combination is equivalent to AUTHORITATIVE; say so only if the argument supports it. Present steps 3 and 4 as a short formal development a reviewer could check, in the document's own numbered propositions.
5. Compare with the supplementary's "third barrier". For the two crash points where no effect can exist, state what N1 resolves, what the third barrier resolves, what each costs, and whether they compose. Use the repo's own numbers; do not estimate.
6. Derive the H2 prediction from frozen data, read-only: among crashed executions on the NO_READBACK endpoint in the frozen matrix, the oracle fraction whose effect was NOT applied, per crash point, with run-clustered intervals. This is the ambiguity N1 can remove at most. Put the script in scripts/ with a test, and validate it on a case whose answer you already know (and show it failing on a wrong input) before trusting it on the real data.
7. List every file and Lua script a later implementation would touch, the schema-version bump and migration, the new crash boundary and the tests to extend, with a cost estimate per file in days. Note what must be implemented for the experiment to run at all, and what can be deferred.
8. State the experiment design (do not collect): arms (AEP-full as NO_READBACK control versus AEP-full as NEGATIVE_ONLY on the same physical endpoint), the six crash points, stale-read levels q, foreign-writer rates, k runs per arm justified from the step 6 intervals, and the refutation condition for each hypothesis: H1 soundness (zero silent errors at q = 0, including with foreign writers present), H2 benefit (ambiguity drop equals the oracle's not-applied fraction), H3 boundary (undetected duplicates appear and grow with q).
9. Literature check for this claim only: verification of a non-idempotent call using a monotone aggregate as one-directional negative evidence. Report the queries used and the closest three papers, one sentence each on how they differ. Do not write "novel"; write "not found in these queries".
10. Write a one-page "what the 8-page ICML version of this contribution would contain": the claim, the two propositions, the one figure, the one table, and what moves to the appendix. Recommend GO, NO-GO or GO-WITH-CHANGES for building it, with the reason, based on the step 3 verdict, the step 6 interval and the days estimate in step 7.

## Acceptance criteria
- The document contains S1-S5, the sequence diagram, the soundness proposition with the step 3 enumeration (a verdict per interleaving), and the tightness proposition with its indistinguishability argument.
- The step 6 script has a test that fails on a deliberately wrong input and passes on a known case, and its output is pasted raw.
- The recommendation in step 10 is stated plainly, including NO-GO if the expected ambiguity drop is small or the soundness argument has a gap.
- git diff --stat in the report shows only the in-scope files.

## Report
reports/phase-report-<N>-n1-design-2026-12-14.md: Asked / Done / Not done and why / Findings outside scope / Raw outputs / Environment. In chat, at most 6 lines: the step 3 verdict, the H2 expected drop with its interval, the tightness result, and GO / NO-GO.
