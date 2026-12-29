"""Recount the reviewer-baselines cell from its raw files, without the analysis code.

    python scripts/recount_reviewer_baselines.py \
        experiments/results/reviewer-baselines-2026-12-28 \
        --against reports/reviewer-baselines-analysis-2026-12-28.json

It imports nothing from this repository and reads neither ``per-execution.csv`` nor
``summary.json``, so an error in ``experiments/analyze.py`` or
``scripts/analyse_reviewer_baselines.py`` cannot repeat itself here. The effects come
from the provider's ledger, checked against the provider's own log; the outcomes come
from the harness's events. Exit status 1 on any disagreement.

The ledgers were left with their write-ahead log beside them. Each is copied to a
temporary directory before it is opened: SQLite would otherwise write to frozen data,
and opening the main file alone would show an empty ledger.
"""

from __future__ import annotations

import argparse
import json
import shutil
import sqlite3
import sys
import tempfile
from collections import Counter, defaultdict
from pathlib import Path

AEP, B4C, B4R = ("AEP_FULL", "B4C_DURABLE_WORKFLOW_RECORDS_UNKNOWN",
                 "B4R_DURABLE_WORKFLOW_READBACK")
AUTH, POSITIVE, NONE = ("AUTHORITATIVE_READBACK", "POSITIVE_ONLY_READBACK", "NO_READBACK")
POINTS = ("before_intent_write", "mid_dispatch", "after_response_before_resolution",
          "after_resolution_before_barrier")


def lines(path: Path) -> list[dict]:
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x]


def effects(directory: Path) -> dict[str, list[int]]:
    """When each target's effects were applied, from a copy of the ledger."""
    with tempfile.TemporaryDirectory() as copy:
        for path in directory.glob("ground_truth.sqlite3*"):
            if not path.name.endswith("-shm"):
                shutil.copyfile(path, Path(copy) / path.name)
        database = sqlite3.connect(Path(copy) / "ground_truth.sqlite3")
        try:
            found: dict[str, list[int]] = {}
            for target, at_ms in database.execute(
                    "SELECT target, applied_at_ms FROM applied_mutations"):
                found.setdefault(target, []).append(at_ms)
            return found
        finally:
            database.close()


def recount_run(directory: Path) -> list[dict]:
    events = lines(directory / "events.jsonl")
    ledger = effects(directory)
    provider = lines(directory / "ground_truth.run.jsonl")
    if sum(e["event"] == "mutation_applied" for e in provider) != sum(map(len, ledger.values())):
        raise SystemExit(f"{directory}: the provider's log and ledger disagree")
    start = next(e for e in events if e["event"] == "run_started")
    config, items = start["run_config"], start["workload"]["items"]
    endpoint = start["mock_api_config"]["endpoints"][config["endpoint"]]

    outcomes, crashes = defaultdict(list), Counter()
    begun, again = defaultdict(list), set()
    for e in events:
        execution = e.get("execution_id")
        if e["event"] == "final_classification":
            outcomes[execution].append(e["outcome_class"])
        elif e["event"] == "crash_injected":
            crashes[execution] += 1
        elif e["event"] == "execution_started":
            begun[execution].append(e["wall_ms"])
        elif e["event"] == "rerun_decision" and e["run_again"]:
            again.add(execution)
    # The rule is safe only if nothing was sent before. The provider's clock decides, not
    # the harness's log: a second attempt is not observed on the wire, so the log would
    # agree whatever happened. Refusals name no execution, hence the check on the run.
    if again:
        first_again = min(begun[x][1] for x in again)
        if len(again) != len(items) or any(
                e["at_ms"] < first_again for e in provider if e["event"] != "run_started"):
            raise SystemExit(f"{directory}: a call arrived before the first second attempt")
    rows = []
    for item in items:
        execution, applied_at = item["execution_id"], ledger.pop(item["target"], [])
        if len(outcomes[execution]) != 1:
            raise SystemExit(f"{directory}: {execution} has {len(outcomes[execution])} outcomes")
        point = config["crash_point"] or "none"
        if crashes[execution] != (point != "none"):
            raise SystemExit(f"{directory}: {execution} crashed {crashes[execution]} times")
        if execution in again and (len(begun[execution]) != 2 or any(
                t < begun[execution][1] for t in applied_at)):
            raise SystemExit(f"{directory}: {execution} was run again after a call")
        rows.append({"system": config["system"], "class": endpoint["response_class"],
                     "point": point, "effects": len(applied_at),
                     "outcome": outcomes[execution][0], "again": execution in again,
                     "run": directory.name})
    if ledger:
        raise SystemExit(f"{directory}: the ledger holds effects of no execution: {ledger}")
    return rows


def count(rows: list[dict]) -> dict[str, int]:
    applied, unknown = "CONFIRMED_APPLIED", "DECLARED_AMBIGUOUS"
    return {
        "executions": len(rows), "runs": len({r["run"] for r in rows}),
        "completed": sum(r["effects"] == 1 and r["outcome"] == applied for r in rows),
        "ambiguous": sum(r["outcome"] == unknown for r in rows),
        "undetected_duplicates": sum(r["effects"] > 1 and r["outcome"] != unknown for r in rows),
        "lost_effects": sum(r["effects"] > 0 and r["outcome"] not in (applied, unknown)
                            for r in rows),
        "silent_failures": sum(r["outcome"] != unknown and (
            r["effects"] > 1 or r["effects"] == 1 and r["outcome"] != applied) for r in rows),
        "false_successes": sum(not r["effects"] and r["outcome"] == applied for r in rows),
        "known_not_applied": sum(
            not r["effects"] and r["outcome"] == "CONFIRMED_NOT_APPLIED" for r in rows),
        "exactly_one_effect": sum(r["effects"] == 1 for r in rows),
    }


def recount(root: Path) -> dict:
    rows = [r for path in sorted(root.glob("*/events.jsonl")) for r in recount_run(path.parent)]
    result: dict = {}
    for name, crashed in (("crashed", True), ("crash_free", False)):
        chosen = [r for r in rows if (r["point"] != "none") == crashed]
        result[name] = {
            s: {c: count([r for r in chosen if r["system"] == s and c in (r["class"], "ALL")])
                for c in (AUTH, POSITIVE, NONE, "ALL")} for s in (AEP, B4C, B4R)}
    result["by_point"] = {
        s: {p: {c: count([r for r in rows if (r["system"], r["point"], r["class"]) == (s, p, c)])
                for c in (AUTH, POSITIVE, NONE)} for p in POINTS} for s in (AEP, B4C, B4R)}
    mine = [r for r in rows if r["system"] == AEP and r["point"] != "none"]
    if wrong := [r for r in rows if r["again"] and (
            r["system"] != AEP or r["point"] != "before_intent_write")]:
        raise SystemExit(f"run again although the rule does not cover it: {wrong}")
    result["rule_for_never_started"] = {
        "executions": len(mine), "run_again": sum(r["again"] for r in mine),
        "completed": count(mine)["completed"],
        "completed_under_the_old_rule": count([r for r in mine if not r["again"]])["completed"]}
    return result


def disagreements(counts: dict, analysis: dict) -> list[str]:
    problems = []
    for name in ("crashed", "crash_free"):
        for system, classes in counts[name].items():
            for c, mine in classes.items():
                cell = analysis[name][system][c]
                theirs = {**cell, **{k: cell["fates"][k] for k in (
                    "completed", "ambiguous", "known_not_applied")},
                    "false_successes": cell["fates"]["false_success"]}
                problems += [f"{name}, {system}, {c}, {k}: recount {v}, analysis {theirs[k]}"
                             for k, v in mine.items() if v != theirs[k]]
    if counts["rule_for_never_started"] != analysis["rule_for_never_started"]:
        problems.append(f"rule: {counts['rule_for_never_started']} against "
                        f"{analysis['rule_for_never_started']}")
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("root", type=Path)
    parser.add_argument("--against", type=Path)
    parser.add_argument("--json", type=Path)
    arguments = parser.parse_args(argv)
    counts = recount(arguments.root)
    if arguments.json:
        arguments.json.write_text(json.dumps(counts, indent=2) + "\n", encoding="utf-8")
    for name in ("crashed", "crash_free"):
        for system, classes in counts[name].items():
            for c, cell in classes.items():
                print(name, system, c, cell)
    print(counts["rule_for_never_started"])
    if arguments.against is None:
        return 0
    problems = disagreements(counts, json.loads(arguments.against.read_text(encoding="utf-8")))
    print("\n".join(problems) or "the recount agrees with the analysis")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
