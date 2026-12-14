r"""Phase 55 (N1.1): the most ambiguity NEGATIVE_ONLY_READBACK can remove.

Read-only over the frozen matrix. For every crashed execution of one system on
the ``NO_READBACK`` endpoint, per crash point, it counts:

* ``not_applied`` -- the oracle says the mutation has **zero** applied effects
  (``applied_effects == 0``);
* ``ambiguous`` -- the protocol declared the execution ambiguous
  (``outcome_class == DECLARED_AMBIGUOUS``);
* ``removable`` -- both at once. This is the quantity N1 can convert from
  PERMANENTLY_AMBIGUOUS to a sound REFUTED **at most**: N1 refutes only when the
  aggregate did not move, which requires the effect to be absent (soundness,
  docs/38 Proposition 1), and it can only change an outcome that was ambiguous
  in the first place.

``not_applied`` and ``removable`` differ exactly where the protocol had already
resolved the execution without N1 (``before_intent_write`` leaves no record, so
nothing is ambiguous there).

**Unit of analysis: the run** (docs/26 section 3 rule 6). Intervals are the
repository's percentile cluster bootstrap over runs
(:func:`experiments.statistics.cluster_bootstrap_proportion`, 10 000 resamples,
seed 20260806). A Wilson interval over executions is printed beside it and is
labelled as *not* the unit; it is there only because a cluster bootstrap over
three runs that all agree is degenerate, and a degenerate interval says the cell
has no between-run variation, not that its rate is known exactly.

**Two sources for one quantity.** With ``--cell-metrics`` the per-crash-point
``ambiguous`` count is reconciled against ``known_ambiguity_rate`` in the frozen
``per-cell-metrics.csv``. A mismatch is an error, not a warning.

**It fails closed.** A missing column, a duplicated execution, a run that spans
two crash points, a non-integer effect count, an empty selection or a crash
point with no rows raises :class:`InputError` rather than printing a number.
"""

from __future__ import annotations

import argparse
import csv
import json
import random
import sys
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Mapping, Sequence

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:  # pragma: no cover - direct invocation only
    sys.path.insert(0, str(REPO_ROOT))

from experiments.statistics import (  # noqa: E402
    DEFAULT_BOOTSTRAP_SEED,
    DEFAULT_RESAMPLES,
    cluster_bootstrap_proportion,
    wilson_interval,
)

DEFAULT_PER_EXECUTION = (
    REPO_ROOT / "experiments" / "results" / "matrix" / "analysis" / "per-execution.csv"
)
DEFAULT_CELL_METRICS = (
    REPO_ROOT / "experiments" / "results" / "matrix" / "analysis" / "per-cell-metrics.csv"
)

#: The six named worker crash points, in protocol order.
CRASH_POINTS: tuple[str, ...] = (
    "before_intent_write",
    "after_intent_before_barrier",
    "after_barrier_before_dispatch",
    "mid_dispatch",
    "after_response_before_resolution",
    "after_resolution_before_barrier",
)

REQUIRED_COLUMNS = frozenset(
    {
        "run_id",
        "regime",
        "system",
        "crash_point",
        "response_class",
        "execution_id",
        "outcome_class",
        "applied_effects",
        "crashed",
    }
)

AMBIGUOUS = "DECLARED_AMBIGUOUS"


class InputError(ValueError):
    """The input cannot support the analysis; no number is produced."""


@dataclass(frozen=True)
class Rate:
    successes: int
    total: int
    runs: int
    point: float
    ci_low: float
    ci_high: float
    wilson_low: float
    wilson_high: float

    def as_dict(self) -> dict:
        return {
            "successes": self.successes,
            "total": self.total,
            "runs": self.runs,
            "point": self.point,
            "ci_low": self.ci_low,
            "ci_high": self.ci_high,
            "wilson_low_executions_not_the_unit": self.wilson_low,
            "wilson_high_executions_not_the_unit": self.wilson_high,
        }


def _int(value: str, *, field: str, execution_id: str) -> int:
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        raise InputError(
            f"{field}={value!r} is not an integer (execution {execution_id})"
        ) from None
    if parsed < 0:
        raise InputError(f"{field}={parsed} is negative (execution {execution_id})")
    return parsed


def select(
    rows: Iterable[Mapping[str, str]],
    *,
    system: str,
    response_class: str,
    regime: str,
) -> list[Mapping[str, str]]:
    """Crashed executions of one system/class/regime, validated."""

    rows = list(rows)
    if not rows:
        raise InputError("input has no rows")
    missing = REQUIRED_COLUMNS - set(rows[0].keys())
    if missing:
        raise InputError(f"input lacks required columns: {sorted(missing)}")

    chosen = [
        row
        for row in rows
        if row["system"] == system
        and row["response_class"] == response_class
        and row["regime"] == regime
    ]
    if not chosen:
        raise InputError(
            f"no rows for system={system} response_class={response_class} "
            f"regime={regime}"
        )

    seen: set[str] = set()
    run_point: dict[str, str] = {}
    crashed: list[Mapping[str, str]] = []
    for row in chosen:
        execution_id = row["execution_id"]
        if execution_id in seen:
            raise InputError(f"execution {execution_id} appears twice")
        seen.add(execution_id)
        point = row["crash_point"]
        if point not in CRASH_POINTS:
            raise InputError(f"unknown crash point {point!r}")
        previous = run_point.setdefault(row["run_id"], point)
        if previous != point:
            raise InputError(
                f"run {row['run_id']} spans crash points {previous} and {point}"
            )
        _int(row["applied_effects"], field="applied_effects", execution_id=execution_id)
        flag = _int(row["crashed"], field="crashed", execution_id=execution_id)
        if flag not in (0, 1):
            raise InputError(f"crashed={flag} is not 0/1 (execution {execution_id})")
        if flag == 1:
            crashed.append(row)
    if not crashed:
        raise InputError("selection contains no crashed executions")
    return crashed


def _rate(
    by_run: Mapping[str, Sequence[Mapping[str, str]]],
    predicate,
    *,
    resamples: int,
    seed: int,
) -> Rate:
    clusters = [
        (sum(1 for row in rows if predicate(row)), len(rows))
        for _, rows in sorted(by_run.items())
    ]
    interval = cluster_bootstrap_proportion(clusters, resamples=resamples, seed=seed)
    successes = sum(pair[0] for pair in clusters)
    total = sum(pair[1] for pair in clusters)
    wilson_low, wilson_high = wilson_interval(successes, total)
    return Rate(
        successes=successes,
        total=total,
        runs=len(clusters),
        point=interval.point,
        ci_low=interval.low,
        ci_high=interval.high,
        wilson_low=wilson_low,
        wilson_high=wilson_high,
    )


def _stratified_rate(
    grouped: Mapping[str, Mapping[str, Sequence[Mapping[str, str]]]],
    predicate,
    *,
    resamples: int,
    seed: int,
    confidence: float = 0.95,
) -> Rate:
    """Pooled rate with runs resampled *within* each crash point.

    Resampling runs across crash points would treat the cell a run belongs to
    as random, which it is not: the design fixes it. Stratifying keeps every
    resample's cell mix equal to the design's.
    """

    strata = [
        [
            (sum(1 for row in rows if predicate(row)), len(rows))
            for _, rows in sorted(by_run.items())
        ]
        for _, by_run in sorted(grouped.items())
    ]
    successes = sum(k for stratum in strata for k, _ in stratum)
    total = sum(n for stratum in strata for _, n in stratum)
    runs = sum(len(stratum) for stratum in strata)
    point = successes / total
    generator = random.Random(seed)
    draws: list[float] = []
    for _ in range(resamples):
        drawn_k = drawn_n = 0
        for stratum in strata:
            for _ in range(len(stratum)):
                k, n = stratum[generator.randrange(len(stratum))]
                drawn_k += k
                drawn_n += n
        draws.append(drawn_k / drawn_n)
    draws.sort()
    tail = (1.0 - confidence) / 2.0
    low = draws[max(0, int(tail * resamples) - 1)]
    high = draws[min(resamples - 1, int((1.0 - tail) * resamples))]
    wilson_low, wilson_high = wilson_interval(successes, total)
    return Rate(
        successes=successes,
        total=total,
        runs=runs,
        point=point,
        ci_low=low,
        ci_high=high,
        wilson_low=wilson_low,
        wilson_high=wilson_high,
    )


def _latency(rows: Sequence[Mapping[str, str]]) -> dict | None:
    """Min/median/max recovery latency of the given rows, or None if absent.

    For a removable execution this is how long after the crash recovery
    classified it -- a measured lower bound on the window [a0 read, a1 read]
    in which a foreign write would make N1 decline to refute.
    """

    values = sorted(
        float(row["recovery_latency_ms"])
        for row in rows
        if row.get("recovery_latency_ms") not in (None, "")
    )
    if not values:
        return None
    middle = len(values) // 2
    median = (
        values[middle]
        if len(values) % 2
        else (values[middle - 1] + values[middle]) / 2
    )
    return {"n": len(values), "min": values[0], "median": median, "max": values[-1]}


def not_applied(row: Mapping[str, str]) -> bool:
    return int(row["applied_effects"]) == 0


def ambiguous(row: Mapping[str, str]) -> bool:
    return row["outcome_class"] == AMBIGUOUS


def removable(row: Mapping[str, str]) -> bool:
    return ambiguous(row) and not_applied(row)


def analyse(
    rows: Iterable[Mapping[str, str]],
    *,
    system: str = "AEP_FULL",
    response_class: str = "NO_READBACK",
    regime: str = "(session-3)",
    resamples: int = DEFAULT_RESAMPLES,
    seed: int = DEFAULT_BOOTSTRAP_SEED,
    require_all_crash_points: bool = True,
) -> dict:
    """Per crash point, the not-applied, ambiguous and removable rates."""

    crashed = select(rows, system=system, response_class=response_class, regime=regime)
    grouped: dict[str, dict[str, list[Mapping[str, str]]]] = defaultdict(
        lambda: defaultdict(list)
    )
    for row in crashed:
        grouped[row["crash_point"]][row["run_id"]].append(row)

    if require_all_crash_points:
        absent = [point for point in CRASH_POINTS if point not in grouped]
        if absent:
            raise InputError(f"crash points with no crashed rows: {absent}")

    per_point: dict[str, dict] = {}
    for point in CRASH_POINTS:
        if point not in grouped:
            continue
        by_run = grouped[point]
        per_point[point] = {
            "not_applied": _rate(by_run, not_applied, resamples=resamples, seed=seed).as_dict(),
            "ambiguous": _rate(by_run, ambiguous, resamples=resamples, seed=seed).as_dict(),
            "removable": _rate(by_run, removable, resamples=resamples, seed=seed).as_dict(),
            "removable_recovery_latency_ms": _latency(
                [row for rows_ in by_run.values() for row in rows_ if removable(row)]
            ),
        }

    removable_all = _stratified_rate(grouped, removable, resamples=resamples, seed=seed)
    ambiguous_all = _stratified_rate(grouped, ambiguous, resamples=resamples, seed=seed)
    return {
        "selection": {
            "system": system,
            "response_class": response_class,
            "regime": regime,
            "crashed_executions": len(crashed),
            "runs": sum(len(by_run) for by_run in grouped.values()),
            "resamples": resamples,
            "bootstrap_seed": seed,
        },
        "per_crash_point": per_point,
        "pooled_over_crash_points": {
            "removable": removable_all.as_dict(),
            "ambiguous": ambiguous_all.as_dict(),
            "note": (
                "pooled over the cells of the frozen design with a bootstrap "
                "stratified by crash point (runs resampled within their own "
                "cell); the weights are the design's equal cell sizes, not a "
                "deployment's crash mix"
            ),
        },
    }


def reconcile(report: Mapping, metrics_rows: Iterable[Mapping[str, str]]) -> dict:
    """Compare each cell's ``ambiguous`` count with ``known_ambiguity_rate``."""

    selection = report["selection"]
    found: dict[str, tuple[int, int]] = {}
    for row in metrics_rows:
        if (
            row.get("metric") == "known_ambiguity_rate"
            and row.get("system") == selection["system"]
            and row.get("response_class") == selection["response_class"]
            and row.get("regime") == selection["regime"]
        ):
            found[row["crash_point"]] = (int(row["successes"]), int(row["total"]))
    checked: dict[str, dict] = {}
    for point, cell in report["per_crash_point"].items():
        mine = (cell["ambiguous"]["successes"], cell["ambiguous"]["total"])
        if point not in found:
            raise InputError(f"cell metrics lack known_ambiguity_rate for {point}")
        if found[point] != mine:
            raise InputError(
                f"{point}: per-execution ambiguous {mine} != "
                f"per-cell-metrics known_ambiguity_rate {found[point]}"
            )
        checked[point] = {"per_execution": list(mine), "per_cell_metrics": list(found[point])}
    return checked


def _read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def render(report: Mapping) -> str:
    lines = []
    sel = report["selection"]
    lines.append(
        f"selection: system={sel['system']} response_class={sel['response_class']} "
        f"regime={sel['regime']} crashed_executions={sel['crashed_executions']} "
        f"runs={sel['runs']} resamples={sel['resamples']} seed={sel['bootstrap_seed']}"
    )
    header = (
        f"{'crash_point':34} {'quantity':12} {'k/n':>7} {'runs':>4} "
        f"{'point':>6} {'run-CI95':>15} {'wilson(exec)':>15}"
    )
    lines.append(header)
    for point, cell in report["per_crash_point"].items():
        for quantity in ("not_applied", "ambiguous", "removable"):
            r = cell[quantity]
            lines.append(
                f"{point:34} {quantity:12} {r['successes']:>3}/{r['total']:<3} "
                f"{r['runs']:>4} {r['point']:6.3f} "
                f"[{r['ci_low']:.3f},{r['ci_high']:.3f}]"
                f"  [{r['wilson_low_executions_not_the_unit']:.3f},"
                f"{r['wilson_high_executions_not_the_unit']:.3f}]"
            )
    lines.append("recovery latency of removable executions (ms): n / min / median / max")
    for point, cell in report["per_crash_point"].items():
        lat = cell.get("removable_recovery_latency_ms")
        if lat:
            lines.append(
                f"  {point:34} {lat['n']:>3} / {lat['min']:.0f} / "
                f"{lat['median']:.1f} / {lat['max']:.0f}"
            )
    pooled = report["pooled_over_crash_points"]
    for quantity in ("removable", "ambiguous"):
        r = pooled[quantity]
        lines.append(
            f"{'POOLED (stratified)':34} {quantity:12} {r['successes']:>3}/{r['total']:<3} "
            f"{r['runs']:>4} {r['point']:6.3f} [{r['ci_low']:.3f},{r['ci_high']:.3f}]"
            f"  [{r['wilson_low_executions_not_the_unit']:.3f},"
            f"{r['wilson_high_executions_not_the_unit']:.3f}]"
        )
    if "reconciliation" in report:
        lines.append("reconciliation vs per-cell-metrics known_ambiguity_rate: OK "
                     + json.dumps(report["reconciliation"], sort_keys=True))
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--per-execution", type=Path, default=DEFAULT_PER_EXECUTION)
    parser.add_argument("--cell-metrics", type=Path, default=None)
    parser.add_argument("--system", default="AEP_FULL")
    parser.add_argument("--response-class", default="NO_READBACK")
    parser.add_argument("--regime", default="(session-3)")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    try:
        report = analyse(
            _read_csv(args.per_execution),
            system=args.system,
            response_class=args.response_class,
            regime=args.regime,
        )
        if args.cell_metrics is not None:
            report["reconciliation"] = reconcile(report, _read_csv(args.cell_metrics))
    except InputError as exc:
        print(f"INPUT ERROR: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(report, indent=2, sort_keys=True) if args.json else render(report))
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
