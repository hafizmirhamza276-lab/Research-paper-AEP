r"""Analysis of the record-loss cell, fixed before any data exists.

    .venv/bin/python scripts/analyse_record_loss.py reports/raw/record-loss-v3-2026-12-24

Registration: ``reports/phase-report-104-status-check-prediction-2026-12-24.md``.
It reads one of the first four collections at a time and never pools. The fifth has
other arms and is read by ``scripts/analyse_record_loss_always.py``. The arms are the
ones the collection's manifest names; the first two name none, have AEP-full and B3,
and read exactly as they did when they were reported.

Lost effects and undetected duplicates are the paper's own metrics, computed by
``experiments/analyze.py`` and unchanged. This file adds three things: which
executions were exposed (recomputed from the raw evidence, never taken from the
harness's own count), a refusal to compare arms that differ in anything but the
barrier, and the reading registered for each result. With the status-check arm it
also reports what the check read and when.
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
    MAX_FAILED_PER_ARM,
    TARGET_EXPOSED,
    exposure_failures,
)
from experiments.statistics import wilson_interval, wilson_upper_bound  # noqa: E402

#: The arms of the third and fourth collection.
CURRENT_ARMS = AEP, B3, CHECK = (
    "AEP_FULL", "B3_INTENT_NO_BARRIER", "B3C_INTENT_STATUS_CHECK")
#: The arms of a collection whose manifest does not name them.
ARMS = (AEP, B3)

#: The protocol parts in which an arm may differ from AEP-full, and what they must
#: be there. The status check runs a second time right before the call, so that arm
#: has its own connector around the shared one.
OWN_PARTS = {
    B3: {"barrier": "NoBarrierDurabilityBarrier"},
    CHECK: {"barrier": "StatusCheckBarrier", "connector": "StatusCheckedConnector"},
}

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

#: The readings of a collection that has the status-check arm.
CHECK_READINGS = {
    "PREDICTION_HOLDS": "AEP-full lost no effect; B3 and the status check each lost at "
                        "least one. Under this fault the status check does not replace "
                        "the barrier.",
    "CHECK_MATCHES_BARRIER": "Neither AEP-full nor the status check lost an effect and "
                             "B3 did: under this fault the cheaper check did as well as "
                             "the barrier. The prediction is refuted.",
    "AEP_LOSES": "Effects went undetected in AEP-full: its detection claim fails under "
                 "this fault, whatever the status check did.",
    "B3_LOSES_NOTHING": "B3 lost no effect, so this collection cannot tell the arms "
                        "apart, and it contradicts the second collection.",
    "INCOMPLETE": READINGS["INCOMPLETE"],
}


class Refused(Exception):
    """The data cannot be read as the registered comparison."""


def without_locations(document: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in document.items() if k not in LOCATION_KEYS}


def has_exposure(events: list[dict]) -> bool:
    return any(not exposure_failures(e["evidence"])
               for e in events_of(events, "exposure_evidence"))


def arm_differences(aep: list[dict], other: list[dict], arm: str = B3) -> list[str]:
    """Everything that differs between two paired runs, except the arm's own parts."""
    return run_differences(aep, other, (AEP, arm), OWN_PARTS[arm])


def run_differences(aep: list[dict], other: list[dict], systems: tuple[str, str],
                    own_parts: dict[str, str]) -> list[str]:
    """Everything that differs between two paired runs, except ``own_parts``.

    A run that stopped before the protocol was built has no parts to compare. That
    is accepted only if none of its executions counts as exposed.
    """
    problems: list[str] = []
    first, second = (events_of(r, "run_started")[0] for r in (aep, other))
    configs = [without_locations(r["run_config"]) for r in (first, second)]
    if (found := tuple(c.pop("system") for c in configs)) != systems:
        problems.append(f"the pair is of {found}, not of {systems}")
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
             for r in (aep, other)]
    if any(len(p) > 1 or (not p and has_exposure(r))
           for p, r in zip(parts, (aep, other))):
        problems.append("the protocol object is missing or changed within a run")
    elif all(parts):
        a, b = (json.loads(next(iter(p))) for p in parts)
        different = {k: b.get(k) for k in set(a) | set(b) if a.get(k) != b.get(k)}
        if different != own_parts:
            problems.append(f"protocol parts that differ: {different}, "
                            f"not only {own_parts}")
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


def reading_with_check(*, aep_undetected: int, b3_lost: int, check_undetected: int,
                       complete: bool) -> str:
    """The registered reading with three arms. The order of the rules is part of it."""
    if aep_undetected:
        return "AEP_LOSES"
    if not complete:
        return "INCOMPLETE"
    if not b3_lost:
        return "B3_LOSES_NOTHING"
    return "PREDICTION_HOLDS" if check_undetected else "CHECK_MATCHES_BARRIER"


def what_the_check_did(checks: list[dict] | None, sent: bool) -> str | None:
    """Where the status check stopped the call, or that it did not."""
    if checks is None:
        return None
    before_the_call = [c for c in checks if c["at"] == "send"]
    if checks[0]["problems"]:
        return "withheld after the intent"
    if before_the_call and before_the_call[0]["problems"]:
        return "withheld right before the call"
    if before_the_call and sent:
        return "let the call through"
    return "stopped by something else"


def timing(events: list[dict]) -> dict[str, dict[str, float]]:
    """Per execution that sent a call: how far into the wall-clock second it went out.

    Redis starts an ``everysec`` fsync only in a second later than that of the last
    one. This shows whether the harness left room for one. No reading uses it.
    """
    return {e["execution_id"]: (e["wall_ms"] % 1000) / 1000
            for e in events_of(events, "provider_request_transmitted")}


def read_arm_run(directory: Path) -> tuple[list[dict], list[dict]]:
    """The run's events, and one row per execution that was attempted."""
    events = read_events(directory / "events.jsonl")
    run = load_run(directory)
    known = {e.execution_id: e for e in run.executions} if run else {}
    effects = oracle_effects_by_target(directory / "ground_truth.sqlite3")
    acknowledged = {e["execution_id"] for e in events_of(events, "durability_ack_observed")}
    evidence = {e["evidence"]["execution_id"]: e["evidence"]
                for e in events_of(events, "exposure_evidence")}
    checks = {e["execution_id"]: e["checks"] for e in events_of(events, "status_checks")}
    sent_at = timing(events)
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
            "checks": checks.get(item["execution_id"]),
            "sent_at": sent_at.get(item["execution_id"]),
            "status_at_kill": (evidence.get(item["execution_id"], {}).get("aof_status")
                               or {}).get("aof_last_write_status"),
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


def summarize_timing(rows_by_run: dict[str, list[dict]]) -> dict[str, Any]:
    exposed = [r for rows in rows_by_run.values() for r in rows if not r["problems"]]
    sent = sorted(r["sent_at"] for r in exposed if r["sent_at"] is not None)
    return {"second_fraction_of_calls": [sent[0], sent[-1]] if sent else None,
            "redis_status_at_the_kill": dict(sorted(Counter(
                str(r["status_at_kill"]) for r in exposed).items()))}


def summarize_checks(rows_by_run: dict[str, list[dict]]) -> dict[str, Any]:
    """What the status check read in the exposed executions, and what came of it."""
    exposed = [r for rows in rows_by_run.values() for r in rows if not r["problems"]]
    did = [what_the_check_did(r["checks"], bool(r["dispatch_attempts"])) for r in exposed]
    before = [c for r in exposed for c in _before_the_call(r["checks"] or [])]
    return {
        "executions": dict(sorted(Counter(map(str, did)).items())),
        "lost_although_the_check_passed": sum(
            r["lost"] for r, d in zip(exposed, did) if d == "let the call through"),
        "problems_reported": dict(sorted(Counter(
            p for c in before for p in c["problems"]).items())),
        "checks_that_waited_for_work_in_flight": sum(c["reads"] > 2 for c in before),
        "longest_check_ms": max((c["ms"] for c in before), default=None),
    }


def _before_the_call(checks: list[dict]) -> list[dict]:
    """The checks that could still stop the call. The barrier runs again after it."""
    end = next((i for i, c in enumerate(checks) if c["at"] == "send"), 0)
    return checks[:end + 1]


def analyse(root: Path) -> dict[str, Any]:
    manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    if manifest["mode"] != "collect":
        raise Refused(f"this is a {manifest['mode']} run, not the collection")
    names = tuple(manifest.get("arms", ARMS))
    if names not in (ARMS, CURRENT_ARMS):
        raise Refused(f"no comparison is registered for the arms {names}")
    by_arm: dict[str, dict[str, list[dict]]] = {arm: {} for arm in names}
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
        for arm in names[1:]:
            pair = [events.get((run_id, a)) for a in (AEP, arm)]
            if all(pair) and (found := arm_differences(*pair, arm)):
                differences[f"{run_id} {arm}"] = found
    if differences:
        raise Refused(f"the arms differ in more than the barrier: {differences}")

    arms = {arm: summarize(by_arm[arm]) for arm in names}
    complete = (manifest["status"] == "complete"
                and all(a["exposed"] >= TARGET_EXPOSED for a in arms.values())
                and all(len(a["failed_deliveries"]) <= MAX_FAILED_PER_ARM
                        for a in arms.values()))
    undetected = {arm: a["lost_effects"] + a["undetected_duplicates"]
                  for arm, a in arms.items()}
    counts = {"aep_undetected": undetected[AEP], "b3_lost": arms[B3]["lost_effects"],
              "complete": complete}
    if CHECK in arms:
        for arm in names:
            arms[arm].update(summarize_timing(by_arm[arm]))
        arms[CHECK]["status_check"] = summarize_checks(by_arm[CHECK])
        verdict = reading_with_check(**counts, check_undetected=undetected[CHECK])
        meaning = CHECK_READINGS[verdict]
    else:
        verdict = reading(**counts)
        meaning = READINGS[verdict]
    return {
        "status": manifest["status"], "complete": complete, "arms": arms,
        "reading": verdict, "meaning": meaning,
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
        if check := a.get("status_check"):
            lines.append(f"  status check          {check['executions']}"
                         f"  problems {check['problems_reported']}"
                         f"  lost although it passed "
                         f"{check['lost_although_the_check_passed']}")
        if "redis_status_at_the_kill" in a:
            lines.append(f"  status at the kill    {a['redis_status_at_the_kill']}"
                         f"  calls sent at {a['second_fraction_of_calls']} of a second")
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
