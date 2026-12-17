# Phase 80 — ICML-13: remove venue and draft-history wording, fix reviewer-visible defects

Branch: `phase-80-icml-polish` (from `phase-79-icml-fonts`). Date: 2026-12-17 (UTC).
Nothing committed and no git write command run; the author commits (docs/26 §3).
Prompt saved verbatim to `prompts/phase-80-icml-polish-2026-12-17.md` (uncommitted).

## Asked

Fix eight reviewer-visible defects in the ICML PDF: (1) IEEE/supplemental-material wording in
appendices A and B; (2) draft-history wording; (3) stray acute accents in Table 1's caption;
(4) clipped y-label in Figure 2(a); (5) invisible arXiv identifiers and Richardson's missing year;
(6) Section 8 / appendix Q describing a supplement that does not exist as described;
(7) "(see also …)" pointers in the body; (8) repeated "Three contemporaneous systems" opening and
the scope of the "only AEP" claim. Wording only, no new claims or numbers, both builds green,
main text ≤ 8 pages, readiness and tests run.

## Done

* **Items 1 and 2: venue and draft history.** 47 sentence-level rewrites, all listed below.
  None of the six acceptance strings (IEEE, Computer Society, "compiled separately",
  "this revision", "earlier draft", "previously reported") is left in either PDF's text. The
  wider strings (earlier version, prior draft, this draft, was criticized, supplemental,
  supplementary, manuscript, TSE) are also gone. One remains: "framing revision" (see the
  decisions table). Every "the supplementary material" that meant this PDF's appendix now
  points to the appendix section itself (`\cref{supp:…}`). The lesson about B4's partial AUTH
  cell is kept and now describes "the partial collection", not "an earlier draft". The three
  appendix section titles "…: material moved from the main text" now read "…: further detail".
  Those words were not on the search list, but the titles read as draft history.
* **Item 3: stray accent.** Source: `scripts/paper_tables.py` lines 255 and 273 write
  `artifact\'s` inside a raw string. In LaTeX `\'s` is an acute accent on s, so the PDF showed
  `artifactś`. The generator and `paper/generated/` are outside scope, so the ICML side reads
  that one file in a local group that maps `\'` and `\@acci` to an apostrophe
  (`sections/06-evaluation.tex`). **My first attempt (`\def\'` alone) did not work.** LaTeX
  resets `\'` to `\@acci` at the start of every float (`\@arrayparboxrestore`). The detector
  caught the miss on the rebuilt PDF, and the second definition fixed it. A minimal test
  document showed that an accent outside the group (`caf\'e`) still typesets as "café".
  pdftotext after the fix: `artifact’s per-cell metrics` (2×), and 0 stray accents in both PDFs.
  **New check:** `tests/test_icml_no_stray_accent.py` (11 tests). (a) The detector
  `find_stray_acutes` flags a free-standing ´/ˊ and an acute on a consonant, and allows an acute
  on a vowel (`Fóra` in the references). It fails on 5 scratch strings, passes 4 clean ones, and
  can be run on a built PDF. Run on the phase-79 PDF it exits 1 with
  `2 stray acute accent(s): artifactś, artifactś`. (b) A source-level test that CI can run
  without the untracked PDFs. It fails if any file the ICML build reads uses `\'` before a
  consonant outside the neutralising group. With the wrapper temporarily removed it failed
  (2 FAILED; raw output below); with the wrapper restored, 11 passed. The pattern it requires
  is the two-definition form, so it would also have failed on my broken first attempt.
* **Item 4: Figure 2(a) label.** The label was clipped at the top and bottom, not only the left.
  At 8 pt the one-line label is taller than the 1.55 in panel. Fix in
  `scripts/gen_n1_outcomes_figure.py`: the same words split over two lines
  ("share of arm C" / "ambiguity removed"). Two runs gave byte-identical output (sha256
  `09593e70…dd4ca00` both times; `cmp` reports no difference).
  `check_n1_figure_matches_macros: figure and numbers-n1.tex agree on 11 macro(s).` pdffonts:
  4 fonts, all embedded, none Type 3. I rendered the figure and PDF page 8 before and after and
  looked at them: the label is fully visible after the fix.
* **Item 5: references.** Each of the three arXiv `@misc` entries gets
  `howpublished = {arXiv preprint arXiv:ID}`, using only the phase-76 identifiers.
  `icml2027.bst` prints `howpublished` for misc and never prints `eprint`; I used it rather
  than `journal` because misc ignores `journal`. Rendered output:
  `arXiv preprint arXiv:2609.29095, 2026.`, `…arXiv:2611.31554, 2026.`,
  `…arXiv:2608.03836, 2026.` Richardson gets `year = {n.d.}`. It renders as
  `Microservices.io, n.d.` and is cited as `(Richardson, n.d.)`. The bibtex warning count went
  from 1 (`Warning--empty year in richardson-transactional-outbox`) to 0 in both `.blg` files.
  The language gate and the anonymity gate PASS, and the Khan entry still renders `Khan, S.`.
  The file's CRLF line endings are preserved: a stray LF conversion during editing was caught
  and reverted, and the diff is 12+/4−.
* **Item 6: Section 8 and appendix Q.** `09-artifact.tex` now has an `\ifanonymous` branch.
  The anonymous text describes the review supplement as it is actually built: implementation,
  evaluation harness, mock provider, baseline systems, analysis pipeline, formal model, the
  frozen derived analysis products, and the generated number and table files the paper reads.
  It says the supplement does **not** contain the raw run directories. It promises nothing about
  a future release, and "available via the submission system" is gone from the text. The normal
  build keeps the public-repository sentence ("manuscript source" became "paper source").
  Appendix Q gets one anonymous-only sentence: neither archive is part of the review supplement,
  which carries the run manifests and frozen analysis products but no run directory. The
  archive's counts and hashes are unchanged. **Deviation from the prompt:** the prompt says the
  supplement contains "the paper source". It does not. `docs/43` and the supplement's own README
  say the IEEE/ICML LaTeX trees are deliberately excluded, and the phase-78 zip has only
  `paper/generated/` (7 files). Writing "paper source" would be false, so the text names what
  is actually there.
* **Item 7: body pointers.** "(see also …)" in the body sections: **10 before, 5 after**. The
  5 removed are listed below. The 5 kept each locate the evidence for the claim they follow:
  `app:protocol-fp` (data for "can never inflate the undetected-duplicate rate"),
  `app:eval-oracle` (the read gate behind "never from the system's own opinion"),
  `app:eval-b4readback`, `app:eval-ceiling` and `app:eval-cheaper`. No label broke (no undefined
  references) and no sentence was left incomplete. The prompt's "dozens" count does not match
  the source: there were 10 of this form. There are also 12 bare `(\cref{app:…})` pointers,
  which I left alone because they are a different form.
* **Item 8.** The second P.2 paragraph now opens "Three further systems bound the comparison."
  The body related work now reads "Of the fourteen mechanisms of the appendix's Table 10, placed
  against three questions in Appendix P …". This scopes "only AEP" to the 14 rows of
  `supp:tab:related` (13 mechanisms plus AEP; counted in the source).
* **Hyphenation fix (a consequence of item 7).** Removing a pointer reflowed a Section 3
  paragraph. Small-caps AUTHORITATIVE then broke as "AUTHOR-/ITATIVE", which readiness check
  05b flags as a leftover AUTHOR marker. `\textsc{authori\-tative}` limits the break to
  "AUTHORI-/TATIVE". The wording is unchanged, and 05b PASSes.
* **docs/42** gets a new §18 covering the accent wrapper, the Section 8 branch, and the
  log-wrap fragility below.
* **Builds** (plain command, on the final tree): both exit 0 and every gate passes: bibtex
  parse, undefined refs/cites `none`, cross-references settled, appendix marker, repo-path, AI
  language, lattice and N1 figure agreement, prose numbers (`0 failing`), page limit, and
  anonymity (anonymous build). **Main text: normal 8.00 pages (the limit exactly), anonymous
  7.97.** Both are 46 pages total. Fonts are checked by readiness 04c/04d (PASS).
* **Readiness:** every check PASSes except **08a**. It fails only because the 10 tracked files
  this phase changed are uncommitted (listed below), which is expected.
* **Tests.** Targeted: **216 passed**, 0 skipped, run on the final tree. Full suite with the CI
  command: **3 275 passed, 3 skipped, 4 failed**, coverage 91.55 % (gate ≥ 90 %). That is
  phase 79's 3 264 passed plus the 11 new tests. The 4 failures are exactly the known list:
  `test_the_corpus_is_not_empty` and three in `test_b5_collect_contract`. The 3 skips are the
  same as phase 79's (planner archive outside the repo, and two empty parameter sets in
  `test_scripted_plan_is_frozen`). The full suite ran before the last two edits (`refs.bib`
  line endings and the Section 3 hyphenation hint). Neither touches Python, and the targeted
  set was rerun afterwards.

## Not done and why

* **The generator's `\'s` is not fixed at the root.** `scripts/paper_tables.py` and
  `paper/generated/` are out of scope, and `paper/` is forbidden. The ICML-side wrapper should
  be removed once the generator writes `artifact's` (docs/42 §18.1).
* **No build-script gate for accents.** `scripts/build_icml_paper.sh` is outside the in-scope
  list. The detector lives in the test module and can be run on a PDF from the command line.
  Wiring it into the build is a one-line follow-up.

## Findings outside scope

1. **`scripts/build_icml_paper.sh`, bbl-identity check: fragile, and it fails silently.** It
   greps the pdflatex log for `(./<job>.bbl` on one line. pdflatex wraps log lines at 79
   characters, so text edits can split the token (`(./main-anon.b` / `bl`). The grep then
   returns nothing and `set -e` exits 1 **with no message at all**. This happened mid-phase to
   both builds. With the final text the split no longer happens, and plain builds pass. I
   worked around it at the time with `max_print_line=10000` in the environment, without editing
   the script. Proposed one-line fix: `export max_print_line=10000` next to `TEXINPUTS`.
2. `scripts/paper_tables.py:255,273`: `artifact\'s` in a raw string. The IEEE PDF
   (`paper/`) has the same stray accent.
3. Appendix P.2's first paragraph opens "Three contemporaneous systems overlap substantially"
   but discusses only one (Verified Tool Calls); the three are in the next paragraph. Its count
   may be wrong. I did not touch it, because the prompt asked only for the second opening.
4. Appendix B.3 says the body's related-work section has "three subsections". It has none; they
   are in Appendix P.
5. Appendices C and I share a title ("Why the provably-empty cell is not resolved…"). They are
   two sections with overlapping content (`supp:provable`, `supp:provable-detail`).
6. Figure 2(a): the "0.351" annotation sits under the legend's dashed sample, and "0.200"
   touches the axes frame. Both predate this phase.
7. Figure 3 (appendix, `supp:fig:trade`) uses a sans font that does not match the rest of the
   paper. Other figures were out of scope.
8. The normal build's main text is exactly 8.00 pages. Any growth in the body will fail the
   page gate.
9. Comments in `main.tex` and `appendix.tex` still mention IEEE/TSE and the manuscript. They do
   not print. They would ship only if the LaTeX source were ever added to a supplement, and it
   currently is not.

## Search hits and decisions

Search over `paper-icml/**/*.tex|.bib` before the phase. Hits inside `.sty` files and
`journal = {…}` field values are omitted from the "kept" rows below and are not applicable.

| file:line (pre-phase) | string | decision |
|---|---|---|
| appendix.tex:42–44 | supplemental, IEEE Computer Society | **rewrite** (sentence deleted; false for ICML) |
| appendix.tex:50 | compiled separately | **rewrite** (sentence deleted) |
| appendix.tex:55 | manuscript | **rewrite** → "main text" |
| sections/06-evaluation.tex:120 | revision | **rewrite** → "introduce that margin here" |
| appendix.tex:234 | previously reported | **rewrite** (paragraph title) |
| appendix.tex:267–276 | earlier draft / that draft (B4 AUTH) | **rewrite**: the lesson kept as a fact about the partial collection |
| appendix.tex:348 | earlier draft (30 % regime) | **rewrite** (clause deleted; the collection fact is kept) |
| appendix.tex:493 | earlier framing of this paper | **rewrite** |
| appendix.tex:1013/1222/1649 | "material moved from the main text" | **rewrite** (titles) |
| appendix.tex:1645 | manuscript | **rewrite** → paper |
| appendix.tex:1758, 2821 | supplementary comparison | **rewrite** → `\cref{supp:tab:related}` |
| appendix.tex:1830, 1839, 1873, 2016, 2208, 2212, 2221, 2246, 2621, 3167, 3323, 3403, 3439, 3448, 3499 | supplementary (material) | **rewrite** → the matching appendix `\cref` |
| appendix.tex:2012 | "being moved" | **rewrite** |
| appendix.tex:2014 | earlier version … reported | **rewrite** |
| appendix.tex:2074 | earlier draft | **rewrite** (lesson kept: naming a fault is not injecting it) |
| appendix.tex:2405 | earlier draft | **rewrite** (fact about the three-run figure kept) |
| appendix.tex:2476 | earlier version … was criticized | **rewrite** (clause deleted; "a single collection cannot see" kept) |
| appendix.tex:3086, 3091 | manuscript | **rewrite** → paper |
| appendix.tex:3092 | revision ("framing revision") | **keep**: describes a class of drift the number gate catches, not this paper's history |
| sections/09-artifact.tex:5 | manuscript | **rewrite** → paper (normal branch); anonymous branch rewritten (item 6) |
| appendix.tex:2118 | journal (ext4 journal) | n/a (file-system term) |
| appendix.tex:2769 | journals (Restate) | n/a (verb) |
| refs.bib `journal =` fields (×19), refs.bib:135, :385 | journal | n/a (bibliographic field / comment) |
| main.tex:2,4,5,23,27–35,41,74,89,309 | IEEE, TSE, manuscript, supplementary | keep: comments, not printed |
| appendix.tex:5,6,8,14,17,23,24,26,96,382,481,682–689 | IEEE, supplementary, manuscript, compiled separately | keep: comments, not printed |
| sections/08-threats.tex:7–8 | supplementary | keep: comment, not printed |

PDF text after the phase (`pdftotext`, both builds): 0 hits for IEEE, Computer Society,
compiled separately, this revision, earlier draft, previously reported, earlier version, prior
draft, this draft, was criticized, supplemental, supplementary, manuscript, TSE. One hit for
"revision" ("framing revision", kept above).

## Removed pointers

Body "(see also …)" count: **10 before → 5 after.**

| file | removed pointer | why it only pointed |
|---|---|---|
| sections/03-model.tex | `(see also \cref{app:model-total})` after "…not as the strongest" | restates totality; no evidence |
| sections/04-protocol.tex | `(see also \cref{app:protocol-unusable})` | elaboration of the unusable-read rule |
| sections/04-protocol.tex | `(see also \cref{app:protocol-mc-red})` | the next sentence already points to `app:protocol-mc`, which contains it |
| sections/06-evaluation.tex | `(see also \cref{app:eval-systems})` | descriptor detail; no claim depends on it |
| sections/08-threats.tex | `(see also \cref{app:threats-escalation})` | a related limitation, not evidence for the sentence |

## Rewritten sentences (before and after)

Generated from the exact-match edit log (each edit asserted exactly one match before applying).
Four further edits are not in this log: the Table 1 input wrapper
(`{\def\'{'}\expandafter\def\csname @acci\endcsname{'}% \input{generated/table-outcomes}}`, was
`\input{generated/table-outcomes}`); `\textsc{authoritative}` → `\textsc{authori\-tative}` in
03-model.tex; the four `refs.bib` entries; and the figure's `set_ylabel`
(`"share of arm C ambiguity removed"` → `"share of arm C\nambiguity removed"`).

1. `paper-icml/appendix.tex` -- item 1 (venue / supplemental wording)
   - before:

```tex
This document holds material referenced from the main paper but not required to
follow its argument:
```

   - after:

```tex
The first sections of this appendix hold material referenced from the main
paper but not required to follow its argument:
```

2. `paper-icml/appendix.tex` -- item 1 (venue / supplemental wording)
   - before:

```tex
during collection. It is submitted as supplemental material rather than as an
appendix because IEEE Computer Society guidance treats an appendix as
supplemental material to be submitted separately, and excludes it from the page
count.
```

   - after:

```tex
during collection.
```

3. `paper-icml/appendix.tex` -- item 1 (venue / supplemental wording)
   - before:

```tex
and is checked by the same gate. Section names in
the main paper are given in words rather than as cross-references, because the
two documents are compiled separately.
```

   - after:

```tex
and is checked by the same gate.
```

4. `paper-icml/appendix.tex` -- item 1 (venue / supplemental wording)
   - before:

```tex
Three floats live here rather than in the manuscript, each with a pointer left
in the section that used it. They are reproduced without change; only their
location moved.
```

   - after:

```tex
Three floats are placed here rather than in the main text, each referenced
from the section that uses it.
```

5. `paper-icml/sections/06-evaluation.tex` -- item 2 (draft history)
   - before:

```tex
We
introduce that margin in this revision; it was not preregistered
```

   - after:

```tex
We
introduce that margin here; it was not preregistered
```

6. `paper-icml/appendix.tex` -- item 2 (draft history)
   - before:

```tex
\paragraph{B3 is not the negative control this paper previously reported}
```

   - after:

```tex
\paragraph{B3 is not the negative control its pooled counts suggest}
```

7. `paper-icml/appendix.tex` -- item 2 (draft history)
   - before:

```tex
collected, and completing them corrected the value.} In an earlier
      draft B4's \textsc{auth} cell held twenty executions and B4b had none, so
      that cell printed as a dash.
```

   - after:

```tex
collected, and completing them corrected the value.} In the partial
      collection B4's \textsc{auth} cell held twenty executions and B4b had none,
      so B4b's cell had no value to print.
```

8. `paper-icml/appendix.tex` -- item 2 (draft history)
   - before:

```tex
the earlier
      twenty executions came from a \emph{single} crash point, so the figure
      that draft quoted was not a wide interval
```

   - after:

```tex
the partial
      cell's twenty executions came from a \emph{single} crash point, so the figure
      they gave was not a wide interval
```

9. `paper-icml/appendix.tex` -- item 2 (draft history)
   - before:

```tex
It was implemented but
      uncollected in an earlier draft. The deployment sweep collected it at
```

   - after:

```tex
The deployment sweep collected it at
```

10. `paper-icml/appendix.tex` -- item 2 (draft history)
   - before:

```tex
Three points, and the third is the one the earlier framing of this paper
concealed.
```

   - after:

```tex
Three points, and the third is the one a single overhead figure conceals.
```

11. `paper-icml/appendix.tex` -- item 2 (draft history)
   - before:

```tex
\section{System and failure model: material moved from the main text}
```

   - after:

```tex
\section{System and failure model: further detail}
```

12. `paper-icml/appendix.tex` -- item 2 (draft history)
   - before:

```tex
\section{The protocol: material moved from the main text}
```

   - after:

```tex
\section{The protocol: further detail}
```

13. `paper-icml/appendix.tex` -- item 2 (draft history)
   - before:

```tex
\section{Evaluation: material moved from the main text}
```

   - after:

```tex
\section{Evaluation: further detail}
```

14. `paper-icml/appendix.tex` -- item 2 (draft history)
   - before:

```tex
a gate that rebuilds the manuscript and re-derives every number in
```

   - after:

```tex
a gate that rebuilds the paper and re-derives every number in
```

15. `paper-icml/appendix.tex` -- item 2 (draft history)
   - before:

```tex
travel with the cell and are not softened by being moved: attributing the
```

   - after:

```tex
travel with the cell and are not softened here: attributing the
```

16. `paper-icml/appendix.tex` -- item 2 (draft history)
   - before:

```tex
B3 is
not the negative control an earlier version of this paper reported it to be,
because
```

   - after:

```tex
B3 is
not the negative control its pooled counts made it appear to be, because
```

17. `paper-icml/appendix.tex` -- item 2 (draft history)
   - before:

```tex
An earlier draft of this
paper stopped there, naming a fault it had not injected. We now inject it.
```

   - after:

```tex
Naming a fault is not
injecting it, so we inject it.
```

18. `paper-icml/appendix.tex` -- item 2 (draft history)
   - before:

```tex
An earlier draft of this
paper quoted that remainder as a point figure of about thirty milliseconds; it
rested on three runs per arm, and twelve more did not confirm it.
```

   - after:

```tex
A point figure of about thirty
milliseconds for that remainder rested on three runs per arm, and twelve more
did not confirm it.
```

19. `paper-icml/appendix.tex` -- item 2 (draft history)
   - before:

```tex
see and which the earlier version of this result was criticized for not
reporting, collapses
```

   - after:

```tex
see, collapses
```

20. `paper-icml/appendix.tex` -- item 2 (draft history)
   - before:

```tex
The artifact's build script builds the manuscript and runs that
```

   - after:

```tex
The artifact's build script builds the paper and runs that
```

21. `paper-icml/appendix.tex` -- item 2 (draft history)
   - before:

```tex
the manuscript has drifted from the results.
```

   - after:

```tex
the paper has drifted from the results.
```

22. `paper-icml/appendix.tex` -- item 1 (venue / supplemental wording)
   - before:

```tex
Each configuration lands in the corner the supplementary comparison assigns
it,
```

   - after:

```tex
Each configuration lands in the corner \cref{supp:tab:related} assigns
it,
```

23. `paper-icml/appendix.tex` -- item 1 (venue / supplemental wording)
   - before:

```tex
corner the supplementary comparison assigns it.
```

   - after:

```tex
corner \cref{supp:tab:related} assigns it.
```

24. `paper-icml/appendix.tex` -- item 1 (venue / supplemental wording)
   - before:

```tex
The supplementary material plots the same executions as one bar pair per system,
```

   - after:

```tex
\Cref{supp:fig:trade} plots the same executions as one bar pair per system,
```

25. `paper-icml/appendix.tex` -- item 1 (venue / supplemental wording)
   - before:

```tex
conservatism becomes visible; the supplementary material gives the full
decomposition
```

   - after:

```tex
conservatism becomes visible; \cref{tab:ambiguity-by-crashpoint} gives the full
decomposition
```

26. `paper-icml/appendix.tex` -- item 1 (venue / supplemental wording)
   - before:

```tex
The supplementary material, under \emph{Why the provably-empty
cell is not resolved}, gives the probe detail
```

   - after:

```tex
\Cref{supp:provable} gives the probe detail
```

27. `paper-icml/appendix.tex` -- item 1 (venue / supplemental wording)
   - before:

```tex
The supplementary material carries the
per-session tables
```

   - after:

```tex
\Cref{supp:uncontrolled} carries the
per-session tables
```

28. `paper-icml/appendix.tex` -- item 1 (venue / supplemental wording)
   - before:

```tex
\paragraph{What the barrier costs, and the supplementary
prices it}
```

   - after:

```tex
\paragraph{What the barrier costs, and where it is priced}
```

29. `paper-icml/appendix.tex` -- item 1 (venue / supplemental wording)
   - before:

```tex
The supplementary material, under \emph{What the
barrier costs}, gives the three measured points
```

   - after:

```tex
\Cref{supp:deployment} gives the three measured points
```

30. `paper-icml/appendix.tex` -- item 1 (venue / supplemental wording)
   - before:

```tex
whose interval is in the supplementary.
```

   - after:

```tex
whose interval is in \cref{supp:deployment}.
```

31. `paper-icml/appendix.tex` -- item 1 (venue / supplemental wording)
   - before:

```tex
rather than scored; the supplementary material, under \emph{RQ4: recovery},
gives
```

   - after:

```tex
rather than scored; \cref{supp:rq4}
gives
```

32. `paper-icml/appendix.tex` -- item 1 (venue / supplemental wording)
   - before:

```tex
the
supplementary material prices that configuration explicitly.
```

   - after:

```tex
\cref{supp:deployment} prices that configuration explicitly.
```

33. `paper-icml/appendix.tex` -- item 1 (venue / supplemental wording)
   - before:

```tex
the deployment table in the supplementary material; or
```

   - after:

```tex
the deployment table in \cref{supp:deployment}; or
```

34. `paper-icml/appendix.tex` -- item 1 (venue / supplemental wording)
   - before:

```tex
the supplementary material gives each incident in full.
```

   - after:

```tex
\cref{supp:incidents} gives each incident in full.
```

35. `paper-icml/appendix.tex` -- item 1 (venue / supplemental wording)
   - before:

```tex
The supplementary material enumerates six named gaps:
```

   - after:

```tex
\Cref{supp:coverage} enumerates six named gaps:
```

36. `paper-icml/appendix.tex` -- item 1 (venue / supplemental wording)
   - before:

```tex
in the supplementary's deployment table are the earlier three-run cells
```

   - after:

```tex
in the deployment table of \cref{supp:deployment} are the earlier three-run cells
```

37. `paper-icml/appendix.tex` -- item 1 (venue / supplemental wording)
   - before:

```tex
sweep reported in the supplementary material, where
```

   - after:

```tex
sweep reported in \cref{supp:coverage}, where
```

38. `paper-icml/appendix.tex` -- item 1 (venue / supplemental wording)
   - before:

```tex
(the supplementary material, \emph{RQ4: recovery})
```

   - after:

```tex
(\cref{supp:rq4})
```

39. `paper-icml/appendix.tex` -- item 8 (related work)
   - before:

```tex
Three contemporaneous systems bound the comparison. LogAct durably exposes
```

   - after:

```tex
Three further systems bound the comparison. LogAct durably exposes
```

40. `paper-icml/sections/07-related.tex` -- item 8 (related work)
   - before:

```tex
Of the fourteen mechanisms placed against three questions in
\cref{app:related} --- what each requires of the endpoint, whether it can
report \emph{unknown}, and its residual when its assumption fails --- only
AEP answers \emph{no} to the first and \emph{yes} to the second.
```

   - after:

```tex
Of the fourteen mechanisms of the appendix's \cref{supp:tab:related}, placed against three
questions in \cref{app:related} --- what each requires of the endpoint,
whether it can report \emph{unknown}, and its residual when its assumption
fails --- only AEP answers \emph{no} to the first and \emph{yes} to the second.
```

41. `paper-icml/sections/03-model.tex` -- item 7 (pointer removed)
   - before:

```tex
not as the strongest
(see also \cref{app:model-total}). The per-class
```

   - after:

```tex
not as the strongest.
The per-class
```

42. `paper-icml/sections/04-protocol.tex` -- item 7 (pointer removed)
   - before:

```tex
a rise cannot be told apart from a foreign write
(see also \cref{app:protocol-unusable}).
```

   - after:

```tex
a rise cannot be told apart from a foreign write.
```

43. `paper-icml/sections/04-protocol.tex` -- item 7 (pointer removed)
   - before:

```tex
or is a non-vacuity
witness (see also \cref{app:protocol-mc-red}).
```

   - after:

```tex
or is a non-vacuity
witness.
```

44. `paper-icml/sections/06-evaluation.tex` -- item 7 (pointer removed)
   - before:

```tex
the differences differ (see also \cref{app:eval-systems}).
```

   - after:

```tex
the differences differ.
```

45. `paper-icml/sections/08-threats.tex` -- item 7 (pointer removed)
   - before:

```tex
not a result of this evaluation
(see also \cref{app:threats-escalation}).
```

   - after:

```tex
not a result of this evaluation.
```

46. `paper-icml/sections/09-artifact.tex` -- item 6 (Section 8 / appendix Q)
   - before:

```tex
The public repository \artifactavail{} contains the implementation, evaluation
harness, mock provider, baseline systems, analysis pipeline, manuscript source,
and the tracked derived analysis products used by the number generator. It does
\emph{not} contain the raw run directories, which are bulk data: those are
carried by a separate archive, \archiveavail{}.
```

   - after:

```tex
\ifanonymous
The anonymous review supplement contains the implementation, evaluation
harness, mock provider, baseline systems, analysis pipeline, formal model, the
frozen derived analysis products used by the number generator, and the
generated number and table files the paper reads. It does \emph{not} contain
the raw run directories, which are bulk data held in a separate archive.
\else
The public repository \artifactavail{} contains the implementation, evaluation
harness, mock provider, baseline systems, analysis pipeline, paper source,
and the tracked derived analysis products used by the number generator. It does
\emph{not} contain the raw run directories, which are bulk data: those are
carried by a separate archive, \archiveavail{}.
\fi
```

47. `paper-icml/appendix.tex` -- item 6 (Section 8 / appendix Q)
   - before:

```tex
and \emph{that re-analysis has not been repeated for the extension}.
% Numbers discipline
```

   - after:

```tex
and \emph{that re-analysis has not been repeated for the extension}.
\ifanonymous Neither archive is part of the review supplement, which carries
the run manifests and frozen analysis products but no run directory.\fi
% Numbers discipline
```


## Raw outputs

Old PDF (phase 79) through the new detector:
```
/tmp/…/before/main-anon.pdf: 2 stray acute accent(s): artifactś, artifactś
exit=1
```
Source check with the wrapper temporarily removed (then restored):
```
E       AssertionError: assert 'table-outcomes' in set()
FAILED tests/test_icml_no_stray_accent.py::test_every_accent_macro_in_icml_inputs_is_neutralised
FAILED tests/test_icml_no_stray_accent.py::test_source_check_fails_without_the_neutralisation
```
Final PDFs:
```
paper-icml/main.pdf: 0 stray acute accent(s)
paper-icml/main-anon.pdf: 0 stray acute accent(s)
are in the artifact’s per-cell metrics. AUTH/POS - ONLY/NONE are the reconciliation capabilities of Table 9. …
```
Figure:
```
09593e70840033e33e633fecba5e1b3924be896cae7da8b332c51894ddd4ca00  paper-icml/figures/n1-outcomes.pdf   (run 1)
09593e70840033e33e633fecba5e1b3924be896cae7da8b332c51894ddd4ca00  paper-icml/figures/n1-outcomes.pdf   (run 2)
IDENTICAL
check_n1_figure_matches_macros: figure and numbers-n1.tex agree on 11 macro(s).
CAZMNT+STIXGeneral-Regular   CID TrueType      emb yes
ULFRWO+STIXGeneral-Italic    CID TrueType      emb yes
BPXLFM+TeXGyreTermes-Regular CID Type 0C (OT)  emb yes
FARGTQ+TeXGyreTermes-Regular CID Type 0C (OT)  emb yes
```
References (anonymous PDF text):
```
Khan, S. Resume means resume: … semantics in workflow persistence layers. arXiv preprint arXiv:2608.03836, 2026.
Li, J. Where does exactly-once live? … agents. arXiv preprint arXiv:2609.29095, 2026.
Trofimov, A. and Novikov, B. Agent recovery gone wrong: … arXiv preprint arXiv:2611.31554, 2026.
Richardson, C. Pattern: Transactional outbox. Microservices.io, n.d.
bibtex before: Warning--empty year in richardson-transactional-outbox   (There was 1 warning)
bibtex after:  main.blg 0 warnings, main-anon.blg 0 warnings
```
Builds (final, plain command):
```
normal: exit 0 — main text before the 'Impact Statement' heading: 8.00 pages (limit 8); PASS; build clean (main)
anon:   exit 0 — main text: 7.97 pages (limit 8); PASS anonymous PDF names nobody; build clean (main-anon)
both:   undefined refs/cites none; settled after 3 passes; repo paths PASS; AI language PASS;
        lattice agree on 4; N1 agree on 11; prose numbers 53 hit(s); 44 allowlisted, 9 baselined, 0 failing
```
Mid-phase silent build failure (finding 1), traced with `bash -x`:
```
++ grep -oE '\([^() ]*main-anon\.bbl' main-anon.log
+ bbl_opens=
+ cleanup
log: [8 </…/figures/n1-outcomes.pdf>] (./main-anon.b
     bl
```
Readiness (`bash scripts/check_icml_submission_ready.sh`, final):
```
PASS  01 PDF build (normal)
PASS  02 PDF build (anonymous)
PASS  03 page gate
PASS  04a US letter page size (docs/41 F4)
PASS  04b file size under 50 MB (docs/41 F2)
PASS  04c all fonts embedded (ICML AuthorInstructions, docs/41 F3)
PASS  04d no Type 3 fonts
PASS  04e total page count
PASS  04f References heading located
PASS  04g PDF metadata anonymous (every DocInfo key empty)
PASS  04h anonymous byline 'Anonymous Authors' present
PASS  05a no leftover markers in sources
PASS  05b no leftover markers in the PDF text
PASS  06 no undefined citation / reference in main-anon.log
PASS  07a supplement built from HEAD
PASS  07c supplement sha256
PASS  07b supplement passes the audit gate
FAIL  08a tracked files in paper-icml/scripts/formal/aep_core clean
        10 modified; HEAD-built PDF/supplement would not match the tree
        modified: paper-icml/appendix.tex
        modified: paper-icml/figures/n1-outcomes.pdf
        modified: paper-icml/refs.bib
        modified: paper-icml/sections/03-model.tex
        modified: paper-icml/sections/04-protocol.tex
        modified: paper-icml/sections/06-evaluation.tex
        modified: paper-icml/sections/07-related.tex
        modified: paper-icml/sections/08-threats.tex
        modified: paper-icml/sections/09-artifact.tex
        modified: scripts/gen_n1_outcomes_figure.py
PASS  08b HEAD commit
PASS  09 OpenReview abstract matches PDF
PASS  09 OpenReview metadata written
commit checked: e5b6dfa04c8beb5f25c7e0862805b9f3806660ad  (phase-80-icml-polish)
```
exit 1: 08a only, caused by the uncommitted changes of this phase.

Tests:
```
targeted (10 files, -q -ra): 216 passed in 21.02s
full (CI command): 4 failed, 3275 passed, 3 skipped, 3 warnings in 138.97s; Total coverage: 91.55%
FAILED tests/test_b5_collect_contract.py::test_the_five_applicable_points_arm_five_distinct_positions
FAILED tests/test_b5_collect_contract.py::test_the_session_plan_records_the_point_each_cell_will_arm
FAILED tests/test_b5_collect_contract.py::test_the_recorded_crash_point_is_the_vocabulary_frozen_cells_use
FAILED tests/test_scripted_plan_is_frozen.py::test_the_corpus_is_not_empty
SKIPPED [1] tests/test_planner_cost_criterion.py:154: archived collections live outside the repository
SKIPPED [1] tests/test_scripted_plan_is_frozen.py:110: got empty parameter set for (run)
SKIPPED [1] tests/test_scripted_plan_is_frozen.py:141: got empty parameter set for (run)
```

## Files created or modified

Created: `prompts/phase-80-icml-polish-2026-12-17.md`, `tests/test_icml_no_stray_accent.py`,
`reports/phase-report-80-icml-polish-2026-12-17.md`.
Modified (tracked): `paper-icml/appendix.tex`, `paper-icml/refs.bib`,
`paper-icml/sections/{03-model,04-protocol,06-evaluation,07-related,08-threats,09-artifact}.tex`,
`paper-icml/figures/n1-outcomes.pdf`, `scripts/gen_n1_outcomes_figure.py`, `docs/42-icml-build.md`.
Regenerated (untracked build outputs): `paper-icml/main{,-anon}.{pdf,log,bbl,blg}`.
`paper-icml/figures/n1-outcomes.data.json` was rewritten by the generator with identical bytes
(no diff). Not touched: `paper/`, `experiments/`, `aep_core/`, `formal/`, the build and
supplement scripts, and `reports/phase-report-63-…`.

## Environment

WSL2 Ubuntu (kernel 6.18.58.1-microsoft-standard-WSL2), `~/aep`, branch `phase-80-icml-polish`,
HEAD `e5b6dfa04c8beb5f25c7e0862805b9f3806660ad`. pdfTeX 3.141592653-2.6-1.40.28 (TeX Live
2025/Debian), pdftotext 26.01.0, Python 3.13.0 (uv, `--frozen`). Full suite against Redis at
`127.0.0.1:6381/15` (`AEP_PHASE2_REDIS_INTEGRATION=1`, container `aep-phase2-redis72`).
