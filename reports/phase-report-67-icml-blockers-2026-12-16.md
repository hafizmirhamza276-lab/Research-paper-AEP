# Phase 67 (ICML-3c): clear the two build blockers — report

Prompt: `prompts/phase-67-icml-blockers-2026-12-16.md` (saved verbatim). Date: 2026-12-16. Branch `phase-65-icml-port`. No git command that writes was run. No API key or token was printed or written.

## Asked

Clear the two phase-66 blockers so that both ICML builds exit 0 and promote their PDFs. The blockers were (a) the LLM gate rejecting a wrapped cited title, and (b) the anonymity gate reporting title/keyword metadata, a missing "Anonymous Authors" byline and a false hit on "aep". Do this without loosening either gate and without changing paper/, and show every changed check failing on a broken input and passing on a good one.

## Done

### 1. LLM gate: `scripts/check_no_ai_language.py`
**Cause, in two parts.** (1) `pdftotext` in its default mode interleaves the two columns of the ICML reference list line by line. In the extracted text the cited title "Verified tool calls / improve LLM agent reliability …" was split by a line from the *other* column ("Halpern, J. Y. and Moses, Y. …"), so no whitespace normalisation could make it contiguous. (2) Exemptions were matched one line at a time.
**Fix.**
- Extract with `pdftotext -raw` (content-stream order, one column at a time).
- Run the patterns over the whole text instead of per line. A hit still reports its starting line number and line.
- Exempt a match only if it lies *entirely* inside a span matching an `EXEMPT_CITATIONS` title. Each title is compiled into a pattern that accepts any whitespace run between words (line wraps included), a soft hyphen or a TeX hyphenation break (`im-⏎prove`) between any two letters, and a line break after a real hyphen (`non-⏎atomic`). Every letter must be present, in order.
- The exemption source stays `EXEMPT_CITATIONS`; titles are not read wholesale from refs.bib. A new test asserts that every entry in it is the title of an entry in both `paper/refs.bib` and `paper-icml/refs.bib`, so an exemption cannot name a work the paper does not cite.
- **The gate is stricter, not looser:** a forbidden collocation that wraps across a line ("large language⏎model") was missed before and is caught now.

### 2. Anonymous metadata: `paper-icml/main.tex`
**Cause.** `\icmltitle` (sty l.366) and `\icmlkeywords` (sty l.548) call `\hypersetup{pdftitle=…}` / `{pdfkeywords=…}` in the document body, *after* the preamble wipe on main.tex l.133, so they overrode it. With fix 3, `\icmlauthor` would also set `pdfauthor={Anonymous Authors}` (sty l.418).
**Fix.** Inside the title block, after `\icmlkeywords`, the anonymous branch now runs `\hypersetup{pdftitle={},pdfkeywords={},pdfauthor={},pdfsubject={}}`. I chose empty values over a neutral title such as "Anonymous submission" because the gate (and the IEEE gate) already require these DocInfo keys to be present but empty. `pdfinfo main-anon.pdf` now shows empty Title, Keywords and Author. The non-anonymous branch is untouched: its text layer is byte-identical to the phase-66 build and its metadata is the same.

### 3. "Anonymous Authors" byline: `paper-icml/main.tex`
**Cause (from icml2027.sty l.454–462, 468–500, 517–535).** In submission mode the class prints "Anonymous Authors" from *inside* `\icmlauthor`, on its first call, and ignores the arguments. `\icmlaffiliation` sets "Anonymous Institution, …" and `\icmlcorrespondingauthor` sets "Anonymous Author <anon.email@domain.com>". The anonymous branch of main.tex had an *empty* `icmlauthorlist`, so nothing was printed. The same omission made `\printAffiliationsAndNotice` typeset **`AUTHORERR: Missing \icmlcorrespondingauthor.`** on page 1 of the anonymous PDF. Phase 66 missed this; it was visible in the submission artefact.
**Fix.** The anonymous branch now calls `\icmlauthor{\authorname}{anon}`, `\icmlaffiliation{anon}{\authoraffiliation}` and `\icmlcorrespondingauthor{\authorname}{\authoremail}` with the anonymous macro values ("Anonymous Author", empty, empty). Page 1 now reads "Anonymous Authors¹ … Anonymous Institution, … Correspondence to: Anonymous Author", the same as the non-anonymous submission-mode build. No paper text changed.

### 4. Anonymity checker: `scripts/check_icml_anonymity.py`
- **Removed** the repo-basename needle (`aep`), per the author's ruling. The absolute repo path stays a needle.
- **Removed** the identifier derivation from the public PDF's typeset byline. In submission mode that line is anonymous, and in pdftotext order it was "1. Introduction", which became a forbidden string (seen in phase 66).
- **Added** derivation from the non-anonymous author macros in `paper-icml/main.tex` (`--source`). Nothing identifying is hard-coded in the script. The derived set (13 identifiers):
  - the name "Hamza Khan" and the tokens Hamza and Khan (case-sensitive whole words, wrap-tolerant);
  - "National University of Computer and Emerging Sciences", `FAST-NUCES` (separator variants), `FAST`, `NUCES`, Islamabad and Pakistan;
  - the e-mail address and its local part;
  - the GitHub owner `hafizmirhamza276-lab`, its first component, and the slug `Research-paper-AEP`. These three match case-insensitively with `-`/`_`/`.`/space/no separator, which covers any URL to the repo.

  The ORCID and archive DOI from the public PDF, `--identity` and the absolute repo path are kept.
- **Added** a rule that fails any e-mail address in the text except the class placeholder `anon.email@domain.com`, and a rule that fails a typeset `AUTHORERR`.
- **Fail-closed:** if the name or repo URL cannot be derived from the source, the gate raises an error and does not pass.
- Text is extracted with `-raw` and whitespace-normalised, so a wrapped name is still caught.
- **One narrow exemption (judgement call; see Findings F1):** a bare `FAST` is forbidden everywhere except inside "Storage Technologies (FAST)". That phrase is the USENIX venue, cited twice in refs.bib. Without the exemption the anonymous PDF could never pass, and refs.bib is out of scope. `FAST-NUCES` and `NUCES` have no exemption.

### 5. Tests
- `tests/test_no_ai_language.py` (+12 tests):
  - 4 wrapped-title forms pass (plain wrap, hyphenated wrap, soft hyphen, multiple wraps);
  - 5 prose forms fail ("LLM agents" in prose, "an LLM", a wrapped "large language⏎model", the title's opening words followed by prose, and an LLM sentence on the line right after the exempt title);
  - the line-number report for a wrapped hit;
  - every exemption is a refs.bib title (both bib files).
- `tests/test_icml_anonymity.py`:
  - the basename test is replaced by one asserting `aep` is *not* a needle and the repo path is;
  - +25 tests: an anonymous first page containing AEP, `aep_core`, `aep:*`, the USENIX `(FAST)` venue and the class placeholder e-mail **passes** (text and raw bytes);
  - each of the 13 derived identifiers, planted, **fails**;
  - 19 parametrised families **fail**, including the name, the wrapped name, the surname alone, the wrapped institution name, `FAST NUCES`, `FAST` outside the venue, city and country, the handle in 3 variants, the first component, the slug in 3 variants, the repo URL, the author's e-mail and an arbitrary other e-mail;
  - identifiers in raw bytes fail;
  - AUTHORERR fails;
  - derivation fails closed on a main.tex without the macros;
  - the anonymous branch of main.tex must call all three author commands.

### 6. Builds (both exit 0, both promoted)

| | `build_icml_paper.sh` | `build_icml_paper.sh --anonymous` |
|---|---|---|
| exit status | **0**, promoted `paper-icml/main.pdf` | **0**, promoted `paper-icml/main-anon.pdf` |
| total pages | 37 | 37 |
| page size / file size | letter 612×792 / 441 408 B | letter 612×792 / 438 956 B |
| main text (pages before the references begin) | references begin on **p. 28**; the body is pp. 1–28, **27 full pages** before it | same |
| pages before `% ICML-APPENDIX-STARTS-HERE` | **30** (references pp. 28–30; appendix A starts p. 31) | **30** |
| undefined refs / citations | none | none |
| cross-references | settled after 4 passes | settled after 4 passes |
| overfull / underfull | 3 / 123 | 3 / 121 |
| AI-language gate | PASS | PASS |
| repo-path gate | PASS | PASS |
| anonymity gate | n/a in build; run directly: **FAIL, 11 problems** (as required) | **PASS** in build and run directly with `--public main.pdf` |

Remaining warnings (both builds, final log): 4× `Font shape 'T1/ptm/m/scit' undefined`; 2× `` `h' float specifier changed to `ht' ``; 1× hyperref `Ignoring empty anchor`; 1× hyperref `Token not allowed in a PDF string (Unicode)`; bibtex `Warning--empty year in richardson-transactional-outbox`.

## Not done and why

Nothing in the prompt's steps is left undone. Two points for the author:
- **The 8-page limit is far exceeded:** 27 full body pages before the references, against ICML's 8. Cutting the body is content work for the scheduled later phases (docs/41 §7), not this one.
- **The full suite's skips:** see the Raw outputs section. Every skip has an environmental reason (no Redis, no archive) or comes from the known-failing corpus test; none is in the ICML/LLM test files.

## Findings outside scope

- **F1: the `FAST` exemption is a judgement call.** The author's list says "FAST" is forbidden; the bibliography legitimately prints "(FAST)" twice (USENIX FAST '17/'18). I exempted only that exact venue phrase. If the author prefers, the alternative is to forbid only `FAST-NUCES`/`NUCES` and drop the bare `FAST` token.
- **F2: the bib entry `richardson-transactional-outbox` has an empty year** (bibtex warning). Not fixed; refs.bib is out of scope.
- **F3: the non-anonymous ICML build is typeset anonymously** because the class is in submission mode. Its DocInfo Author is "Anonymous Authors", set by the class. It still carries the title, keywords, creation date, `/PTEX.FileName` and the repo URL in the text, which is why it fails the gate.
- **F4: the IEEE build still has the silent-failure shape** of `>/dev/null` under `set -e` (phase 66 F4). Unchanged.
- **F5: the IEEE `check_paper_numbers.py` anonymous check** uses its own byline derivation. Not reviewed here.

## Raw outputs

### LLM gate, IEEE before/after (paper/ PDFs, sha256 unchanged)
```
before:                                              after:
  PASS  main.pdf carries no AI-tool language          (identical; diff empty)
  PASS  main-anon.pdf carries no AI-tool language
  PASS  supplementary.pdf carries no AI-tool language
  PASS  supplementary-anon.pdf carries no AI-tool language
---- 4 build(s) clean, 0 failed       exit=0
selftest: 24 of 24 confirmed
```
### Demo F: real two-column PDFs (scratch LaTeX: same wrapped bibliography entry; `bad` adds "We drive it with an LLM agent." to the body)
```
  PASS  good.pdf carries no AI-tool language
  FAIL  bad.pdf line 4: generative-AI term 'LLM'
        tion. We drive it with an LLM agent.
EXIT=1
```
### Demo G: phase-66 (HEAD) LLM gate on the new `paper-icml/main-anon.pdf`
```
  FAIL  main-anon.pdf line 4796: generative-AI term 'LLM'
        improve LLM agent reliability under non-atomic failures.
EXIT=1
```
### Demo E: anonymous build of a scratch copy of paper-icml/ with both main.tex edits reverted
```
  FAIL  DocInfo /Title is populated
  FAIL  DocInfo /Keywords is populated
  FAIL  the 'Anonymous' byline is missing from the text layer
  FAIL  icml2027 AUTHORERR typeset in the text layer
DO NOT SUBMIT: 1 check(s) failed. Existing main-anon.pdf preserved.
EXIT=1   (no PDF promoted)
```
### Anonymity gate on the promoted PDFs
```
$ check_icml_anonymity.py --public paper-icml/main.pdf paper-icml/main-anon.pdf
  PASS  anonymous PDF names nobody                                   EXIT=0
$ check_icml_anonymity.py paper-icml/main.pdf
  FAIL  DocInfo /Author /Title /Keywords /Creator /Producer is populated (5 lines)
  FAIL  CreationDate/ModDate present (carries locality offset)
  FAIL  /PTEX.FileName in a figure (carries absolute path)
  FAIL  identifying string '/home/demo_account/aep' in raw PDF bytes
  FAIL  identifying string 'hafizmirhamza276' in extracted text
  FAIL  identifying string 'hafizmirhamza276-lab' in extracted text
  FAIL  identifying string 'Research-paper-AEP' in extracted text
DO NOT SUBMIT: 11 anonymity problem(s).                              EXIT=1
```
`pdfinfo main-anon.pdf`: Title, Keywords, Author all empty. Page 1 (`-raw`): "Anonymous Authors1", "Anonymous Institution, Anonymous City, Anonymous Region,", "Anonymous Country. Correspondence to: Anonymous Author", and no AUTHORERR.

### Targeted tests
```
$ uv run --frozen pytest tests/test_icml_anonymity.py tests/test_check_paper_numbers_icml.py tests/test_no_ai_language.py -q -ra
79 passed in 11.45s
```
Zero skips, zero failures. The two real-build tests ran (TeX present) and passed.

### Full suite (CI command)
```
$ uv run --frozen pytest -q -ra --strict-markers --junitxml=<scratch>/junit.xml --cov=aep_core \
    --cov-report=term-missing --cov-report=xml:<scratch>/coverage.xml --cov-fail-under=90
6 failed, 3032 passed, 37 skipped, 3 warnings in 91.43s      coverage 91.17% (>= 90)
FAILED tests/test_b5_collect_contract.py (3 tests)                          -- known (temporalio)
FAILED tests/test_scripted_plan_is_frozen.py::test_the_corpus_is_not_empty  -- known
FAILED tests/test_cumulative_counter.py::test_sigkill_mid_flight_loses_nothing_and_double_counts_nothing -- known flaky
FAILED tests/test_cumulative_counter.py::test_the_probe_detects_loss_when_it_is_injected
```
**The last failure is not on the known list, so I name it explicitly.** It sits in the same file as the known flaky test and is its paired concurrency probe: it needs an unserialised read-modify-write to *lose* increments under real concurrency, so it is timing-dependent. Rerunning `tests/test_cumulative_counter.py` alone three times gave 2 failed, 2 failed, 1 failed. This phase changed nothing that file imports (it imports `experiments.harness.planner`; this phase touched no file under experiments/ or aep_core/). In the phase-66 run the same file had only the known test failing. I judge it flaky and unrelated, but I have not proved that it fails without this phase's changes, because reverting the tree would need a git write.

**Skips (37), every one environmental:**
- **34 skipped only because Redis is not running** (no `AEP_PHASE2_REDIS_INTEGRATION`/`REDIS_URL`; no container was started):
  - experiments/harness/tests/test_composition.py (8)
  - experiments/harness/tests/test_faults.py (7)
  - experiments/mock_api/tests/test_evaluation_dispatch.py (7)
  - tests/test_phase2_waitaof_integration.py (4)
  - tests/test_recovery_durability_barrier.py (4)
  - experiments/baselines/tests/test_b3_no_barrier.py (3, "this Redis cannot prove WAITAOF support")
  - tests/test_evaluation_composition.py (1)
- 2 in tests/test_scripted_plan_is_frozen.py: empty parameter set, the same cause as the known `test_the_corpus_is_not_empty` failure.
- 1 in tests/test_planner_cost_criterion.py: archived collections live outside the repository.
- None in the ICML or LLM-gate test files. CI's zero-skip gate would still reject this local run because of the Redis skips.

## Environment
WSL2 Ubuntu (kernel 6.18.58.1-microsoft-standard-WSL2), `~/aep`, branch `phase-65-icml-port`. pdfTeX / BibTeX 0.99d (TeX Live 2025/Debian), poppler `pdftotext`/`pdfinfo`, `uv run --frozen`. Scratch copies, demo PDFs, junit and coverage output are in the session scratchpad, outside the repository. No Redis server was started.
