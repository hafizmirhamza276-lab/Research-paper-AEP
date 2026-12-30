"""The phase 111 engine pilot stays out of the anonymous supplement.

The pilot is exploratory and not part of the paper. This file is excluded from the
supplement as well, because it names the pilot; that is why it is not part of
``test_anonymous_supplement_gate.py``, which ships.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts"))

import build_anonymous_supplement as builder  # noqa: E402

PILOT = (
    "experiments/engine_pilot/__init__.py",
    "experiments/engine_pilot/harness.py",
    "experiments/engine_pilot/requirements.txt",
    "experiments/engine_pilot/table.py",
    "experiments/engine_pilot/worker.py",
    "scripts/engine_pilot_device.py",
    "tests/test_engine_pilot.py",
    "tests/test_anonymous_supplement_sieve.py",
    "reports/phase-111-engine-pilot-data/README.md",
    "reports/phase-111-engine-pilot-data/SHA256SUMS",
    "reports/phase-111-engine-pilot-data/executions.jsonl",
    "reports/phase-111-engine-pilot-data/ledger.csv",
    "reports/phase-111-engine-pilot-data/manifest.json",
    "reports/phase-report-111-engine-pilot-2026-12-30.md",
    "reports/phase-report-111b-engine-survey-2026-12-30.md",
    "prompts/phase-111-engine-pilot-2026-12-30.md",
)
MARKS = ("engine_pilot", "engine-pilot", "phase-111", "report-111")


@pytest.mark.parametrize("with_n5", [False, True])
@pytest.mark.parametrize("path", PILOT)
def test_a_pilot_file_is_left_out(path: str, with_n5: bool) -> None:
    assert (REPO / path).is_file(), f"{path} moved: update this list and the builder"
    assert not builder.is_included(path, with_n5)


@pytest.mark.parametrize("with_n5", [False, True])
def test_nothing_that_ships_is_or_names_the_pilot(with_n5: bool) -> None:
    """Also with untracked files, so it holds before and after the pilot is committed."""
    shipped = [p for p in builder.tracked_files(include_working_tree=True)
               if builder.is_included(p, with_n5) and (REPO / p).is_file()]
    assert shipped
    found = [p for p in shipped
             if any(m in p or m.encode() in (REPO / p).read_bytes() for m in MARKS)]
    assert found == []


@pytest.mark.parametrize("path", [
    "experiments/record_loss.py", "scripts/record_loss_device.py",
    "tests/test_anonymous_supplement_gate.py"])
def test_its_neighbours_still_ship(path: str) -> None:
    assert (REPO / path).is_file()
    assert builder.is_included(path, False)
