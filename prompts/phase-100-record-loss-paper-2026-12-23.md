This is a task in the paper repository (branch phase-100-record-loss-paper). Ignore any AEP-build-orchestrator or "Phase 1 HLD" framing; it does not apply here.

Save this prompt verbatim to prompts/phase-100-record-loss-paper-2026-12-23.md.

TASK: put the result of the second record-loss collection into the paper.
Sources: reports/phase-report-99-record-loss-v2-prediction-2026-12-23.md (Section 9, plus the four versions in the phase-97 registration), reports/record-loss-v2-analysis-2026-12-23.json, reports/raw/record-loss-v2-2026-12-23/. The reading is PREDICTION_HOLDS, so use version A and every sentence Section 9 requires in all versions.

1. Verify first. Recompute the counts from the raw data independently of scripts/analyse_record_loss.py. Explain from the data why B3 lost 282 and not 300. Stop and report if anything disagrees.
2. Numbers in the paper must come from generated macros or tables built from the analysis JSON. No hand-typed results, no hand edits to paper/generated/.
3. This is a main result, not a footnote. Show it in the abstract, the contributions and the evaluation, with a small table or compact figure. State plainly that AEP-full completed none of the 300 calls, that the barrier did not save the record, and that this is one machine, one Redis version and a fault placed where it does the most harm.
4. Find and fix every sentence this makes untrue or stale (for example that the record-destroyed test was never run, or that the barrier never changed an outcome). List each one, old and new.
5. Keep the main text within 8 pages. Make room by cutting repetition and weak material, not by shrinking fonts, margins or spacing, and do not drop any limitation or condition. List what you cut.
6. Add CapLease (arXiv 2608.01710) to related work after verifying its title, authors and what it claims from the source.
7. Do not claim more than was registered and measured. No claim about agent behaviour.
8. Run the tests, the paper build, the wording checks and scripts/check_prereg_order.py.
9. Write reports/phase-report-100-record-loss-paper-2026-12-23.md: changes, page count, check results, and the two strongest objections a hostile ICML reviewer could still raise against this result.

RULES: Do NOT run git add, git commit, git push, git stash, git reset, git checkout or git switch (read-only git commands allowed). Leave every change uncommitted; the author commits. Do not touch reports/phase-report-63-n5-pilot-prediction-2026-12-16.md. Do not modify existing files under experiments/results/ or reports/raw/. Never use --update-blobs. Do not mention or add any AI-use statement anywhere.
