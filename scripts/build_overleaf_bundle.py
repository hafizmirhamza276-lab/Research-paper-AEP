#!/usr/bin/env python3
r"""Build the self-contained, anonymous Overleaf project for the ICML paper.

What it produces
----------------
``overleaf-icml/`` (a folder) and ``overleaf-icml.zip`` (the same files,
flat at the zip root), both at the repository root. The author can upload
either to Overleaf and compile with pdfLaTeX and ``main.tex`` as the main
document. Nothing in the bundle needs TEXINPUTS, BSTINPUTS, BIBINPUTS or a
local script: every ``\input``, ``\includegraphics``, ``\bibliography`` and
``\bibliographystyle`` path resolves from the project root.

How the file list is found
--------------------------
The local build (``scripts/build_icml_paper.sh``) reads ``paper-icml/`` and
``paper/`` through TEXINPUTS, in that order. This script walks the same
graph statically: starting at ``paper-icml/main.tex`` it reads every
``\input`` / ``\include`` / ``\includegraphics`` / ``\bibliography`` /
``\bibliographystyle`` (comments stripped first) and resolves each relative
path against ``paper-icml/`` first, then ``paper/``, keeping the path
unchanged inside the bundle (``generated/numbers.tex`` stays
``generated/numbers.tex``). A path that resolves in neither tree, or that
also exists somewhere a recursive TEXINPUTS search could prefer, fails the
build. The vendored ``.sty`` / ``.bst`` files at the top of ``paper-icml/``
are copied as well, because ``icml2027.sty`` loads them itself. All files
under ``paper-icml/figures/`` are copied (including the ``.data.json``
companions), so the figures directory is complete.

Tracked files only: every source file must be listed by ``git ls-files``
in the tracked-from repository (default: this repository). An untracked
file referenced by the paper is a build error, not a silent copy.

Anonymous by default
--------------------
Overleaf has no command line on which ``\def\ANONYMOUS{}`` can be passed, so
the bundle's ``main.tex`` is a transformed copy of ``paper-icml/main.tex``:

* a header defines ``\ANONYMOUS`` and sets the same three pdfTeX primitives
  the ``--anonymous`` build passes on its command line;
* the ``\else`` branch of every ``\ifanonymous`` conditional is removed (it
  carries the author name, affiliation, e-mail and repository URL), so the
  identifying strings are not in the bundle at all, not merely untypeset;
* the archive-DOI macro definitions are removed (only the removed branch
  reads them; the build refuses if any shipped file still uses them).

Every other file is copied byte-for-byte. The finished zip is audited with
the identifier set of ``scripts/check_anonymous_supplement.py`` (one named,
narrow exemption, documented at ``BUNDLE_EXEMPTIONS``). ``--private``
builds the non-anonymous variant into ``.scratch/overleaf-icml-private/``
only; it refuses any output path inside ``overleaf-icml/``.

Determinism
-----------
No timestamps anywhere: zip entries carry 1980-01-01 00:00:00, mode 0644,
no extra fields, no comments, sorted order, deflate level 9. Two runs on the
same sources give a byte-identical zip.

Standalone compile check (``--compile-check``)
----------------------------------------------
Copies the bundle to a fresh temporary directory outside the repository,
removes TEXINPUTS / BSTINPUTS / BIBINPUTS from the environment, sets
``max_print_line=10000`` and runs ``pdflatex``, ``bibtex``, ``pdflatex``,
``pdflatex`` (plus at most three more pdflatex passes while the log asks for
a rerun, as latexmk does on Overleaf). It then compares the result with
``paper-icml/main-anon.pdf``: total page count, the page on which
References starts, the main-text length measured by
``scripts/check_icml_pages.py``, and ``pdftotext -raw`` text after
whitespace normalisation. Any mismatch exits 1 and prints a diff excerpt.

Exit codes: 0 ok, 1 a check failed, 2 usage or environment problem.
"""

from __future__ import annotations

import argparse
import dataclasses
import difflib
import hashlib
import io
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from dataclasses import dataclass
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))

BUNDLE_DIRNAME = "overleaf-icml"
ZIP_NAME = "overleaf-icml.zip"
PRIVATE_DIR = Path(".scratch") / "overleaf-icml-private"
#: Preview-only variant (see docs/42 section 21). Never submit this.
NO_RULER_DIR = Path(".scratch") / "overleaf-noruler"
NO_RULER_ZIP_NAME = "overleaf-icml-noruler.zip"
ZIP_EPOCH = (1980, 1, 1, 0, 0, 0)

#: Search order of scripts/build_icml_paper.sh TEXINPUTS (after ".").
SEARCH_TREES = ("paper-icml", "paper")

#: Files in paper-icml/ that are not part of the LaTeX build.
NOT_BUILD_INPUTS = {"prose-number-allowlist.txt", "prose-number-baseline.txt"}

GENERATED_HEADER = (
    "% GENERATED FILE -- do not edit by hand.\n"
    "% Built from paper-icml/main.tex by scripts/build_overleaf_bundle.py.\n"
    "% Anonymous submission build: the three pdfTeX primitives below are the\n"
    "% ones the local --anonymous build passes on its command line (no\n"
    "% file names, dates or trailer ID in the PDF), and \\ANONYMOUS selects\n"
    "% the anonymous author block and artifact wording.\n"
    "\\pdfsuppressptexinfo=-1 \\pdfinfoomitdate=1 \\pdftrailerid{}\n"
    "\\def\\ANONYMOUS{}\n"
)
PRIVATE_HEADER = (
    "% GENERATED FILE -- do not edit by hand. PRIVATE (non-anonymous) build\n"
    "% from scripts/build_overleaf_bundle.py --private. Never submit this.\n"
)

#: Preview-only transform injected by --no-ruler. It is placed immediately
#: after ``\usepackage{icml2027}`` in the variant's main.tex. The style file
#: paper-icml/icml2027.sty draws the left-margin line-number ruler through a
#: single ``\AddToShipoutPicture`` block at its end (lines 754-766); that is
#: the only ``\AddToShipoutPicture`` call anywhere in paper-icml/ or paper/.
#: eso-pic's ``\ClearShipoutPicture`` empties the shipout-picture hook that
#: ``\AddToShipoutPicture`` populates, so calling it once at
#: ``\AtBeginDocument`` (after the style's package body has run, before the
#: first page ships) removes the ruler without touching the vendored style
#: file. The surrounding comment documents that this variant is
#: preview-only and must never be submitted.
NO_RULER_BLOCK = (
    "% ---------------------------------------------------------------\n"
    "% PREVIEW-ONLY. Injected by scripts/build_overleaf_bundle.py --no-ruler.\n"
    "% The left-margin line-number ruler (icml2027.sty's single\n"
    "% \\AddToShipoutPicture at end-of-style) is suppressed here by clearing\n"
    "% eso-pic's shipout-picture hook at \\AtBeginDocument. Never submit\n"
    "% this build: the ICML submission requires the ruler. See docs/42\n"
    "% section 21 for the preview-only policy.\n"
    "% ---------------------------------------------------------------\n"
    "\\AtBeginDocument{\\ClearShipoutPicture}\n"
)

#: Matches the ``\usepackage{icml2027}`` line in main.tex, allowing optional
#: whitespace and trailing comment. The style must be loaded exactly once
#: (both default main.tex and the transformed bundle main.tex do so), and
#: this regex refuses to run if more than one match is found.
_USEPACKAGE_ICML_RE = re.compile(
    r"^\\usepackage\s*\{icml2027\}[ \t]*(?:%[^\n]*)?\n",
    re.MULTILINE,
)

README = """\
ICML 2027 submission -- Overleaf project (anonymous)
=====================================================

THIS FOLDER IS GENERATED. Do not edit files here by hand: edit the sources
in paper-icml/ (and paper/generated/ through its generator), then rebuild
this folder and overleaf-icml.zip from the repository root with

    bash scripts/build_overleaf_bundle.sh

A test (tests/test_overleaf_bundle.py) fails when this folder no longer
equals a fresh build from the sources.

Overleaf settings (Menu -> Settings)
------------------------------------
  Compiler:       pdfLaTeX
  Main document:  main.tex
  TeX Live:       the reference PDF was compiled locally with TeX Live
                  2025 (pdfTeX). Choose TeX Live 2025 in Overleaf if it
                  is offered. A different TeX Live year can move line
                  breaks and so page counts; check that the main text
                  still ends before page 9 (8 pages) before submitting.

Upload: New Project -> Upload Project -> choose overleaf-icml.zip (or
upload the files of this folder, keeping the sections/, figures/ and
generated/ subfolders). Overleaf runs pdflatex, bibtex and the reruns
automatically (latexmk); no extra configuration is needed.

Recompiling locally, without any environment variables:

    pdflatex main
    bibtex main
    pdflatex main
    pdflatex main

(run pdflatex once more if the log still says "Rerun to get
cross-references right").

What is in here
---------------
  main.tex        anonymous main document (author block and artifact
                  wording are the anonymous form)
  appendix.tex    appendix, input at the end of main.tex
  sections/       body sections
  figures/        figure PDFs, TikZ figures and their data files
  generated/      number macros and tables written by the generator
  refs.bib        bibliography
  *.sty, *.bst    vendored ICML 2027 style files
"""

NO_RULER_README = """\
ICML 2027 submission -- Overleaf PREVIEW project (anonymous, NO RULER)
======================================================================

PREVIEW ONLY. DO NOT SUBMIT THIS VARIANT. The ICML submission requires
the grey left-margin line-number ruler; this variant has it suppressed
for easier reading in Overleaf. The submission build keeps the ruler.
See docs/42-icml-build.md section 21.

This folder is generated by

    bash scripts/build_overleaf_bundle.sh --no-ruler

into .scratch/overleaf-noruler/ (not tracked, not committed). The only
difference from the committed overleaf-icml/ bundle is one injected
line in main.tex, right after \\usepackage{icml2027}:

    \\AtBeginDocument{\\ClearShipoutPicture}

which empties eso-pic's shipout-picture hook so icml2027.sty's single
\\AddToShipoutPicture (the ruler) no longer draws. Every other file is
byte-for-byte identical to the committed submission bundle.

Overleaf settings are the same as the committed bundle (compiler
pdfLaTeX, main document main.tex, TeX Live 2025 if offered).
"""

_COMMENT_RE = re.compile(r"(?<!\\)%.*")
_REF_RE = re.compile(
    r"\\(input|include|includegraphics|bibliography|bibliographystyle)"
    r"\s*(?:\[[^\]]*\])?\s*\{([^}]+)\}"
)
_ARCHIVEDOI_DEF_RE = re.compile(r"^\\newcommand\{\\archivedoi[a-z]*\}.*\n", re.M)
_IF_RE = re.compile(r"\\(if[a-zA-Z]*|else|fi)(?![a-zA-Z])")


class BundleError(RuntimeError):
    """A build precondition failed. The message says which."""


# -- 1. Resolving the file graph -------------------------------------------


def strip_comments(text: str) -> str:
    return "\n".join(_COMMENT_RE.sub("", line) for line in text.splitlines())


def tracked_files(repo: Path) -> set[str]:
    try:
        out = subprocess.run(["git", "-C", str(repo), "ls-files", "-z"],
                             capture_output=True, check=True).stdout
    except (OSError, subprocess.CalledProcessError) as exc:
        raise BundleError(f"git ls-files failed in {repo}: {exc}") from exc
    return {p for p in out.decode("utf-8").split("\0") if p}


def _candidates(kind: str, ref: str) -> list[str]:
    if kind in ("input", "include"):
        return [ref] if ref.endswith(".tex") else [ref + ".tex", ref]
    if kind == "includegraphics":
        if Path(ref).suffix:
            return [ref]
        return [ref + ext for ext in (".pdf", ".png", ".jpg", ".jpeg")]
    if kind == "bibliography":
        return [r.strip() + ".bib" for r in ref.split(",")]
    if kind == "bibliographystyle":
        return [ref.strip() + ".bst"]
    raise AssertionError(kind)


def resolve(src_root: Path, rel: str) -> Path:
    """Resolve a bundle-relative path the way TEXINPUTS would.

    The local build searches ``paper-icml//`` (recursively) then
    ``paper//``. A non-recursive hit in the first tree that has it is what
    we copy; any OTHER copy of the same relative path under a subdirectory
    of a tree that is searched earlier would be ambiguous, so it fails.
    """
    hits = []
    for tree in SEARCH_TREES:
        base = src_root / tree
        direct = base / rel
        if direct.is_file():
            hits.append(direct)
        for other in base.rglob(rel):
            if other.is_file() and other != direct:
                raise BundleError(f"ambiguous: {rel} also resolves to "
                                  f"{other.relative_to(src_root)}")
        if hits:
            return hits[0]
    raise BundleError(f"unresolved: {rel} exists in neither "
                      f"{' nor '.join(SEARCH_TREES)}")


def collect(src_root: Path) -> dict[str, Path]:
    """Map bundle-relative path -> source file, for every build input."""
    files: dict[str, Path] = {}
    icml = src_root / "paper-icml"
    if not (icml / "main.tex").is_file():
        raise BundleError(f"no paper-icml/main.tex under {src_root}")
    queue = ["main.tex"]
    while queue:
        rel = queue.pop()
        if rel in files:
            continue
        src = icml / rel if rel == "main.tex" else resolve(src_root, rel)
        files[rel] = src
        if not rel.endswith(".tex"):
            continue
        body = strip_comments(src.read_text(encoding="utf-8"))
        for kind, ref in _REF_RE.findall(body):
            if kind == "bibliography":
                for cand in _candidates(kind, ref):
                    queue.append(cand)
                continue
            for cand in _candidates(kind, ref.strip()):
                try:
                    resolve(src_root, cand)
                except BundleError as exc:
                    if str(exc).startswith("ambiguous"):
                        raise
                    continue
                queue.append(cand)
                break
            else:
                raise BundleError(f"{rel}: \\{kind}{{{ref}}} does not resolve")
    for p in sorted(icml.iterdir()):
        if p.is_file() and p.suffix in (".sty", ".bst", ".cls"):
            files.setdefault(p.name, p)
    for p in sorted((icml / "figures").rglob("*")):
        if p.is_file():
            files.setdefault(p.relative_to(icml).as_posix(), p)
    return files


# -- 2. Transforming main.tex ----------------------------------------------


def _mask_comments(text: str) -> str:
    """Same length as ``text``, with every comment replaced by spaces."""
    return "\n".join(
        line[:m.start()] + " " * (len(line) - m.start())
        if (m := _COMMENT_RE.search(line)) else line
        for line in text.split("\n"))


def _drop_else_branches(text: str, cond: str = "ifanonymous") -> tuple[str, int]:
    r"""Remove the ``\else`` branch of every ``\<cond>`` conditional.

    A token scanner over the comment-masked text matches each ``\<cond>``
    with its own ``\else`` / ``\fi`` (every ``\if...`` nests, except the
    name after ``\newif``). The span from ``\else`` up to (not including)
    the matching ``\fi`` is removed. Returns the new text and the number of
    branches removed.
    """
    masked = _mask_comments(text)
    toks = []
    for m in _IF_RE.finditer(masked):
        if m.group(1).startswith("if") and masked[:m.start()].rstrip().endswith("\\newif"):
            continue
        toks.append(m)
    spans = []
    for i, m in enumerate(toks):
        if m.group(1) != cond:
            continue
        depth, else_at = 0, None
        for t in toks[i + 1:]:
            tok = t.group(1)
            if tok.startswith("if"):
                depth += 1
            elif tok == "else" and depth == 0 and else_at is None:
                else_at = t.start()
            elif tok == "fi":
                if depth == 0:
                    if else_at is not None:
                        spans.append((else_at, t.start()))
                    break
                depth -= 1
        else:
            raise BundleError(f"unbalanced \\{cond} in main.tex")
    outer = [s for s in spans
             if not any(o != s and o[0] <= s[0] and s[1] <= o[1] for o in spans)]
    for start, end in sorted(outer, reverse=True):
        text = text[:start] + text[end:]
    return text, len(outer)


def anonymise_main(text: str) -> str:
    out, n = _drop_else_branches(text)
    if n == 0:
        raise BundleError("main.tex: no \\ifanonymous ... \\else branch found; "
                          "the anonymous transform no longer matches the source")
    out, ndoi = _ARCHIVEDOI_DEF_RE.subn("", out)
    if ndoi == 0:
        raise BundleError("main.tex: archive-DOI macro definitions not found")
    if re.search(r"\\archivedoi", strip_comments(out)):
        raise BundleError("main.tex: \\archivedoi still used after the transform")
    return GENERATED_HEADER + out


def apply_no_ruler(main_text: str) -> str:
    r"""Inject the ruler-disable block immediately after ``\usepackage{icml2027}``.

    The injection is done in the bundle's main.tex ONLY (paper-icml/main.tex
    and icml2027.sty are not edited). ``\usepackage{icml2027}`` must appear
    exactly once; otherwise a late edit may have reshuffled the preamble and
    this transform should refuse rather than silently inject in the wrong
    place or multiple times. The inserted block itself is idempotent (two
    ``\ClearShipoutPicture`` calls at ``\AtBeginDocument`` are the same as
    one), so re-running the builder with ``--no-ruler`` on a variant main.tex
    that already carries the block is still safe -- but the usual path is a
    fresh build each time.
    """
    hits = list(_USEPACKAGE_ICML_RE.finditer(main_text))
    if len(hits) == 0:
        raise BundleError(
            "main.tex: no \\usepackage{icml2027} line found; the --no-ruler "
            "transform cannot find an insertion point")
    if len(hits) > 1:
        raise BundleError(
            f"main.tex: \\usepackage{{icml2027}} appears {len(hits)} times; "
            "the --no-ruler transform refuses to pick one")
    m = hits[0]
    return main_text[: m.end()] + NO_RULER_BLOCK + main_text[m.end():]


# -- 3. Building ------------------------------------------------------------


@dataclass
class Bundle:
    files: dict[str, bytes]

    def write_dir(self, out: Path) -> None:
        if out.exists():
            shutil.rmtree(out)
        for rel, data in sorted(self.files.items()):
            dest = out / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(data)

    def zip_bytes(self) -> bytes:
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as zf:
            for rel in sorted(self.files):
                info = zipfile.ZipInfo(rel, date_time=ZIP_EPOCH)
                info.compress_type = zipfile.ZIP_DEFLATED
                info.external_attr = 0o100644 << 16
                info.create_system = 3
                zf.writestr(info, self.files[rel], compresslevel=9)
        return buf.getvalue()


def build(src_root: Path, tracked_from: Path | None = None,
          private: bool = False, no_ruler: bool = False,
          allow_untracked: tuple[str, ...] = ()) -> Bundle:
    if private and no_ruler:
        raise BundleError("--private and --no-ruler cannot be combined")
    sources = collect(src_root)
    tracked = tracked_files(tracked_from or src_root)
    untracked = sorted(
        src.relative_to(src_root).as_posix() for src in sources.values()
        if src.relative_to(src_root).as_posix() not in tracked)
    # Phase 92. A new figure is untracked until the author commits it. Each
    # such file is named by hand; any other untracked input is still refused,
    # and so is a name that excuses nothing.
    unused = sorted(set(allow_untracked) - set(untracked))
    if unused:
        raise BundleError("--allow-untracked names no untracked build input: "
                          + ", ".join(unused))
    untracked = [p for p in untracked if p not in allow_untracked]
    if untracked:
        raise BundleError("untracked build inputs: " + ", ".join(untracked))
    files: dict[str, bytes] = {}
    for rel, src in sources.items():
        files[rel] = src.read_bytes()
    main = files["main.tex"].decode("utf-8")
    if private:
        files["main.tex"] = (PRIVATE_HEADER + main).encode("utf-8")
    else:
        transformed = anonymise_main(main)
        if no_ruler:
            transformed = apply_no_ruler(transformed)
        files["main.tex"] = transformed.encode("utf-8")
        for rel, data in files.items():
            if rel.endswith(".tex") and rel != "main.tex" and re.search(
                    rb"\\archivedoi", strip_comments(data.decode("utf-8")).encode()):
                raise BundleError(f"{rel} uses \\archivedoi, which the "
                                  "anonymous bundle does not define")
    files["README.txt"] = (NO_RULER_README if no_ruler else README).encode("utf-8")
    return Bundle(files)


# -- 4. Audits --------------------------------------------------------------

#: Bundle-only exemption. The bundle (unlike the supplement) ships refs.bib,
#: which carries the cited work's author field ``author = {Sajjad Khan}``
#: (arXiv 2608.03836; the same work the PDF gate exempts as ``Khan, S.`` /
#: ``Khan, 2026``). Only that exact BibTeX field form is exempt; the same
#: surname with any other given name or initial still fails.
BUNDLE_EXEMPTIONS = {"Khan": (r"author\s*=\s*\{Sajjad\s+Khan\}",)}

#: Hygiene: names that must never be inside the zip.
FORBIDDEN_ENTRY_PARTS = (".git", ".scratch", "__pycache__", ".DS_Store")


def audit_zip(zip_path: Path) -> list[str]:
    """Identifier audit (supplement gate's needles) + hygiene. Returns problems."""
    from check_anonymous_supplement import derive_supplement_identifiers, scan_zip
    needles = []
    for n in derive_supplement_identifiers():
        extra = BUNDLE_EXEMPTIONS.get(n.label)
        if extra:
            n = dataclasses.replace(
                n, exemptions=n.exemptions + tuple(re.compile(p) for p in extra))
        needles.append(n)
    problems = [h.format() for h in scan_zip(zip_path, needles)]
    with zipfile.ZipFile(zip_path) as zf:
        for info in zf.infolist():
            name = info.filename
            parts = name.split("/")
            if name.startswith("/") or ".." in parts or re.match(r"[A-Za-z]:", name):
                problems.append(f"absolute or escaping entry name: {name}")
            if any(p in FORBIDDEN_ENTRY_PARTS for p in parts):
                problems.append(f"forbidden entry: {name}")
            data = zf.read(name).decode("latin-1")
            for pat in (r"/home/[A-Za-z0-9_.-]+", r"/Users/[A-Za-z0-9_.-]+",
                        r"[A-Za-z]:\\Users\\", r"/mnt/c/"):
                for m in re.finditer(pat, data):
                    problems.append(f"absolute path in {name}: {m.group(0)}")
    return problems


# -- 5. Standalone compile check -------------------------------------------

RERUN_RE = re.compile(r"Rerun to get (cross-references|outlines) right|"
                      r"Label\(s\) may have changed")


def _run(cmd: list[str], cwd: Path, env: dict[str, str]) -> None:
    proc = subprocess.run(cmd, cwd=cwd, env=env, capture_output=True,
                          text=True, errors="replace")
    if proc.returncode != 0:
        tail = "\n".join(proc.stdout.splitlines()[-25:])
        raise BundleError(f"{' '.join(cmd)} exited {proc.returncode}:\n{tail}")


def compile_standalone(bundle_dir: Path, workdir: Path) -> tuple[Path, int]:
    """Compile a copy of the bundle with no search-path variables. Returns
    (pdf path, number of pdflatex passes)."""
    proj = workdir / "project"
    shutil.copytree(bundle_dir, proj)
    env = {k: v for k, v in os.environ.items()
           if k not in ("TEXINPUTS", "BSTINPUTS", "BIBINPUTS", "TEXMFHOME")}
    env["max_print_line"] = "10000"
    tex = ["pdflatex", "-interaction=nonstopmode", "-halt-on-error", "main.tex"]
    _run(tex, proj, env)
    _run(["bibtex", "main"], proj, env)
    _run(tex, proj, env)
    _run(tex, proj, env)
    passes = 3
    log = proj / "main.log"
    while RERUN_RE.search(log.read_text(errors="replace")) and passes < 6:
        _run(tex, proj, env)
        passes += 1
    if RERUN_RE.search(log.read_text(errors="replace")):
        raise BundleError(f"cross-references unsettled after {passes} passes")
    logtext = log.read_text(errors="replace")
    # Same filter as scripts/build_icml_paper.sh: font-shape substitution
    # warnings ("Font shape ... undefined") are not missing references.
    bad = [ln for ln in logtext.splitlines()
           if re.search(r"Warning.*(undefined|Citation)", ln) and "Font" not in ln]
    if bad:
        raise BundleError("undefined references or citations in the standalone "
                          "log: " + "; ".join(bad[:5]))
    return proj / "main.pdf", passes


def pdf_facts(pdf: Path) -> dict[str, object]:
    from check_icml_pages import measure, parse_bbox, run_pdftotext, section_starts
    pages = parse_bbox(run_pdftotext(pdf))
    m = measure(pages)
    refs = [pos for text, pos in section_starts(pages) if text == "References"]
    if not refs:
        raise BundleError(f"no References heading found in {pdf}")
    raw = subprocess.run(["pdftotext", "-raw", str(pdf), "-"],
                         capture_output=True, text=True, check=True).stdout
    return {
        "pages": m.total_pages,
        "references_page": int(refs[0]) + 1,
        "main_pages": round(m.main_pages, 2),
        "text": raw,
    }


def normalise_text(raw: str) -> list[str]:
    """Whitespace-normalised words; one per element, for a readable diff."""
    return re.sub(r"\s+", " ", raw.replace("\u00ad", "")).strip().split(" ")


def compare(reference: Path, candidate: Path) -> list[str]:
    a, b = pdf_facts(reference), pdf_facts(candidate)
    problems = []
    for key in ("pages", "references_page", "main_pages"):
        print(f"  {key:16} reference={a[key]!s:6} bundle={b[key]!s:6}")
        if a[key] != b[key]:
            problems.append(f"{key}: reference {a[key]} != bundle {b[key]}")
    wa, wb = normalise_text(a["text"]), normalise_text(b["text"])
    if wa == wb:
        print(f"  text             identical after whitespace normalisation "
              f"({len(wa)} words)")
    else:
        diff = list(difflib.unified_diff(wa, wb, "main-anon.pdf",
                                         "bundle main.pdf", n=3, lineterm=""))
        print(f"  text             DIFFERS ({len(diff)} diff lines); first 40:")
        for line in diff[:40]:
            print("    " + line)
        problems.append("pdftotext -raw text differs")
    return problems


# -- 6. CLI ------------------------------------------------------------------


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def diff_dir(bundle: Bundle, out: Path) -> list[str]:
    """Differences between a built bundle and a directory on disk."""
    if not out.is_dir():
        return [f"{out} does not exist"]
    on_disk = {p.relative_to(out).as_posix(): p for p in out.rglob("*") if p.is_file()}
    problems = []
    for rel in sorted(set(on_disk) | set(bundle.files)):
        if rel not in on_disk:
            problems.append(f"missing on disk: {rel}")
        elif rel not in bundle.files:
            problems.append(f"extra on disk: {rel}")
        elif on_disk[rel].read_bytes() != bundle.files[rel]:
            problems.append(f"differs: {rel}")
    return problems


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", type=Path, default=REPO,
                    help="source tree holding paper-icml/ and paper/")
    ap.add_argument("--tracked-from", type=Path, default=None,
                    help="repository whose git ls-files defines 'tracked' "
                         "(default: --root)")
    ap.add_argument("--allow-untracked", action="append", default=[],
                    metavar="PATH",
                    help="accept this one untracked build input (repeatable; "
                         "repository-relative). For a file that is new in the "
                         "working tree and will be committed with the bundle")
    ap.add_argument("--out", type=Path, default=None,
                    help=f"output folder (default: <root>/{BUNDLE_DIRNAME})")
    ap.add_argument("--zip", type=Path, default=None,
                    help=f"output zip (default: <root>/{ZIP_NAME})")
    ap.add_argument("--check", action="store_true",
                    help="do not write; exit 1 if --out/--zip differ from a "
                         "fresh build")
    ap.add_argument("--private", action="store_true",
                    help=f"non-anonymous variant into {PRIVATE_DIR}/ only")
    ap.add_argument("--no-ruler", dest="no_ruler", action="store_true",
                    help=f"preview-only anonymous variant into {NO_RULER_DIR}/ "
                         "(suppresses the ICML line-number ruler; never submit)")
    ap.add_argument("--compile-check", action="store_true",
                    help="compile the bundle standalone and compare with "
                         "paper-icml/main-anon.pdf")
    ap.add_argument("--reference", type=Path, default=None,
                    help="reference PDF (default: paper-icml/main-anon.pdf)")
    args = ap.parse_args(argv)

    root = args.root.resolve()
    if args.private and args.no_ruler:
        print("error: --private and --no-ruler cannot be combined",
              file=sys.stderr)
        return 2
    if args.private:
        out = (args.out or root / PRIVATE_DIR / BUNDLE_DIRNAME).resolve()
        zpath = (args.zip or root / PRIVATE_DIR / ZIP_NAME).resolve()
        guard = (root / BUNDLE_DIRNAME).resolve()
        for p in (out, zpath):
            if p == guard or guard in p.parents or p == (root / ZIP_NAME).resolve():
                print(f"error: --private refuses to write to {p}", file=sys.stderr)
                return 2
            if (root / ".scratch").resolve() not in p.parents:
                print(f"error: --private writes under .scratch/ only, not {p}",
                      file=sys.stderr)
                return 2
    elif args.no_ruler:
        out = (args.out or root / NO_RULER_DIR / BUNDLE_DIRNAME).resolve()
        zpath = (args.zip or root / NO_RULER_DIR / NO_RULER_ZIP_NAME).resolve()
        guard = (root / BUNDLE_DIRNAME).resolve()
        for p in (out, zpath):
            if p == guard or guard in p.parents or p == (root / ZIP_NAME).resolve():
                print(f"error: --no-ruler refuses to write to {p}", file=sys.stderr)
                return 2
            if (root / ".scratch").resolve() not in p.parents:
                print(f"error: --no-ruler writes under .scratch/ only, not {p}",
                      file=sys.stderr)
                return 2
    else:
        out = (args.out or root / BUNDLE_DIRNAME).resolve()
        zpath = (args.zip or root / ZIP_NAME).resolve()

    try:
        bundle = build(root, args.tracked_from, private=args.private,
                       no_ruler=args.no_ruler,
                       allow_untracked=tuple(args.allow_untracked))
    except BundleError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    zdata = bundle.zip_bytes()
    for path in args.allow_untracked:
        print(f"NOTE  untracked input accepted by name: {path}")

    if args.check:
        problems = diff_dir(bundle, out)
        if not zpath.is_file():
            problems.append(f"{zpath} does not exist")
        elif zpath.read_bytes() != zdata:
            problems.append(f"{zpath.name} differs from a fresh build "
                            f"(fresh sha256 {sha256(zdata)})")
        for p in problems:
            print("DRIFT  " + p)
        if problems:
            print("overleaf bundle is stale: run bash scripts/build_overleaf_bundle.sh")
            return 1
        print(f"overleaf bundle matches a fresh build ({len(bundle.files)} files)")
        return 0

    bundle.write_dir(out)
    zpath.parent.mkdir(parents=True, exist_ok=True)
    zpath.write_bytes(zdata)
    try:
        shown_out, shown_zip = out.relative_to(root), zpath.relative_to(root)
    except ValueError:
        shown_out, shown_zip = out.name, zpath.name
    print(f"bundle: {shown_out}/ ({len(bundle.files)} files, "
          f"{sum(len(d) for d in bundle.files.values())} bytes)")
    print(f"zip:    {shown_zip} ({len(zdata)} bytes, sha256 {sha256(zdata)})")

    failures = 0
    if not args.private:
        problems = audit_zip(zpath)
        print(f"audit:  {len(problems)} problem(s)")
        for p in problems:
            print("  " + p)
        failures += bool(problems)

    if args.compile_check:
        if args.private:
            print("compile check skipped for --private (no anonymous reference)")
        elif args.no_ruler:
            print("compile check skipped for --no-ruler (ruler-counter "
                  "differences make a raw-text compare against main-anon.pdf "
                  "meaningless; verify with scripts/check_icml_ruler_absent.py)")
        else:
            ref = (args.reference or root / "paper-icml" / "main-anon.pdf").resolve()
            if not ref.is_file():
                print(f"error: reference PDF {ref} missing", file=sys.stderr)
                return 2
            for tool in ("pdflatex", "bibtex", "pdftotext"):
                if shutil.which(tool) is None:
                    print(f"error: {tool} not found", file=sys.stderr)
                    return 2
            with tempfile.TemporaryDirectory(prefix="overleaf-check-") as tmp:
                tmpdir = Path(tmp)
                if root in tmpdir.parents:
                    print("error: scratch dir is inside the repo", file=sys.stderr)
                    return 2
                try:
                    pdf, passes = compile_standalone(out, tmpdir)
                except BundleError as exc:
                    print(f"compile check FAILED: {exc}")
                    return 1
                print(f"compile check: standalone build ok "
                      f"(pdflatex x{passes} + bibtex, no TEXINPUTS/BSTINPUTS)")
                problems = compare(ref, pdf)
            if problems:
                print("compile check FAILED: " + "; ".join(problems))
                failures += 1
            else:
                print("compile check PASS: bundle PDF matches main-anon.pdf")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
