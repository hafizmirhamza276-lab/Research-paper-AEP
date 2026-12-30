"""Count the N1 executions that could have shown an unsound refutation.

    .venv/bin/python scripts/count_n1_exposure.py \
        --json reports/n1-exposure-count-2026-12-29.json

H1 found no unsound refutation with fresh reads. A refutation can be unsound only
where a call was applied AND recovery compared two aggregate reads. An execution
killed before its call was applied cannot show one, so it says nothing about H1.
This counts the executions, and the runs with at least one, that could.

Post hoc (phase 110, after an external review); it changes no registered count. The
raw run directories are not tracked, so the JSON is the tracked input of
``scripts/paper_tables.py``, which checks it against ``n1-analysis.json``.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Iterable

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:  # pragma: no cover
    sys.path.insert(0, str(ROOT))

from scripts.analyse_n1 import (  # noqa: E402
    ARM_N,
    CRASH_POINTS,
    RunData,
    load_results,
)

RESULTS = ROOT / "experiments" / "results" / "n1-negative-only-2026-12-15"
SCHEMA = "aep.n1-exposure/1"


def applied(execution: dict[str, Any]) -> bool:
    return int(execution["applied_effects"]) > 0


def compared(execution: dict[str, Any]) -> bool:
    """Recovery had both reads, so the rule could have refuted."""
    return execution["a0"] is not None and execution["a1"] is not None


def count(runs: Iterable[RunData]) -> dict[str, Any]:
    """Tallies over arm N with fresh reads, in all and by crash point."""
    fields = ("runs", "executions", "applied", "compared", "exposed",
              "runs_exposed", "unsound_refutations")
    by_point = {point: dict.fromkeys(fields, 0) for point in CRASH_POINTS}
    for run in runs:
        if run.arm != ARM_N or run.stale_read_probability != 0:
            continue
        cell = by_point[run.crash_point]
        exposed = [e for e in run.executions if applied(e) and compared(e)]
        cell["runs"] += 1
        cell["executions"] += len(run.executions)
        cell["applied"] += sum(map(applied, run.executions))
        cell["compared"] += sum(map(compared, run.executions))
        cell["exposed"] += len(exposed)
        cell["runs_exposed"] += bool(exposed)
        cell["unsound_refutations"] += sum(
            e["refutation"] == "UNSOUND" for e in run.executions)
    return {
        "schema": SCHEMA,
        "selection": "arm NEGATIVE_ONLY_READBACK, q = 0, both foreign-writer rates",
        "exposed_means": "a call was applied and recovery compared a0 with a1",
        "total": {f: sum(c[f] for c in by_point.values()) for f in fields},
        "by_crash_point": by_point,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results-root", type=Path, default=RESULTS)
    parser.add_argument("--json", type=Path, default=None)
    arguments = parser.parse_args(argv)
    runs, _ = load_results(arguments.results_root)
    text = json.dumps(count(runs), indent=2) + "\n"
    if arguments.json:
        arguments.json.write_text(text, encoding="utf-8")
    print(text, end="")
    return 0


if __name__ == "__main__":
    sys.exit(main())
