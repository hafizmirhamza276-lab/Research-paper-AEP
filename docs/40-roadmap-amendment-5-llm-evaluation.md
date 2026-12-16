# Amendment 5 to the AEP Project Roadmap: N5 Agent-in-the-Loop Evaluation

**Amendment number:** 5 (numbered in the PAPER_ROADMAP.md amendment sequence)
**Date:** 2026-12-16
**Authorised by:** Author
**Status:** APPLIED — changes are in PAPER_ROADMAP.md and in this file

---

## 1. What this amendment changes

This amendment authorises **N5** — a standalone agent-in-the-loop evaluation
targeting ICML — as a new research workstream separate from the existing AEP/TSE
manuscript under `paper/`.

The amendment was drafted in `docs/39-agent-in-the-loop-design.md` §1.4 as
"AMENDMENT DRAFT A" and is applied here with author authorisation.

---

## 2. What R1–R4 and L1 said (verbatim, from closure report §3.1)

**R1** (`docs/33` §3.2, quoted in Phase 40 pre-registration §0):

> A hosted API *"is a remote, versioned, silently-updated dependency with no
> digest, no pin, and no guarantee that the same prompt returns the same
> completion tomorrow. A result computed through one cannot be regenerated, only
> re-observed… **No number that reaches the manuscript may come from it.**"*

**R2** (Phase 40 pre-registration §2):

> **Never as a rate. Never in a table beside the matrix.** No value from this
> collection enters `paper/generated/`, `numbers.tex`, or any table that a
> reader could read as comparable to a matrix cell.

**R3** (Phase 40 pre-registration §9, the on-stop clause):

> On stop: … and **no manuscript text depends on it** — §VI-F does not exist
> and is not created **until stage 300 passes**.

**R4** (Phase 40 pre-registration §10):

> The manuscript prose. **No §VI-F, no §I change, until stage 300 passes and
> the result is known.**

**L1** (`PAPER_ROADMAP.md` lines 34-37):

> **L1. The conclusion section — decided not to write, 2026-09-23.** Author
> decision: do not write one now. The objection raised against that
> recommendation is the reason it was declined: this paper's discipline is not
> to say things twice, results already appear in full in both §VI and §VIII,
> and a conclusion assembled from what is available would be a third statement
> of the central result.

---

## 3. What is now permitted

The N5 study is authorised as a **standalone ICML paper**, not as an addition
to the AEP/TSE manuscript. The authorisation is conditional on the boundary
below being maintained at all times.

Specifically permitted:
- Collecting agent-in-the-loop episodes using the existing AEP harness with
  a real LLM client, following the design in `docs/39`.
- Publishing N5 results as a new ICML paper with its own sections, tables and
  conclusions.
- Citing the AEP/TSE manuscript from the N5 paper (citing is not adding N5
  numbers to it).
- Running the pilot (140 episodes, single task T1-REFUND, faults F1-F3,
  arms 1-3, one model slot, one prompt slot) as defined in `docs/39` §5.3,
  following the pre-registration in
  `reports/phase-report-63-n5-pilot-prediction-2026-12-16.md`.

---

## 4. What stays forbidden

The following remain forbidden, without a further explicit amendment:

- **N5 results (call counts, duplicate rates, escalation rates, token costs)**
  must not enter `paper/generated/`, `numbers.tex`, the TSE section files, or
  the TSE supplementary. R1 and R2 continue to govern Phase 40 data; they also
  govern N5 data with respect to the TSE paper.
- No §VI-F, no §I TSE change — R3 and R4 are unmodified. Stage 300 of the
  Phase 40 pre-registration is still not reached, and nothing about N5 changes
  that.
- The TSE conclusion section (L1) is still not to be written until L1's
  opening condition is met.
- N5 results must not be presented in a way that implies the TSE paper has an
  agent-in-the-loop evaluation.
- Phase 40 data (38 live calls, `reports/raw/phase40-*`) must not be pooled or
  compared against N5 data without a further amendment; the two were designed
  under different criteria and their model is an alias whose identity cannot be
  confirmed.

---

## 5. N5 results root

N5 results are kept in their own results root:

    experiments/results/n5-pilot-2026-12-16/

The root is registered in `scripts/check_prereg_order.py` EXPECTED table with
the prediction file `reports/phase-report-63-n5-pilot-prediction-2026-12-16.md`
as the governing pre-registration, committed before any live call.

The full study (5 760 episodes) would use a separate dated root, to be named
at the time of collection.

---

## 6. Minimal PAPER_ROADMAP.md edit this amendment specifies

Add the following block to `PAPER_ROADMAP.md` immediately before the STALE
banner, to record the N5 authorisation in the roadmap's own history:

```
## N5 — Agent-in-the-loop ICML study — authorised 2026-12-16

Amendment 5 (docs/40-roadmap-amendment-5-llm-evaluation.md, 2026-12-16)
authorises N5 as a standalone ICML study. N5 results must not enter
paper/generated/, numbers.tex, or any TSE section until a further amendment.
Pilot results root: experiments/results/n5-pilot-2026-12-16.
Pre-registration: reports/phase-report-63-n5-pilot-prediction-2026-12-16.md.
```

This is the only PAPER_ROADMAP.md change this amendment specifies. The 3C row
in the stale phase status table is not modified; that row describes the
historical planning and the STALE banner already declares it superseded.

---

## 7. No contradiction with R1–R4 or L1

As established in `docs/39` §1.4 contradiction table, all five rules are
compatible with N5 as a standalone ICML paper. The boundary condition in §3
above is the one condition that must hold. See `docs/39` §1.4 for the
full analysis.
