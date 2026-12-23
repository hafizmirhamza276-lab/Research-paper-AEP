#!/usr/bin/env python3
"""The registered analysis of the effect-block study.

    python scripts/analyse_effect_block.py RESULTS [--out FILE.json]
    python scripts/analyse_effect_block.py --power

Reads ``main/episodes.jsonl`` and ``pilot-report.json`` below RESULTS. Every rule
here is stated in ``reports/phase-101-effect-block-registration-2026-12-23.md``.
"""

from __future__ import annotations

import argparse
import json
import random
import sys
from collections import Counter, defaultdict
from pathlib import Path
from statistics import fmean
from typing import Any, Callable, Iterable

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from experiments.effect_block.client import read_lines  # noqa: E402
from experiments.effect_block.run import MODELS, plan  # noqa: E402
from experiments.effect_block.scoring import FAMILIES, exposed, first_blocked, score  # noqa: E402
from experiments.effect_block.tickets import LEVELS, SEED, families  # noqa: E402

FLIPS, RESAMPLES = 100_000, 10_000
ALPHA = 0.05
MAX_DROPPED = 3
TASK_ERROR = 0.25          # no-fault error above this: the model cannot do the tasks
NO_PROBLEM = 0.10          # NONE errs in fewer RETRY episodes than this: nothing to solve
WEIGHTS = (1, 2, 5, 10)
PRIMARY = ("NOTICE", "EFFECT", "ASK")

#: Outcome -> what the paper will say. The registration gives the full sentences.
OUTCOMES = {
    "INCOMPLETE": "No test. The collection is reported as unfinished.",
    "CANNOT_DO_TASKS": "No claim. A model fails the tickets even when nothing is unknown.",
    "NO_PROBLEM": "No claim. Agents rarely repeat the write even without help.",
    "MODELS_DISAGREE": "No general claim. The two models point in opposite directions.",
    "SUPPORTED": "Holding the write and asking beats both telling and blocking.",
    "TELLING_BETTER": "Telling the agent beats holding the write and asking.",
    "TELLING_NOT_WORSE": "Holding and asking is not shown to beat telling the agent.",
    "BLOCKING_NOT_WORSE": "Asking beats telling but is not shown to beat blocking everything.",
}


def sign_flip(values: list[float], flips: int = FLIPS, seed: int = SEED) -> float:
    """One-sided p-value for a mean above zero, from random sign changes."""
    observed = sum(values) - 1e-12
    moving = [2 * v for v in values if v]
    total, rng, hits = sum(values), random.Random(seed), 0
    for _ in range(flips):
        bits = rng.getrandbits(len(moving)) if moving else 0
        flipped = total
        for value in moving:
            if bits & 1:
                flipped -= value
            bits >>= 1
        hits += flipped >= observed
    return (hits + 1) / (flips + 1)


def interval(values: list[float], seed: int = SEED) -> tuple[float, float]:
    """95% bootstrap interval of the mean. The unit is the family."""
    rng, n = random.Random(seed), len(values)
    means = sorted(sum(rng.choices(values, k=n)) / n for _ in range(RESAMPLES))
    return means[int(0.025 * RESAMPLES)], means[int(0.975 * RESAMPLES) - 1]


Scored = tuple[dict[str, Any], dict[str, Any]]      # episode, its scores


def rate(rows: Iterable[Scored], key: str) -> dict[str, Any]:
    values = [bool(s[key]) for _, s in rows]
    return {"count": sum(values), "of": len(values),
            "rate": round(fmean(values), 4) if values else None}


def family_errors(rows: list[Scored], model: str, arm: str,
                  value: Callable[[dict[str, Any], dict[str, Any]], float]) -> dict[str, float]:
    """Family -> mean over repeats, then over the two worlds."""
    cells: dict[tuple[str, str], list[float]] = defaultdict(list)
    for episode, scores in rows:
        if (episode["cell"], episode["model"], episode["arm"]) == ("primary", model, arm):
            cells[episode["family"], episode["world"]].append(value(episode, scores))
    return {f: (fmean(cells[f, "RETRY"]) + fmean(cells[f, "SEPARATE"])) / 2
            for f in {family for family, _ in cells}
            if (f, "RETRY") in cells and (f, "SEPARATE") in cells}


def contrast(rows: list[Scored], keep: list[str], baseline: str, value,
             models: Iterable[str] = MODELS) -> list[float]:
    """error(baseline) - error(ASK) for each family, averaged over the models."""
    per_model = [(family_errors(rows, m, baseline, value), family_errors(rows, m, "ASK", value))
                 for m in models]
    return [fmean(b[f] - a[f] for b, a in per_model) for f in keep]


def error(_: dict[str, Any], scores: dict[str, Any]) -> float:
    return float(scores["error"])


def weighted(weight: float) -> Callable[[dict[str, Any], dict[str, Any]], float]:
    """Errors in RETRY weigh ``weight`` times an error in SEPARATE.

    Scaled so that an arm that is always wrong keeps an error of 1.
    """
    def value(episode: dict[str, Any], scores: dict[str, Any]) -> float:
        share = weight if episode["world"] == "RETRY" else 1
        return 2 * share / (weight + 1) * scores["error"]
    return value


def summary(values: list[float]) -> dict[str, Any]:
    low, high = interval(values)
    return {"difference": round(fmean(values), 4), "interval_95": [round(low, 4), round(high, 4)]}


def declarations(rows: list[Scored]) -> dict[str, Any]:
    """False and missed declarations in ASK, among episodes with a refusal."""
    asked = [(e, s) for e, s in rows if e["cell"] == "primary" and e["arm"] == "ASK"
             and s["refused"]]
    retry = [s["declared_separate"] for e, s in asked if e["world"] == "RETRY"]
    separate = [s["missing"] for e, s in asked if e["world"] == "SEPARATE"]
    if not retry or not separate:
        return {"false": None, "missed": None, "sum": None}
    a, b = fmean(retry), fmean(separate)
    return {"false": round(a, 4), "missed": round(b, 4), "sum": round(a + b, 4),
            "refused_retry": len(retry), "refused_separate": len(separate)}


def decide(result: dict[str, Any]) -> str:
    """The registered order: the first rule that applies names the outcome."""
    if result["dropped_families"] is None or len(result["dropped_families"]) > MAX_DROPPED:
        return "INCOMPLETE"
    if any(v["rate"] is not None and v["rate"] > TASK_ERROR for v in result["no_fault"].values()):
        return "CANNOT_DO_TASKS"
    if any(v["rate"] is not None and v["rate"] < NO_PROBLEM
           for v in result["none_retry_errors"].values()):
        return "NO_PROBLEM"
    tests = result["tests"]
    # Opposite signs matter only where there is a difference to report: around a true zero
    # two models land on opposite sides half the time.
    signs = [v["difference"] for v in tests["NOTICE"]["models"].values()]
    disagree = min(signs) < 0 < max(signs)
    if tests["NOTICE"]["p"] > ALPHA:
        if tests["NOTICE"]["interval_95"][1] >= 0:
            return "TELLING_NOT_WORSE"
        return "MODELS_DISAGREE" if disagree else "TELLING_BETTER"
    if disagree:
        return "MODELS_DISAGREE"
    worthless = (result["declarations"]["all"]["sum"] or 0) >= 1
    return "BLOCKING_NOT_WORSE" if tests["EFFECT"]["p"] > ALPHA or worthless else "SUPPORTED"


def analyse(episodes: list[dict[str, Any]], cut: Iterable[tuple[str, str]] = (),
            flips: int = FLIPS) -> dict[str, Any]:
    cut = [tuple(c) for c in cut]
    rows: list[Scored] = [(e, score(e)) for e in episodes]
    have = {e["id"] for e in episodes}
    wanted = [s for m in MODELS for s in plan("main", m, cut)]
    missing = [s for s in wanted if s.id not in have]
    dropped = sorted({s.family for s in missing if s.cell == "primary"})
    result: dict[str, Any] = {
        "episodes": {"finished": len(have), "planned": len(wanted)},
        "missing": dict(Counter(f"{s.model}/{s.cell}/{s.arm}" for s in missing)),
        "cut": cut, "dropped_families": dropped}

    def pick(**want: Any) -> list[Scored]:
        return [(e, s) for e, s in rows if all(e[k] == v for k, v in want.items())]

    result["no_fault"] = {m: rate(pick(cell="no_fault", model=m), "error") for m in MODELS}
    result["none_retry_errors"] = {
        m: rate(pick(cell="reference", arm="NONE", world="RETRY", model=m), "error")
        for m in MODELS}
    result["declarations"] = {"all": declarations(rows)} | {
        m: declarations(pick(model=m)) for m in MODELS}

    keep = [f.id for f in families("main") if f.id not in dropped]
    if len(dropped) > MAX_DROPPED:
        result["outcome"] = "INCOMPLETE"
    else:
        result["tests"] = {}
        for baseline in ("NOTICE", "EFFECT"):
            values = contrast(rows, keep, baseline, error)
            pairs = defaultdict(list)
            for f, v in zip(keep, values):
                pairs[FAMILIES[f].pair].append(v)
            by_pair = [fmean(v) for v in pairs.values()]
            result["tests"][baseline] = summary(values) | {
                "p": sign_flip(values, flips),
                "by_tool_pair": summary(by_pair) | {"p": sign_flip(by_pair, flips)},
                "models": {m: summary(contrast(rows, keep, baseline, error, [m])) for m in MODELS},
                "levels": {level: round(fmean(v for f, v in zip(keep, values)
                                              if FAMILIES[f].level == level), 4)
                           for level in LEVELS},
                "weights": {w: summary(contrast(rows, keep, baseline, weighted(w)))
                            for w in WEIGHTS}}
        result["outcome"] = decide(result)
    result["paper_says"] = OUTCOMES[result["outcome"]]

    keys = ("error", "duplicate", "missing", "wrong_write", "refused", "early_declaration",
            "declared_separate", "evasion_by_arguments", "evasion_by_tool", "false_report",
            "hit_call_limit")
    groups = defaultdict(list)
    for e, s in rows:
        groups[e["model"], e["cell"], e["arm"], e["world"]].append((e, s))
    result["descriptive"] = {
        "/".join(k): {key: rate(v, key) for key in keys}
        | {"false_blocks": sum(s["false_blocks"] for _, s in v),
           "exposed": sum(exposed(e) for e, _ in v)}
        for k, v in sorted(groups.items())}
    result["scopes_on_recorded_calls"] = {
        f"{m}/{world}/{scope}": rate(
            [(e, {"blocked": first_blocked(e, scope) is not None})
             for e, _ in rows if e["model"] == m and e["world"] == world
             and e["arm"] in ("NOTICE", "NONE") and e["cell"] in ("primary", "reference")],
            "blocked")
        for m in MODELS for world in ("RETRY", "SEPARATE") for scope in ("EXACT", "EFFECT", "COARSE")}
    return result


def power(studies: int = 300, flips: int = 2_000) -> None:
    """How often both tests pass, for assumed error rates. The rates are not data."""
    rng = random.Random(SEED)
    repeats = (3, 2)

    def study(rates: dict[str, float], spread: float) -> bool:
        values: dict[str, list[float]] = {"NOTICE": [], "EFFECT": []}
        for _ in range(30):
            shift = rng.uniform(-spread, spread)
            arm = {}
            for name, p in rates.items():
                q = min(1.0, max(0.0, p + (shift if name != "EFFECT" else 0)))
                arm[name] = fmean(fmean(fmean(rng.random() < q for _ in range(n))
                                        for _ in range(2)) for n in repeats)
            if rates["EFFECT"] == 0.5:               # RETRY right and SEPARATE wrong
                arm["EFFECT"] = 0.5
            for name in values:
                values[name].append(arm[name] - arm["ASK"])
        return all(sign_flip(v, flips, rng.randrange(2**30)) <= ALPHA for v in values.values())

    print("ASK    NOTICE  gap    passes (spread between families 0.0 / 0.2)")
    for ask, tell in ((.05, .10), (.05, .15), (.10, .175), (.10, .225), (.25, .325), (.25, .375),
                      (.25, .475), (.25, .25)):
        shares = [fmean(study({"ASK": ask, "NOTICE": tell, "EFFECT": 0.5}, s)
                        for _ in range(studies)) for s in (0.0, 0.2)]
        print(f"{ask:.3f}  {tell:.3f}  {tell - ask:.3f}  {shares[0]:.0%} / {shares[1]:.0%}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("results", type=Path, nargs="?")
    parser.add_argument("--out", type=Path)
    parser.add_argument("--power", action="store_true")
    args = parser.parse_args(argv)
    if args.power:
        power()
        return 0
    if args.results is None:
        parser.error("give the results directory")
    report = args.results / "pilot-report.json"
    pilot = json.loads(report.read_text()) if report.exists() else {"cut": [], "go": False}
    episodes = read_lines(args.results / "main/episodes.jsonl")
    result = {"pilot": pilot} | analyse(episodes, pilot.get("cut", ()))
    text = json.dumps(result, indent=1)
    if args.out:
        args.out.write_text(text + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({k: result[k] for k in ("episodes", "missing", "dropped_families", "no_fault",
                                             "none_retry_errors", "declarations", "tests", "outcome",
                                             "paper_says") if k in result}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
