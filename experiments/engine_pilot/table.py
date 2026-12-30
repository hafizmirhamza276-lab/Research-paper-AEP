"""Counts of one pilot session, as a Markdown table. Counts only, no statistics.

    python -m experiments.engine_pilot.table .scratch/phase-111/pilot-<time>
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from experiments.engine_pilot.harness import CELLS, LOSSES


def controls(rows: list[dict]) -> list[str]:
    """What is wrong with the controls. Empty means both passed.

    (a) With a crash alone, every record that was seen before is still there.
    (b) With certain loss, no record is.
    """
    wrong = []
    for name, faults, wanted in (("(a) crash", ("crash",), True),
                                 ("(b) certain loss", ("certain_loss",), False)):
        chosen = [r for r in rows if r["fault"] in faults and r["point"] == "after_commit"]
        if not chosen:
            wrong.append(f"{name}: not run")
        for r in chosen:
            if r["problems"]:
                wrong.append(f"{name}: {r['execution']} not delivered")
            elif r["record_after"] is not wanted:
                wrong.append(f"{name}: {r['execution']}: record present is "
                             f"{r['record_after']}, wanted {wanted}")
    return wrong


def render(session: Path) -> str:
    rows = [json.loads(line) for line in
            (session / "executions.jsonl").read_text().splitlines()]
    lines = []
    if not all(r["real_device"] for r in rows):
        lines += ["**SELFTEST: no real fault. These are not results.**", ""]
    lines += ["| configuration | point | fault | run | delivered | record lost | "
              "effect applied twice or more | workflow unknown after restart |",
              "|---|---|---|---|---|---|---|---|"]
    for config, point, fault in CELLS:
        cell = [r for r in rows if (r["config"], r["point"], r["fault"])
                == (config, point, fault)]
        good = [r for r in cell if not r["problems"]]
        lost = (sum(not r["record_after"] for r in good) if point == "after_commit"
                else "none was written")
        lines.append(
            f"| {config} | {point} | {fault} | {len(cell)} | {len(good)} | {lost} | "
            f"{sum(r['effects_after'] > 1 for r in good)} | "
            f"{sum(r['outcome'] != 'completed' for r in good)} |")
    wrong = controls(rows)
    lines += ["", "Controls: " + ("both passed." if not wrong else
              "FAILED, do not interpret the other cells.\n- " + "\n- ".join(wrong))]
    cuts = sorted(r["cut_ms"] for r in rows if r["fault"] in LOSSES and not r["problems"])
    if cuts:
        lines.append(f"Time from the point to a refused write: {cuts[0]} to {cuts[-1]} ms.")
    return "\n".join(lines)


if __name__ == "__main__":
    print(render(Path(sys.argv[1])))
