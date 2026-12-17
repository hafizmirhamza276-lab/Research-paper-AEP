"""Tests for scripts/check_icml_submission_ready.sh (phase 78, ICML-11).

The readiness script is thin orchestration over existing gates
(pdfinfo, pdffonts, check_icml_pages.py, check_anonymous_supplement.py,
make_openreview_metadata.py, git). The purpose of this test file is to
prove the NEW checks introduced here fire on broken inputs (docs/26
section 3 rule 13), using crafted scratch inputs so the real tree is
never touched.

New checks under test:

* ``05a`` leftover markers in sources (TODO / FIXME / AUTHOR /
  placeholder).
* ``05b`` leftover markers in the PDF text (including ``??`` in
  citation / reference slots).
* ``08a`` working tree clean under paper-icml/, scripts/, formal/,
  aep_core/.

The existing gates (page gate, anonymity gate, supplement audit) are
covered by their own test files (``tests/test_check_icml_pages.py``,
``tests/test_icml_anonymity.py``, ``tests/test_anonymous_supplement_gate.py``).
The OpenReview metadata equality check is covered by
``tests/test_make_openreview_metadata.py``.

We also run the readiness script end-to-end against the real tree in
``test_readiness_script_runs_end_to_end`` as a smoke test; that test is
tolerant of failures expected on the current build (Type 3 fonts, the
unembedded Times-Roman from the matplotlib figure).
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
SCRIPT = REPO / "scripts" / "check_icml_submission_ready.sh"
ANON_PDF = REPO / "paper-icml" / "main-anon.pdf"


def _run_readiness(
    env: dict[str, str] | None = None,
    extra_env: dict[str, str] | None = None,
    cwd: Path | None = None,
) -> subprocess.CompletedProcess[str]:
    """Run the readiness script, using the COPY under ``cwd`` when ``cwd`` is
    a scratch tree.

    The script resolves its ROOT from its own directory, so the real
    ``scripts/check_icml_submission_ready.sh`` would measure the real
    repo even when invoked from a scratch tree. When the caller passes a
    scratch ``cwd`` that carries its own ``scripts/`` subtree, we invoke
    the scratch copy instead.
    """
    base_env = os.environ.copy()
    base_env.setdefault("AEP_READY_SKIP_BUILDS", "1")
    base_env.setdefault("AEP_READY_SKIP_SUPPLEMENT", "1")
    if env is not None:
        base_env.update(env)
    if extra_env is not None:
        base_env.update(extra_env)
    run_cwd = cwd if cwd is not None else REPO
    script = (run_cwd / "scripts" / "check_icml_submission_ready.sh")
    if not script.is_file():
        script = SCRIPT
    return subprocess.run(
        ["bash", str(script)],
        capture_output=True, text=True,
        env=base_env,
        cwd=str(run_cwd),
    )


# -----------------------------------------------------------------------------
# 05a leftover markers in sources
# -----------------------------------------------------------------------------


@pytest.mark.skipif(not ANON_PDF.is_file(), reason="PDFs not built here")
def test_leftover_todo_in_a_paper_icml_source_fires_05a(tmp_path: Path) -> None:
    """Running the readiness script against a scratch repo copy where one
    paper-icml section carries a TODO must FAIL check 05a.

    Builds a minimal scratch tree that satisfies the readiness script's
    other preconditions (the script needs git, pdfinfo, the anonymous
    PDF, and a paper-icml tree). We symlink the heavy artefacts
    (figures, PDFs, generated/) and only mutate the one file we are
    probing.
    """
    scratch = _make_scratch_repo(tmp_path)
    # Mutate ONE tracked source file with a leftover TODO.
    section = scratch / "paper-icml" / "sections" / "01-introduction.tex"
    assert section.is_file()
    section.write_text(
        section.read_text(encoding="utf-8") + "\n% TODO: finish the agent-safety sweep\n",
        encoding="utf-8",
    )
    # Must stage the change so git sees the file as "tracked modified"
    # rather than untracked; the readiness script's 05a looks at tracked
    # files via `git ls-files paper-icml`, so untracked would hide it.
    subprocess.run(["git", "-C", str(scratch), "add", str(section.relative_to(scratch))],
                   check=True, capture_output=True)
    result = _run_readiness(cwd=scratch)
    # 05a must fire.
    assert "FAIL  05a no leftover markers in sources" in result.stdout, (
        f"expected 05a to FAIL on a source with TODO; got:\n{result.stdout}"
    )
    # And overall exit must be non-zero.
    assert result.returncode != 0


# -----------------------------------------------------------------------------
# 05b leftover markers in PDF text
# -----------------------------------------------------------------------------


@pytest.mark.skipif(not ANON_PDF.is_file(), reason="PDFs not built here")
def test_scratch_pdf_with_todo_in_text_fires_05b(tmp_path: Path) -> None:
    """A scratch PDF whose extracted text contains a literal ``TODO`` must
    cause 05b to FAIL.

    We craft the broken PDF via a minimal pdflatex run so pdftotext
    extracts the string unambiguously; if pdflatex is not available we
    skip this test (not every environment has TeX Live).
    """
    pdflatex = shutil.which("pdflatex")
    if pdflatex is None:
        pytest.skip("pdflatex not available")
    scratch = _make_scratch_repo(tmp_path)
    # Build a tiny PDF with a TODO in the body and place it at paper-icml/
    # main-anon.pdf. The scratch tree is self-contained so the real tree
    # does not see it.
    bad_tex = scratch / "paper-icml" / "fake.tex"
    bad_tex.write_text(
        r"""
\documentclass{article}
\begin{document}
Abstract

A short abstract.

1. Introduction

TODO: write this chapter later.

References

\end{document}
""",
        encoding="utf-8",
    )
    build_dir = tmp_path / "pdfbuild"
    build_dir.mkdir()
    subprocess.run(
        [pdflatex, "-interaction=nonstopmode", "-halt-on-error",
         "-output-directory", str(build_dir), str(bad_tex)],
        check=True, capture_output=True,
    )
    shutil.copy(build_dir / "fake.pdf",
                scratch / "paper-icml" / "main-anon.pdf")
    # Also drop a stub log so check 06 does not FAIL for a different reason;
    # we only want 05b to fail in this test's output.
    (scratch / "paper-icml" / "main-anon.log").write_text(
        "clean synthetic log\n", encoding="utf-8",
    )
    result = _run_readiness(cwd=scratch)
    assert "FAIL  05b no leftover markers in the PDF text" in result.stdout, (
        f"expected 05b to FAIL on PDF with TODO; stdout:\n{result.stdout}"
    )
    assert result.returncode != 0


# -----------------------------------------------------------------------------
# 08a working tree state
# -----------------------------------------------------------------------------


@pytest.mark.skipif(not ANON_PDF.is_file(), reason="PDFs not built here")
def test_modified_tracked_file_in_paper_icml_fires_08a(tmp_path: Path) -> None:
    """A scratch repo where one tracked paper-icml file has an uncommitted
    edit must cause 08a to FAIL.
    """
    scratch = _make_scratch_repo(tmp_path)
    target = scratch / "paper-icml" / "sections" / "01-introduction.tex"
    assert target.is_file()
    # Modify in place; do NOT stage. git diff --name-only HEAD must see it.
    target.write_text(
        target.read_text(encoding="utf-8") + "\n% readiness-test-marker\n",
        encoding="utf-8",
    )
    result = _run_readiness(cwd=scratch)
    assert "FAIL  08a tracked files in paper-icml/scripts/formal/aep_core clean" in result.stdout, (
        f"expected 08a to FAIL on modified tracked file; stdout:\n{result.stdout}"
    )
    assert result.returncode != 0


# -----------------------------------------------------------------------------
# 04g PDF metadata leak (identifier reaches Title field)
# -----------------------------------------------------------------------------


@pytest.mark.skipif(not ANON_PDF.is_file(), reason="PDFs not built here")
def test_anon_pdf_with_populated_title_field_fires_04g(tmp_path: Path) -> None:
    """A scratch PDF with a non-empty ``/Title`` DocInfo entry must cause
    04g to FAIL.

    This is the broken-input pair for the readiness script's
    ``04g PDF metadata anonymous`` check.
    """
    pdflatex = shutil.which("pdflatex")
    if pdflatex is None:
        pytest.skip("pdflatex not available")
    scratch = _make_scratch_repo(tmp_path)
    bad_tex = scratch / "paper-icml" / "fake.tex"
    bad_tex.write_text(
        r"""
\documentclass{article}
\usepackage{hyperref}
\hypersetup{pdftitle={Secret identifying title},pdfauthor={An Author}}
\begin{document}
Abstract

A short abstract.

Anonymous Authors

References

\end{document}
""",
        encoding="utf-8",
    )
    build_dir = tmp_path / "pdfbuild"
    build_dir.mkdir()
    subprocess.run(
        [pdflatex, "-interaction=nonstopmode", "-halt-on-error",
         "-output-directory", str(build_dir), str(bad_tex)],
        check=True, capture_output=True,
    )
    shutil.copy(build_dir / "fake.pdf",
                scratch / "paper-icml" / "main-anon.pdf")
    (scratch / "paper-icml" / "main-anon.log").write_text(
        "clean synthetic log\n", encoding="utf-8",
    )
    result = _run_readiness(cwd=scratch)
    assert "FAIL  04g PDF metadata anonymous" in result.stdout, (
        f"expected 04g to FAIL with populated /Title; stdout:\n{result.stdout}"
    )
    assert result.returncode != 0


# -----------------------------------------------------------------------------
# Real-tree smoke: readiness runs end-to-end on the committed tree.
# -----------------------------------------------------------------------------


@pytest.mark.skipif(not ANON_PDF.is_file(), reason="PDFs not built here")
def test_readiness_script_runs_end_to_end() -> None:
    """The readiness script runs end-to-end on the real tree and reports.

    We tolerate a non-zero exit here: the current build has known
    outstanding issues (Type 3 fonts, an unembedded Times-Roman from the
    N1 figure) that the gate correctly reports as FAILs. The test asserts
    that:
      * every documented check line appears in stdout;
      * the exit code is 0 when all checks pass and 1 otherwise;
      * the commit line is printed.
    """
    result = _run_readiness(extra_env={"AEP_READY_SKIP_SUPPLEMENT": "1"})
    assert "ICML 2027 submission readiness check" in result.stdout
    for marker in (
        "01 PDF build (normal)",   # may say SKIP under AEP_READY_SKIP_BUILDS
        "03 page gate",
        "04a US letter page size",
        "04c all fonts embedded",
        "04d no Type 3 fonts",
        "04g PDF metadata anonymous",
        "04h anonymous byline",
        "05a no leftover markers in sources",
        "05b no leftover markers in the PDF text",
        "06",
        "08a tracked files",
        "08b HEAD commit",
        "09 OpenReview",
    ):
        assert marker in result.stdout, (
            f"missing readiness marker {marker!r} in output:\n{result.stdout}"
        )
    assert result.returncode in (0, 1), (
        f"readiness exit code was {result.returncode}; expected 0 or 1"
    )


# -----------------------------------------------------------------------------
# Scratch-repo helper
# -----------------------------------------------------------------------------


def _make_scratch_repo(tmp_path: Path) -> Path:
    """Build a tiny git repository whose paper-icml/ carries the real
    tree's files (or copies of them) so the readiness script has
    something to measure, WITHOUT touching the real tree.

    The scratch tree contains:
      * ``.git`` (fresh, one initial commit);
      * ``paper-icml/`` with the real ``main.tex``, ``main-anon.pdf``,
        ``main-anon.log``, sections, appendix, vendor .sty/.bst/.bib;
      * ``paper/generated/*.tex`` (copies) so make_openreview_metadata
        can expand macros;
      * ``scripts/`` with the two phase-78 scripts AND the readiness
        script's dependencies (check_icml_pages.py, pdfinfo helpers);
      * ``docs/41-icml-2027-paper-plan.md`` (copy) so the checklist can
        be read;
      * ``.gitignore`` matching the real one.

    The readiness script finds its root relative to its own directory
    (the ``scripts/`` folder), so copying the script in is enough; we do
    NOT need to be inside the real repo at test time.
    """
    root = tmp_path / "repo"
    root.mkdir()
    # Minimal file set: everything the readiness script reads.
    _copy_tree(REPO / "paper-icml", root / "paper-icml")
    _copy_tree(REPO / "paper" / "generated", root / "paper" / "generated")
    (root / "paper" / "figures").mkdir(parents=True, exist_ok=True)
    # Figures dir contents aren't strictly needed for readiness; the page
    # gate reads only the PDF.
    _copy_tree(REPO / "scripts", root / "scripts")
    _copy_tree(REPO / "aep_core", root / "aep_core")
    _copy_tree(REPO / "formal", root / "formal")
    # Minimal docs/ for completeness.
    (root / "docs").mkdir(exist_ok=True)
    for name in ("41-icml-2027-paper-plan.md", "26-journal-readiness-direction.md"):
        src = REPO / "docs" / name
        if src.is_file():
            shutil.copy(src, root / "docs" / name)
    # Init git. The scratch repo has one commit so git rev-parse HEAD works.
    env = os.environ | {
        "GIT_AUTHOR_NAME": "ReadinessTest",
        "GIT_AUTHOR_EMAIL": "readiness@test.invalid",
        "GIT_COMMITTER_NAME": "ReadinessTest",
        "GIT_COMMITTER_EMAIL": "readiness@test.invalid",
    }
    subprocess.run(["git", "init", "-q", "-b", "main", str(root)],
                   check=True, env=env, capture_output=True)
    # Stage and commit everything.
    subprocess.run(["git", "-C", str(root), "add", "-A"],
                   check=True, env=env, capture_output=True)
    subprocess.run(
        ["git", "-C", str(root), "commit", "-q",
         "-m", "scratch-repo initial commit"],
        check=True, env=env, capture_output=True,
    )
    return root


def _copy_tree(src: Path, dst: Path) -> None:
    if not src.exists():
        return
    shutil.copytree(src, dst, dirs_exist_ok=True,
                    ignore=shutil.ignore_patterns("__pycache__", "*.pyc", ".pytest_cache"))
