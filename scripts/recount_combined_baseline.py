"""Recount the combined-baseline cells from their raw files, without the analysis code.

    python scripts/recount_combined_baseline.py \
        experiments/results/combined-baseline-2026-12-30 \
        --against reports/combined-baseline-analysis-2026-12-30.json

Like ``recount_reviewer_baselines.py``, whose reader of one run it uses, it takes the
effects from the provider's ledger and the outcomes from the harness's events. It reads
neither ``per-execution.csv`` nor ``summary.json`` and imports nothing from
``experiments/`` or from the analysis. The condition of a run comes from the
configuration that the provider logged when it started, not from the harness's name for
it. Exit status 1 on any disagreement.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

if __package__:
    from .recount_reviewer_baselines import count, lines, recount_run
else:
    from recount_reviewer_baselines import count, lines, recount_run

#: (delay in seconds, share of stale answers) as the provider logged them.
CONDITIONS = {(0.0, 0.0): "prompt", (10.0, 0.0): "delay10", (60.0, 0.0): "delay60",
              (0.0, 0.3): "stale30"}


def condition(directory: Path) -> str:
    """The provider leaves a read-back fault out of its log when the fault is off."""
    start = lines(directory / "ground_truth.run.jsonl")[0]
    faults = {(e["faults"].get("readback_visibility_delay_seconds", 0.0),
               e["faults"].get("readback_stale_probability", 0.0))
              for e in start["config"]["endpoints"].values()}
    if len(faults) != 1:
        raise SystemExit(f"{directory}: endpoints with different read-back faults")
    return CONDITIONS[faults.pop()]


def recount(root: Path) -> dict:
    groups: dict[tuple[str, str, str, str], list[dict]] = defaultdict(list)
    for path in sorted(root.glob("*/*/events.jsonl")):
        name = condition(path.parent)
        for row in recount_run(path.parent):
            part = "crash_free" if row["point"] == "none" else "crashed"
            for p in (part, "all"):
                for c in (row["class"], "ALL"):
                    groups[name, p, row["system"], c].append(row)
    result: dict = {}
    for (name, part, system, c), rows in groups.items():
        cell = count(rows)
        cell["duplicated"] = sum(r["effects"] > 1 for r in rows)
        result.setdefault(name, {}).setdefault(part, {}).setdefault(system, {})[c] = cell
    return result


def disagreements(counts: dict, analysis: dict) -> list[str]:
    problems = []
    if set(counts) != set(analysis["conditions"]):
        problems.append(f"conditions: recount {sorted(counts)}, "
                        f"analysis {sorted(analysis['conditions'])}")
        return problems
    for name, parts in counts.items():
        for part, systems in parts.items():
            for system, classes in systems.items():
                for c, mine in classes.items():
                    cell = analysis["conditions"][name][part][system][c]
                    theirs = {**cell, **{k: cell["fates"][k] for k in (
                        "completed", "ambiguous", "known_not_applied")},
                        "false_successes": cell["fates"]["false_success"]}
                    problems += [
                        f"{name}, {part}, {system}, {c}, {k}: recount {v}, analysis {theirs[k]}"
                        for k, v in mine.items() if v != theirs[k]]
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("root", type=Path)
    parser.add_argument("--against", type=Path)
    arguments = parser.parse_args(argv)
    counts = recount(arguments.root)
    for name, parts in sorted(counts.items()):
        for system, classes in sorted(parts["all"].items()):
            print(name, system, classes["ALL"])
    if arguments.against is None:
        return 0
    problems = disagreements(counts, json.loads(arguments.against.read_text(encoding="utf-8")))
    print("\n".join(problems) or "the recount agrees with the analysis")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
