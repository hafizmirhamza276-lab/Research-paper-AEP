"""Phase 91: the N1 benefit under foreign writers against exp(-rho W).

EXPLORATORY AND POST HOC. No hypothesis, interval or refutation condition for
this comparison was registered. What the N1 pre-registration does contain is a
pooled *point prediction* of the same form, removable_C x mean exp(-rho W),
marked there "reported, not deciding"; ``h2_prime.per_rho[0]
.predicted_per_crash_point`` of the frozen analysis is its per-crash-point
version. The comparison with the observed counts, the intervals, the tick
correction and the diagnostics below were all written after the data were seen.
They change none of the four N1 verdicts.

The law
-------
A removable execution (no effect applied) keeps its refutation iff no foreign
increment becomes visible between its two aggregate reads. With arrivals from a
Poisson process of rate rho, independent of the window W, that has probability
exp(-rho W), so a group keeps the mean of exp(-rho W_i) over its executions.
Nothing is fitted: rho is the configured rate and W_i are measured read times.

The ticks
---------
The harness delivers arrivals in ticks. A tick makes visible, at its end, what
arrived since the previous tick. The increments between the two reads are
therefore the arrivals of (T_i, T_j], with T_i the last tick at or before the
first read and T_j the last at or before the second. Given the tick times the
law is exact with the *covered* time C = T_j - T_i in place of W, and |C - W| is
below one tick period.

Inputs (read only, all frozen): ``summary.json``, ``run-config.json``,
``events.jsonl`` and ``ground_truth.run.jsonl`` of every arm-N run with
rho > 0 under the N1 results root. SQLite files are not opened.

Output: one JSON with a row per execution that has both reads, and the results
computed from those rows. ``scripts/paper_tables.py`` turns it into macros and
``scripts/check_n1_benefit_law.py`` recomputes it.

Usage::

    uv run --frozen python scripts/analyse_n1_benefit_law.py \\
        --results-root experiments/results/n1-negative-only-2026-12-15 \\
        --json reports/raw/phase91-n1-benefit-law.json
"""

from __future__ import annotations

import argparse
import json
import math
import random
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any, Iterable, Sequence

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:  # pragma: no cover
    sys.path.insert(0, str(REPO_ROOT))

from experiments.statistics import (  # noqa: E402
    DEFAULT_BOOTSTRAP_SEED,
    DEFAULT_RESAMPLES,
    quantile,
)
from scripts.analyse_n1 import ARM_N, CRASH_POINTS, InputError  # noqa: E402

SCHEMA = "aep.n1-benefit-law/1"
STATUS = "EXPLORATORY, POST HOC"
#: ``FOREIGN_TICK_SECONDS`` of the harness runner. Used only for the first tick
#: of a run, whose start is not logged. A test holds the two equal.
FIRST_TICK_SECONDS = 1.0
#: The provider seeds its foreign-arrival generator with ``seed ^`` this
#: (``experiments/mock_api/service.py``). Used by the replay only.
FOREIGN_SEED_MASK = 0xF0_4E_1650
#: A tick with no write logs no duration, so the replay uses the gap between
#: landing times. A replayed arrival this close to the tick's end is a timing
#: tie, not a disagreement.
TICK_TIMING_TOLERANCE_SECONDS = 0.02
#: Fresh seed sets drawn by the diagnostic.
FRESH_SEED_SETS = 1000

#: The two crash points before dispatch, where every execution is removable.
LARGE_CRASH_POINTS = ("after_intent_before_barrier",
                      "after_barrier_before_dispatch")

ROW_FIELDS = ("cell", "run", "applied", "refuted", "arrivals", "window_ms",
              "covered_ms")


# ------------------------------------------------------------- extraction


def _jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in
            path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _run_ticks(run: Path) -> tuple[list[dict[str, Any]], dict, dict]:
    """``(deliveries, first reads, second reads)`` of one run.

    Each delivery carries ``seconds``, the arrival time it covers: the logged
    value when the tick wrote something, else the gap between tick landings.
    """
    events = _jsonl(run / "events.jsonl")
    logged = iter([e for e in _jsonl(run / "ground_truth.run.jsonl")
                   if e["event"] == "foreign_write"])
    ticks = sorted((e for e in events
                    if e["event"] == "foreign_writes_delivered"),
                   key=lambda e: e["seq"])
    reads: tuple[dict, dict] = ({}, {})
    for e in events:
        if e["event"] == "aggregate_read" and e["ok"]:
            reads[0 if e["role"] == "worker" else 1][e["execution_id"]] = e
    out = []
    lead, previous, gap = (ticks[0]["target"] if ticks else None), None, 0.0
    for e in ticks:
        if not e["ok"]:
            raise InputError(f"{run.name}: a foreign-writer call failed")
        if e["target"] == lead:
            now = e["monotonic_ns"] / 1e9
            gap = FIRST_TICK_SECONDS if previous is None else now - previous
            previous = now
        seconds = gap
        if e["writes"]:
            record = next(logged, None)
            if record is None or record["writes"] != e["writes"] \
                    or not record["aggregate_key"].endswith(e["target"]):
                raise InputError(f"{run.name}: the runner's deliveries and the "
                                 "provider's log disagree")
            seconds = record["seconds"]
        out.append({"execution": e["execution_id"], "at": e["monotonic_ns"],
                    "writes": e["writes"], "seconds": seconds})
    if next(logged, None) is not None:
        raise InputError(f"{run.name}: a logged foreign write was not delivered")
    return out, reads[0], reads[1]


def _replay(ticks: Sequence[dict], seed: int, rho: float) -> tuple[int, int]:
    """``(mismatches, timing ties)`` of the seeded generator against the log."""
    draw = random.Random(seed ^ FOREIGN_SEED_MASK).expovariate
    wrong = ties = 0
    for tick in ticks:
        at, writes = draw(rho), 0
        if tick["writes"] == 0:
            if at <= tick["seconds"]:
                if at > tick["seconds"] - TICK_TIMING_TOLERANCE_SECONDS:
                    ties += 1
                else:
                    wrong += 1
            continue
        while at <= tick["seconds"]:
            writes += 1
            at += draw(rho)
        wrong += writes != tick["writes"]
    return wrong, ties


def _fresh_zeros(runs: Sequence[tuple[list[dict], dict, dict]], rho: float,
                 rng: random.Random) -> int:
    """Windows with no arrival when every run gets a new generator seed."""
    zeros = 0
    for ticks, first, second in runs:
        draw = random.Random(rng.getrandbits(31) ^ FOREIGN_SEED_MASK).expovariate
        hit = set()
        for tick in ticks:
            name = tick["execution"]
            inside = (name in second and first[name]["monotonic_ns"]
                      < tick["at"] <= second[name]["monotonic_ns"])
            at = draw(rho)
            while at <= tick["seconds"]:
                if inside:
                    hit.add(name)
                at += draw(rho)
        zeros += len(second) - len(hit)
    return zeros


def extract(root: Path) -> tuple[dict[str, Any], dict[int, list]]:
    """Rows and replay facts from the frozen runs, and the schedules by cell."""
    cells: list[dict[str, Any]] = []
    index: dict[tuple[str, float], int] = {}
    names: list[str] = []
    rows: list[list[int]] = []
    rates: set[float] = set()
    deliveries = wrong = ties = 0
    kept: dict[int, list] = defaultdict(list)
    for summary in sorted(root.glob("*/summary.json")):
        n1 = json.loads(summary.read_text(encoding="utf-8")).get("n1")
        if not n1 or n1["arm"] != ARM_N or not n1["foreign_writer_rate"] > 0:
            continue
        run = summary.parent
        rho = n1["foreign_writer_rate"]
        rates.add(rho)
        ticks, first, second = _run_ticks(run)
        seed = json.loads((run / "run-config.json").read_text(
            encoding="utf-8"))["seed"]
        w, t = _replay(ticks, seed, rho)
        deliveries, wrong, ties = deliveries + len(ticks), wrong + w, ties + t
        key = (n1["crash_point"], n1["stale_read_probability"])
        if key not in index:
            index[key] = len(cells)
            cells.append({"crash_point": key[0], "q": key[1]})
        cell = index[key]
        kept[cell].append((ticks, first, second))
        names.append(run.name)
        for ex in n1["executions"]:
            name = ex["execution_id"]
            if ex["a0_read_wall_ms"] is None or ex["a1_read_wall_ms"] is None:
                continue
            lo, hi = (first[name]["monotonic_ns"], second[name]["monotonic_ns"])
            inside = [k for k in ticks
                      if k["execution"] == name and lo < k["at"] <= hi]
            rows.append([
                cell, len(names) - 1, int(ex["applied_effects"]),
                int(ex["refuted_by_aggregate"]),
                sum(k["writes"] for k in inside),
                ex["a1_read_wall_ms"] - ex["a0_read_wall_ms"],
                round(1000 * sum(k["seconds"] for k in inside)),
            ])
    if not rows:
        raise InputError(f"no arm-N run with foreign writers under {root}")
    if len(rates) != 1:
        raise InputError(f"want one positive foreign-writer rate, got {rates}")
    rho = rates.pop()

    return {
        "rho_per_second": rho, "cells": cells, "runs": names, "rows": rows,
        "replay": {"deliveries": deliveries, "mismatches": wrong,
                   "timing_ties": ties},
    }, dict(kept)


def fresh_seeds(data: dict[str, Any], kept: dict[int, list]) -> dict[str, Any]:
    """The recorded schedules with new generator seeds: is a low count the
    law's fault, the schedule's, or these seeds'?"""
    rho = data["rho_per_second"]
    groups = {
        f"{cell['crash_point']}, q=0": [i]
        for i, cell in enumerate(data["cells"])
        if cell["q"] == 0 and cell["crash_point"] in LARGE_CRASH_POINTS}
    groups["all windows"] = [i for i in range(len(data["cells"]))]
    out = {}
    for name, members in groups.items():
        rng = random.Random(DEFAULT_BOOTSTRAP_SEED)
        runs = [run for i in members for run in kept[i]]
        draws = [_fresh_zeros(runs, rho, rng) for _ in range(FRESH_SEED_SETS)]
        observed = sum(1 for r in data["rows"] if r[0] in members and r[4] == 0)
        out[name] = {
            "sets": FRESH_SEED_SETS,
            "windows": sum(1 for r in data["rows"] if r[0] in members),
            "mean_without_arrival": sum(draws) / len(draws),
            "observed_without_arrival": observed,
            "share_of_sets_at_or_below_observed":
                sum(d <= observed for d in draws) / len(draws),
        }
    return out


# ---------------------------------------------------------------- results


def _bootstrap_mean(strata: Sequence[Sequence[tuple[float, int]]],
                    resamples: int, seed: int) -> tuple[float, float]:
    """95% percentile interval of a pooled mean, runs resampled within stratum.

    Same resampling and index convention as ``_stratified_rate``.
    """
    rng = random.Random(seed)
    draws = []
    for _ in range(resamples):
        total = count = 0
        for stratum in strata:
            for _ in stratum:
                s, n = stratum[rng.randrange(len(stratum))]
                total, count = total + s, count + n
        draws.append(total / count)
    draws.sort()
    return (draws[max(0, int(0.025 * resamples) - 1)],
            draws[min(resamples - 1, int(0.975 * resamples))])


def exact_two_sided(probabilities: Iterable[float], observed: int) -> float:
    """Twice the smaller tail of a sum of independent Bernoulli variables."""
    pmf = [1.0]
    for p in probabilities:
        pmf = [(pmf[i] if i < len(pmf) else 0.0) * (1 - p)
               + (pmf[i - 1] * p if i else 0.0) for i in range(len(pmf) + 1)]
    return min(1.0, 2 * min(sum(pmf[: observed + 1]), sum(pmf[observed:])))


def compare(rows: Sequence[dict[str, Any]], rho: float, outcome,
            resamples: int, seed: int) -> dict[str, Any]:
    """Observed share of ``outcome`` against the law, on one group of rows."""
    by_window = [math.exp(-rho * r["window_ms"] / 1000) for r in rows]
    by_ticks = [math.exp(-rho * r["covered_ms"] / 1000) for r in rows]
    hits = [int(outcome(r)) for r in rows]
    n = len(rows)
    strata: dict[str, dict[int, list[float]]] = defaultdict(
        lambda: defaultdict(lambda: [0.0, 0]))
    for r, hit, p in zip(rows, hits, by_window):
        s = strata[f"{r['crash_point']}|{r['q']}"][r["run"]]
        s[0] += hit - p
        s[1] += 1
    low, high = _bootstrap_mean(
        [[tuple(v) for _, v in sorted(by_run.items())]
         for _, by_run in sorted(strata.items())], resamples, seed)
    return {
        "executions": n,
        "runs": len({r["run"] for r in rows}),
        "observed": sum(hits),
        "observed_share": sum(hits) / n,
        "predicted_share": sum(by_window) / n,
        "predicted_share_ticks": sum(by_ticks) / n,
        "difference": sum(hits) / n - sum(by_window) / n,
        "difference_ci_low": low,
        "difference_ci_high": high,
        "interval_excludes_zero": low > 0 or high < 0,
        "exact_two_sided_p_ticks": exact_two_sided(by_ticks, sum(hits)),
        "window_median_s": quantile([r["window_ms"] / 1000 for r in rows], 0.5),
        "window_min_s": min(r["window_ms"] for r in rows) / 1000,
        "window_max_s": max(r["window_ms"] for r in rows) / 1000,
    }


def results(data: dict[str, Any], *, resamples: int = DEFAULT_RESAMPLES,
            seed: int = DEFAULT_BOOTSTRAP_SEED) -> dict[str, Any]:
    """Everything the paper quotes, from the rows alone."""
    rho = data["rho_per_second"]
    rows = []
    for values in data["rows"]:
        r = dict(zip(ROW_FIELDS, values, strict=True))
        r.update(data["cells"][r["cell"]])
        rows.append(r)

    def refuted(r):
        return r["refuted"] == 1

    def no_arrival(r):
        return r["arrivals"] == 0

    def go(group, outcome):
        return compare(group, rho, outcome, resamples, seed)

    removable = [r for r in rows if r["q"] == 0 and r["applied"] == 0]
    present = [cp for cp in CRASH_POINTS
               if any(r["crash_point"] == cp for r in removable)]
    law = {cp: go([r for r in removable if r["crash_point"] == cp], refuted)
           for cp in present}
    windows = [{**cell, **go([r for r in rows if r["cell"] == i], no_arrival)}
               for i, cell in enumerate(data["cells"])
               if any(r["cell"] == i for r in rows)]
    shift = [(r["covered_ms"] - r["window_ms"]) / 1000 for r in removable]
    return {
        "pooled": go(removable, refuted),
        "per_crash_point": law,
        "crash_points_whose_interval_excludes_zero":
            [cp for cp in present if law[cp]["interval_excludes_zero"]],
        # Refuted without a clear window, or ambiguous with one.
        "outcomes_not_decided_by_deliveries":
            sum(refuted(r) != no_arrival(r) for r in removable),
        "covered_minus_window_s": {"mean": sum(shift) / len(shift),
                                   "min": min(shift), "max": max(shift)},
        # Diagnostic: windows without an arrival, whatever the call did and
        # whatever the reads returned, so the stale-read cells count too.
        "windows_per_cell": windows,
        "windows_per_crash_point": {
            cp: go([r for r in rows if r["crash_point"] == cp], no_arrival)
            for cp in present},
        "windows_all": go(rows, no_arrival),
        "bootstrap": {"resamples": resamples, "seed": seed,
                      "unit": "run, resampled within cell"},
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--results-root", type=Path, required=True)
    parser.add_argument("--json", type=Path, required=True)
    arguments = parser.parse_args(argv)
    if arguments.results_root.resolve() in arguments.json.resolve().parents:
        parser.error("refusing to write inside the frozen results root")
    try:
        data, kept = extract(arguments.results_root)
    except InputError as exc:
        print(f"analyse_n1_benefit_law: {exc}", file=sys.stderr)
        return 2
    report = {"schema": SCHEMA, "status": STATUS,
              "row_fields": list(ROW_FIELDS), **data,
              "fresh_seeds": fresh_seeds(data, kept),
              "results": results(data)}
    head = {k: v for k, v in report.items() if k != "rows"}
    text = json.dumps(head, indent=1)[:-2] + ',\n "rows": [\n' + ",\n".join(
        json.dumps(r, separators=(",", ":")) for r in data["rows"]) + "\n ]\n}\n"
    arguments.json.write_text(text, encoding="utf-8")

    print(f"{STATUS}: observed share kept against mean exp(-rho W)")
    res = report["results"]
    for name, c in [*res["per_crash_point"].items(), ("pooled", res["pooled"])]:
        flag = "  DISAGREES" if c["interval_excludes_zero"] else ""
        print(f"  {name:34s} {c['observed']:4d}/{c['executions']:<4d} "
              f"runs {c['runs']:3d}  obs {c['observed_share']:.3f}  "
              f"law {c['predicted_share']:.3f}  ticks "
              f"{c['predicted_share_ticks']:.3f}  diff "
              f"[{c['difference_ci_low']:+.3f}, {c['difference_ci_high']:+.3f}]"
              f"  p {c['exact_two_sided_p_ticks']:.3f}{flag}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
