# Phase 93: framing and readability of the main text (2026-12-22)

Prompt: `prompts/phase-93-framing-2026-12-22.md`. Branch: `phase-93-framing`, on
top of `514bbfb`. Nothing is staged or committed.

## 1. Result

* The abstract and introduction open on tool calls by learned agents. Both say
  that our callers are scripted and that no agent behavior is measured.
* C1 to C4 are one checkable result each. C1 is marked as the central one.
* Section 2 is one self-contained trace of a killed card charge.
* **All ten dashed cells of Table 2 are filled**, each from a quoted sentence of the
  cited work, so no row moved to the appendix.
* Main text: **7.96 pages** anonymous, 8.00 non-anonymous (no room left there).
* The readiness check fails on 08a only.

**Please look at three things:** the closest prior work to our declared ambiguity
(Section 5.3), an appendix claim I had to correct (Section 5.2), and what C4 now
says about pre-registration (Section 3).

## 2. Abstract, old and new

The new one is a single paragraph, which is the ICML style.

| Old (228 words) | New (255 words) |
|---|---|
| Enterprise APIs for payments, messaging and ledgers are often non-idempotent, accept no idempotency key, and cannot be queried afterwards to decide whether a mutation was applied. | Learned agents and ML-driven automation act through tool calls, and the APIs they call, for payments, messaging or ledgers, are often non-idempotent, accept no idempotency key, and cannot be queried to learn whether a call was applied. |
| An automated caller that crashes around such a call has no safe option: retrying risks an unobserved second effect; not retrying leaves a real effect no record accounts for. | A caller that crashes around such a call has no safe option: retrying risks an unobserved second effect; not retrying can leave a real effect no record accounts for. |
| We argue this is a three-way trade whose third corner a protocol must make reachable: silent failure converted into *declared, durable, bounded ambiguity* an operator can act on. | We present AEP, a fail-closed protocol that makes a third outcome reachable: *declared, durable, bounded ambiguity* an operator can act on. |
| We present AEP, a fail-closed protocol in which every external effect is preceded by a durably acknowledged write-ahead intent, every state write is fenced by lock ownership and an expected-version compare-and-swap in one atomic script, and every unresolvable outcome escalates. | AEP writes a durably acknowledged intent before every external effect, fences every state write by lock ownership and an expected version, and escalates every outcome it cannot resolve. |
| AEP classifies outcomes against a four-class endpoint-capability lattice (AUTHORITATIVE, POSITIVE-ONLY, NEGATIVE-ONLY-READBACK, NO-READBACK), with a per-class characterization proposition. | What recovery may conclude depends on what the endpoint can be asked; we give a per-class characterization proposition for four capability classes, one of them new: an endpoint that exposes only a monotone aggregate, which under stated assumptions can refute a call but never confirm it. |
| The mechanism is machine-checked in TLA+ and evaluated on mock endpoints under process kills across six crash points. | The protocol is machine-checked in TLA+ and evaluated on mock endpoints under process kills at six crash points. |
| (nothing) | **This evaluation uses scripted callers, not learned agents, and measures no agent behavior.** |
| The headline result separates two claims usually sold as one. | The central result separates two claims usually sold as one. |
| *Detection* (no undetected duplicate and no lost effect, leaving only declared ambiguity) comes from the pre-dispatch record and a transition table that forbids re-entry, not from the durability barrier, for every fault that leaves the record readable. | (unchanged) |
| *Prevention* is the barrier's, against a narrower fault than it appears. | (unchanged) |
| Detection's cost is therefore a deployment choice. | (cut for space) |
| No production deployment is claimed. | (unchanged) |

The text says "learned agents" because `check_no_ai_language.py` forbids "LLM"
outside cited titles.

## 3. Introduction and contributions

* "This is a systems fact, not a learning problem" is deleted.
* The two agent studies are cited as motivation, without percentages. I checked
  both claims in the full texts: "the contract explains 81% of the variance" (Li)
  and "Two thirds of the harmful recoveries duplicate an effect" (Trofimov and
  Novikov).

| | Result | Where a reviewer checks it |
|---|---|---|
| **C1, central** | Detection comes from the record and no re-entry; prevention from the barrier, and it is partial | Section 6.3 |
| C2 | Propositions 1 and 2; the other three classes follow largely from definitions | Section 4.3 |
| C3 | TLA+: configurations that hold, and those built to fail | Section 4.5 |
| C4 | The pre-registered experiment on the new class, with the stale-read failures | Section 6.6 |

**A correction inside C4.** The old C4 called the whole evaluation pre-registered.
Only the experiment on the new class is, plus some cells and bounds elsewhere.
Appendix N says of the crash matrix: "We do not call it a pre-registration". C4 now
says that the matrix behind C1's detection counts was not pre-registered.

"N1" is gone from the main text. The appendix defines it where it describes the
experiment.

## 4. Section 2

One crash: the provider applies the charge and the worker dies before recording
it. The harness's step is a card charge, so this is the measured case. I checked
each outcome against the frozen matrix at `after_response_before_resolution`
(counts of 30, over three endpoint classes):

| Policy | What the text says | Frozen counts |
|---|---|---|
| B0, B1, B2 | charges twice | 26 to 30 duplicates |
| B4 | charges twice | 29 to 30 duplicates |
| B4b | records a failure for a charge that exists | 26 to 30 lost effects |
| AEP, lookup finds the charge | confirmed | 0 ambiguous (authoritative), 1 (positive-only) |
| AEP, no read-back | declared ambiguous | 30 ambiguous |

The section prints no numbers.

## 5. Table 2

### 5.1 Sources

**Could read (7 of 7, full text available):** Olive (OSDI 2016), Sovereign Execution
Broker (2606.20520v2), LogAct (2604.07988v1), Li (2609.29095v1), Trofimov and Novikov
(2611.31554v1), Khan (2608.03836v3), and Verified Tool Calls (2608.02645v1) for its
printed cells. **Could not read:** none.

**How far I read.** Trofimov and Novikov: all of it. Broker and LogAct: nearly all,
up to the closing sections. Li: up to the experimental setup, not the detailed
results. Olive, Khan and Verified Tool Calls: the sections that bear on the cells.
I searched the rest by keyword. I did not look for Khan's separate supplement.

Every quotation below was matched by script against the downloaded PDF.

| Work, column | Cell | Supporting sentence |
|---|---|---|
| Olive, evidence | latency, code size | "our performance metric is the latency of storage operations"; "We use lines of code as a proxy for code complexity" |
| Broker, endpoint | token or lookup | "the broker queries the target API using the idempotency token to determine if the mutation occurred"; "Where target APIs do not expose reliable idempotency or lookup mechanisms, SEB conservatively treats the certificate as consumed and requires re-admission through SAB" |
| Broker, evidence | simulated crashes | "We simulated broker crashes during execution"; "We evaluate the prototype on AWS and Kubernetes clusters" |
| LogAct, endpoint | fenced or idempotent | "a new Executor has to either fence the old one away from surrounding services, or alternatively intentions have to rely on idempotent or transactional APIs that can tolerate duplicate invocations" |
| LogAct, if unknown | agent may redo | "responds with new intentions to examine the bus, inspect the environment, and potentially undo/redo actions" |
| LogAct, evidence | benchmark, one kill | "we used the AgentDojo benchmark"; "processes ∼1200 folders over 155s before being killed" |
| Li, endpoint | keys on some writes | "In the native contract (Table 1) only billing and one social platform accept idempotency keys" |
| Trofimov and Novikov, endpoint | state snapshots | "Measuring this harm requires recorded executions and the state of the service before and after the recovery" |
| Khan, endpoint | key, if reply lost | "an effect that commits while its acknowledgment is lost counts as fired, and the retry discipline for lost acknowledgments is the idempotency-key composition of Remark 4" |
| Khan, if unknown | counted as fired | the same sentence |

**Three cells are my interpretation.** The Trofimov and Novikov cell and both Khan
cells describe what the study's method or contract relies on, not a service
requirement. The caption now says so for that block's second column.

### 5.2 An appendix claim corrected

Appendix O said that AEP addresses "the case beneath" Li's study. That was too
strong: the study also tests writes without a key, and "one platform has no listing
endpoint, so its writes cannot be verified". The paragraph now says this and claims
only our question about that case.

### 5.3 Closest prior work to declared ambiguity

Li concludes that for such a write the caller "can at best decline to act
(escalate, or report the operation as uncertain)", and one of its guards adds "an
annotation telling the model that an outcome is unknown". Its advice to harness
builders is "to remember writes whose outcome is unknown, and to refuse to repeat
unverifiable ones", which is close to our record and no-re-entry rule. A reviewer may
raise it. Appendix O now reports the first point only. I left Li's printed cell, "keys reduce
duplicates", because it is true, but **"escalate or report uncertain" would answer
the column better. Your decision.**

Reading and a keyword search found no typed, durable *unknown* record in the Broker,
LogAct or Khan. The paper does not claim that none exists.

The eight cells that phase 92 printed from abstracts agree with what I read.

## 6. What moved or was cut

* The one-line meaning of S0 to S5 moved from the introduction to Section 3.3.
* Cut as repetition: a second statement of the zero counts and of the headline
  (Section 6.3), "the literature usually treats them as one" (it had no source),
  "not a defect that better engineering would remove" (Section 6.2), and the
  heading of "Scope and limits", which is now a paragraph.
* No proposition, limitation or scope statement was cut. Pointers to the appendix
  went from 48 to 46.

## 7. Gates

New rules, each shown failing on a broken copy:

| Rule | Where |
|---|---|
| Abstract and introduction must each say "scripted callers, not learned agents" and "measures no agent behavior" | `check_icml_consistency.py` |
| No clause may read as if agents were evaluated here; a denial or a citation does not excuse a claim about us | same |
| No "N1"-style name in the main text | same |
| A table row with two or more dashes fails; the caption explains a dash only while one is printed | same |
| Figures 1 and 2 and Tables 1 and 2 must be on pages 1 to 8 | `check_icml_figure_layout.py` |

The last rule closes a hole I ran into: a draft put Table 2 on page 9 while the page
gate reported 7.84 pages, because that gate looks only at the heading that ends the
body.

The agent rule matches words, not meaning. An unusual phrasing could pass it.

## 8. Builds and tests

| Item | Result |
|---|---|
| `build_icml_paper.sh --anonymous` | all gates pass; 7.96 pages, 50 in total |
| `build_icml_paper.sh` | all gates pass; 8.00 pages |
| OpenReview abstract check | pass; first sentence 235 of 250 characters |
| Overleaf bundle | text identical to `main-anon.pdf`; sha256 `d29d45ac3a11ccaa7a9b73e439dc7d7690b8b336516ea1525e574ada99960fe3` |
| Anonymous supplement | `.scratch/phase-93/supplement.zip`, built with `--include-working-tree`: 407 files, no identifier found; sha256 `128e2da48bbe6df81a6f6f8a04310101019bf2868a139c455542d498b239487c` |
| `check_icml_submission_ready.sh` | only 08a fails (uncommitted tree) |
| All of `tests/` | 2,866 passed, 5 failed, 12 skipped |

Of the five failures, one was a test that edited the old abstract's first words; it
is fixed and passes. The other four are known since phase 76: three in
`test_b5_collect_contract.py` and `test_the_corpus_is_not_empty`. After that fix
I re-ran the paper-related files (794 passed), not the full suite.

Version B (`\agentstudytrue`) still compiles, but Table 2 then lands on page 9, so
it would need cuts.

## 9. Title

Kept. Alternatives, not applied:

1. *After an Ambiguous Tool Call: Declared Ambiguity for Non-Idempotent APIs*
2. *What Can a Caller Conclude After an Ambiguous Tool Call?*
3. *Declared Ambiguity: Fail-Closed Tool Calls Without Idempotency Keys*

The first two fit the new opening better. They also raise the expectation of an
agent study, which is why I would keep the current title.

## 10. For you to do

1. Decide on Li's cell (Section 5.3).
2. Read the three interpreted cells (Section 5.1).
3. Commit, then rebuild the supplement without `--include-working-tree`.

## 11. Files

* Paper: `paper-icml/main.tex`, `appendix.tex`, sections 01, 02, 03, 04, 06, 07, 08
* Scripts: `check_icml_consistency.py`, `check_icml_figure_layout.py`
* Tests: `test_check_icml_consistency.py`, `test_check_icml_figure_layout.py`,
  `test_make_openreview_metadata.py`
* Docs: `docs/42-icml-build.md` (section 26), `docs/44-icml-submission-checklist.md`
  (two stale counts)
* Rebuilt: `overleaf-icml/`, `overleaf-icml.zip`
* New: the prompt and this report

`paper/`, `experiments/`, `aep_core/` and `formal/` are unchanged, and so is
`reports/phase-report-63-n5-pilot-prediction-2026-12-16.md`. No model API was
called and no git write command was run. The cited papers were downloaded to a
scratch directory outside the repository.
