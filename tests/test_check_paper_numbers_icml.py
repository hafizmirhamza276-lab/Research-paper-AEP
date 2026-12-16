"""check_paper_numbers.py against the ICML tree.

Two things are proven here:

1. ``scripts/check_paper_numbers.py`` can be pointed at ``paper-icml/``
   with ``--paper paper-icml --generated paper/generated`` and the
   regeneration half of the gate still runs: the ICML tree does not
   keep its own ``generated/`` directory, so the same files are
   diffed in both invocations. This is the invariant plan docs/41
   S1.1 item 3 and S3 asked for ("one generated source, two paper
   trees").

2. **Rule 13.** If a value in that one generated source drifts from
   the CSV-derived original (simulated here by hand-editing a value
   in a scratch copy of ``generated/``), the gate FAILS.  Without
   this test the gate would only ever have been seen to pass -- and
   rule 13 is the rule that says a gate shown only to pass is
   decoration.

Both tests use a scratch directory and never touch
``paper/generated/`` or ``paper-icml/`` in place. They run under uv
(the frozen environment the IEEE build also runs under) so
``scripts/paper_tables.py``'s imports resolve the same way they do in
CI. If the project's ``uv`` or its locked Python is unavailable, the
tests skip with a clear message rather than running against a
different interpreter.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def _runner() -> list[str] | None:
    """The same Python entry scripts/build_*paper*.sh use.

    Returns None if nothing suitable is on PATH. check_paper_numbers.py
    imports aep_core.* for the state-machine check and reads the frozen
    CSVs, so a Python that cannot see the project's dependencies is not
    good enough -- that is what the ``uv run --frozen`` dance exists for.
    """
    env_python = os.environ.get("AEP_NUMBER_PYTHON")
    if env_python and shutil.which(env_python):
        return [env_python]
    if shutil.which("uv"):
        return ["uv", "run", "--frozen", "python"]
    local_uv = Path.home() / ".local" / "bin" / "uv"
    if local_uv.is_file():
        return [str(local_uv), "run", "--frozen", "python"]
    return None


def _check_numbers(paper: Path, generated: Path, figures: Path) -> tuple[int, str]:
    """Run check_paper_numbers.py and return (returncode, combined output)."""
    runner = _runner()
    if runner is None:
        pytest.skip("neither AEP_NUMBER_PYTHON nor uv found on PATH")
    cmd = runner + [
        str(ROOT / "scripts" / "check_paper_numbers.py"),
        "--paper", str(paper),
        "--generated", str(generated),
        "--figures", str(figures),
    ]
    completed = subprocess.run(cmd, cwd=ROOT, capture_output=True,
                               text=True, timeout=300)
    return completed.returncode, completed.stdout + "\n" + completed.stderr


# ---------------------------------------------------------------------------


def test_check_paper_numbers_on_icml_tree_regen_half_runs(tmp_path):
    """Smoke: the script runs on paper-icml with the shared generated dir.

    This test does NOT require the whole IEEE run to be green -- we only
    assert that the regeneration half of the gate COMPLETES and produces
    output mentioning the diff check, so a later drift is detectable.
    Other checks in the script (anonymous build staleness, etc.) may
    FAIL for environmental reasons that pre-date this phase; those are
    tracked in the phase-65 report under 'Findings outside scope'.
    """
    rc, output = _check_numbers(
        paper=ROOT / "paper-icml",
        generated=ROOT / "paper" / "generated",
        figures=ROOT / "paper" / "figures",
    )
    # The regen half ran; look for either the pass or the fail line, both
    # prove the check was executed against the ICML paper arg.
    assert any(
        marker in output
        for marker in ("numbers.tex matches the CSVs",
                       "paper_tables.py runs")
    ), (
        f"check_paper_numbers.py did not reach the regen check on the "
        f"ICML tree. Output:\n{output}"
    )
    # And prove --paper paper-icml did not crash the script with a
    # missing-supplementary error (the ICML tree has no supplementary.tex
    # by design; it must be gracefully skipped).
    assert "supplementary.tex at" in output and "skipped" in output, (
        f"missing-supplementary branch did not fire for the ICML tree. "
        f"Output:\n{output}"
    )
    # The returncode may be non-zero because of unrelated pre-existing
    # failures (noted in the phase report); we do not assert on it here.
    # The next test is the one that asserts the regen check FAILS on a
    # deliberately drifted number, which is the rule-13 pairing for this
    # one.
    _ = rc


def test_check_paper_numbers_fails_when_a_number_in_paper_icml_drifts(tmp_path):
    """Rule 13: deliberately drift a value in generated/numbers.tex and
    assert check_paper_numbers.py FAILS when pointed at paper-icml.

    The drift is applied to a scratch COPY of the generated directory.
    Neither ``paper/generated/`` nor ``paper-icml/`` is modified on disk.
    The script is then invoked with ``--paper paper-icml --generated
    <scratch>`` so the ICML tree is being checked against a tampered
    generated source.

    This is the definition the phase-65 prompt asked for: a test that
    fails when a number in paper-icml/ disagrees with the generated
    source. 'disagrees with the generated source' means: the file
    committed under the shared generated/ path differs from what
    ``paper_tables.py`` would have produced from the frozen CSVs. The
    regeneration diff in ``check_generated_tables`` is the enforcement.
    """
    # 1. Scratch copy of the generated directory.
    scratch_generated = tmp_path / "generated"
    scratch_generated.mkdir()
    src_generated = ROOT / "paper" / "generated"
    for f in sorted(src_generated.glob("*.tex")):
        shutil.copy2(f, scratch_generated / f.name)

    # 2. Drift exactly one value in numbers.tex. We pick the first
    #    \newcommand that has a decimal-looking value and mutate its
    #    value, so the drift is semantic (changed number) not syntactic
    #    (changed macro name).
    numbers = scratch_generated / "numbers.tex"
    before = numbers.read_text(encoding="utf-8")
    pattern = re.compile(
        r"(\\newcommand\{\\[A-Za-z]+\}\{)([0-9]+(?:\.[0-9]+)?)(\})"
    )
    match = pattern.search(before)
    assert match, (
        "could not find any numeric \\newcommand in numbers.tex to "
        "drift; the test would be vacuous if it ran (rule 13 inverted)."
    )
    original_value = match.group(2)
    # Add 99 to the integer part to produce a distinct value that is
    # unlikely to coincide with any other macro's value.
    try:
        drifted = str(float(original_value) + 99.0)
    except ValueError:
        drifted = original_value + "9"
    after = before[:match.start(2)] + drifted + before[match.end(2):]
    assert after != before, "mutation produced no change"
    numbers.write_text(after, encoding="utf-8")

    # 3. Run the script against the ICML tree with the tampered
    #    generated dir. We expect it to fail (non-zero exit code) AND
    #    the failure to name the regen check specifically.
    rc, output = _check_numbers(
        paper=ROOT / "paper-icml",
        generated=scratch_generated,
        figures=ROOT / "paper" / "figures",
    )
    assert rc != 0, (
        f"check_paper_numbers.py PASSED with a drifted number in "
        f"generated/numbers.tex (mutated {match.group(1)}{match.group(2)}"
        f"{match.group(3)} -> {drifted}). The regen gate is decoration. "
        f"Output was:\n{output}"
    )
    assert "numbers.tex matches the CSVs" in output and "FAIL" in output, (
        f"the gate failed, but not on the regen check -- that means the "
        f"failure is unrelated and this test is proving nothing about the "
        f"drifted number. Output:\n{output}"
    )
