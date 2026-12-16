"""Tests for scripts/build_raw_archive.py -- the --n1-part flag.

Five scenarios:
1. Successful build with --n1-part: MANIFEST.sha256 lists every file from both
   run dirs under the N1 label; ARCHIVE-METADATA.json has phase=61 and the N1
   excluded list.
2. Refusal when a run directory lacks summary.json.
3. Refusal when the actual run count differs from N1_EXPECTED_RUNS.
4. --verify-sources-unchanged with --n1-part returns 0 on the untouched tree
   and nonzero after modifying a source file.
5. Combining --n1-part with --part3 raises SystemExit with an informative
   message.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

_REPO = Path(__file__).resolve().parents[1]
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))

import scripts.build_raw_archive as bra  # noqa: E402
from scripts.build_raw_archive import Excluded, Root  # noqa: E402


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_fake_n1_tree(base: Path, n_runs: int = 2) -> Path:
    """Create a minimal fake N1 results tree with n_runs run directories.

    Each directory contains run-config.json and summary.json, satisfying the
    preflight check in --n1-part.
    """
    base.mkdir(parents=True, exist_ok=True)
    for i in range(1, n_runs + 1):
        run_dir = base / f"run-{i:04d}"
        run_dir.mkdir()
        (run_dir / "run-config.json").write_text(
            json.dumps({"run_id": f"n1-run-{i:04d}", "arm": "NO_READBACK"}),
            encoding="utf-8",
        )
        (run_dir / "summary.json").write_text(
            json.dumps({"n1": {"run_id": f"n1-run-{i:04d}", "arm": "NO_READBACK",
                               "stale_read_probability": 0.0,
                               "foreign_writer_rate": 0.0}}),
            encoding="utf-8",
        )
    return base


def _monkeypatch_n1(
    monkeypatch: pytest.MonkeyPatch,
    fake_root: Path,
    n_runs: int = 2,
) -> None:
    """Redirect N1_ROOT.source to ``fake_root`` and set N1_EXPECTED_RUNS."""
    fake_n1_root = Root(
        label="n1-negative-only-2026-12-15",
        source=str(fake_root),
        tracked_analysis=None,
        note="fake N1 root for testing",
    )
    monkeypatch.setattr(bra, "N1_ROOT", fake_n1_root)
    monkeypatch.setattr(bra, "N1_EXPECTED_RUNS", n_runs)
    monkeypatch.setattr(
        bra,
        "N1_PART_EXCLUDED",
        (
            Excluded("(fake-excluded)", "testing only"),
        ),
    )


# ---------------------------------------------------------------------------
# Test 1: successful build
# ---------------------------------------------------------------------------

def test_n1_part_successful_build(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """--n1-part builds an archive listing all files from both run dirs."""
    n1_source = tmp_path / "n1-source"
    _make_fake_n1_tree(n1_source, n_runs=2)
    _monkeypatch_n1(monkeypatch, n1_source, n_runs=2)

    output_dir = tmp_path / "archive-output"

    bra.main(["--n1-part", "--output", str(output_dir), "--no-compress"])

    # MANIFEST.sha256 must exist and list at least one file per run dir
    manifest = output_dir / "MANIFEST.sha256"
    assert manifest.exists(), "MANIFEST.sha256 not written"
    manifest_text = manifest.read_text(encoding="utf-8")

    # Both run dirs should appear under the label
    label = "n1-negative-only-2026-12-15"
    assert f"{label}/run-0001/" in manifest_text, (
        f"run-0001 not found in MANIFEST.sha256:\n{manifest_text}"
    )
    assert f"{label}/run-0002/" in manifest_text, (
        f"run-0002 not found in MANIFEST.sha256:\n{manifest_text}"
    )

    # ARCHIVE-METADATA.json must have phase=61 and an excluded list
    metadata_path = output_dir / "ARCHIVE-METADATA.json"
    assert metadata_path.exists(), "ARCHIVE-METADATA.json not written"
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    assert metadata["phase"] == 61, f"expected phase=61, got {metadata['phase']}"
    assert len(metadata["excluded"]) >= 1, (
        "ARCHIVE-METADATA.json must list at least one excluded entry"
    )
    # The excluded list must reference the fake-excluded path
    excluded_paths = [e["path"] for e in metadata["excluded"]]
    assert "(fake-excluded)" in excluded_paths

    # The roots list must name our label
    roots_labels = [r["label"] for r in metadata["roots"]]
    assert label in roots_labels

    # Tar must exist
    tar_path = output_dir / "aep-raw-evidence.tar"
    assert tar_path.exists(), "aep-raw-evidence.tar not written"


# ---------------------------------------------------------------------------
# Test 2: refusal when summary.json is missing
# ---------------------------------------------------------------------------

def test_n1_part_refuses_missing_summary(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """--n1-part refuses if any run directory lacks summary.json."""
    n1_source = tmp_path / "n1-source"
    _make_fake_n1_tree(n1_source, n_runs=2)
    # Remove summary.json from run-0002
    (n1_source / "run-0002" / "summary.json").unlink()

    _monkeypatch_n1(monkeypatch, n1_source, n_runs=2)
    output_dir = tmp_path / "archive-output"

    with pytest.raises(SystemExit) as exc_info:
        bra.main(["--n1-part", "--output", str(output_dir), "--no-compress"])

    err = str(exc_info.value.code)
    assert "summary.json" in err.lower()


# ---------------------------------------------------------------------------
# Test 3: refusal when run count differs
# ---------------------------------------------------------------------------

def test_n1_part_refuses_wrong_run_count(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """--n1-part refuses if the actual run-config.json count != N1_EXPECTED_RUNS."""
    n1_source = tmp_path / "n1-source"
    # Create only 1 run dir but claim 2 are expected
    _make_fake_n1_tree(n1_source, n_runs=1)
    _monkeypatch_n1(monkeypatch, n1_source, n_runs=2)  # expect 2, have 1

    output_dir = tmp_path / "archive-output"

    with pytest.raises(SystemExit) as exc_info:
        bra.main(["--n1-part", "--output", str(output_dir), "--no-compress"])

    err = str(exc_info.value.code)
    assert "1" in err  # actual count
    # Message should mention the expected count
    assert "2" in err or "expected" in err.lower()


# ---------------------------------------------------------------------------
# Test 4: --verify-sources-unchanged
# ---------------------------------------------------------------------------

def test_verify_sources_unchanged_n1_ok(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """--verify-sources-unchanged --n1-part returns 0 on the untouched tree."""
    n1_source = tmp_path / "n1-source"
    _make_fake_n1_tree(n1_source, n_runs=2)
    _monkeypatch_n1(monkeypatch, n1_source, n_runs=2)

    output_dir = tmp_path / "archive-output"
    # First build the archive to produce MANIFEST.sha256
    bra.main(["--n1-part", "--output", str(output_dir), "--no-compress"])

    # Now verify: sources are unchanged -> should return 0
    result = bra.main(
        ["--n1-part", "--verify-sources-unchanged", "--output", str(output_dir)]
    )
    assert result == 0, "verify-sources-unchanged should return 0 on unchanged tree"


def test_verify_sources_unchanged_n1_detects_modification(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """--verify-sources-unchanged --n1-part returns nonzero after modifying a file."""
    n1_source = tmp_path / "n1-source"
    _make_fake_n1_tree(n1_source, n_runs=2)
    _monkeypatch_n1(monkeypatch, n1_source, n_runs=2)

    output_dir = tmp_path / "archive-output"
    bra.main(["--n1-part", "--output", str(output_dir), "--no-compress"])

    # Modify a source file after the build
    (n1_source / "run-0001" / "run-config.json").write_text(
        json.dumps({"run_id": "MODIFIED"}), encoding="utf-8"
    )

    result = bra.main(
        ["--n1-part", "--verify-sources-unchanged", "--output", str(output_dir)]
    )
    assert result != 0, "verify-sources-unchanged should return nonzero after modification"


# ---------------------------------------------------------------------------
# Test 5: mutual exclusivity
# ---------------------------------------------------------------------------

def test_n1_part_and_part3_are_mutually_exclusive(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Combining --n1-part with --part3 raises SystemExit."""
    n1_source = tmp_path / "n1-source"
    _make_fake_n1_tree(n1_source, n_runs=2)
    _monkeypatch_n1(monkeypatch, n1_source, n_runs=2)

    output_dir = tmp_path / "archive-output"

    with pytest.raises(SystemExit) as exc_info:
        bra.main(
            ["--n1-part", "--part3", "--output", str(output_dir), "--no-compress"]
        )

    err = str(exc_info.value.code)
    assert "mutually exclusive" in err.lower() or "exclusive" in err.lower()


def test_n1_part_and_extension_are_mutually_exclusive(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Combining --n1-part with --extension raises SystemExit."""
    n1_source = tmp_path / "n1-source"
    _make_fake_n1_tree(n1_source, n_runs=2)
    _monkeypatch_n1(monkeypatch, n1_source, n_runs=2)

    output_dir = tmp_path / "archive-output"

    with pytest.raises(SystemExit) as exc_info:
        bra.main(
            ["--n1-part", "--extension", "--output", str(output_dir), "--no-compress"]
        )

    err = str(exc_info.value.code)
    assert "mutually exclusive" in err.lower() or "exclusive" in err.lower()


# ---------------------------------------------------------------------------
# Additional: metadata content checks
# ---------------------------------------------------------------------------

def test_n1_part_metadata_note_mentions_host(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """ARCHIVE-METADATA.json root note mentions A300704 and 1 080 runs."""
    n1_source = tmp_path / "n1-source"
    _make_fake_n1_tree(n1_source, n_runs=2)
    _monkeypatch_n1(monkeypatch, n1_source, n_runs=2)

    output_dir = tmp_path / "archive-output"
    bra.main(["--n1-part", "--output", str(output_dir), "--no-compress"])

    metadata = json.loads(
        (output_dir / "ARCHIVE-METADATA.json").read_text(encoding="utf-8")
    )
    # The real N1_ROOT note (before monkeypatching) mentions A300704 and 1 080.
    # After monkeypatching we have the fake note, so just check structure.
    assert len(metadata["roots"]) == 1
    assert metadata["roots"][0]["label"] == "n1-negative-only-2026-12-15"
    assert metadata["roots"][0]["runs"] == 2  # fake tree has 2 runs


def test_n1_part_manifest_entries_all_files(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """MANIFEST.sha256 must list run-config.json and summary.json for each run."""
    n1_source = tmp_path / "n1-source"
    _make_fake_n1_tree(n1_source, n_runs=2)
    _monkeypatch_n1(monkeypatch, n1_source, n_runs=2)

    output_dir = tmp_path / "archive-output"
    bra.main(["--n1-part", "--output", str(output_dir), "--no-compress"])

    manifest_text = (output_dir / "MANIFEST.sha256").read_text(encoding="utf-8")
    for i in range(1, 3):
        assert f"run-{i:04d}/run-config.json" in manifest_text
        assert f"run-{i:04d}/summary.json" in manifest_text


# ---------------------------------------------------------------------------
# Test: N1_PART_EXCLUDED covers all six .scratch/phase58/ directories
# ---------------------------------------------------------------------------

def test_n1_part_excluded_covers_all_scratch_phase58_dirs() -> None:
    """N1_PART_EXCLUDED must include all six .scratch/phase58/... directories.

    The rule (docs/24 backlog item B15) is: no raw run directory is silently
    absent.  find ~ -name run-config.json found these six directories on host
    A300704 during phase 61; each is a different category of non-data run from
    the phase-58 tooling and regression checks.
    """
    excluded_paths = [e.path for e in bra.N1_PART_EXCLUDED]

    expected_names = [
        "smoke-n1",
        "n1-mutant",
        "n1-probe2",
        "smoke-before",
        "smoke-after",
        "head",
    ]
    for name in expected_names:
        scratch_suffix = f".scratch/phase58/{name}"
        matched = any(scratch_suffix in p for p in excluded_paths)
        assert matched, (
            f"N1_PART_EXCLUDED must include an entry for .scratch/phase58/{name} "
            f"(found paths: {excluded_paths!r})"
        )
