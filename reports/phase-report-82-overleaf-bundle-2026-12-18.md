# Phase 82 (ICML-12): self-contained Overleaf bundle

Date: 2026-12-18. Branch: phase-82-overleaf. Nothing is committed. The
prompt is saved at `prompts/phase-82-overleaf-bundle-2026-12-18.md`.

## Result

`overleaf-icml/` and `overleaf-icml.zip` are a flat, anonymous Overleaf
project. Copied to a temporary directory outside the repository, the
bundle compiles with plain `pdflatex`, `bibtex` and `pdflatex`. There is
no TEXINPUTS, BSTINPUTS or BIBINPUTS, and `max_print_line=10000` is set.
The output matches `paper-icml/main-anon.pdf` on every compared measure:

| measure | main-anon.pdf | bundle main.pdf |
|---|---|---|
| total pages | 46 | 46 |
| References starts on page | 9 | 9 |
| main text (before Impact Statement), page units | 7.97 | 7.97 |
| `pdftotext -raw`, whitespace-normalised | 38942 words | identical (empty diff) |

The labels settled after 4 pdflatex passes: the standard 2 after bibtex,
plus 1 rerun because the log asked for one. The local build also needs a
4th pass (docs/42 §18), and latexmk on Overleaf reruns the same way.

## Bundle

- Files: 33 (527,576 bytes uncompressed). They are `main.tex`,
  `appendix.tex`, `refs.bib`, `README.txt`, `icml2027.sty`,
  `icml2027.bst`, `fancyhdr.sty`, `algorithm.sty`, `algorithmic.sty`,
  9 files in `sections/`, 8 in `figures/` (3 figure PDFs, 2 TikZ `.tex`
  files, 3 `.data.json` companions) and 7 in `generated/` (`numbers.tex`,
  `numbers-n1.tex` and 5 tables).
- `overleaf-icml.zip`: 195,134 bytes. sha256
  `e608ee65c9e83cfc067e0fc4c816cf12d4bb946fec21bc78261c9fccc956c881`.
  Two builds give the same bytes. Every entry is dated 1980-01-01
  00:00:00, with no extras or comments. The extracted zip equals the
  folder (`diff -r` is clean).
- Paths stay the same as in the sources, so `\input{generated/numbers}`
  and `\includegraphics{figures/...}` resolve from the project root
  without edits.
- `main.tex` is the only file that is not a byte copy. A header defines
  `\ANONYMOUS` and sets the three pdfTeX primitives from the
  `--anonymous` build. The `\else` branch of each `\ifanonymous` is
  removed (2 branches), along with the 4 archive-DOI macro lines. The
  author name, affiliation, e-mail, repository URL and DOI are therefore
  absent from the bundle source, not merely left out of the typeset
  output.

## Zip listing and audit

- No `.git`, `.scratch`, `__pycache__` or `.DS_Store` entry. No absolute
  or `..` entry name.
- A content grep for `/home/`, `/Users/`, `C:\`, `/mnt/c`, the user name,
  the host name and `github.com` found nothing.
- The identifier audit uses the needles of
  `scripts/check_anonymous_supplement.py` and found 0 problems.
- There is one new, named exemption, which applies to the bundle only:
  the BibTeX field `author = {Sajjad Khan}` in `refs.bib`. This is the
  same cited work the PDF gate already exempts as `Khan, S.` /
  `Khan, 2026`. A test shows that the same surname with another given
  name still fails.

## Gates shown failing on a broken input

| gate | broken input (scratch copy) | result |
|---|---|---|
| drift `--check` | one line appended to `sections/07-related.tex` | rc=1, `differs: sections/07-related.tex`, zip differs |
| drift `--check` | bytes appended to `figures/icml-fig-trade-by-system.pdf` | rc=1, `differs: figures/icml-fig-trade-by-system.pdf` |
| drift `--check` | unchanged copy (control) | rc=0 |
| compile check | one sentence injected after the §7 heading | rc=1. `main_pages` 7.97 vs 8.0, and the text differs (diff shows the sentence plus reflow) |
| identifier audit | author name in an added entry, plus `.DS_Store` | 4 problems (3 identifier hits, 1 forbidden entry) |
| `--private` | `--out overleaf-icml` | rc=2, refused |
| resolver | `\input{generated/nope}` | BundleError, does not resolve |
| resolver | `\input` of an untracked `paper/generated/extra.tex` | BundleError, untracked build inputs |
| resolver | duplicate `numbers.tex` under `paper-icml/sections/generated/` | BundleError, ambiguous |
| transform | source with no `\ifanonymous ... \else` | BundleError |

All of these failure cases are also pytest cases in
`tests/test_overleaf_bundle.py` (25 tests). The drift test fails when a
section, a figure or `generated/numbers.tex` changes on a scratch copy.

## Checks

- `bash scripts/build_icml_paper.sh`: build clean, 46 pages, main text
  8.00 pages, every gate passes.
- `bash scripts/build_icml_paper.sh --anonymous`: build clean, 46 pages,
  main text 7.97 pages (8.0 or less, as required), every gate passes,
  including anonymity.
- `scripts/check_icml_submission_ready.sh`: every item passes except
  `08a` (working tree not clean), which is expected because nothing is
  committed.
- Targeted tests: `tests/test_overleaf_bundle.py` and
  `tests/test_anonymous_supplement_gate.py` give 31 passed.
- Full suite: 3280 passed, 37 skipped and 4 failed. The 4 failures are
  exactly the known ones: `test_the_corpus_is_not_empty` and the three
  `test_b5_collect_contract` tests.

## Supplement

The supplement audit flags `scripts/build_overleaf_bundle.py` (6 `Khan`
hits, all from the cited-work exemption literal and its comment). So the
new scripts are not added to the supplement. Because `scripts/` and
`tests/` are blanket includes, I added `build_overleaf_bundle.py`,
`build_overleaf_bundle.sh` and `tests/test_overleaf_bundle.py` to
`EXCLUDE_EXACT` in `scripts/build_anonymous_supplement.py`. Without this
they would enter the supplement once committed. The test imports the
builder, so it would be broken there anyway. After the change, the
readiness items 07a and 07b still pass.

## Files

New: `scripts/build_overleaf_bundle.py`, `scripts/build_overleaf_bundle.sh`,
`tests/test_overleaf_bundle.py`, `overleaf-icml/` (33 files),
`overleaf-icml.zip`, `prompts/phase-82-overleaf-bundle-2026-12-18.md` and
this report.
Changed: `docs/42-icml-build.md` (new §19) and
`scripts/build_anonymous_supplement.py` (3 exclude entries).
Not touched: `paper/`, `experiments/results/`, `formal/`, `aep_core/` and
the phase-63 report. The rebuilt `paper-icml/` PDFs show no tracked
change.

## Caveats and blocked items

- Nothing is blocked.
- I did not compile on Overleaf itself; there is no access from here. The
  equality check reproduces Overleaf's conditions locally: plain
  pdflatex, no search-path variables, bundle root as the working
  directory. It uses TeX Live 2025. Another TeX Live year on Overleaf
  could move line breaks, and `README.txt` says so.
- After a paper change, the order is: rebuild `main-anon.pdf`, then run
  `bash scripts/build_overleaf_bundle.sh`. Otherwise the compile check
  compares against a stale reference. The drift test catches a stale
  bundle but not a stale `main-anon.pdf`.
