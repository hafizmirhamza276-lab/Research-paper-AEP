"""Phase 94: the false-success count, its cross-checks and its macros.

A count that comes out zero proves nothing unless it can come out otherwise, so
each source is also given one false success and must report it.
"""

from __future__ import annotations

import csv
import json
import re
import shutil
from pathlib import Path

import pytest

from scripts import count_false_success as count
from scripts.paper_tables import FALSE_SUCCESS, false_success_macros

ROOT = Path(__file__).resolve().parents[1]
#: Phase 109. FALSE_SUCCESS lists the sessions that existed in phase 94, and frozen
#: files are not rewritten. This one is the same count with the sessions of phases 107
#: and 112.
#: The review supplement does not ship it; the marks below skip its two tests there.
RECOUNT = ROOT / "reports" / "raw" / "phase114-false-success-2026-12-31.json"
needs_runs = pytest.mark.skipif(
    not any(count.NEGATIVE_ONLY.glob("*/summary.json")),
    reason="the frozen run directories are absent")
needs_engine = pytest.mark.skipif(not count.ENGINE.is_dir(),
                                  reason="the engine session is absent")


@pytest.fixture()
def stored() -> dict:
    return json.loads(FALSE_SUCCESS.read_text(encoding="utf-8"))


@needs_runs
@needs_engine
def test_the_stored_counts_are_what_the_data_give() -> None:
    assert count.count_all() == json.loads(RECOUNT.read_text(encoding="utf-8"))


@needs_engine
def test_the_recount_changes_no_number_of_the_paper(stored) -> None:
    newer = json.loads(RECOUNT.read_text(encoding="utf-8"))
    added = [s for s in newer["sessions"] if s not in stored["sessions"]]
    assert [s for s in newer["sessions"] if s not in added] == stored["sessions"]
    assert added and all(s["false_success"] == 0 for s in added)
    assert {k: v for k, v in newer.items() if k != "sessions"} == {
        k: v for k, v in stored.items() if k != "sessions"}
    assert [m[:2] for m in false_success_macros(counts_path=RECOUNT)] == [
        m[:2] for m in false_success_macros()]


def _matrix_with_one_false_success(tmp_path: Path) -> Path:
    rows = count.read_csv(count.MATRIX)
    row = next(r for r in rows if r["outcome_class"] == count.APPLIED
               and r["system"] == "AEP_FULL"
               and r["regime"] in ("(session-3)", "crashed"))
    row["applied_effects"] = "0"
    path = tmp_path / "per-execution.csv"
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    return path


def test_a_false_success_in_the_matrix_is_counted(tmp_path: Path) -> None:
    assert sum(c["false_success"] for c in count.count_matrix(count.MATRIX)) == 0
    changed = count.count_matrix(_matrix_with_one_false_success(tmp_path))
    assert [c["system"] for c in changed if c["false_success"]] == ["AEP_FULL"]


@needs_engine
def test_an_accepted_503_is_what_the_engine_count_is_made_of(
    stored, tmp_path: Path
) -> None:
    assert sum(c["false_success"] for c in stored["engine"]) == 37
    source = next(p.parent for p in sorted(count.ENGINE.glob("*/summary.json"))
                  if count._asserted(json.loads(p.read_text("utf-8"))))
    copy = tmp_path / source.name
    copy.mkdir()
    for name in ("summary.json", "trace.jsonl"):
        shutil.copy(source / name, copy / name)
    assert count.count_engine(tmp_path)[0]["runs_with_more_false_than_503"] == 0
    trace = copy / "trace.jsonl"
    trace.write_text(trace.read_text("utf-8").replace(
        '"status": 503', '"status": 200'), encoding="utf-8")
    assert count.count_engine(tmp_path)[0]["runs_with_more_false_than_503"] == 1


def test_an_empty_root_is_refused(tmp_path: Path) -> None:
    with pytest.raises(count.InputError):
        count.count_negative_only(tmp_path)


def test_the_generator_recounts_the_matrix(tmp_path: Path) -> None:
    with pytest.raises(SystemExit, match="differ from the CSV"):
        false_success_macros(
            matrix_executions=_matrix_with_one_false_success(tmp_path))


@pytest.mark.parametrize(("change", "complaint"), [
    (lambda d: d["sessions"][0].update(false_success=1), "other per-execution"),
    (lambda d: d["negative_only"].update(executions=1), "negative-only totals"),
    (lambda d: d["engine"][0].update(runs_with_more_false_than_503=1),
     "accepted 503"),
    (lambda d: d.update(schema="other"), "unknown schema"),
])
def test_the_generator_refuses_counts_the_prose_contradicts(
    stored, tmp_path: Path, change, complaint
) -> None:
    change(stored)
    path = tmp_path / "counts.json"
    path.write_text(json.dumps(stored), encoding="utf-8")
    with pytest.raises(SystemExit, match=complaint):
        false_success_macros(counts_path=path)


def test_the_table_rows_add_up_to_the_totals(stored) -> None:
    macros = {name: value for name, value, *_ in false_success_macros()}
    cells = re.findall(r"(\d+)/(\d+)", macros["FalseSuccessRows"])
    assert sum(int(n) for n, _ in cells) == sum(
        c["false_success"] for group in ("matrix", "engine")
        for c in stored[group])
    matrix = [c for c in stored["matrix"]
              if c["regime"] in ("(session-3)", "crashed")]
    assert int(macros["FalseSuccessMatrixCells"]) == len(matrix)
    assert sum(int(d) for _, d in cells) == sum(
        c["executions"] for c in matrix + stored["engine"])
