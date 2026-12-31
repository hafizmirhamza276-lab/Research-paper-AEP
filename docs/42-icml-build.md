# 42 — ICML 2027 build: template provenance and build mechanics

Phase 65 (ICML-3). Mechanical port. Prompt:
`prompts/phase-65-icml-port-2026-12-16.md`. Report:
`reports/phase-report-65-icml-port-2026-12-16.md`.

This document records (a) where the official ICML 2027 LaTeX package
came from, (b) its byte-for-byte contents as placed in `paper-icml/`,
(c) how the ICML build reads the shared `paper/generated/` and
`paper/figures/` directories without copying them, and (d) the one
environmental BLOCKER this phase hit.

## 1. Template provenance

| Field | Value |
|---|---|
| URL | `https://media.icml.cc/Conferences/ICML2027/styles/icml2027.zip` |
| Discovered via | `https://icml.cc/Conferences/2027/AuthorInstructions` (the "LaTeX style files" link in the submission-formatting paragraph) |
| Retrieved | 2026-12-16, by `curl -sL --fail` from this machine |
| Archive SHA-256 | `d0160e57f2814c65bbe5cf6ac2acfb001e4a3abc0b3061f16e00c5ce76823905` |
| Archive size | 44 101 bytes |
| Archive layout | one top-level directory `icml2027/` plus `__MACOSX/` and `.DS_Store` cruft |

**Replaced in phase 114.** ICML changed the archive at the same URL after our download.

| Field | Value |
|---|---|
| URL | `https://media.icml.cc/Conferences/ICML2027/styles/icml2027.zip` |
| Retrieved | 2026-12-31, by `curl`; the server's `Last-Modified` is 18 December 2026 |
| Archive SHA-256 | `c0e73471172b87e63511fb402efa7aa705fe485942c206648d670304a63d8f31` |
| Archive size | 228 094 bytes |
| `icml2027.sty` | version 2 of 2026-12-02, SHA-256 `ae6767d55ac414ed7dcfa51d6c2cd14e4a29ca19f02e9d300e60549639905844` |

Only `icml2027.sty` differs from the first archive: its header, its date and the proceedings
notice (44th conference, Rio de Janeiro, where the first said 43rd, Seoul). Layout is
unchanged. Check the URL for a newer version just before submitting.

The archive URL is case-sensitive: `/styles/` is lowercase on the
server. The uppercase `/Styles/` path returns 404. Both forms were
tried before the lowercase one was found inside the
`AuthorInstructions` HTML.

## 2. Files placed in paper-icml/

Only the TeX side of the archive is placed in the repository. The
example PDF (`icml_numpapers.pdf`), the example paper's TeX and BibTeX
(`example_paper.tex`, `example_paper.bib`), `.DS_Store`, and every
`__MACOSX/*` metadata file are discarded at extraction time: the
first is binary, the second is a template not a deliverable, and the
third set is macOS resource-fork noise.

| File | SHA-256 | Source inside the archive |
|---|---|---|
| `paper-icml/icml2027.sty` | `ae6767d55ac414ed7dcfa51d6c2cd14e4a29ca19f02e9d300e60549639905844` (since phase 114; before, `3a61b88dc041e0f1db75cd8ff0a8e5396979cfb88cbde684333eb1a0ae585e30`) | `icml2027/icml2027.sty` |
| `paper-icml/icml2027.bst` | `0ec3d5eb9b02efb7e0b44a32f3775882f42a743d0bdc618f34e6936309b98764` | `icml2027/icml2027.bst` |
| `paper-icml/fancyhdr.sty` | `9130c52f91087abc6d223164ffa587e207e3257fcbcd069ef09ecb5391043f14` | `icml2027/fancyhdr.sty` |
| `paper-icml/algorithm.sty` | `93fd0eb31c112eb405833db8f1d7f5d238c7e691b1c05680d7276e68f36d564a` | `icml2027/algorithm.sty` |
| `paper-icml/algorithmic.sty` | `48d18794a5d97c0479a588cc2eac0917992feb9da83acc4631b8f55757d80f9b` | `icml2027/algorithmic.sty` |

**These five files are never edited.** They are vendor LaTeX; any
local modification would make the submission non-standard and would
drift away from the next vendor update. Changes to typesetting (if
any are ever needed) go in `paper-icml/main.tex` or a wrapper package,
not in the vendor files themselves.

## 3. Section files and refs.bib

At the time of the port the following files are byte-identical copies
of their `paper/` counterparts:

| File | SHA-256 |
|---|---|
| `paper-icml/refs.bib` | `2cbceda664596e9ab240193c819022e6757ab982320f45b9c4c688b3215487d4` |
| `paper-icml/sections/01-introduction.tex` | `e25c503641f28cb088f59d64f85d43c4a08368399a1f98f5741b030f71405659` |
| `paper-icml/sections/02-motivating.tex`   | `0224107344bb07a9a21146771c57874ffc23fa00b729b81753fe5a725b9f2ec2` |
| `paper-icml/sections/03-model.tex`        | `fc01d76277a81bcd3a976503383025d8a51a5cd082c061f3a9b6116f09563197` |
| `paper-icml/sections/04-protocol.tex`     | `dd9a3713c973fc54aa894d69dc95faa73e5d9167ee275eee162f861057bfc9aa` |
| `paper-icml/sections/05-implementation.tex` | `62fbd767e698b710b6c5d18d226dbd16f9e810b4ac6d874ac878062ab6301b60` |
| `paper-icml/sections/06-evaluation.tex`   | `acd6619460c21b04e4bff6e86252ba73fcf81670f2622bad877e6886fe34a8ba` |
| `paper-icml/sections/07-related.tex`      | `4a3ae24ed1187f184a9d179a8296b604e6fb079256255958de33a702c5cf9194` |
| `paper-icml/sections/08-threats.tex`      | `5e8f37e90edb8a633f70aa3281eec56f908735eb7b777fac30790c069e87c88f` |
| `paper-icml/sections/09-artifact.tex`     | `749a80c53ae78c1d29639eb012b331353864b517c281281307904b23076602c1` |

Later phases (plan `docs/41` §7, items 2–11) edit the ICML sections
in place. The IEEE sections under `paper/sections/` stay unchanged.
Byte-identity at the port moment is recorded so a later diff against
the IEEE tree is auditable: the ICML sections start equal and diverge
deliberately.

`paper-icml/appendix.tex` is also derived from `paper/`. It is a
mechanical extraction of lines 83–737 of `paper/supplementary.tex`
(the body between `\maketitle` on line 82 and `\bibliographystyle` on
line 738). The header comment inside `appendix.tex` names what was
stripped and why; no prose was changed. ICML allows unlimited
appendix pages in the same PDF (plan `docs/41` §1 row AR), so the
former-standalone supplementary folds in cleanly.

## 4. The one generated source, two paper trees

`paper/generated/` is the single source of truth for every numeric
claim in either manuscript. The ICML build reads it via `TEXINPUTS`:
`scripts/build_icml_paper.sh` sets

```
TEXINPUTS=".:${PAPER_ICML}//:${PAPER_IEEE}//:..."
```

so `\input{generated/numbers}` in `paper-icml/main.tex` resolves to
`paper/generated/numbers.tex`. No copy of `generated/` lives under
`paper-icml/`, and no commit path under `paper-icml/` ever writes one.

`paper/figures/` is shared the same way, so
`\includegraphics{figures/*}` resolves without copying the figure
files either.

`scripts/check_paper_numbers.py` gained two arguments (`--generated`,
`--figures`) that keep their historical defaults for the IEEE tree
and let the ICML build point at the shared directories explicitly:

```
# IEEE tree, unchanged default:
uv run --frozen python scripts/check_paper_numbers.py

# ICML tree, shared generated/ and figures/:
uv run --frozen python scripts/check_paper_numbers.py \
    --paper paper-icml \
    --generated paper/generated \
    --figures paper/figures
```

The script's drift-detection ("the regen check") compares the
contents of `--generated` with what `scripts/paper_tables.py` would
produce from the frozen CSVs, byte for byte. Pointed at
`paper/generated` it is the same check the IEEE build has always run;
pointed at a scratch copy with a drifted macro, it fails. That is
the rule-13 pairing covered by
`tests/test_check_paper_numbers_icml.py`.

## 5. Build scripts and checks

| Script | Purpose |
|---|---|
| `scripts/build_icml_paper.sh` | Build `paper-icml/main.pdf` (normal) or `paper-icml/main-anon.pdf` (`--anonymous`). Runs the repo-path gate and the AI-language gate on every build, and the anonymity gate on the anonymous build only. Stages to `.scratch/paper-icml-build/`, promotes atomically. |
| `scripts/check_icml_anonymity.py` | Scan a built ICML PDF for the author name, affiliation, repository owner, DocInfo leaks, `/PTEX.FileName` leaks, and `CreationDate/ModDate` leaks. Identifiers are DERIVED (from the public PDF's byline, from the repo root basename, from `--identity` flags) and never hard-coded in this file. |
| `tests/test_icml_anonymity.py` | Rule-13 evidence (synthetic bytes, synthetic text) that the anonymity gate FIRES on bad input; plus real-build regression tests that skip when pdflatex is absent. |
| `tests/test_check_paper_numbers_icml.py` | Rule-13 pairing for the numbers gate: a scratch copy of `generated/` with a drifted value is passed to `check_paper_numbers.py --paper paper-icml --generated <scratch>`, and the script must FAIL on it. |
| `scripts/check_prose_numbers.py` | Phase 69. Scan the ICML abstract, `sections/*.tex` and `appendix.tex` for hand-typed measured values; run by `build_icml_paper.sh` on both builds (section 10). |
| `paper-icml/prose-number-allowlist.txt` | Literals that are not measured values, each with a file, a context and a reason (section 10). |
| `paper-icml/prose-number-baseline.txt` | GENERATED. The measured literals that existed when the scanner was introduced; reported, not failed, and shrink-only (section 10). |
| `tests/test_check_prose_numbers.py`, `tests/test_paper_tables_n1.py` | Rule-13 evidence for the scanner and for the N1/TLA+ macros. |

The anonymity gate's threat model (what gets checked) is:

* the first-page byline (text layer, via `pdftotext`),
* DocInfo keys `/Author`, `/Title`, `/Subject`, `/Keywords`,
  `/Creator`, `/Producer` (raw bytes),
* `/PTEX.FileName` records in embedded figures (raw bytes),
* `/CreationDate` and `/ModDate` (raw bytes),
* any identifying string (derived from the public PDF's byline, the
  repo root basename, or `--identity`) appearing anywhere in text or
  raw bytes.

## 6. BLOCKED: TeX Live not installed

**`pdflatex` is not on this environment's PATH.** The phase-65
prompt's steps 2, 3, 5 (building the actual PDFs), 6 (the real-build
anonymity regression), 7 (reporting page count, LaTeX errors, undefined
references, file size, letter paper size via pdfinfo) and the IEEE
rebuild in step 8 all require a working TeX Live installation. The
infrastructure built in this phase (paper-icml tree, build script,
anonymity gate, numbers-gate changes, tests) is complete and
inspectable; what is missing is the ability to drive a build to
completion here.

**Install command for the author** (do NOT run `sudo` from Claude):

```bash
sudo apt-get update
sudo apt-get install -y \
    texlive-latex-base \
    texlive-latex-recommended \
    texlive-latex-extra \
    texlive-fonts-recommended \
    texlive-bibtex-extra \
    texlive-science
```

(Adjust the package list if `texlive-full` is preferred; it is larger
but has no missing-package risk.)

Once `pdflatex` and `bibtex` are on PATH, re-run:

```bash
bash scripts/build_icml_paper.sh              # paper-icml/main.pdf
bash scripts/build_icml_paper.sh --anonymous  # paper-icml/main-anon.pdf
```

The build script's own tool-presence check (exit 127 with
`required paper-build command not found: pdflatex`) is the same
discipline `scripts/build_paper.sh` uses, so a missing tool fails
closed and does not touch any existing PDF. Re-running the two tests
under `tests/test_icml_anonymity.py` that are currently skipped
(`test_real_anonymous_build_names_nobody`,
`test_real_nonanonymous_build_fails_the_anonymity_gate`) finishes the
rule-13 pairing on a real artifact rather than only on synthetic
bytes.

`pdfinfo` and `pdftotext` ARE installed here (they ship with
`poppler-utils`), so once the PDFs exist, the anonymity gate and the
page-count / letter-paper-size inspection all work without further
installation.

## 7. Phase 66 (ICML-3b): the first real build, and what it found

Prompt: `prompts/phase-66-icml-build-fix-2026-12-16.md`. Report:
`reports/phase-report-66-icml-build-fix-2026-12-16.md`. TeX Live is now
installed, so §6's BLOCKER on the toolchain is resolved. The real build
then hit the problems below.

**Cause of the silent exit 2.** It was not TEXINPUTS. §4's
`TEXINPUTS` already contains `${PAPER_IEEE}//`, and the first pdflatex
pass resolved `paper/generated/numbers.tex` through it (the log shows
`(/…/paper/generated/numbers.tex)`). bibtex was the step that failed:
it looks up `.bst` files through **`BSTINPUTS`**, not `TEXINPUTS`, so it
could not find the vendored `paper-icml/icml2027.bst` from the scratch
directory (`I couldn't open style file icml2027.bst`, exit 2). Under
`set -e`, with stdout sent to `/dev/null`, that showed up as a bare exit 2.
A hand build run *from* `paper-icml/` works because the `.bst` is then in
the current directory. Fix: `export BSTINPUTS=".:${PAPER_ICML}:…"`.
TEXINPUTS is unchanged. Nothing is copied into `paper-icml/`.

**Loud failures.** Every pdflatex/bibtex pass now goes through
`run_tex`. If a pass fails, `run_tex` prints the first `!` lines
(for bibtex, its error lines), copies the log to
`.scratch/paper-icml-build/last-failure/<job>-<pass>.log` (outside the
scratch directory that the EXIT trap deletes) and prints that path. It
then exits with the tool's status.

**Cross-references settle.** The third pass still logged
`Label(s) may have changed`. The script now reruns pdflatex while the
log asks for it, up to pass 5. A gate (`cross-references settled`) fails
the build if the request is still in the final log. The measured build
settles after 4 passes.

**Build artefacts.** `.gitignore` ignores `paper-icml/*.{aux,bbl,blg,log,
out,toc,pdf,synctex.gz,fls,fdb_latexmk}` and the hidden stage files.
This is the same convention as `paper/`: sources are tracked, and the
compilation products and built PDFs are not.

**Still failing (BLOCKED, outside phase 66's scope).** The build now
compiles cleanly, but it refuses to promote because two gates fail:
1. AI-language gate: the cited title "Verified Tool Calls Improve LLM
   Agent Reliability…" is exempt in `check_no_ai_language.py`, but only
   when the whole title is on one extracted line. In the ICML two-column
   layout it wraps across lines, so "LLM" is flagged.
2. Anonymity gate on `main-anon.pdf`: `/Title` and `/Keywords` are
   populated, because `\icmltitle` and `\icmlkeywords` call `\hypersetup`
   after the preamble wipe. The "Anonymous Authors" byline is missing,
   because the anonymous branch's `icmlauthorlist` is empty and the class
   prints that byline only from `\icmlauthor`. The text contains `aep`
   (from `aep_core` and the `aep:*` namespace), which matches the
   repo-basename needle. Here the protocol's name is the same as the
   directory's.

## 8. Phase 67 (ICML-3c): the two blockers cleared

Prompt: `prompts/phase-67-icml-blockers-2026-12-16.md`. Report:
`reports/phase-report-67-icml-blockers-2026-12-16.md`. Both builds now
exit 0 and promote `paper-icml/main.pdf` and `paper-icml/main-anon.pdf`.

**AI-language gate (`scripts/check_no_ai_language.py`).** There were two causes:
(1) pdftotext's default mode interleaves the two columns of the ICML
reference list line by line, so the wrapped title was not contiguous in
the text; (2) exemptions were matched one line at a time. The gate now
extracts with `pdftotext -raw` (reading order), runs its patterns over the
whole text, and exempts a match only when it lies entirely inside an
`EXEMPT_CITATIONS` title. That title is matched across whitespace runs,
soft hyphens and TeX hyphenation breaks, and exactly otherwise. One side
effect makes the gate stricter: a forbidden collocation that wraps across
a line (e.g. "large language / model") is now caught. A test asserts that
every `EXEMPT_CITATIONS` entry is the title of an entry in both
`refs.bib` files. The IEEE result is unchanged: 4 builds clean, byte-identical
output before and after.

**Anonymous metadata (`paper-icml/main.tex`).** `\icmltitle`,
`\icmlkeywords` and `\icmlauthor` each call `\hypersetup` after the
preamble wipe. The anonymous branch now wipes title, keywords, author and
subject again inside the title block, after all three have run. DocInfo
in `main-anon.pdf` is empty. The non-anonymous build is unchanged (its
text layer is identical to phase 66).

**"Anonymous Authors" byline.** In submission mode, `icml2027.sty` prints
"Anonymous Authors" from inside `\icmlauthor` (on its first call) and
sets the anonymous affiliation and correspondence text from
`\icmlaffiliation`/`\icmlcorrespondingauthor`. The anonymous branch had
an empty `icmlauthorlist`, so nothing was printed and
`\printAffiliationsAndNotice` typeset `AUTHORERR: Missing
\icmlcorrespondingauthor.` on page 1. The anonymous branch now calls all
three commands with the anonymous macros. The class ignores their arguments
in this mode.

**Anonymity gate (`scripts/check_icml_anonymity.py`).** Identifiers are now
derived from the non-anonymous author macros in `paper-icml/main.tex`
(`\authorname`, `\authoraffiliation`, `\authoremail`, `\artifacturl`).
They are no longer taken from the repo basename (`aep`, the protocol's own
name, ruled non-identifying) or from the public PDF's typeset byline
(anonymous in submission mode). The gate forbids: name and name tokens;
the institution's full name, `FAST-NUCES` and its parts, city and country;
the e-mail address and its local part, and any e-mail address except the
class placeholder; and the GitHub owner and repository slug in
`-`/`_`/`.`/space/no-separator variants, case-insensitive. One exemption:
`FAST` inside "Storage Technologies (FAST)", the cited USENIX venue. The
gate fails closed if the macros cannot be read, and it now also fails on
a typeset `AUTHORERR`. Text is extracted with `-raw` and
whitespace-normalised, so a wrapped name is still caught.
§5's description of identifier sources is superseded by this section.

## 9. Phase 68 (ICML-4): the agent-study (Version B) toggle

Prompt: `prompts/phase-68-icml-intro-2026-12-16.md`. Report:
`reports/phase-report-68-icml-intro-2026-12-16.md`.

The ICML paper has two editions. **Version A** is the no-N5 default. **Version
B** adds the agent-in-the-loop (N5) contribution and the sentences that
foreground learned-caller framing. The go/no-go decision between A and B is
dated 2026-12-29 per `docs/41-icml-2027-paper-plan.md` §6.3; this toggle lets
both editions be built without a branch divergence.

The flag lives in `paper-icml/main.tex`, adjacent to the anonymity toggle:

```latex
\newif\ifagentstudy
\agentstudyfalse
\ifdefined\AGENTSTUDY \agentstudytrue \fi
```

Default is **false** (Version A). To build Version B there are two paths, both
tested in the phase-68 report:

1. **Source edit.** Change `\agentstudyfalse` in `paper-icml/main.tex` to
   `\agentstudytrue`, build with
   `bash scripts/build_icml_paper.sh` (and `--anonymous`), then restore the
   default before committing. This is the pattern the phase-68 report uses to
   demonstrate both builds; it leaves no toggle state in the environment.
2. **Command-line define.** Prepend
   `\def\AGENTSTUDY{}\input{main.tex}` to the pdflatex invocation (same
   mechanism the `--anonymous` branch of `scripts/build_icml_paper.sh` uses for
   `\ANONYMOUS`). This is the preferred mechanism once the N5 go/no-go is
   taken; a future `--agent-study` option in `build_icml_paper.sh` would wrap
   it.

Every piece of Version-B-only text lives inside `\ifagentstudy ... \fi`:

* a single conditional clause in the first paragraph of
  `paper-icml/sections/01-introduction.tex` that names LLM-based callers and
  points at the Q1--Q3 N5 results;
* a second conditional sentence later in the same paragraph that forward-points
  to `\cref{sec:evaluation}` for the N5 numbers;
* the contribution **C5** in the contributions list (one bulleted item, no
  numbers);
* one conditional sentence at the end of the abstract in
  `paper-icml/main.tex`.

Both toggle settings must build without errors or undefined references. Under
Version A (default) **every gate must pass**: the number gate, the repo-path
gate, the AI-language gate, and the anonymity gate on `main-anon.pdf`. Under
Version B, the body text contains the token `LLM`, which the
`scripts/check_no_ai_language.py` rulebook forbids outside citation titles
(see §7). That failure is **expected and documented**: the gate is not
weakened. Version B becomes buildable through the gate when the N5 prose is
finalised and either (a) the paragraph's one use of `LLM-based` is paraphrased
to an exempt form or (b) the gate is extended with a context-aware exemption
in a follow-up phase. Until that decision is taken, Version B is a
work-in-progress edition and must not be promoted.

To rehearse Version B builds, invoke the gate with
`--allow-llm-in-main` is **not** supported; the current workflow is to flip
the switch, build without `check_no_ai_language.py` (by running
`pdflatex` directly rather than `build_icml_paper.sh`), and read the resulting
PDF by hand. Phase 68's report records the exact gate output.

## 10. Phase 69 (ICML-5a): N1 and TLA+ macros, and the prose-number gate

### 10.1 `paper/generated/numbers-n1.tex`

`scripts/paper_tables.py` now also writes `numbers-n1.tex`: the N1
experiment's design counts, the H1/H2/H2'/H3 values and verdicts, and
the TLA+ configuration counts. Every value is read from a committed
file:

* `experiments/results/n1-negative-only-2026-12-15/analysis/n1-analysis.json`
  (frozen analysis) and `matrix-progress.jsonl` (one line per run);
* `formal/configs/*.cfg` (the `\* EXPECT:` header on line 1);
* the raw `scripts/run_tlc.sh` output stored in
  `reports/phase-report-57-n1-tla-2026-12-14.md`;
* `aep_core/core/connector_contract.py` (the capability enum, parsed).

Where a value can be computed two ways, the generator computes both and
refuses to write anything if they disagree.

The file is **separate from `numbers.tex` on purpose**.
`check_paper_numbers.py` fails every `numbers.tex` macro the manuscript
does not use. These macros land one phase before the prose that uses
them, so they would all read as orphans. The drift check already
regenerates and byte-compares every `*.tex` the generator writes, so
`numbers-n1.tex` is under it.

**Not yet wired:** neither paper tree `\input`s the file. ICML-5b adds
`\input{generated/numbers-n1}` next to `\input{generated/numbers}`
in `paper-icml/main.tex`. The orphan check also does not read
`numbers-n1.tex`, so an unused N1 macro is not reported yet.

The new generator inputs (`--n1-analysis`, `--n1-progress`,
`--tla-configs`, `--tla-report`) **have defaults**, unlike WS-5's. They
are read-only committed files, and defaults mean the generator's other
callers (`check_paper_numbers.py`, `make reproduce-figures`) produce
`numbers-n1.tex` without being edited. The Makefile records two
incidents where a new flag reached one caller and not the others.

### 10.2 The prose-number gate

```
uv run --frozen python scripts/check_prose_numbers.py            # the gate
uv run --frozen python scripts/check_prose_numbers.py --summary  # + hits per file
uv run --frozen python scripts/check_prose_numbers.py --no-baseline  # every unlisted hit fails
```

**What it scans.** The `abstract` environment of `paper-icml/main.tex`,
`paper-icml/sections/*.tex` and `paper-icml/appendix.tex`.

**What it removes first.** Comments; the arguments of `\cite*`,
`\ref`, `\cref`, `\label`, `\url`, `\input`, `\includegraphics`,
`\begin`/`\end` and similar; macro names; TeX dimensions; and
`\renewcommand{\arraystretch}{..}`. Only `\arraystretch` is removed
from `\renewcommand`, so a value hand-typed into a `\newcommand` in a
section is still caught.

**What counts as a hit:**

* decimals;
* percentages;
* numbers with thousands separators (`,`, `\,`, `{,}`, `~`);
* integers of two or more digits.

Single digits are not hits. That is a known blind spot; see the
phase 69 report.

**Allowlist** (`paper-icml/prose-number-allowlist.txt`). One entry per
line, in the form `<file> | <context> | <reason>`.

* An entry covers a hit only if the literal lies inside the context on
  the stripped line, so it cannot excuse a different number on the same
  line.
* A missing reason is a parse error.
* An entry that covers nothing fails as `STALE`.
* Only literals that are not measured values belong here: versions,
  confidence and significance levels, protocol and configuration
  constants, design parameters, dates.

**Baseline** (`paper-icml/prose-number-baseline.txt`, generated). In
phase 69 the scan found 68 hits: 43 are allowlisted and 25 are measured
values typed by hand. The 25 are left for ICML-5b to convert to macros,
and the build must still pass meanwhile. So they are recorded in the
baseline, which works like this:

* **Baselined hits are reported, not failed.** Every other hit fails.
  The baseline is keyed on file, literal and stripped line, so a hit
  that moves elsewhere in a file is still recognised.
* **It is shrink-only.** A baseline line that no longer matches a hit
  fails as `STALE`, so converting a number to a macro forces its line
  out.
* **It cannot quietly grow.** `--write-baseline` only drops entries:
  any new hit is `REFUSED` and the command exits 1. Recording everything
  takes `--write-baseline --bootstrap`, which was used once, in phase 69,
  and any later use shows in the file's diff.

**Build wiring.** `scripts/build_icml_paper.sh` runs the scanner as the
`=== hand-typed numbers in the prose ===` gate on the normal and the
anonymous build, after the AI-language gate. A failure counts towards
`DO NOT SUBMIT`, exactly as the other gates do. Shown failing on a
scratch tree with `AEP_PAPER_ICML_DIR`.

## 11. Phase 70 (ICML-5b): N1 prose, and the macro file wired in

`paper-icml/main.tex` now reads `\input{generated/numbers-n1}` right
after `\input{generated/numbers}`, in the preamble. The appendix is
`\input` into the same document, so it sees the same macros; the
"Not yet wired" note of §10.1 no longer applies to the ICML tree. The
IEEE tree still does not read the file.

Two layout facts for the compression phase:

* `tab:nonclaims` (model section) and `tab:classification` (protocol
  section) are now `[tp]`. With N1's rows each grew past what a `[t]`
  float may occupy. As `[t]` they could not be placed, and because LaTeX
  keeps floats of one type in order, every later table queued behind
  them, past the references. `[tp]` lets them take a float page.
  Compressing them may allow `[t]` again.
* The prose-number baseline went from 25 to 22 entries
  (`--write-baseline`, which only drops). The phase 70 report lists the
  remaining 22 and the macro each would need.

## 12. Phase 71 (ICML-5c): the requested macros, baseline 22 → 9

`scripts/paper_tables.py` appends 20 macros to
`paper/generated/numbers-n1.tex` (the file `paper-icml/main.tex` already
inputs; `numbers.tex` was not touched, because the IEEE orphan check fails
unused macros there). Each carries its source, filter and arithmetic in a
comment, and the generator refuses to write if a cross-check disagrees.

* **N1 design** (`n1-analysis.json`, cross-checked against
  `matrix-progress.jsonl`): `\NegOnlyStaleLow`/`High`,
  `\NegOnlyForeignRate` (rendered `1/n`, refused if 1/ρ is not whole),
  `\NegOnlyRunsPerCell`, `\NegOnlyExecsPerRun`, and the ρ difference
  `\NegOnlyHTwoPrimeDelta` (point COMPUTED from the two shares and checked
  against the stored difference; `Low`/`High` read, because a clustered
  bootstrap interval cannot be rebuilt from the marginals).
* **TLC counterexample lengths** `\TlcStepsUntruthfulDup`,
  `\TlcStepsNoReconcileDelay`, `\TlcStepsOperator`: the number of states in
  the action sequences phase 57 stored ("The nine existing
  counterexamples…"), with the violated property checked against the
  config's `EXPECT` header. Lengths, not the DEPTH column.
* **Full RQ1 plan** `\MatrixPlanRuns`, `\MatrixPlanWallHours`: the planner's
  print-out `reports/raw/e6-matrix-plan-full.txt` (runs must equal the
  per-tier and per-regime sums; hours are seconds/3600 rounded to whole
  hours — an estimate).
* **B4b's deferred cell** `\BfourbDeferredNoDispatchApplied`,
  `\BfourbDeferredExecutions`: the matrix `per-execution.csv` that
  `--analysis` already names, with the filter `\AbdZeroDispatchApplied` uses.
* **The 2026-09-03 archive** `\ArchiveOneRoots`, `\ArchiveOneRunDirs`,
  `\ArchiveOneFiles`, `\ArchiveReanalysisIdentical`,
  `\ArchiveReanalysisNormalised`: `reports/raw/phase11-archive-build.json`
  and `…-verify.json` (per-file verdicts recounted against the totals).

New CLI flags `--matrix-plan-dump`, `--archive-build`, `--archive-verify`
default to the committed files, like phase 69's, so `check_paper_numbers.py`
and the Makefile reach them without being edited.

**BLOCKED: the 2026-09-15 extension.** Its `ARCHIVE-METADATA.json` and
build output live in `/root/aep-raw-archive-ext`, outside the repository;
phase 35 records its counts only in a hand-formatted table, and the
metadata's own run count (992) differs from the 1 332 the text states. So
11, 1 332, 18 494 (twice), 2 790, 44 794, 848 and 42 stay typed, and so
does 26 300 on the "extracted and checked" line: the baseline keys an
entry on its whole stripped line, so making 26 300 a macro there would
re-key the 18 494 entry beside it, which the "only shrinks" rule does not
allow. Nine baseline entries remain; strict mode stays off until they go.

## 13. Phase 72 (ICML-6): the 8-page main text, the page gate, relocation

Prompt: `prompts/phase-72-icml-compress-2026-12-16.md`. Report:
`reports/phase-report-72-icml-compress-2026-12-16.md`.

### 13.1 What counts toward the 8 pages

ICML 2027 limits the main body to 8 pages; references, the appendix, the
impact statement and the AI disclosure are unlimited and uncounted
(`docs/41` §1 row F1, from the Call for Papers and the Author
Instructions). In `paper-icml/main.tex` the bibliography is typeset
immediately before the `% ICML-APPENDIX-STARTS-HERE` marker and the
appendix after it, so the counted text is **everything typeset before the
References heading**.

### 13.2 The page gate: `scripts/check_icml_pages.py`

```
uv run --frozen python scripts/check_icml_pages.py paper-icml/main.pdf
uv run --frozen python scripts/check_icml_pages.py --sections paper-icml/main-anon.pdf
```

* Reads the **built PDF** with `pdftotext -bbox-layout`, drops the running
  header, the page number and the review-mode line numbers in both margins,
  and finds the first text line reading exactly `References` at a column's
  left edge.
* Main text = `(page − 1) + 0.5·column + 0.5·f`, where `f` is how far down
  the column's text area the heading starts; `f` is 0 when no body line
  precedes the heading in its column, so a References heading at the top of
  page 9 measures exactly 8.0 and one body line above it fails.
* Fails (exit 1) above 8 pages (`--max-pages`), when no References heading
  is found, or when `pdftotext` is missing or fails.
* `--sections` prints where each numbered section, the References heading
  and each appendix section start, and their lengths.
* `scripts/build_icml_paper.sh` runs it on **both** builds, after the
  prose-number gate. `tests/test_check_icml_pages.py` drives every failing
  branch on synthetic bbox XML; two tests read the built PDFs.

### 13.3 Relocation in the prose-number gate

`check_prose_numbers.py` keys its allowlist and baseline by file, so moving
a paragraph into `appendix.tex` turned its entries STALE and its literals
into FAILs although nothing was added. New mode:

```
mkdir -p .scratch/before && git archive HEAD paper-icml | tar -x -C .scratch/before
uv run --frozen python scripts/check_prose_numbers.py \
    --relocate-from .scratch/before/paper-icml
```

It writes nothing unless the multiset of `(literal, stripped line)` over the
before-copy equals that of the current tree; an added, removed or re-worded
literal is listed and refused. It then re-keys each allowlist entry to the
file(s) its covered hits now sit in (merging entries that become identical),
checks that exactly the same hits are exempted and none goes stale, and
rewrites the baseline with the same entries re-keyed (count cannot grow).
A hit is now credited to its most specific covering allowlist entry (longest
context), so a broad entry (`24 hours`) cannot make a narrow one
(`at least 24 hours`) look stale once both sit in one file; which hits are
exempt is unchanged. Phase 72 result: 52 hits before and after, baseline
9 → 9 (re-keyed to `appendix.tex`), 25 allowlist entries re-keyed, 4 merged.

### 13.4 Layout of the moved material

Nothing was deleted. Blocks were cut from the section files and pasted
unchanged into eight new appendix sections at the end of
`paper-icml/appendix.tex` (K–R: traces, model, protocol, implementation,
evaluation, related work, artifact, threats), each with a label
(`app:…`) that the main text points to.

## 14. Phase 73 (ICML-6b): the repository-path gate across wrapped URLs

### 14.1 What phase 72 left blocked

After phase 72 moved material into the appendix and both builds settled at
7.85–7.89 main-text pages, `bash scripts/build_icml_paper.sh --anonymous`
still exited 1 and `paper-icml/main-anon.pdf` was the pre-compression PDF.
The sole failing gate was `scripts/check_no_repo_paths.py`, flagging
`docs/latest/operate/oss_and_stack/` as a repository path. That string is
the second half of the Redis-persistence citation URL,
`https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/`.
In the compressed two-column layout pdftotext interleaved a line from the
other column (the Kung/Robinson VLDB citation) between the URL's two
halves, and the pre-phase-73 gate only consulted the single physically
preceding line, so it saw no URL context and the continuation looked bare.

### 14.2 The fix

`scripts/check_no_repo_paths.py` now computes URL spans with a line-order
state machine (`_compute_wrapped_url_spans`). A line containing
`https?://` or `doi.org/` opens a URL; the URL stays open across
subsequent lines until it is either terminated or
`_URL_CONTINUATION_MAX_SLACK` (4) non-continuation lines go by. A
"continuation" line is one whose stripped body is entirely URL-path
characters (no whitespace), which keeps a real repository path in prose
(always carrying spaces) OUT of the exemption even when it sits near a
cited URL. This replaces the pre-phase-73 one-line context lookback.

### 14.3 The anonymous-mode identifier check

Phase 73 also adds a `--anonymous` flag to the same gate. When set, the
script derives the repository slug and the GitHub organisation from the
`\artifacturl` macro in `paper-icml/main.tex` (same source the anonymity
gate reads) and fails on any occurrence of those tokens anywhere in the
PDF, including inside a URL whose host is `github.com`. The normal build
does NOT pass `--anonymous`: its author block intentionally carries the
repository URL. `scripts/build_icml_paper.sh` passes `--anonymous` on the
`--anonymous` side only, so the normal build is unchanged.

### 14.4 Tests, broken input and real PDF

`tests/test_no_repo_paths.py` adds 17 cases (37 → 54 total): the wrapped
Redis URL with and without multiple foreign lines in between; a path that
appears many lines after a URL (bounded slack, so it still fails); each
real-path example named in the phase-73 prompt
(`docs/41-icml-2027-paper-plan.md`, `experiments/results/matrix/`,
`scripts/build_paper.sh`, `reports/phase-report-73-icml-anon-fix-2026-12-16.md`);
a github.com URL naming a synthetic org/slug fires in `--anonymous` mode;
a github.com URL naming a different org still passes; the derivation
helper refuses to pass when the macro carries an anonymous placeholder; a
subprocess test runs the full CLI against a scratch text file containing
a repository path and asserts exit 1.

## 15 Phase 74 (ICML-7): two figures in the body

Prompt: `prompts/phase-74-icml-figures-2026-12-16.md`. Report:
`reports/phase-report-74-icml-figures-2026-12-16.md`.

### 15.1 Where the new figures live

New figures are ICML-specific, so they live under `paper-icml/figures/`
(a new directory) rather than `paper/figures/` — the standing rule in
`docs/26` §3 forbids modifying anything under `paper/` except through
`paper/generated/`. The ICML build already reaches that directory via
`TEXINPUTS=".:paper-icml//:paper//:"` (see §4), so
`\input{figures/capability-lattice}` and
`\includegraphics{figures/n1-outcomes}` resolve without any script
change on the include side.

Both figures are tracked in the repository (committed `*.tex` for the
TikZ file, committed `*.pdf` for the matplotlib figure), matching the
convention of `paper/figures/figure-1-undetected-vs-ambiguity.pdf` and
`paper/figures/state-machine.tex`. The companion data JSON
`paper-icml/figures/n1-outcomes.data.json` is tracked too: it is the
record the macros-vs-figure gate reads so it does not need to rasterise
the PDF.

### 15.2 Figure 1 — the capability lattice (TikZ)

`scripts/gen_capability_lattice.py` emits
`paper-icml/figures/capability-lattice.tex` from a single Python
literal (`LATTICE`) that records, per capability class, the recovery
outcomes it can conclude. Supports `--check` for byte-for-byte
regeneration diffing (same convention as
`scripts/gen_state_machine.py`).

`scripts/check_capability_lattice_matches_table.py` is the agreement
gate. It parses the `tab:capabilities` LaTeX (in
`paper-icml/appendix.tex` since phase 74 moved it there; it falls back
to `paper-icml/sections/03-model.tex` if needed) and the `LATTICE`
literal, translates the table's prose vocabulary
(`applied`/`not-applied`/`none`) to the lattice outcome vocabulary
(`APPLIED`/`REFUTED`/`PERMANENTLY_AMBIGUOUS`), and refuses on any
mismatch. Wired into `scripts/build_icml_paper.sh`. Shown failing on a
scratch tree where one row of the table's prose was swapped from
`not-applied` to `applied`; raw output at
`<scratch>/raw/lattice-check-fails-on-broken-input.txt`.

### 15.3 Figure 2 — N1 outcomes (matplotlib)

`scripts/gen_n1_outcomes_figure.py` reads
`experiments/results/n1-negative-only-2026-12-15/analysis/n1-analysis.json`
(frozen) for the raw H2, H2′, H1 and H3 values, cross-checks each
against the corresponding macro in `paper/generated/numbers-n1.tex`
before writing anything, and emits:

* `paper-icml/figures/n1-outcomes.pdf` — vector figure, two panels
  side-by-side, Okabe–Ito palette with hatching so the two bar classes
  remain distinguishable in greyscale;
* `paper-icml/figures/n1-outcomes.data.json` — the eleven literal
  values the figure embeds, keyed by macro name.

`scripts/check_n1_figure_matches_macros.py` is the agreement gate. It
reads `numbers-n1.tex` and the data JSON, converts each macro to a
number and compares to the figure's value; fails on any drift. Wired
into `build_icml_paper.sh`. Shown failing on a scratch copy of
`numbers-n1.tex` with one macro nudged, and on a scratch copy of the
data JSON with one bar shifted.

### 15.4 Blocks moved to make room

Starting at 7.89 / 7.85 main-text pages (phase 72), adding both
figures pushed the normal build to 8.61. The following blocks moved
into the appendix (never deleted), with a one-sentence pointer left in
the body:

| Block | From | To | Reason |
|---|---|---|---|
| `tab:capabilities` (full endpoint-capability table, 4 rows + caption) | §3 `sections/03-model.tex` | `app:model-capabilities` in appendix L | Fig 1 subsumes it in the body; the full prose vocabulary stays in the appendix. Anticipated by `docs/41` CC15. |
| `tab:n1-verdicts` (RQ5 hypotheses + verdicts, 4 rows + caption) | §6.6 `sections/06-evaluation.tex` | `app:eval-n1-verdicts` in appendix O | Fig 2 displays H2/H2′ and H1/H3 numerically; the row-by-row verdicts remain in the appendix. |
| "The control and the collection" second sentence (pre-registered tooling checks) | §6.6 `sections/06-evaluation.tex` | `app:eval-n1-control` in appendix O | Figure 2 made the H1/H3 figures central in the body; the sanity-check wording that did not reach a verdict moved behind a pointer. |
| "Platform" paragraph (WSL2 / Windows / Docker details) | §9 `sections/08-threats.tex` | `app:threats-platform` in appendix R | Platform host specifics move behind a pointer; the latency incremental-floor point stays in the body. |

Reflow: §7 grew by ~0.15 pages and §9 by ~0.09 after Fig 2 took the
top of a page via `[!tb]`; the moves above offset this. The final
main-text lengths are 7.97 pages in the normal build and 7.93 pages in
the anonymous build.

### 15.5 Readability and anonymity

* Both figures are vector PDFs (TikZ for Fig 1 compiled into the
  document, matplotlib PDF for Fig 2 embedded via `\includegraphics`).
* No colour-only encoding: Fig 1 uses a thicker border on the
  AUTHORITATIVE cell (the baseline) + per-cell italic notes; Fig 2
  uses the Okabe–Ito blue/orange palette plus distinct hatching
  patterns (``///`` vs ``\\\``) so greyscale reproduction preserves
  the distinction.
* No identifying text in either figure's source or output.
* Matplotlib runs with `pdf.use14corefonts=True`, no font paths are
  embedded, and `fig.savefig(metadata={...})` wipes the embedded
  figure's DocInfo. The outer anonymous PDF's DocInfo is already
  cleared by `\pdfsuppressptexinfo=-1`, `\pdfinfoomitdate=1` and the
  phase-67 `\hypersetup` wipe, so Fig 2 embeds cleanly in the
  anonymous build (`check_icml_anonymity.py`: PASS, "names nobody").

### 15.6 Tests

`tests/test_gen_capability_lattice.py` (6 tests): `--check` on the
committed figure, `--check` on a drifted figure (renamed outcome in
the TikZ source), the agreement gate on the committed sources, the
agreement gate on a drifted table row, the agreement gate on a figure
with a class literal dropped, and a fails-closed check on a missing
input file.

`tests/test_gen_n1_outcomes_figure.py` (7 tests): the data JSON is
well-formed, the PDF has a valid header, the agreement gate passes on
the committed sources, it fails when the macros drift, it fails when
the data JSON drifts, and it fails closed on missing macros / missing
data files.

Matplotlib itself is not required for the tests: the pure-Python side
(macro parsing, data-JSON parsing, agreement gate) is exercised, and
the PDF regeneration is exercised by the build.

## 16 Phase 75 (ICML-8): the impact statement

Prompt: `prompts/phase-75-icml-impact-2026-12-16.md`. Report:
`reports/phase-report-75-icml-impact-2026-12-16.md`.

### 16.1 The rule and its source

`docs/41-icml-2027-paper-plan.md` §1 row **ET** (source: ICML 2027 Call
for Papers, read 2026-12-16):

> Impact statement is required; separate section at end, uncounted
> toward the 8 pages.

Row **F1** of the same table (source: CFP and Author Instructions, read
2026-12-16) states the same more broadly: *"References, appendix, impact
statement and AI disclosure are unlimited and uncounted."* `icml2027.sty`
carries no `\impactstatement` macro (`grep -ni impact` returns nothing),
so the heading is written in the author's source as
`\section*{Impact Statement}` — same shape the stock `example_paper.tex`
in the `icml2027.zip` archive uses for "Acknowledgements" (unnumbered,
label-safe, counted by the class the same way).

### 16.2 Where the statement sits in `paper-icml/main.tex`

Immediately after `\input{sections/08-threats}` (the paper's last
numbered body section) and before `\bibliographystyle{icml2027}`:

```latex
\input{sections/09-artifact}
\input{sections/08-threats}

\section*{Impact Statement}
\label{sec:impact}
<two paragraphs, ~142 words>

\bibliographystyle{icml2027}
\bibliography{refs}
```

The block is kept in `main.tex` rather than in a new `sections/10-impact.tex`
on purpose: it is a one-time, short, paper-specific piece of prose, not a
section file every paper variant would re-use. Keeping it next to the
`\bibliography` call puts it at the structural point the rule names ("at
end", between the last numbered section and the bibliography).

### 16.3 The page gate reflects the rule

`scripts/check_icml_pages.py` previously ended the counted main body at
the `References` heading (`HEADING = "References"`). Since phase 75 it
ends at the FIRST of two recognised main-body-end headings:

```python
BODY_END_HEADINGS: tuple[str, ...] = ("Impact Statement", "References")
```

Order inside the document, not the tuple, decides. The ICML tree now
measures to the `Impact Statement` heading and its 0.18 pages of prose
sit in the uncounted region alongside References and the appendix. A PDF
that has no Impact Statement (e.g. an older build or the IEEE tree if it
ever reused this gate) still measures to the `References` heading, so the
change is backward-compatible.

The `--sections` listing prints the Impact Statement heading in document
order; `References` still toggles appendix-letter recognition
(appendix `A` starts after References, never after an earlier Impact
Statement).

### 16.4 Still fails closed on a broken input

The standing rule says a gate that cannot fail is decoration. Two
proofs of the rule-13 pairing are retained:

1. **CLI, real PDF:** running the gate with a tightened limit prints
   `main text is 7.97 pages, over the 7-page limit` and exits 1 (raw at
   `<scratch>/raw/page-gate-broken-tighter-limit.txt`).
2. **Synthetic PDF with Impact Statement, overflowing body:**
   `tests/test_check_icml_pages.py::test_body_overflow_with_impact_statement_still_fails`
   and its CLI sibling `…_fails_through_main` drive a synthetic
   `pdftotext -bbox-layout` XML with body material on page 10 above the
   Impact Statement heading; the gate measures > 8 pages and exits 1.
3. **No main-body-end heading at all:**
   `…::test_missing_both_end_headings_fails_closed` drives a PDF that
   has neither Impact Statement nor References; the gate refuses to
   guess and exits 1.

### 16.5 The statement's content (what it does and does not claim)

The paragraph is written to the paper, not the template boilerplate.
It names the intended benefit (fewer undetected duplicates and fewer
lost effects when automated callers drive non-idempotent legacy APIs),
names the harm pathway (fail-closed declaration can delay or block a
legitimate operation; a refutation made under a stale read or against
an endpoint that violates the stated assumptions `S0`–`S5` would
authorise a duplicate on a retrying caller, which for payment,
settlement or messaging APIs is real harm), and states the scope limit
(mock endpoints only, no production deployment is claimed). It carries
no numbers — the only digits in it are the `0` and `5` of the `S0–S5`
label — so the prose-number gate's "single digits are not hits" rule
leaves it alone. It avoids every AI-language-gate pattern (`LLM`,
`large language model`, `AI`, vendor names, `coding agent`, etc.); the
word "agent" on its own is explicitly legitimate in this manuscript
and does not appear in the statement anyway.

### 16.6 Tests, builds and what moved

**Tests (new, `tests/test_check_icml_pages.py`, +7 cases, 21 → 28 total;
all 21 pre-existing cases pass unchanged):**

* `test_impact_statement_at_top_of_page_nine_is_exactly_eight_pages`
* `test_impact_statement_takes_precedence_over_a_later_references`
* `test_body_overflow_with_impact_statement_still_fails`
* `test_body_overflow_with_impact_statement_fails_through_main`
* `test_missing_both_end_headings_fails_closed`
* `test_references_only_still_works_for_older_pdfs`
* `test_section_starts_lists_impact_statement_before_references`

**Builds.** `bash scripts/build_icml_paper.sh` and
`bash scripts/build_icml_paper.sh --anonymous` both exit 0 with every
gate PASSing. Normal build: 45 pages total, main text 7.97 pages (limit
8), Impact Statement heading on page 8 right column, References heading
on page 9. Anonymous build: 45 pages total, main text 7.93 pages,
anonymity gate "names nobody". No content moved to the appendix (the
rule excludes the statement from the count, so no room needed to be
made); nothing was deleted.

## 17 Phase 76 (ICML-9): related work for the ICML version

Prompt: `prompts/phase-76-icml-related-2026-12-16.md`. Report:
`reports/phase-report-76-icml-related-2026-12-16.md`.

### 17.1 The three new citations

Three recent third-party arXiv preprints were added to
`paper-icml/refs.bib` and positioned in both the body and appendix
related-work sections:

| key                      | eprint        | positioned on                                             |
|--------------------------|---------------|-----------------------------------------------------------|
| `li2026exactlyonce`      | 2609.29095    | tool-contract vs NEGATIVE\_ONLY\_READBACK (difference a + b) |
| `trofimov2026recovery`   | 2611.31554    | agent-recovery harm vs per-call typed ambiguity (a)          |
| `khan2026resume`         | 2608.03836    | workflow-persistence contract vs call-boundary (c)          |

Only the five fields the prompt allows are populated on each entry
(`author`, `title`, `year`, `archivePrefix`, `eprint`); no `journal`,
no `volume`, no `doi`, no `note`. The entry type is `@misc`, which
`icml2027.bst`'s `empty.misc.check` passes as long as `author`,
`title` and `year` are each populated. Only the pre-existing warning
`Warning--empty year in richardson-transactional-outbox` remains.

### 17.2 A new cited-title exemption in `scripts/check_no_ai_language.py`

The title of arXiv 2609.29095 contains "LLM Agents", a flagged
generative-AI term. `EXEMPT_CITATIONS` now also carries that title; the
phase-67 mechanism matches the title across line wraps, hyphenation and
soft hyphens, so the two-column ICML reference list extracts the title
contiguously and the exemption fires. `tests/test_no_ai_language.py`
adds a parametric `test_phase76_wrapped_exempt_title_passes` (flat,
wrap, hyphenated-wrap, many-wraps) and a companion
`test_phase76_prose_use_of_llm_is_still_caught` that proves the gate
still fires on "LLM" outside the exempt title. The IEEE build's
`paper/refs.bib` did not gain a corresponding entry, so
`test_every_exemption_is_a_title_in_refs_bib` was relaxed into
`test_every_exemption_is_a_title_in_at_least_one_refs_bib`: every
exemption must name a real title in at least one tree, so a typo or an
abandoned exemption still fails.

### 17.3 A new cited-author exemption in `scripts/check_icml_anonymity.py`

The paper's author (`Hamza Khan`) and the cited author of arXiv
2608.03836 (`Sajjad Khan`) share a surname. The icml2027.bst
author-year style renders the cited author as `Khan, S.` in the
reference list and as `(Khan, 2026)` in body parentheticals, so the
plain tokens `Sajjad Khan` never appear in the extracted PDF text.
`TOKEN_EXEMPTIONS["Khan"]` therefore matches only those two rendered
forms --- `Khan, S.` and `Khan, 2026` --- and every other `Khan`
(including `Hamza Khan`, `Khan, H.`, `Dr. Khan`, and `Khan, 2024` with
any non-2026 year) is still caught. This parallels the pre-existing
FAST exemption (`Storage Technologies (FAST)`, the USENIX venue), which
likewise exempts an author-token only in a precise cited-work context.
`tests/test_icml_anonymity.py` adds
`test_cited_khan_bibliography_entry_is_exempt`,
`test_cited_khan_body_parenthetical_is_exempt`,
`test_khan_outside_citation_contexts_still_fails` (seven cases) and
`test_token_exemptions_has_khan_entry` to prove the gate still fails
closed on broken input.

### 17.4 Builds and lengths

Both builds exit 0 with every gate PASSing. Normal build: 46 pages
total, main text 8.00 pages (exactly the limit), Impact Statement on
page 9. Anonymous build: 46 pages total, main text 7.97 pages, Impact
Statement on page 8, anonymity gate "names nobody". Related Work grew
from 0.25 pages (phase 72) to 0.44 pages (normal) / 0.44 (anonymous),
inside the 0.5-page budget in `docs/41` §3.1. No body block was moved
to the appendix: the compression was absorbed by tightening the
opening paragraph and dropping the explicit three-question list from
the body (the list is now only in \cref{app:related}).

## 18 Phase 80 (ICML-13): reviewer-visible polish

Report: `reports/phase-report-80-icml-polish-2026-12-17.md`.

### 18.1 The generated outcomes caption is read with `\'` neutralised

`scripts/paper_tables.py` writes `artifact\'s` into the caption of
`paper/generated/table-outcomes.tex`; in LaTeX `\'s` is an acute on `s`,
so the PDF showed `artifactś`. The generator and its output are shared
with the IEEE tree and were out of scope, so
`paper-icml/sections/06-evaluation.tex` reads that one file inside

    {\def\'{'}\expandafter\def\csname @acci\endcsname{'}%
    \input{generated/table-outcomes}}

Both definitions are needed: every float and parbox resets `\'` to
`\@acci` on entry (`\@arrayparboxrestore`), so `\def\'` alone never
reaches a caption. The group keeps the change local; an accent later in
the document is unaffected. `tests/test_icml_no_stray_accent.py` checks
the sources (CI-safe; no untracked PDF is read) and carries the
text-level detector, runnable on a built PDF:
`uv run --frozen python tests/test_icml_no_stray_accent.py paper-icml/main-anon.pdf`.
Remove the wrapper once the generator writes `artifact's`.

### 18.2 Section 8 differs between the builds

`paper-icml/sections/09-artifact.tex` has an `\ifanonymous` branch. The
anonymous build describes the review supplement as it is built by
`scripts/build_anonymous_supplement.py` (code, harness, mock provider,
baselines, analysis pipeline, formal model, frozen analysis products,
`paper/generated/`; no raw run directories, no LaTeX source). The normal
build keeps the public-repository sentence. Appendix Q adds one
anonymous-only sentence saying neither raw archive is in the supplement.

### 18.3 Known fragility: the bbl-identity grep and log wrapping

`scripts/build_icml_paper.sh` finds `(./<job>.bbl` in the pdflatex log
with one grep. pdflatex wraps log lines at 79 characters
(`max_print_line`), so an unrelated text change can split the token
across two lines; the grep then finds nothing and `set -e` exits 1 with
no message. It happened during phase 80 and went away as the text
settled. Workaround without editing the script:
`max_print_line=10000 bash scripts/build_icml_paper.sh`. Proposed fix
(not applied; out of phase-80 scope): `export max_print_line=10000`
next to the `TEXINPUTS` export.

## 19 Phase 82 (ICML-12): the Overleaf bundle

`overleaf-icml/` and `overleaf-icml.zip` (same files, flat at the zip
root) are a self-contained, anonymous Overleaf project generated from
`paper-icml/` and the `paper/generated/` macros. They compile with plain
pdfLaTeX, no TEXINPUTS, BSTINPUTS or script. Both are generated: never
edit them by hand.

**Regenerate** (after rebuilding `paper-icml/main-anon.pdf` with
`bash scripts/build_icml_paper.sh --anonymous`):

    bash scripts/build_overleaf_bundle.sh           # write + audit + compile check
    bash scripts/build_overleaf_bundle.sh --check   # drift only, writes nothing
    bash scripts/build_overleaf_bundle.sh --private # non-anonymous, .scratch/ only

**What goes in.** `scripts/build_overleaf_bundle.py` walks `\input`,
`\includegraphics`, `\bibliography` and `\bibliographystyle` from
`paper-icml/main.tex` (comments stripped), resolving each path against
`paper-icml/` then `paper/`, the TEXINPUTS order of the local build, and
keeps the path unchanged in the bundle (`generated/numbers.tex` stays
`generated/numbers.tex`). It refuses an unresolved path, a path that a
recursive search could resolve somewhere else, and any input not listed
by `git ls-files`. It adds the vendored `.sty`/`.bst` files and all of
`paper-icml/figures/`. Every file is copied byte for byte except
`main.tex`. That file gets a header that defines `\ANONYMOUS` and sets
the three pdfTeX primitives the `--anonymous` build passes, and it loses
the `\else` branch of each `\ifanonymous` and the archive-DOI macros. The
author name, affiliation, e-mail, repository URL and DOI are therefore
absent from the bundle, not just left out of the typeset output. The zip
has no timestamps (1980-01-01 on every entry), no extras or comments, and
its entries are sorted. Two builds give the same sha256.

**Audit.** The finished zip is scanned with the identifier set of
`scripts/check_anonymous_supplement.py`, plus hygiene checks: no `.git`,
`.scratch`, `__pycache__` or `.DS_Store` entry, and no absolute home path
in any file. There is one named exemption: the BibTeX field
`author = {Sajjad Khan}` of a cited work in `refs.bib`. The supplement
ships no `.bib`, so it never needed this exemption. Because the builder
carries that literal, the supplement audit flags it. The builder, its
wrapper and its test are therefore on the supplement's `EXCLUDE_EXACT`
list.

**Equality check.** The script copies the bundle to a temporary directory
outside the repository and removes TEXINPUTS, BSTINPUTS and BIBINPUTS. It
sets `max_print_line=10000`, then runs pdflatex, bibtex and pdflatex
twice, plus more pdflatex passes while the log asks for a rerun (at most
6 passes in total, as latexmk on Overleaf would). It then compares the
result with `paper-icml/main-anon.pdf`. Four things must match: the total
page count (`check_icml_pages.py`), the page on which References starts,
the main-text length in page units, and the `pdftotext -raw` text after
whitespace normalisation. The text is compared as a word sequence, and a
mismatch prints a unified diff. Any difference exits 1.

**Drift.** `tests/test_overleaf_bundle.py` fails when the committed
folder or zip differs from a fresh build. It also shows, on a scratch
copy of the sources, that the check fails when one section, one figure
or one generated macro file changes.

**Overleaf settings.** Compiler pdfLaTeX, main document `main.tex`, TeX
Live 2025 if offered (the local reference build is TeX Live 2025).
Upload `overleaf-icml.zip` via New Project → Upload Project.
`overleaf-icml/README.txt` repeats these settings.

## 20 Phase 85 (ICML-17): hyperref link borders

**The bug.** `paper-icml/icml2027.sty` (lines 179-198, as vendored) sets
its hyperref options -- `pdfborder=0 0 0`, `colorlinks=true`, and a
`mydarkblue` link/cite/file/url colour -- inside `\ifdefined\hypersetup
... \fi`. `paper-icml/main.tex` loaded `\usepackage{hyperref}` on line 70,
*after* `\usepackage{icml2027}` on line 55, so `\hypersetup` was
undefined when the style executed and the whole block was silently
skipped. The resulting PDF carried hyperref's own compiled-in defaults:
every `/Subtype /Link` annotation had `/Border [0 0 1]` (a 1-pt box)
plus the per-type `/C` colour (green for citations, red for internal
references, cyan for URLs). The boxes do not print on paper but every
common PDF viewer renders them; a reviewer would have seen 500+ coloured
rectangles on the opened PDF.

**The fix** is one block in `paper-icml/main.tex` only, immediately after
`\usepackage{hyperref}`:

* `\providecolor{mydarkblue}{rgb}{0,0.08,0.45}` (xcolor's `\providecolor`
  is "define if undefined"; the style's own `\definecolor` never ran, so
  without this the next line fails to find the colour);
* `\hypersetup{pdfborder=0 0 0, pdfpagemode=UseNone, colorlinks=true,
  linkcolor=mydarkblue, citecolor=mydarkblue, filecolor=mydarkblue,
  urlcolor=mydarkblue}` -- the same six keys the style's guard-blocked
  block held, in the same order. `pdftitle`/`pdfsubject`/`pdfkeywords`
  are deliberately NOT set here: the anonymous branch's own
  `\hypersetup{pdfauthor={},pdftitle={},...}` keeps them empty, and the
  normal build inherits them empty too. The vendored `icml2027.sty` is
  not edited.

**The gate.** `scripts/check_icml_link_borders.py` parses the built
PDF's `/Subtype /Link` annotations (walking `/Type /ObjStm` compressed
object streams end to end, no third-party PDF library) and refuses any
annotation whose `/Border` width is > 0 or whose `/Border` entry is
missing (hyperref's compiled-in default is `[0 0 1]`, which this gate
treats as a visible box). A `/C` triple on an annotation whose border
is `[0 0 0]` is tolerated: with `pdfborder=0 0 0` the box has zero
width even when hyperref still emits `/C`. The gate runs on both the
normal and the anonymous build (`scripts/build_icml_paper.sh`) and is
also re-run from `scripts/check_icml_submission_ready.sh` (step 04i),
so a stale PDF left from a pre-phase-85 build is caught at readiness
time too. `tests/test_check_icml_link_borders.py` drives the parser
against the known-broken annotation shape
(`/Border[0 0 1]/C[0 1 0]`), the known-fixed shape (`/Border [0 0 0]`),
the `colorlinks=true + pdfborder=0 0 0` shape (border 0, `/C` dark
blue -- must pass), the missing-`/Border` shape (hyperref default,
must fail), a compressed `/ObjStm` round-trip, and the committed
`paper-icml/main-anon.pdf`; the committed-PDF test fails on the
pre-fix PDF and passes on the post-fix PDF.

**Before/after.** Measured against the committed PDFs on
2026-12-21: the pre-fix `paper-icml/main-anon.pdf` had 527 of 527 link
annotations with `/Border [0 0 1]` and a non-black `/C` triple (527
failures reported by the gate). The post-fix PDF has 527 of 527 link
annotations with `/Border [0 0 0]` (0 failures, gate passes). The
non-anonymous build went from 530/530 failures to 530/530 clean. Total
page count is unchanged (46), anonymous main text is unchanged (7.95
pages, limit 8.0), US letter page size and anonymous DocInfo keys are
unchanged (all six empty, byline "Anonymous Authors" present), figure
layout gate still passes, bundle equality check still passes.

**Review-ruler ruler is untouched.** The left-margin line-number ruler
(`icmlruler`, drawn via `\AddToShipoutPicture`) is the official ICML
review format and is NOT a link annotation; this phase changed no
ruler code and the ruler still appears on every page of both PDFs.

## 21 Phase 86 (ICML-18): Overleaf PREVIEW variant with no ruler

Prompt: `prompts/phase-86-overleaf-noruler-2026-12-21.md`.

**Preview only; never submit this variant.** The ICML submission build
keeps the grey left-margin line-number ruler (reviewers reference lines
by that number). The *author-side* Overleaf preview is easier to read
without it. Phase 86 adds an opt-in flag to
`scripts/build_overleaf_bundle.py` that produces a separate,
never-committed variant with the ruler suppressed. **The submission
PDF still carries the ruler; the committed `overleaf-icml/` folder and
`overleaf-icml.zip` are unchanged.**

**The flag.**

    bash scripts/build_overleaf_bundle.sh --no-ruler

writes `.scratch/overleaf-noruler/overleaf-icml/` (folder) and
`.scratch/overleaf-noruler/overleaf-icml-noruler.zip` (zip). Both are
anonymous (same anonymising transform and empty PDF metadata as the
submission bundle), deterministic (same 1980-01-01 zip epoch, sorted
entries, compresslevel 9), and sit under `.scratch/` which is
gitignored. The flag refuses to write to `overleaf-icml/`,
`overleaf-icml.zip`, or anywhere outside `.scratch/`; it refuses to
combine with `--private`; and the shell wrapper skips the default
compile-check because the variant's PDF text differs from
`paper-icml/main-anon.pdf` by the ruler counters (so the usual raw-text
compare is meaningless).

**The mechanism.** `paper-icml/icml2027.sty` draws the ruler through a
*single* `\AddToShipoutPicture` block at the end of the file (lines
754-766). A `grep` across `paper-icml/` and `paper/` confirms this is
the only call to `\AddToShipoutPicture` anywhere in the project. The
variant's `main.tex` -- and only the variant's -- gets one line injected
immediately after `\usepackage{icml2027}`:

    \AtBeginDocument{\ClearShipoutPicture}

`\ClearShipoutPicture` is provided by `eso-pic` (which `icml2027.sty`
already requires on line 124) and empties the shipout-picture hook that
`\AddToShipoutPicture` populates. Doing it at `\AtBeginDocument` means
the style's preamble additions have already run and are being discarded
before the first page ships, without touching the vendored style file.
The transform refuses to run if `\usepackage{icml2027}` is missing or
appears more than once (so a late preamble shuffle can't quietly inject
in the wrong place); the failing-first tests in
`tests/test_overleaf_bundle.py` cover both cases.

**The "ruler absent" gate** -- `scripts/check_icml_ruler_absent.py`
-- is the pass/fail evidence. It parses `pdftotext -bbox-layout`
output, counts three-digit words whose bbox centre sits in the
left-margin strip (`x < 75 pt`), and FAILs when at least 5 pages
each carry at least 20 such counters. Measured on 2026-12-21:

| PDF | Ruler-absent gate | Pages |
|---|---|---|
| `paper-icml/main-anon.pdf` (committed submission) | **FAIL** (18 of 46 pages carry >= 20 counters) | 46 |
| `.scratch/overleaf-noruler/.../main.pdf` (variant) | **PASS** (0 of 46 pages trigger) | 46 |

("A gate that cannot fail is decoration" -- docs/26 S3; the committed
submission PDF is the failing-first witness.)

**Verification** (clean directory, `TEXINPUTS`/`BSTINPUTS`/`BIBINPUTS`
unset, `pdflatex -> bibtex -> pdflatex -> pdflatex -> pdflatex`):

| Check | main-anon.pdf | --no-ruler variant | Same? |
|---|---|---|---|
| total pages | 46 | 46 | yes |
| 'Impact Statement' heading on page | 8 | 8 | yes |
| main-text length (limit 8.0) | 7.95 | 7.95 | yes |
| link-border gate (`check_icml_link_borders.py`) | PASS | PASS | yes |
| anonymity gate (`check_icml_anonymity.py`) | PASS | PASS | yes |
| ruler-absent gate | FAIL | PASS | *expected* |
| PDF text after stripping 3-4 digit ruler counters | 36329 words | 36329 words | **byte-identical word list** |

The text-after-ruler-strip comparison strips bare 3- and 4-digit tokens
(the counter format is `\fillzeros[3]`, so <=999 prints as three digits
and >=1000 as four), then whitespace-normalises; the word lists are
identical.

**Default outputs are unchanged.** The byte-for-byte proofs:

* `sha256(overleaf-icml.zip)` before the phase =
  `82a6a2108ed1e8793d46b8b8c844a19e6657adeebc6f5b86b765537cdc0ed096`;
  after the phase's edits and a default rebuild, the same.
* Every file under `overleaf-icml/` has the same sha256 before and
  after (33 of 33 files).
* `scripts/build_overleaf_bundle.py --check` exits 0.
* `tests/test_overleaf_bundle.py::test_committed_bundle_equals_a_fresh_build`
  passes.
* `tests/test_overleaf_bundle.py::test_default_build_contains_no_ruler_suppressor`
  pins that no ruler-suppression line can leak into the default build.

**Variant zip provenance** (reproducible with the same source tree):

    path:   .scratch/overleaf-noruler/overleaf-icml-noruler.zip
    size:   196 373 bytes
    sha256: d27b06f70b4b915fc897b3851078c1dc05bf56a0485a229289de516799bab545

(Determinism: two runs of the builder on the same `paper-icml/` and
`paper/generated/` trees produce identical bytes.)

**Tests added** (all 44 pass on 2026-12-21):

* `tests/test_overleaf_bundle.py` -- 10 new tests covering: anchor
  injected exactly once right after `\usepackage{icml2027}`; variant
  differs from the default bundle in `main.tex` and `README.txt` and
  nothing else; variant is deterministic and anonymity-audit-clean;
  `--no-ruler` and `--private` refuse to combine; CLI refuses writes to
  the committed folder/zip and outside `.scratch/`; the transform
  refuses a missing or duplicated anchor (failing-first); the default
  build cannot leak the suppressor.
* `tests/test_check_icml_ruler_absent.py` -- 9 unit tests driving the
  parser with synthetic `pdftotext -bbox-layout` payloads (ruler page,
  right-margin numbers, 2-digit numbers, 4-digit numbers, threshold
  edges, all-plain pages) and one integration test that runs the gate
  on the committed `paper-icml/main-anon.pdf` and asserts rc=1 (the
  failing-first witness).

**Readiness.** `scripts/check_icml_submission_ready.sh` continues to
run against the (unchanged) submission bundle; the only expected
finding on an uncommitted working tree is `08a`
(`Working tree clean on paper-icml/, scripts/, formal/, aep_core/`),
which is the standard caveat whenever any file under those paths is
edited before commit.

## 22 Phase 89 (ICML-theorem): capability characterization and its gate

*Superseded in part by section 23: the result is now a proposition, its scope
is reachable observations, and the gate below was rewritten.*

Phase 89 turns the paper's per-class claim into a theorem for all four
capability classes (`AUTHORITATIVE_READBACK`, `POSITIVE_ONLY_READBACK`,
`NEGATIVE_ONLY_READBACK`, `NO_READBACK`) and pairs it with an executable
companion gate. Scouting context and the deliberate decision not to
over-claim are in `reports/phase-report-87-icml-scout-2026-12-22.md`
(rank 3). The proofs and the formal observation model sit in the appendix
subsection labelled `supp:theorem`; the main-text theorem statement
replaces the two bare Propositions in `sec:protocol-negonly` with a
per-class block of at most eight lines, and the abstract and the C2
contribution point at it.

### 22.1 The gate

`scripts/check_capability_tightness.py` enumerates a small finite model
of executions per class and groups them by observation. An observation is
ambiguous when both an applied and a not-applied execution reach it; it
is decidable when only one does. The script then checks that AEP's actual
rule --- read directly from
`aep_core.core.connector_contract.classify_readback` and
`classify_aggregate`, never a copy --- concludes exactly outside the
ambiguous region. A `--self-test` flag runs four deliberately wrong rules
(a positive-only that refutes on absence, a no-readback that confirms, a
negative-only that refutes on `a1 - a0 <= d`, and an authoritative that
confirms on `UNKNOWN`); every one of them must fail the gate, which is
how we know the gate can fail (docs/26 section 3).

The model is bounded (`MAX_BASELINE=3`, `MAX_FOREIGN=3`, step sizes
`{1, 2}`); the appendix's "What the brute force does and does not
establish" paragraph says plainly that the gate does not prove the
theorem, the paper proofs do. The gate is wired into both
`scripts/build_icml_paper.sh` (the normal and anonymous builds) and
`scripts/check_icml_submission_ready.sh` (readiness item 11), so the
build turns red on a drift between the paper and the runtime.

### 22.2 Agreement with `tab:capabilities`

`scripts/check_icml_consistency.py` was extended with a fifth check
(`per-class theorem names every capability the enum declares`) that
parses the class column of `tab:capabilities` and compares the set to
`check_capability_tightness.CLASS_NAMES`, which itself is derived from
`ReconciliationCapability`. A new class added to the runtime enum but
missed in either the table or the theorem block (`supp:theorem`) is
caught by the gate.

### 22.3 Page budget

The anonymous main text stayed within the 8-page limit (7.88 pages, the
same as before phase 89). The per-class theorem statement in Section 4.3
replaces the Propositions 1 and 2 block but is of equivalent length; the
abstract was shortened by two words to keep the column wrapping that
`pdftotext` uses for the OpenReview metadata equality check. The proofs,
the observation model, the ordering discussion and the brute-force
paragraph all live in the appendix, which ICML counts as unlimited.

## 23 Phase 90 (theorem-fix): the characterization, corrected

A review found that the phase-89 theorem claimed more than its proof showed.
Each defect was checked against the source and held. The label `supp:theorem`
is kept, so old pointers still resolve; the text under it is Proposition 3.

### 23.1 What changed in the claim

- It is a proposition. For `AUTHORITATIVE`, `POSITIVE_ONLY` and `NO_READBACK`
  it follows largely from the class definitions; the non-trivial content is
  Propositions 1 and 2.
- Maximality is stated for *reachable* observations only: those produced by an
  execution that satisfies the class's assumptions.
- `NOT_APPLIED` under positive-only, `APPLIED` under negative-only, a missing
  baseline, a foreign aggregate key and `a1 < a0` are unreachable. `CONFLICT` is
  unspecified: the connector contract permits it without saying which executions
  may return it. All of them escalate, as a design property.
- The proof gives both executions for each way an unresolved record can arise.
- The classes are ordered by the verdicts each can soundly reach.

### 23.2 The gate

`scripts/check_capability_tightness.py` now enumerates reachable observations
only and checks the others for escalation (`ESCALATION_CASES`). For
`NO_READBACK`, `classify_readback` raises, so the script runs the production
`IntentRecoveryService.recover_intent` with in-memory stand-ins and requires
escalation without a query. The enumeration is hand-written from the
proposition's own assumptions: the gate tests the implementation against the
stated model and is no independent evidence for the proposition.

### 23.3 Keeping the overclaims out

`scripts/check_icml_consistency.py` has a sixth group, `the characterization
claims no more than is proved`. `REMOVED_OVERCLAIMS` lists wordings that may not
return; `CHARACTERIZATION_MUST_SAY` lists the qualifications the block must
carry. `tests/test_check_icml_consistency.py` puts each defect back (the `p90-*`
entries) and requires the matching complaint.

## 24 Phase 91 (benefit law): Propositions 1 and 2 restored, exp(-rho W)

### 24.1 Propositions 1 and 2 in Section 4.3

Phase 89 replaced their statements in the body but left the citations. Section
4.3 states both again, word for word as the appendix proves them. The gate group
`Propositions 1 and 2 are stated in the body as they are proved` in
`scripts/check_icml_consistency.py` compares the two texts, requires the proof
sketch of Proposition 2 to point at Step 1 of the proof of Proposition 3, and
rejects a Step 1 that argues from a proposition (that would be circular).

### 24.2 The benefit law is exploratory and post hoc

`app:benefit-law` derives the share of removable ambiguity the negative-only
class keeps under Poisson foreign writers, exp(-rho W), and compares it with the
frozen N1 runs. Chain of custody:

1. `scripts/analyse_n1_benefit_law.py` reads the frozen run directories and
   writes `reports/raw/phase91-n1-benefit-law.json` (one row per execution with
   both reads, plus results). It refuses to write inside the results root.
2. `scripts/paper_tables.py` turns the JSON into the `\NegOnlyLaw*` macros in
   `numbers-n1.tex`. The table's rows are one macro, `\NegOnlyLawRows`. It stops
   if the pooled interval excludes zero or if the set of crash points that
   disagree changes, because the prose names them.
3. `scripts/check_n1_benefit_law.py` (run by `scripts/build_icml_paper.sh`)
   recomputes the results from the rows, the rows from the runs where those are
   present, and the macros from the JSON. It also requires "exploratory" and
   "post hoc" in every paragraph that quotes a macro.

Do not write that nothing of this kind was pre-registered: the phase-58
pre-registration has the pooled point prediction, marked "reported, not
deciding". The comparison by crash point, its intervals and the diagnosis are
what is post hoc. `app:benefit-law` says both.

## 25 Phase 92 (figure and table): the protocol figure, the comparison table

### 25.1 Figure 2, the path of one call

`scripts/gen_icml_protocol_figure.py` draws `icml-fig-protocol.pdf` and writes
`icml-fig-protocol.data.json`. It types only labels and layout. The steps, their
order, the place of each crash point and the state it leaves are read from
`WriteAheadRunner.execute` and from the rows of `tab:crashpoints`, and it refuses
to draw when they disagree. `scripts/check_icml_protocol_figure.py` repeats the
derivation in every build and also requires each word of the JSON in the PDF.

What was Figure 2 (`fig:n1-outcomes`) is now Figure 6, in the appendix
(`app:eval-n1-figure`). Figures 3 to 5 keep their numbers.

### 25.2 Table 2, the comparison (`tab:comparison`)

It replaces the sentence that said only AEP answers *no* and *yes* to two of
three questions. In `sections/07-related.tex` each row carries comments:

- `% source <column>: "..."` quotes the sentence of `app:related` that supports
  the printed cell;
- `% unverified <column>` goes with a cell that prints `\nocell` (a dash).

To fill a dash: read the cited work, add the finding to `app:related`, then
replace the `unverified` comment with a `source` comment and the dash with the
cell. The gate group `every cell of the comparison table has its source` in
`scripts/check_icml_consistency.py` rejects any other order.

### 25.3 Pointers and layout

- `POINTER_BUDGET` in the same script caps references from the main text to
  appendix labels at 48 (77 before this phase).
- `scripts/check_icml_figure_layout.py` now covers Figure 2 and rejects any word
  past the right edge of the text block on the pages of Figure 2 and Table 2.

### 25.4 The Overleaf bundle and files not committed yet

`scripts/build_overleaf_bundle.sh` still refuses untracked inputs. For a file that
is new in the working tree, name it:
`--allow-untracked paper-icml/figures/icml-fig-protocol.pdf`. After the commit the
flag is an error, because it excuses nothing.

## 26 Phase 93 (framing): scripted callers, and a full comparison table

### 26.1 What the text may say about agents

The abstract and the introduction open on tool calls made by learned agents. The
evaluation has none: its callers are scripted. Two gate groups in
`scripts/check_icml_consistency.py` hold the text to that.

- `the main text does not imply that agents were evaluated`: the abstract and the
  introduction must each say "scripted callers, not learned agents" and "measures
  no agent behavior". Any clause that names agents beside a word of measurement
  fails, unless it is about cited work and does not also speak of us. A denial
  excuses only its own words.
- `no internal experiment name in the main text`: `N1` and the like. The appendix
  defines N1 where it describes the experiment.

Both read the text as the default build prints it, with `\ifagentstudy` false. If
Version B is switched on, revisit both. "LLM" cannot be printed outside a cited
title (`scripts/check_no_ai_language.py`), so the text says "learned agents".

### 26.2 The comparison table

All ten cells that printed a dash are filled from the cited papers themselves. Each printed
cell still quotes a sentence of `app:related`. The caption has to explain a dash
only while one is printed, and a row with two or more dashes now fails: it belongs
in the appendix.

### 26.3 Main-text floats

`scripts/check_icml_figure_layout.py` now fails when Figure 1, Figure 2, Table 1
or Table 2 is on a page after page 8. The page gate looks only at the heading that
ends the body, so a table deferred to page 9 passed it.

## 27 Phase 94 (review fixes): scopes that must stay complete

### 27.1 The false-success count

`scripts/count_false_success.py --json reports/raw/phase94-false-success.json`
counts executions recorded as applied for which the ledger holds no effect, from
frozen data. `--check` recounts and compares. It needs the raw negative-only runs,
which are not tracked. `scripts/paper_tables.py` recounts the matrix part from
`per-execution.csv` and writes the `\FalseSuccess*` macros to `numbers-n1.tex`. The
anonymous supplement ships the JSON, because regenerating that file reads it.

### 27.2 New rules in `scripts/check_icml_consistency.py`

- The detection claim names four conditions in the abstract, contribution C1,
  `sec:eval-detection` and `app:eval-scope`: a readable record, truthful and fresh
  evidence, bounded settlement, a single store timeline. Each is required while a
  TLC configuration or `\NegOnlyDisagreeUnsound` shows that detection fails without
  it. The older one-condition scopes fail anywhere.
- The introduction gives four things a caller can do and defines false success. The
  Proposition 2 sketch calls a wrong confirmation a false success, and the appendix
  says that no invariant covers one.
- H1's bound per execution appears only beside the bound per run.
- Section 6.1 says which systems query the endpoint, and P2 says that re-dispatch is
  blocked within one execution only.

### 27.3 Layout

Table 2 is declared at the start of Section 7. Declared after the first paragraph
it floats to page 9, and the page gate then reports a main text that is too short.
`scripts/check_icml_figure_layout.py` catches that.

`scripts/check_n1_benefit_law.py` now also reads the formula `e^{-\rho W}` in the
main text as a quotation of the exploratory law, because its numbers are in the
appendix only.

## 28 Phase 100 (record loss): the registered result in the main text

### 28.1 Where the numbers come from

`reports/record-loss-v2-analysis-2026-12-23.json` (second collection) and
`reports/record-loss-analysis-2026-12-23.json` (the stopped first one, disclosed and
never pooled). `record_loss_macros` in `scripts/paper_tables.py` writes the
`\RecordLoss*` macros to `numbers-n1.tex`, the rows of Table 2 included. It refuses to
write if the analysis stops supporting a sentence of the text.
`scripts/recount_record_loss.py` recounts both collections from the raw files and
imports nothing from this repository. The anonymous supplement ships the two JSON files.

### 28.2 What the text must keep

`check_record_loss` in `scripts/check_icml_consistency.py` holds the abstract, C1 and
`sec:eval-recordloss` to the registered text: AEP-full completed none of the calls, the
barrier did not save the record, one machine and one Redis version with a fault placed
where it does the most harm, and the disclosure of the first collection. It also rejects
the old statements that the case is untested.

### 28.3 Table numbers

The record-loss table is Table 2. The comparison table is now Table 3, so Sections 25 to
27 mean Table 3 where they say Table 2. `scripts/check_icml_figure_layout.py` checks both.

## 29 Phase 106 (status check and agent study)

### 29.1 Where the numbers come from

| Study | Analysis | Recount |
|---|---|---|
| Status check, fourth collection | `reports/record-loss-v4-analysis-2026-12-28.json` | `scripts/recount_record_loss.py` |
| Third collection, stopped, disclosed and never pooled | `reports/record-loss-v3-analysis-2026-12-24.json` | the same |
| Agent study | `reports/effect-block-analysis-2026-12-24.json` | `scripts/recount_effect_block.py`, stored in `reports/effect-block-recount-2026-12-28.json` |

`status_check_macros` and `agent_study_macros` in `scripts/paper_tables.py` write the
macros and the table rows to `numbers-n1.tex`. Both refuse to write if an analysis stops
supporting a sentence of the text. The anonymous supplement ships the four JSON files.

### 29.2 What the text must keep

- `check_status_check` holds `sec:eval-recordloss` to the registered text of
  `reports/phase-report-105-status-check-v2-prediction-2026-12-28.md`, with the
  disclosure of the stopped third collection.
- `check_agent_study` wants the registered sentence on the agent study once in the main
  text, in a paragraph of at most three sentences, and nothing about the study in the
  abstract or the introduction. In the appendix it wants the required statements and
  every table marked as supporting no claim.
- `check_callers` excuses only the paragraph that holds the registered sentence.

### 29.3 Layout

Table 3 is now declared before the heading of Section 7. Declared after it, the table
floats to page 9 and the page gate alone reports a main text that is too short.

## 30 Phase 108 (closer baselines and `appendfsync always`)

### 30.1 Where the numbers come from

| Cell | Analysis | Recount |
|---|---|---|
| Record loss with `appendfsync always` | `reports/record-loss-v5-analysis-2026-12-28.json` | `scripts/recount_record_loss.py` |
| B4c, B4r and AEP-full | `reports/reviewer-baselines-analysis-2026-12-28.json` | `scripts/recount_reviewer_baselines.py`, stored in `reports/reviewer-baselines-recount-2026-12-28.json` |
| Completion for every system | `reports/completion-by-system-2026-12-28.json` | `scripts/completion_by_system.py` |

`always_loss_macros` and `reviewer_baseline_macros` in `scripts/paper_tables.py` write the
macros and table rows to `numbers-n1.tex`. Both refuse to write if a reading changes. The
rows that only the ICML paper has stand under `\ifdefined` in the shared tables, because
the IEEE paper does not input `numbers-n1.tex`.

### 30.2 What the text must keep

- `check_reviewer_baselines` holds the registered text of Section 9 of
  `reports/phase-report-107-reviewer-baselines-prediction-2026-12-28.md`, with the cost
  sentence and the disclosure of the re-run rule. It also rejects the statements that the
  two cells made untrue.
- The registered text of the status check moved to `app:eval-statuscheck`, and the
  disclosure of the first record-loss collection to `app:eval-recordloss`.

### 30.3 Table numbers and layout

The record-loss table moved to the appendix. The comparison of works is Table 2 again, so
Sections 28.3 and 29.3 mean Table 2 where they say Table 3. The main text ends at the foot
of page 8, with no space left: an added line fails the page gate.

## 31 Phase 109 (polish)

- The abstract is at most 250 words, counted by `scripts/make_openreview_metadata.py`. No
  gate enforces the count; `scripts/check_icml_consistency.py` holds its limits.
- Short appendix subsections were merged. Every label was kept and now points at the merged
  subsection, so `\cref` still works. Do not put two merged labels in one `\cref`: it prints
  the same number twice.
- The registered sentence on B4r has the template "lost one in [k]". With k = 0 it was
  unreadable, so the paper and the gate say "lost an effect in 0 of them".
- `tests/test_count_false_success.py` recounts against
  `reports/raw/phase109-false-success-2026-12-29.json`. The generator still reads
  `reports/raw/phase94-false-success.json`. The two differ only in the list of sessions, and
  a test checks that they give the same macros. After a new session, write a new dated file.

## 32 Phase 110 (external review and AI disclosure)

- **AI Disclosure Statement.** ICML 2027 requires it. It is an unnumbered section in
  `main.tex` after the Impact Statement and is not counted.
  `check_no_ai_language.py --disclosure-section` requires that section and exempts only the text
  between its heading and `References`. Only `build_icml_paper.sh` passes the flag.
- **Type 1 fonts.** `aep_figure_style.savefig_pdf` sets figure text with LaTeX (`mathptmx`).
  `main.tex` sets `\pdfinclusioncopyfonts=1`, because pdfTeX otherwise merges the figures' Times
  with the text's and changes the text boxes that the layout gate measures. `FIG2_INK` in
  `check_icml_figure_layout.py` was measured again for the new font.
- **URLs** may break at a hyphen.
- **New input.** `reports/n1-exposure-count-2026-12-29.json`, written by
  `scripts/count_n1_exposure.py` from the raw N1 runs. `paper_tables.py --n1-exposure` reads it.

## 33 Phase 114 (corrections)

- **New input.** `reports/combined-baseline-analysis-2026-12-30.json`
  (`paper_tables.py --combined-baseline`), recounted from the raw ledgers by
  `scripts/recount_combined_baseline.py`. The raw runs are not tracked.
- **Read directly by the generator:** the `per-execution.csv` of the repeat of the matrix, of
  every plain-kill session (`KILL_SESSIONS`) and of the read-back keying session. A new complete
  session of that cell must be added to `KILL_SESSIONS`.
- **`check_icml_consistency.py`** holds the registered text of phase 112 and refuses the claims
  that phase 114 withdrew. Table 1 takes B4cr's row from `\CombOutcomeRow`, which only the ICML tree defines.
- `tests/test_count_false_success.py` now recounts against
  `reports/raw/phase114-false-success-2026-12-31.json`, which adds the B4cr session. It has no false
  success, and no macro changes.
- The main text ends 0.04 pages before the limit in both builds.
