# Phase 110: answer to an external AI review, and the AI Disclosure Statement (2026-12-29)

**Most of the review was right, and the paper is corrected.** Both PDFs build. Main text is 7.97
pages (anonymous) and 8.00 (named), limit 8; fonts and margins of the text are unchanged. No
experiment was run. Nothing is committed.

**Needs the author:**

1. **Confirm the disclosure** (Section 3). ICML may desk-reject for a wrong one.
2. **Bernstein, Hsu and Mann (1990) was not read**, so it is not cited (Section 2, point 5).
3. **The old IEEE paper has two of the same errors**, not changed here (Section 4).

## 1. The corrections that matter most

| Before | Now |
|---|---|
| Arm N "removed a share of 0.351 / 0.136 of the declared ambiguity" | The ambiguity rate fell from 0.690 to 0.339, and from 0.701 to 0.566 with foreign writers. The values 0.351 and 0.136 are those falls |
| 0 unsound refutations in 180 runs, bound 0.017 per run | Only 83 runs (616 executions) could have shown one: bound 0.036 per run, 0.0049 per execution |
| Zero-count bound 4.77%, called "finite-sample" | 5.40%, the exact binomial bound |
| AEP-full 1.25% ambiguous on AUTH and POS-ONLY, against B4c's 57.92% | The same, plus: this covers four of six crash points; over all six AEP-full is at 17.5% |
| Lost effects of B0, B1, B2 and B4 shown as "---" in Table 8 | "rarely": 5, 2, 2 and 4 events, all in executions that also duplicated |

## 2. Verdict on every point

### Point 1. The RQ5 "share"
**Right.** The registration defines it as "arm C's declared-ambiguity rate minus arm N's", so the
data and registered values stand and only our gloss was wrong. As shares of arm C's ambiguity they
would be about 0.51 and 0.19. Fixed in C4, Section 6.6, the appendix, Figure 6 and Table 24.
The benefit-law value 0.381 is a true share and did not change.

### Point 2. Claims

| Claim | Verdict | Change |
|---|---|---|
| "also holds without the barrier" | Right | Limited to the matrix; B3 was not in the later session |
| AEP needs "nothing" | Right for Table 2 | Now "a true declared class". Table 4's "no" is right by its column definition; its caption now lists what AEP needs |
| `always` "costs nothing" | Right | "Cannot be told from zero"; `always` has a price our workload is too light to show |
| "effects prevented" | Right | "Fewer applied calls" |
| H1 bound | Right | See Section 1. The registered 3/1,800 stays in the appendix. The new count is marked post hoc |
| Proposition 1 and S3 | Right | The proof uses only that a0 is read before the call. The paper says so; the proposition's words are unchanged |
| 4.77% "finite-sample" | Right | It is a Wilson approximation, too low here. Replaced by the exact bound |
| "cannot be queried" | Right for the abstract and introduction | Reworded to fit four classes. Kept for NO-READBACK, where it is correct |

### Point 3. Disclosures in the main text
All four are **right** and added.

- **Four crash points.** At the two left out, AEP-full declared 60 of 60 ambiguous on POS-ONLY,
  60 of 60 on NONE and 0 on AUTH (Section 6.2.1).
- **Re-run rule.** Changed "after seeing completion in the earlier data" (Section 6.2.1).
- **Authorization key.** Recovery never reads it, and it normally expires first. At
  `after_intent_before_barrier` its absence would settle the case, so those 60 ambiguous
  executions are the protocol's (Section 6.2, Appendix C). At `after_barrier_before_dispatch` it
  would not help, so the reviewer's point does not extend there.
- **Record loss.** Registered after a stopped collection had shown 3 of 4 B3 and 0 of 10 AEP-full
  executions losing an effect (Section 6.3.2).

### Point 4. Inconsistencies

| Item | Verdict | Change |
|---|---|---|
| B0, B4 lost-effect rates | Both correct, different pooling | Appendix E keeps the registered 0.0111 and 0.0074, says why, and adds 0.0139 and 0.0089 on Table 1's basis |
| Dashes in Table 8 | Right | See Section 1 |
| Defect direction | Appendix M was wrong | Two defects favored a baseline, not AEP (phase 2B report) |
| Appendix D against Q | Right | The first session is the original; four later sessions repeat it |
| Fault list, N.1 | Right | Record loss added: six regimes |
| 4.01 s against 4,004.9 ms | Both correct | Fifteen-run and three-run cells; the text now says which |
| References to missing content | Right | Fixed in A, D, K.1, N and P |

### Point 5. Related work

| Source | Read | Result |
|---|---|---|
| Bernstein, Hsu, Mann 1990 | **No** | See below |
| Agent libOS (v3) | Full text | Cited in Section 7 and Appendix O |
| Evidence-Guided Recovery (v1) | Full text | Cited in Section 7 and Appendix O |
| "Did It Happen?" (v1) | Full text | Cited in Appendix O |
| RIFL (SOSP 2015) | Full text | Cited in Appendix O |
| Li 2026 | Full text | Reviewer right: fewer duplicates without read-back. In Section 7, without its numbers |
| Wang 2026 | Full text | Reviewer right. The limit is in Section 7; Proposition 2 is presented as a case of that kind |

**Bernstein et al.:** ACM, Microsoft and HP refused or timed out, and a search of web archives was
blocked by the permission check, so I stopped. Only the abstract was available, and it does not
mention saved device state. The novelty claim is narrowed anyway: testing an effect against saved
state "is not new", and we claim only the opaque aggregate that foreign writers also move. If you
read the paper and it says what the reviewer states, cite it beside the XRP Ledger sentence in Section 7.

### Point 6. Format

- **URLs:** four crossed the column edge, one of them the page edge. They now break at hyphens.
- **Figure 6 caption:** build note removed.
- **Spelling:** American throughout, including "authorise a duplicate" (a project phrase, not a
  registered one).
- **Crash-point names:** whole in Table 9. Figure 2, Table 3 and some running text still break
  them, at an underscore only; Table 3 is generated and shared with the IEEE paper.
- **Fonts:** all Type 1 now. Four figures were redrawn from unchanged data files.
- **Sentences:** simplified in Sections 1, 3, 4, 6, 7 and 9. Some detail was cut from the main text
  to make room, including B3's completion in the matrix, which is now in Appendix N.7.

## 3. The AI Disclosure Statement

The policy page was read on 2026-12-29. The statement follows the Impact Statement in both PDFs and
is not counted. Full text:

> We used generative AI tools in every part of this work, under our direction. No AI system is an
> author, and we take full responsibility for the content.
>
> **Tools.** Anthropic's Claude, as a chat assistant and as the coding agent Claude Code, and
> OpenAI's Codex. For Claude Code our repository records Claude Opus 5, Opus 5.5 and, for the last
> revision, Opus 5.6, and Claude Opus 4.7, Sonnet 4.6 and Haiku 4.5 in the configuration of its
> subagents. This record is incomplete and does not say which model wrote which part. We did not
> record the models behind Codex, the chat assistant or the simulated reviews below.
>
> **Uses.** The chat assistant was used for ideas, literature search, the direction of the
> experiments, checking results, and drafting the prompts that directed the coding agents. Those
> agents wrote most of the protocol code, the fault-injection harness, the analysis code, the tests
> and the formal model. They also drafted the experiment designs and pre-registrations, the
> propositions and their proofs, the interpretation of results, the summaries of related work, the
> figures and tables, and the text of this paper, and they ran experiments and analyses. AI models
> also wrote simulated reviews of the paper, and we revised it in response.
>
> **Checks.** Measurements come from executed runs, not from model output. Scripts generate the
> reported numbers from the archived data, and separate scripts recount the main results from raw
> records. Automated tests cover the code, and a model checker checks the formal model within finite
> bounds. For the later experiments, predictions were committed before the data. AI tools wrote most
> of these checks too, so they are not independent of the tools. The proofs are not machine-checked.
>
> **AI as an object of study.** One experiment puts two language models in the caller's place
> (Section R). It supports no claim in this paper. No other reported result uses a language model.

**The author must confirm:**

1. "Under our direction", and that you accept full responsibility.
2. "Wrote most of" the code, tests and formal model. The record shows assistance everywhere and
   gives no proportion.
3. The chat assistant's uses. They come only from your prompt.
4. That the models behind Codex, the chat assistant and the simulated reviews are unknown. If you
   know them, name them.
5. That no other AI tool was used.
6. **What you checked yourself.** The record shows decisions by you, but no check by a person of the
   proofs, citations or code, so the statement claims none. If you made such checks, add them.

**Where the model names come from**

| Name | Source |
|---|---|
| Opus 5 | 456 of 548 commits up to the tag `pre-squash-history`, which is in this clone but not on GitHub |
| Opus 5.5 | 3 of 155 commits on the current branch; the other 152 carry no trailer |
| Opus 5.6 | This session; recorded only in this report until you commit |
| Opus 4.7, Sonnet 4.6, Haiku 4.5 | `.claude/agents/` |

**The exemption** is off unless `--disclosure-section` is given, which only the ICML build does. It
covers the text between the section's heading and "References". It fails if the section is missing,
repeated, unclosed, over 4,000 characters or contains a float. Tests cover each case. This replaces,
for the ICML paper only, the supervisor's 2026-09-25 rule that the paper names no AI tool.

## 4. Flagged, not changed

- **IEEE paper:** `paper/sections/05-implementation.tex:43` has the wrong defect direction. The
  4.77% bound is used as a guarantee in `06-evaluation.tex:435`, `07-related.tex:217` and
  `supplementary.tex:605`.
- **Registered sentences:** none was found to be wrong, and none was changed.

## 5. Checks

| Check | Result |
|---|---|
| ICML builds, both | Clean, every build gate passes |
| Submission check | 23 pass, 1 fail: uncommitted changes (expected) |
| Full test suite | 3,986 pass, 42 skipped, 5 fail: the same five as in phase 109 (four in `test_b5_collect_contract.py` and `test_scripted_plan_is_frozen.py`, one flaky in `test_cumulative_counter.py`) |
| `check_paper_numbers.py` | 37 pass, 4 fail: IEEE PDFs older than their sources, as before |
| `check_prereg_order.py` | Fails on the phase 63 file, as before |
| Overleaf copy | Rebuilt, matches the anonymous PDF |
| Pages viewed | 1 to 9, 13, 20, 26, 33, 47, 51 (anonymous); not the other appendix pages |

**One gate constant changed.** `FIG2_INK` in the figure-layout gate describes how tall the letters
are in Figure 2. I measured it again for the new font; its thresholds are the same. The gate also now
ignores a margin line number joined to a caption.

**The supplement must be rebuilt after the commit**: it is made from HEAD, so it does not yet have
the new files.

New: `scripts/count_n1_exposure.py`, `reports/n1-exposure-count-2026-12-29.json`,
`tests/test_phase110_review.py`. `paper/generated/numbers-n1.tex` was regenerated, with additions
only. Files under `experiments/results/` and `reports/raw/` and the phase 63 file are unchanged.
