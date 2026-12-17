"""Audit-gate tests for the ICML anonymous supplementary zip.

Mirror of ``tests/test_icml_anonymity.py``'s discipline: a gate that
cannot fail is decoration. Every one of these tests MUST fail on a
broken input the way the gate would fail in production, not on a
contrivance.

The gate under test (``scripts/check_anonymous_supplement.py``) is
sensitive to three independent surfaces of a zip:

* entry contents (`test_gate_catches_identifier_in_entry_content`)
* entry filenames (`test_gate_catches_identifier_in_entry_name`)
* the archive-wide zip comment (`test_gate_catches_identifier_in_zip_comment`)

Plus one sanity test that the gate PASSES on a trivially clean zip.
"""

from __future__ import annotations

import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
GATE = REPO / "scripts" / "check_anonymous_supplement.py"


def _run_gate(zip_path: Path) -> subprocess.CompletedProcess[str]:
    """Invoke the gate on ``zip_path`` and return its CompletedProcess."""
    return subprocess.run(
        [sys.executable, str(GATE), str(zip_path)],
        capture_output=True, text=True,
    )


def _clean_zip(path: Path) -> Path:
    """A minimal zip that CANNOT fire any identifier: just README prose
    that happens to contain no needle. The point is to prove the gate
    can distinguish clean from dirty, not to be a realistic package."""
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("supplement/README.md",
                    "This supplementary material is anonymous.\n")
    return path


def test_gate_passes_on_a_clean_zip(tmp_path: Path) -> None:
    """A zip with no author strings on any surface exits 0."""
    result = _run_gate(_clean_zip(tmp_path / "clean.zip"))
    assert result.returncode == 0, (
        f"gate rejected a clean zip:\nstdout:\n{result.stdout}\n"
        f"stderr:\n{result.stderr}"
    )
    assert "0 identifier hit(s)" in result.stdout


def test_gate_catches_identifier_in_entry_content(tmp_path: Path) -> None:
    """Author name inside a text file fires on the content surface."""
    z = tmp_path / "dirty-content.zip"
    with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("supplement/README.md",
                    "Author: Hamza Khan\n(c) 2026\n")
    result = _run_gate(z)
    assert result.returncode == 1, (
        f"gate missed an author name in a text file:\n{result.stdout}"
    )
    assert "entry content" in result.stdout
    assert "'Hamza Khan'" in result.stdout


def test_gate_catches_identifier_in_entry_name(tmp_path: Path) -> None:
    """The GitHub handle in a filename fires on the name surface.

    This case is deliberate: a directory listing is the first thing a
    reviewer sees, and ``zipinfo``-style tools expose filenames even
    when the entries are not extracted.
    """
    z = tmp_path / "dirty-name.zip"
    with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(
            "supplement/notes-by-hafizmirhamza276-lab.md",
            "contents without any identifier\n",
        )
    result = _run_gate(z)
    assert result.returncode == 1, (
        f"gate missed an author handle in a filename:\n{result.stdout}"
    )
    assert "entry name" in result.stdout
    assert "'hafizmirhamza276'" in result.stdout


def test_gate_catches_identifier_in_zip_comment(tmp_path: Path) -> None:
    """The archive's zip comment is a surface no text-only tool sees."""
    z = tmp_path / "dirty-comment.zip"
    with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("supplement/README.md", "clean body\n")
        zf.comment = b"Built by Hamza Khan, FAST-NUCES"
    result = _run_gate(z)
    assert result.returncode == 1, (
        f"gate missed an author name in the zip comment:\n{result.stdout}"
    )
    assert "zip comment" in result.stdout
    assert "'FAST-NUCES'" in result.stdout


def test_gate_fails_when_zip_is_missing(tmp_path: Path) -> None:
    """A non-existent zip must exit non-zero -- 'I could not look' is
    not 'I looked and it was clean'."""
    result = _run_gate(tmp_path / "does-not-exist.zip")
    assert result.returncode != 0


# --- the real package --------------------------------------------------------
#
# A separate test runs the gate against the real `.scratch/phase-77/supplement.zip`
# IF it has been built. This is not a pytest fixture (would require re-running
# the build in CI) -- it is a conditional sanity assertion that keeps the two
# halves in sync: whenever the build is rerun, the gate must stay clean on it.


REAL_ZIP = REPO / ".scratch" / "phase-77" / "supplement.zip"


@pytest.mark.skipif(not REAL_ZIP.is_file(),
                    reason="run scripts/build_anonymous_supplement.sh first")
def test_gate_passes_on_the_real_supplement() -> None:
    result = _run_gate(REAL_ZIP)
    assert result.returncode == 0, (
        f"the real supplement has an identifier leak:\n{result.stdout}"
    )
