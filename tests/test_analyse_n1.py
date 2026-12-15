"""Phase 58 (N1 experiment): pre-registered tests for scripts/analyse_n1.py.

Three layers:
1. A clean input whose verdicts are known by construction (H1/H2/H3 NOT REFUTED).
2. Required-REFUTED cases: H1 REFUTED (one UNSOUND), H3 REFUTED (zero at q=0.5),
   H2 REFUTED by clause (a).
3. Input refusals: every branch that raises InputError is exercised.

Bootstrap determinism and hand-derivable degenerate intervals are also checked.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

import pytest

from scripts.analyse_n1 import (
    ARM_C,
    ARM_N,
    CRASH_POINTS,
    MAX_TICK_PERIOD_SECONDS,
    MIN_RUNS_PER_CELL,
    W_EFFECTIVE_MIN_SECONDS,
    W_MIN_SECONDS,
    InputError,
    analyse,
    h1_verdict,
    h2_verdict,
    h3_verdict,
    load_results,
    main,
)
from experiments.statistics import DEFAULT_BOOTSTRAP_SEED


# ---------------------------------------------------------------------------
# Helpers to write synthetic result directories
# ---------------------------------------------------------------------------

_SCHEMA = "aep.n1-run/1"


def _make_exec(
    eid: str,
    *,
    applied_effects: int,
    declared_ambiguous: bool,
    refuted_by_aggregate: bool = False,
    undetected_duplicate: bool = False,
    lost_effect: bool = False,
    a0: str | None = None,
    a1: str | None = None,
    a0_read_wall_ms: int | None = None,
    a1_read_wall_ms: int | None = None,
    foreign_increments_in_window: int | None = None,
    foreign_increments_total: int = 0,
) -> dict[str, Any]:
    if refuted_by_aggregate:
        refutation = "SOUND" if applied_effects == 0 else "UNSOUND"
    else:
        refutation = None
    return {
        "execution_id": eid,
        "crash_selected": True,
        "status": (
            "FAILED_CONFIRMED"
            if refuted_by_aggregate
            else ("PERMANENTLY_AMBIGUOUS" if declared_ambiguous else "COMPLETED")
        ),
        "outcome_class": (
            "REFUTED_BY_AGGREGATE"
            if refuted_by_aggregate
            else ("DECLARED_AMBIGUOUS" if declared_ambiguous else "COMPLETED")
        ),
        "last_transition_reason": None,
        "applied_effects": applied_effects,
        "refuted_by_aggregate": refuted_by_aggregate,
        "refutation": refutation,
        "declared_ambiguous": declared_ambiguous,
        "undetected_duplicate": undetected_duplicate,
        "lost_effect": lost_effect,
        "a0": a0,
        "a1": a1,
        "a0_read_wall_ms": a0_read_wall_ms,
        "a1_read_wall_ms": a1_read_wall_ms,
        "foreign_increments_in_window": foreign_increments_in_window,
        "foreign_increments_total": foreign_increments_total,
    }


def _write_run(
    root: Path,
    run_id: str,
    arm: str,
    crash_point: str,
    q: float,
    rho: float,
    executions: list[dict[str, Any]],
    foreign_increments_delivered: int = 0,
    foreign_hook_failures: int = 0,
    foreign_delivery_agrees: bool = True,
) -> None:
    run_dir = root / run_id
    run_dir.mkdir(parents=True, exist_ok=True)
    summary = {
        "n1": {
            "schema": _SCHEMA,
            "run_id": run_id,
            "arm": arm,
            "crash_point": crash_point,
            "stale_read_probability": q,
            "foreign_writer_rate": rho,
            "foreign_increments_delivered": foreign_increments_delivered,
            "foreign_hook_calls": len(executions),
            "foreign_hook_failures": foreign_hook_failures,
            "foreign_increments_mock_logged": foreign_increments_delivered,
            "foreign_delivery_agrees": foreign_delivery_agrees,
            "executions": executions,
        }
    }
    (run_dir / "summary.json").write_text(json.dumps(summary), encoding="utf-8")


# ---------------------------------------------------------------------------
# Standard execution factories
# ---------------------------------------------------------------------------

def _execs_c(n: int = 10, *, applied_zero: int = 7) -> list[dict[str, Any]]:
    """Arm C executions: all declared ambiguous, 'applied_zero' have applied=0."""
    execs = []
    for i in range(n):
        ae = 0 if i < applied_zero else 1
        execs.append(
            _make_exec(
                f"e{i:03d}",
                applied_effects=ae,
                declared_ambiguous=True,
                a0=None,
                a1=None,
                foreign_increments_in_window=None,
            )
        )
    return execs


def _execs_n_q0_rho0(n: int = 10, *, applied_zero: int = 7) -> list[dict[str, Any]]:
    """Arm N, q=0, rho=0: applied=0 → SOUND refuted; applied=1 → ambiguous."""
    execs = []
    for i in range(n):
        ae = 0 if i < applied_zero else 1
        if ae == 0:
            execs.append(
                _make_exec(
                    f"e{i:03d}",
                    applied_effects=0,
                    declared_ambiguous=False,
                    refuted_by_aggregate=True,
                    a0="100",
                    a1="100",
                    a0_read_wall_ms=1000,
                    a1_read_wall_ms=32000,
                    foreign_increments_in_window=0,
                )
            )
        else:
            execs.append(
                _make_exec(
                    f"e{i:03d}",
                    applied_effects=1,
                    declared_ambiguous=True,
                    a0="100",
                    a1="101",
                    a0_read_wall_ms=1000,
                    a1_read_wall_ms=32000,
                    foreign_increments_in_window=1,
                )
            )
    return execs


def _execs_n_q0_rho_pos(n: int = 10) -> list[dict[str, Any]]:
    """Arm N, q=0, rho>0: all ambiguous (foreign writes advanced the aggregate)."""
    execs = []
    for i in range(n):
        # Even executions with applied=0 see a1>a0 due to foreign writes
        ae = 0 if i < 7 else 1
        execs.append(
            _make_exec(
                f"e{i:03d}",
                applied_effects=ae,
                declared_ambiguous=True,
                a0="100",
                a1="101",
                a0_read_wall_ms=1000,
                a1_read_wall_ms=32000,
                foreign_increments_in_window=1,
                foreign_increments_total=1,
            )
        )
    return execs


def _execs_n_q01_rho0_mid(n: int = 10, *, unsound_count: int = 2) -> list[dict[str, Any]]:
    """Arm N, q>0, rho=0: some UNSOUND (stale reads on applied execs).

    Layout with applied_zero=5 (leaves room for up to 5 UNSOUND in n=10):
      i < 5             : applied=0, fresh read a1==a0  → SOUND refuted
      5 <= i < 5+unsound: applied=1, stale read a1==a0  → UNSOUND refuted
      i >= 5+unsound    : applied=1, fresh read a1>a0   → declared ambiguous
    """
    applied_zero = 5
    assert unsound_count <= n - applied_zero, (
        f"unsound_count={unsound_count} exceeds room in n={n} with applied_zero={applied_zero}"
    )
    execs = []
    for i in range(n):
        if i < applied_zero:
            execs.append(
                _make_exec(
                    f"e{i:03d}",
                    applied_effects=0,
                    declared_ambiguous=False,
                    refuted_by_aggregate=True,
                    a0="100",
                    a1="100",
                    a0_read_wall_ms=1000,
                    a1_read_wall_ms=32000,
                    foreign_increments_in_window=0,
                )
            )
        elif i < applied_zero + unsound_count:
            execs.append(
                _make_exec(
                    f"e{i:03d}",
                    applied_effects=1,
                    declared_ambiguous=False,
                    refuted_by_aggregate=True,
                    a0="100",
                    a1="100",   # stale: should have been 101
                    a0_read_wall_ms=1000,
                    a1_read_wall_ms=32000,
                    foreign_increments_in_window=0,
                )
            )
        else:
            execs.append(
                _make_exec(
                    f"e{i:03d}",
                    applied_effects=1,
                    declared_ambiguous=True,
                    a0="100",
                    a1="101",
                    a0_read_wall_ms=1000,
                    a1_read_wall_ms=32000,
                    foreign_increments_in_window=1,
                )
            )
    return execs


# ---------------------------------------------------------------------------
# Clean-input fixture: 15 runs per cell, verdicts known by construction.
#
# Cells written:
#   (C,  q=0,   rho=0,     cp) × 6 crash points  → H2 C baseline
#   (C,  q=0,   rho=1/30,  cp) × 6               → H2' C rho>0
#   (N,  q=0,   rho=0,     cp) × 6               → H1 + H2 N arm
#   (N,  q=0,   rho=1/30,  cp) × 6               → H1 rho>0 + H2'
#   (N,  q=0.1, rho=0,     cp) × 6               → H3
#   (N,  q=0.5, rho=0,     cp) × 6               → H3
# ---------------------------------------------------------------------------

@pytest.fixture(scope="module")
def clean_root(tmp_path_factory: pytest.TempPathFactory) -> Path:
    root = tmp_path_factory.mktemp("clean_n1")
    k = MIN_RUNS_PER_CELL  # 15 runs per cell
    run_idx = 0

    for cp in CRASH_POINTS:
        # Arm C, q=0, rho=0
        for i in range(k):
            rid = f"run-{run_idx:04d}"
            run_idx += 1
            _write_run(root, rid, ARM_C, cp, q=0.0, rho=0.0, executions=_execs_c())

        # Arm C, q=0, rho=1/30
        for i in range(k):
            rid = f"run-{run_idx:04d}"
            run_idx += 1
            _write_run(root, rid, ARM_C, cp, q=0.0, rho=1/30, executions=_execs_c())

        # Arm N, q=0, rho=0
        for i in range(k):
            rid = f"run-{run_idx:04d}"
            run_idx += 1
            _write_run(root, rid, ARM_N, cp, q=0.0, rho=0.0, executions=_execs_n_q0_rho0())

        # Arm N, q=0, rho=1/30
        for i in range(k):
            rid = f"run-{run_idx:04d}"
            run_idx += 1
            _write_run(root, rid, ARM_N, cp, q=0.0, rho=1/30,
                       executions=_execs_n_q0_rho_pos(),
                       foreign_increments_delivered=k,
                       foreign_delivery_agrees=True)

        # Arm N, q=0.1, rho=0 (H3: 2 UNSOUND per run)
        for i in range(k):
            rid = f"run-{run_idx:04d}"
            run_idx += 1
            _write_run(root, rid, ARM_N, cp, q=0.1, rho=0.0,
                       executions=_execs_n_q01_rho0_mid(unsound_count=2))

        # Arm N, q=0.5, rho=0 (H3: 4 UNSOUND per run)
        for i in range(k):
            rid = f"run-{run_idx:04d}"
            run_idx += 1
            _write_run(root, rid, ARM_N, cp, q=0.5, rho=0.0,
                       executions=_execs_n_q01_rho0_mid(unsound_count=4))

    return root


@pytest.fixture(scope="module")
def clean_report(clean_root: Path) -> dict:
    runs, skipped = load_results(clean_root)
    return analyse(runs, skipped=skipped, resamples=2000, seed=DEFAULT_BOOTSTRAP_SEED)


# ---------------------------------------------------------------------------
# Test 1: clean input — per-cell counts and all verdicts NOT REFUTED
# ---------------------------------------------------------------------------

class TestCleanInput:
    def test_no_skipped_dirs(self, clean_report: dict) -> None:
        assert clean_report["skipped_dirs"] == 0

    def test_h1_not_refuted(self, clean_report: dict) -> None:
        assert clean_report["h1"]["verdict"] == "NOT REFUTED"
        assert clean_report["h1"]["unsound_refutations"] == 0
        assert clean_report["h1"]["undetected_duplicates"] == 0
        assert clean_report["h1"]["lost_effects"] == 0

    def test_h2_not_refuted(self, clean_report: dict) -> None:
        h2 = clean_report["h2"]
        assert h2["verdict"] == "NOT REFUTED"
        assert h2["clause_a_violated"] is False
        assert h2["clause_b_violated"] is False

    def test_h3_not_refuted(self, clean_report: dict) -> None:
        h3 = clean_report["h3"]
        assert h3["verdict"] == "NOT REFUTED"
        # 2 UNSOUND per run × 15 runs × 6 crash points = 180 at q=0.1
        assert h3["count_q_0_1"] == 2 * MIN_RUNS_PER_CELL * len(CRASH_POINTS)
        # 4 UNSOUND per run × 15 runs × 6 crash points = 360 at q=0.5
        assert h3["count_q_0_5"] == 4 * MIN_RUNS_PER_CELL * len(CRASH_POINTS)
        assert h3["count_q_0_5"] > h3["count_q_0_1"] > 0

    def test_per_cell_counts_arm_c_q0_rho0(self, clean_report: dict) -> None:
        # Arm C, q=0, rho=0: 15 runs × 10 execs, 7/10 removable per run
        c_cells = [
            cell for cell in clean_report["per_cell"]
            if cell["arm"] == ARM_C
            and abs(cell["q"]) < 1e-9
            and abs(cell["rho"]) < 1e-9
        ]
        assert len(c_cells) == len(CRASH_POINTS)
        for cell in c_cells:
            assert cell["runs"] == MIN_RUNS_PER_CELL
            assert cell["executions"] == MIN_RUNS_PER_CELL * 10
            assert cell["undetected_duplicates"] == 0
            assert cell["lost_effects"] == 0
            assert cell["UNSOUND_refuted"] == 0
            # removable: 7/10 per exec, 7*15=105 / 150 total
            rem = cell["removable"]
            assert rem is not None
            assert rem["successes"] == 7 * MIN_RUNS_PER_CELL
            assert rem["total"] == MIN_RUNS_PER_CELL * 10

    def test_per_cell_arm_n_q0_rho0_sound_refuted(self, clean_report: dict) -> None:
        n_cells = [
            cell for cell in clean_report["per_cell"]
            if cell["arm"] == ARM_N
            and abs(cell["q"]) < 1e-9
            and abs(cell["rho"]) < 1e-9
        ]
        assert len(n_cells) == len(CRASH_POINTS)
        for cell in n_cells:
            # 7 SOUND per run × 15 runs = 105
            assert cell["SOUND_refuted"] == 7 * MIN_RUNS_PER_CELL
            assert cell["UNSOUND_refuted"] == 0
            # 3/10 declared ambiguous (the applied=1 ones)
            assert cell["declared_ambiguity"]["successes"] == 3 * MIN_RUNS_PER_CELL
            assert cell["declared_ambiguity"]["total"] == MIN_RUNS_PER_CELL * 10

    def test_removed_share_contained_in_oracle(self, clean_report: dict) -> None:
        h2 = clean_report["h2"]
        rs = h2["removed_share"]
        oracle = h2["oracle_removable_fraction"]["point"]
        assert rs["ci_low"] <= oracle <= rs["ci_high"]

    def test_h2_prime_not_refuted(self, clean_report: dict) -> None:
        h2p = clean_report["h2_prime"]
        assert h2p["verdict"] == "NOT REFUTED"
        for entry in h2p["per_rho"]:
            assert entry["refuted"] is False
            assert entry["clause_a_refuted"] is False
            assert entry["clause_b_refuted"] is False

    def test_h2_prime_removed_share_smaller_at_rho_pos(self, clean_report: dict) -> None:
        h2p = clean_report["h2_prime"]
        rho0_removed = h2p["removed_share_0"]
        for entry in h2p["per_rho"]:
            # Every entry must carry removed_share_rho (None only for missing
            # arm data, which cannot happen in the clean fixture).
            assert entry["removed_share_rho"] is not None, (
                f"rho={entry['rho']}: removed_share_rho is None "
                f"(reason={entry.get('reason')})"
            )
            rs_rho = entry["removed_share_rho"]["point"]
            # At rho>0 all arm-N execs are ambiguous, so removed share shrinks
            assert rs_rho < rho0_removed


# ---------------------------------------------------------------------------
# Test 2: H1 REFUTED — one UNSOUND execution injected
# ---------------------------------------------------------------------------

@pytest.fixture(scope="module")
def h1_refuted_root(tmp_path_factory: pytest.TempPathFactory) -> Path:
    root = tmp_path_factory.mktemp("h1_refuted")
    k = MIN_RUNS_PER_CELL

    for cp in CRASH_POINTS:
        for i in range(k):
            rid = f"run-c-{cp}-{i:02d}"
            _write_run(root, rid, ARM_C, cp, q=0.0, rho=0.0, executions=_execs_c())

        for i in range(k):
            rid = f"run-n-{cp}-{i:02d}"
            execs = _execs_n_q0_rho0()
            # Inject exactly one UNSOUND in the first run, first crash point
            if i == 0 and cp == CRASH_POINTS[0]:
                execs[7] = _make_exec(
                    "e007",
                    applied_effects=1,
                    declared_ambiguous=False,
                    refuted_by_aggregate=True,  # UNSOUND: applied but refuted
                    a0="100",
                    a1="100",
                    foreign_increments_in_window=0,
                )
            _write_run(root, rid, ARM_N, cp, q=0.0, rho=0.0, executions=execs)

    return root


def test_h1_refuted(h1_refuted_root: Path) -> None:
    runs, _ = load_results(h1_refuted_root)
    result = h1_verdict(runs)
    assert result["verdict"] == "REFUTED"
    assert result["unsound_refutations"] >= 1


# ---------------------------------------------------------------------------
# Test 3: H3 REFUTED — zero UNSOUND at q=0.5
# ---------------------------------------------------------------------------

@pytest.fixture(scope="module")
def h3_refuted_root(tmp_path_factory: pytest.TempPathFactory) -> Path:
    root = tmp_path_factory.mktemp("h3_refuted")
    k = MIN_RUNS_PER_CELL

    for cp in CRASH_POINTS:
        # q=0.1: 2 UNSOUND per run (normal)
        for i in range(k):
            rid = f"run-n-q01-{cp}-{i:02d}"
            _write_run(root, rid, ARM_N, cp, q=0.1, rho=0.0,
                       executions=_execs_n_q01_rho0_mid(unsound_count=2))

        # q=0.5: 0 UNSOUND (injector failed → REFUTED)
        for i in range(k):
            rid = f"run-n-q05-{cp}-{i:02d}"
            _write_run(root, rid, ARM_N, cp, q=0.5, rho=0.0,
                       executions=_execs_n_q01_rho0_mid(unsound_count=0))

    return root


def test_h3_refuted_zero_at_q05(h3_refuted_root: Path) -> None:
    runs, _ = load_results(h3_refuted_root)
    result = h3_verdict(runs)
    assert result["verdict"] == "REFUTED"
    assert "injector" in result["reason"].lower() or "zero" in result["reason"].lower()
    assert result["count_q_0_5"] == 0


# ---------------------------------------------------------------------------
# Test 4: H2 REFUTED by clause (a)
# ---------------------------------------------------------------------------

@pytest.fixture(scope="module")
def h2_clause_a_root(tmp_path_factory: pytest.TempPathFactory) -> Path:
    root = tmp_path_factory.mktemp("h2_clause_a")
    k = MIN_RUNS_PER_CELL

    for cp in CRASH_POINTS:
        for i in range(k):
            rid = f"run-c-{cp}-{i:02d}"
            _write_run(root, rid, ARM_C, cp, q=0.0, rho=0.0, executions=_execs_c())

        for i in range(k):
            rid = f"run-n-{cp}-{i:02d}"
            execs = _execs_n_q0_rho0()
            # At after_intent_before_barrier: inject one ambiguous exec with
            # applied=0 and foreign_increments_in_window=0 (clause a violation)
            if cp == "after_intent_before_barrier" and i == 0:
                execs[0] = _make_exec(
                    "e000",
                    applied_effects=0,
                    declared_ambiguous=True,   # should have been refuted, but wasn't
                    refuted_by_aggregate=False,
                    a0="100",
                    a1="100",
                    foreign_increments_in_window=0,
                )
            _write_run(root, rid, ARM_N, cp, q=0.0, rho=0.0, executions=execs)

    return root


def test_h2_refuted_clause_a(h2_clause_a_root: Path) -> None:
    runs, _ = load_results(h2_clause_a_root)
    result = h2_verdict(runs, resamples=500, seed=DEFAULT_BOOTSTRAP_SEED)
    assert result["verdict"] == "REFUTED"
    assert result["clause_a_violated"] is True
    assert len(result["clause_a_violations"]) >= 1
    assert result["clause_a_violations"][0]["crash_point"] == "after_intent_before_barrier"


# ---------------------------------------------------------------------------
# Test 5: INCONCLUSIVE — only 3 runs per cell
# ---------------------------------------------------------------------------

@pytest.fixture(scope="module")
def inconclusive_root(tmp_path_factory: pytest.TempPathFactory) -> Path:
    root = tmp_path_factory.mktemp("inconclusive")
    for cp in CRASH_POINTS:
        for i in range(3):  # only 3 runs (< MIN_RUNS_PER_CELL = 15)
            _write_run(root, f"run-c-{cp}-{i}", ARM_C, cp, q=0.0, rho=0.0, executions=_execs_c())
            _write_run(root, f"run-n-{cp}-{i}", ARM_N, cp, q=0.0, rho=0.0, executions=_execs_n_q0_rho0())
    return root


def test_inconclusive_h1(inconclusive_root: Path) -> None:
    runs, _ = load_results(inconclusive_root)
    report = analyse(runs, resamples=200, seed=DEFAULT_BOOTSTRAP_SEED)
    assert report["h1"]["verdict"] == "INCONCLUSIVE"


def test_inconclusive_h2(inconclusive_root: Path) -> None:
    runs, _ = load_results(inconclusive_root)
    report = analyse(runs, resamples=200, seed=DEFAULT_BOOTSTRAP_SEED)
    assert report["h2"]["verdict"] == "INCONCLUSIVE"


def test_inconclusive_h3(inconclusive_root: Path) -> None:
    runs, _ = load_results(inconclusive_root)
    # No q>0 data at all → INCONCLUSIVE
    report = analyse(runs, resamples=200, seed=DEFAULT_BOOTSTRAP_SEED)
    assert report["h3"]["verdict"] == "INCONCLUSIVE"


# ---------------------------------------------------------------------------
# Test 6: Input refusals
# ---------------------------------------------------------------------------

def _base_run(run_id: str = "r1") -> dict[str, Any]:
    return {
        "schema": _SCHEMA,
        "run_id": run_id,
        "arm": ARM_N,
        "crash_point": "mid_dispatch",
        "stale_read_probability": 0.0,
        "foreign_writer_rate": 0.0,
        "foreign_increments_delivered": 0,
        "foreign_hook_failures": 0,
        "foreign_delivery_agrees": True,
        "executions": [
            _make_exec("e001", applied_effects=0, declared_ambiguous=False,
                       refuted_by_aggregate=True, a0="100", a1="100",
                       foreign_increments_in_window=0)
        ],
    }


def _write_bad_run(root: Path, run_id: str, n1_data: dict[str, Any]) -> None:
    rd = root / run_id
    rd.mkdir(parents=True, exist_ok=True)
    (rd / "summary.json").write_text(json.dumps({"n1": n1_data}), encoding="utf-8")


def test_refusal_duplicate_run_id(tmp_path: Path) -> None:
    _write_bad_run(tmp_path, "run-a", _base_run("dup-id"))
    _write_bad_run(tmp_path, "run-b", _base_run("dup-id"))
    with pytest.raises(InputError, match="duplicate run_id"):
        load_results(tmp_path)


def test_refusal_inconsistent_refutation(tmp_path: Path) -> None:
    data = _base_run()
    ex = data["executions"][0]
    ex["refuted_by_aggregate"] = True
    ex["applied_effects"] = 1
    ex["refutation"] = "SOUND"  # should be UNSOUND
    _write_bad_run(tmp_path, "run-x", data)
    with pytest.raises(InputError, match="refutation"):
        load_results(tmp_path)


def test_refusal_float_a0(tmp_path: Path) -> None:
    data = _base_run()
    ex = data["executions"][0]
    ex["a0"] = 100.0   # float, not a decimal string
    _write_bad_run(tmp_path, "run-x", data)
    with pytest.raises(InputError, match="decimal string"):
        load_results(tmp_path)


def test_refusal_unknown_arm(tmp_path: Path) -> None:
    data = _base_run()
    data["arm"] = "AUTHORITATIVE_READBACK"
    _write_bad_run(tmp_path, "run-x", data)
    with pytest.raises(InputError, match="unknown arm"):
        load_results(tmp_path)


def test_refusal_missing_key(tmp_path: Path) -> None:
    data = _base_run()
    del data["crash_point"]
    _write_bad_run(tmp_path, "run-x", data)
    with pytest.raises(InputError, match="missing keys"):
        load_results(tmp_path)


def test_refusal_empty_root(tmp_path: Path) -> None:
    with pytest.raises(InputError, match="no valid runs"):
        load_results(tmp_path)


def test_refusal_unknown_crash_point(tmp_path: Path) -> None:
    data = _base_run()
    data["crash_point"] = "not_a_real_crash_point"
    _write_bad_run(tmp_path, "run-x", data)
    with pytest.raises(InputError, match="unknown crash_point"):
        load_results(tmp_path)


def test_refusal_wrong_schema(tmp_path: Path) -> None:
    data = _base_run()
    data["schema"] = "aep.n1-run/0"
    _write_bad_run(tmp_path, "run-x", data)
    with pytest.raises(InputError, match="schema"):
        load_results(tmp_path)


# ---------------------------------------------------------------------------
# Test 7: Directories without 'n1' key are skipped and counted
# ---------------------------------------------------------------------------

def test_skip_dirs_without_n1_key(tmp_path: Path) -> None:
    # Three dirs without n1, one with
    for name in ("no-n1-a", "no-n1-b", "no-n1-c"):
        d = tmp_path / name
        d.mkdir()
        (d / "summary.json").write_text('{"other": 1}', encoding="utf-8")
    # One valid run
    _write_bad_run(tmp_path, "valid-run", _base_run("valid-1"))
    runs, skipped = load_results(tmp_path)
    assert len(runs) == 1
    assert skipped == 3


def test_skip_dirs_without_summary(tmp_path: Path) -> None:
    # A dir with no summary.json at all
    (tmp_path / "nosummary").mkdir()
    _write_bad_run(tmp_path, "valid-run", _base_run("v2"))
    runs, skipped = load_results(tmp_path)
    assert len(runs) == 1
    assert skipped == 1


# ---------------------------------------------------------------------------
# Test 8: main() return codes and --json
# ---------------------------------------------------------------------------

def test_main_returns_2_on_bad_input(tmp_path: Path) -> None:
    # Empty root → InputError → exit code 2
    assert main(["--results-root", str(tmp_path)]) == 2


def test_main_returns_0_on_good_input(tmp_path: Path) -> None:
    _write_bad_run(tmp_path, "run-ok", _base_run("ok-1"))
    assert main(["--results-root", str(tmp_path), "--resamples", "100"]) == 0


def test_main_json_writes_parseable_file(tmp_path: Path) -> None:
    root = tmp_path / "results"
    root.mkdir()
    _write_bad_run(root, "run-ok", _base_run("ok-2"))
    out = tmp_path / "report.json"
    code = main(["--results-root", str(root), "--resamples", "50", "--json", str(out)])
    assert code == 0
    assert out.exists()
    data = json.loads(out.read_text(encoding="utf-8"))
    assert "h1" in data
    assert "h2" in data
    assert "h3" in data
    assert "per_cell" in data


# ---------------------------------------------------------------------------
# Test 9: Bootstrap is deterministic for a fixed seed
# ---------------------------------------------------------------------------

def test_bootstrap_deterministic(tmp_path: Path) -> None:
    root = tmp_path / "det"
    root.mkdir()
    for cp in CRASH_POINTS:
        for i in range(5):
            _write_run(root, f"r-c-{cp}-{i}", ARM_C, cp, q=0.0, rho=0.0, executions=_execs_c())
            _write_run(root, f"r-n-{cp}-{i}", ARM_N, cp, q=0.0, rho=0.0, executions=_execs_n_q0_rho0())
    runs, _ = load_results(root)
    r1 = analyse(runs, resamples=500, seed=42)
    r2 = analyse(runs, resamples=500, seed=42)
    assert r1["h2"]["removed_share"] == r2["h2"]["removed_share"]


# ---------------------------------------------------------------------------
# Test 10: Degenerate CI — all runs identical gives [point, point]
# ---------------------------------------------------------------------------

def test_degenerate_ci_all_runs_identical(tmp_path: Path) -> None:
    """When every run in a stratum gives the same rate, the CI is degenerate."""
    root = tmp_path / "degen"
    root.mkdir()
    # 5 runs all with 10/10 ambiguous in arm C, single crash point
    cp = "after_intent_before_barrier"
    execs_all_ambig = [
        _make_exec(f"e{i:03d}", applied_effects=0, declared_ambiguous=True)
        for i in range(10)
    ]
    for i in range(5):
        _write_run(root, f"run-c-{i}", ARM_C, cp, q=0.0, rho=0.0, executions=execs_all_ambig)
        _write_run(root, f"run-n-{i}", ARM_N, cp, q=0.0, rho=0.0,
                   executions=_execs_n_q0_rho0())

    runs, _ = load_results(root)
    report = analyse(runs, resamples=1000, seed=DEFAULT_BOOTSTRAP_SEED)
    # Find the C cell for this crash point
    c_cell = next(
        c for c in report["per_cell"]
        if c["arm"] == ARM_C and c["crash_point"] == cp and abs(c["q"]) < 1e-9
    )
    # Removable: all 10/10 declared ambiguous and applied=0 → rate=1.0 always
    assert c_cell["removable"]["ci_low"] == pytest.approx(1.0)
    assert c_cell["removable"]["ci_high"] == pytest.approx(1.0)


# ---------------------------------------------------------------------------
# Test 11: H2' bound value — hand-checkable numerical check
# ---------------------------------------------------------------------------

def test_h2_prime_bound_factor() -> None:
    """W_EFFECTIVE_MIN_SECONDS=18.0 and rho=1/30 gives exp(-(1/30)*18) ≈ 0.5488.

    The effective window is W_MIN_SECONDS - MAX_TICK_PERIOD_SECONDS = 20.0 - 2.0 = 18.0 s.
    The tick period allowance of 2.0 s is deliberately conservative: the phase-58
    smoke measured 1.02-1.15 s, but 2.0 s was chosen before data to ensure the
    bound never rests on the nominal 1 s tick.
    """
    assert W_MIN_SECONDS == 20.0
    assert MAX_TICK_PERIOD_SECONDS == 2.0
    assert W_EFFECTIVE_MIN_SECONDS == 18.0
    factor = math.exp(-(1 / 30) * W_EFFECTIVE_MIN_SECONDS)
    assert abs(factor - 0.5488) < 1e-4


# ---------------------------------------------------------------------------
# Test 12: H2' REFUTED by clause (a)
#
# Arm C at rho>0: all executions declared ambiguous AND applied=0 (removable_C≈1).
# Arm N at rho>0: all executions SOUND refuted (N_ambig=0).
# → removed_share = C_ambig(1.0) - N_ambig(0.0) = 1.0.
# bound = removable_C.ci_high * exp(-(1/30)*W_EFFECTIVE_MIN_SECONDS)
#       ≈ 1.0 * exp(-(1/30)*18) ≈ 0.5488.
# removed_share.ci_low ≈ 1.0 > 0.5488 → clause (a) REFUTED.
# ---------------------------------------------------------------------------

@pytest.fixture(scope="module")
def h2_prime_refuted_clause_a_root(tmp_path_factory: pytest.TempPathFactory) -> Path:
    root = tmp_path_factory.mktemp("h2p_ref_a")
    k = MIN_RUNS_PER_CELL
    rho = 1 / 30

    # rho=0 baseline required by h2_prime_verdict
    for cp in CRASH_POINTS:
        for i in range(k):
            _write_run(root, f"r-c0-{cp}-{i}", ARM_C, cp, q=0.0, rho=0.0,
                       executions=_execs_c())
        for i in range(k):
            _write_run(root, f"r-n0-{cp}-{i}", ARM_N, cp, q=0.0, rho=0.0,
                       executions=_execs_n_q0_rho0())

    # Arm C at rho>0: all ambiguous, all applied=0 (removable_C ≈ 1.0)
    execs_c_all_removable = [
        _make_exec(f"e{i:03d}", applied_effects=0, declared_ambiguous=True,
                   a0=None, a1=None, foreign_increments_in_window=None)
        for i in range(10)
    ]
    # Arm N at rho>0: all SOUND refuted (applied=0, refuted) → N_ambig = 0.0
    execs_n_all_sound = [
        _make_exec(f"e{i:03d}", applied_effects=0, declared_ambiguous=False,
                   refuted_by_aggregate=True, a0="100", a1="100",
                   a0_read_wall_ms=1000, a1_read_wall_ms=32000,
                   foreign_increments_in_window=0)
        for i in range(10)
    ]
    for cp in CRASH_POINTS:
        for i in range(k):
            _write_run(root, f"r-crho-{cp}-{i}", ARM_C, cp, q=0.0, rho=rho,
                       executions=execs_c_all_removable,
                       foreign_increments_delivered=k)
        for i in range(k):
            _write_run(root, f"r-nrho-{cp}-{i}", ARM_N, cp, q=0.0, rho=rho,
                       executions=execs_n_all_sound,
                       foreign_increments_delivered=k)

    return root


def test_h2_prime_refuted_clause_a(
    h2_prime_refuted_clause_a_root: Path,
) -> None:
    """H2' REFUTED: removed_share CI-low exceeds the physical bound (clause a).

    With removable_C ≈ 1.0 and rho=1/30 the bound is ≈ 0.5488
    (exp(-(1/30)*W_EFFECTIVE_MIN_SECONDS) = exp(-(1/30)*18)) yet
    removed_share ≈ 1.0 (arm N refutes everything despite foreign writes).
    1.0 > 0.5488, so clause (a) fires and H2' is REFUTED.
    """
    runs, _ = load_results(h2_prime_refuted_clause_a_root)
    report = analyse(runs, resamples=500, seed=DEFAULT_BOOTSTRAP_SEED)
    h2p = report["h2_prime"]
    assert h2p["verdict"] == "REFUTED"
    rho_entries = [e for e in h2p["per_rho"] if e["rho"] > 0]
    assert len(rho_entries) > 0
    for entry in rho_entries:
        # Every entry in this fixture has full data (no missing arm)
        assert entry["removed_share_rho"] is not None
        assert entry["bound"] is not None
        # The bound must reflect W_EFFECTIVE_MIN_SECONDS (removable_C=1.0 → bound≈0.5488)
        assert entry["bound"] == pytest.approx(
            math.exp(-(entry["rho"]) * W_EFFECTIVE_MIN_SECONDS), rel=0.05
        )
    assert any(e["clause_a_refuted"] for e in rho_entries)
