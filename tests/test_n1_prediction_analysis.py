r"""Phase 55 (N1.1): the H2 prediction script counts what it says it counts.

Three layers, in the order docs/26 section 3 rules 13 and 14 ask for them:

1. **A known case.** A synthetic matrix whose answer is fixed by construction
   (written down here before the script ran on it): the script must reproduce
   it exactly, including the run-clustered interval in the one case where that
   interval can be worked out by hand (every run identical -> degenerate).
2. **The failing branches.** Every input the script refuses is exercised, and
   a reconciliation against a deliberately wrong second source must raise.
3. **The frozen matrix.** The literals below are transcribed from the frozen
   ``per-execution.csv`` and ``per-cell-metrics.csv`` (reports/phase-report-55),
   not snapshotted from the script's own output.
"""

from __future__ import annotations

import csv
from pathlib import Path

import pytest

from scripts.analyse_n1_prediction import (
    CRASH_POINTS,
    DEFAULT_CELL_METRICS,
    DEFAULT_PER_EXECUTION,
    InputError,
    analyse,
    main,
    reconcile,
)


def _row(run: str, point: str, n: int, *, applied: int, outcome: str, crashed: int = 1,
         system: str = "AEP_FULL", klass: str = "NO_READBACK",
         regime: str = "(session-3)") -> dict:
    return {
        "run_id": run,
        "regime": regime,
        "system": system,
        "crash_point": point,
        "response_class": klass,
        "execution_id": f"{run}-{n}",
        "outcome_class": outcome,
        "applied_effects": str(applied),
        "crashed": str(crashed),
    }


def known_matrix() -> list[dict]:
    """Two runs of 5 per crash point. Answers fixed by construction:

    * every point except ``mid_dispatch``: run A 5/5 removable, run B 5/5;
    * ``mid_dispatch``: run A 1/5 removable (1 not applied, all ambiguous),
      run B 3/5 -> 4/10;
    * ``before_intent_write``: not applied 10/10 but NO_RECORD, removable 0/10;
    * plus noise the selection must ignore: another system, another class,
      another regime, and uncrashed rows of the selected cell.
    """

    rows: list[dict] = []
    for point in CRASH_POINTS:
        for run in ("A", "B"):
            run_id = f"{point}-{run}"
            for n in range(5):
                if point == "before_intent_write":
                    rows.append(_row(run_id, point, n, applied=0, outcome="NO_RECORD"))
                elif point == "mid_dispatch":
                    zero = 1 if run == "A" else 3
                    rows.append(_row(run_id, point, n, applied=0 if n < zero else 1,
                                     outcome="DECLARED_AMBIGUOUS"))
                else:
                    rows.append(_row(run_id, point, n, applied=0,
                                     outcome="DECLARED_AMBIGUOUS"))
    rows.append(_row("noise-sys", "mid_dispatch", 0, applied=0,
                     outcome="DECLARED_AMBIGUOUS", system="B3_INTENT_NO_BARRIER"))
    rows.append(_row("noise-cls", "mid_dispatch", 0, applied=0,
                     outcome="DECLARED_AMBIGUOUS", klass="AUTHORITATIVE_READBACK"))
    rows.append(_row("noise-reg", "mid_dispatch", 0, applied=0,
                     outcome="DECLARED_AMBIGUOUS", regime="redis-kill-preack"))
    rows.append(_row("mid_dispatch-A", "mid_dispatch", 99, applied=0,
                     outcome="DECLARED_AMBIGUOUS", crashed=0))
    return rows


# ---------------------------------------------------------------------------
# 1. The known case
# ---------------------------------------------------------------------------


def test_known_case_counts():
    report = analyse(known_matrix(), resamples=2000)
    cells = report["per_crash_point"]
    assert report["selection"]["crashed_executions"] == 60
    assert report["selection"]["runs"] == 12
    assert (cells["mid_dispatch"]["removable"]["successes"],
            cells["mid_dispatch"]["removable"]["total"]) == (4, 10)
    assert cells["mid_dispatch"]["ambiguous"]["successes"] == 10
    assert cells["before_intent_write"]["not_applied"]["successes"] == 10
    assert cells["before_intent_write"]["removable"]["successes"] == 0
    for point in ("after_intent_before_barrier", "after_barrier_before_dispatch",
                  "after_response_before_resolution", "after_resolution_before_barrier"):
        assert cells[point]["removable"]["successes"] == 10
    pooled = report["pooled_over_crash_points"]["removable"]
    assert (pooled["successes"], pooled["total"]) == (44, 60)


def test_known_case_intervals_are_run_clustered():
    cells = analyse(known_matrix(), resamples=2000)["per_crash_point"]
    # Identical runs: every resample is 1.0, so the interval is degenerate.
    whole = cells["after_barrier_before_dispatch"]["removable"]
    assert (whole["ci_low"], whole["ci_high"]) == (1.0, 1.0)
    # Two runs at 1/5 and 3/5: a run resample can only give 0.2, 0.4 or 0.6.
    mid = cells["mid_dispatch"]["removable"]
    assert mid["point"] == pytest.approx(0.4)
    assert (mid["ci_low"], mid["ci_high"]) == (pytest.approx(0.2), pytest.approx(0.6))


# ---------------------------------------------------------------------------
# 2. The failing branches
# ---------------------------------------------------------------------------


def test_rejects_empty_input():
    with pytest.raises(InputError, match="no rows"):
        analyse([])


def test_rejects_missing_column():
    rows = known_matrix()
    for row in rows:
        del row["applied_effects"]
    with pytest.raises(InputError, match="required columns"):
        analyse(rows)


def test_rejects_duplicate_execution():
    rows = known_matrix()
    rows.append(dict(rows[0]))
    with pytest.raises(InputError, match="appears twice"):
        analyse(rows)


def test_rejects_run_spanning_two_crash_points():
    rows = known_matrix()
    rows[0] = {**rows[0], "crash_point": "mid_dispatch"}
    with pytest.raises(InputError, match="spans crash points"):
        analyse(rows)


def test_rejects_non_integer_effect_count():
    rows = known_matrix()
    rows[0] = {**rows[0], "applied_effects": ""}
    with pytest.raises(InputError, match="not an integer"):
        analyse(rows)


def test_rejects_unknown_crash_point():
    rows = known_matrix()
    rows[0] = {**rows[0], "crash_point": "mid_disptach"}
    with pytest.raises(InputError, match="unknown crash point"):
        analyse(rows)


def test_rejects_selection_with_no_rows():
    with pytest.raises(InputError, match="no rows for system"):
        analyse(known_matrix(), system="NO_SUCH_SYSTEM")


def test_rejects_missing_crash_point():
    rows = [row for row in known_matrix() if row["crash_point"] != "mid_dispatch"
            or row["system"] != "AEP_FULL"]
    with pytest.raises(InputError, match="no crashed rows"):
        analyse(rows)


def test_reconciliation_rejects_a_disagreeing_second_source():
    report = analyse(known_matrix(), resamples=200)
    metrics = [
        {"metric": "known_ambiguity_rate", "system": "AEP_FULL",
         "response_class": "NO_READBACK", "regime": "(session-3)",
         "crash_point": point,
         "successes": str(0 if point == "before_intent_write" else 10),
         "total": "10"}
        for point in CRASH_POINTS
    ]
    assert set(reconcile(report, metrics)) == set(CRASH_POINTS)
    metrics[3] = {**metrics[3], "successes": "9"}
    with pytest.raises(InputError, match="!= per-cell-metrics"):
        reconcile(report, metrics)


def test_main_exits_nonzero_on_bad_input(tmp_path: Path, capsys):
    bad = tmp_path / "bad.csv"
    bad.write_text("run_id,system\nx,AEP_FULL\n", encoding="utf-8")
    assert main(["--per-execution", str(bad)]) == 2
    assert "INPUT ERROR" in capsys.readouterr().err


# ---------------------------------------------------------------------------
# 3. The frozen matrix (literals transcribed, not snapshotted)
# ---------------------------------------------------------------------------

FROZEN_REMOVABLE = {
    "before_intent_write": (0, 30),
    "after_intent_before_barrier": (30, 30),
    "after_barrier_before_dispatch": (30, 30),
    "mid_dispatch": (2, 30),
    "after_response_before_resolution": (0, 30),
    "after_resolution_before_barrier": (3, 30),
}
FROZEN_NOT_APPLIED = {**FROZEN_REMOVABLE, "before_intent_write": (30, 30)}
FROZEN_AMBIGUOUS = {
    "before_intent_write": (0, 30),
    "after_intent_before_barrier": (30, 30),
    "after_barrier_before_dispatch": (30, 30),
    "mid_dispatch": (30, 30),
    "after_response_before_resolution": (30, 30),
    "after_resolution_before_barrier": (10, 30),
}


@pytest.fixture(scope="module")
def frozen() -> dict:
    with DEFAULT_PER_EXECUTION.open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    report = analyse(rows)
    with DEFAULT_CELL_METRICS.open(newline="", encoding="utf-8") as handle:
        report["reconciliation"] = reconcile(report, list(csv.DictReader(handle)))
    return report


@pytest.mark.parametrize("point", CRASH_POINTS)
def test_frozen_matrix_cells(frozen, point):
    cell = frozen["per_crash_point"][point]
    assert (cell["removable"]["successes"], cell["removable"]["total"]) == FROZEN_REMOVABLE[point]
    assert (cell["not_applied"]["successes"], cell["not_applied"]["total"]) == FROZEN_NOT_APPLIED[point]
    assert (cell["ambiguous"]["successes"], cell["ambiguous"]["total"]) == FROZEN_AMBIGUOUS[point]
    assert cell["removable"]["runs"] == 3


def test_known_case_has_no_latency_column():
    cells = analyse(known_matrix(), resamples=200)["per_crash_point"]
    assert cells["mid_dispatch"]["removable_recovery_latency_ms"] is None


@pytest.mark.parametrize(
    ("point", "expected"),
    [
        ("after_intent_before_barrier", {"n": 30, "min": 30205.0, "median": 31406.0, "max": 32828.0}),
        ("after_barrier_before_dispatch", {"n": 30, "min": 26293.0, "median": 29884.5, "max": 32413.0}),
    ],
)
def test_frozen_window_lengths(frozen, point, expected):
    assert frozen["per_crash_point"][point]["removable_recovery_latency_ms"] == expected


def test_frozen_matrix_pooled_and_reconciled(frozen):
    assert frozen["selection"]["crashed_executions"] == 180
    pooled = frozen["pooled_over_crash_points"]
    assert (pooled["removable"]["successes"], pooled["removable"]["total"]) == (65, 180)
    assert (pooled["ambiguous"]["successes"], pooled["ambiguous"]["total"]) == (130, 180)
    assert set(frozen["reconciliation"]) == set(CRASH_POINTS)
