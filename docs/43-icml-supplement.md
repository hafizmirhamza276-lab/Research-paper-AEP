# 43 — ICML anonymous supplementary package

Phase 77 builds a submission-ready zip for the ICML anonymous
supplementary channel. The job splits into four pieces that are
intentionally independent so a bug in one cannot hide itself in another:

1. a **builder** that materialises the package from tracked files only,
   anonymising a COPY and never the repository
   (`scripts/build_anonymous_supplement.sh` / `.py`);
2. an **audit gate** that scans the finished zip for identifying strings
   on every surface the zip format exposes
   (`scripts/check_anonymous_supplement.py`);
3. **pytest cases** that prove the gate catches each of those surfaces
   on an injected identifier
   (`tests/test_anonymous_supplement_gate.py`);
4. a **reviewer README** in the zip root that documents the Redis-free
   verification path a reviewer can run end-to-end.

## What the package is for

ICML reviewers get an anonymous PDF and may get supplementary material.
This supplement lets a reviewer:

* **inspect the protocol implementation** (`aep_core/`),
* **look at the formal (TLA+) model** and the configurations that encode
  the paper's invariants and ablations (`formal/`),
* **inspect the frozen N1 numbers** (the paper's new contribution),
  (`experiments/results/n1-negative-only-2026-12-15/` and
  `experiments/results/matrix/`),
* **regenerate `paper/generated/numbers-n1.tex` byte-for-byte** from the
  shipped N1 analysis, and
* **run the protocol-focused Redis-free tests** (which use `fakeredis`).

It does **not** carry the raw run directories (bulk data; the frozen
manifest and analysis JSON are enough for the macro regeneration) and
it does **not** carry the IEEE / ICML LaTeX trees, docs, prompts or
reports -- those are internal planning and their contents are
identifying.

## Three layers of anonymity defence

### Layer 1 -- source of truth

Only `git ls-files` is enumerated. Nothing untracked in the author's
working tree -- including anything the author has not yet committed --
can slip into the supplement by accident. See `tracked_files()` in
`scripts/build_anonymous_supplement.py`.

### Layer 2 -- explicit INCLUDE / EXCLUDE sieve

Two prefix tables decide every path:

| name | role | tie-break |
| ---- | ---- | --------- |
| `INCLUDE_PREFIXES` | Directories (trailing `/`) and specific files that should ship. | Longest matching prefix wins against EXCLUDE. |
| `EXCLUDE_PREFIXES` | Directories and prefix patterns that should NOT ship. | On tie with INCLUDE, EXCLUDE wins (safer default). |
| `EXCLUDE_EXACT`    | Single-file blocks (named individually; these are items whose purpose IS to carry the identifier set). | — |
| `EXCLUDE_SUFFIXES` | Blanket suffix drops (e.g. `/.gitkeep`). | — |

The longest-match rule is what lets `paper/generated/` be included
even though `paper/` is excluded, and what lets
`experiments/results/n1-negative-only-2026-12-15/` be included even
though `experiments/results/` is excluded.

Four classes of file are `EXCLUDE_EXACT`:

1. **gate scripts whose source IS the identifier set** --
   `check_icml_anonymity.py`, `check_no_repo_paths.py`,
   `scan_archive_for_leakage.py`, and their test counterparts. Shipping
   them would publish the leak they exist to catch;
2. **measurement-host helpers** that encode the host name, user name
   and Windows home path in their contents -- the WSL docker shim, the
   WS-5 launcher, the fsync-always benchmark, the storage-backing
   recovery script;
3. **top-level identifier-dense files** -- `CITATION.cff`, `README.md`,
   `ARTIFACT.md`, `CHANGELOG.md`, `PAPER_ROADMAP.md`, the various
   handoff and prompt documents in the repo root;
4. **the build / audit pair itself** -- because the builder carries
   the full substitution map (every identifier in one file) and the
   audit script carries the host and user names explicitly for
   defence-in-depth.

### Layer 3 -- text substitution on the COPY

Every included text file (by extension) has its contents rewritten in
the staging tree. The substitution map
(`SUBSTITUTIONS` in the builder) is ordered longest-first so a
sub-string substitution cannot undo a previous one -- `Hamza Khan`
becomes `Anonymous Author` before `Hamza` or `Khan` become anything.
The map covers the author's name and its parts, the institution long
and acronym forms with the city and country, the e-mail, the GitHub
handle and the repository slug, the Windows and WSL absolute paths
(both forms the author's machine produces), the host name, the user
name, the ORCID and the reserved Zenodo DOI. None of the substitutions
touch the repository; only the staged copy is rewritten.

## Deterministic zip

The output is written with Python's `zipfile.ZipFile`, with three
properties that make two consecutive builds byte-identical:

* entries emitted in sorted order of their archive path;
* every `ZipInfo` fixed at `(1980, 1, 1, 0, 0, 0)` for `date_time`;
* file mode fixed at `0o644` (`0o755` for executables), `create_system`
  pinned at Unix, no extra fields, no zip-wide comment, no per-entry
  comment.

The builder prints the sha256 of the result. A second run with a
different output path and staging directory must produce the same
sha256; the phase-77 report records this.

## Audit gate

`scripts/check_anonymous_supplement.py` inherits its identifier
derivation from `scripts/check_icml_anonymity.py` (same source of
truth: the non-anonymous `\authorname`/`\authoraffiliation`/
`\authoremail`/`\artifacturl` macros in `paper-icml/main.tex`). It
adds **six literal identifiers** that the PDF gate does not need
because they never reach a PDF: the host name, the user name, the WSL
home path, the Windows home path in two forms, and the host string
`github.com` (any GitHub URL is identifying under double-blind, even a
reviewer-visible mirror). It also carries the ORCID and the reserved
Zenodo DOI as explicit literals so a regression in the substitution
map fails here directly, rather than relying on a sibling check.

The gate scans **four surfaces**:

1. the archive-wide zip comment,
2. every entry's **name**,
3. every entry's **comment** and **extra field**,
4. every entry's **contents** (bytes decoded as latin-1, so UTF-8
   text, latin-1 text and arbitrary binary are all treated the same
   way).

No implicit exemptions. The PDF gate's exemption table
(`TOKEN_EXEMPTIONS` -- `FAST` inside `Storage Technologies (FAST)`
and `Khan` inside `Khan, S.` or `Khan, 2026`) is inherited by import
and stays visible in code. Those exemptions are never expected to
fire in the supplement because the supplement ships no bibliography
and no paper source.

## What the paper says about the artifact

In anonymous mode, `paper-icml/main.tex` sets
`\artifacturl = "available via the submission system"`. Section 9 of
the submitted PDF reads "The public repository \artifactavail{}
contains the implementation, …", which after macro expansion is
"The public repository available via the submission system contains
…". That matches a reviewer who clicks the submission's
supplementary-materials link to get this zip, and does not promise a
URL. Nothing in this phase changes the paper.

## Known limitation on `numbers.tex`

The paper's `paper/generated/numbers.tex` file quotes macros that
require analysis directories from WS-5, WS-6, the `fsync-always`
baseline and the `g2` flakey write-loss probe. Those directories are
not in the supplement by design -- they are not needed to verify the
N1 claim (the paper's new contribution). The shipped `numbers.tex` is
therefore a strict superset of what the shipped data can regenerate;
the reviewer-visible invariant is `numbers-n1.tex`, which does
regenerate byte-for-byte. See the reviewer README and the phase-77
report for the explicit `diff` output.
