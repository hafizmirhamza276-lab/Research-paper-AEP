r"""Analysis of the fifth record-loss collection, fixed before any data exists.

    .venv/bin/python scripts/analyse_record_loss_always.py \
        reports/raw/record-loss-v5-2026-12-28

Registration: ``reports/phase-report-107-reviewer-baselines-prediction-2026-12-28.md``.
Two arms of B3 that differ in one Redis setting, ``appendfsync``. Counts, metrics and
the exposure rule are those of the earlier collections. New here: what Redis did with
the intent, which the exposure rule does not judge, and the registered readings.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from experiments.harness.events import events_of  # noqa: E402
from experiments.record_loss import (  # noqa: E402
    ALWAYS_ARM,
    ARMS,
    MAX_FAILED_PER_ARM,
    TARGET_EXPOSED,
    system_and_setting,
)
from scripts.analyse_record_loss import (  # noqa: E402
    B3,
    Refused,
    read_arm_run,
    run_differences,
    summarize,
)

READINGS = {
    "ALWAYS_LOSES": "B3 on a Redis with appendfsync always lost at least one effect or "
                    "duplicated one undetected. The prediction is refuted: this setting "
                    "does not replace the barrier under this fault.",
    "INCOMPLETE": "Fewer than the registered executions were exposed. No claim.",
    "CONTROL_LOSES_NOTHING": "B3 on everysec lost nothing, against three earlier "
                             "collections. This session cannot tell the settings apart.",
    "PREDICTION_HOLDS": "B3 lost effects on everysec and none on always, where Redis "
                        "accepted no intent and exited every time, naming the failed "
                        "sync or write. Under this fault "
                        "appendfsync always protects B3 as the barrier protects AEP-full.",
    "NO_LOSS_FOR_ANOTHER_REASON": "B3 lost none on always, but Redis accepted an intent "
                                  "or did not exit as registered at least once. The zero "
                                  "stands; the registered explanation does not.",
}


def reading(*, always_undetected: int, everysec_lost: int, as_explained: bool,
            complete: bool) -> str:
    """The registered reading. The order of the rules is part of it."""
    if always_undetected:
        return "ALWAYS_LOSES"  # never set aside as incomplete
    if not complete:
        return "INCOMPLETE"
    if not everysec_lost:
        return "CONTROL_LOSES_NOTHING"
    return "PREDICTION_HOLDS" if as_explained else "NO_LOSS_FOR_ANOTHER_REASON"


def what_redis_did(runs: dict[str, tuple[list[dict], list[dict]]]) -> dict[str, Any]:
    """In the exposed executions: was the intent accepted, and how did Redis end?"""
    seen = []
    for events, rows in runs.values():
        exposed = {r["execution_id"] for r in rows if not r["problems"]}
        seen += [e["evidence"] for e in events_of(events, "exposure_evidence")
                 if e["evidence"]["execution_id"] in exposed]
    return {
        "intents_accepted": sum(e["record_accepted"] is True for e in seen),
        "ended_by_itself": sum(e["ended_by_itself"] is True for e in seen),
        "exit_codes": dict(sorted(Counter(e["exit_code"] for e in seen).items())),
        "reasons_given": dict(sorted(Counter(
            _reason(e.get("last_words") or []) for e in seen).items())),
    }


def as_registered(arm: dict[str, Any]) -> bool:
    """Redis never took the intent, and exited each time because of the failing disk."""
    n, redis = arm["exposed"], arm["redis"]
    return (redis["intents_accepted"] == 0 and redis["ended_by_itself"] == n
            and redis["exit_codes"] == {"1": n} and "none" not in redis["reasons_given"]
            and arm["dispatch_attempts"] == {"0": n})


def _reason(lines: list[str]) -> str:
    for line in lines:
        if "Can't persist AOF for fsync error" in line:
            return "fsync failed"
        if "Can't recover from AOF write error" in line:
            return "write failed"
    return "none"


def setting_problems(events: list[dict], arm: str) -> list[str]:
    """The run says in two places which Redis setting it had. Both must be the arm's."""
    _, wanted = system_and_setting(arm)
    said = {events_of(events, "run_started")[0].get("appendfsync")} | {
        e["evidence"].get("appendfsync") for e in events_of(events, "exposure_evidence")}
    return [] if said == {wanted} else [f"{arm}: appendfsync {said}, not {wanted}"]


def analyse(root: Path) -> dict[str, Any]:
    manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    if manifest["mode"] != "collect":
        raise Refused(f"this is a {manifest['mode']} run, not the collection")
    if tuple(manifest.get("arms", ())) != ARMS:
        raise Refused(f"no comparison is registered for the arms {manifest.get('arms')}")
    runs: dict[str, dict[str, tuple]] = {arm: {} for arm in ARMS}
    problems: list[str] = []
    everything: dict[tuple[str, str], list[dict]] = {}
    for run in manifest["runs"]:
        directory, arm = root / run["directory"], run["arm"]
        if not (directory / "events.jsonl").is_file():
            if any(directory.glob("events-*.jsonl")):
                raise Refused(f"{run['directory']} was never merged: the harness was "
                              "killed during it. Run merge_event_shards on it first")
            continue  # the run that was being set up when a collection stopped
        events, rows = read_arm_run(directory)
        everything[run["run_id"], arm] = events
        problems += [f"{run['run_id']} {p}" for p in setting_problems(events, arm)]
        if run["kind"] != "sham":
            runs[arm][run["run_id"]] = (events, rows)
    for run_id in sorted({run_id for run_id, _ in everything}):
        pair = [everything.get((run_id, arm)) for arm in ARMS]
        if all(pair):
            problems += [f"{run_id}: {p}" for p in run_differences(*pair, (B3, B3), {})]
    if problems:
        raise Refused(f"the arms differ in more than appendfsync: {problems}")

    arms = {arm: {**summarize({run: rows for run, (_, rows) in runs[arm].items()}),
                  "redis": what_redis_did(runs[arm])} for arm in ARMS}
    complete = (manifest["status"] == "complete"
                and all(a["exposed"] >= TARGET_EXPOSED for a in arms.values())
                and all(len(a["failed_deliveries"]) <= MAX_FAILED_PER_ARM
                        for a in arms.values()))
    always = arms[ALWAYS_ARM]
    verdict = reading(
        always_undetected=always["lost_effects"] + always["undetected_duplicates"],
        everysec_lost=arms[B3]["lost_effects"],
        as_explained=as_registered(always), complete=complete)
    return {"status": manifest["status"], "complete": complete, "arms": arms,
            "reading": verdict, "meaning": READINGS[verdict]}


def render(report: dict[str, Any]) -> str:
    lines = [f"status: {report['status']}   complete: {report['complete']}"]
    for arm, a in report["arms"].items():
        low, high = a["lost_effect_interval_95"]
        lines += [
            f"{arm} (appendfsync {system_and_setting(arm)[1]}): exposed {a['exposed']} of "
            f"{a['attempted']} attempted, {len(a['failed_deliveries'])} failed deliveries",
            f"  lost effects          {a['lost_effects']}/{a['exposed']}"
            f"  95% interval [{low:.4f}, {high:.4f}]"
            f"  one-sided bound at zero {a['upper_bound_95_if_zero']:.4f}",
            f"  undetected duplicates {a['undetected_duplicates']}/{a['exposed']}",
            f"  effect applied        {a['executions_with_an_applied_effect']}",
            f"  dispatch attempts     {a['dispatch_attempts']}",
            f"  outcomes              {a['outcomes']}",
            f"  Redis                 {a['redis']}",
        ]
        lines += [f"  failed: {f['execution_id']} applied={f['applied']} "
                  f"lost={f['lost']}: {'; '.join(f['problems'])}"
                  for f in a["failed_deliveries"]]
    return "\n".join([*lines, f"READING: {report['reading']}. {report['meaning']}"])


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
