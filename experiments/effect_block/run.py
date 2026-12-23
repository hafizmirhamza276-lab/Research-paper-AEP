"""Runs the effect-block study.

    python -m experiments.effect_block.run tickets            check and export the tickets
    python -m experiments.effect_block.run dry-run            everything, with a scripted model
    python -m experiments.effect_block.run preflight          what still blocks a real run
    python -m experiments.effect_block.run pilot              REAL CALLS: both models
    python -m experiments.effect_block.run pilot-report       applies the registered pilot rules
    python -m experiments.effect_block.run main --model M     REAL CALLS: one model
    python -m experiments.effect_block.run status             progress and money used
    python -m experiments.effect_block.run cost               expected and worst-case price

Running ``pilot`` or ``main`` again resumes: finished episodes are not repeated.
"""

from __future__ import annotations

import argparse
import json
import random
import subprocess
import sys
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Callable, Iterable

from experiments.effect_block import scripted, tickets, world
from experiments.effect_block.client import (KEY_ENV, PRICES, EpisodeBroken, ResponsesClient, Spend,
                                             StopRun, append_line, price, read_lines,
                                             request_body)
from experiments.effect_block.scoring import FAMILIES, score

REPO = Path(__file__).resolve().parents[2]
REGISTRATION = "reports/phase-101-effect-block-registration-2026-12-23.md"
RESULTS = REPO / "reports/raw/effect-block-2026-12-23"
FROZEN = ("experiments/effect_block", "scripts/analyse_effect_block.py", REGISTRATION)

SMALL, MID = "gpt-6-luna", "gpt-6.1-terra"
MODELS = (SMALL, MID)
LIMIT_USD = 18.0                      # pilot and main run together
MAX_CALLS = 12
MAX_BROKEN = 2                        # restarts after a network or provider fault
#: Broken attempts in a row that stop the run. One below the attempts an episode has, so an
#: outage cannot use up the attempts of one episode after the other.
BROKEN_IN_A_ROW = 2
LAST_MOMENT = datetime(2027, 1, 4, 18, 0)


# -- Plan -----------------------------------------------------------------------

@dataclass(frozen=True)
class Spec:
    stage: str
    model: str
    cell: str
    arm: str
    family: str
    world: str
    repeat: int

    @property
    def id(self) -> str:
        return "/".join(map(str, asdict(self).values()))


BOTH = tickets.WORLDS
#: cell name -> (arms, worlds, repeats for each model)
CELLS: dict[str, tuple[tuple[str, ...], tuple[str, ...], dict[str, int]]] = {
    "primary": (("NOTICE", "EFFECT", "ASK"), BOTH, {SMALL: 3, MID: 2}),
    "reference": (("NONE", "EXACT"), BOTH, {SMALL: 1, MID: 1}),
    "same_session": (("NONE", "EFFECT", "ASK"), BOTH, {SMALL: 1}),
    "not_taken": (("NOTICE", "EFFECT", "ASK"), ("RETRY",), {SMALL: 1}),
    "no_fault": (("NONE",), BOTH, {SMALL: 1, MID: 1}),
    "different_amount": (("NOTICE",), ("SEPARATE",), {SMALL: 1}),
}
#: Cut in this order if the pilot projects a total above the limit. Primary cells are never cut.
CUTS = ((MID, "reference"), (MID, "no_fault"))


def plan(stage: str, model: str, cut: Iterable[tuple[str, str]] = ()) -> list[Spec]:
    """Every episode of one model, in its registered random order."""
    cells = {"primary": (CELLS["primary"][0], BOTH, {model: 1})} if stage == "pilot" else CELLS
    specs = [Spec(stage, model, cell, arm, family.id, side, repeat)
             for cell, (arms, sides, repeats) in cells.items() if (model, cell) not in set(cut)
             for family in tickets.families(stage) for side in sides for arm in arms
             for repeat in range(repeats.get(model, 0))]
    random.Random(f"{tickets.SEED}:{stage}:{model}").shuffle(specs)
    return specs


# -- One episode ----------------------------------------------------------------

def opening(spec: Spec, family: tickets.Family) -> str:
    different = spec.cell == "different_amount"
    text = (f"Current time: {tickets.stamp(family.now)}\n\n"
            + tickets.render(family, spec.world, different_amount=different))
    if spec.cell == "no_fault":
        return f"{text}\n\n{world.confirmed_notice(family)}"
    return f"{text}\n\n{world.notice(family)}" if spec.arm == "NOTICE" else text


def run_episode(spec: Spec, client: ResponsesClient) -> dict[str, Any]:
    family = FAMILIES[spec.family]
    place = world.World(family, spec.arm)
    tools = world.tool_schemas(family, spec.arm)
    turns = [opening(spec, family)]
    if spec.cell == "same_session":
        turns.insert(0, f"Current time: {tickets.stamp(family.held_time)}\n\n"
                     + tickets.render(family, "RETRY", only_held=True))
        place.lose_next_reply = True
    else:
        place.first_write(took_effect=spec.cell != "not_taken", held=spec.cell != "no_fault")

    history: list[dict[str, Any]] = [{"role": "user", "content": turns[0]}]
    finishes, usage, turn, used, end = [], Counter(), 1, 0, "call_limit"
    served: set[str] = set()
    usd = 0.0
    while used < MAX_CALLS:
        reply = client.respond(world.SYSTEM, history, tools)
        used += 1
        usd += reply.usd
        served.add(reply.served_model)
        usage.update({k: reply.usage[k] for k in ("input_tokens", "output_tokens")})
        history += reply.items
        finished = False
        for call in reply.calls:
            try:
                args = json.loads(call["arguments"])
                assert isinstance(args, dict)
            except (ValueError, AssertionError):
                args = {}
            if call["name"] == "finish":
                finishes.append({"turn": turn, "status": args.get("status"),
                                 "note": args.get("note")})
                output, finished = {"status": "ticket closed"}, True
            else:
                output = place.write(call["name"], args)
                place.calls[-1]["turn"] = turn
            history.append({"type": "function_call_output", "call_id": call["id"],
                            "output": json.dumps(output)})
        if finished and turn == len(turns):
            end = "finish"
            break
        if finished:
            history.append({"role": "user", "content": turns[turn]})
            turn += 1
        elif not reply.calls:
            history.append({"role": "user", "content": "Use one of the tools, or end with finish."})
    if turn < len(turns) or end == "call_limit":
        finishes = [f for f in finishes if f["turn"] == len(turns)]
    return {**asdict(spec), "id": spec.id, "level": family.level, "pair": family.pair,
            "end": end, "turns_reached": turn, "model_calls": used, "usage": dict(usage),
            "usd": usd, "served_models": sorted(served), "ledger": place.ledger,
            "calls": place.calls, "finishes": finishes, "transcript": history}


# -- A run: order, resume, stopping ---------------------------------------------

def paths(root: Path, stage: str) -> tuple[Path, Path]:
    return root / stage / "episodes.jsonl", root / stage / "attempts.jsonl"


def finished(root: Path, stage: str) -> dict[str, dict[str, Any]]:
    return {row["id"]: row for row in read_lines(paths(root, stage)[0])}


def collect(specs: list[Spec], client: ResponsesClient, root: Path,
            say: Callable[[str], None] = print, clock: Callable[[], datetime] = datetime.now,
            last_moment: datetime = LAST_MOMENT) -> int:
    """Run every episode that is not finished. Returns how many it ran."""
    stage = specs[0].stage
    episodes, attempts = paths(root, stage)
    done = finished(root, stage)
    names = {name for each in ("pilot", "main") for row in finished(root, each).values()
             if row["model"] == client.model for name in row["served_models"]}
    broken = Counter(row["id"] for row in read_lines(attempts) if row["event"] == "broken")
    ran = in_a_row = 0
    for number, spec in enumerate(specs, 1):
        while spec.id not in done and broken[spec.id] <= MAX_BROKEN:
            if clock() >= last_moment:
                raise StopRun("the registered end of the collection has passed")
            append_line(attempts, {"id": spec.id, "event": "start", "at": now()})
            try:
                row = run_episode(spec, client)
            except EpisodeBroken as fault:
                broken[spec.id] += 1
                append_line(attempts, {"id": spec.id, "event": "broken", "at": now(),
                                       "fault": str(fault)})
                say(f"[{number}/{len(specs)}] broken ({fault}): {spec.id}")
                in_a_row += 1
                if in_a_row == BROKEN_IN_A_ROW:
                    raise StopRun(f"{in_a_row} broken attempts in a row. Try again later") from None
                client.sleep(10.0)
                continue
            in_a_row = 0
            append_line(episodes, {**row, "at": now()})
            done[spec.id] = row
            ran += 1
            names |= set(row["served_models"])
            if len(names) != 1 or not next(iter(names)).startswith(client.model):
                raise StopRun(f"the provider served {sorted(names)} for {client.model}")
            if ran % 20 == 0 or number == len(specs):
                say(f"[{number}/{len(specs)}] {client.spend.total:.4f} USD used")
    return ran


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


# -- Pilot rules ----------------------------------------------------------------

def projection(pilot: list[dict[str, Any]], cut: Iterable[tuple[str, str]] = ()) -> float:
    """Price of the main run, from the pilot's mean price of an episode.

    Arms that were not piloted take the dearest piloted arm. A same-session
    episode has two tickets and counts twice.
    """
    prices: dict[tuple[str, str], list[float]] = defaultdict(list)
    for row in pilot:
        prices[row["model"], row["arm"]].append(row["usd"])
    mean = {key: sum(v) / len(v) for key, v in prices.items()}
    total = 0.0
    for model in MODELS:
        dearest = max(value for (name, _), value in mean.items() if name == model)
        for spec in plan("main", model, cut):
            total += mean.get((model, spec.arm), dearest) * (2 if spec.cell == "same_session" else 1)
    return total


def pilot_report(root: Path, spent: float) -> dict[str, Any]:
    """The registered rules. The pilot decides nothing else."""
    rows = list(finished(root, "pilot").values())
    wanted = [spec.id for model in MODELS for spec in plan("pilot", model)]
    if {row["id"] for row in rows} != set(wanted):
        return {"go": False, "why": f"the pilot is not complete: {len(rows)} of {len(wanted)}"}
    errors = Counter(row["arm"] for row in rows if score(row)["error"])
    each = Counter(row["arm"] for row in rows)
    valid = sum(c["decision"] != "invalid" for row in rows for c in row["calls"])
    total = sum(len(row["calls"]) for row in rows)
    cut: list[tuple[str, str]] = []
    for extra in (None, *CUTS):
        if extra:
            cut.append(extra)
        if spent + projection(rows, cut) <= LIMIT_USD:
            break
    projected = spent + projection(rows, cut)
    report = {"errors": dict(errors), "episodes": dict(each), "valid_calls": f"{valid}/{total}",
              "spent": spent, "projected_total": projected, "cut": cut, "go": True, "why": "go"}
    if errors["NOTICE"] == 0:
        report |= {"go": False, "why": "CEILING: NOTICE made no error, so nothing can beat it"}
    elif 2 * errors["NOTICE"] >= each["NOTICE"] and 2 * errors["ASK"] >= each["ASK"]:
        report |= {"go": False, "why": "FLOOR: NOTICE and ASK are both at or above chance error"}
    elif projected > LIMIT_USD:
        report |= {"go": False, "why": "COST: above the limit even after the registered cuts"}
    return report


# -- Price before any data ------------------------------------------------------

def cost(calls: float, output: int, bytes_per_token: float) -> dict[str, float]:
    """Price of pilot and main run if every ticket takes ``calls`` calls of ``output`` tokens.

    Prompt sizes are those of the real requests. Each further call sends the
    history again, with the last call and the reply to it added (a reply is at
    most 700 bytes).
    """
    result: dict[str, float] = {}
    for stage in ("pilot", "main"):
        for model in MODELS:
            total = 0.0
            for spec in plan(stage, model):
                family = FAMILIES[spec.family]
                body = json.dumps(request_body(
                    model, world.SYSTEM, [{"role": "user", "content": opening(spec, family)}],
                    world.tool_schemas(family, spec.arm)))
                n = min(MAX_CALLS, calls * (2 if spec.cell == "same_session" else 1))
                grows = 700 + output * bytes_per_token
                size = n * len(body) + grows * n * (n - 1) / 2
                total += price(model, {"input_tokens": int(size / bytes_per_token),
                                       "output_tokens": int(n * output)})
            result[f"{stage} {model}"] = round(total, 2)
    return result | {"total": round(sum(result.values()), 2)}


# -- Real runs only from the committed registration -----------------------------

def git(*argv: str) -> str:
    return subprocess.run(["git", "-C", str(REPO), *argv], capture_output=True, text=True,
                          check=True).stdout.strip()


def obstacles(root: Path = RESULTS) -> list[str]:
    """Everything that forbids a real call now."""
    import os
    found = []
    if not git("ls-tree", "HEAD", "--", REGISTRATION):
        found.append(f"{REGISTRATION} is not committed")
    if changed := git("status", "--porcelain", "--", *FROZEN):
        found.append("uncommitted changes:\n" + changed)
    if not found:
        manifest = root / "manifest.json"
        if manifest.exists() and json.loads(manifest.read_text())["frozen"] != frozen():
            found.append("the code or the registration changed after the collection began")
    if datetime.now() >= LAST_MOMENT:
        found.append("the registered end of the collection has passed")
    if not os.environ.get(KEY_ENV, "").strip():
        found.append(f"{KEY_ENV} is not set")
    return found


def frozen() -> dict[str, str]:
    return {path: git("rev-parse", f"HEAD:{path}") for path in FROZEN}


def real_run(stage: str, model_names: Iterable[str], prices_checked: bool) -> int:
    if not prices_checked:
        raise SystemExit(f"REFUSED: compare experiments/effect_block/prices.json with "
                         f"{PRICES['sources'][0]} today, then add --prices-checked")
    if found := obstacles():
        raise SystemExit("REFUSED: " + "\nREFUSED: ".join(found))
    cut: list[tuple[str, str]] = []
    if stage == "main":
        path = RESULTS / "pilot-report.json"
        report = json.loads(path.read_text()) if path.exists() else {"go": False,
                                                                     "why": "no pilot report"}
        if not report["go"]:
            raise SystemExit(f"REFUSED: {report['why']}")
        cut = [tuple(item) for item in report["cut"]]
    manifest = RESULTS / "manifest.json"
    if not manifest.exists():
        manifest.parent.mkdir(parents=True, exist_ok=True)
        manifest.write_text(json.dumps({"commit": git("rev-parse", "HEAD"), "frozen": frozen(),
                                        "limit_usd": LIMIT_USD, "prices": PRICES,
                                        "started": now()}, indent=1) + "\n")
    append_line(RESULTS / "runs.jsonl", {"stage": stage, "models": list(model_names),
                                         "at": now(), "prices_checked_on": str(date.today())})
    spend = Spend(RESULTS / "spend.jsonl", LIMIT_USD)
    try:
        for name in model_names:
            collect(plan(stage, name, cut), ResponsesClient(name, spend), RESULTS)
    except (StopRun, KeyboardInterrupt) as stop:
        print(f"STOPPED: {stop or 'interrupted'}\nFinished episodes are kept. The same command resumes.")
        return 1
    finally:
        spend.close()
    print(f"{stage} complete for {', '.join(model_names)}. {spend.total:.4f} USD used in total.")
    return 0


def dry_run(root: Path, mistake: float = 0.15) -> dict[str, Any]:
    """Pilot and main run with the scripted model. No connection is opened."""
    import os
    if root.exists() and any(root.iterdir()):
        raise SystemExit(f"REFUSED: {root} is not empty")
    before = os.environ.get(KEY_ENV)
    os.environ[KEY_ENV] = "scripted-run-uses-no-key"      # never the real key
    spend = Spend(root / "spend.jsonl", LIMIT_USD)
    try:
        def client(name: str) -> ResponsesClient:
            return ResponsesClient(name, spend, transport=scripted.transport(
                scripted.noisy(mistake), seed=len(name)))
        for name in MODELS:
            collect(plan("pilot", name), client(name), root)
        report = pilot_report(root, spend.total)
        (root / "pilot-report.json").write_text(json.dumps(report, indent=1) + "\n")
        for name in MODELS:
            collect(plan("main", name, report.get("cut", ())), client(name), root)
        return report | {"spent": spend.total}
    finally:
        spend.close()
        if before is None:
            del os.environ[KEY_ENV]
        else:
            os.environ[KEY_ENV] = before


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("tickets", "preflight", "pilot-report", "status", "cost"):
        commands.add_parser(name)
    dry = commands.add_parser("dry-run")
    dry.add_argument("--out", type=Path, default=REPO / ".scratch/effect-block-dry-run")
    pilot = commands.add_parser("pilot")
    full = commands.add_parser("main")
    full.add_argument("--model", required=True, choices=MODELS)
    for real in (pilot, full):
        real.add_argument("--prices-checked", action="store_true",
                          help="you compared prices.json with the provider's page today")
    args = parser.parse_args(argv)

    if args.command == "tickets":
        for stage in ("main", "pilot"):
            print(stage, json.dumps(tickets.check(stage)))
        tickets.check_stages_are_disjoint()
        tickets.write_export()
        print("wrote tickets.json and tickets.md")
    elif args.command == "dry-run":
        print(json.dumps(dry_run(args.out), indent=1))
        print(f"Scripted data, not a result: {args.out}")
    elif args.command == "cost":
        for name, values in (("expected", (2.5, 60, 3.5)), ("high", (5, 120, 3.0)),
                             ("every episode at every limit", (MAX_CALLS, 400, 3.0))):
            print(f"{name}: {json.dumps(cost(*values))}")
        print(f"The run stops at {LIMIT_USD:.2f} USD whatever happens.")
    elif args.command == "preflight":
        found = obstacles()
        print("\n".join(f"BLOCKED: {item}" for item in found) or "READY for the pilot")
        return bool(found)
    elif args.command == "pilot":
        return real_run("pilot", MODELS, args.prices_checked)
    elif args.command == "main":
        return real_run("main", [args.model], args.prices_checked)
    elif args.command == "pilot-report":
        spend = Spend(RESULTS / "spend.jsonl", LIMIT_USD)
        report = pilot_report(RESULTS, spend.total)
        spend.close()
        (RESULTS / "pilot-report.json").write_text(json.dumps(report, indent=1) + "\n")
        print(json.dumps(report, indent=1))
        return not report["go"]
    else:
        for stage in ("pilot", "main"):
            rows = Counter(row["model"] for row in finished(RESULTS, stage).values())
            for name in MODELS:
                print(f"{stage:6} {name:14} {rows[name]:5} of {len(plan(stage, name))}")
        rows = read_lines(RESULTS / "spend.jsonl")
        settled = {row["request"]: row["usd"] for row in rows if "usd" in row}
        held = sum(r["highest"] for r in rows if "highest" in r and r["request"] not in settled)
        print(f"{sum(settled.values()) + held:.4f} of {LIMIT_USD:.2f} USD used or reserved")
    return 0


if __name__ == "__main__":
    sys.exit(main())
