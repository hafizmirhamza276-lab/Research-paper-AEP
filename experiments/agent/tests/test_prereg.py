"""Tests for the N5 pilot pre-registration entry in scripts/check_prereg_order.py.

Verifies that:
  1. The EXPECTED table has an entry for experiments/results/n5-pilot-2026-12-16.
  2. The entry has a prediction file pointing to the correct pre-registration.
  3. The entry follows the same form as existing entries (same Cell fields).
"""

from __future__ import annotations

import sys
from pathlib import Path

# Make sure scripts/ is importable.
_REPO_ROOT = Path(__file__).resolve().parents[4]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from scripts.check_prereg_order import EXPECTED, Cell

#: The expected results root for the N5 pilot.
N5_ROOT = "experiments/results/n5-pilot-2026-12-16"

#: The pre-registration file for the N5 pilot.
N5_PREDICTION = "reports/phase-report-63-n5-pilot-prediction-2026-12-16.md"


def test_n5_root_is_in_expected() -> None:
    """The N5 pilot results root has an entry in EXPECTED."""
    assert N5_ROOT in EXPECTED, (
        f"{N5_ROOT!r} is not in scripts/check_prereg_order.py EXPECTED. "
        "Every tracked collection root must have an entry before data is "
        "collected (docs/26 §3 rule 5)."
    )


def test_n5_entry_has_prediction_file() -> None:
    """The N5 entry names the correct prediction file."""
    cell = EXPECTED[N5_ROOT]
    assert cell.prediction == N5_PREDICTION, (
        f"N5 entry has prediction={cell.prediction!r}, "
        f"expected {N5_PREDICTION!r}."
    )


def test_n5_entry_is_not_predates_rule() -> None:
    """The N5 entry does not use the predates_rule escape (it must be ordered)."""
    cell = EXPECTED[N5_ROOT]
    assert not cell.predates_rule, (
        "The N5 pilot entry must not have predates_rule=True. "
        "It was designed after rule 5 and must satisfy the ordering check."
    )


def test_n5_entry_has_a_note() -> None:
    """The N5 entry has a human-readable note (convention, not required)."""
    cell = EXPECTED[N5_ROOT]
    assert cell.note, "N5 EXPECTED entry should have a note for readability."


def test_n5_cell_is_a_cell_instance() -> None:
    """The N5 value is a Cell dataclass instance."""
    cell = EXPECTED[N5_ROOT]
    assert isinstance(cell, Cell)
