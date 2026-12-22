# Phase 90: the per-class characterization, corrected (2026-12-22)

Prompt: `prompts/phase-90-theorem-fix-2026-12-22.md`. Branch:
`phase-90-theorem-fix`, on top of `a26a886`. Nothing is staged or committed.

## 1. Result

All seven review findings hold against the source; none was rejected. The
phase-89 theorem is now Proposition 3, stated for reachable observations only.
The anonymous main text is 7.85 pages, the same as before. The readiness check
fails on 08a only (uncommitted tree).

## 2. The findings, checked against the source

| # | Holds | Evidence | Fix |
|---|---|---|---|
| 1 | yes | The old proof reached `a1 < a0` "with a compaction or rollback that violates S1", a key mismatch by "a misrouted read" (against S0), and positive-only `NOT_APPLIED` "only as a defect". | Part (b) covers reachable observations. A separate paragraph lists the unreachable ones, including `APPLIED` under negative-only and a missing baseline (against S3), as fail-closed handling, not part of maximality. |
| 2 | yes | `classify_readback` raises `ConnectorContractError` for `NO_READBACK`; the script returned a constant. | The script now runs the production `IntentRecoveryService.recover_intent` for this class (section 4). Text and docstring say so, and say that the classification function raises. |
| 3 | yes | The enumerators were written from the theorem's own assumptions. | Appendix and docstring: it tests the implementation against the stated model and is "no independent evidence for the proposition". |
| 4 | yes | "main theoretical contribution" in the appendix; "corollaries" in Section 4.3. | Both removed. Section 4.3, C2 and the appendix say that three classes follow largely from the class definitions and that the non-trivial case is Propositions 1 and 2. The abstract says "characterization proposition". |
| 5 | yes, and it was worse than stated | The contract permits `CONFLICT` but does not say which executions may return it. The evaluation's mock provider returns it only when more than one *applied* record matches (`experiments/mock_api/service.py`, `_readback_result`), so the old claim that both ground truths reach it does not hold there. | `CONFLICT` is defined, and treated as unspecified: escalated by design, with no maximality claim. |
| 6 | yes | Ordering "by inclusion of their decidable regions" across different evidence spaces. | Ordered by the set of verdicts each class can soundly reach: none, CONFIRMED only, REFUTED only, both. |
| 7 | yes | Only applied to not-applied was argued. | The claim covers the unresolved records recovery runs on, and gives both executions for each way such a record arises. |

On item 7, the runner and the recovery service write `FIRED_UNCONFIRMED` in more
ways than the old proof covered: after an exception, after a response with no
declared meaning, and when recovery claims a record or schedules a retry. The
proof sketch of Proposition 2 covers `ABOUT_TO_FIRE` and the exception case. The
new Step 1 supplies the rest, and says so. Proposition 2 itself is unchanged.

## 3. Proposition 3, as stated

For each capability class C, let A_C be AEP's recovery rule on C. Then:

* (a) A_C is sound.
* (b) For every *reachable* observation (R, E) on which A_C returns AMBIGUOUS,
  two executions that satisfy the assumptions of C produce (R, E), one with the
  call applied and one not. Hence no sound rule over the same evidence concludes
  on (R, E).

This is weaker than the phase-89 statement: it no longer covers `CONFLICT` or any
observation that breaks a contract or an assumption. It is a paper proof; nothing
is mechanized.

One related edit: the caption of `tab:capabilities` said only the negative-only
row "is a proposition". It now says only that row needs more than the class
definition.

## 4. The companion check

`scripts/check_capability_tightness.py` was rewritten.

| Class | Executions | Reachable obs. | Decidable | Ambiguous | Outside the model |
|---|---|---|---|---|---|
| AUTHORITATIVE | 4 | 3 | 2 | 1 | 1 |
| POSITIVE-ONLY | 3 | 2 | 1 | 1 | 2 |
| NEGATIVE-ONLY | 92 | 52 | 12 | 40 | 5 |
| NO-READBACK | 4 | 2 | 0 | 2 | 0 |

* The last column is checked for immediate escalation and nothing else.
* NO-READBACK runs `recover_intent` on both unresolved statuses. The store, lease
  and connector are in-memory stand-ins and the barrier is the repository's
  `FakeDurabilityBarrier`, so the Redis scripts are not exercised. A test removes
  the NO-READBACK branch from the service and confirms that the check fails.
* Seven deliberately wrong rules are each caught (four before). The new ones read
  a regression as a refutation, trust `NOT_APPLIED` from a positive-only
  endpoint, and read `CONFLICT` as applied.

What it does not show: anything about whether the proposition is true. If an
assumption is wrong, the enumeration is wrong in the same way and still passes.

## 5. The consistency gate

`scripts/check_icml_consistency.py` has a new group, "the characterization claims
no more than is proved". It rejects the removed wordings, requires the
qualifications, rejects unreachable observations inside the proof, and holds C2
and Section 4.3 to the same scope.

The rules were written and run before any paper text was edited, and gave 29
problems. One rule was then tightened: it had accepted the two record statuses
anywhere in the block, and now looks inside the proof. The final rules, run on
the text of `a26a886`:

```
  PASS  scoped claims
  PASS  tightness claims as wide as Proposition 2
  PASS  per-class characterization names every capability the enum declares
  FAIL  the characterization claims no more than is proved
        abstract: 'characterization theorem': the per-class characterization is a proposition, not a theorem
        sections/01-introduction.tex: 'characterization theorem': the per-class characterization is a proposition, not a theorem
        sections/01-introduction.tex: maximality without 'reachable': '\\item[\\textbf{C2}] The protocol and its four-class capability lattice, with a per-class ch'
        sections/04-protocol.tex: 'textbf{Theorem': the per-class characterization is a proposition, not a theorem
        sections/04-protocol.tex: 'corollaries': the other three classes follow from the class definitions, not from Propositions 1 and 2
        sections/04-protocol.tex: maximality without 'reachable': "For each of the four capability classes, AEP's recovery rule is sound, and its decidable r"
        appendix.tex: 'characterization theorem': the per-class characterization is a proposition, not a theorem
        appendix.tex: 'paragraph{Theorem': the per-class characterization is a proposition, not a theorem
        appendix.tex: 'main theoretical contribution': the characterization is not the main theoretical contribution
        appendix.tex: 'by decidable region': the classes read different evidence; order them by the verdicts each can soundly reach
        appendix.tex: 'inclusion of their decidable regions': the classes read different evidence; order them by the verdicts each can soundly reach
        appendix.tex: 'corroboration failure': the connector contract does not say which executions return CONFLICT
        appendix.tex: 'imports the production classification function directly': the classification function raises for NO-READBACK; say what is run
        appendix.tex: 'never a copy': the classification function raises for NO-READBACK; say what is run
        supp:theorem: the statement is not headed 'Proposition 3'
        supp:theorem: part (b) does not quantify over reachable observations
        supp:theorem: it does not say that three classes follow from their definitions
        supp:theorem: the fail-closed cases have no paragraph of their own
        supp:theorem: fail-closed handling is not separated from maximality
        supp:theorem: CONFLICT is used without a definition
        supp:theorem: the ordering is not defined by sets of verdicts
        supp:theorem: it does not say the brute force is no independent evidence
        supp:theorem: it does not say the classification function raises for NO-READBACK
        supp:theorem: the proof uses an unreachable observation: 'only as a defect'
        supp:theorem: the proof gives no pair of executions for the record '\\textsc{about-to-fire}: the worker'
        supp:theorem: the proof gives no pair of executions for the record '\\textsc{fired-unconfirmed}, written by the worker'
        supp:theorem: the proof gives no pair of executions for the record '\\textsc{fired-unconfirmed}, written by recovery'
        contribution C2: the characterization is stated without 'reachable'
        contribution C2: the characterization is stated without 'class definitions'
        Section 4.3: the characterization is stated without 'reachable'
        Section 4.3: the characterization is stated without 'class definitions'
  PASS  pointers reach what they promise
  PASS  counts and tables agree with formal/configs
icml consistency: 31 problem(s), 19 pointer(s) followed
```

On the new text: 0 problems. The tests put 21 defects back one at a time and
require the matching complaint; a further test fails if a wording rule is added
without one.

The gate matches wordings. It stops these overclaims from returning in these or
close forms; it cannot tell whether a new sentence overclaims.

## 6. Builds and checks

| Item | Result |
|---|---|
| `build_icml_paper.sh --anonymous` | all gates pass; main text 7.85 pages (7.85 before), 48 in total (47 before) |
| `build_icml_paper.sh` | all gates pass; main text 7.91 pages |
| Overleaf bundle | compile check passes, text identical to `main-anon.pdf`; sha256 `2c0bcbd59ad9bab5db864e7ff025233e792042302fbe9af617d134a7fec13a79` |
| Anonymous supplement | 400 files, 0 identifier hits; the companion check also passes from the unpacked zip; sha256 `6e566b6ab2c5ee55540259aa526bccf2f7fbee83181dbcd5c17748cfad944ebe` |
| Affected tests | 755 passed (25 test files) |
| `check_icml_submission_ready.sh` | 23 pass, 1 fail: 08a, uncommitted tree |

The full test suite was not run.

## 7. For the author

* **Abstract.** It says "with a per-class characterization proposition" and does
  not say where the non-trivial content lies. A version that did pushed the
  abstract into the second column, the layout that broke the OpenReview metadata
  check in phase 89, and took the main text to 7.95 pages. C2 and Section 4.3
  carry the qualification.
* **Label.** `supp:theorem` keeps its name; it is not visible in the PDF.
* **Phase-89 report.** Left as written. Its sections 2, 3 and 5 are superseded by
  this one.

## 8. Changed files

* Paper: `paper-icml/main.tex`, `paper-icml/appendix.tex`,
  `paper-icml/sections/01-introduction.tex`,
  `paper-icml/sections/04-protocol.tex`
* Scripts: `scripts/check_capability_tightness.py`,
  `scripts/check_icml_consistency.py`; labels and comments only in
  `scripts/build_icml_paper.sh` and `scripts/check_icml_submission_ready.sh`
* Tests: `tests/test_check_capability_tightness.py`,
  `tests/test_check_icml_consistency.py`
* Docs: `docs/42-icml-build.md` (new section 23, a pointer in section 22)
* Rebuilt: `overleaf-icml.zip`, `overleaf-icml/`
* New: the prompt and this report

`aep_core/`, `experiments/`, `formal/` and `paper/generated/` are unchanged, and
so is `reports/phase-report-63-n5-pilot-prediction-2026-12-16.md`. No API call was
made and no git write command was run.
