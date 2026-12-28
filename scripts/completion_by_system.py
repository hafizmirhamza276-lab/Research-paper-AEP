"""How many executions each system completed, from data that already exists.

    .venv/bin/python scripts/completion_by_system.py \
        --json reports/completion-by-system-2026-12-28.json

It reads the frozen ``per-execution.csv`` files and writes nothing beside them. Every
execution falls into exactly one of :data:`FATES`, so a row always adds up to its
number of executions. Collections are never pooled with one another.

**Completed** means: the ledger holds exactly one effect and the system's own record
says that it was applied. A duplicate is not a completion, and neither is an effect
that the system does not know about.

In all of this data the harness never ran an AEP-full or B3 execution again that had
crashed before its intent was written. Phase 107's new cell does, for AEP-full.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Iterable

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from experiments.analyze import MIS_MAPPED_CRASH_POINT  # noqa: E402

RESULTS = ROOT / "experiments" / "results"
#: Name used in the output -> file. Each is read on its own.
COLLECTIONS = {
    "matrix (August)": "matrix",
    "replication (13 August)": "stage3-replication-2026-08-13",
    "crash-free, larger (10 September)": "ws5-2026-09-10/t1-p0-everysec",
    "30% crashed, larger (10 September)": "ws5-2026-09-10/t2-p30",
}
SYSTEMS = ("B0_NAIVE_RETRY", "B1_LEASE_ONLY", "B2_CAS_ONLY", "B4_DURABLE_WORKFLOW",
           "B4B_DURABLE_WORKFLOW_AT_MOST_ONCE", "B3_INTENT_NO_BARRIER", "AEP_FULL")
CLASSES = ("AUTHORITATIVE_READBACK", "POSITIVE_ONLY_READBACK", "NO_READBACK")
#: The crash points that every one of the seven systems has and at which the kill was
#: delivered where the name says. ``after_intent_before_barrier`` does not exist in B0
#: to B2, and ``after_barrier_before_dispatch`` was delivered late to five systems.
SHARED_CRASH_POINTS = ("before_intent_write", "mid_dispatch",
                       "after_response_before_resolution",
                       "after_resolution_before_barrier")

FATES = {
    "completed": "one effect, recorded as applied",
    "duplicate": "more than one effect, not declared",
    "lost": "one effect, recorded as failed or not at all",
    "ambiguous": "declared ambiguous",
    "known_not_applied": "no effect, and the record proves it",
    "failed_nothing_applied": "no effect, recorded as failed without evidence",
    "never_started": "no effect and no record: the crash came first, nothing re-ran it",
    "false_success": "no effect, recorded as applied",
}


def fate(row: dict[str, str]) -> str:
    """The one thing that happened to this execution."""
    applied, outcome = int(row["applied_effects"]), row["outcome_class"]
    if outcome == "DECLARED_AMBIGUOUS":
        return "ambiguous"
    if applied > 1:
        return "duplicate"
    if applied == 1:
        return "completed" if outcome == "CONFIRMED_APPLIED" else "lost"
    return {"CONFIRMED_APPLIED": "false_success",
            "CONFIRMED_NOT_APPLIED": "known_not_applied",
            "UNVERIFIED_FAILURE": "failed_nothing_applied",
            "NO_RECORD": "never_started"}[outcome]


def read(name: str) -> list[dict[str, str]]:
    path = RESULTS / COLLECTIONS[name] / "analysis" / "per-execution.csv"
    with path.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    return [r for r in rows if r["readback_keying"] == "CALLER_REFERENCE"]


def summary(rows: Iterable[dict[str, str]]) -> dict[str, Any]:
    rows = list(rows)
    fates = Counter(map(fate, rows))
    n = len(rows)
    return {
        "executions": n, "runs": len({r["run_id"] for r in rows}),
        "fates": {name: fates[name] for name in FATES},
        "completed_share": fates["completed"] / n,
        # The paper's own metrics, as they are in the file. A duplicate that ends as
        # "failed" is counted by both, so these two may overlap.
        "undetected_duplicates": sum(int(r["undetected_duplicate"]) for r in rows),
        "lost_effects": sum(int(r["lost_effect"]) for r in rows),
        "recorded_as_applied": sum(r["outcome_class"] == "CONFIRMED_APPLIED" for r in rows),
        "exactly_one_effect": sum(int(r["applied_effects"]) == 1 for r in rows),
    }


def by_system(rows: Iterable[dict[str, str]]) -> dict[str, dict[str, Any]]:
    """``system -> class -> summary``, and ``ALL`` for the three classes together."""
    groups: dict[tuple[str, str], list[dict[str, str]]] = defaultdict(list)
    for row in rows:
        groups[row["system"], row["response_class"]].append(row)
    result: dict[str, dict[str, Any]] = {}
    for system in SYSTEMS:
        found = {c: groups[system, c] for c in CLASSES if groups[system, c]}
        if not found:
            continue
        result[system] = {c: summary(rows) for c, rows in found.items()}
        if len(found) == len(CLASSES):
            result[system]["ALL"] = summary(r for rows in found.values() for r in rows)
    return result


def worker_crash(row: dict[str, str]) -> bool:
    """Every execution killed, no store fault: the regime behind the outcomes table."""
    return row["regime"] in ("(session-3)", "crashed")


def tables() -> dict[str, Any]:
    result: dict[str, Any] = {"crashed_shared_points": {}, "crashed_by_point": {},
                              "crash_free": {}, "not_crashed_in_30_percent_cell": {},
                              "crashed_in_30_percent_cell": {}}
    for name in COLLECTIONS:
        rows = read(name)
        crashed = [r for r in rows if worker_crash(r)
                   and r["crash_point"] != MIS_MAPPED_CRASH_POINT]
        if crashed:
            result["crashed_shared_points"][name] = by_system(
                r for r in crashed if r["crash_point"] in SHARED_CRASH_POINTS)
            result["crashed_by_point"][name] = {
                point: by_system(r for r in crashed if r["crash_point"] == point)
                for point in SHARED_CRASH_POINTS}
        if free := [r for r in rows if r["regime"] == "p0"]:
            result["crash_free"][name] = by_system(free)
        for key, flag in (("not_crashed_in_30_percent_cell", "0"),
                          ("crashed_in_30_percent_cell", "1")):
            if some := [r for r in rows if r["regime"] == "p30" and r["crashed"] == flag]:
                result[key][name] = by_system(some)
    return result


def render(result: dict[str, Any]) -> str:
    short = {c: s for c, s in zip((*CLASSES, "ALL"), ("auth", "pos-only", "none", "all"))}
    lines = []
    for table, collections in result.items():
        if table == "crashed_by_point":
            continue
        for name, systems in collections.items():
            lines += ["", f"{table} | {name}",
                      f"{'system':<34}{'class':<10}{'n':>5}" + "".join(
                          f"{f[:12]:>14}" for f in FATES)]
            for system, classes in systems.items():
                for c, s in classes.items():
                    lines.append(
                        f"{system:<34}{short[c]:<10}{s['executions']:>5}" + "".join(
                            f"{s['fates'][f]:>6} {s['fates'][f] / s['executions']:>6.1%} "
                            for f in FATES))
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--json", type=Path)
    arguments = parser.parse_args(argv)
    result = tables()
    if arguments.json:
        arguments.json.write_text(json.dumps(
            {"fates": FATES, "shared_crash_points": SHARED_CRASH_POINTS, **result},
            indent=2) + "\n", encoding="utf-8")
    print(render(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
