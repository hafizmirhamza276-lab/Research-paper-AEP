r"""Analysis of the record-loss cell, fixed before any data exists.

    .venv/bin/python scripts/analyse_record_loss.py reports/raw/record-loss-v2-2026-12-23

Registration: ``reports/phase-report-99-record-loss-v2-prediction-2026-12-23.md``.
It reads one collection at a time. The stopped collection of 2026-12-22 reads the
same as before and is never pooled with the second.

Lost effects and undetected duplicates are the paper's own metrics, computed by
``experiments/analyze.py`` and unchanged. This file adds three things: which
executions were exposed (recomputed from the raw evidence, never taken from the
harness's own count), a refusal to compare arms that differ in anything but the
barrier, and the reading registered for each result.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from experiments.analyze import load_run, oracle_effects_by_target  # noqa: E402
from experiments.harness.events import events_of, read_events  # noqa: E402
from experiments.record_loss import (  # noqa: E402
    ARMS,
    MAX_FAILED_PER_ARM,
    TARGET_EXPOSED,
    exposure_failures,
)
from experiments.statistics import wilson_interval, wilson_upper_bound  # noqa: E402

AEP, B3 = ARMS

#: Where the two arms' files live, and digests that cover those paths.
LOCATION_KEYS = {"results_root", "mock_api_config_path", "ledger_path", "source_path",
                 "config_digest", "environment"}

READINGS = {
    "PREDICTION_HOLDS": "AEP-full lost no effect and B3 lost at least one.",
    "BOTH_LOSE": "Effects went undetected in both arms: AEP's detection claim fails "
                 "under this fault, and the barrier does not rescue it.",
    "ONLY_AEP_LOSES": "Effects went undetected in AEP-full and B3 lost none: AEP's "
                      "detection claim fails under this fault, against the model.",
    "NEITHER_LOSES": "No effect was lost in either arm: the prediction is refuted, "
                     "because losing the record did not cost B3 an effect.",
    "INCOMPLETE": "Fewer than the registered executions were exposed. No claim.",
}


class Refused(Exception):
    """The data cannot be read as the registered comparison."""


def without_locations(document: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in document.items() if k not in LOCATION_KEYS}


def has_exposure(events: list[dict]) -> bool:
    return any(not exposure_failures(e["evidence"])
               for e in events_of(events, "exposure_evidence"))


def arm_differences(aep: list[dict], b3: list[dict]) -> list[str]:
    """Everything that differs between two paired runs, except the barrier.

    A run that stopped before the protocol was built has no parts to compare. That
    is accepted only if none of its executions counts as exposed.
    """
    problems: list[str] = []
    first, second = (events_of(r, "run_started")[0] for r in (aep, b3))
    configs = [without_locations(r["run_config"]) for r in (first, second)]
    if [c.pop("system") for c in configs] != [AEP, B3]:
        problems.append("the pair is not one AEP-full run and one B3 run")
    for name in sorted(set(configs[0]) | set(configs[1])):
        if configs[0].get(name) != configs[1].get(name):
            problems.append(f"run configuration: {name}")
    versions = [r["run_config"]["environment"].get("harness_version")
                for r in (first, second)]
    if not all(isinstance(v, dict) and v.get("commit") for v in versions):
        problems.append("harness version: not recorded")
    for label, a, b in (
        ("provider configuration", without_locations(first["mock_api_config"]),
         without_locations(second["mock_api_config"])),
        ("workload", first["workload"], second["workload"]),
        ("hold time", first["hold_seconds"], second["hold_seconds"]),
        ("harness version", *versions),
    ):
        if a != b:
            problems.append(label)
    parts = [{json.dumps(e["parts"], sort_keys=True) for e in events_of(r, "composition")}
             for r in (aep, b3)]
    if any(len(p) > 1 or (not p and has_exposure(r)) for p, r in zip(parts, (aep, b3))):
        problems.append("the protocol object is missing or changed within a run")
    elif all(parts):
        a, b = (json.loads(next(iter(p))) for p in parts)
        different = sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k))
        if different != ["barrier"]:
            problems.append(f"protocol parts that differ: {different}, not only the barrier")
    return problems


def reading(*, aep_undetected: int, b3_lost: int, complete: bool) -> str:
    """The registered reading. An AEP failure is never set aside as incomplete.

    ``aep_undetected`` counts lost effects and undetected duplicates, because the
    paper's detection claim is that neither occurs.
    """
    if aep_undetected:
        return "BOTH_LOSE" if b3_lost else "ONLY_AEP_LOSES"
    if not complete:
        return "INCOMPLETE"
    return "PREDICTION_HOLDS" if b3_lost else "NEITHER_LOSES"


def read_arm_run(directory: Path) -> tuple[list[dict], list[dict]]:
    """The run's events, and one row per execution that was attempted."""
    events = read_events(directory / "events.jsonl")
    run = load_run(directory)
    known = {e.execution_id: e for e in run.executions} if run else {}
    effects = oracle_effects_by_target(directory / "ground_truth.sqlite3")
    acknowledged = {e["execution_id"] for e in events_of(events, "durability_ack_observed")}
    evidence = {e["evidence"]["execution_id"]: e["evidence"]
                for e in events_of(events, "exposure_evidence")}
    rows = []
    for item in events_of(events, "run_started")[0]["workload"]["items"]:
        execution = known.get(item["execution_id"])
        problems = (exposure_failures(evidence[item["execution_id"]])
                    if item["execution_id"] in evidence else ["no evidence: not finished"])
        if execution is None and not problems:
            problems = ["no final classification"]
        rows.append({
            "execution_id": item["execution_id"], "problems": problems,
            "applied": effects.get(item["target"], 0),
            "lost": bool(execution and execution.is_lost_effect),
            "undetected_duplicate": bool(execution and execution.is_undetected_duplicate),
            "outcome": execution.outcome_class if execution else None,
            "dispatch_attempts": execution.dispatch_attempts if execution else None,
            "acknowledged": item["execution_id"] in acknowledged,
        })
    return events, rows


def summarize(rows_by_run: dict[str, list[dict]]) -> dict[str, Any]:
    rows = [row for rows in rows_by_run.values() for row in rows]
    exposed = [r for r in rows if not r["problems"]]
    failed = [r for r in rows if r["problems"]]
    n, lost = len(exposed), sum(r["lost"] for r in exposed)
    duplicates = sum(r["undetected_duplicate"] for r in exposed)
    return {
        "attempted": len(rows), "exposed": n,
        "lost_effects": lost, "lost_effect_rate": lost / n if n else None,
        "lost_effect_interval_95": wilson_interval(lost, n),
        "undetected_duplicates": duplicates,
        "undetected_duplicate_rate": duplicates / n if n else None,
        "upper_bound_95_if_zero": wilson_upper_bound(0, n),
        "executions_with_an_applied_effect": sum(r["applied"] > 0 for r in exposed),
        "dispatch_attempts": dict(sorted(Counter(
            str(r["dispatch_attempts"]) for r in exposed).items())),
        "barrier_passed": sum(r["acknowledged"] for r in exposed),
        "outcomes": dict(sorted(Counter(r["outcome"] for r in exposed).items())),
        "lost_effects_per_run": {
            run: sum(r["lost"] for r in rows if not r["problems"])
            for run, rows in rows_by_run.items()},
        "failed_deliveries": [
            {"execution_id": r["execution_id"], "problems": r["problems"],
             "applied": r["applied"], "lost": r["lost"]} for r in failed],
    }


def analyse(root: Path) -> dict[str, Any]:
    manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    if manifest["mode"] != "collect":
        raise Refused(f"this is a {manifest['mode']} run, not the collection")
    by_arm: dict[str, dict[str, list[dict]]] = {arm: {} for arm in ARMS}
    events: dict[tuple[str, str], list[dict]] = {}
    for run in manifest["runs"]:
        directory = root / run["directory"]
        if not (directory / "events.jsonl").is_file():
            if any(directory.glob("events-*.jsonl")):
                raise Refused(f"{run['directory']} was never merged: the harness was "
                              "killed during it. Run merge_event_shards on it first")
            continue  # the run that was being set up when a collection stopped
        events[run["run_id"], run["arm"]], rows = read_arm_run(directory)
        if run["kind"] != "sham":
            by_arm[run["arm"]][run["run_id"]] = rows

    differences = {}
    for run_id in {run_id for run_id, _ in events}:
        pair = [events.get((run_id, arm)) for arm in ARMS]
        if all(pair) and (found := arm_differences(*pair)):
            differences[run_id] = found
    if differences:
        raise Refused(f"the arms differ in more than the barrier: {differences}")

    arms = {arm: summarize(by_arm[arm]) for arm in ARMS}
    complete = (manifest["status"] == "complete"
                and all(a["exposed"] >= TARGET_EXPOSED for a in arms.values())
                and all(len(a["failed_deliveries"]) <= MAX_FAILED_PER_ARM
                        for a in arms.values()))
    verdict = reading(aep_undetected=(arms[AEP]["lost_effects"]
                                      + arms[AEP]["undetected_duplicates"]),
                      b3_lost=arms[B3]["lost_effects"], complete=complete)
    return {
        "status": manifest["status"], "complete": complete, "arms": arms,
        "reading": verdict, "meaning": READINGS[verdict],
        # Registered separately: a zero for AEP-full supports "it withheld" only
        # if it withheld every time.
        "aep_withheld_every_exposed_execution":
            arms[AEP]["dispatch_attempts"] == {"0": arms[AEP]["exposed"]},
    }


def render(report: dict[str, Any]) -> str:
    lines = [f"status: {report['status']}   complete: {report['complete']}"]
    for arm, a in report["arms"].items():
        low, high = a["lost_effect_interval_95"]
        lines += [
            f"{arm}: exposed {a['exposed']} of {a['attempted']} attempted, "
            f"{len(a['failed_deliveries'])} failed deliveries",
            f"  lost effects          {a['lost_effects']}/{a['exposed']}"
            f"  95% interval [{low:.4f}, {high:.4f}]"
            f"  one-sided bound at zero {a['upper_bound_95_if_zero']:.4f}",
            f"  undetected duplicates {a['undetected_duplicates']}/{a['exposed']}",
            f"  effect applied        {a['executions_with_an_applied_effect']}",
            f"  dispatch attempts     {a['dispatch_attempts']}",
            f"  outcomes              {a['outcomes']}",
        ]
        lines += [f"  failed: {f['execution_id']} applied={f['applied']} "
                  f"lost={f['lost']}: {'; '.join(f['problems'])}"
                  for f in a["failed_deliveries"]]
    lines += [f"AEP-full withheld every exposed execution: "
              f"{report['aep_withheld_every_exposed_execution']}",
              f"READING: {report['reading']}. {report['meaning']}"]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("root", type=Path)
    parser.add_argument("--json", type=Path)
    arguments = parser.parse_args(argv)
    try:
        report = analyse(arguments.root)
    except Refused as error:
        print(f"REFUSED: {error}")
        return 2
    if arguments.json:
        arguments.json.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n",
                                  encoding="utf-8")
    print(render(report))
    return 0


if __name__ == "__main__":
    sys.exit(main())
