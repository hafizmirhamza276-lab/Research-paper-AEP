r"""Analysis of B4cr beside AEP-full, B4c and B4r, fixed before any data exists.

    R=experiments/results/combined-baseline-2026-12-30
    .venv/bin/python -m experiments.analyze --results-root $R/prompt
    .venv/bin/python -m experiments.analyze --results-root $R/faulty
    .venv/bin/python scripts/analyse_combined_baseline.py $R

Registration: ``reports/phase-report-112-combined-baseline-prediction-2026-12-30.md``.
``experiments.analyze`` computes the paper's metrics per execution. This script counts them
and prints the registered readings: one for the prompt and truthful read-back, and one for
each read-back fault. Conditions are never pooled with one another or with an earlier
collection.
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
sys.path.insert(0, str(ROOT))

from experiments.statistics import wilson_interval, wilson_upper_bound  # noqa: E402
from scripts.analyse_reviewer_baselines import (  # noqa: E402
    Refused,
    disturbed_runs,
    effect_of_the_rule,
    run_again,
)
from scripts.completion_by_system import (  # noqa: E402
    CLASSES,
    FATES,
    SHARED_CRASH_POINTS,
    summary,
)
from scripts.run_combined_baseline import (  # noqa: E402
    AEP,
    ASKING_SYSTEMS,
    B4CR,
    B4R,
    EXECUTIONS_PER_RUN,
    RUNS_PER_CELL,
    SYSTEMS,
)

AUTH, POSITIVE, NONE = CLASSES
CELL = RUNS_PER_CELL * EXECUTIONS_PER_RUN
PROMPT = "prompt"
#: Condition -> what ``experiments/analyze.py`` calls its regimes, crashed and crash-free.
CONDITIONS = {
    PROMPT: ("crashed", "p0"),
    "delay10": ("crashed|readback-delay10s", "p0|readback-delay10s"),
    "delay60": ("crashed|readback-delay60s", "p0|readback-delay60s"),
    "stale30": ("crashed|readback-stale0.3", "p0|readback-stale0.3"),
}
FAULTY_POINTS = ("mid_dispatch", "after_response_before_resolution")
#: B4cr as it would have been without its look after a second call.
NO_LAST_LOOK = "B4CR without its last look"
AFTER_RESEND = "UNKNOWN_AFTER_RESEND"

READINGS = {
    # The prompt and truthful read-back.
    "AEP_FAILS": "AEP-full failed silently with a truthful read-back.",
    "INCOMPLETE": "A cell is short of its registered executions. No claim.",
    "COMBINED_FAILS_SILENTLY": "B4cr failed silently although the read-back was prompt and "
                               "truthful, and AEP-full did not.",
    "COMBINED_ASKS_MORE": "No silent failure in either, and B4cr declared clearly more "
                          "executions ambiguous.",
    "COMBINED_MATCHES_AEP": "No silent failure in either, and B4cr did not declare clearly "
                            "more ambiguous. AEP-full shows no advantage over B4c and B4r "
                            "put together.",
    # Each read-back fault.
    "FAULT_NOT_DELIVERED": "The provider gave no misleading answer to a system that should "
                           "have met one. Nothing was tested.",
    "NEITHER_FAILS": "No silent failure in either system.",
    "ONLY_COMBINED_FAILS": "B4cr failed silently and AEP-full did not.",
    "ONLY_AEP_FAILS": "AEP-full failed silently and B4cr did not.",
    "COMBINED_FAILS_MORE": "Both failed silently, B4cr clearly more often.",
    "AEP_FAILS_MORE": "Both failed silently, AEP-full clearly more often.",
    "BOTH_FAIL": "Both failed silently, and neither clearly more often.",
}


def silent(cell: dict[str, Any]) -> int:
    return cell["fates"]["duplicate"] + cell["fates"]["lost"]


def without_last_look(row: dict[str, str]) -> dict[str, str]:
    """The same execution, had B4cr recorded the second call's "applied" and not asked."""
    if row["status"] != AFTER_RESEND:
        return row
    twice = int(row["applied_effects"]) > 1
    return {**row, "status": "APPLIED", "outcome_class": "CONFIRMED_APPLIED",
            "undetected_duplicate": str(int(twice)), "lost_effect": "0"}


def count(rows: list[dict[str, str]]) -> dict[str, Any]:
    cell = summary(rows)
    n = cell["executions"]
    cell["silent_failures"] = silent(cell)
    # Every execution with more than one effect, whether or not the system said so.
    cell["duplicated"] = sum(int(r["applied_effects"]) > 1 for r in rows)
    cell["duplicated_and_declared"] = cell["duplicated"] - cell["fates"]["duplicate"]
    cell["statuses"] = dict(sorted(Counter(r["status"] for r in rows).items()))
    cell["intervals_95"] = {name: wilson_interval(k, n) for name, k in (
        ("silent", cell["silent_failures"]), ("ambiguous", cell["fates"]["ambiguous"]),
        ("completed", cell["fates"]["completed"]), ("duplicated", cell["duplicated"]))}
    cell["upper_bound_95_if_zero"] = wilson_upper_bound(0, n)
    return cell


def table(rows, systems, classes) -> dict[str, dict[str, Any]]:
    groups = {s: [r for r in rows if r["system"] == s] for s in systems}
    groups[NO_LAST_LOOK] = [without_last_look(r) for r in groups[B4CR]]
    result: dict[str, dict[str, Any]] = {}
    for system, mine in groups.items():
        by_class = {c: [r for r in mine if r["response_class"] == c] for c in classes}
        if not all(by_class.values()):
            raise Refused(f"{system} has no executions in one of the classes")
        result[system] = {c: count(g) for c, g in by_class.items()} | {"ALL": count(mine)}
    return result


def clearly_above(a: dict[str, Any], b: dict[str, Any], what: str) -> bool:
    """The 95% intervals do not overlap, and ``a``'s is the higher one."""
    return a["intervals_95"][what][0] > b["intervals_95"][what][1]


def prompt_reading(crashed, *, complete: bool, other: str = B4CR) -> str:
    aep, combined = crashed[AEP]["ALL"], crashed[other]["ALL"]
    if silent(aep):
        return "AEP_FAILS"
    if not complete:
        return "INCOMPLETE"
    if silent(combined):
        return "COMBINED_FAILS_SILENTLY"
    return ("COMBINED_ASKS_MORE" if clearly_above(combined, aep, "ambiguous")
            else "COMBINED_MATCHES_AEP")


def fault_reading(everything, *, complete: bool, delivered: bool, other: str = B4CR) -> str:
    if not complete:
        return "INCOMPLETE"
    if not delivered:
        return "FAULT_NOT_DELIVERED"
    aep, combined = everything[AEP]["ALL"], everything[other]["ALL"]
    if not silent(aep):
        return "ONLY_COMBINED_FAILS" if silent(combined) else "NEITHER_FAILS"
    if not silent(combined):
        return "ONLY_AEP_FAILS"
    if clearly_above(aep, combined, "silent"):
        return "AEP_FAILS_MORE"
    return "COMBINED_FAILS_MORE" if clearly_above(combined, aep, "silent") else "BOTH_FAIL"


def misled(root: Path) -> set[str]:
    """Executions about which the provider gave an answer that hid an applied call."""
    found = set()
    for path in sorted((root / "faulty").glob("*/ground_truth.run.jsonl")):
        for line in path.read_text(encoding="utf-8").splitlines():
            event = json.loads(line)
            if event["event"] == "readback_served" and event["visible"] < event["applied"]:
                found.add(event["target"].removeprefix("account-"))
    return found


def delivered(condition: str, met: dict[str, int]) -> bool:
    """AEP-full first asks after 20 s, so a delay of 10 s should mislead only the others."""
    if condition == "delay10":
        return met[B4R] + met[B4CR] > 0
    return met[AEP] > 0 and met[B4CR] > 0


def condition_report(name: str, rows, deceived: set[str], *, whole: bool) -> dict[str, Any]:
    systems, classes, points = (
        (SYSTEMS, CLASSES, SHARED_CRASH_POINTS) if name == PROMPT
        else (ASKING_SYSTEMS, (AUTH, POSITIVE), FAULTY_POINTS))
    crashed_name, free_name = CONDITIONS[name]
    mine = {"crashed": [r for r in rows if r["regime"] == crashed_name],
            "crash_free": [r for r in rows if r["regime"] == free_name]}
    for part, allowed in (("crashed", set(points)), ("crash_free", {"none"})):
        if {r["crash_point"] for r in mine[part]} != allowed:
            raise Refused(f"{name}, {part}: other crash points than registered")
        if {r["system"] for r in mine[part]} != set(systems):
            raise Refused(f"{name}, {part}: other systems than registered")
    both = mine["crashed"] + mine["crash_free"]
    report: dict[str, Any] = {part: table(chosen, systems, classes)
                              for part, chosen in (*mine.items(), ("all", both))}
    complete = not whole or all(
        report[part][s][c]["executions"] == n
        for part, n in (("crashed", CELL * len(points)), ("crash_free", CELL))
        for s in systems for c in classes)
    report["complete"] = complete
    if name == PROMPT:
        report["reading"] = prompt_reading(report["crashed"], complete=complete)
        report["reading_without_last_look"] = prompt_reading(
            report["crashed"], complete=complete, other=NO_LAST_LOOK)
        return report
    met = {s: [r for r in both if r["system"] == s and r["execution_id"] in deceived]
           for s in systems}
    report["misled"] = {s: count(chosen) if chosen else None for s, chosen in met.items()}
    ok = delivered(name, {s: len(chosen) for s, chosen in met.items()})
    for key, other in (("reading", B4CR), ("reading_without_last_look", NO_LAST_LOOK)):
        report[key] = fault_reading(report["all"], complete=complete, delivered=ok, other=other)
    return report


def analyse(rows, deceived: set[str], disturbed: dict[str, str]) -> dict[str, Any]:
    if unknown := {r["regime"] for r in rows} - {r for pair in CONDITIONS.values() for r in pair}:
        raise Refused(f"regimes that are not registered: {sorted(unknown)}")
    result: dict[str, Any] = {
        "conditions": {name: condition_report(name, rows, deceived, whole=True)
                       for name in CONDITIONS},
        "disturbed_runs": disturbed}
    if disturbed:
        kept = [r for r in rows if r["run_id"] not in disturbed]
        result["readings_without_disturbed_runs"] = {
            name: condition_report(name, kept, deceived, whole=False)["reading"]
            for name in CONDITIONS}
    return result


def render(report: dict[str, Any]) -> str:
    lines = []
    for name, condition in report["conditions"].items():
        for part in ("crashed", "crash_free"):
            lines += ["", f"{name}, {part}",
                      f"{'system':<38}{'class':<24}{'n':>4}{'silent':>8}{'dup.':>6}"
                      + "".join(f"{f[:12]:>14}" for f in FATES)]
            for system, classes in condition[part].items():
                for c, cell in classes.items():
                    n = cell["executions"]
                    lines.append(
                        f"{system:<38}{c:<24}{n:>4}{cell['silent_failures']:>8}"
                        f"{cell['duplicated']:>6}" + "".join(
                            f"{cell['fates'][f]:>7}{cell['fates'][f] / n:>7.1%}"
                            for f in FATES))
        for system, cell in condition.get("misled", {}).items():
            lines.append(f"  {system}: " + ("no execution met a misleading answer" if not cell
                         else f"{cell['executions']} executions met a misleading answer, "
                              f"{cell['silent_failures']} of them failed silently, "
                              f"{cell['duplicated']} were applied more than once"))
        lines.append(f"  complete: {condition['complete']}")
        lines.append(f"READING {name}: {condition['reading']}. "
                     f"{READINGS[condition['reading']]}")
        lines.append(f"  without B4cr's last look: {condition['reading_without_last_look']}")
    if rule := report.get("rule_for_never_started"):
        lines.append(f"\nAEP-full, prompt, crashed: {rule['run_again']} of "
                     f"{rule['executions']} run again because they never started")
    lines.append(f"disturbed runs: {report['disturbed_runs'] or 'none'}")
    if again := report.get("readings_without_disturbed_runs"):
        lines.append(f"readings without them: {again}")
    return "\n".join(lines)


def read(root: Path) -> list[dict[str, str]]:
    rows = []
    for part in ("prompt", "faulty"):
        path = root / part / "analysis" / "per-execution.csv"
        with path.open(encoding="utf-8", newline="") as handle:
            rows += list(csv.DictReader(handle))
    return rows


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("root", type=Path)
    parser.add_argument("--json", type=Path)
    arguments = parser.parse_args(argv)
    root = arguments.root
    try:
        rows = read(root)
        report = analyse(rows, misled(root),
                         disturbed_runs(root / "prompt") | disturbed_runs(root / "faulty"))
        run_again(root / "faulty")  # refuses AEP-full runs without the rule
        report["rule_for_never_started"] = effect_of_the_rule(
            [r for r in rows if r["regime"] == "crashed"], run_again(root / "prompt"))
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
