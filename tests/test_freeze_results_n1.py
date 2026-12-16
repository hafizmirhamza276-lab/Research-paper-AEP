"""Tests for scripts/freeze_results.py -- the --n1 flag and default-mode contract.

Four scenarios:
1. Default mode: CSV header is exactly the old columns.
2. --n1 mode: runs with the same (regime, system, crash_point, response_class,
   readback_keying) but different arm/q/rho land in separate cells, and the
   CSV carries three extra columns.
3. Fail-closed: a run loaded by load_run with no matching N1 entry raises
   SystemExit.
4. SHA256SUMS uses LF line endings and forward slashes (not backslashes) in
   both default and --n1 mode.
"""

from __future__ import annotations

import json
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from unittest.mock import patch

import pytest

# Make sure the repo root is importable before loading the module.
_REPO = Path(__file__).resolve().parents[1]
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))

import scripts.freeze_results as fr  # noqa: E402


# ---------------------------------------------------------------------------
# Minimal fake data types (mirror RunRecord and RunData interfaces)
# ---------------------------------------------------------------------------

@dataclass
class _FakeExec:
    crashed: bool = True


@dataclass
class _FakeRun:
    """Minimal stand-in for experiments.analyze.RunRecord."""
    run_id: str
    system: str = "AEP_FULL"
    crash_point: str = "before_intent_write"
    response_class: str = "IMMEDIATE"
    readback_keying: str = "standard"
    _regime: str = "crashed"
    executions: list[_FakeExec] = field(default_factory=lambda: [_FakeExec()])

    @property
    def regime_label(self) -> str:
        return self._regime or "crashed"


@dataclass
class _FakeRunData:
    """Minimal stand-in for scripts.analyse_n1.RunData."""
    run_id: str
    arm: str
    stale_read_probability: float
    foreign_writer_rate: float
    crash_point: str = "before_intent_write"
    executions: list[Any] = field(default_factory=list)
    foreign_increments_delivered: int = 0
    foreign_hook_failures: int = 0
    foreign_delivery_agrees: bool = True


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_root(tmp_path: Path, run_dirs: list[tuple[str, dict[str, Any] | None]]) -> Path:
    """Create a minimal results root with the given run directories.

    ``run_dirs`` is a list of (dir_name, n1_payload_or_None). When n1_payload
    is not None, summary.json is written with that payload under the "n1" key.
    """
    root = tmp_path / "results"
    root.mkdir()
    for name, n1_payload in run_dirs:
        d = root / name
        d.mkdir()
        if n1_payload is not None:
            (d / "summary.json").write_text(
                json.dumps({"n1": n1_payload}), encoding="utf-8"
            )
    return root


def _default_load_run_factory(run_map: dict[str, _FakeRun | None]):
    """Return a load_run stub that returns from run_map keyed by directory.name."""
    def _load_run(directory: Path) -> _FakeRun | None:
        return run_map.get(directory.name)
    return _load_run


def _make_n1_payload(run_id: str) -> dict[str, Any]:
    return {"run_id": run_id}


# ---------------------------------------------------------------------------
# Test 1: default mode produces the old columns
# ---------------------------------------------------------------------------

def test_default_mode_header(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Default mode CSV must have exactly the original six columns."""
    root = _make_root(tmp_path, [("run-001", None)])

    fake_run = _FakeRun(run_id="run-001")
    monkeypatch.setattr(fr, "load_run", _default_load_run_factory({"run-001": fake_run}))

    fr.main(["--results-root", str(root)])

    csv_text = (root / "MANIFEST.csv").read_text(encoding="utf-8")
    header = csv_text.splitlines()[0]
    assert header == "regime,system,crash_point,response_class,readback_keying,runs"


def test_default_mode_cell_count(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Two runs with the same key collapse to one row in default mode."""
    root = _make_root(tmp_path, [("run-001", None), ("run-002", None)])

    fake_a = _FakeRun(run_id="run-001")
    fake_b = _FakeRun(run_id="run-002")
    monkeypatch.setattr(
        fr, "load_run",
        _default_load_run_factory({"run-001": fake_a, "run-002": fake_b}),
    )

    fr.main(["--results-root", str(root)])

    csv_text = (root / "MANIFEST.csv").read_text(encoding="utf-8")
    rows = csv_text.strip().splitlines()
    # Header + 1 data row (both runs in the same cell)
    assert len(rows) == 2
    assert rows[1].endswith(",2")  # runs=2


# ---------------------------------------------------------------------------
# Test 2: --n1 splits cells by arm/q/rho
# ---------------------------------------------------------------------------

def test_n1_mode_extra_columns(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """In --n1 mode, the CSV must have three extra columns."""
    root = _make_root(
        tmp_path,
        [
            ("run-001", {"run_id": "n1-run-001"}),
            ("run-002", {"run_id": "n1-run-002"}),
        ],
    )

    # Both runs have identical base attributes but different arm/q/rho.
    runs = {
        "run-001": _FakeRun(run_id="run-001"),
        "run-002": _FakeRun(run_id="run-002"),
    }
    monkeypatch.setattr(fr, "load_run", _default_load_run_factory(runs))

    n1_data = [
        _FakeRunData(run_id="n1-run-001", arm="NO_READBACK",
                     stale_read_probability=0.0, foreign_writer_rate=0.0),
        _FakeRunData(run_id="n1-run-002", arm="NEGATIVE_ONLY_READBACK",
                     stale_read_probability=0.1, foreign_writer_rate=0.0),
    ]

    with patch("scripts.analyse_n1.load_results", return_value=(n1_data, 0)):
        fr.main(["--results-root", str(root), "--n1"])

    csv_text = (root / "MANIFEST.csv").read_text(encoding="utf-8")
    header = csv_text.splitlines()[0]
    assert "declared_capability" in header
    assert "stale_read_probability" in header
    assert "foreign_writer_rate" in header

    rows = csv_text.strip().splitlines()
    # Header + 2 data rows (different arm/q -> different cells)
    assert len(rows) == 3, f"expected 3 lines (header + 2 cells), got:\n{csv_text}"


def test_n1_mode_separates_q_values(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Runs that differ only in q end up in separate cells."""
    root = _make_root(
        tmp_path,
        [
            ("run-001", {"run_id": "n1-run-001"}),
            ("run-002", {"run_id": "n1-run-002"}),
            ("run-003", {"run_id": "n1-run-003"}),
        ],
    )

    runs = {f"run-{i:03d}": _FakeRun(run_id=f"run-{i:03d}") for i in range(1, 4)}
    monkeypatch.setattr(fr, "load_run", _default_load_run_factory(runs))

    n1_data = [
        _FakeRunData(run_id="n1-run-001", arm="NO_READBACK",
                     stale_read_probability=0.0, foreign_writer_rate=0.0),
        _FakeRunData(run_id="n1-run-002", arm="NO_READBACK",
                     stale_read_probability=0.1, foreign_writer_rate=0.0),
        _FakeRunData(run_id="n1-run-003", arm="NO_READBACK",
                     stale_read_probability=0.5, foreign_writer_rate=0.0),
    ]

    with patch("scripts.analyse_n1.load_results", return_value=(n1_data, 0)):
        fr.main(["--results-root", str(root), "--n1"])

    csv_text = (root / "MANIFEST.csv").read_text(encoding="utf-8")
    rows = csv_text.strip().splitlines()
    assert len(rows) == 4, f"expected 4 lines (header + 3 cells), got:\n{csv_text}"
    # Check q values appear in the CSV
    assert "0.0" in csv_text
    assert "0.1" in csv_text
    assert "0.5" in csv_text


def test_n1_mode_groups_matching_runs(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Two runs with identical arm/q/rho collapse to a single cell with runs=2."""
    root = _make_root(
        tmp_path,
        [
            ("run-001", {"run_id": "n1-run-001"}),
            ("run-002", {"run_id": "n1-run-002"}),
        ],
    )

    runs = {
        "run-001": _FakeRun(run_id="run-001"),
        "run-002": _FakeRun(run_id="run-002"),
    }
    monkeypatch.setattr(fr, "load_run", _default_load_run_factory(runs))

    # Both runs: same arm, q=0.0, rho=0.0 -> should collapse to 1 cell
    n1_data = [
        _FakeRunData(run_id="n1-run-001", arm="NO_READBACK",
                     stale_read_probability=0.0, foreign_writer_rate=0.0),
        _FakeRunData(run_id="n1-run-002", arm="NO_READBACK",
                     stale_read_probability=0.0, foreign_writer_rate=0.0),
    ]

    with patch("scripts.analyse_n1.load_results", return_value=(n1_data, 0)):
        fr.main(["--results-root", str(root), "--n1"])

    csv_text = (root / "MANIFEST.csv").read_text(encoding="utf-8")
    rows = csv_text.strip().splitlines()
    assert len(rows) == 2, f"expected 2 lines (header + 1 cell), got:\n{csv_text}"
    assert rows[1].endswith(",2")  # runs=2


# ---------------------------------------------------------------------------
# Test 3: fail-closed branch
# ---------------------------------------------------------------------------

def test_n1_mismatch_load_run_no_n1_raises(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A run returned by load_run that has no N1 entry raises SystemExit."""
    # run-001 has summary.json with n1 block; run-002 does NOT.
    # The N1 loader returns RunData only for run-001.
    # load_run returns a RunRecord for BOTH.
    # Result: run-002 has a load_run result but no N1 entry -> SystemExit.
    root = _make_root(
        tmp_path,
        [
            ("run-001", {"run_id": "n1-run-001"}),
            ("run-002", None),  # No summary.json with n1 block
        ],
    )

    runs = {
        "run-001": _FakeRun(run_id="run-001"),
        "run-002": _FakeRun(run_id="run-002"),
    }
    monkeypatch.setattr(fr, "load_run", _default_load_run_factory(runs))

    # N1 loader only knows about run-001, not run-002
    n1_data = [
        _FakeRunData(run_id="n1-run-001", arm="NO_READBACK",
                     stale_read_probability=0.0, foreign_writer_rate=0.0),
    ]

    with patch("scripts.analyse_n1.load_results", return_value=(n1_data, 0)):
        with pytest.raises(SystemExit) as exc_info:
            fr.main(["--results-root", str(root), "--n1"])

    assert exc_info.value.code != 0 or isinstance(exc_info.value.code, str)
    err = str(exc_info.value.code)
    assert "mismatch" in err.lower() or "run-002" in err


def test_n1_mismatch_n1_has_extra_id_raises(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A run_id from the N1 loader that load_run never matched raises SystemExit.

    Here load_run returns None for run-002 (goes to incomplete), but the
    N1 loader has RunData for run-002's run_id. The mismatch is detected
    via the unmatched_n1_ids check.
    """
    # run-001 fully present; run-002 has summary.json but load_run returns None
    root = _make_root(
        tmp_path,
        [
            ("run-001", {"run_id": "n1-run-001"}),
            ("run-002", {"run_id": "n1-run-002"}),
        ],
    )

    # load_run returns None for run-002 (simulates incomplete run)
    runs: dict[str, _FakeRun | None] = {
        "run-001": _FakeRun(run_id="run-001"),
        "run-002": None,
    }
    monkeypatch.setattr(fr, "load_run", _default_load_run_factory(runs))

    # N1 loader has BOTH runs
    n1_data = [
        _FakeRunData(run_id="n1-run-001", arm="NO_READBACK",
                     stale_read_probability=0.0, foreign_writer_rate=0.0),
        _FakeRunData(run_id="n1-run-002", arm="NO_READBACK",
                     stale_read_probability=0.0, foreign_writer_rate=0.0),
    ]

    with patch("scripts.analyse_n1.load_results", return_value=(n1_data, 0)):
        with pytest.raises(SystemExit) as exc_info:
            fr.main(["--results-root", str(root), "--n1"])

    err = str(exc_info.value.code)
    assert "mismatch" in err.lower() or "n1-run-002" in err


# ---------------------------------------------------------------------------
# Test 4: SHA256SUMS uses LF and forward slashes
# ---------------------------------------------------------------------------

def test_sha256sums_lf_and_forward_slashes_default(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """SHA256SUMS in default mode must use LF line endings and forward slashes."""
    root = _make_root(tmp_path, [("run-001", None)])

    fake_run = _FakeRun(run_id="run-001")
    monkeypatch.setattr(fr, "load_run", _default_load_run_factory({"run-001": fake_run}))

    fr.main(["--results-root", str(root)])

    # Read as raw bytes to check actual line endings
    raw = (root / "SHA256SUMS").read_bytes()
    assert b"\r\n" not in raw, "SHA256SUMS must not contain CRLF"
    assert b"\r" not in raw, "SHA256SUMS must not contain bare CR"
    text = raw.decode("utf-8")
    for line in text.splitlines():
        if "  " in line:
            path_part = line.split("  ", 1)[1]
            assert "\\" not in path_part, (
                f"SHA256SUMS path uses backslash: {path_part!r}"
            )


def test_sha256sums_lf_and_forward_slashes_n1(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """SHA256SUMS in --n1 mode must use LF line endings and forward slashes."""
    root = _make_root(tmp_path, [("run-001", {"run_id": "n1-run-001"})])

    fake_run = _FakeRun(run_id="run-001")
    monkeypatch.setattr(fr, "load_run", _default_load_run_factory({"run-001": fake_run}))

    n1_data = [
        _FakeRunData(run_id="n1-run-001", arm="NO_READBACK",
                     stale_read_probability=0.0, foreign_writer_rate=0.0),
    ]
    with patch("scripts.analyse_n1.load_results", return_value=(n1_data, 0)):
        fr.main(["--results-root", str(root), "--n1"])

    raw = (root / "SHA256SUMS").read_bytes()
    assert b"\r\n" not in raw, "SHA256SUMS must not contain CRLF"
    assert b"\r" not in raw, "SHA256SUMS must not contain bare CR"
    text = raw.decode("utf-8")
    for line in text.splitlines():
        if "  " in line:
            path_part = line.split("  ", 1)[1]
            assert "\\" not in path_part, (
                f"SHA256SUMS path uses backslash: {path_part!r}"
            )


# ---------------------------------------------------------------------------
# Additional: analysis directory is included in SHA256SUMS when present
# ---------------------------------------------------------------------------

def test_analysis_dir_included_in_sha256sums(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Files under analysis/ are included in SHA256SUMS."""
    root = _make_root(tmp_path, [("run-001", None)])
    analysis = root / "analysis"
    analysis.mkdir()
    (analysis / "per-cell.csv").write_text("arm,runs\nNO_READBACK,15\n",
                                           encoding="utf-8")

    fake_run = _FakeRun(run_id="run-001")
    monkeypatch.setattr(fr, "load_run", _default_load_run_factory({"run-001": fake_run}))

    fr.main(["--results-root", str(root)])

    sums_text = (root / "SHA256SUMS").read_text(encoding="utf-8")
    assert "analysis/per-cell.csv" in sums_text


# ---------------------------------------------------------------------------
# Additional: --n1 rho formatting
# ---------------------------------------------------------------------------

def test_n1_rho_format_6_decimal_places(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """foreign_writer_rate is formatted to 6 decimal places (e.g. 0.033333)."""
    rho = 1 / 30
    root = _make_root(tmp_path, [("run-001", {"run_id": "n1-run-001"})])

    monkeypatch.setattr(
        fr, "load_run",
        _default_load_run_factory({"run-001": _FakeRun(run_id="run-001")}),
    )
    n1_data = [
        _FakeRunData(run_id="n1-run-001", arm="NO_READBACK",
                     stale_read_probability=0.0, foreign_writer_rate=rho),
    ]
    with patch("scripts.analyse_n1.load_results", return_value=(n1_data, 0)):
        fr.main(["--results-root", str(root), "--n1"])

    csv_text = (root / "MANIFEST.csv").read_text(encoding="utf-8")
    # 1/30 to 6 decimal places is 0.033333
    assert "0.033333" in csv_text


def test_n1_q_format_repr(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """stale_read_probability is formatted with repr()."""
    root = _make_root(tmp_path, [("run-001", {"run_id": "n1-run-001"})])

    monkeypatch.setattr(
        fr, "load_run",
        _default_load_run_factory({"run-001": _FakeRun(run_id="run-001")}),
    )
    n1_data = [
        _FakeRunData(run_id="n1-run-001", arm="NO_READBACK",
                     stale_read_probability=0.1, foreign_writer_rate=0.0),
    ]
    with patch("scripts.analyse_n1.load_results", return_value=(n1_data, 0)):
        fr.main(["--results-root", str(root), "--n1"])

    csv_text = (root / "MANIFEST.csv").read_text(encoding="utf-8")
    # repr(0.1) is '0.1'
    assert "0.1" in csv_text
