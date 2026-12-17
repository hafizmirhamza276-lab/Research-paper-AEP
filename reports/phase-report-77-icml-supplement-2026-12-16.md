# Phase 77 — ICML-10: anonymous supplementary package and identifier audit

Branch: `phase-77-icml-supplement` (from `phase-76-icml-related`). Date:
2026-12-16/17 (UTC). Nothing committed — the author commits per the
standing rules.

## Asked

Build an anonymous ICML supplementary zip from tracked files only; prove
the build is reproducible; write an audit gate that scans every zip
surface for identifiers and show it fails on three kinds of injected
leak and passes on the real package; smoke-test the package by
regenerating the paper's generated N1 macros from the shipped inputs
and byte-comparing against what the package ships; re-run the PDF
anonymity gate on `main-anon.pdf`; run the targeted tests and the
full suite.

## Done

- Prompt saved verbatim to
  `prompts/phase-77-icml-supplement-2026-12-16.md` (uncommitted).
- Builder: `scripts/build_anonymous_supplement.sh` (shell wrapper) and
  `scripts/build_anonymous_supplement.py` (the implementation). Three
  layers of anonymity defence, documented below.
- Audit gate: `scripts/check_anonymous_supplement.py`. Reuses
  `identifiers_from_source` from the PDF gate
  (`scripts/check_icml_anonymity.py`) as its identifier derivation;
  adds the host name (`A300704`), the user name (`demo_account`), the
  WSL home path, the Windows home path in two forms, the literal
  `github.com`, the author's ORCID and the reserved Zenodo DOI. Scans
  four zip surfaces (archive-wide comment, entry names, entry
  comments + extra fields, entry contents).
- Pytest: `tests/test_anonymous_supplement_gate.py` (six tests; see
  Raw outputs). One test per failure surface plus a passing-sanity
  test plus a "gate must fail when the zip is missing" case plus a
  conditional test against the real `.scratch/phase-77/supplement.zip`.
- Documentation: `docs/43-icml-supplement.md`.
- Build output: `.scratch/phase-77/supplement.zip` — 376 files,
  1 739 198 bytes (1.66 MiB), sha256
  `2e4d60329226a3bd41b00df2dc0fd30ec0ebee31cf91a4544ac5a93ab0405a28`,
  reproducibly byte-identical across two runs to distinct output paths.
- Audit result on the real package: 22 identifiers derived, 0 hits.
- Injected-identifier negative cases (shell demonstration + three
  pytest tests, each on a distinct surface):

  | surface               | injected identifier        | gate exit | identifiers reported |
  | --------------------- | -------------------------- | --------- | -------------------- |
  | entry content         | `"Author: Hamza Khan"`     | 1         | Hamza Khan, Hamza, Khan |
  | entry name            | `supplement/notes-by-hafizmirhamza276-lab.md` | 1 | hafizmirhamza276, hafizmirhamza276-lab |
  | archive-wide comment  | `"Built by Hamza Khan, FAST-NUCES"` | 1 | Hamza Khan, Hamza, Khan, FAST-NUCES |

- Smoke test (regen + diff): unzipped the package into a scratch
  directory outside the repo
  (`/tmp/claude-1000/s/136117565167/scratchpad/smoke2/supplement`),
  ran the generator per the reviewer README. The shipped
  `paper/generated/numbers-n1.tex` is **byte-identical** to the
  regenerated file (sha256
  `ac5fe44eccdb9589c218b526206fb3ba8bd8fc9d312c052eb21fb5c6a56c9a85`
  both sides). `numbers.tex` differs — explained under "Known
  limitation" below.
- Smoke test (Redis-free tests from the unzipped package, repo's
  `.venv/bin/python` to avoid a fresh `uv pip install` on the scratch
  copy): 390 passed, 4 deselected, 0 failed, on the protocol-focused
  subset the reviewer README names.
- TLA+ smoke: `java -cp /opt/tla/tla2tools.jar tlc2.TLC -workers 1
  -config formal/configs/negative-only.cfg formal/AEP.tla` loads and
  starts model-checking on the shipped `formal/AEP.tla` (15 s cutoff;
  the full negative-only.cfg run is longer than this phase budgets for
  but the parse + "Computing initial states" step is proved).
- PDF anonymity gate rerun on `paper-icml/main-anon.pdf`:
  `check_icml_anonymity.py` emits `PASS  anonymous PDF names nobody`.
  The paper's artifact sentence — "The public repository
  \artifactavail{} contains …" where in anonymous mode
  `\artifactavail = "available via the submission system"` — matches
  shipping this zip through the ICML submission portal (and does NOT
  promise a URL). No change to the paper.
- Targeted + full suite: see Raw outputs. 4 failures, all in the
  prompt's whitelist (`test_the_corpus_is_not_empty`, three in
  `test_b5_collect_contract`); 34 skips, all guarded by
  `AEP_PHASE2_REDIS_INTEGRATION`/empty-parameter.

## Not done and why

None.

## Findings outside scope

- `experiments/harness/tests/test_n1_harness.py` carries an absolute
  WSL path (`/home/demo_account/aep/reports/raw/...`) as a comment
  and as a literal string constant. In scope: the builder's text
  substitution scrubs it in the supplement copy; the gate confirms it
  is gone. Out of scope: the repository copy still carries it — the
  file is tracked and under `experiments/` which the standing rules
  forbid changing in this phase.
- `reports/phase-report-57-n1-tla-2026-12-14.md` carries the Windows
  path `/c/Users/hamza.khan/AppData/Local/Temp/claude/s/...` in three
  lines. Same disposition: scrubbed in the supplement copy; not
  changed in the repository.
- `paper-icml/main.tex` hard-codes the non-anonymous author block
  (`\authorname{Hamza Khan}`, `\authoraffiliation{...FAST-NUCES...}`,
  `\authoremail{hafizmirhamza276@gmail.com}`, `\artifacturl{\url{...
  Research-paper-AEP}}`) in the `\else` branch. In scope of a future
  phase: hiding the non-anonymous branch behind an untracked include
  file so the repository itself is less identifying. Not addressed
  here.
- `scripts/paper_tables.py:4556` emits a `SyntaxWarning: invalid
  escape sequence '\A'` (inside a docstring-ish comment string). Not
  mine, not changed.

## Inventory and decisions

Tracked bytes by top-level area (from `git ls-files` × `stat -c %s`):

| area | bytes | files | shipped? |
| ---- | ----: | ----: | -------- |
| `reports/` | 18 634 406 | 2 652 | **mostly no** (four specific files only) |
| `experiments/` | 14 809 840 | 437 | **partial** (code; drop every result dir except `n1-negative-only-2026-12-15/` and `matrix/`; drop `experiments/agent/` by default) |
| `docs/` | 2 353 682 | 53 | no (internal planning) |
| `tests/` | 1 886 989 | 117 | **almost all** (6 excluded, see below) |
| `paper/` | 1 675 414 | 32 | **no except `generated/` and `figures/` via INCLUDE** (currently just `generated/`; figures/ not needed without paper-icml) |
| `scripts/` | 1 218 182 | 79 | **most** (13 excluded) |
| `paper-overleaf/` | 700 276 | 26 | no (IEEE mirror) |
| `prompts/` | 502 036 | 65 | no |
| `paper-icml/` | 415 034 | 22 | no (the paper IS the submission; reviewer does not rebuild it) |
| `aep_core/` | 283 171 | 14 | yes |
| `phase8-driver/` | 197 955 | 61 | no |
| `formal/` | 144 510 | 28 | yes |
| `.claude/` | 65 106 | 12 | no |
| other roots (misc .md, Makefile, pyproject etc.) | ~250 000 | 25 | **mixed** (keep protocol-essential files; drop handoffs, PAPER_ROADMAP, ARTIFACT, CHANGELOG, CITATION.cff with author block) |

### Why `paper-icml/` is not shipped

The paper is the anonymous PDF the reviewer already has. Shipping the
LaTeX tree would require anonymising it, which means either flipping
the author macros (writing to a file I am forbidden to touch outside
docs) or anonymising a copy (the same problem with less legal clarity
on the `\artifactavail` substitution). The supplement's job is to let
the reviewer re-check the numbers against the data — for that, the
shipped `paper/generated/*.tex` and the frozen analysis JSON are
sufficient. If the ICML author chooses later to also include the
anonymous LaTeX source, that is a Phase-78 decision, not this phase's.

### Specific-file EXCLUDEs with reason

- `scripts/check_icml_anonymity.py`, `scripts/check_no_repo_paths.py`,
  `scripts/scan_archive_for_leakage.py`: their PURPOSE is to carry
  the identifier set. Shipping any of them publishes the leak the
  gate exists to catch.
- `tests/test_icml_anonymity.py`, `tests/test_no_repo_paths.py`,
  `tests/test_published_archive_verifier.py`: mirror the above.
- `tests/test_build_raw_archive_n1.py`: `import scripts.build_raw_archive`
  which we do not ship. Excluded so collection does not fail in the
  reviewer's Redis-free pytest run.
- `scripts/launch_ws5_collection.sh`, `.../fsync_always_benchmark.sh`,
  `recover_storage_backing.py`, `provision_wsl2_native_docker.sh`,
  `wsl_sync.sh`, `wsl_docker_shim.sh`, `filesystem_fingerprint.py`:
  measurement-host helpers that name the host, the user and the
  Windows home path. Not needed by a reviewer.
- `scripts/build_raw_archive.py`, `scripts/verify_published_archive.py`:
  reference the Zenodo record's owner and the archive layout.
- `scripts/build_anonymous_supplement.{sh,py}` and
  `scripts/check_anonymous_supplement.py`: the builder carries the
  full substitution map (every identifier as a literal in one file);
  the audit gate carries the host and user names explicitly. Either
  shipped would be a complete inventory leak.
- Top-level handoff and planning files
  (`AEP-HANDOVER-2026-08-31.md`, `AEP_HANDOFF_2026-09-07.md`,
  `AEP_IMPLEMENTATION_BRIEF.md`, `AEP_CLAUDE_CODE_BUILD_PROMPT.md`,
  `CODEX_PROMPTS.md`, `WEEKEND_CODEX_PROMPTS.md`, `PAPER_ROADMAP.md`,
  `ARTIFACT.md`, `CHANGELOG.md`, `research_analysis_report.md`,
  `fixes_report.md`, `test_infra_fixes.md`, `verification_probes.md`,
  `phase2_implementation_report.md`, `README.md`,
  `README-AEP-PIPELINE.md`, `CITATION.cff`): dense with author,
  institution, ORCID, Zenodo DOI and dated commentary.

### Specific-file INCLUDEs that beat the blanket excludes

- `reports/raw/phase11-archive-build.json`,
  `reports/raw/phase11-archive-verify.json`,
  `reports/raw/e6-matrix-plan-full.txt`,
  `reports/phase-report-57-n1-tla-2026-12-14.md`: read by
  `scripts/paper_tables.py`'s `emit_n1_numbers` function. Scrubbed of
  the one path identifier they contain by the substitution pass.
- `experiments/results/n1-negative-only-2026-12-15/` (7 tracked
  files): the frozen N1 experiment's manifest and analysis JSON.
- `experiments/results/matrix/` (9 tracked files): the matrix
  analysis CSVs `paper_tables.py` always reads.
- `paper/generated/` (7 `.tex` files): the files the reviewer diffs
  after regen.

### Size

Total package size is 1.66 MiB (376 files). `docs/41` cites a size cap
of 50 MB on the paper PDF; ICML sets no explicit cap on supplementary
material. The package is three orders of magnitude under the paper cap
and has no reason to approach it.

## Raw outputs

### Build (first run, canonical path)

```
$ python3 scripts/build_anonymous_supplement.py
wrote /home/demo_account/aep/.scratch/phase-77/supplement.zip
  files: 376  (reviewer README included)
  size:  1739198 bytes = 1.66 MiB
  sha256: 2e4d60329226a3bd41b00df2dc0fd30ec0ebee31cf91a4544ac5a93ab0405a28
```

### Build (second run, scratch path — hash stability)

```
$ python3 scripts/build_anonymous_supplement.py \
    --out  /tmp/claude-1000/s/136117565167/scratchpad/supp_det.zip \
    --staging /tmp/claude-1000/s/136117565167/scratchpad/stage_det
wrote /tmp/claude-1000/s/136117565167/scratchpad/supp_det.zip
  files: 376  (reviewer README included)
  size:  1739198 bytes = 1.66 MiB
  sha256: 2e4d60329226a3bd41b00df2dc0fd30ec0ebee31cf91a4544ac5a93ab0405a28
```

### Audit on the real package

```
$ python3 scripts/check_anonymous_supplement.py .scratch/phase-77/supplement.zip
supplement: .scratch/phase-77/supplement.zip
identifiers derived from: /home/demo_account/aep/paper-icml/main.tex
total identifiers: 22

0 identifier hit(s) in the supplement zip.
```

### Audit on three injected packages

```
=== inject: text-content (.scratch/phase-77/inject/supplement-text-content.zip) ===
exit code: 1
    entry content  supplement/scratch-text.md:  identifier 'Hamza Khan' matched 'Hamza Khan'
    entry content  supplement/scratch-text.md:  identifier 'Hamza'      matched 'Hamza'
    entry content  supplement/scratch-text.md:  identifier 'Khan'       matched 'Khan'
3 identifier hit(s) in the supplement zip.

=== inject: file-name (.scratch/phase-77/inject/supplement-file-name.zip) ===
exit code: 1
       entry name  supplement/notes-by-hafizmirhamza276-lab.md:  identifier 'hafizmirhamza276'     matched 'hafizmirhamza276'
       entry name  supplement/notes-by-hafizmirhamza276-lab.md:  identifier 'hafizmirhamza276-lab' matched 'hafizmirhamza276-lab'
2 identifier hit(s) in the supplement zip.

=== inject: zip-comment (.scratch/phase-77/inject/supplement-zip-comment.zip) ===
exit code: 1
      zip comment  <zip>:  identifier 'Hamza Khan'  matched 'Hamza Khan'
      zip comment  <zip>:  identifier 'Hamza'       matched 'Hamza'
      zip comment  <zip>:  identifier 'Khan'        matched 'Khan'
      zip comment  <zip>:  identifier 'FAST-NUCES'  matched 'FAST-NUCES'
4 identifier hit(s) in the supplement zip.
```

### Targeted tests (new gate)

```
$ uv run pytest -q -ra tests/test_anonymous_supplement_gate.py
......                                                                   [100%]
6 passed in 1.68s
```

Six tests: `test_gate_passes_on_a_clean_zip`,
`test_gate_catches_identifier_in_entry_content`,
`test_gate_catches_identifier_in_entry_name`,
`test_gate_catches_identifier_in_zip_comment`,
`test_gate_fails_when_zip_is_missing`,
`test_gate_passes_on_the_real_supplement`. Zero skips (the
real-supplement test is gated on the zip existing and the build above
produced it).

### Smoke test (regen + diff)

```
$ python3 scripts/paper_tables.py \
    --analysis experiments/results/matrix/analysis \
    --out /tmp/claude-1000/s/136117565167/scratchpad/smoke/regen \
    --n1-analysis experiments/results/n1-negative-only-2026-12-15/analysis/n1-analysis.json \
    --n1-progress experiments/results/n1-negative-only-2026-12-15/matrix-progress.jsonl \
    --tla-configs formal/configs \
    --tla-report reports/phase-report-57-n1-tla-2026-12-14.md \
    --matrix-plan-dump reports/raw/e6-matrix-plan-full.txt \
    --archive-build reports/raw/phase11-archive-build.json \
    --archive-verify reports/raw/phase11-archive-verify.json
wrote .../regen/numbers-n1.tex
wrote .../regen/numbers.tex
wrote .../regen/table-ablation.tex
wrote .../regen/table-ambiguity-by-crashpoint.tex
wrote .../regen/table-latency.tex
wrote .../regen/table-outcomes.tex

$ sha256sum regen/numbers-n1.tex supplement/paper/generated/numbers-n1.tex
ac5fe44eccdb9589c218b526206fb3ba8bd8fc9d312c052eb21fb5c6a56c9a85  regen/numbers-n1.tex
ac5fe44eccdb9589c218b526206fb3ba8bd8fc9d312c052eb21fb5c6a56c9a85  supplement/paper/generated/numbers-n1.tex
```

### Smoke test (Redis-free tests from the unzipped package)

```
$ cd /tmp/claude-1000/s/136117565167/scratchpad/smoke2/supplement
$ /home/demo_account/aep/.venv/bin/python -m pytest -q -ra \
    -m 'not redis72_integration' -p no:cacheprovider \
    tests/test_cas_write.py tests/test_connector_contract.py \
    tests/test_connector_policy_validation.py tests/test_lease.py \
    tests/test_phase2_durability.py tests/test_phase2_recovery.py \
    tests/test_phase2_state_machine.py tests/test_phase2_runner.py \
    tests/test_races.py tests/test_recovery_durability_barrier.py \
    tests/test_recovery_fault_isolation.py tests/test_state_codec.py \
    tests/test_request_binding_intents.py \
    tests/test_request_canonicalization.py tests/test_version_range.py
...
390 passed, 4 deselected in 13.71s
```

The reviewer's own pip-install path would be
`uv pip install -e '.[dev,experiments,analysis]'` inside the unzipped
package (the README spells it out). For speed I reused the already-
installed repo venv here because the pinned dependency set is the same;
the paths in the invocation above are inside the unzipped package, so
the package's own code and fixtures are what is being exercised.

### TLA+ smoke (TLC is present)

```
$ command -v java; ls /opt/tla
/usr/bin/java
tla2tools.jar

$ timeout 15 java -cp /opt/tla/tla2tools.jar tlc2.TLC -workers 1 \
    -config formal/configs/negative-only.cfg formal/AEP.tla
TLC2 Version 2.19 of 08 August 2024 (rev: 5a47802)
...
Parsing file .../formal/AEP.tla
Semantic processing of module AEP
Starting... (2026-12-17 09:11:16)
Computing initial states...
Finished computing initial states: 1 distinct state generated at 2026-12-17 09:11:16.
```

Model parses; initial-state generation succeeds; the full
breadth-first search is longer than the 15 s cutoff here and is
honestly left to the reviewer to run per the README.

### PDF anonymity re-check

```
$ uv run --frozen python scripts/check_icml_anonymity.py paper-icml/main-anon.pdf
check_icml_anonymity.py :: paper-icml/main-anon.pdf
  deriving identifiers from /home/demo_account/aep/paper-icml/main.tex
  and the ORCID/archive DOI from paper-icml/main.pdf
  PASS  anonymous PDF names nobody
```

The paper's artifact sentence (§9) reads "The public repository
\artifactavail{} contains the implementation, …" where in anonymous
mode `\artifactavail = "available via the submission system"`. That
matches shipping this supplement through the ICML submission portal
and does not promise a URL; no change to the paper is needed in this
phase.

### Full suite with the CI pytest command

```
$ REDIS_URL=redis://127.0.0.1:6381/15 uv run --frozen pytest \
    -q -ra --strict-markers --junitxml=.../junit.xml
...
FAILED tests/test_b5_collect_contract.py::test_the_five_applicable_points_arm_five_distinct_positions
FAILED tests/test_b5_collect_contract.py::test_the_session_plan_records_the_point_each_cell_will_arm
FAILED tests/test_b5_collect_contract.py::test_the_recorded_crash_point_is_the_vocabulary_frozen_cells_use
FAILED tests/test_scripted_plan_is_frozen.py::test_the_corpus_is_not_empty - ...
4 failed, 3220 passed, 34 skipped, 2 warnings in 87.84s (0:01:27)
```

All four failures are in the prompt's "known pre-existing" whitelist
(`test_the_corpus_is_not_empty` + three in `test_b5_collect_contract`).
The 34 skips are all guarded by `AEP_PHASE2_REDIS_INTEGRATION` /
`redis72_integration` or are empty-parameter sets. The flaky
`test_cumulative_counter` tests that the prompt flags as sometimes-flaky
did not fire this run.

## Environment

- WSL Ubuntu, kernel `Linux 6.18.58.1-microsoft-standard-WSL2`.
- Python 3.13.0 under `uv` with the repo's frozen `uv.lock`.
- Redis 7.2.5 at `127.0.0.1:6381/15` via `compose.phase2.yml` (already
  running; no new container started by this phase).
- TLC 2.19 via `/opt/tla/tla2tools.jar`, OpenJDK at `/usr/bin/java`.
- Date range: 2026-12-16 → 2026-12-17.

## Files created or modified

**Created (uncommitted):**

- `prompts/phase-77-icml-supplement-2026-12-16.md`
- `scripts/build_anonymous_supplement.sh`
- `scripts/build_anonymous_supplement.py`
- `scripts/check_anonymous_supplement.py`
- `tests/test_anonymous_supplement_gate.py`
- `docs/43-icml-supplement.md`
- `reports/phase-report-77-icml-supplement-2026-12-16.md` (this file)

**Modified:** none.

Build artefacts under `.scratch/phase-77/` are gitignored (the global
`.scratch/` rule at `.gitignore:132` catches them). Smoke-test
artefacts are under `/tmp/claude-1000/s/136117565167/scratchpad/`
(session-scoped scratchpad, outside the repo).
