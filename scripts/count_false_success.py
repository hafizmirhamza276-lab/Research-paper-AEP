"""Phase 94: count false successes in the data already collected.

A **false success** is an execution whose own final record says the effect was
applied (``CONFIRMED_APPLIED``) while the provider's ledger holds no effect for
it. It is the third silent way to be wrong about an unresolved call, beside the
undetected duplicate and the lost effect. The harness has always checked it, as
a run-level disagreement ("the system asserted the effect was applied and the
ledger records none"), but no table reported it as an outcome.

This is a count over frozen data, chosen after the data were seen. It runs
nothing, registers nothing and decides no hypothesis.

Inputs, all read only:

* every ``per-execution.csv`` under ``experiments/results`` (columns
  ``outcome_class`` and ``applied_effects``); the matrix is reported per cell,
  that is per system, endpoint capability and crash point;
* ``summary.json`` of every negative-only run (``disagreements``,
  ``executions_planned``);
* ``summary.json`` and ``trace.jsonl`` of every run of the production-engine
  session the paper reports. The trace gives the provider's HTTP status, which
  is what explains that session's count.

The voided B4b run described in the appendix is in none of these.

Usage::

    python scripts/count_false_success.py --json reports/raw/phase94-false-success.json
    python scripts/count_false_success.py --check reports/raw/phase94-false-success.json
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "experiments" / "results"
MATRIX = RESULTS / "matrix" / "analysis" / "per-execution.csv"
NEGATIVE_ONLY = RESULTS / "n1-negative-only-2026-12-15"
ENGINE = ROOT / "reports" / "raw" / "ws6-b5-s1-2026-09-08-attempt3"

SCHEMA = "aep.false-success/1"
APPLIED = "CONFIRMED_APPLIED"
RULE = "the system asserted the effect was applied and the ledger records none"
#: The engine session's endpoints and the capability each one declares.
ENGINE_CLASS = {"payments": "AUTHORITATIVE_READBACK",
                "ledger_postings": "NO_READBACK"}


class InputError(RuntimeError):
    """An input is absent or not what this count assumes."""


def is_false_success(row: dict[str, str]) -> bool:
    return row["outcome_class"] == APPLIED and int(row["applied_effects"]) == 0


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    if not rows:
        raise InputError(f"{path} has no rows")
    return rows


def count_matrix(path: Path) -> list[dict[str, Any]]:
    """One row per (regime, system, class, crash point) of the matrix."""
    executions: Counter[tuple[str, ...]] = Counter()
    false: Counter[tuple[str, ...]] = Counter()
    for row in read_csv(path):
        key = (row["regime"], row["system"], row["response_class"],
               row["crash_point"])
        executions[key] += 1
        false[key] += is_false_success(row)
    return [{"regime": k[0], "system": k[1], "response_class": k[2],
             "crash_point": k[3], "executions": executions[k],
             "false_success": false[k]} for k in sorted(executions)]


def count_sessions(results: Path) -> list[dict[str, Any]]:
    """Every tracked per-execution.csv, so 'elsewhere none' is a count."""
    out = []
    for path in sorted(results.rglob("per-execution.csv")):
        rows = read_csv(path)
        out.append({"file": path.relative_to(results).as_posix(),
                    "executions": len(rows),
                    "false_success": sum(map(is_false_success, rows))})
    return out


def _summaries(root: Path) -> list[tuple[Path, dict[str, Any]]]:
    found = [(p.parent, json.loads(p.read_text(encoding="utf-8")))
             for p in sorted(root.glob("*/summary.json"))]
    if not found:
        raise InputError(f"no run summaries under {root}")
    return found


def _asserted(summary: dict[str, Any]) -> int:
    return sum(d["rule"] == RULE for d in summary["disagreements"])


def count_negative_only(root: Path) -> dict[str, int]:
    runs = _summaries(root)
    return {"runs": len(runs),
            "executions": sum(int(s["executions_planned"]) for _, s in runs),
            "false_success": sum(_asserted(s) for _, s in runs)}


def count_engine(root: Path) -> list[dict[str, Any]]:
    """Per engine configuration and capability, with the HTTP 503 answers."""
    cells: dict[tuple[str, str], Counter[str]] = {}
    for directory, summary in _summaries(root):
        if str(summary.get("b5_verdict", "")).startswith("VOID"):
            continue
        endpoint = next((e for e in ENGINE_CLASS
                         if f"-{e}-" in directory.name), None)
        if endpoint is None:
            raise InputError(f"{directory.name}: unknown endpoint")
        cell = cells.setdefault(
            (summary["system"], ENGINE_CLASS[endpoint]), Counter())
        trace = [json.loads(line) for line in (directory / "trace.jsonl")
                 .read_text(encoding="utf-8").splitlines() if line.strip()]
        refused = sum(event.get("event") == "b5_provider_returned"
                      and event.get("status") == 503 for event in trace)
        asserted = _asserted(summary)
        cell["runs"] += 1
        cell["executions"] += int(summary["executions_planned"])
        cell["false_success"] += asserted
        cell["answered_503"] += refused
        # A false success needs a refusal the activity returned as a result.
        cell["runs_with_more_false_than_503"] += asserted > refused
    return [{"system": k[0], "response_class": k[1], "runs": c["runs"],
             "executions": c["executions"],
             "false_success": c["false_success"],
             "answered_503": c["answered_503"],
             "runs_with_more_false_than_503":
                 c["runs_with_more_false_than_503"]}
            for k, c in sorted(cells.items())]


def count_all(results: Path = RESULTS, engine: Path = ENGINE,
              negative_only: Path = NEGATIVE_ONLY) -> dict[str, Any]:
    return {
        "schema": SCHEMA,
        "status": "POST HOC COUNT over frozen data; decides no hypothesis",
        "definition": f"outcome_class == {APPLIED} and no applied effect "
                      "in the provider's ledger",
        "matrix": count_matrix(results / "matrix" / "analysis"
                               / "per-execution.csv"),
        "sessions": count_sessions(results),
        "negative_only": count_negative_only(negative_only),
        "engine": count_engine(engine),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--json", type=Path, help="write the counts here")
    group.add_argument("--check", type=Path,
                       help="recount and compare with this file")
    arguments = parser.parse_args()
    try:
        counted = count_all()
    except InputError as error:
        print(f"count_false_success: {error}", file=sys.stderr)
        return 2
    if arguments.check:
        stored = json.loads(arguments.check.read_text(encoding="utf-8"))
        if stored != counted:
            print("count_false_success: the stored counts are not what the "
                  "data give", file=sys.stderr)
            return 1
        print("count_false_success: stored counts match the data")
        return 0
    arguments.json.write_text(json.dumps(counted, indent=1) + "\n",
                              encoding="utf-8")
    print(f"wrote {arguments.json}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
