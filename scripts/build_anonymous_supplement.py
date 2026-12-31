#!/usr/bin/env python3
"""Build the ICML anonymous supplementary zip from tracked files only.

Policy
------
The package is for a reviewer who has the anonymous PDF and wants to
inspect the code, the TLA+ model and the frozen N1 numbers, and
regenerate the paper's generated macros. It must contain no identifying
string -- not the author's name, not the institution, not the GitHub
handle or repository slug, not the author's host name or user name, not
absolute paths rooted in the author's home directory.

Three layers enforce that:

1. **Source of truth: `git ls-files`.** The staging tree is the set of
   tracked files only. Nothing untracked in the author's working tree
   can slip in by accident.

2. **Explicit INCLUDE / EXCLUDE sieve.** The include rules name the
   roots the reviewer needs (``aep_core/``, Redis-free ``tests/``, the
   evaluation harness, the formal model, the frozen N1 analysis plus a
   narrow slice of ``reports/`` ``paper_tables.py`` reads). The exclude
   rules name what identifies this project (``paper-icml/``, ``docs/``,
   ``prompts/``, almost all of ``reports/``, the handoff files in the
   repository root, the IEEE paper tree, CI metadata, N5's agent code,
   and the specific gate scripts whose purpose is to CARRY the identifier
   list).

3. **Anonymisation substitutions on the COPY only.** A per-file text
   rewrite scrubs every author token the manual inventory found: the
   author's name and its parts, the institution's long form and its
   acronym and the city/country, the author e-mail, the GitHub handle
   and the repository slug, the Windows and WSL absolute paths of the
   author's checkouts, the host name, the user name, the ORCID and the
   reserved Zenodo DOI. The copy is anonymised; the repository is not.

Determinism
-----------
The zip is written with ``zipfile.ZipFile`` under the
``SOURCE_DATE_EPOCH = 315532800`` ( = 1980-01-01 UTC) convention, each
entry's ``external_attr`` is fixed at 0o644 for files and 0o755 for
executables, entries are emitted in sorted order, there is no zip
comment and every ZipInfo's ``extra`` is empty. Two builds from the same
tree produce byte-identical archives; the caller checks the sha256 and
compares.

Audit
-----
Nothing here IS the audit gate -- that is ``check_anonymous_supplement.py``
and runs over the finished zip. The point of the separation is that a
bug in the anonymiser cannot hide itself from the gate.

Usage
-----
    python scripts/build_anonymous_supplement.py \
        [--out .scratch/phase-77/supplement.zip] \
        [--staging .scratch/phase-77/build] \
        [--with-n5]            # also include experiments/agent (Version B)
        [--identity NAME]      # extra substitution key=value (repeatable)
"""

from __future__ import annotations

import argparse
import hashlib
import os
import re
import shutil
import subprocess
import sys
import zipfile
from dataclasses import dataclass
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent

# -- 1. INCLUDE / EXCLUDE sieve ------------------------------------------------

# Allowed path prefixes. A tracked file is a candidate only if it starts with
# one of these. The leading segment is the top-level area; later segments add
# precision inside an area that is otherwise too broad.
INCLUDE_PREFIXES: tuple[str, ...] = (
    "aep_core/",
    "experiments/",
    # These two beat the blanket ``experiments/results/`` exclude below:
    "experiments/results/n1-negative-only-2026-12-15/",
    "experiments/results/matrix/",
    "formal/",
    "tests/",
    "paper/generated/",           # the .tex macro files the reviewer diffs
    "scripts/",
    # individual tracked files added one-by-one below:
    "LICENSE",
    "pyproject.toml",
    "uv.lock",
    ".python-version",
    "Makefile",
    # reports/ -- the specific files `emit_n1_numbers` reads:
    "reports/raw/phase91-n1-benefit-law.json",
    "reports/raw/phase94-false-success.json",
    "reports/record-loss-v2-analysis-2026-12-23.json",
    "reports/record-loss-analysis-2026-12-23.json",
    # Phase 106: the status-check and agent-study macros.
    "reports/record-loss-v4-analysis-2026-12-28.json",
    "reports/record-loss-v3-analysis-2026-12-24.json",
    "reports/effect-block-analysis-2026-12-24.json",
    "reports/effect-block-recount-2026-12-28.json",
    # Phase 108: the appendfsync-always, closer-baseline and completion macros.
    "reports/record-loss-v5-analysis-2026-12-28.json",
    "reports/reviewer-baselines-analysis-2026-12-28.json",
    "reports/completion-by-system-2026-12-28.json",
    # Phase 110: which N1 executions could have shown an unsound refutation.
    "reports/n1-exposure-count-2026-12-29.json",
    # Phase 114: B4cr, the repeat of the matrix, every plain-kill session and the
    # read-back keying session. paper_tables.py reads these files and no others there.
    "reports/combined-baseline-analysis-2026-12-30.json",
    "experiments/results/stage3-replication-2026-08-13/operator-declaration-e5-correction.json",
    "experiments/results/ws5-2026-09-10/t2-keying/analysis/per-execution.csv",
    "experiments/results/stage3-replication-2026-08-13/analysis/per-execution.csv",
    "experiments/results/b2-2026-08-21/analysis/per-execution.csv",
    "experiments/results/b2-s1-2026-08-21/analysis/per-execution.csv",
    "experiments/results/b2-s2-2026-08-21/analysis/per-execution.csv",
    "experiments/results/b2-s3-2026-08-21/analysis/per-execution.csv",
    "experiments/results/b2-paired-s1-2026-08-28/analysis/per-execution.csv",
    "experiments/results/b2-paired-v2-s1-2026-08-28/analysis/per-execution.csv",
    "experiments/results/b2-paired-v2-s2-2026-08-28/analysis/per-execution.csv",
    "experiments/results/b2-paired-v2-s3-2026-08-28/analysis/per-execution.csv",
    "experiments/results/b2-paired-v2-s4-2026-08-28/analysis/per-execution.csv",
    "experiments/results/ws5-2026-09-10/t1-p0-everysec/analysis/latency-and-throughput.csv",
    "experiments/results/fsync-always-2026-09-14/analysis/latency-and-throughput.csv",
    "reports/raw/phase11-archive-build.json",
    "reports/raw/phase11-archive-verify.json",
    "reports/raw/e6-matrix-plan-full.txt",
    "reports/phase-report-57-n1-tla-2026-12-14.md",
)

# Hard exclusions. Any tracked file matched by one of these is dropped, even
# if it also matches an include prefix. Order does not matter because the
# exclusion is "does any pattern match".
#
# Rules of thumb for what lands here:
#   * identifying content (handoff files, ``CITATION.cff`` with the author
#     block, ``README.md`` with the ORCID, ``CHANGELOG.md`` dated entries,
#     ``ARTIFACT.md`` with the archive owner and DOI);
#   * identifier-carrying gate scripts (their purpose is to CONTAIN the
#     identifier set, so shipping them exposes it);
#   * documentation of the measurement host (Windows and WSL helper scripts
#     that name the host, the user, and the Windows home path);
#   * identifying result bundles (``phase10`` COLLECTION-PROVENANCE.json
#     carries the author's FAST-NUCES affiliation);
#   * the full IEEE paper tree and the Overleaf mirror (we ship only
#     ``paper/generated/*.tex`` -- the macros a reviewer diffs);
#   * anything the reviewer does not need: CI metadata, agent code (N5), the
#     separate phase-8 driver.
EXCLUDE_EXACT: tuple[str, ...] = (
    # Identifier-carrying scripts. They are precisely the LIST of
    # identifiers; shipping them would publish the leak the gate exists
    # to catch.
    "scripts/check_icml_anonymity.py",
    "scripts/check_no_repo_paths.py",
    "scripts/scan_archive_for_leakage.py",
    # Tests mirroring those scripts.
    "tests/test_icml_anonymity.py",
    "tests/test_no_repo_paths.py",
    "tests/test_published_archive_verifier.py",
    # Imports ``scripts.build_raw_archive`` which we don't ship.
    "tests/test_build_raw_archive_n1.py",
    # WSL/Windows measurement-host helpers: they name the host, the user
    # and the Windows home path, and are not useful to a reviewer.
    "scripts/launch_ws5_collection.sh",
    "scripts/fsync_always_benchmark.sh",
    "scripts/recover_storage_backing.py",
    "scripts/provision_wsl2_native_docker.sh",
    "scripts/wsl_sync.sh",
    "scripts/wsl_docker_shim.sh",
    "scripts/filesystem_fingerprint.py",
    "scripts/build_raw_archive.py",
    "scripts/verify_published_archive.py",
    # The build_anonymous_supplement.* pair itself: the package is an output,
    # not an input; the reviewer does not need to re-run the builder, and the
    # builder carries the substitution map (every identifier string in one
    # file).
    "scripts/build_anonymous_supplement.sh",
    "scripts/build_anonymous_supplement.py",
    "scripts/check_anonymous_supplement.py",
    # Phase 82. The Overleaf-bundle builder carries a named exemption for a
    # cited work whose author shares the author's surname, so the supplement
    # audit flags it (measured: 6 'Khan' hits in build_overleaf_bundle.py).
    # The .sh wrapper and the test only make sense with the .py, and the
    # bundle is paper source, which the supplement does not ship.
    "scripts/build_overleaf_bundle.py",
    "scripts/build_overleaf_bundle.sh",
    "tests/test_overleaf_bundle.py",
    # Phase 111, the engine pilot: exploratory, not registered, not in the
    # paper. Its package is in EXCLUDE_PREFIXES; its data, reports and prompt
    # fall under the blanket ``reports/`` and ``prompts/`` rules there. The
    # sieve test names all of them, so it stays out too.
    "scripts/engine_pilot_device.py",
    "tests/test_engine_pilot.py",
    "tests/test_anonymous_supplement_sieve.py",
    # Top-level identifier-dense files.
    "CITATION.cff",
    "README.md",
    "README-AEP-PIPELINE.md",
    "ARTIFACT.md",
    "CHANGELOG.md",
    "PAPER_ROADMAP.md",
    "AEP-HANDOVER-2026-08-31.md",
    "AEP_HANDOFF_2026-09-07.md",
    "AEP_IMPLEMENTATION_BRIEF.md",
    "AEP_CLAUDE_CODE_BUILD_PROMPT.md",
    "CODEX_PROMPTS.md",
    "WEEKEND_CODEX_PROMPTS.md",
    "research_analysis_report.md",
    "fixes_report.md",
    "test_infra_fixes.md",
    "verification_probes.md",
    "phase2_implementation_report.md",
)

EXCLUDE_PREFIXES: tuple[str, ...] = (
    # Not useful to a reviewer; always identifying.
    ".git/",
    ".github/",
    ".claude/",
    "docs/",
    "prompts/",
    "paper/",             # we add back paper/generated/ via INCLUDE above
    "paper-icml/",
    "paper-overleaf/",
    "phase8-driver/",
    "redis/",             # not required for the Redis-free reviewer path
    # Reports: the general rule is drop; specific files are added back by
    # INCLUDE_PREFIXES above.
    "reports/",
    # Every results subtree is dropped by default; the two specific result
    # dirs the reviewer needs (n1-negative-only-2026-12-15, matrix) are
    # added back by INCLUDE_PREFIXES, which beats this blanket exclude by
    # the longest-match rule.
    "experiments/results/",
    # Phase 111, the engine pilot. See EXCLUDE_EXACT.
    "experiments/engine_pilot/",
)

EXCLUDE_SUFFIXES: tuple[str, ...] = (
    "/.gitkeep",
)

# N5 agent code: excluded by default. Enable with --with-n5 for Version B.
N5_PREFIX = "experiments/agent/"


# -- 2. Anonymisation substitutions --------------------------------------------

# Ordered longest-to-shortest, so a sub-string substitution cannot undo a
# previous one (e.g. we replace ``Hamza Khan`` before we replace ``Khan``).
#
# EVERY string here is a thing a reader would recognise as identifying this
# project; nothing here is a generic word. The rewrite is case-sensitive --
# that is enough for every real occurrence found by the inventory pass, and
# case-insensitive rewriting in Python source changes the meaning of code
# (variable names collide).
SUBSTITUTIONS: tuple[tuple[str, str], ...] = (
    # GitHub handle + repository slug, longest first.
    ("github.com/hafizmirhamza276-lab/Research-paper-AEP",
     "github.com/anon-org/anon-repo"),
    ("hafizmirhamza276-lab/Research-paper-AEP", "anon-org/anon-repo"),
    ("hafizmirhamza276-lab", "anon-org"),
    ("Research-paper-AEP", "anon-repo"),
    # E-mail: full address first, then the local part.
    ("hafizmirhamza276@gmail.com", "anon@example.invalid"),
    ("hamza276@users.noreply.github.com", "anon@users.noreply.github.invalid"),
    ("hafizmirhamza276", "anon"),
    # Author's name. Full before parts; comma'd byline before parts.
    ("Hamza Khan", "Anonymous Author"),
    ("Khan, Hamza", "Author, Anonymous"),
    ("Khan, H.", "Author, A."),
    ("H. Khan", "A. Author"),
    ("Hamza", "Anonymous"),
    ("hamzakhan", "anon"),
    ("hamza.khan", "anon"),
    # ``Khan`` alone -- last. See the gate's TOKEN_EXEMPTIONS: the cited
    # Sajjad Khan is referenced as ``Khan, S.`` and ``Khan, 2026`` in the
    # published PDF only, and we do NOT ship any .bib or paper source, so
    # no legitimate ``Khan`` survives in the supplement.
    ("Khan", "Author"),
    # Institution.
    ("National University of Computer and Emerging Sciences",
     "Anonymous Institution"),
    ("FAST-NUCES", "ANON-INST"),
    ("FAST National University", "Anonymous Institution"),
    ("NUCES", "ANON"),
    ("Islamabad", "Anonymous City"),
    ("Pakistan", "Anonymous Country"),
    # Absolute paths (Windows and WSL forms).
    ("/home/demo_account/aep", "/anon/path/to/repo"),
    ("/home/demo_account", "/anon/home"),
    ("/c/Users/hamza.khan", "/anon/home"),
    (r"C:\Users\hamza.khan", r"\anon\home"),
    # Host and user. Must come AFTER the absolute-path rules, so
    # ``/home/demo_account/aep`` is rewritten as a path rather than three
    # pieces.
    ("A300704", "anon-host"),
    ("demo_account", "anon-user"),
    # ORCID and Zenodo DOI.
    ("0009-0005-9380-2188", "0000-0000-0000-0000"),
    ("10.5281/zenodo.22766567", "10.5281/zenodo.anon"),
)

# File extensions treated as text (anonymised in place). Everything else is
# shipped as raw bytes with no rewrite; the audit still scans both.
TEXT_EXTENSIONS: frozenset[str] = frozenset((
    ".py", ".sh", ".md", ".txt", ".json", ".jsonl", ".csv", ".tsv",
    ".yaml", ".yml", ".toml", ".cfg", ".ini", ".cff", ".tex", ".bib",
    ".bst", ".cls", ".sty", ".lock", ".conf", ".make", ".mk",
    "",  # files with no extension (e.g. LICENSE, Makefile)
))


# -- 3. Build pipeline ---------------------------------------------------------


@dataclass(frozen=True)
class StagedFile:
    """One file in the staging tree, as seen after INCLUDE/EXCLUDE."""

    repo_path: str   # e.g. "aep_core/protocol.py"
    staging_path: Path   # absolute path in the staging tree
    executable: bool


def tracked_files(include_working_tree: bool = False) -> list[str]:
    """Every file ``git ls-files`` reports, sorted.

    Parameters
    ----------
    include_working_tree:
        When ``True`` the listing also includes untracked but
        non-gitignored files (via ``git ls-files -o --exclude-standard``
        merged with the normal ``-c`` output). The flag is for scratch
        builds done between committing phases: an uncommitted new script
        or data file lands in the supplement so the phase can be
        verified end-to-end before the author commits. For the normal
        reviewer-facing supplement at submission time, HEAD is clean and
        the two listings are identical; the flag is a scratch convenience
        only, and the readiness check 08a forbids it from being used on
        a dirty tree at submission time.
    """
    # Tracked (cached) files.
    cached = subprocess.run(
        ["git", "-C", str(REPO), "ls-files", "--cached", "-z"],
        capture_output=True, check=True,
    )
    names = {n for n in cached.stdout.split(b"\x00") if n}
    if include_working_tree:
        others = subprocess.run(
            ["git", "-C", str(REPO), "ls-files", "--others", "--exclude-standard", "-z"],
            capture_output=True, check=True,
        )
        names |= {n for n in others.stdout.split(b"\x00") if n}
    return sorted(n.decode("utf-8") for n in names)


def _best_include(path: str) -> str:
    """Longest INCLUDE prefix matching ``path``.

    Directory prefixes end in ``/`` and match by ``startswith``; single-file
    entries don't and must match exactly. The longest match wins so a
    more specific rule (``paper/generated/``) can beat a less specific one
    (``paper/``) when both are in the include list.
    """
    best = ""
    for p in INCLUDE_PREFIXES:
        if p.endswith("/"):
            if path.startswith(p) and len(p) > len(best):
                best = p
        elif path == p and len(p) > len(best):
            best = p
    return best


def _best_exclude(path: str) -> str:
    """Longest EXCLUDE prefix matching ``path``.

    EXCLUDE entries are all prefix patterns matched by ``startswith`` --
    including the ones that don't end in ``/`` (e.g.
    ``experiments/results/stage3-replication-``), which is how one word
    of a sibling name blocks every file under it without listing them.
    """
    best = ""
    for p in EXCLUDE_PREFIXES:
        if path.startswith(p) and len(p) > len(best):
            best = p
    return best


def is_included(path: str, with_n5: bool) -> bool:
    """INCLUDE / EXCLUDE sieve.

    Hard disqualifications run first:

    * a blanket suffix (e.g. ``/.gitkeep``),
    * the exact-file EXCLUDE list,
    * N5's agent prefix unless ``--with-n5``.

    Then the longest matching prefix wins between INCLUDE_PREFIXES and
    EXCLUDE_PREFIXES, so a specific include (``paper/generated/``) overrides
    a general exclude (``paper/``). On a tie, exclude wins (safer default).
    """
    if any(path.endswith(suf) for suf in EXCLUDE_SUFFIXES):
        return False
    if path in EXCLUDE_EXACT:
        return False
    if path.startswith(N5_PREFIX) and not with_n5:
        return False

    include = _best_include(path)
    exclude = _best_exclude(path)
    if not include:
        return False
    return len(include) > len(exclude)


def apply_substitutions(text: str,
                        subs: tuple[tuple[str, str], ...] = SUBSTITUTIONS,
                        ) -> str:
    """Author-identifier substitutions, longest first.

    Not regex: every string is a literal needle and a literal replacement.
    That keeps the mapping readable and auditable.
    """
    for needle, replacement in subs:
        text = text.replace(needle, replacement)
    return text


def stage(with_n5: bool,
          staging: Path,
          extra_subs: tuple[tuple[str, str], ...] = (),
          include_working_tree: bool = False,
          ) -> list[StagedFile]:
    """Copy tracked files that pass the sieve into ``staging``, anonymising
    text files on the way through."""
    if staging.exists():
        shutil.rmtree(staging)
    staging.mkdir(parents=True)

    subs = SUBSTITUTIONS + extra_subs
    out: list[StagedFile] = []
    for repo_path in tracked_files(include_working_tree=include_working_tree):
        if not is_included(repo_path, with_n5):
            continue
        src = REPO / repo_path
        dst = staging / repo_path
        dst.parent.mkdir(parents=True, exist_ok=True)

        ext = src.suffix.lower()
        is_text = ext in TEXT_EXTENSIONS and src.is_file()
        try:
            if is_text:
                text = src.read_text(encoding="utf-8")
                dst.write_text(apply_substitutions(text, subs),
                               encoding="utf-8", newline="")
            else:
                shutil.copyfile(src, dst)
        except UnicodeDecodeError:
            # Not actually text; copy raw.
            shutil.copyfile(src, dst)

        # Carry the executable bit (needed for shell scripts).
        src_mode = os.stat(src).st_mode
        executable = bool(src_mode & 0o111)
        out.append(StagedFile(repo_path, dst, executable))
    return out


# -- 4. Reviewer README --------------------------------------------------------

README_TEMPLATE = """\
# Anonymous Supplementary Material

This zip accompanies the submitted anonymous PDF. It contains the
protocol implementation, the fault-injection harness, the formal (TLA+)
model, the frozen numbers of the N1 experiment, and the scripts that
regenerate the paper's data macros from those numbers. It does **not**
contain the raw run directories -- those are bulk data (gigabytes) and
are not needed to verify the generated macros against their sources.

## What is here

| area                           | purpose                                              |
| ------------------------------ | ---------------------------------------------------- |
| `aep_core/`                    | Protocol implementation (Python 3.13).               |
| `experiments/`                 | Mock-API harness, baselines, analysis code.          |
| `experiments/results/n1-*/`    | **Frozen N1** manifest and analysis JSON.            |
| `experiments/results/matrix/`  | Frozen matrix analysis CSVs (feed `numbers.tex`).    |
| `formal/`                      | TLA+ model (`AEP.tla`) and `configs/*.cfg`.          |
| `tests/`                       | Pytest suite. Many tests pass without Redis.         |
| `paper/generated/`             | The shipped `.tex` macros to diff after regen.       |
| `scripts/`                     | Generators, checkers, and this README's commands.    |
| `reports/`                     | Only the files `paper_tables.py` reads.              |
| `pyproject.toml`, `uv.lock`    | Pinned Python dependencies.                          |

## What is deliberately NOT here

* The IEEE / ICML LaTeX trees (`paper/`, `paper-icml/`,
  `paper-overleaf/`). The anonymous PDF is the paper.
* Internal planning (`docs/`, `prompts/`, almost all of `reports/`),
  which carries author paths and dated commentary.
* The raw run directories under `experiments/results/`. They are bulk
  data; the frozen manifest, SHA256SUMS, and analysis JSON are shipped
  so the macros can be regenerated from the summary.
* CI metadata (`.github/`) and the N5 agent prototype
  (`experiments/agent/`): neither is used to regenerate anything the
  paper quotes.

## Environment

Python 3.13.x (see `.python-version`). We recommend `uv`:

```bash
unzip supplement.zip -d supplement
cd supplement
uv venv --python 3.13
uv pip install -e '.[dev,experiments,analysis]'
```

Equivalently with plain pip:

```bash
python3.13 -m venv .venv
. .venv/bin/activate
pip install -e '.[dev,experiments,analysis]'
```

## Re-generate `numbers-n1.tex`

`paper_tables.py` writes `numbers.tex` and `numbers-n1.tex` to the
directory given by `--out`. The verifiable claim here is that the
**shipped `paper/generated/numbers-n1.tex` is byte-identical to what
re-running the generator on the shipped N1 analysis produces**:

```bash
mkdir -p /tmp/regen
uv run python scripts/paper_tables.py \\
    --analysis experiments/results/matrix/analysis \\
    --out /tmp/regen \\
    --n1-analysis experiments/results/n1-negative-only-2026-12-15/analysis/n1-analysis.json \\
    --n1-progress experiments/results/n1-negative-only-2026-12-15/matrix-progress.jsonl \\
    --tla-configs formal/configs \\
    --tla-report reports/phase-report-57-n1-tla-2026-12-14.md \\
    --matrix-plan-dump reports/raw/e6-matrix-plan-full.txt \\
    --archive-build reports/raw/phase11-archive-build.json \\
    --archive-verify reports/raw/phase11-archive-verify.json \\
    --n1-benefit-law reports/raw/phase91-n1-benefit-law.json \\
    --false-success reports/raw/phase94-false-success.json \\
    --record-loss reports/record-loss-v2-analysis-2026-12-23.json \\
    --record-loss-first reports/record-loss-analysis-2026-12-23.json \\
    --status-check reports/record-loss-v4-analysis-2026-12-28.json \\
    --status-check-stopped reports/record-loss-v3-analysis-2026-12-24.json \\
    --agent-study reports/effect-block-analysis-2026-12-24.json \\
    --agent-study-recount reports/effect-block-recount-2026-12-28.json \\
    --always-loss reports/record-loss-v5-analysis-2026-12-28.json \\
    --reviewer-baselines reports/reviewer-baselines-analysis-2026-12-28.json \\
    --completion reports/completion-by-system-2026-12-28.json \\
    --n1-exposure reports/n1-exposure-count-2026-12-29.json \\
    --combined-baseline reports/combined-baseline-analysis-2026-12-30.json
diff -q /tmp/regen/numbers-n1.tex paper/generated/numbers-n1.tex
# → files identical
```

Note on `numbers.tex`: the generator also emits `numbers.tex`, but a
byte-identical regeneration of **that** file requires the analysis
directories of WS-5, WS-6, the fsync-always baseline and the g2 flakey
write-loss probe, none of which are in this supplement. The shipped
`numbers.tex` is therefore a strict superset of what regenerates here;
the N1 macros (which are the paper's new contribution) match
byte-for-byte.

## Run the TLA+ model (optional)

If you have TLC on your `PATH`:

```bash
tlc -workers 4 -config formal/configs/negative-only.cfg formal/AEP.tla
```

The protocol's key invariant is `NegativeOnlyIsSafe` in `formal/AEP.tla`.
The other configs run the ablations the paper references.

## Run the Redis-free tests

The paper's protocol claims are covered by a focused subset of the
suite that runs without Redis and without the fault-injection harness.
These are the tests that exercise `aep_core/`'s own invariants:

```bash
uv run pytest -q -ra -m 'not redis72_integration' \\
    tests/test_cas_write.py \\
    tests/test_connector_contract.py \\
    tests/test_connector_policy_validation.py \\
    tests/test_lease.py \\
    tests/test_phase2_durability.py \\
    tests/test_phase2_recovery.py \\
    tests/test_phase2_state_machine.py \\
    tests/test_phase2_runner.py \\
    tests/test_races.py \\
    tests/test_recovery_durability_barrier.py \\
    tests/test_recovery_fault_isolation.py \\
    tests/test_state_codec.py \\
    tests/test_request_binding_intents.py \\
    tests/test_request_canonicalization.py \\
    tests/test_version_range.py
```

All of these use `fakeredis` instead of a live Redis instance. The
`redis72_integration`-marked tests require a real Redis 7.2+ server
and are excluded by the marker filter.

The full `pytest` suite is not supported inside this supplement because
many non-protocol tests (anonymity gates, archive verifiers, Overleaf
packaging checks, measurement-host guards) refer to files that are
intentionally excluded from the supplement for anonymity -- they are
meaningful only inside the full repository. The protocol-focused
subset above is the one that verifies the claims of the paper.

## What is identifying has been scrubbed

Every file in this zip has been passed through a substitution table that
removes the author's name, institution, e-mail, GitHub handle, repository
slug, ORCID, and the author's absolute paths (both WSL and Windows
forms). The zip itself is built deterministically (sorted entries, fixed
1980-01-01 timestamps, no zip comment) so two builds give byte-identical
archives. A separate audit script runs over the finished zip and fails
on any identifier that slips through; see the accompanying report for
its output.
"""


def write_reviewer_readme(staging: Path) -> None:
    (staging / "README-SUPPLEMENT.md").write_text(README_TEMPLATE,
                                                  encoding="utf-8")


# -- 5. Deterministic zip ------------------------------------------------------

#: 1980-01-01 00:00:00 in zipfile's tuple form.
ZIP_EPOCH = (1980, 1, 1, 0, 0, 0)


def _zipinfo(name: str, data: bytes, executable: bool) -> zipfile.ZipInfo:
    info = zipfile.ZipInfo(name, date_time=ZIP_EPOCH)
    info.compress_type = zipfile.ZIP_DEFLATED
    # Mode bits in the high 16 bits of external_attr (Unix convention).
    mode = 0o755 if executable else 0o644
    info.external_attr = (mode & 0xFFFF) << 16
    info.create_system = 3  # Unix; stable across platforms for the zip bytes
    return info


def build_zip(staged: list[StagedFile], staging: Path, out: Path) -> Path:
    """Write ``out`` from ``staged``, deterministically.

    * Entries are emitted in sorted order of their archive path.
    * The archive path is ``supplement/<repo_path>``; the top-level
      directory is a submission-friendly single folder.
    * Every entry's timestamp is 1980-01-01 00:00:00 (``ZIP_EPOCH``).
    * Executable files get mode 0o755; everything else gets 0o644.
    * No zip comment, no extra fields.
    * Compression level is zipfile's default (fixed per interpreter;
      verified identical across two consecutive runs by the hash check
      the caller performs).
    """
    # Include the README in the archive root as well as the staging tree.
    write_reviewer_readme(staging)
    staged_all: list[StagedFile] = list(staged)
    staged_all.append(StagedFile(
        repo_path="README-SUPPLEMENT.md",
        staging_path=staging / "README-SUPPLEMENT.md",
        executable=False,
    ))

    out.parent.mkdir(parents=True, exist_ok=True)
    if out.exists():
        out.unlink()

    staged_all.sort(key=lambda s: s.repo_path)
    with zipfile.ZipFile(out, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for s in staged_all:
            arcname = f"supplement/{s.repo_path}"
            data = s.staging_path.read_bytes()
            info = _zipinfo(arcname, data, s.executable)
            zf.writestr(info, data)
    return out


# -- 6. Main --------------------------------------------------------------------


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def parse_identity(values: list[str]) -> tuple[tuple[str, str], ...]:
    out: list[tuple[str, str]] = []
    for v in values:
        if "=" not in v:
            raise SystemExit(f"--identity expects NAME=REPLACEMENT, got {v!r}")
        needle, repl = v.split("=", 1)
        if not needle:
            raise SystemExit("--identity needle is empty")
        out.append((needle, repl))
    return tuple(out)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path,
                        default=REPO / ".scratch" / "phase-77" /
                                "supplement.zip",
                        help="output zip path (default: "
                             ".scratch/phase-77/supplement.zip)")
    parser.add_argument("--staging", type=Path,
                        default=REPO / ".scratch" / "phase-77" / "build",
                        help="staging tree (default: .scratch/phase-77/build)")
    parser.add_argument("--with-n5", action="store_true",
                        help="also include experiments/agent/ (Version B)")
    parser.add_argument("--identity", action="append", default=[],
                        metavar="NEEDLE=REPLACEMENT",
                        help="extra substitution to apply (repeatable)")
    parser.add_argument(
        "--include-working-tree",
        action="store_true",
        help=(
            "also include untracked-but-non-gitignored files from the"
            " working tree. For scratch builds done between committing"
            " phases; submission builds leave this off."
        ),
    )
    args = parser.parse_args(argv)

    extra = parse_identity(args.identity)
    staged = stage(args.with_n5, args.staging, extra_subs=extra,
                   include_working_tree=args.include_working_tree)
    zpath = build_zip(staged, args.staging, args.out)
    digest = sha256(zpath)
    size = zpath.stat().st_size

    print(f"wrote {zpath}")
    print(f"  files: {len(staged) + 1}  (reviewer README included)")
    print(f"  size:  {size} bytes = {size / 1_048_576:.2f} MiB")
    print(f"  sha256: {digest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
