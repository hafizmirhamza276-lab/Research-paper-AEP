"""Phase 71 (ICML-5c): the macros the phase-70 report requested.

Pinned, as phase 69 pinned the first 37:

* **Agreement with the authoritative report line, without typing a value.**
  Each macro's value must appear in the line that reports it. The test locates
  the line by an anchor phrase and reads the value from the generator.
* **Refusal instead of guessing.** Every cross-check the generator makes can
  fail: each refusal test breaks one input in a scratch copy.
* **A changed source changes the macro**, and the committed file is what the
  generator writes.
"""

from __future__ import annotations

import csv
import json
import re
from pathlib import Path

import pytest

from scripts.paper_tables import (
    ARCHIVE_BUILD,
    ARCHIVE_VERIFY,
    CAPABILITY_SOURCE,
    MATRIX_EXECUTIONS,
    MATRIX_PLAN_DUMP,
    N1_ANALYSIS,
    N1_PROGRESS,
    ROOT,
    TLA_CONFIGS,
    TLA_REPORT,
    TLA_TRACE_HEADING,
    emit_n1_numbers,
    icml_macros,
    n1_macros,
)

REPORTS = ROOT / "reports"
P61 = REPORTS / "phase-report-61-n1-results-2026-12-16.md"
P53 = REPORTS / "phase-report-53-abd-immediate-2026-09-24.md"
P35 = REPORTS / "phase-report-35-archive-extend-2026-09-15.md"
P39 = REPORTS / "phase-report-39-clean-clone-2026-09-15.md"
ARTIFACT = ROOT / "ARTIFACT.md"


def _n1(**overrides: Path) -> dict[str, str]:
    args = {
        "analysis_path": N1_ANALYSIS,
        "progress_path": N1_PROGRESS,
        "configs": TLA_CONFIGS,
        "tla_report": TLA_REPORT,
        "capability_source": CAPABILITY_SOURCE,
    }
    args.update(overrides)
    return {name: value for name, value, *_ in n1_macros(**args)}


def _icml(**overrides: Path) -> dict[str, str]:
    args = {
        "plan_dump": MATRIX_PLAN_DUMP,
        "archive_build": ARCHIVE_BUILD,
        "archive_verify": ARCHIVE_VERIFY,
        "matrix_executions": MATRIX_EXECUTIONS,
    }
    args.update(overrides)
    return {name: value for name, value, *_ in icml_macros(**args)}


def _plain(value: str) -> str:
    r"""As the reports print it: ``1\,068`` -> ``1 068``, ``\ensuremath{-}`` -> ``−``."""
    return value.replace(r"\,", " ").replace(r"\ensuremath{-}", "−")


def _line(path: Path, anchor: str) -> str:
    hits = [line for line in path.read_text(encoding="utf-8").splitlines()
            if anchor in line]
    assert hits, f"no line containing {anchor!r} in {path.name}"
    return hits[0]


def _has(value: str, line: str) -> bool:
    return re.search(rf"(?<![\d.]){re.escape(value)}(?![\d])", line) is not None


#: (macro, report, anchor). Anchors locate the authoritative line; they are
#: not values.
N1_ANCHORS = [
    ("NegOnlyStaleLow", P61, "count(q = 0.5) ="),
    ("NegOnlyStaleHigh", P61, "count(q = 0.5) ="),
    ("NegOnlyForeignRate", P61, "**H2′ (ρ ="),
    ("NegOnlyRunsPerCell", P61, "`MANIFEST.csv` has 72 cells with"),
    ("NegOnlyExecsPerRun", P61, "executions per run. One host."),
    ("NegOnlyHTwoPrimeDelta", P61, "Clause (b): removed_share(ρ) −"),
    ("NegOnlyHTwoPrimeDeltaLow", P61, "Clause (b): removed_share(ρ) −"),
    ("NegOnlyHTwoPrimeDeltaHigh", P61, "Clause (b): removed_share(ρ) −"),
]
ICML_ANCHORS = [
    ("MatrixPlanRuns", ARTIFACT, "The full plan is"),
    ("MatrixPlanWallHours", ARTIFACT, "The full plan is"),
    ("BfourbDeferredNoDispatchApplied", P53, "(B4b alone)"),
    ("BfourbDeferredExecutions", P53, "(B4b alone)"),
    ("ArchiveOneRoots", P35, "2026-09-03             "),
    ("ArchiveOneRunDirs", P35, "2026-09-03             "),
    ("ArchiveOneFiles", P35, "2026-09-03             "),
    ("ArchiveReanalysisIdentical", P39, "IDENTICAL-after-normalisation"),
    ("ArchiveReanalysisNormalised", P39, "IDENTICAL-after-normalisation"),
]


@pytest.mark.parametrize(("macro", "report", "anchor"), N1_ANCHORS)
def test_n1_design_values_match_their_report_line(macro, report, anchor) -> None:
    value, line = _plain(_n1()[macro]), _line(report, anchor)
    assert _has(value, line), f"\\{macro} = {value!r} not in {line!r}"


@pytest.mark.parametrize(("macro", "report", "anchor"), ICML_ANCHORS)
def test_icml_values_match_their_report_line(macro, report, anchor) -> None:
    value, line = _plain(_icml()[macro]), _line(report, anchor)
    assert _has(value, line), f"\\{macro} = {value!r} not in {line!r}"


@pytest.mark.parametrize(("macro", "config"), [
    ("TlcStepsUntruthfulDup", "untruthful-endpoint-duplicate"),
    ("TlcStepsNoReconcileDelay", "no-reconcile-delay"),
    ("TlcStepsOperator", "operator"),
])
def test_tlc_lengths_count_the_states_of_the_stored_trace(macro, config) -> None:
    line = _line(TLA_REPORT, f"{config} (")
    assert int(_n1()[macro]) == line.count("→") + 1


def test_the_plan_hours_are_the_printed_estimate_rounded() -> None:
    line = _line(MATRIX_PLAN_DUMP, "estimated wall time")
    printed = float(line.split()[3])
    assert int(_icml()["MatrixPlanWallHours"]) == round(printed)


def test_the_committed_file_is_what_the_generator_writes(tmp_path: Path) -> None:
    emit_n1_numbers(tmp_path)
    first = (tmp_path / "numbers-n1.tex").read_bytes()
    emit_n1_numbers(tmp_path)
    assert (tmp_path / "numbers-n1.tex").read_bytes() == first
    assert (ROOT / "paper" / "generated" / "numbers-n1.tex").read_bytes() == first
    text = first.decode("utf-8")
    for name in list(_icml()) + [m for m, *_ in N1_ANCHORS]:
        assert f"\\newcommand{{\\{name}}}" in text


# --- scratch sources: a change shows, a contradiction refuses -----------------


def _json(tmp_path: Path, source: Path, mutate) -> Path:
    payload = json.loads(source.read_text(encoding="utf-8"))
    mutate(payload)
    path = tmp_path / source.name
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


def _text(tmp_path: Path, source: Path, old: str, new: str) -> Path:
    text = source.read_text(encoding="utf-8")
    assert text.count(old) == 1, old
    path = tmp_path / source.name
    path.write_text(text.replace(old, new), encoding="utf-8")
    return path


def _bfourb_scratch(tmp_path: Path, mutate_row) -> Path:
    with MATRIX_EXECUTIONS.open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        fields, rows = reader.fieldnames, list(reader)
    for row in rows:
        if (row["system"] == "B4B_DURABLE_WORKFLOW_AT_MOST_ONCE"
                and row["crash_point"] == "after_barrier_before_dispatch"
                and row["dispatch_attempts"] == "0"
                and int(row["applied_effects"]) > 0):
            mutate_row(row)
            break
    path = tmp_path / "per-execution.csv"
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    return path


def test_a_changed_b4b_row_changes_the_macro(tmp_path: Path) -> None:
    before = _icml()["BfourbDeferredNoDispatchApplied"]
    path = _bfourb_scratch(tmp_path, lambda r: r.update(dispatch_attempts="1"))
    after = _icml(matrix_executions=path)["BfourbDeferredNoDispatchApplied"]
    assert int(after) == int(before) - 1


def test_a_changed_plan_changes_the_macro_or_refuses(tmp_path: Path) -> None:
    line = _line(MATRIX_PLAN_DUMP, "estimated wall time")
    seconds = re.search(r"\((\d+\.\d+) s\)", line)[1]
    hours = line.split()[3]
    new_seconds = float(seconds) + 2 * 3600
    path = _text(tmp_path, MATRIX_PLAN_DUMP, line,
                 line.replace(f"({seconds} s)", f"({new_seconds} s)")
                 .replace(f"{hours} h", f"{new_seconds / 3600:.2f} h"))
    assert int(_icml(plan_dump=path)["MatrixPlanWallHours"]) == round(
        new_seconds / 3600)
    runs_line = _line(MATRIX_PLAN_DUMP, "runs planned")
    runs = runs_line.split()[-1]
    broken = _text(tmp_path, MATRIX_PLAN_DUMP, runs_line,
                   runs_line.replace(runs, str(int(runs) + 1)))
    with pytest.raises(SystemExit, match="per-tier"):
        _icml(plan_dump=broken)


def test_a_changed_archive_count_changes_the_macro(tmp_path: Path) -> None:
    def drop_root(d):
        d["roots"] = d["roots"][:-1]
    path = _json(tmp_path, ARCHIVE_BUILD, drop_root)
    assert int(_icml(archive_build=path)["ArchiveOneRoots"]) == int(
        _icml()["ArchiveOneRoots"]) - 1


def test_refuses_when_the_manifest_check_disagrees(tmp_path: Path) -> None:
    def bump(d):
        d["manifest_entries"] = int(d["manifest_entries"]) + 1
    with pytest.raises(SystemExit, match="manifest"):
        _icml(archive_build=_json(tmp_path, ARCHIVE_BUILD, bump))


def test_refuses_when_reanalysis_totals_disagree(tmp_path: Path) -> None:
    def bump(d):
        d["totals"]["identical"] = int(d["totals"]["identical"]) + 1
    with pytest.raises(SystemExit, match="totals.identical"):
        _icml(archive_verify=_json(tmp_path, ARCHIVE_VERIFY, bump))


def test_refuses_when_the_stored_difference_disagrees(tmp_path: Path) -> None:
    def bump(d):
        d["h2_prime"]["per_rho"][0]["diff_rho_minus_0"]["point"] += 0.01
    with pytest.raises(SystemExit, match="diff_rho_minus_0.point"):
        _n1(analysis_path=_json(tmp_path, N1_ANALYSIS, bump))


def test_a_changed_share_changes_the_computed_difference(tmp_path: Path) -> None:
    def shift(d):
        rho = d["h2_prime"]["per_rho"][0]
        rho["removed_share_rho"]["point"] -= 0.01
        rho["diff_rho_minus_0"]["point"] -= 0.01
    got = _n1(analysis_path=_json(tmp_path, N1_ANALYSIS, shift))
    assert got["NegOnlyHTwoPrimeDelta"] != _n1()["NegOnlyHTwoPrimeDelta"]


def test_refuses_when_a_cell_ran_at_another_q(tmp_path: Path) -> None:
    lines = N1_PROGRESS.read_text(encoding="utf-8").splitlines()
    first = json.loads(lines[0])
    first["stale_read_probability"] = 0.3
    path = tmp_path / N1_PROGRESS.name
    path.write_text("\n".join([json.dumps(first)] + lines[1:]) + "\n",
                    encoding="utf-8")
    with pytest.raises(SystemExit, match="stale_read_probability"):
        _n1(progress_path=path)


def test_refuses_a_trace_whose_property_contradicts_the_expect_header(
    tmp_path: Path,
) -> None:
    line = _line(TLA_REPORT, "operator (Invariant NoLostEffect)")
    path = _text(tmp_path, TLA_REPORT, line,
                 line.replace("NoLostEffect", "NoUndetectedDuplicate", 1))
    with pytest.raises(SystemExit, match="EXPECT header"):
        _n1(tla_report=path)


def test_a_longer_stored_trace_changes_the_length(tmp_path: Path) -> None:
    line = _line(TLA_REPORT, "operator (Invariant NoLostEffect)")
    path = _text(tmp_path, TLA_REPORT, line, line + " → Restart")
    assert int(_n1(tla_report=path)["TlcStepsOperator"]) == int(
        _n1()["TlcStepsOperator"]) + 1


def test_refuses_a_missing_trace_block(tmp_path: Path) -> None:
    path = _text(tmp_path, TLA_REPORT, TLA_TRACE_HEADING, "Some other heading")
    with pytest.raises(SystemExit, match="want exactly 1"):
        _n1(tla_report=path)
