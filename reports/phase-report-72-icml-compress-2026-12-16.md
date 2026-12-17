# Phase 72 (ICML-6): the ICML main text compressed to 8 pages

Prompt: `prompts/phase-72-icml-compress-2026-12-16.md` (saved verbatim; `<N>` = 72).
Branch `phase-72-icml-compress`. No git write command was run; everything is uncommitted.

**Summary**
- **Page gate:** `scripts/check_icml_pages.py`, wired into `scripts/build_icml_paper.sh` on both builds. It fails on the pre-phase PDF (29.75 pages) and passes after the move: **7.89 pages** in the normal build, **7.85 pages** in the anonymous build.
- **Moved, not deleted.** Every label of the pre-phase build still resolves (59 → 123 labels, 0 missing). Every data number of the pre-phase body is still in the PDF; the only 15 "absent" tokens are section numbers of renumbered headings and cross-references. A word-level diff of the sources finds 17 tokens gone, and every one comes from a listed rewrite.
- **Normal build:** exit 0, every gate passes.
- **BLOCKED: the anonymous build exits 1.** Every gate passes except the repository-path gate. It flags the citation URL `https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/`, because in the new anonymous layout pdftotext puts a line from the other column between the URL's two halves. The gate script is outside this phase's scope and was not changed. As a result `paper-icml/main-anon.pdf` is still the pre-phase file, and the full suite has one failure that is mine: `test_real_anonymous_build_names_nobody`.
- **Prose-number baseline: 9 → 9.** The entries were re-keyed to `appendix.tex` by a new relocate mode, which proves the literals are unchanged and refuses when one is added (shown). The 52 hits are unchanged.
- **Tests:** targeted 291 passed, 1 failed (the anonymous build above). Full suite with the CI flags: 5 failed (4 known plus the one above), 3156 passed, 37 skipped (the same 37 as phase 71), coverage 91.17 %.

## Asked
Compress the ICML main text to at most 8 pages by moving material to the appendix with pointers. Add a page-count gate first and show it failing. Map the docs/41 budget to the files. Keep the required limits in the body. Keep the 2026-09-15 archive-extension claims in the appendix only, unchanged. Leave a short related-work body. Re-key the prose-number baseline without letting it grow. Build both versions plus Version B. Prove that nothing disappeared. Run the tests.

## Done

### Step 2: the page gate (before any compression)
**What counts.** docs/41 §1 row F1 (from the CfP and the Author Instructions): the main body is limited to 8 pages. References, appendix, impact statement and AI disclosure are uncounted. In `main.tex` the bibliography sits immediately before `% ICML-APPENDIX-STARTS-HERE`, so the counted text is everything before the **References heading**.

**How the gate measures it** (`scripts/check_icml_pages.py`):
- It reads the built PDF with `pdftotext -bbox-layout`.
- It drops the running header, the page number and the review-mode margin line numbers.
- It finds the first line reading exactly `References` at a column's left edge.
- It computes `(page-1) + 0.5·column + 0.5·f`. Here `f` is how far down the column's text area the heading starts, and it is 0 when nothing precedes the heading in its column.
- It fails above 8 pages, and it fails closed when there is no heading or no pdftotext.
- `--sections` prints each section's start and length.

**Wiring.** The gate runs in `build_icml_paper.sh` on both builds.

**Shown failing on the current PDF before any edit** (`raw/page-gate-before-*.txt`):
- normal: `References heading on page 30 (right column); main text before the references: 29.75 pages`, `FAIL`, rc 1;
- anonymous: `29.70 pages`, `FAIL`, rc 1;
- the full build on the unedited tree: `DO NOT SUBMIT: 1 check(s) failed`, rc 1. Only the page gate failed.

**Tests** (`tests/test_check_icml_pages.py`, 14). The failing branches are driven on synthetic bbox XML:
- references on page 30 → fail;
- one body line above the heading on page 9 → fail;
- a tighter `--max-pages` → fail;
- no heading → fail;
- missing PDF → fail;
- "References" inside a sentence or indented → not the heading;
- margin line numbers merged into a line → ignored;
- heading at the top of page 9 → exactly 8.0.

**One fix during the phase.** The final layout put References at the very top of page 9. The first version of the gate measured that as 8.0008 and failed it, because a heading's box starts a little below the text top. The zero-fraction rule fixes that, and two tests cover it: the case that passes and the case one line away that fails. The final layout no longer sits on that edge (7.89).

### Step 3: budget mapping (targets set before editing)
| docs/41 Version A row | budget | file(s) | target set before editing | measured after (normal) |
|---|---|---|---|---|
| (title + abstract: not in the docs/41 budget; abstract out of scope) | — | `main.tex` | unchanged, ≈0.6 | 0.50 |
| 1 Introduction + contributions | 1.00 | `01-introduction.tex` | 1.00, unchanged | 1.10* |
| (no row; docs/41 folds §2 into "Problem model") | — | `02-motivating.tex` | ≤0.35 | 0.18 |
| 2 Problem model | 0.75 | `03-model.tex` (incl. the N1 aggregate definition, part of row 4) | ≈0.75–0.9 | 0.95 |
| 3 Protocol, plus the stated Propositions 1–2 of row 4 | 1.00 (+≈0.25) | `04-protocol.tex` | ≈1.25 | 1.11 |
| 4 N1 (1.50) | 1.50 | split: model §3.3 + protocol §4.3 + evaluation RQ5 | (inside the three rows) | — |
| 5 Experimental design + 6 Results + N1 results | 0.50 + 2.00 (+≈0.9) | `06-evaluation.tex` | ≈2.9 | 2.93 |
| (no row) | — | `05-implementation.tex` | ≤0.12 | 0.10 |
| 7 Related work | 0.50 | `07-related.tex` | ≤0.50 | 0.25 |
| (CC11: artifact goes to the appendix) | — | `09-artifact.tex` | ≤0.15 (availability + DOI pointer) | 0.16 |
| 8 Limitations + "where not to use" | 0.75 | `08-threats.tex` | ≤0.75 | 0.62 |
| **total before References** | **8.00** | | | **7.89** |

\* The introduction file is unchanged. Its measured span includes Table 1 (capabilities), which LaTeX floats onto pages 1–2. The span is also measured from 0.50 rather than 0.60 because the zero-fraction rule now places a heading at a column top at exactly that column's start. Lengths that include floats are good to about ±0.1 page.

**Honest notes on the mapping:**
- docs/41's 8.00 does not include the title/abstract (≈0.6), Motivating, Implementation or Artifact. My first targets therefore added up to more than 8, and Evaluation and Protocol were cut further than first planned. The table shows the targets as I set them in my working plan.
- The targets were not written into this report file before editing. The report was written at the end.

### Step 4: compression, in the prescribed order, rebuilt and measured after each
Main text before the references after each step (normal build, gate `--sections`):

| after | main text (pages) |
|---|---|
| start | 29.75 |
| Evaluation pass 1 | 23.95 |
| Protocol | 21.00 |
| Evaluation passes 2–4 | ≈20.5 |
| Threats | 16.57 |
| Related | ≈12.7 |
| Model | 11.98 |
| Motivating | 11.22 |
| Artifact + Implementation | 9.90 |
| second passes over Model / Protocol / Evaluation | 9.66 → 9.14 → 8.93 → 8.48 → 8.24 → 8.15 → 8.11 → 8.00 |
| final pointer tightening | **7.89** |

The Introduction was not changed: no forward reference needed it. Its roadmap still holds, because §2 now points to the traces.

**Mechanics.**
- Blocks were cut from the section files and pasted **byte for byte** into eight new appendix sections at the end of `appendix.tex`: K traces, L model, M protocol, N implementation, O evaluation, P related work, Q artifact, R threats. Each block has a label `app:…`, and the body keeps a one-sentence pointer to it.
- The headings of K–R, the context subsection headings inside them, and a few `%` comments saying where a block came from are the only new appendix lines.
- Three main-text floats moved (Table 1 trilemma, crash points, non-claims) and four more (classification, model-checking, negative-only boundary, state-machine figure), together with three generated tables (ablation, latency, and, already there, by-crash-point).
- The body keeps three floats: `tab:capabilities`, `tab:outcomes` (headline) and `tab:n1-verdicts`.

**Kept in the body:**
- the trilemma and contributions (intro, unchanged);
- the capability table and the negative-only definition with S0–S5 (named, with the compact list in L.6 and the full statement in J);
- P1–P3 as stated properties;
- the negative-only recovery rule with Propositions 1 and 2 (proofs stay in J);
- the TLA+ pass/must-fail counts (`\NumTlcPassing`, `\NumTlcMustFail`, `\NumTlcTotal`);
- the headline outcomes table and its readings;
- the detection ablation numbers with the post hoc margin stated as post hoc;
- the prevention rates with "We do not claim that AEP-full prevents the unwanted effect";
- the write-loss refutation in one paragraph;
- the RQ3 barrier cost; the RQ4 counts;
- the whole RQ5 design, verdict table, H1, H2/H2′ and control paragraphs.

### Step 5: honesty rules in the body (checked on the PDF text before the References heading, `raw/body-limits.txt`)
| limit | in the body |
|---|---|
| mock endpoints only / no production deployment | yes (intro; non-claims pointer sentence; threats) |
| foreign writers reduce the N1 benefit | yes (intro; non-claims pointer; H2/H2′ "foreign writers cut the benefit, not the soundness") |
| unsound refutations "would authorise a duplicate", no duplicate measured | yes (intro C4; non-claims pointer; H1) |
| H1's undetected-duplicate count is vacuous | yes (H1 "therefore vacuous") |
| non-claims table | moved to L.8 (`tab:nonclaims`) with a one-line pointer and the limits sentence in §3.5 |
| 2026-09-15 archive-extension claims | **absent** from the body (no `2026-09-15`, `extension covering`, `1,332`, `18,494`, `44,794`, `2,790`). The paragraph is byte-identical in appendix Q (3 070 bytes, source comments included) |

**Interpretation, stated.** Step 4 says to keep "every limit and non-claim" in the body. A literal reading cannot be met within 8 pages: the pre-phase Threats section alone was 4.35 pages of limits. I therefore did three things:
- kept the limits step 5 names, plus the platform (one host, WSL2), mock-provider realism, the misdeclared capability, the operational-outcome caveat, the S1/S5 "where not to use" paragraph and the detection-scope caveat;
- put the non-claims table behind the allowed pointer;
- moved the rest of the validity discussion to appendix R. Section 9 opens with a pointer to it.

### Step 6: related work
The body keeps the existing two opening paragraphs, about 0.25 page: the composition disclaimer and the three questions. It adds one pointer sentence and moves one sentence ("The three subsections below…") with the subsections. Everything else is in appendix P, unchanged. No citation was added. **The related-work rewrite is still to do** (later phase; the three arXiv papers are not cited).

### Step 7: prose-number scanner
The scanner had no relocation mechanism, so I added `--relocate-from DIR` to `scripts/check_prose_numbers.py` (DIR = the pre-edit paper directory, here `git archive HEAD paper-icml`).

**What it does:**
- It writes nothing unless the multiset of (literal, stripped line) is identical before and after.
- It then re-keys each allowlist entry to the files its hits moved to, merging entries that became identical.
- It checks that exactly the same hits are exempted and that no entry goes stale.
- It re-keys the baseline, refusing any hit that was not baselined before.

**One semantic change.** A hit is now credited to its *most specific* covering allowlist entry (longest context) instead of the first one. Without it, the protocol's `24 hours` entry and the related work's `at least 24 hours` entry, once both sit in `appendix.tex`, made the second look stale. *Which* hits are exempt does not change.

**Shown failing when a literal is added** (`raw/relocate-refuses-added-literal.txt`): `ADDED 35.1\% (1x) …`, `relocate: REFUSED -- the literals changed, not only their location; nothing written`, rc 1. sha256 of both files is unchanged.

**Tests** (7 new in `tests/test_check_prose_numbers.py`):
- moving a line fails until relocated;
- a pure move re-keys and then passes;
- an added literal is refused and nothing is written;
- a re-worded line is refused;
- a removed literal is refused;
- a re-key that would newly exempt a hit is refused;
- the most-specific credit.

**Real run** (`raw/relocate-real.txt`): `literals unchanged (52 hits); 25 allowlist entr(ies) re-keyed, 4 merged; baseline 9 -> 9 entries`.
- **Baseline size: 9 before, 9 after.** The same nine (literal, line) entries, file field `sections/09-artifact.tex` → `appendix.tex`. Diff: 9 lines −, 9 lines +.
- The allowlist went from 31 to 28 entry lines (4 entries merged into identical ones after re-keying; one entry whose hits now sit in two files became two). The 43 allowlisted *hits* are unchanged.
- Gate after: `52 hit(s); 43 allowlisted, 9 baselined, 0 failing, 0 stale`.

The **allowlist file is not in the prompt's in-scope list**. It changed only through this mechanism, and I flag it here.

### Step 8: builds
| build | exit | total pages | before References | gates |
|---|---|---|---|---|
| `build_icml_paper.sh` (A, switch false) | **0** | 44 | **7.89** (References p8, right column) | bibtex none; undefined refs/cites none; settled (3 passes); marker once; repo paths PASS; AI language PASS; prose numbers PASS; **page gate PASS** |
| `--anonymous` (A) | **1** | 44 | **7.85** (p8, right column) | all PASS (anonymity "names nobody", page gate, language, prose) **except repo paths: FAIL** (citation URL split by pdftotext; see BLOCKED) |
| Version B (`\def\AGENTSTUDY{}`, scratch build) | n/a | 44 | **8.06** (References top of p9 after one extra line) | language gate FAIL ×4 on "LLM" (documented as allowed); repo paths PASS; **page gate FAIL (8.06)** |

Overfull boxes: 4, the same as before the phase.

**Per-section lengths, normal build:**
- title + abstract 0.50, Introduction 1.10\*, Motivating 0.18, Model 0.95, Protocol 1.11, Implementation 0.10, Evaluation 2.93, Related 0.25, Artifact 0.16, Threats 0.62.
- Appendix (anonymous build, same in normal ±0.05): A–J as before; K 1.07, L 1.57, M 3.63, N 0.53, O 9.35, P 3.56, Q 0.91, R 4.18.

**What Version B changes:**
- The abstract sentence on the agent-in-the-loop evaluation.
- In the introduction: "and, increasingly, LLM-based agents", the C5 contribution, and the "measures how LLM-based callers react" sentence.
- About 0.17 page more, so the main text measures 8.06 and the page gate fails.
- Version B's own budget (docs/41 §3.2, with the N5 pages) is a later phase.

### Step 9: content preservation (`raw/preservation.txt`, scratch script `preserve.py`, run against a scratch build of `git archive HEAD paper-icml`, whose text is identical to the phase-71 `main.pdf`)
- **Labels:** 59 `\newlabel`s before, 123 after, **0 missing**.
- **Theorem-like environments:** the three `property` environments (P1–P3) are in the body. Propositions 1 and 2 are bold-text statements in §4.3, unchanged. Their proofs remain in J ("Proofs", unlabeled, unchanged). The paper has no `lemma` or `proof` environment.
- **Numbers:** 263 distinct number tokens in the pre-phase body text (938 occurrences, margins and headers removed). Every one is still in the post-phase PDF except 15: `2.2 2.3 2.4 2.5 3.6 4.6 4.7 6.2.2 6.2.3 6.3.3 6.3.4 6.7 7.1 9.3 9.5`. Each was checked in context (`raw/absent-number-contexts.txt`): every one is a section number, either a heading or "Section N.N" of a section that was moved or renumbered. None is data.
- **Source lines:** 33 pre-phase lines are not present verbatim after. Each is a line I split at a sentence boundary or rewrote (listed below).
- **Words:** 17 pre-phase tokens are not present after (multiset). They are punctuation-attached tokens where a pointer was inserted (`it.` → `it (see also …).`), plus `here` ("stated compactly here"), `supplementary` ("the supplementary material shows" → `\cref{supp:fig:trade} shows`) and `AEP-full;` (→ `AEP-full, and`).

**Preservation table** (every table, figure, property and appendix-section label of the pre-phase build; "number after" is the new float or section number):

| label | kind | number before | number after | where now |
|---|---|---|---|---|
| `fig:bycrashpoint` | figure | 2 | 3 | appendix |
| `fig:statemachine` | figure | 1 | 2 | appendix |
| `supp:fig:trade` | figure | 3 | 1 | appendix |
| `supp:coverage` | section | E | E | appendix |
| `supp:deployment` | section | G | G | appendix |
| `supp:floats` | section | B | B | appendix |
| `supp:incidents` | section | F | F | appendix |
| `supp:negonly` | section | J | J | appendix |
| `supp:provable` | section | C | C | appendix |
| `supp:provable-detail` | section | I | I | appendix |
| `supp:rq4` | section | H | H | appendix |
| `supp:uncontrolled` | section | D | D | appendix |
| `supp:tab:related` | table | 13 | 5 | appendix |
| `supptab:killablation` | table | 14 | 6 | appendix |
| `tab:ablation` | table | 9 | 15 | appendix (via table-ablation.tex) |
| `tab:ambiguity-by-crashpoint` | table | 12 | 4 | appendix (via table-ambiguity-by-crashpoint.tex) |
| `tab:capabilities` | table | 2 | 1 | body |
| `tab:classification` | table | 5 | 13 | appendix |
| `tab:crashpoints` | table | 3 | 9 | appendix |
| `tab:deployment` | table | 15 | 7 | appendix (via table-deployment-choice.tex) |
| `tab:latency` | table | 10 | 14 | appendix (via table-latency.tex) |
| `tab:modelchecking` | table | 6 | 11 | appendix |
| `tab:n1-verdicts` | table | 11 | 3 | body |
| `tab:negonly-boundary` | table | 7 | 12 | appendix |
| `tab:nonclaims` | table | 4 | 10 | appendix |
| `tab:outcomes` | table | 8 | 2 | body (via table-outcomes.tex) |
| `tab:trilemma` | table | 1 | 8 | appendix |

Section labels, before → after:
```
section labels (before -> after):
  sec:aep-does                 subsection     1.2    -> 1.2    body
  sec:artifact                 section        8      -> 8      body
  sec:eval-abd                 subsection     6.7    -> O.10   appendix
  sec:eval-detection           subsubsection  6.3.1  -> 6.3.1  body
  sec:eval-durability          subsubsection  6.3.3  -> O.7.1  appendix
  sec:eval-n1                  subsection     6.6    -> 6.6    body
  sec:eval-prevention          subsubsection  6.3.2  -> 6.3.2  body
  sec:eval-provable            subsubsection  6.2.2  -> O.3.1  appendix
  sec:eval-rq1                 subsection     6.2    -> 6.2    body
  sec:eval-rq2                 subsection     6.3    -> 6.3    body
  sec:eval-rq3                 subsection     6.4    -> 6.4    body
  sec:eval-rq4                 subsection     6.5    -> 6.5    body
  sec:eval-setup               subsection     6.1    -> 6.1    body
  sec:eval-writeloss-cell      subsubsection  6.3.4  -> O.7.2  appendix
  sec:evaluation               section        6      -> 6      body
  sec:implementation           section        5      -> 5      body
  sec:introduction             section        1      -> 1      body
  sec:model                    section        3      -> 3      body
  sec:model-clocks             subsection     3.2    -> L.2    appendix
  sec:model-endpoint           subsection     3.3    -> 3.2    body
  sec:model-negonly            subsection     3.4    -> 3.3    body
  sec:modelchecking            subsection     4.7    -> 4.5    body
  sec:motivating               section        2      -> 2      body
  sec:nonclaims                subsection     3.6    -> 3.5    body
  sec:p1                       subsection     4.2    -> 4.1    body
  sec:p2                       subsection     4.3    -> 4.2    body
  sec:p3                       subsection     4.5    -> 4.4    body
  sec:protocol                 section        4      -> 4      body
  sec:protocol-negonly         subsection     4.4    -> 4.3    body
  sec:related                  section        7      -> 7      body
  sec:threats                  section        9      -> 9      body
  sec:trilemma                 subsection     1.1    -> 1.1    body
  supp:coverage                section        E      -> E      appendix
  supp:deployment              section        G      -> G      appendix
  supp:floats                  section        B      -> B      appendix
  supp:incidents               section        F      -> F      appendix
  supp:negonly                 section        J      -> J      appendix
  supp:provable                section        C      -> C      appendix
  supp:provable-detail         section        I      -> I      appendix
  supp:rq4                     section        H      -> H      appendix
  supp:uncontrolled            section        D      -> D      appendix
```

## Sentences rewritten
**Body sentences changed in wording, beyond adding a pointer:**
1. §3.3: "The comparison is sound under six assumptions, stated compactly here and in full in \cref{supp:negonly}:" → "…six assumptions, S0--S5, stated compactly in \cref{app:model-s05} and in full in \cref{supp:negonly}." (The list moved; the old wording is kept in a source comment.)
2. §6.2: "…the supplementary material shows the same executions…" → "…\cref{supp:fig:trade} shows the same executions…" (same figure, now resolvable).
3. §6.3.1: "…for AEP-full; per capability class the two systems track each other: [values]" → "…for AEP-full, and per capability class the two systems track each other (\cref{app:eval-perclass})." (The values moved to O.)
4. §6.3.1: "The result supports equivalence under that stated, post hoc margin, but only for this fixed design" is kept, with "; the rest, and what the two zero counts support, are in …" appended. The original sentence is also in O.13 with its neighbours.
5. §6.6: "…declaring \textsc{negative-only-readback}. The arms share seeds cell by cell, so every arm-N run has a paired control." → "…declaring \textsc{negative-only-readback}, with seeds shared cell by cell (\cref{app:eval-n1-seeds})." (The original sentence is in O.)
6. §3.2 and §4.3 (classification is total; unusable read), §4.2 (false-positive), §6.1 (systems; oracle), §6.2 (B4 read-back; ceiling), §6.3.1 (cheaper configuration), §9 (dev/measurement split; escalation): the sentence ending was moved to the appendix and replaced by "(see also \cref{…})."

**New pointer or summary sentences.** They restate existing claims; **the author should read each**. In particular:
- §6.2 "B4b, the same engine with Maximum Attempts set to 1, reaches the other silent corner instead";
- §6.3.1 "That condition is the scope of this result: every detection cell either left the record readable or never restarted the store, and under a fault that destroys the record our model predicts that detection without the barrier fails, a prediction we have not tested";
- §6.3.2 "The fault is a hard kill of Redis at after_intent_before_barrier, where AEP-full is inside WAITAOF and B3 is not";
- §6.3.2 "Durability, and the write-loss cell" paragraph;
- §6.4 "The rest is not distinguishable from zero under either pre-registered reading, so the decomposition supports an ordering and not a partition";
- §3.5 the non-claims limits sentence;
- the §6.1 Statistics/Faults pointer sentences.

The full list of new body lines, file by file:
```
== 01-introduction.tex 0
== 02-motivating.tex 4
    Four traces of our harness, each replayed from its event log and checked
    against the mock provider's ground-truth ledger, show the failure modes; they
    are in \cref{app:traces}, and \cref{tab:trilemma} (\cref{app:traces-table})
    summarizes what they establish.
== 03-model.tex 14
    The atomicity primitive, the clocks and the formal model behind this section
    are in \cref{app:model-lua,sec:model-clocks,app:model-formal}.
    unrecognized capability is treated as the weakest, not as the strongest
    (see also \cref{app:model-total}).
    The comparison is sound under six assumptions, S0--S5, stated compactly in
    \cref{app:model-s05} and in full in \cref{supp:negonly}.
    The five faults F1--F5, among them a worker \texttt{SIGKILL} at the six crash
    points of \cref{tab:crashpoints}, are in \cref{app:model-failure}.
    The non-claims, each with the reason it is out of scope, are in
    \cref{tab:nonclaims}. Among them: the evaluation is on mock endpoints only,
    with no production deployment; foreign writers reduce the
    \textsc{negative-only-readback} benefit; and an unsound refutation
    \emph{would authorise a duplicate} on a retrying caller, but no duplicate was
    measured and no duplicate rate is claimed.
== 04-protocol.tex 26
    The runner's ordering of its eight steps, and the two refusals that happen
    before any provider bytes exist, are in \cref{app:protocol-ordering}.
    inside one script so they cannot interleave. What else the script freezes, and
    P1's declared residuals (no ACL, expiry, and an AOF rewind that can un-fence),
    are in \cref{app:protocol-p1}.
    What makes ``barrier before dispatch'' a checked precondition rather than a
    convention, the gap Redis leaves irreducible, and the reconciliation delay P2's
    soundness needs are in \cref{app:protocol-p2}.
    undetected-duplicate rate (see also \cref{app:protocol-fp}).
    \emph{applied}: a rise cannot be told apart from a foreign write
    (see also \cref{app:protocol-unusable}).
    P3's defaults and what exhaustion does (\cref{app:protocol-p3-defaults}), and
    its declared residuals, among them that escalated records expire after a
    retention floor and that nothing alerts, are in \cref{app:protocol-p3}.
    \Cref{fig:statemachine} (\cref{app:protocol-sm}) is the transition set exported
    from the implementation. Nothing returns to \textsc{about-to-fire}: once an
    intent leaves the dispatch window it cannot re-enter it, and that absence is
    P2's ``never silently re-dispatched''.
    We specify the protocol in TLA+ and check it with TLC; what the specification
    is transcribed from and which properties are checked are in
    \cref{app:protocol-mc-what}.
    witness (see also \cref{app:protocol-mc-red}).
    How the endpoint is modeled, what is not checked, the counterexample each
    removed assumption produces (\cref{tab:modelchecking}), the negative-only
    class's boundary configurations (\cref{tab:negonly-boundary}), and what model
    checking does and does not establish are in \cref{app:protocol-mc}.
== 05-implementation.tex 3
    The Lua scripts the protocol rests on, the composition modes the measurements
    ran in, what the test count does and does not show, and how the environment is
    pinned are in \cref{app:implementation}.
== 06-evaluation.tex 61
    The five research questions are stated in full in \cref{app:eval-rqs}; each
    subsection below answers one. RQ1--RQ4 use the fault-injection matrix, which exercises three of the four
    the differences differ (see also \cref{app:eval-systems}).
    by a caller that called twice. Workers are killed with real \texttt{SIGKILL};
    the regimes, what the baselines' kill delivered, and the timeout background are
    in \cref{app:eval-setup,sec:eval-abd}.
    the system's own opinion of itself (see also \cref{app:eval-oracle}). Intervals are run-clustered
    bootstrap intervals, and Fisher's exact tests are reported descriptively
    (\cref{app:eval-stats}).
    \Cref{tab:outcomes} is the anchor result; \cref{supp:fig:trade} shows the
    external call.
    The matrix runner's stopping rule is in \cref{app:eval-stopping}.
    The gap between B1/B2 and B0 is discussed in \cref{app:eval-gap}.
    reconciliation capability does not rescue it (see also \cref{app:eval-b4readback}).
    B4b, the same engine with Maximum Attempts set to $1$, reaches the other silent
    corner instead (\cref{app:eval-b4b}).
    The production engine itself, run against the same endpoint in both
    configurations, and the bounds on that comparison are in \cref{app:eval-b5};
    \textbf{B4's rates are our model's, not the product's}.
    remove; it is \cref{tab:capabilities} showing through (see also \cref{app:eval-ceiling}).
    The read-back keying, the residual by crash point, the provably-empty cell and
    what the third corner costs an operator are in \cref{app:eval-residual}.
    shaped by endpoint capability (\cref{tab:ablation}).
    \AepAmbCount{}/\BthreeVsAepN{} for AEP-full, and per capability class the two
    systems track each other (\cref{app:eval-perclass}).
    it as a stipulation rather than derive it.
    The result supports equivalence under that stated, post hoc margin, but only
    for this fixed design; the rest, and what the two zero counts support, are in
    \cref{app:eval-margin,app:eval-zeros}.
    \texttt{fsync} (see also \cref{app:eval-cheaper}).
    What this shows about B4, which holds a durable record and still duplicates,
    is in \cref{app:eval-b4record}.
    \textbf{That condition is the scope of this result}: every detection cell either
    left the record readable or never restarted the store, and under a fault that
    destroys the record our model predicts that detection without the barrier
    fails, a prediction we have not tested (\cref{app:eval-scope}).
    The fault is a hard kill of Redis at \texttt{after\_intent\_before\_barrier},
    where AEP-full is inside \texttt{WAITAOF} and B3 is not; the metric and the
    injector are in \cref{app:eval-prevention}. Over \ArmASessions{} sessions and the \ArmAClasses{} capability classes the matrix exercises,
    (\ArmABthreeApplied{}/\ArmABthreeN{}), on the same injected fault.
    The between-session spread, and B3's floor, are in \cref{app:eval-prevention}.
    fault class:
    see \cref{app:eval-irreducible}. The result fell below its own pre-registered
    bound, and we report that as a surprise rather than a success
    (\cref{app:eval-prereg,app:eval-bound}); the uncontrolled cell replicates the
    direction (\cref{app:eval-uncontrolled}).
    \paragraph{Durability, and the write-loss cell} A pre-registered cell running
    both arms under a host-level write loss refuted our prediction:
    \texttt{WAITAOF} returned success after the device had stopped accepting
    writes, and neither arm withheld (\cref{sec:eval-durability,sec:eval-writeloss-cell}).
    Only crash-free runs on a suspend-disabled host contribute; the provider's
    floor and the per-system medians are in \cref{app:eval-latency}.
    The rest is not distinguishable from zero under either pre-registered reading,
    so the decomposition supports an ordering and not a partition; both, and what
    the barrier's cost buys, are in \cref{app:eval-rest,app:eval-ordering,app:eval-rq3}.
    capabilities. The sixth crash point, where no intent exists to recover, and why
    no recovery latency is reported, are in \cref{app:eval-rq4}.
    \textsc{negative-only-readback}, with seeds shared cell by cell
    (\cref{app:eval-n1-seeds}). The other factors are the
    The runs that disagree with the oracle, and H3 (the stale-$a_1$ boundary
    reproduced in the harness), are in \cref{app:eval-n1-disagree,app:eval-n1-h3}.
== 07-related.tex 3
    blocked participant, a compensation gap, or a declared ambiguity.
    Every system discussed is placed against all three questions in
    \cref{app:related}. The
== 08-threats.tex 7
    The limits a reader needs to weigh the results are below; the full construct,
    internal, external and conclusion validity discussion is in \cref{app:threats}.
    untested.
    claim about failure handling, not a result of this evaluation
    (see also \cref{app:threats-escalation}).
    forwarding in the path, on mains power with sleep and hibernation disabled
    (see also \cref{app:threats-devsplit}).
== 09-artifact.tex 2
    The archive's contents, what is pinned, what can be reproduced and at what
    cost, and how the paper's numbers are regenerated are in \cref{app:artifact}.
```

**Pre-phase lines not present verbatim after** (each a split or a rewrite above):
```
source lines before: 3212; after: 3455; before-lines not present after: 33
  GONE x1: (\ArmABthreeApplied{}/\ArmABthreeN{}), on the same injected fault. The
  GONE x1: Over \ArmASessions{} sessions and the \ArmAClasses{} capability classes the matrix exercises,
  GONE x1: RQ1--RQ4 use the fault-injection matrix, which exercises three of the four
  GONE x1: The comparison is sound under six assumptions, stated compactly here and in
  GONE x1: \AepAmbCount{}/\BthreeVsAepN{} for AEP-full; per capability class the two
  GONE x1: \Cref{tab:outcomes} is the anchor result; the supplementary material shows the
  GONE x1: \emph{applied}: a rise cannot be told apart from a foreign write. An unusable
  GONE x1: \textsc{negative-only-readback}. The arms share seeds cell by cell, so every
  GONE x1: \texttt{fsync}. A reader who wants the detection guarantee and not the
  GONE x1: and the interesting quantity is the increment over it.
  GONE x1: arm-N run has a paired control. The other factors are the
  GONE x1: blocked participant, a compensation gap, or a declared ambiguity. The three subsections below are the
  GONE x1: by a caller that called twice. One code path in the runner applies this
  GONE x1: capabilities. The classes those executions resolved to are the ones
  GONE x1: claim about failure handling, not a result of this evaluation. Relatedly, the
  GONE x1: external call. The matrix runner halted on this condition: a single undetected
  GONE x1: fault class: freezing Redis synchronously at the checkpoint would make
  GONE x1: fixed design. Each arm has \BthreeVsAepAmbClusters{} run clusters distributed
  GONE x1: forwarding in the path, on mains power with sleep and hibernation disabled.
  GONE x1: full in \cref{supp:negonly}:
  GONE x1: inside one script so they cannot interleave. The same script additionally
  GONE x1: it as a stipulation rather than derive it. We do not claim it is immaterial to
  GONE x1: reconciliation capability does not rescue it. A
  GONE x1: remove; it is \cref{tab:capabilities} showing through. Where the endpoint can
  GONE x1: shaped by endpoint capability.
  GONE x1: the differences differ. Each carries a machine-readable descriptor that tests
  GONE x1: the system's own opinion of itself. The analysis is permitted to read exactly
  GONE x1: three questions, and every system discussed is placed against all three. The
  GONE x1: undetected-duplicate rate. \Cref{sec:eval-rq1} shows this asymmetry directly in
  GONE x1: unrecognized capability is treated as the weakest, not as the strongest.
  GONE x1: untested. Three properties of the harness bound what the results say. The
  GONE x1: which is what keeps this from being a check that cannot fail. \Cref{tab:modelchecking} is where the section's content actually
  GONE x1: witness. A configuration that passes when it should fail turns the build red,
```

**Word-level check:**
```
words before: 30312; after: 31623; before-words missing after (multiset): 17
  LOST x1: AEP-full;
  LOST x1: \cref{supp:negonly}:
  LOST x1: \textsc{negative-only-readback}.
  LOST x1: \texttt{fsync}.
  LOST x1: capability.
  LOST x1: differ.
  LOST x1: disabled.
  LOST x1: evaluation.
  LOST x1: here
  LOST x1: it.
  LOST x1: itself.
  LOST x1: rate.
  LOST x1: strongest.
  LOST x1: supplementary
  LOST x1: through.
  LOST x1: witness.
  LOST x1: write.
```

## Author must verify
- **The 2026-09-15 archive-extension claims**, now only in appendix Q ("The raw evidence archive"), unchanged:
  - "a 2026-09-15 extension covering the trees it did not reach (11 roots, 1 332 run directories, 18 494 files)";
  - "That is 2 790 run directories and 44 794 files in all, 848 MB uncompressed and 42 MB compressed";
  - "Both were extracted and checked file-by-file before deposit, 26 300 and 18 494 entries, none failing or missing";
  - the digest `54d1ab0f…`;
  - "that re-analysis has not been repeated for the extension".

  Their metadata and build output are not committed, and the source comment itself records that the extension's `ARCHIVE-METADATA.json` reports 992 run directories, not 1 332.
- The new summary/pointer sentences listed above. They are mine, built from the author's existing claims and macros.
- The intro roadmap still says §2 "shows the problem in traces"; the traces are one pointer away (appendix K).

## Not done, and why
- **BLOCKED: the anonymous build does not exit 0**, so `paper-icml/main-anon.pdf` was not replaced and is still the pre-phase PDF (41 pages).
  - The only failing gate is `check_no_repo_paths.py`. It flags `docs/latest/operate/oss_and_stack/`, which is the second half of the citation URL `https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/` (refs entry for Redis persistence).
  - In the anonymous layout, `pdftotext` emits a line from the other column between the URL's halves. The gate's wrapped-URL rule only looks one line back.
  - The script is not in this phase's scope, so it was not edited, and I did not nudge the layout to dodge it.
  - Proposed fix (author's decision): treat a line as a URL continuation when any of the previous two or three lines ends in an unterminated `http(s)://` run, and add a rule-13 test that a real `docs/…` path after a non-URL line still fails.
  - Consequence: `tests/test_icml_anonymity.py::test_real_anonymous_build_names_nobody` fails (it runs the anonymous build). The anonymity gate itself passed on the staged PDF ("names nobody").
- Version B is over 8 pages (8.06). Its budget is a later phase.
- No real-PDF test of the page gate. Two such tests were written and then removed: the PDFs are untracked, so in CI they would skip (CI fails on any skip), and locally they judged whichever stale PDF was on disk. The real PDFs are gated by the build.

## Findings outside scope
1. The repository-path gate's one-line URL lookback (above).
2. Much of the moved prose, and older appendix text, still says "the supplementary material". Appendix A ("Purpose and status") still says the material is "submitted as supplemental material rather than as an appendix because IEEE…". It needs an ICML wording pass.
3. The appendix now treats the provably-empty cell three times: C, I, and the moved O.3.1. It treats RQ4 twice: H and the moved O.20. Consolidation is an editorial choice.
4. The generated `tab:outcomes` caption says "\cref{sec:eval-setup} says why". The why now sits in O.1, one pointer away from §6.1. The caption is generated under `paper/` (out of scope).
5. docs/41's Version A budget sums to 8.00 without the title/abstract (≈0.5–0.6), Motivating, Implementation and Artifact. It cannot be met as written.
6. `main.tex`'s marker comment says a page gate "will look for" the marker. The gate measures the References heading instead, because the marker is not visible in the PDF. The build still checks that the marker occurs once.
7. The comment at the top of `08-threats.tex` refers to `paper/supplementary.tex` scanning. It is stale for the ICML tree.

## Raw outputs (scratch: `/tmp/claude-1000/s/265576425332/scratchpad/raw/`)
Page gate before (normal):
```
total pages: 42; References heading on page 30 (right column); main text before the references: 29.75 pages (limit 8)
  FAIL  main text is 29.75 pages, over the 8-page limit
```
Final normal build, page gate:
```
=== ICML page limit (main text before the references) ===
section starts (page units, column-aware; length = next start - this start):
    0.50   1.10  1. Introduction
    1.60   0.18  2. Motivating Traces
    1.78   0.95  3. System and Failure Model
    2.72   1.11  4. The AEP Protocol
    3.83   0.10  5. Implementation
    3.93   2.93  6. Evaluation
    6.86   0.25  7. Related Work
    7.11   0.16  8. Artifact Availability
    7.28   0.62  9. Threats to Validity
    7.89   3.00  References
   10.89   0.17  A. Purpose and status
   11.06   0.65  B. Figures and tables referenced from the
   11.71   0.53  C. Why the provably-empty cell is not
   12.25   0.80  D. The uncontrolled hard-Redis-kill cell, per
   13.05   1.38  E. Coverage of the fault-injection matrix
   14.43   0.67  F. Measurement incidents found during
   15.10   1.23  G. What the barrier costs, at three measured
   16.33   0.67  H. RQ4: recovery
   17.00   0.21  I. Why the provably-empty cell is not resolved
   17.21   2.00  J. The negative-only class in detail
   19.20   1.07  K. The motivating traces, in full
   20.27   1.57  L. System and failure model: material moved
   21.84   3.63  M. The protocol: material moved from the
   25.47   0.53  N. Implementation, in full
   26.00   9.35  O. Evaluation: material moved from the main
   35.35   3.56  P. Related work, in full
   38.91   0.91  Q. Artifact availability, in full
   39.82   4.18  R. Threats to validity, in full
total pages: 44; References heading on page 8 (right column); main text before the references: 7.89 pages (limit 8)
  PASS  main text within the page limit
```
Final anonymous build, page gate and path gate:
```
total pages: 44; References heading on page 8 (right column); main text before the references: 7.85 pages (limit 8)
  PASS  main text within the page limit
=== repository paths in the rendered text ===
  FAIL  main-anon.pdf line 1658: repository path 'docs/latest/operate/oss_and_stack/'
DO NOT SUBMIT: 1 check(s) failed. Existing main-anon.pdf preserved.
```
Targeted tests:
```
$ uv run --frozen pytest -q -ra tests/test_build_paper_safety.py tests/test_check_paper_numbers_icml.py \
  tests/test_check_prose_numbers.py tests/test_generated_caption_numbers.py tests/test_icml_anonymity.py \
  tests/test_no_ai_language.py tests/test_no_repo_paths.py tests/test_paper_tables.py \
  tests/test_paper_tables_n1.py tests/test_run_tlc_expectations.py tests/test_paper_tables_icml_macros.py \
  tests/test_check_icml_pages.py
FAILED tests/test_icml_anonymity.py::test_real_anonymous_build_names_nobody
1 failed, 291 passed in 15.48s
```
No skips in the targeted set.

Full suite:
```
$ uv run --frozen pytest -q -ra --strict-markers --junitxml=<scratch>/junit.xml --cov=aep_core \
    --cov-report=term-missing --cov-report=xml:<scratch>/coverage.xml --cov-fail-under=90
Required test coverage of 90% reached. Total coverage: 91.17%
FAILED tests/test_b5_collect_contract.py::test_the_five_applicable_points_arm_five_distinct_positions
FAILED tests/test_b5_collect_contract.py::test_the_session_plan_records_the_point_each_cell_will_arm
FAILED tests/test_b5_collect_contract.py::test_the_recorded_crash_point_is_the_vocabulary_frozen_cells_use
FAILED tests/test_icml_anonymity.py::test_real_anonymous_build_names_nobody
FAILED tests/test_scripted_plan_is_frozen.py::test_the_corpus_is_not_empty - ...
5 failed, 3156 passed, 37 skipped, 3 warnings in 92.14s
```
- Four of the five failures are the known pre-existing ones.
- The fifth is mine, from the BLOCKED anonymous build.
- The 37 skips are environment skips (Redis-integration tests without `AEP_PHASE2_REDIS_INTEGRATION`, and similar). The count matches phase 71's 37. Collected tests rose from 3 177 to 3 198, exactly the 21 new tests (14 page-gate, 7 relocate). Passes rose by 20 and failures by 1: the anonymous-build test.

## Files
**Created:**
- `prompts/phase-72-icml-compress-2026-12-16.md`
- `scripts/check_icml_pages.py`
- `tests/test_check_icml_pages.py`
- `reports/phase-report-72-icml-compress-2026-12-16.md`

**Modified:**
- `paper-icml/sections/02-motivating.tex`, `03-model.tex`, `04-protocol.tex`, `05-implementation.tex`, `06-evaluation.tex`, `07-related.tex`, `08-threats.tex`, `09-artifact.tex`
- `paper-icml/appendix.tex`
- `paper-icml/prose-number-baseline.txt` (via relocate)
- `paper-icml/prose-number-allowlist.txt` (via relocate)
- `scripts/build_icml_paper.sh`
- `scripts/check_prose_numbers.py`
- `tests/test_check_prose_numbers.py`
- `docs/42-icml-build.md` (§13)

**Rebuilt (untracked):** `paper-icml/main.{pdf,log,bbl,blg}`.

**Unchanged:** `paper-icml/main.tex`, `01-introduction.tex`, everything under `paper/`, `experiments/`, `aep_core/`, `formal/`, and the untracked phase-63 report.

## Environment
- WSL2 Ubuntu, `~/aep`, branch `phase-72-icml-compress`.
- pdfTeX/bibtex from TeX Live, poppler `pdftotext`, `uv run --frozen` Python.
- Scratch: `/tmp/claude-1000/s/265576425332/scratchpad/`, which holds the pre-phase copy, `head/` (`git archive HEAD paper-icml`), the measuring builds `qb/` and `qhead/`, `move.py`, `preserve.py`, `qbuild.sh` and `raw/`.
- Repository paths in this report are scratch or repo-relative; no key or token was printed.
