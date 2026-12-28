r"""Analysis of B4c and B4r beside AEP-full, fixed before any data exists.

    .venv/bin/python -m experiments.analyze \
        --results-root experiments/results/reviewer-baselines-2026-12-28
    .venv/bin/python scripts/analyse_reviewer_baselines.py \
        experiments/results/reviewer-baselines-2026-12-28

Registration: ``reports/phase-report-107-reviewer-baselines-prediction-2026-12-28.md``.
The first command computes the paper's own metrics per execution, unchanged. This one
counts them, gives every execution one fate (``scripts/completion_by_system.py``) and
prints the registered reading of each baseline. It compares nothing with an earlier
collection.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from experiments.harness.events import read_events  # noqa: E402
from experiments.record_loss import MAX_CLOCK_JUMP_SECONDS  # noqa: E402
from experiments.statistics import wilson_interval, wilson_upper_bound  # noqa: E402
from scripts.completion_by_system import (  # noqa: E402
    CLASSES,
    FATES,
    SHARED_CRASH_POINTS,
    fate,
    summary,
)
from scripts.run_reviewer_baselines import (  # noqa: E402
    EXECUTIONS_PER_RUN,
    RUNS_PER_CELL,
    SYSTEMS,
)

AEP, B4C, B4R = SYSTEMS
AUTH, POSITIVE, NONE = CLASSES
PER_CLASS = len(SHARED_CRASH_POINTS) * RUNS_PER_CELL * EXECUTIONS_PER_RUN
PER_CLASS_CRASH_FREE = RUNS_PER_CELL * EXECUTIONS_PER_RUN

READINGS = {
    "AEP_FAILS": "AEP-full lost an effect or duplicated one undetected. Its detection "
                 "claim fails here, whatever the baselines did.",
    "INCOMPLETE": "A cell is short of its registered executions. No claim.",
    # B4c
    "B4C_FAILS_SILENTLY": "B4c lost an effect or duplicated one undetected: recording "
                          "'unknown' did not make its failures visible. The prediction "
                          "is refuted.",
    "B4C_DETECTS_BUT_ASKS_MORE": "B4c had no silent failure. On AUTH and POS-ONLY "
        "it declared more executions ambiguous than AEP-full. One word in the record "
        "gives detection; the read-back gives the resolution.",
    "B4C_AS_GOOD_AS_AEP": "B4c had no silent failure, and its share of declared ambiguities "
        "on AUTH and POS-ONLY was not clearly above AEP-full's. In both respects this "
        "cell shows no advantage of AEP-full over B4b with one word changed.",
    # B4r
    "B4R_FAILS_ONLY_WITHOUT_AN_ANSWER": "B4r had no silent failure on AUTH and "
        "POS-ONLY and at least one on NONE. Reading back before the retry is enough in "
        "the first case and not in the second.",
    "B4R_NEVER_FAILS_SILENTLY": "B4r had no silent failure on any class, including the "
        "one without a read-back. The prediction is refuted, and AEP-full shows no "
        "advantage in detection over it.",
    "B4R_FAILS_ALTHOUGH_IT_ASKS": "B4r failed silently where the provider can answer. "
        "The prediction is refuted: asking first is not enough.",
}


class Refused(Exception):
    """The data is not the registered collection."""


def silent(cell: dict[str, Any]) -> int:
    """Executions with a failure that the system's record does not show."""
    return cell["fates"]["duplicate"] + cell["fates"]["lost"]


def reading_b4c(crashed: dict[str, dict[str, Any]]) -> str:
    if any(silent(crashed[B4C][c]) for c in CLASSES):
        return "B4C_FAILS_SILENTLY"
    asked = [ambiguity_interval(crashed[s], (AUTH, POSITIVE)) for s in (AEP, B4C)]
    return ("B4C_DETECTS_BUT_ASKS_MORE" if asked[1][0] > asked[0][1]
            else "B4C_AS_GOOD_AS_AEP")


def reading_b4r(crashed: dict[str, dict[str, Any]]) -> str:
    if any(silent(crashed[B4R][c]) for c in (AUTH, POSITIVE)):
        return "B4R_FAILS_ALTHOUGH_IT_ASKS"
    return ("B4R_FAILS_ONLY_WITHOUT_AN_ANSWER" if silent(crashed[B4R][NONE])
            else "B4R_NEVER_FAILS_SILENTLY")


def ambiguity_interval(classes: dict[str, Any], names) -> tuple[float, float]:
    """95% Wilson interval of the share declared ambiguous, over the named classes.

    Two intervals that do not overlap differ at well below the 5% level.
    """
    return wilson_interval(sum(classes[c]["fates"]["ambiguous"] for c in names),
                           sum(classes[c]["executions"] for c in names))


def run_again(root: Path) -> set[str]:
    """The AEP-full executions the harness ran again because they never started.

    Every crashed AEP-full run must have been collected under that rule; one that was
    not belongs to another experiment.
    """
    again: set[str] = set()
    for path in sorted(root.glob("*/summary.json")):
        config = json.loads((path.parent / "run-config.json").read_text(encoding="utf-8"))
        if config["system"] != AEP or not config["crash_point"]:
            continue
        if not config.get("rerun_never_started"):
            raise Refused(f"{path.parent.name} was collected without the rule that runs "
                          "an execution again that never started")
        again.update(json.loads(path.read_text(encoding="utf-8"))["run_again"])
    return again


def effect_of_the_rule(rows: list[dict[str, str]], again: set[str]) -> dict[str, Any]:
    """AEP-full's completion, crashed, and what the matrix's rule would have made of it."""
    mine = [r for r in rows if r["system"] == AEP and r["crash_point"] != "none"]
    if missing := again - {r["execution_id"] for r in mine}:
        raise Refused(f"executions that were run again are not in the table: {missing}")
    done = {r["execution_id"] for r in mine if fate(r) == "completed"}
    return {"executions": len(mine), "run_again": len(again), "completed": len(done),
            "completed_under_the_old_rule": len(done - again)}


def disturbed_runs(root: Path) -> dict[str, str]:
    """Runs during which the computer slept or Redis was replaced. Clocks only."""
    found = {}
    for line in (root / "matrix-progress.jsonl").read_text(encoding="utf-8").splitlines():
        entry = json.loads(line)
        if entry.get("coordinator_restarted_unexpectedly"):
            found[entry["run_id"]] = "Redis was restarted"
    for path in sorted(root.glob("*/events.jsonl")):
        clocks = sorted((e["monotonic_ns"] / 1e9, e["wall_ms"] / 1e3)
                        for e in read_events(path) if "monotonic_ns" in e and "wall_ms" in e)
        ahead = [wall - monotonic for monotonic, wall in clocks]
        if ahead and max(ahead) - min(ahead) > MAX_CLOCK_JUMP_SECONDS:
            found[path.parent.name] = (f"the clocks moved apart by "
                                       f"{max(ahead) - min(ahead):.1f} s")
    return found


def table(rows: list[dict[str, str]]) -> dict[str, dict[str, Any]]:
    result: dict[str, dict[str, Any]] = {}
    for system in SYSTEMS:
        mine = [r for r in rows if r["system"] == system]
        groups = {c: [r for r in mine if r["response_class"] == c] for c in CLASSES}
        if not all(groups.values()):
            raise Refused(f"{system} has no executions in one of the classes")
        result[system] = {c: summary(g) for c, g in groups.items()} | {"ALL": summary(mine)}
        for cell in result[system].values():
            n = cell["executions"]
            cell["silent_failures"] = silent(cell)
            cell["intervals_95"] = {
                "silent": wilson_interval(silent(cell), n),
                "ambiguous": wilson_interval(cell["fates"]["ambiguous"], n),
                "completed": wilson_interval(cell["fates"]["completed"], n)}
            cell["upper_bound_95_if_zero"] = wilson_upper_bound(0, n)
    return result


def readings(crashed, *, complete: bool) -> dict[str, str]:
    """One per baseline. An AEP failure is never set aside as incomplete."""
    if any(silent(crashed[AEP][c]) for c in CLASSES):
        return {B4C: "AEP_FAILS", B4R: "AEP_FAILS"}
    if not complete:
        return {B4C: "INCOMPLETE", B4R: "INCOMPLETE"}
    return {B4C: reading_b4c(crashed), B4R: reading_b4r(crashed)}


def analyse(rows: list[dict[str, str]], disturbed: dict[str, str]) -> dict[str, Any]:
    if {r["system"] for r in rows} != set(SYSTEMS):
        raise Refused(f"systems {sorted({r['system'] for r in rows})}")
    if {r["crash_point"] for r in rows} != {*SHARED_CRASH_POINTS, "none"}:
        raise Refused(f"crash points {sorted({r['crash_point'] for r in rows})}")

    def one(chosen: list[dict[str, str]], *, whole: bool) -> dict[str, Any]:
        crashed = table([r for r in chosen if r["crash_point"] != "none"])
        free = table([r for r in chosen if r["crash_point"] == "none"])
        complete = not whole or all(
            t[s][c]["executions"] == n for t, n in ((crashed, PER_CLASS),
                                                    (free, PER_CLASS_CRASH_FREE))
            for s in SYSTEMS for c in CLASSES)
        return {"crashed": crashed, "crash_free": free, "complete": complete,
                "readings": readings(crashed, complete=complete)}

    report = one(rows, whole=True)
    report["disturbed_runs"] = disturbed
    if disturbed:
        kept = [r for r in rows if r["run_id"] not in disturbed]
        report["without_disturbed_runs"] = one(kept, whole=False)
        report["readings_agree_without_them"] = (
            report["without_disturbed_runs"]["readings"] == report["readings"])
    return report


def render(report: dict[str, Any]) -> str:
    lines = []
    for name in ("crashed", "crash_free"):
        lines += ["", name, f"{'system':<38}{'class':<24}{'n':>4}"
                  + "".join(f"{f[:12]:>14}" for f in FATES)]
        for system, classes in report[name].items():
            for c, cell in classes.items():
                n = cell["executions"]
                lines.append(f"{system:<38}{c:<24}{n:>4}" + "".join(
                    f"{cell['fates'][f]:>7}{cell['fates'][f] / n:>7.1%}" for f in FATES))
    if rule := report.get("rule_for_never_started"):
        lines.append(f"\nAEP-full, crashed: {rule['run_again']} of {rule['executions']} run "
                     f"again because they never started. Completed {rule['completed']}; under "
                     f"the matrix's rule {rule['completed_under_the_old_rule']}")
    lines.append(f"\ncomplete: {report['complete']}   disturbed runs: "
                 f"{report['disturbed_runs'] or 'none'}")
    if report["disturbed_runs"]:
        lines.append("readings are the same without them: "
                     f"{report['readings_agree_without_them']}")
    lines += [f"READING {system}: {r}. {READINGS[r]}"
              for system, r in report["readings"].items()]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("root", type=Path)
    parser.add_argument("--json", type=Path)
    arguments = parser.parse_args(argv)
    with (arguments.root / "analysis" / "per-execution.csv").open(
            encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    try:
        report = analyse(rows, disturbed_runs(arguments.root))
        report["rule_for_never_started"] = effect_of_the_rule(rows, run_again(arguments.root))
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
