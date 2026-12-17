"""Regression coverage for the log-wrapping fix in scripts/build_icml_paper.sh.

The bbl-identity gate in scripts/build_icml_paper.sh (phase 66) looks for
``(./<job>.bbl`` on a single line in the pdflatex log. pdflatex's default
``max_print_line`` is 79, so an unrelated text change can push that token
across the wrap boundary and split it (``(./main.b`` on one line, ``bl`` on
the next). The grep then returns nothing and ``set -e`` exits with no visible
cause. The incident is written up in docs/42 section 18.3 and in
reports/phase-report-80-icml-polish-2026-12-17.md.

Phase 81 added the one-line fix ``export max_print_line=10000`` alongside the
TEXINPUTS exports. These tests prove three things:

  1. The failure mode is real. The exact bbl-identity shell snippet from the
     build script, run against a synthetic log where the token is split at
     column 79, exits non-zero and leaves the ``records no <job>.bbl being
     opened`` message in stderr. (Gate-fails-on-a-broken-input evidence.)
  2. The fix works mechanically. The same snippet, run against the unwrapped
     log a pdflatex with ``max_print_line=10000`` produces, passes.
  3. The fix is wired in. scripts/build_icml_paper.sh now exports
     ``max_print_line=10000`` before the first pdflatex pass.

Together these demonstrate that after phase 81 the build no longer stops on a
wrapped log line, because wrapped log lines no longer occur.
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[1]
BUILD_SCRIPT = ROOT / "scripts" / "build_icml_paper.sh"


# The bbl-identity check lifted verbatim from scripts/build_icml_paper.sh
# (the block that sets ``bbl_opens`` and iterates over it). Parameterised on
# $1 = job, $2 = build dir, $3 = log path so the test can drive it with
# synthetic inputs. A drift check further down asserts the literal grep line
# this snippet uses is the one the build script uses, so a change to the real
# check will force this file to be re-read and updated deliberately.
BBL_IDENTITY_SNIPPET = r'''
JOB="$1"
BUILD_DIR="$2"
LOG="$3"
if [ ! -f "$LOG" ]; then
  echo "bbl identity: no ${JOB}.log to check -- refusing to assume" >&2
  exit 1
fi
bbl_opens="$(grep -oE "\([^() ]*${JOB}\.bbl" "$LOG" | sed 's/^(//' | sort -u)"
if [ -z "$bbl_opens" ]; then
  echo "bbl identity: ${JOB}.log records no ${JOB}.bbl being opened" >&2
  exit 1
fi
while IFS= read -r opened; do
  case "$opened" in
    ./*|"${BUILD_DIR}"/*) ;;
    *)
      echo "bbl identity: pdflatex opened ${opened}, not the staged ${JOB}.bbl" >&2
      exit 1
      ;;
  esac
done <<EOF
$bbl_opens
EOF
echo "bbl identity: pdflatex opened the staged ${JOB}.bbl"
'''


def _usable_bash() -> str:
    bash = shutil.which("bash")
    if not bash:  # pragma: no cover - CI always has bash
        pytest.skip("bash not available on PATH; cannot exercise shell snippet")
    return bash


def _wrapped_log(job: str, padding_prefix: int = 73) -> str:
    """Return a pdflatex-style log where ``(./<job>.bbl`` is split by a 79-col wrap.

    pdflatex's default ``max_print_line`` is 79: once the current column
    reaches that bound, the next character is forced onto a new line. We put
    ``padding_prefix`` characters of filler ahead of the token so the token
    starts at column ``padding_prefix + 1`` and ends at
    ``padding_prefix + len(token)``. With ``padding_prefix = 73`` the token
    ``(./main.bbl`` (length 11) spans columns 74..84; the 79-column wrap
    cuts it so the first 6 characters stay on line N and the remaining
    5 go onto line N+1. That is the exact shape the phase-80 incident saw.
    """
    token = f"(./{job}.bbl"
    chars_on_first_line = 79 - padding_prefix  # 6 when padding_prefix == 73
    assert 0 < chars_on_first_line < len(token), (
        "test harness bug: pick a padding_prefix that splits the token"
    )
    filler = "x" * padding_prefix
    first_line = filler + token[:chars_on_first_line]
    second_line = token[chars_on_first_line:] + " ... bibliography chatter)"
    return (
        "This is pdfTeX, Version 3.14159265 (synthetic)\n"
        "LaTeX2e <2024-01-01>\n"
        f"{first_line}\n"
        f"{second_line}\n"
        "Output written on main.pdf (1 page, 1234 bytes).\n"
    )


def _unwrapped_log(job: str) -> str:
    """Return a pdflatex-style log where ``(./<job>.bbl`` sits on one line.

    This is what ``max_print_line=10000`` produces: the bbl-opening token is
    never pushed across a wrap boundary, so the grep sees it whole.
    """
    return (
        "This is pdfTeX, Version 3.14159265 (synthetic)\n"
        "LaTeX2e <2024-01-01>\n"
        f"(./{job}.bbl ... bibliography loaded cleanly)\n"
        "Output written on main.pdf (1 page, 1234 bytes).\n"
    )


def _run_bbl_identity(
    job: str, log_path: Path, build_dir: Path
) -> subprocess.CompletedProcess:
    return subprocess.run(
        [
            _usable_bash(),
            "-c",
            BBL_IDENTITY_SNIPPET,
            "bbl-identity-test",  # becomes $0 inside the snippet
            job,
            str(build_dir),
            str(log_path),
        ],
        capture_output=True,
        text=True,
        timeout=10,
        check=False,
    )


# --- 1. The failure mode is real -------------------------------------------


def test_bbl_identity_fails_when_the_log_is_wrapped_at_79_columns(tmp_path):
    """A pdflatex log whose ``(./<job>.bbl`` token is split by a 79-col wrap
    makes the bbl-identity grep return nothing; the check then exits non-zero
    with ``records no <job>.bbl being opened`` on stderr. This is the exact
    failure phase-80 hit before the ``max_print_line=10000`` export existed.
    """
    log = tmp_path / "main.log"
    log.write_text(_wrapped_log("main"))

    result = _run_bbl_identity("main", log, tmp_path)

    assert result.returncode != 0, (
        "the bbl-identity check must fail on a wrapped log; got rc=0 with\n"
        f"stdout={result.stdout!r}\nstderr={result.stderr!r}"
    )
    assert "records no main.bbl being opened" in result.stderr, (
        "the failure path should print the diagnostic the build script emits; "
        f"stderr was {result.stderr!r}"
    )
    assert "pdflatex opened the staged" not in result.stdout


# --- 2. The fix works mechanically -----------------------------------------


def test_bbl_identity_passes_when_the_log_is_not_wrapped(tmp_path):
    """With the token intact on a single line (the shape
    ``max_print_line=10000`` produces) the grep finds it and the check passes.
    """
    log = tmp_path / "main.log"
    log.write_text(_unwrapped_log("main"))

    result = _run_bbl_identity("main", log, tmp_path)

    assert result.returncode == 0, (
        "the bbl-identity check must accept an unwrapped log; got "
        f"rc={result.returncode} stderr={result.stderr!r}"
    )
    assert "pdflatex opened the staged main.bbl" in result.stdout


# --- 3. The fix is wired into the build script -----------------------------


def test_build_script_exports_max_print_line_before_the_first_pdflatex_pass():
    """scripts/build_icml_paper.sh must export ``max_print_line=10000`` before
    its first pdflatex invocation. Without this, pdflatex wraps log lines at
    column 79 (its default) and the bbl-identity grep two blocks below can
    silently miss its token. See docs/42 section 18.3 and
    reports/phase-report-80-icml-polish-2026-12-17.md.
    """
    text = BUILD_SCRIPT.read_text()
    assert "export max_print_line=10000" in text, (
        "scripts/build_icml_paper.sh must export max_print_line=10000 so "
        "pdflatex does not wrap log lines at column 79 and break the "
        "bbl-identity grep. See docs/42 section 18.3."
    )
    export_pos = text.index("export max_print_line=10000")
    first_pdflatex_pos = text.index('run_tex "pdflatex pass 1"')
    assert export_pos < first_pdflatex_pos, (
        "export max_print_line=10000 must appear before the first pdflatex "
        "pass so pdflatex sees it at startup; found export at offset "
        f"{export_pos} and first pdflatex pass at offset {first_pdflatex_pos}."
    )


def test_bbl_identity_snippet_in_this_test_still_matches_the_build_script():
    """Drift guard. If the real bbl-identity check ever changes, this test
    must be re-read against scripts/build_icml_paper.sh and updated
    deliberately -- otherwise the wrapped/unwrapped evidence above is
    exercising a snippet that no longer reflects the build.
    """
    script = BUILD_SCRIPT.read_text()
    # Stable landmarks of the real check in the script. Written as a raw
    # triple-quoted string so single and double quotes from the shell line
    # need no Python-level escaping.
    expected_grep_line = (
        r'''bbl_opens="$(grep -oE "\([^() ]*${JOB}\.bbl" "${JOB}.log" | sed 's/^(//' | sort -u)"'''
    )
    assert expected_grep_line in script, (
        "the bbl-identity grep in the build script has drifted from this test; "
        "re-read scripts/build_icml_paper.sh and update BBL_IDENTITY_SNIPPET."
    )
    assert "bbl identity: pdflatex opened the staged" in script
    assert "records no ${JOB}.bbl being opened" in script
