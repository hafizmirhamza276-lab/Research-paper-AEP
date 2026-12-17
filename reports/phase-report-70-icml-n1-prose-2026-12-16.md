# Phase 70 (ICML-5b): the N1 result (NEGATIVE_ONLY_READBACK) in the ICML text

Date: 2026-12-17 (the prompt's file names carry 2026-12-16 and are kept). Branch `phase-70-icml-n1-prose` at `b4e1798`. Prompt: `prompts/phase-70-icml-n1-prose-2026-12-16.md`.
- Nothing is committed or staged. The only git commands run were `status`, `diff`, `log`, `ls-files` and `check-ignore`.
- `paper/` is untouched. So are `experiments/`, `aep_core/` and `formal/`, which were only read. `reports/phase-report-63-n5-pilot-prediction-2026-12-16.md` is untouched.

**Summary.**
- N1 is now in the ICML text, with every N1 and TLA+ number taken from a generated macro:
  - the model section has the class definition, S0–S5, a fourth row in Table 2, a per-class caption and five new non-claims;
  - the protocol section has the recovery rule, Propositions 1 and 2 (stated only) and the TLA+ counts;
  - the boundary configurations are in a new table;
  - the evaluation has a new subsection, RQ5, with the H1/H2/H2′/H3 verdict table;
  - the threats section has the N1 limits;
  - a new appendix J has the full assumptions, the rule as ordered steps, both proofs, the class's configurations and the design, deviations and checks.
- Both builds exit 0, and every gate passes: undefined references "none", repository paths, AI language, the prose-number scanner (0 failing, 0 stale), and anonymity on the anonymous build.
- The prose-number baseline went from **25 to 22** entries.
- I fixed two factual errors in the introduction (step 3 below).

---

## Asked
Steps 1–12 of the prompt:
1. save the prompt;
2. wire `numbers-n1.tex`;
3. four capability classes everywhere, and a per-class Table 2 caption with the new row;
4. the N1 model and S0–S5;
5. the recovery rule;
6. the TLA+ counts and boundary configurations;
7. the N1 evaluation with the required wording;
8. the threats and non-claims;
9. shrink the hand-typed-number baseline;
10. a claims ledger;
11. both builds, page lengths, and the scanner shown failing;
12. the targeted tests and the full suite.

## Done

### Step 1: prompt
The next unused number is **70**: `prompts/` and `reports/` stop at 69, and the branch is `phase-70-…`. The prompt is saved verbatim (with `<N>` as received) to `prompts/phase-70-icml-n1-prose-2026-12-16.md`.

### Step 2: macro file
`paper-icml/main.tex` now has `\input{generated/numbers-n1}` directly after `\input{generated/numbers}`, in the preamble, with a three-line comment.
- `appendix.tex` is `\input` into the same document after `\appendix`, so it sees the macros.
- That is shown by the build: appendix J uses `\NumTlcTotal`, `\TlcNegOnlyStates`, `\TlcNegOnlyDepth`, `\NegOnlyCrashPoints`, `\NegOnlyCells`, `\NegOnlyHTwoPrimeBound` and `\NegOnlyRunsSettled`, and the undefined-references gate reports "none".

### Step 3: capability classes
**grep before** (pattern in Raw outputs):
```
paper-icml/main.tex:258:outcomes against a four-class endpoint-capability lattice
paper-icml/sections/01-introduction.tex:52:\textbf{four-class endpoint-capability lattice} ---
paper-icml/sections/01-introduction.tex:71:\item[\textbf{C2}] The protocol and its four-class capability lattice,
paper-icml/sections/01-introduction.tex:85:      four capability classes under six named crash points. The N1 result, in
paper-icml/sections/02-motivating.tex:32:% undetected-duplicate rate over {B0,B1,B2} x three response classes,
paper-icml/sections/03-model.tex:51:fact is a declared, typed property with three values
paper-icml/sections/06-evaluation.tex:146:the three capability classes, AEP-full recorded an undetected-duplicate rate of
paper-icml/sections/06-evaluation.tex:227:data at all three capability classes. The rates are conditional on a
paper-icml/sections/06-evaluation.tex:295:decomposition across all six crash points and three capability classes.
paper-icml/sections/06-evaluation.tex:896:\AbdExecutions{} executions, the five baselines across all three capability
paper-icml/sections/07-related.tex:241:distinct evidence is the three endpoint-capability classes, terminal declared
paper-icml/appendix.tex:86:the full decomposition across all six crash points and three capability classes.
```
Three more were not caught by the pattern: `all \ArmAClasses{} capability classes`, where the macro is 3. They are at `06-evaluation.tex:514`, `08-threats.tex:157` and `appendix.tex:294`.

**grep after:**
```
paper-icml/main.tex:262:outcomes against a four-class endpoint-capability lattice
paper-icml/sections/01-introduction.tex:52:\textbf{four-class endpoint-capability lattice} ---
paper-icml/sections/01-introduction.tex:72:\item[\textbf{C2}] The protocol and its four-class capability lattice,
paper-icml/sections/01-introduction.tex:86:      four capability classes under six named crash points. The N1 result, in
paper-icml/sections/02-motivating.tex:32:% undetected-duplicate rate over {B0,B1,B2} x three response classes,
paper-icml/sections/03-model.tex:51:fact is a declared, typed property with four values, the four capability
paper-icml/sections/03-model.tex:69:declared-ambiguity rate tracking the ceiling for the three classes the matrix
paper-icml/sections/06-evaluation.tex:17:RQ1--RQ4 use the fault-injection matrix, which exercises three of the four
paper-icml/sections/06-evaluation.tex:155:the matrix's three of the four capability classes, AEP-full recorded an undetected-duplicate rate of
paper-icml/sections/06-evaluation.tex:304:decomposition across all six crash points and the matrix's three of the four
paper-icml/sections/06-evaluation.tex:1014:the four capability classes.
paper-icml/appendix.tex:87:the four capability classes.
$ grep -rn 'all \\ArmAClasses\|all three capab\|three capability classes' paper-icml/sections paper-icml/appendix.tex
(no output)
```
`07-related.tex:241` now reads "the four endpoint-capability classes". The pattern does not match it, since "four endpoint-capability" is not in it.

**One deliberate deviation from "four everywhere".** Where a sentence describes **what the fault-injection matrix measured**, writing "four" would be false: the matrix has AUTH, POS-ONLY and NONE cells only, and `\ArmAClasses` and `\RecoveryClasses` are 3 by their source. Those sentences now say "the matrix's three of the four capability classes" or "the \ArmAClasses{} capability classes the matrix exercises". A new paragraph at the head of the evaluation says that RQ1–RQ4 use three of the four classes and RQ5 the fourth.
- Every statement about the **model** says four: the endpoint property, Table 2, the abstract and introduction (already four), and related work.
- The `02-motivating.tex:32` hit is a source comment about B0–B2 data. It is not rendered and is correct, so it was left.

**Table 2.** The caption now says that each row's right-hand column is the ceiling "for an endpoint of that declared class … not a ceiling across classes". It also says that for NEGATIVE_ONLY_READBACK the ceiling is a proposition, proved tight under S0–S5 when foreign writers may move the aggregate. A fourth row was added: "not-applied, and only from an unchanged monotone aggregate under S0–S5; never applied. A rise of d or more proves nothing."

**Introduction: two factual errors fixed (allowed by the bounds, reported here).**
1. It said the new class rests on "five stated assumptions S0–S5 (aggregate monotonicity, snapshot consistency, absence of foreign compensations in the call window, bounded staleness, and unique attribution …)".
   - S0–S5 are six, and those five descriptions do not match `docs/38` §2.
   - It now lists the six as the design defines them.
2. C3 claimed boundary configurations "that show each of S0–S5 is necessary: for each assumption, one configuration …".
   - Phase 57 has boundary configurations for S0, S1, S3 and S5 only. S2 is not a switch, and S4's delayed-visibility half is not modelled (phase 57 report line 193).
   - It now says "for four of the six assumptions (S0, S1, S3 and S5)".

Nothing else in the introduction or abstract was edited. See Findings 5 and 6 for two further points I did not change.

### Step 4: model section (`03-model.tex`)
- New §3.4, "The negative-only class" (`sec:model-negonly`). It covers:
  - the aggregate;
  - the baseline {aggregate_key, a0, d}, recorded in the intent before the barrier acknowledges it;
  - a1, read after the settlement lag;
  - the protocol, not the connector, does the comparison;
  - S0 to S5, compactly (identity, monotone, step at least d, durable baseline, settled, fresh a1), plus the stale-a0 asymmetry;
  - that the assumptions are self-declared.
- The full forms are in appendix J.1.
- The non-claims table has five new rows:
  - NEGATIVE_ONLY on a real endpoint;
  - NEGATIVE_ONLY where S1 or S5 fails;
  - a production-rate benefit;
  - a measured duplicate from an unsound refutation;
  - liveness with foreign writers.

### Step 5: protocol section (`04-protocol.tex`)
- Table 5 (recovery classification) has a NEGATIVE_ONLY block:
  - baseline missing or key differs → ambiguous;
  - a1 < a0 → ambiguous (named);
  - 0 ≤ a1 − a0 < d → refuted;
  - a1 − a0 ≥ d → ambiguous;
  - read unusable → as *unknown*.
- New §4.4, "Recovery for the negative-only class" (`sec:protocol-negonly`), states the rule in prose:
  - REFUTED if and only if a1 − a0 < d, once the baseline, key and regression checks have passed;
  - otherwise ambiguous at once;
  - never *applied*;
  - an unusable read spends the P3 budget;
  - Propositions 1 and 2 stated in one sentence each, marked as paper proofs.
- The ordered rule, both proofs and the consequences are in appendix J.2–J.3. The ordering was checked against `aep_core/core/connector_contract.py:314-372` and `aep_core/core/intent_recovery.py` (`negative-only-baseline-missing`), read only.
- **On "iff a1 − a0 < d":** read literally, it contradicts "a1 below a0 escalates", because a1 < a0 also satisfies a1 − a0 < d. The code checks a1 < a0 first. The table therefore writes 0 ≤ a1 − a0 < d, and the prose says "otherwise (after those checks) … if and only if a1 − a0 < d".

### Step 6: formal (`04-protocol.tex` §4.7, appendix J.4)
- **Counts come only from macros:**
  - "Of the `\NumTlcTotal{}` configurations, `\NumTlcPassing{}` check that the properties hold. The other `\NumTlcMustFail{}` must fail …";
  - the paragraph title is "`\NumTlcMustFail{}` configurations exist to fail".
- The class configuration passes "with `\TlcNegOnlyStates{}` distinct states at depth `\TlcNegOnlyDepth{}`".
- **The old text was stale:**
  - "Seven of the nine configurations that must fail" (Table 6 caption);
  - "Six configurations check that the properties hold. The other nine …".
  
  Both are replaced. HEAD before N1 actually had 7 passing and 9 failing (phase-57 run table), so "six" was already wrong before N1; see Finding 3.
- **Boundary table** (new, `tab:negonly-boundary`), exactly as in phase 57 lines 69–72 and the run table:

| configuration | assumption broken | invariant violated |
|---|---|---|
| stale a1 (`negative-only-stale`) | S5 | NoUndetectedDuplicate |
| wrong aggregate (`negative-only-wrong-aggregate`) | S0 | NoUndetectedDuplicate |
| no barrier (`negative-only-no-barrier`) | S3 | S3_BaselineDurableBeforeDispatch |
| non-monotone (`negative-only-nonmonotone`) | S1 | NoLostEffect |

- **Two points made beside the table:**
  - The stale and wrong-aggregate configurations check the duplicate horn. With the full invariant set, both fail first on NoLostEffect (phase 57 line 85).
  - The S1 regression detector cannot see a decrease that lands exactly on a0 (phase 57 lines 79–84).
- **Liveness:** "Liveness with foreign writers is argued, not model-checked." The text gives the reason the check is absent (it did not finish within its budget) and the argument (phase 57 lines 150–152).
- **S2 and S4** are stated as not modelled (phase 57 line 193).

### Step 7: evaluation (`06-evaluation.tex`)
- RQ5 was added to the RQ list.
- New §6.6, "RQ5: the negative-only class" (`sec:eval-n1`), contains:
  - **Design:**
    - the two arms, with paired seeds;
    - `\NegOnlyCrashPoints{}` crash points;
    - q at zero and two positive levels;
    - ρ at zero and one positive level;
    - `\NegOnlyCells{}` cells, `\NegOnlyRuns{}` runs and `\NegOnlyExecutions{}` executions, every execution killed;
    - `\NegOnlyWallHours{}` h on one host;
    - the run as the unit, with run-clustered stratified intervals;
    - the analysis committed before any data existed (prediction commit `bb44175`, 2026-12-15T15:19Z, before the phase-60 collection prompt).
  - **Table 11 (`tab:n1-verdicts`):** H1, H2, H2′ and H3, with result macros and verdict macros, each marked as pre-registered.
  - **H1:**
    - `\NegOnlyHOneUnsound` unsound refutations over `\NegOnlyHOneRuns` runs, and the rule of three `\NegOnlyHOneRuleOfThree` "computed over executions, which are not the unit";
    - the required wording: an unsound refutation "*would authorise a duplicate* on a caller that retries; it never becomes an undetected duplicate in this harness, and no duplicate was measured";
    - "H1's count of `\NegOnlyHOneDup{}` undetected duplicates is therefore vacuous, and the operative criterion is `\NegOnlyHOneUnsound{}` unsound refutations at q = 0."
  - **Disagreement** (one sentence): "`\NegOnlyDisagreeRuns{}` of the `\NegOnlyRuns{}` runs disagree with the oracle, and every one of them is an arm-N run at q > 0 containing unsound refutations, `\NegOnlyDisagreeUnsound{}` in all, each a confirmed failure that the oracle's ledger contradicts."
  - **H2 vs H2′:**
    - `\NegOnlyHTwoShare` [Low, High], equal to three decimals to the oracle's `\NegOnlyHTwoOracle`;
    - with the foreign writer, `\NegOnlyHTwoPrimeShare` [Low, High], below the bound `\NegOnlyHTwoPrimeBound`, while H1 held at both rates: "foreign writers cut the benefit, not the soundness";
    - both shares are design quantities, not deployment rates;
    - no derived difference or percentage is written.
  - **H3:** `\NegOnlyHThreeUnsoundLow` and `\NegOnlyHThreeUnsoundHigh`, only at crash points where the effect could already have been applied; this is the S5 boundary of the boundary table.
  - **Control:** arm C had `\NegOnlyArmCDup` undetected duplicates in all `\NegOnlyArmCCells` of its cells, and all `\NegOnlyRunsSettled` runs settled. The tooling checks and the non-deciding predictions are in appendix J.5.
- The positive q and ρ levels are **not typed**. There is no macro for them, and the allowlist (where a design parameter could go) is outside this phase's bounds. They are under "Macros requested".

### Step 8: threats and limits (`08-threats.tex`, non-claims table)
- A new construct-validity paragraph, "The negative-only class was measured on a mock aggregate", covers:
  - mock only, no production deployment, and S0/S1/S5 hold by construction;
  - the stale-read knob also hits a0: declared before collection, the safe direction, inert at ρ = 0, and the reason H3 is evaluated at ρ = 0;
  - the runs without a foreign delivery all lie at before_intent_write (the pre-registered exception);
  - the foreign writer is Poisson, at one rate, per-resource, and reduces the benefit.
- "Where the protocol should not be used" gained: no benefit, and no soundness, on non-monotone (S1) or stale-read (S5) endpoints; declare NO_READBACK there.
- The non-claims rows are listed in step 4.

### Step 9: hand-typed numbers
- The baseline went from **25 to 22**. It was regenerated with `check_prose_numbers.py --write-baseline`, which only drops entries: "wrote 22 baseline entries", rc 0, and the diff is 3 deletions.
- **Three hits were converted:**
  - `06-evaluation.tex` "30 of 30 under none and pos-only, and zero under auth" (two hits) now reads "every execution is declared ambiguous under none and pos-only, and none under auth (`\cref{tab:ambiguity-by-crashpoint}`)". That table is generated by `paper_tables.py` (`table-ambiguity-by-crashpoint.tex`, cells 30/30 and 0/30) and sits in the appendix, so the number now comes only from generated content.
  - `09-artifact.tex` "the 432-run evaluation" now reads "the `\RunsCollected{}`-run evaluation". `\RunsCollected` comes from `analysis/coverage.json` runs = 432, the same quantity `08-threats.tex` already quotes as `\RunsCollected`.
- **The 22 that remain** have no existing macro. One line each, with the macro that would be needed:

| # | file:line | literal | why it stays | macro needed |
|---|---|---|---|---|
| 1 | 04-protocol.tex:318 | 16 | TLC counterexample length (`untruthful-endpoint-duplicate`). Not a depth; no macro | `\TlcStepsUntruthfulDup` |
| 2 | 04-protocol.tex:319 | 10 | counterexample length, `no-reconcile-delay` | `\TlcStepsNoReconcileDelay` |
| 3 | 04-protocol.tex:320 | 12 | counterexample length, `operator` | `\TlcStepsOperator` |
| 4 | 06-evaluation.tex:1038 | 82 | B4b deferred-cell executions with an applied effect and no dispatch attempt | `\BfourbDeferredNoDispatchApplied` |
| 5 | 06-evaluation.tex:1038 | 90 | B4b executions in the deferred cell | `\BfourbDeferredExecutions` |
| 6 | 08-threats.tex:313 | 1 068 | full matrix plan run count | `\MatrixPlanRuns` |
| 7 | 09-artifact.tex:11 | 20 | archive 1 collection roots | `\ArchiveOneRoots` |
| 8 | 09-artifact.tex:11 | 1 458 | archive 1 run directories | `\ArchiveOneRunDirs` |
| 9 | 09-artifact.tex:11 | 26 300 | archive 1 files | `\ArchiveOneFiles` |
| 10 | 09-artifact.tex:12 | 11 | extension roots | `\ArchiveExtRoots` |
| 11 | 09-artifact.tex:13 | 1 332 | extension run directories | `\ArchiveExtRunDirs` |
| 12 | 09-artifact.tex:13 | 18 494 | extension files | `\ArchiveExtFiles` |
| 13 | 09-artifact.tex:13 | 2 790 | total run directories | `\ArchiveTotalRunDirs` |
| 14 | 09-artifact.tex:14 | 44 794 | total files | `\ArchiveTotalFiles` |
| 15 | 09-artifact.tex:14 | 848 | MB uncompressed | `\ArchiveMBUncompressed` |
| 16 | 09-artifact.tex:14 | 42 | MB compressed | `\ArchiveMBCompressed` |
| 17 | 09-artifact.tex:23 | 26 300 | archive 1 entries verified | `\ArchiveOneFiles` (same as 9) |
| 18 | 09-artifact.tex:23 | 18 494 | extension entries verified | `\ArchiveExtFiles` (same as 12) |
| 19 | 09-artifact.tex:25 | 114 | re-analysed products byte-identical | `\ArchiveReanalysisIdentical` |
| 20 | 09-artifact.tex:64 | 1 068 | full matrix plan run count | `\MatrixPlanRuns` (same as 6) |
| 21 | 09-artifact.tex:65 | 25 | planned wall hours | `\MatrixPlanWallHours` |
| 22 | appendix.tex:256 | 1 068 | full matrix plan run count | `\MatrixPlanRuns` (same as 6) |

Rows 7–19 are deposit properties. The source comment in `09-artifact.tex` says their sources are `ARCHIVE-METADATA.json` and `MANIFEST.sha256` inside each archive, so a generator would have to read those.

### Step 10: claims ledger
See the "Claims ledger" section below. No new sentence had to be deleted: each group below is tied to a source, and wording with no source was not written in the first place (for example, no per-crash-point counts and no ρ difference).

### Step 11: builds, pages, scanner
- `bash scripts/build_icml_paper.sh`: **rc 0**, main.pdf, 42 pages. Gates:
  - undefined references and citations: "none";
  - cross-references settled after 3 passes;
  - repository paths: PASS;
  - AI-tool language: PASS;
  - prose numbers: "65 hit(s); 43 allowlisted, 22 baselined (report-only), 0 failing, 0 stale".
- `bash scripts/build_icml_paper.sh --anonymous`: **rc 0**, main-anon.pdf, 41 pages. The same gates pass, plus "PASS anonymous PDF names nobody".
- **A defect I introduced and then fixed (layout).** The first clean build put Tables 4–11 on pages 39–41, after the references.
  - Cause: the extended non-claims table no longer fit as a `[t]` float, and LaTeX keeps floats in order, so every later table queued behind it.
  - Fix: `tab:nonclaims` and `tab:classification` are now `[tp]`.
  - Every table and figure is now in its own section: Table 4 p6, 5 p7, 6–7 p9, 8 p13, 9 p15, 10 p19, 11 p20, and the appendix floats from p34.
  - Recorded in `docs/42` §11 for the compression phase.

**Pages (non-anonymous main.pdf, 42 pages).**
- References start on p30, 0.75 of the way down, so **≈ 29.75 pages come before the references**. Before this phase it was ≈ 26.96 (37 pages in total).
- The appendix starts at ≈ p33.84.
- How positions were measured: the section-heading bounding boxes from `pdftotext -bbox-layout`, column-aware (left column, then right). Floats sit wherever LaTeX places them, so each length is good to about ±0.25 page.

| section | start (page.fraction) | length (pages) | before this phase |
|---|---|---|---|
| title + abstract | 1.00 | 0.59 | 0.59 |
| 1 Introduction | 1.59 | 1.00 | 1.00 |
| 2 Motivating traces | 2.59 | 1.19 | 1.19 |
| 3 System and failure model | 3.78 | 1.76 | 1.10 |
| 4 Protocol | 5.54 | 4.65 | 3.80 |
| 5 Implementation | 10.19 | 0.55 | 0.54 |
| 6 Evaluation | 10.74 | 10.88 | 9.90 |
| 7 Related work | 21.62 | 3.76 | 3.76 |
| 8 Artifact availability | 25.38 | 1.02 | 1.02 |
| 9 Threats to validity | 26.40 | 4.35 | 4.06 |
| References | 30.75 | 3.09 | 3.0 |
| Appendix A–J | 33.84 | 9.16 (J, the N1 appendix: ≈ 2.79) | ≈ 7.0 |

**Scanner shown failing** on a scratch copy (`<scratch>/scanner-demo/paper-icml`). The only change is one hand-typed value:
```
$ diff -r paper-icml/sections <scratch>/scanner-demo/paper-icml/sections
976c976
< \NegOnlyHTwoShare{} [\NegOnlyHTwoShareLow{}, \NegOnlyHTwoShareHigh{}] of
---
> 0.351 [\NegOnlyHTwoShareLow{}, \NegOnlyHTwoShareHigh{}] of
$ uv run --frozen python scripts/check_prose_numbers.py --root <scratch> --paper <scratch>/paper-icml
  FAIL    paper-icml/sections/06-evaluation.tex:976: 0.351
prose numbers: 66 hit(s); 43 allowlisted, 22 baselined (report-only), 1 failing, 0 stale entr(ies)
rc=1
```

### Step 12: tests
- **Targeted:** `uv run --frozen pytest -q -ra` on the ten test files listed in Raw outputs. The result is **238 passed, 0 skipped, 0 failed** (14.36 s).
- **Full suite** with the CI flags (`-q -ra --strict-markers --cov=aep_core --cov-fail-under=90`; the junit and coverage XML went to scratch): **6 failed, 3 101 passed, 37 skipped**, coverage 91.17 % (≥ 90 %). rc 1, from the known failures only.
  - The 6 failures are exactly the known pre-existing set: `test_the_corpus_is_not_empty`, the three `test_b5_collect_contract` tests, and the two flaky `test_cumulative_counter` tests (`test_the_probe_detects_loss_when_it_is_injected`, `test_sigkill_mid_flight_loses_nothing_and_double_counts_nothing`).
  - Re-running `tests/test_cumulative_counter.py` alone gave 13 passed, 1 failed (the SIGKILL test), so the pair is flaky, not deterministic.
  - This phase changed only `.tex`, `.txt` and `.md` files, none of which any of the six reads.
  - The 37 skips are the Redis-integration tests that need `AEP_PHASE2_REDIS_INTEGRATION=1`, plus archive and empty-corpus parametrisations. There are none in the targeted set.

## Not done and why
- **The positive q and ρ levels, the per-cell run count and the executions per run are not in the text.** There is no macro for them, and the allowlist, where a design parameter could be listed, is outside this phase's bounds. They are under Macros requested.
- **22 baseline hits remain.** No existing macro covers them (table above).
- **No compression.** As instructed, length grew: about 2.8 pages before the references and 5 pages in total.
- **The IEEE tree does not read `numbers-n1.tex`.** It was out of scope.
- **`check_paper_numbers.py`'s orphan check still does not read `numbers-n1.tex`** (docs/42 §10.1). Two of the 37 macros are unused in the ICML text, `\NumCapabilityClasses` and `\NumTlcPreNegOnly`; see Finding 7.

## Findings outside scope
1. **docs/41 CC1 says to keep the Table 2 caption "verbatim".** This prompt overrides that (a per-class caption), and the caption was changed. docs/41 is now inconsistent with the text; it is outside the bounds and was not edited.
2. **docs/41 §3.3 C2 has two factual errors.** Neither was used in the text.
   - It says "0 undetected duplicates, 0 lost effects at q = 0 across 1 800 executions (both arms)". The 1 800 executions are arm N only (phase 61 line 274).
   - It says "removes 0.351 … at the two pre-dispatch crash points". 0.351 is pooled over all six crash points (phase 61 line 323).
3. **The pre-N1 model-checking text said "Six configurations check that the properties hold".** HEAD before N1 had 7 passing configurations (phase 57 "HEAD's sixteen"). It is now replaced by `\NumTlcPassing`. The same stale count may be in the IEEE tree (`paper/sections/04-protocol.tex`), which is out of scope.
4. **The phase 61 report contradicts its own table in one place.** Line 292 says "The three small points are lower than predicted", but at `after_response_before_resolution` the prediction was 0 and the observation 0.047. Appendix J.5 follows the table: one prediction did not hold, and the other two small points were below prediction.
5. **The introduction's C4 says "A pre-registered evaluation … across the four capability classes".**
   - Only parts are pre-registered: N1 and the prevention sessions.
   - The RQ1 matrix is explicitly "not a pre-registration" (§6.2).
   - I did not edit it. Whether it counts as a factual inconsistency or acceptable shorthand is the author's call.
6. **The abstract and C2 say the tightness result delimits what any protocol can decide "per class".** The proposition (`docs/38` §4) is proved for NEGATIVE_ONLY_READBACK only; the other classes' ceilings follow from their definitions. Not edited. A word such as "for the new class" would make it exact.
7. **Two of the 37 N1 macros are unused in the ICML text:** `\NumCapabilityClasses` and `\NumTlcPreNegOnly`.
   - The orphan check does not read `numbers-n1.tex`, so nothing flags them (docs/42 §10.1).
   - "four" is written as a word in the class statements, which the scanner does not count. A later phase could use `\NumCapabilityClasses` there.
8. **The allowlist is outside this phase's bounds.** So design parameters (q, ρ, runs per cell) can be neither typed nor allowlisted here. Either add macros (requested below) or put `paper-icml/prose-number-allowlist.txt` in scope.

## Macros requested
| macro | value | source |
|---|---|---|
| `\NegOnlyStaleLow`, `\NegOnlyStaleHigh` | 0.1, 0.5 | `n1-analysis.json` per_cell q values / `matrix-plan.json` |
| `\NegOnlyForeignRate` | 1/30 s⁻¹ (rendered, e.g., `1/30`) | per_cell ρ / plan |
| `\NegOnlyRunsPerCell` | 15 | per_cell.runs (constant) |
| `\NegOnlyExecsPerRun` | 10 | `matrix-progress.jsonl` executions_per_run |
| `\NegOnlyPreDispatchArmNAmbig`, `\NegOnlyPreDispatchArmCAmbig` | 0 of 300, 300 of 300 | per_cell, the two pre-dispatch points, q = 0, ρ = 0 |
| `\NegOnlyHTwoPrimeDelta` (+ `Low`/`High`) | −0.216 [−0.242, −0.189] | `h2_prime.per_rho[0]` clause (b) |
| `\NegOnlyWMinSeconds`, `\NegOnlyBoundFactor` | 18, 0.5488 | `n1-analysis.json` h2_prime |
| `\NegOnlyNoDeliveryRuns` | 31 per arm | progress, ρ > 0 and zero deliveries |
| `\NegOnlyAfterResponseRemovable` | 7 of 150 | per_cell, arm C, after_response_before_resolution, q = 0, ρ = 0 |
| `\TlcNegOnlyDeltaTwoStates` / `Depth` | 10 373 382 / 30 | phase 57 run table |
| `\TlcSteps…` (three) | 16, 10, 12 | counterexample lengths (baseline rows 1–3) |
| `\MatrixPlanRuns`, `\MatrixPlanWallHours` | 1 068, 25 | matrix plan |
| `\BfourbDeferredNoDispatchApplied`, `\BfourbDeferredExecutions` | 82, 90 | per-cell metrics, deferred cell |
| `\Archive…` (ten) | rows 7–19 above | `ARCHIVE-METADATA.json` / `MANIFEST.sha256` |

## Claims ledger
P61 = `reports/phase-report-61-n1-results-2026-12-16.md`, P58 = `…-58-n1-prediction-2026-12-15.md`, P57 = `…-57-n1-tla-2026-12-14.md`, D38 = `docs/38-negative-only-readback.md`. Line numbers are those of the working tree at the end of this phase.

| # | claim (sentence group) | where | macro / source file | matching source line |
|---|---|---|---|---|
| 1 | S0–S5 are six assumptions with these meanings | 01-intro:56–60 | D38 | D38:67–72 |
| 2 | boundary configurations exist for S0, S1, S3, S5 only | 01-intro:79–83 | P57 | P57:19, 69–72, 193 |
| 3 | four declared classes; per-class ceiling; tight for N1 under S0–S5 with foreign writers | 03-model:51–70 | D38 | D38:17–22, 169–181 |
| 4 | Table 2 row: not-applied only, never applied; a rise ≥ d proves nothing | 03-model:83–86 | D38; `connector_contract.py:362-372` | D38:39–47, 205–215 |
| 5 | class definition: aggregate, baseline in the intent under the barrier, a1 after the lag, protocol compares | 03-model:93–107 | D38 | D38:24–52 |
| 6 | S0–S5 compact forms; stale a0 harmless | 03-model:110–125 | D38 | D38:67–79 |
| 7 | non-claim: mock only, S0/S1/S5 by construction, no production | 03-model:230–233 | P61 | P61:322, 330 |
| 8 | non-claim: no benefit/soundness where S1 or S5 fails | 03-model:234–237 | P57 boundary; P61 H3 | P57:69–71; P61:301–307, 326 |
| 9 | non-claim: removed share is a design quantity; foreign writers reduce it | 03-model:238–241 | P61 | P61:323, 325, 334 |
| 10 | non-claim: no measured duplicate; unsound refutation = lost effect, would authorise a duplicate | 03-model:242–245 | P61; P58 dev. 4 | P61:326, 332; P58:47–52 |
| 11 | non-claim: liveness with foreign writers argued | 03-model:246–248 | P57; P61 | P57:150–152; P61:331 |
| 12 | Table 5 N1 rows and the rule (key/baseline → PA; a1 < a0 → PA named; 0 ≤ a1 − a0 < d → REFUTED; else PA at once; never applied; unusable → budget) | 04-protocol:163–169, 181–196 | `connector_contract.py:314-372`; `intent_recovery.py` | P57:9–15 |
| 13 | Prop 1 / Prop 2 statements; paper proofs | 04-protocol:198–206 | D38 | D38:83–106, 169–215 |
| 14 | `\NumTlcTotal` / `\NumTlcPassing` / `\NumTlcMustFail`; must-fail = assumption removal or vacuity witness | 04-protocol:339–344 | numbers-n1.tex | P57:220–256 run table |
| 15 | the class model: baseline in the same CAS, failed a0 refuses dispatch, rule transcribed, no APPLIED branch, switches for S0/S1/S5 | 04-protocol:352–358 | P57 | P57:9–16, 32–58 |
| 16 | negative-only passes, `\TlcNegOnlyStates` / `\TlcNegOnlyDepth`, with NoUnsoundRefutation | 04-protocol:358–361 | numbers-n1.tex; `formal/configs/negative-only.cfg` INVARIANTS | P57:68, 57 |
| 17 | S2 not a switch, S4 delayed half not modelled | 04-protocol:362–364 | P57 | P57:193 |
| 18 | liveness with foreign writers argued, not model-checked; reason and argument | 04-protocol:365–370 | P57 | P57:150–152 |
| 19 | boundary table: S5/S0 → NoUndetectedDuplicate, S3 → S3_BaselineDurableBeforeDispatch, S1 → NoLostEffect | 04-protocol:375–386 | P57 | P57:69–72, 235–238 |
| 20 | stale/wrong-aggregate check the duplicate horn, fail first on NoLostEffect with the full set; non-monotone trace; detector blind at exactly a0 | 04-protocol:389–396 | P57 | P57:79–88 |
| 21 | RQ1–RQ4 use three of the four classes, RQ5 the fourth | 06-eval:17–21 | P58 design | P58:16–32 |
| 22 | N1 design: arms, paired seeds, crash points, q levels, ρ levels, Poisson in ticks, cells/runs/executions, all killed, hours, one host, run unit, stratified run-clustered intervals | 06-eval:902–917 | `\NegOnlyCrashPoints`, `\NegOnlyCells`, `\NegOnlyRuns`, `\NegOnlyExecutions`, `\NegOnlyWallHours` | P58:16–37, 53, 62; P61:79, 355 |
| 23 | analysis committed before data; verdicts reproduced identically | 06-eval:917–921 | git `bb44175` | P58:1–4; P61:51–61 |
| 24 | verdict table, four rows, all NOT REFUTED | 06-eval:923–953 | `\NegOnlyHOne*`, `\NegOnlyHTwo*`, `\NegOnlyHTwoPrime*`, `\NegOnlyHThree*` | P61:273–307 |
| 25 | H1: 0 unsound over 180 runs with and without the foreign writer; rule of three per execution, not the unit | 06-eval:956–960 | `\NegOnlyHOneUnsound`, `\NegOnlyHOneRuns`, `\NegOnlyHOneRuleOfThree` | P61:274–275, 322 |
| 26 | nothing retries; unsound refutation = lost effect, would authorise a duplicate, no duplicate measured; H1 duplicates vacuous; operative criterion is 0 unsound at q = 0 | 06-eval:960–967 | `\NegOnlyHOneDup`, `\NegOnlyHOneUnsound` | P58:47–52; P61:326, 332 |
| 27 | 94 of 1 080 runs disagree; all arm N, q > 0, with unsound refutations; 223 in all; each a FAILED_CONFIRMED the ledger contradicts | 06-eval:969–972 | `\NegOnlyDisagreeRuns`, `\NegOnlyRuns`, `\NegOnlyDisagreeUnsound` | P61:137–148 |
| 28 | H2 share = oracle removable fraction to 3 decimals; most from the two pre-dispatch points | 06-eval:974–981 | `\NegOnlyHTwoShare*`, `\NegOnlyHTwoOracle` | P61:278–279, 323 |
| 29 | H2′ share fell, below bound (derived from removable_C, ρ, shortest window); H1 at both rates; foreign increment makes a1 > a0 → retained ambiguity; benefit cut, not soundness | 06-eval:981–987 | `\NegOnlyHTwoPrime*` | P61:294–299, 325; P58:104–119 |
| 30 | shares are design quantities | 06-eval:987–989 | — | P61:323, 334 |
| 31 | H3: 27 / 133, only where the effect could have been applied; earlier three points zero; S5 is a requirement | 06-eval:990–996 | `\NegOnlyHThreeUnsoundLow`/`High` | P61:301–306, 326 |
| 32 | arm C 0 duplicates in 36 cells; all 1 080 settled; tooling checks found no defect | 06-eval:998–1003 | `\NegOnlyArmCDup`, `\NegOnlyArmCCells`, `\NegOnlyRunsSettled` | P61:163–177, 313 |
| 33 | mock aggregate, S0/S1/S5 by construction, no production, S4 and read latency untested | 08-threats:92–98 | — | P61:322, 330, 336; P58:176–180 |
| 34 | q hits a0; declared before collection; safe direction; inert at ρ = 0; H3 at ρ = 0 for that reason | 08-threats:98–105 | — | P58:43–46 |
| 35 | non-delivery runs all at before_intent_write, the pre-registered exception | 08-threats:105–108 | — | P61:169–170, 177; P58:131–135 |
| 36 | one Poisson rate, per-resource; reduces benefit; bursty, other rates and global not in design | 08-threats:108–112 | — | P61:325, 333 |
| 37 | where not to use: N1 unsound on non-monotone or stale endpoints | 08-threats:431–436 | — | P57:69–71; P61:326 |
| 38 | App. J.1 full S0–S5 | appendix:703–734 | D38 | D38:56–79 |
| 39 | App. J.2 ordered rule; connector returns a raw value | appendix:736–755 | `connector_contract.py:314-372`; `intent_recovery.py` | D38:49–52 |
| 40 | App. J.3 proofs of Props 1/2; two consequences; paper proofs only | appendix:757–798 | D38 | D38:83–106, 169–209 |
| 41 | App. J.4 configurations: negative-only (foreign writers on, stale a0, misrouted a1), delta2, liveness w/o foreign writers, boundary four, no-barrier only breaks S3, three vacuity witnesses, not-modelled list | appendix:800–831 | numbers-n1.tex; cfg files | P57:40–58, 68–75, 94, 150–152, 184, 193 |
| 42 | App. J.5 full grid, run-level interleaving, no early stopping, no exclusions, the five deviations | appendix:833–855 | `\NegOnlyCrashPoints`, `\NegOnlyCells` | P58:23–57, 170–173 |
| 43 | refutation conditions; none met; ρ change interval below zero | appendix:856–870 | `\NegOnlyHTwoPrimeBound` | P58:82, 100–129; P61:273–307 |
| 44 | non-deciding predictions: interval overlap; after_response miss refuted soundly; others lower; H3 magnitudes lower; exploratory E3 | appendix:872–880 | — | P61:280–292, 307, 312 |
| 45 | tooling checks | appendix:882–887 | `\NegOnlyRunsSettled` | P61:163–177 |

## Raw outputs
**Grep pattern (steps 3 before/after):**
`grep -nE -i 'three (reconciliation |endpoint[- ]|capability |declared )?(capabilit|class|response)|three classes|three values|four[- ]class|four capability|with four values|three of the four' paper-icml/main.tex paper-icml/sections/*.tex paper-icml/appendix.tex`

**Prose scanner, final:**
```
prose numbers: 65 hit(s); 43 allowlisted, 22 baselined (report-only), 0 failing, 0 stale entr(ies)
$ uv run --frozen python scripts/check_prose_numbers.py --write-baseline
wrote 22 baseline entries to /home/demo_account/aep/paper-icml/prose-number-baseline.txt   (rc 0)
 paper-icml/prose-number-baseline.txt | 3 ---
```
(Before this phase: 68 hits, 43 allowlisted, 25 baselined.)

**Build, non-anonymous (gate lines):**
```
=== undefined references and citations (warnings, not errors) ===
  none
=== cross-references settled (no rerun request in the final log) ===
  settled after 3 pdflatex passes
Output written on main.pdf (42 pages
  PASS  main.pdf carries no repository path
  PASS  main.pdf carries no AI-tool language
prose numbers: 65 hit(s); 43 allowlisted, 22 baselined (report-only), 0 failing, 0 stale entr(ies)
build clean (main); artifacts promoted to /home/demo_account/aep/paper-icml/main.pdf.
rc=0
```
**Build, anonymous:**
```
=== undefined references and citations (warnings, not errors) ===
  none
Output written on main-anon.pdf (41 pages
  PASS  main-anon.pdf carries no repository path
  PASS  main-anon.pdf carries no AI-tool language
prose numbers: 65 hit(s); 43 allowlisted, 22 baselined (report-only), 0 failing, 0 stale entr(ies)
  PASS  anonymous PDF names nobody
build clean (main-anon); artifacts promoted to /home/demo_account/aep/paper-icml/main-anon.pdf.
rc=0
```
**Float placement, final main.pdf:** `p3 Table 1. p4 Table 2. p5 Table 3. p6 Table 4. p7 Table 5. p8 Figure 1. p9 Table 6. p9 Table 7. p13 Table 8. p14 Figure 2. p15 Table 9. p19 Table 10. p20 Table 11. p34 Table 12. p34 Figure 3. p35 Table 13. p35 Table 14. p39 Table 15.` (Before the `[tp]` fix: Tables 4–11 on p39–41.)

**Intermediate failure (fixed):** the first build stopped at `! Undefined control sequence. l.769 … \qed`. `amsthm` is not loaded, so `\qed` became `\hfill$\square$` (amssymb).

**Targeted tests:**
```
uv run --frozen pytest -q -ra tests/test_build_paper_safety.py tests/test_check_paper_numbers_icml.py \
  tests/test_check_prose_numbers.py tests/test_generated_caption_numbers.py tests/test_icml_anonymity.py \
  tests/test_no_ai_language.py tests/test_no_repo_paths.py tests/test_paper_tables.py \
  tests/test_paper_tables_n1.py tests/test_run_tlc_expectations.py
238 passed in 14.36s
```
**Full suite:**
```
$ uv run --frozen pytest -q -ra --strict-markers --junitxml=<scratch>/junit.xml --cov=aep_core \
    --cov-report=term-missing --cov-report=xml:<scratch>/coverage.xml --cov-fail-under=90
FAILED tests/test_b5_collect_contract.py::test_the_five_applicable_points_arm_five_distinct_positions
FAILED tests/test_b5_collect_contract.py::test_the_session_plan_records_the_point_each_cell_will_arm
FAILED tests/test_b5_collect_contract.py::test_the_recorded_crash_point_is_the_vocabulary_frozen_cells_use
FAILED tests/test_cumulative_counter.py::test_the_probe_detects_loss_when_it_is_injected
FAILED tests/test_cumulative_counter.py::test_sigkill_mid_flight_loses_nothing_and_double_counts_nothing
FAILED tests/test_scripted_plan_is_frozen.py::test_the_corpus_is_not_empty - ...
6 failed, 3101 passed, 37 skipped, 3 warnings in 93.73s (0:01:33)
TOTAL                                  2640    233    91%
Required test coverage of 90% reached. Total coverage: 91.17%
$ uv run --frozen pytest -q -ra tests/test_cumulative_counter.py
FAILED tests/test_cumulative_counter.py::test_sigkill_mid_flight_loses_nothing_and_double_counts_nothing
1 failed, 13 passed in 2.92s
```

**`git status --short` at the end:**
```
 M docs/42-icml-build.md
 M paper-icml/appendix.tex
 M paper-icml/main.tex
 M paper-icml/prose-number-baseline.txt
 M paper-icml/sections/01-introduction.tex
 M paper-icml/sections/03-model.tex
 M paper-icml/sections/04-protocol.tex
 M paper-icml/sections/06-evaluation.tex
 M paper-icml/sections/07-related.tex
 M paper-icml/sections/08-threats.tex
 M paper-icml/sections/09-artifact.tex
?? prompts/phase-70-icml-n1-prose-2026-12-16.md
?? reports/phase-report-63-n5-pilot-prediction-2026-12-16.md   (pre-existing, untouched)
?? reports/phase-report-70-icml-n1-prose-2026-12-16.md
```

## Environment
| item | value |
|---|---|
| host | WSL2, kernel 6.18.58.1-microsoft-standard-WSL2, `~/aep` |
| branch / HEAD | `phase-70-icml-n1-prose` / `b4e1798` |
| TeX | pdfLaTeX and BibTeX via `scripts/build_icml_paper.sh` (TEXINPUTS covers `paper-icml/` and `paper/`) |
| Python | `uv run --frozen` |
| Redis for the suite | containers `aep-phase2-redis72` and `aep-phase2-toxiproxy` were already running (healthy); none were started or stopped by this phase |
| scratch | `/tmp/claude-1000/s/683441863015/scratchpad/p70/` (before-copy of `paper-icml/`, build logs, scanner demo, page-measure script) |

## How the work was produced
- **Main thread only.** I wrote all the text edits, the measurements, the builds and the tests directly. No subagent was used: the task is manuscript prose bound to sources, and every claim had to be checked against the reports line by line.
- **Defects found and fixed during the phase:**
  - an undefined `\qed`;
  - floats displaced past the references;
  - three sentences tightened after re-reading against sources:
    - the stale/wrong-aggregate horn;
    - the H2′ bound's inputs;
    - "five deviations", not four.
