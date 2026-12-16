# Phase 66 (ICML-3b): fix the ICML build script — report

Prompt: `prompts/phase-66-icml-build-fix-2026-12-16.md` (saved verbatim, phase number filled in only in the file name).
Date: 2026-12-16. Branch `phase-65-icml-port`. No git command that writes was run.

## Asked

Fix `scripts/build_icml_paper.sh` so the ICML build resolves `paper/generated/` and `paper/figures/`. Make LaTeX/bibtex failures loud. Remove the stray artefacts from `paper-icml/` and ignore them in `.gitignore`. Build the normal and anonymous PDFs, run the anonymity gate (anonymous passes, normal fails), get the two ICML test files to zero skips and zero failures, and run the full suite.

## Done

1. **Root cause found. It differs from the prompt's diagnosis.** The script's TEXINPUTS already had `${PAPER_IEEE}//`. A manual first pass with that exact TEXINPUTS exits 0, and its log shows `(/home/demo_account/aep/paper/generated/numbers.tex)`. The failing step was **bibtex**, which exited 2 with:
   ```
   I couldn't open style file icml2027.bst
   ---line 284 of file main.aux
   ```
   bibtex looks up `.bst` files through `BSTINPUTS`, not `TEXINPUTS`. The vendored `paper-icml/icml2027.bst` is found only when bibtex runs from `paper-icml/`, which is what the author's hand build did. Under `set -euo pipefail`, with `>/dev/null`, this showed up as a bare exit 2. The IEEE build never hit it because it uses a `.bst` from the TeX distribution.
   **Fix:** `export BSTINPUTS=".:${PAPER_ICML}:${BSTINPUTS:-}"`. TEXINPUTS is left unchanged (step 2's goal, resolving generated/ and figures/ from paper/ without copying, was already met). Nothing is copied into `paper-icml/`.
2. **Loud failures.** A `run_tex` wrapper runs every pdflatex/bibtex pass. On a non-zero exit it copies the log to `.scratch/paper-icml-build/last-failure/<job>-<pass>.log` (the EXIT trap deletes the build dir, so the log must be copied out). It prints the first `!` lines with two lines of context (bibtex: its error lines; if there is no `!` line, the log tail), prints the retained path, and exits with the tool's status. Demos A–C below show it.
3. **Cross-references settle (found while measuring, in scope: the build script).** After the third pass the log still said `LaTeX Warning: Label(s) may have changed. Rerun to get cross-references right.` The old gate did not catch this. The script now reruns pdflatex while the log asks for it, up to pass 5. A new gate, `cross-references settled`, fails the build if the request is still in the final log. The measured build settles after 4 passes. Demo D shows the gate failing when the rerun loop is disabled.
4. **`getcwd()` noise.** The old script printed `sh: 0: getcwd() failed` on exit because the trap deleted the cwd. `cleanup` now `cd`s to `$ROOT` first.
5. **Artefacts removed** from `paper-icml/`: `main.aux main.bbl main.blg main.log main.out main.pdf`. Only sources remain (`*.tex *.sty *.bst refs.bib sections/`).
6. **`.gitignore`**: added `paper-icml/*.{aux,bbl,blg,log,out,toc,pdf,synctex.gz,fls,fdb_latexmk}` and `paper-icml/.*.stage.*`. **The convention followed is `paper/`'s:** sources are tracked, build products **and built PDFs** are ignored (`paper/*.pdf` is ignored; PDFs ship with a release). Checked with `git check-ignore -v`: `main.pdf`, `main-anon.log` and a stage file are ignored; `main.tex` and `icml2027.bst` are not.
7. **`docs/42-icml-build.md`**: new §7 records the cause, the fixes and the open blockers. §6 (TeX Live missing) is left as history and §7 says it is resolved.

## Not done and why

**BLOCKED: neither build promotes a PDF, and the two real-build tests still fail.** LaTeX now compiles both variants cleanly (exit 0 on every pass, no undefined references or citations, labels settled). The build then refuses to promote because of gates whose fixes are in files this prompt puts out of scope:

| # | Gate | Failure | Where the fix lives (out of scope) |
|---|---|---|---|
| B1 | AI-language (both builds) | `generative-AI term 'LLM'` in "…improve LLM agent reliability under non-atomic failures." | `scripts/check_no_ai_language.py`: `EXEMPT_CITATIONS` is matched per extracted line. In the ICML two-column layout the cited title `mansoor2026verified` wraps, so the exempt prefix "verified tool calls improve llm agent reliability" is not on one line. Proposed fix: match exemptions on whitespace-normalised text that spans line breaks, and add a test with a wrapped title. |
| B2 | Anonymity: `/Title`, `/Keywords` populated | DocInfo carries the paper title and keywords | `paper-icml/main.tex`: `\icmltitle` (sty l.366) and `\icmlkeywords` (sty l.548) call `\hypersetup` *after* the preamble wipe on main.tex l.133. Proposed: repeat the `\hypersetup{pdftitle={},pdfkeywords={}}` wipe after `\icmlkeywords` in the anonymous branch. (Or decide that title and keywords are not identifying and relax `_DOCINFO_KEYS`. That decision belongs to the author.) |
| B3 | Anonymity: "Anonymous" byline missing | the anonymous build prints no byline | `paper-icml/main.tex` l.174–176: the anonymous `icmlauthorlist` is empty, and icml2027.sty prints "Anonymous Authors" only from inside `\icmlauthor` (sty l.454–462). Proposed: put one `\icmlauthor{Anonymous Author}{anon}` in the anonymous branch. |
| B4 | Anonymity: needle derivation is wrong for the ICML layout | `'aep'` hit (from `aep_core`, `aep:*`), plus, when `--public main.pdf` is given, `'1. Introduction'` and `'Introduction'` hits | `scripts/check_icml_anonymity.py` (in scope, deliberately **not** changed): (a) the repo basename `aep` is the protocol's own name, so it can never be absent from the paper; (b) in submission mode the *public* PDF also prints "Anonymous Authors", so `extract_public_byline` picks the line before "Abstract" in pdftotext order, which here is "1. Introduction". Changing which identifiers the gate looks for means deciding what counts as identifying, and test `test_derive_identifiers_includes_repo_root_basename` asserts the basename is a needle. Fixing this alone would not turn the gate green (B2, B3 remain), so I left the gate as it is and did not weaken it. Proposed: drop the bare basename (keep the absolute path), derive the GitHub owner from the public PDF's `github.com/<owner>/` URL, and take the byline from the `\authorname` source macro or `--identity` instead of the typeset first page. |

As a result:
- Step 5: "both builds succeed" is **not met** (exit 1 for both, at the gates). The metrics below come from the script's own staged run (pages, boxes) and from a hand build in the scratchpad with identical TEXINPUTS/BIBINPUTS/BSTINPUTS and pass sequence (file size, pdfinfo, warnings, page positions).
- Step 6: the gate correctly **fails** the non-anonymous PDF (13 problems), but it **also fails** the anonymous PDF (6 problems; see B2–B4). `pytest tests/test_icml_anonymity.py tests/test_check_paper_numbers_icml.py`: **9 passed, 2 failed, 0 skipped**. The two failures are the real-build tests, which fail on the build's exit status (B1, plus B2–B4 for the anonymous one).
- Acceptance "anonymity tests pass with zero skips": **not met** (zero skips, but 2 failures).

## Findings outside scope

- **F1 (= B1–B3)**, above.
- **F2 — page budget.** The main body runs pp. 1–28 and the references pp. 28–30. The `% ICML-APPENDIX-STARTS-HERE` marker sits after `\bibliography{refs}`, so the appendix starts on p. 31. That makes **30 pages before the marker** (body ≈ 27.5 pages, references on pp. 28–30) against ICML's 8-page main-body limit. This is the expected state of a mechanical port (plan docs/41 §7 schedules the cuts), but no gate checks it yet.
- **F3 — bib entry `richardson-transactional-outbox` has an empty year** (`Warning--empty year`). Not fixed, as instructed.
- **F4 — IEEE build has the same silent-failure shape.** `scripts/build_paper.sh` runs pdflatex/bibtex with `>/dev/null` under `set -e`, so a LaTeX error there also exits with no message. Its rerun state was not measured here.
- **F5 — the non-anonymous ICML build is typeset anonymously** ("Anonymous Authors¹", "Anonymous Institution…") because the class is in submission mode. Only its metadata and figure paths identify the author. This is correct for submission, but it makes B4(b) structural rather than incidental.
- **F6 — `docs/42` §5 says the anonymity identifiers come from "the public PDF's byline"**, which (per F5) cannot carry the name in submission mode.

## Raw outputs

### Reproduction of the original failure (old script)
```
$ bash scripts/build_icml_paper.sh
=== pdflatex / bibtex / pdflatex x2 (main, staged) ===
sh: 0: getcwd() failed: No such file or directory
EXIT=2
$ (manual, same env) bibtex main
I couldn't open style file icml2027.bst
---line 284 of file main.aux
 : \bibstyle{icml2027
I found no style file---while reading file main.aux
(There were 2 error messages)
rc=2
```

### Demo A: broken `\input` in a scratch copy (`AEP_PAPER_ICML_DIR=<scratch>/broken`, `sections/03-model` → `sections/03-model-DOES-NOT-EXIST`)
```
BUILD FAILED: pdflatex pass 1 exited with status 1 (main).
first LaTeX errors (lines starting with '!'):
  1083:! LaTeX Error: File `sections/03-model-DOES-NOT-EXIST.tex' not found.
  ...
  1089:! Emergency stop.
  1105:!  ==> Fatal error occurred, no output PDF file produced!
retained log: /home/demo_account/aep/.scratch/paper-icml-build/last-failure/main-pdflatex-pass-1.log
EXIT=1
```
### Demo B: scratch copy without `icml2027.bst`
```
BUILD FAILED: bibtex exited with status 2 (main).
first bibtex errors:
  I couldn't open style file icml2027.bst
  ---line 281 of file main.aux
  I found no style file---while reading file main.aux
  (There were 2 error messages)
retained log: /home/demo_account/aep/.scratch/paper-icml-build/last-failure/main-bibtex.log
EXIT=2
```
### Demo C: the current script with only the `export BSTINPUTS=` line deleted (temporary copy, removed afterwards)
Same output as Demo B, `EXIT=2`. This confirms the missing BSTINPUTS was the whole cause.

### Demo D: rerun loop disabled (`extra_pass=6`, temporary copy, removed afterwards)
```
=== cross-references settled (no rerun request in the final log) ===
LaTeX Warning: Label(s) may have changed. Rerun to get cross-references right.
  FAIL  still unsettled after 3 pdflatex passes
```

### Builds (current script)
| | `build_icml_paper.sh` | `build_icml_paper.sh --anonymous` |
|---|---|---|
| exit status | **1** (AI-language gate, B1) | **1** (AI-language B1 + anonymity B2–B4) |
| LaTeX/bibtex passes | all exit 0; settled after 4 pdflatex passes | same |
| total pages | 37 | 37 |
| file size (hand build) | 441 408 bytes | 439 595 bytes |
| page size | 612 × 792 pts (letter) | 612 × 792 pts (letter) |
| undefined references / citations | none | none |
| bibtex parse errors | none | none |
| overfull / underfull boxes | 3 / 123 | 3 / 121 |
| References | start p. 28, end p. 30 | start p. 28, end p. 30 |
| first appendix section (A "Purpose and status") | p. 31 | p. 31 |
| **pages before the appendix marker** | **30** (body pp. 1–28, refs pp. 28–30) | **30** |

Section start pages (from `.aux`, both builds; anon differs only in §2 on p. 2): §1 p1, §2 p3, §3 p4, §4 p5, §5 p9, §6 p9, §7 p19, §8 p23, §9 p24, App. A p31 … App. I p37.

Remaining warnings (identical in both, final log):
```
4 LaTeX Font Warning: Font shape `T1/ptm/m/scit' undefined
2 LaTeX Warning: `h' float specifier changed to `ht'.
1 Package hyperref Warning: Ignoring empty anchor on input line 194.
1 Package hyperref Warning: Token not allowed in a PDF string (Unicode):
bibtex: Warning--empty year in richardson-transactional-outbox
```
(The "Label(s) may have changed" warning is gone after pass 4.)

### Anonymity gate on the two PDFs
```
$ check_icml_anonymity.py --public main.pdf main-anon.pdf      EXIT=1
  FAIL  DocInfo /Title is populated
  FAIL  DocInfo /Keywords is populated
  FAIL  identifying string '1. Introduction' in extracted text
  FAIL  identifying string 'Introduction' in extracted text
  FAIL  identifying string 'aep' in extracted text
  FAIL  the 'Anonymous' byline is missing from the text layer
$ check_icml_anonymity.py main.pdf                             EXIT=1
  13 problems: DocInfo /Author /Title /Keywords /Creator /Producer populated,
  CreationDate/ModDate present, /PTEX.FileName present, 'aep' and
  '/home/demo_account/aep' in raw bytes, '1. Introduction', 'Introduction',
  '10.5281/zenodo.22766567', 'aep' in text
```
(Inside the build script, which runs without `--public`, the anonymous PDF has 4 problems: Title, Keywords, 'aep', byline.)

### ICML tests
```
$ uv run --frozen pytest tests/test_icml_anonymity.py tests/test_check_paper_numbers_icml.py -q -ra
FAILED tests/test_icml_anonymity.py::test_real_anonymous_build_names_nobody
FAILED tests/test_icml_anonymity.py::test_real_nonanonymous_build_fails_the_anonymity_gate
2 failed, 9 passed in 11.97s
```
Zero skips. Both failures are `assert completed.returncode == 0` on the build script (B1; the anonymous test would then also fail on B2–B4). The numbers gate on `paper-icml/` (`test_check_paper_numbers_icml.py`) passes.

### Full suite (CI command)
```
$ uv run --frozen pytest -q -ra --strict-markers --junitxml=<scratch>/junit.xml --cov=aep_core \
    --cov-report=term-missing --cov-report=xml:<scratch>/coverage.xml --cov-fail-under=90
7 failed, 2994 passed, 37 skipped, 4 warnings in 107.70s
FAILED tests/test_b5_collect_contract.py (3 tests)                       -- known (temporalio)
FAILED tests/test_cumulative_counter.py::test_sigkill_mid_flight_...     -- known flaky
FAILED tests/test_scripted_plan_is_frozen.py::test_the_corpus_is_not_empty -- known
FAILED tests/test_icml_anonymity.py::test_real_anonymous_build_names_nobody            -- B1-B4
FAILED tests/test_icml_anonymity.py::test_real_nonanonymous_build_fails_the_anonymity_gate -- B1
```
The only failures outside the known set are the two ICML real-build tests, explained above. The 37 skips are Redis-integration tests (no `AEP_PHASE2_REDIS_INTEGRATION`/`REDIS_URL` here: no Redis container was started), an archive-dependent test, and the two empty-parameter skips that come with the known `test_scripted_plan_is_frozen` failure. CI's zero-skip gate would also reject this local run for that reason. junit and coverage output went to the session scratchpad, not the repository.

## Environment
WSL2 Ubuntu (kernel 6.18.58.1-microsoft-standard-WSL2), `~/aep`, branch `phase-65-icml-port`. pdfTeX/BibTeX 0.99d from TeX Live 2025/Debian, kpathsea 6.4.1. poppler `pdfinfo`/`pdftotext`. `uv run --frozen`. Scratch copies and hand builds were made in the session scratchpad, outside the repository. Retained failure logs are under the gitignored `.scratch/`.
