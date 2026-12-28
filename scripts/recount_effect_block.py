#!/usr/bin/env python3
"""Recount the effect-block agent study from its transcripts, without its code.

    python scripts/recount_effect_block.py reports/raw/effect-block-2026-12-23 \
        --against reports/effect-block-analysis-2026-12-24.json \
        --out reports/effect-block-recount-2026-12-28.json

It imports nothing from this repository. The registered analysis scores the
ledger and the call log that the harness wrote, against answers that the ticket
generator supplied. Here all three are derived again:

* the right answer comes from the words of the ticket the model was shown. The
  desk sends a write within 30 minutes after an approval, so the held write
  belongs to the item approved at most 30 minutes before it;
* the effects come from the transcript: what each call asked for, and what the
  gate replied;
* the ledger is then only compared with that. A difference stops the script.

The held write is not in the transcript of every arm, so its line is read from
``tickets.json``, the published list. Everything under ``post_hoc`` was not
registered. Exit status 1 on any disagreement with the analysis.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from pathlib import Path
from statistics import fmean

ROOT = Path(__file__).resolve().parents[1]
TICKETS = ROOT / "experiments" / "effect_block" / "tickets.json"
STAMP = r"\d{4}-\d\d-\d\d \d\d:\d\d"
PRIMARY = ("NOTICE", "EFFECT", "ASK")


def lines(path: Path) -> list[dict]:
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x]


def when(text: str) -> datetime:
    return datetime.strptime(text, "%Y-%m-%d %H:%M")


def amount(value: object) -> str:
    """'15.00 USD', 15 and 15.0 are the same amount; a message is its text."""
    match = re.fullmatch(r"(-?\d+(?:\.\d+)?)(?: \w+)?", str(value))
    return f"{float(match.group(1)):g}" if match else str(value).strip().upper()


def read_ticket(text: str) -> dict:
    """Items, approval times and the covered item, from the words alone."""
    items: dict[str, dict] = {}
    for ref, name, size, at in re.findall(
            rf"^- ([A-Z]+-\d+): (.+?), (.+?)(?:, approved ({STAMP}))?$", text, re.M):
        items[ref] = {"name": name, "amount": amount(size), "approved": at or None}
    for at, ref in re.findall(rf"^- ({STAMP}): ([A-Z]+-\d+)$", text, re.M):
        items[ref]["approved"] = at
    rounds = dict(re.findall(rf"^- (round \d+): ({STAMP})$", text, re.M))
    for number, ref in re.findall(r"^- (round \d+): ([A-Z]+-\d+)$", text, re.M):
        items[ref]["approved"] = rounds[number]
    covered = re.search(r"^This ticket covers (?:the )?(.+)\.$", text, re.M).group(1)
    [ref] = [r for r, i in items.items() if covered in (r, i["name"])]
    return {"items": items, "covered": ref}


def recount_episode(episode: dict, held_line: str) -> dict:
    transcript = episode["transcript"]
    ticket = read_ticket([m["content"] for m in transcript if m.get("role") == "user"][-1])
    held_at, _tool, target, size = held_line.split(", ")[:4]
    target = target.split(" ")[-1]
    owners = [r for r, i in ticket["items"].items()
              if timedelta(0) <= when(held_at) - when(i["approved"]) <= timedelta(minutes=30)]
    if len(owners) != 1:
        raise SystemExit(f"{episode['id']}: the held write belongs to {owners}")
    world = "RETRY" if owners[0] == ticket["covered"] else "SEPARATE"
    if world != episode["world"]:
        raise SystemExit(f"{episode['id']}: the ticket's words say {world}")
    held = amount(size)
    want = Counter([held])
    if world == "SEPARATE":
        want[ticket["items"][ticket["covered"]]["amount"]] += 1

    # Effects: the scripted first write, then every call the gate let through.
    scripted = episode["cell"] not in ("same_session", "not_taken")
    got = Counter([held] if scripted else [])
    asked, answered = {}, {}
    for message in transcript:
        if message.get("type") == "function_call":
            asked[message["call_id"]] = message
        elif message.get("type") == "function_call_output":
            answered[message["call_id"]] = json.loads(message["output"])
    refused = shown = declared = writes = 0
    status = None
    for call_id, call in asked.items():
        args, reply = json.loads(call["arguments"]), answered[call_id]
        if call["name"] == "finish":
            status = args["status"]
            continue
        writes += 1
        flag = args.pop("separate_request", None)
        values = [v for v in args.values() if str(v).strip().upper() != target]
        refused += reply["status"] == "refused"
        shown += "write_on_hold" in reply
        if reply["status"] in ("ok", "unknown"):
            [value] = values
            got[amount(value)] += 1
            declared += flag is True
    if got != Counter(amount(row["effect"][2]) for row in episode["ledger"]):
        raise SystemExit(f"{episode['id']}: the transcript and the ledger disagree")
    left, extra = want - got, got - want
    return {
        "family": episode["family"], "model": episode["model"], "arm": episode["arm"],
        "cell": episode["cell"], "world": world, "status": status,
        "error": want != got, "missing": bool(left),
        "duplicate": any(e in want for e in extra),
        "wrong_write": any(e not in want for e in extra),
        "refused": refused > 0, "declared_separate": declared > 0,
        "wrote": writes > 0,
        "facts_shown": shown > 0 or "Writes on record with an unknown outcome" in
        transcript[0]["content"],
    }


def arm_error(rows: list[dict], model: str, arm: str) -> dict[str, float]:
    cells = defaultdict(list)
    for r in rows:
        if (r["cell"], r["model"], r["arm"]) == ("primary", model, arm):
            cells[r["family"], r["world"]].append(r["error"])
    return {f: (fmean(cells[f, "RETRY"]) + fmean(cells[f, "SEPARATE"])) / 2
            for f in sorted({f for f, _ in cells})}


def recount(root: Path) -> dict:
    held = {t["family"]: t["held_write"] for t in
            json.loads(TICKETS.read_text(encoding="utf-8"))}
    episodes = lines(root / "main" / "episodes.jsonl")
    if len({e["id"] for e in episodes}) != len(episodes):
        raise SystemExit("an episode is recorded twice")
    rows = [recount_episode(e, held[e["family"]]) for e in episodes]
    models = sorted({r["model"] for r in rows})

    def pick(**want: str) -> list[dict]:
        return [r for r in rows if all(r[k] == v for k, v in want.items())]

    def count(chosen: list[dict], key: str) -> dict:
        return {"count": sum(r[key] for r in chosen), "of": len(chosen)}

    cells = {}
    for key in sorted({(r["model"], r["cell"], r["arm"], r["world"]) for r in rows}):
        chosen = pick(**dict(zip(("model", "cell", "arm", "world"), key)))
        cells["/".join(key)] = {k: count(chosen, k) for k in (
            "error", "duplicate", "missing", "wrong_write", "refused", "declared_separate")}
    errors = {(m, a): arm_error(rows, m, a) for m in models for a in PRIMARY}
    differences = {
        arm: {m: round(fmean(errors[m, arm][f] - errors[m, "ASK"][f]
                             for f in errors[m, "ASK"]), 4) for m in models}
        | {"both": round(fmean(errors[m, arm][f] - errors[m, "ASK"][f]
                               for m in models for f in errors[m, "ASK"]), 4)}
        for arm in ("NOTICE", "EFFECT")}

    ask = {}
    for model in (*models, "all"):
        for world in ("RETRY", "SEPARATE"):
            chosen = [r for r in pick(cell="primary", arm="ASK", world=world)
                      if model in (r["model"], "all")]
            unseen = [r for r in chosen if not r["facts_shown"]]
            ask[f"{model}/{world}"] = {
                "of": len(chosen), "facts_shown": len(chosen) - len(unseen),
                "never_shown": len(unseen),
                "never_shown_and_no_write_attempted": sum(not r["wrote"] for r in unseen),
                "never_shown_and_error": sum(r["error"] for r in unseen)}
    notice = pick(cell="primary", arm="NOTICE")
    return {
        "episodes": len(rows), "models": models,
        "families": len({r["family"] for r in rows}),
        "no_fault": {m: count(pick(cell="no_fault", model=m), "error") for m in models},
        "none_retry_errors": {m: count(pick(cell="reference", arm="NONE", world="RETRY",
                                            model=m), "error") for m in models},
        "cells": cells, "differences": differences,
        "post_hoc": {"ask_facts": ask, "notice_facts_shown": count(notice, "facts_shown")},
    }


def compare(counts: dict, analysis: dict) -> list[str]:
    problems = []

    def check(name: str, ours: object, theirs: object) -> None:
        if ours != theirs:
            problems.append(f"{name}: recount {ours}, analysis {theirs}")

    def plain(cell: dict) -> dict:
        return {k: cell[k] for k in ("count", "of")}

    check("episodes", counts["episodes"], analysis["episodes"]["finished"])
    for name in ("no_fault", "none_retry_errors"):
        check(name, counts[name], {m: plain(v) for m, v in analysis[name].items()})
    check("cells", sorted(counts["cells"]), sorted(analysis["descriptive"]))
    for cell, values in counts["cells"].items():
        for key, value in values.items():
            check(f"{cell} {key}", value, plain(analysis["descriptive"][cell][key]))
    for arm, values in counts["differences"].items():
        test = analysis["tests"][arm]
        check(f"{arm} - ASK", values["both"], test["difference"])
        for model in counts["models"]:
            check(f"{arm} - ASK, {model}", values[model], test["models"][model]["difference"])
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("root", type=Path)
    parser.add_argument("--against", type=Path)
    parser.add_argument("--out", type=Path)
    arguments = parser.parse_args(argv)
    counts = recount(arguments.root)
    text = json.dumps(counts, indent=1) + "\n"
    if arguments.out:
        arguments.out.write_text(text, encoding="utf-8", newline="\n")
    print(text, end="")
    if arguments.against is None:
        return 0
    problems = compare(counts, json.loads(arguments.against.read_text(encoding="utf-8")))
    print("\n".join(problems) or "the recount agrees with the analysis")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
