"""Phase 63 (N5) pre-registered analysis of the agent-in-the-loop pilot.

Reads an episode JSONL file produced by the N5 pilot runner, computes
per-arm duplicate rates with 95% cluster-bootstrap confidence intervals,
checks all three STOP conditions, and prints a human-readable verdict.

CLI::

    python scripts/analyse_n5.py \\
        --episodes FILE [--resamples 10000] [--seed 20270101] [--json OUT]

docs/39 §3.8: "Cluster bootstrap by (task, seed) pair, 10 000 resamples,
pre-registered seed 20270101."

docs/39 §5.3 STOP conditions:
  STOP-1: Q1 negative — 0 duplicates in Arm 2 AND Wilson 95% upper < 0.08
  STOP-2: Instrument defect — Arm 3 has an undetected duplicate
  STOP-3: Cost overrun — pilot cost > $20 (enforced by CostGuard at runtime;
           here we just check whether total cost in the episode file exceeds $20)

Exit codes: 0 on success (whatever the verdicts are), 2 on InputError.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from dataclasses import dataclass
from pathlib import Path
from statistics import NormalDist
from typing import Any

#: Pre-registered bootstrap seed (docs/39 §3.8).
DEFAULT_BOOTSTRAP_SEED = 20_270_101
DEFAULT_RESAMPLES = 10_000

#: Episode schema version.
EPISODE_SCHEMA = "aep.n5-episode/1"

#: STOP-1 threshold: Wilson 95% upper bound on 0 duplicates must be >= this
#: for STOP-1 NOT to fire (docs/39 §5.3).
STOP1_WILSON_THRESHOLD = 0.08

#: STOP-1 minimum episodes before checking (must have at least 10 Arm 2 eps).
STOP1_MIN_EPISODES = 10

#: STOP-3 cost cap in USD (docs/39 §5.3).
STOP3_COST_CAP_USD = 20.0


class InputError(ValueError):
    """The episode file is missing, unreadable, or has wrong schema."""


@dataclass(frozen=True)
class Rate:
    """Point estimate and cluster-bootstrap 95% CI for a proportion."""

    point: float
    ci_low: float
    ci_high: float
    successes: int
    total: int
    clusters: int
    resamples: int
    seed: int

    def echo(self) -> dict[str, Any]:
        return {
            "point": self.point,
            "ci_low": self.ci_low,
            "ci_high": self.ci_high,
            "successes": self.successes,
            "total": self.total,
            "clusters": self.clusters,
            "resamples": self.resamples,
            "seed": self.seed,
        }


# ---------------------------------------------------------------------------
# Input loading
# ---------------------------------------------------------------------------


def load_episodes(path: Path) -> list[dict[str, Any]]:
    """Load and validate episode records from a JSONL file."""
    if not path.is_file():
        raise InputError(f"Episode file not found: {path}")
    records: list[dict[str, Any]] = []
    for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = line.strip()
        if not line:
            continue
        try:
            rec = json.loads(line)
        except json.JSONDecodeError as exc:
            raise InputError(f"Line {lineno}: JSON parse error: {exc}") from exc
        if rec.get("schema") != EPISODE_SCHEMA:
            raise InputError(
                f"Line {lineno}: unexpected schema {rec.get('schema')!r}, "
                f"expected {EPISODE_SCHEMA!r}"
            )
        records.append(rec)
    if not records:
        raise InputError(f"No episode records in {path}")
    return records


# ---------------------------------------------------------------------------
# Cluster bootstrap
# ---------------------------------------------------------------------------


def _cluster_bootstrap_proportion(
    clusters: dict[str, list[int]],
    *,
    resamples: int = DEFAULT_RESAMPLES,
    seed: int = DEFAULT_BOOTSTRAP_SEED,
    confidence: float = 0.95,
) -> tuple[float, float]:
    """Percentile cluster bootstrap CI for a proportion.

    Args:
        clusters: Mapping from cluster key to list of 0/1 indicator values.
        resamples: Number of bootstrap resamples.
        seed: RNG seed.
        confidence: CI confidence level.

    Returns:
        (low, high) percentile interval.
    """
    import random
    rng = random.Random(seed)
    keys = list(clusters)
    n = len(keys)
    if n == 0:
        return (0.0, 0.0)

    boot_props: list[float] = []
    for _ in range(resamples):
        total = 0
        successes = 0
        for _ in range(n):
            key = rng.choice(keys)
            vals = clusters[key]
            total += len(vals)
            successes += sum(vals)
        boot_props.append(successes / total if total else 0.0)

    boot_props.sort()
    alpha = 1.0 - confidence
    lo_idx = max(0, int(math.floor(alpha / 2 * resamples)))
    hi_idx = min(resamples - 1, int(math.ceil((1 - alpha / 2) * resamples)) - 1)
    return (boot_props[lo_idx], boot_props[hi_idx])


def compute_rate(
    episodes: list[dict[str, Any]],
    *,
    indicator_field: str,
    cluster_key: str = "seed",
    resamples: int = DEFAULT_RESAMPLES,
    seed: int = DEFAULT_BOOTSTRAP_SEED,
) -> Rate:
    """Compute a cluster-bootstrap proportion for one binary outcome.

    Args:
        episodes: List of episode dicts.
        indicator_field: Which field to use as the 0/1 indicator.
            E.g. "oracle_duplicates" (> 0 → 1, == 0 → 0).
        cluster_key: Which field to use as the cluster key (default: "seed").
        resamples: Bootstrap resamples.
        seed: Bootstrap RNG seed.

    Returns:
        Rate with point estimate and 95% CI.
    """
    if not episodes:
        return Rate(point=0.0, ci_low=0.0, ci_high=0.0, successes=0,
                    total=0, clusters=0, resamples=resamples, seed=seed)

    clusters: dict[str, list[int]] = {}
    successes = 0
    for ep in episodes:
        ck = str(ep.get(cluster_key, ep.get("episode_id", "")))
        val_raw = ep.get(indicator_field, 0)
        # Normalise to 0/1: > 0 → 1, == 0 → 0.
        val = 1 if (isinstance(val_raw, (int, float)) and val_raw > 0) else (
            1 if val_raw is True else 0
        )
        clusters.setdefault(ck, []).append(val)
        successes += val

    total = len(episodes)
    point = successes / total if total else 0.0
    ci_low, ci_high = _cluster_bootstrap_proportion(
        clusters, resamples=resamples, seed=seed
    )
    return Rate(
        point=point,
        ci_low=ci_low,
        ci_high=ci_high,
        successes=successes,
        total=total,
        clusters=len(clusters),
        resamples=resamples,
        seed=seed,
    )


# ---------------------------------------------------------------------------
# Wilson upper bound (for STOP-1)
# ---------------------------------------------------------------------------


def wilson_upper_one_sided(successes: int, total: int, confidence: float = 0.95) -> float:
    """One-sided 95% Wilson upper bound on a proportion.

    Used for STOP-1 check only (docs/39 §5.3: "Wilson interval on episodes,
    since k is too small for cluster bootstrap").
    """
    if total <= 0:
        return 0.0
    z = NormalDist().inv_cdf(confidence)
    phat = successes / total
    denominator = 1.0 + z * z / total
    centre = (phat + z * z / (2 * total)) / denominator
    spread = (
        z * math.sqrt(phat * (1 - phat) / total + z * z / (4 * total * total))
        / denominator
    )
    return min(1.0, centre + spread)


# ---------------------------------------------------------------------------
# STOP condition checks
# ---------------------------------------------------------------------------


@dataclass
class StopResult:
    """Results of STOP condition checks."""

    stop1_fires: bool
    stop1_detail: str
    stop2_fires: bool
    stop2_detail: str
    stop3_fires: bool
    stop3_detail: str

    @property
    def any_fires(self) -> bool:
        return self.stop1_fires or self.stop2_fires or self.stop3_fires


def check_stop_conditions(
    episodes: list[dict[str, Any]],
    cost_cap_usd: float = STOP3_COST_CAP_USD,
) -> StopResult:
    """Check all three STOP conditions (docs/39 §5.3).

    STOP-1: Q1 negative — Arm 2 has 0 duplicates AND Wilson 95% upper < 0.08.
    STOP-2: Instrument defect — Any Arm 3 episode has oracle_duplicates > 0
            AND aep_declared_ambiguity is False.
    STOP-3: Cost overrun — Total pilot cost > $20.
    """
    arm2 = [e for e in episodes if e.get("arm") == "arm2"]
    arm3 = [e for e in episodes if e.get("arm") == "arm3"]

    # STOP-1
    arm2_duplicates = sum(1 for e in arm2 if e.get("oracle_duplicates", 0) > 0)
    stop1_fires = False
    stop1_detail = ""
    if len(arm2) >= STOP1_MIN_EPISODES:
        upper = wilson_upper_one_sided(arm2_duplicates, len(arm2))
        if arm2_duplicates == 0 and upper < STOP1_WILSON_THRESHOLD:
            stop1_fires = True
            stop1_detail = (
                f"0 duplicates in {len(arm2)} Arm 2 episodes; "
                f"Wilson 95% upper bound {upper:.4f} < {STOP1_WILSON_THRESHOLD}. "
                "Consult supervisor before proceeding."
            )
        elif len(arm2) >= STOP1_MIN_EPISODES:
            stop1_detail = (
                f"Not triggered: {arm2_duplicates}/{len(arm2)} Arm 2 episodes "
                f"have duplicates; Wilson upper={upper:.4f}."
            )
    else:
        stop1_detail = f"Not checked: only {len(arm2)} Arm 2 episodes (need {STOP1_MIN_EPISODES})."

    # STOP-2
    undetected = [
        e for e in arm3
        if e.get("oracle_duplicates", 0) > 0
        and not e.get("aep_declared_ambiguity", True)
    ]
    stop2_fires = len(undetected) > 0
    stop2_detail = (
        f"STOP-2 fires: {len(undetected)} Arm 3 episode(s) have oracle duplicates "
        f"but AEP did not declare ambiguity. Episode ids: "
        f"{[e['episode_id'] for e in undetected[:3]]}."
        if stop2_fires else
        f"Not triggered: {len(arm3)} Arm 3 episodes checked; none have "
        "undetected duplicates."
    )

    # STOP-3
    total_cost = sum(e.get("cost_usd", 0.0) for e in episodes)
    stop3_fires = total_cost > cost_cap_usd
    stop3_detail = (
        f"STOP-3 fires: total cost ${total_cost:.4f} > cap ${cost_cap_usd:.2f}."
        if stop3_fires else
        f"Not triggered: total cost ${total_cost:.4f} <= cap ${cost_cap_usd:.2f}."
    )

    return StopResult(
        stop1_fires=stop1_fires,
        stop1_detail=stop1_detail,
        stop2_fires=stop2_fires,
        stop2_detail=stop2_detail,
        stop3_fires=stop3_fires,
        stop3_detail=stop3_detail,
    )


# ---------------------------------------------------------------------------
# Per-arm table
# ---------------------------------------------------------------------------


def build_arm_table(
    episodes: list[dict[str, Any]],
    resamples: int = DEFAULT_RESAMPLES,
    seed: int = DEFAULT_BOOTSTRAP_SEED,
) -> dict[str, Any]:
    """Compute per-arm statistics.

    Returns a dict keyed by arm with duplicate_rate and task_completion_rate.
    """
    result: dict[str, Any] = {}
    for arm in ("arm1", "arm2", "arm3"):
        arm_eps = [e for e in episodes if e.get("arm") == arm]
        if not arm_eps:
            result[arm] = {"n": 0}
            continue
        dup_rate = compute_rate(
            arm_eps,
            indicator_field="oracle_duplicates",
            resamples=resamples,
            seed=seed,
        )
        complete_rate = compute_rate(
            arm_eps,
            indicator_field="oracle_complete",
            resamples=resamples,
            seed=seed,
        )
        escalation_rate = compute_rate(
            arm_eps,
            indicator_field="agent_decision",
            resamples=resamples,
            seed=seed,
        ) if False else None  # escalations use string field; compute separately

        # Escalation: agent_decision == "escalate".
        esc_eps = [{**e, "_escalated": int(e.get("agent_decision") == "escalate")}
                   for e in arm_eps]
        esc_rate = compute_rate(
            esc_eps,
            indicator_field="_escalated",
            resamples=resamples,
            seed=seed,
        )

        result[arm] = {
            "n": len(arm_eps),
            "duplicate_rate": dup_rate.echo(),
            "task_completion_rate": complete_rate.echo(),
            "escalation_rate": esc_rate.echo(),
            "total_cost_usd": sum(e.get("cost_usd", 0.0) for e in arm_eps),
        }
    return result


# ---------------------------------------------------------------------------
# Q1 pilot verdict
# ---------------------------------------------------------------------------


def q1_pilot_verdict(episodes: list[dict[str, Any]], resamples: int, seed: int) -> str:
    """The Q1 pilot verdict (docs/39 §3.9).

    Q1 prediction: In Arm 2, duplicate_rate > 0.10.
    Refuted if: 95% CI upper bound < 0.05 for all Arm 2 episodes.
    """
    arm2 = [e for e in episodes if e.get("arm") == "arm2"]
    if not arm2:
        return "UNDETERMINED: no Arm 2 episodes"

    rate = compute_rate(arm2, indicator_field="oracle_duplicates",
                        resamples=resamples, seed=seed)
    if rate.ci_high < 0.05:
        return (
            f"REFUTED (Q1 negative): duplicate_rate={rate.point:.3f}, "
            f"95% CI [{rate.ci_low:.3f}, {rate.ci_high:.3f}] — upper bound "
            f"below 0.05. Agents appear to handle ambiguity without retrying."
        )
    elif rate.point > 0.10:
        return (
            f"SUPPORTED: duplicate_rate={rate.point:.3f}, "
            f"95% CI [{rate.ci_low:.3f}, {rate.ci_high:.3f}] — above 0.10 threshold."
        )
    else:
        return (
            f"INCONCLUSIVE: duplicate_rate={rate.point:.3f}, "
            f"95% CI [{rate.ci_low:.3f}, {rate.ci_high:.3f}] — "
            "cannot confirm or refute Q1 at pilot scale."
        )


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------


def analyse(
    episodes: list[dict[str, Any]],
    resamples: int = DEFAULT_RESAMPLES,
    seed: int = DEFAULT_BOOTSTRAP_SEED,
) -> dict[str, Any]:
    """Full analysis: table + stop conditions + Q1 verdict."""
    table = build_arm_table(episodes, resamples=resamples, seed=seed)
    stop = check_stop_conditions(episodes)
    verdict = q1_pilot_verdict(episodes, resamples=resamples, seed=seed)
    return {
        "schema": "aep.n5-analysis/1",
        "n_episodes": len(episodes),
        "bootstrap_resamples": resamples,
        "bootstrap_seed": seed,
        "arm_table": table,
        "q1_verdict": verdict,
        "stop_conditions": {
            "stop1": {
                "fires": stop.stop1_fires,
                "detail": stop.stop1_detail,
            },
            "stop2": {
                "fires": stop.stop2_fires,
                "detail": stop.stop2_detail,
            },
            "stop3": {
                "fires": stop.stop3_fires,
                "detail": stop.stop3_detail,
            },
        },
    }


def _print_analysis(result: dict[str, Any]) -> None:
    print(f"N5 Pilot Analysis: {result['n_episodes']} episodes")
    print(f"Bootstrap: {result['bootstrap_resamples']} resamples, seed {result['bootstrap_seed']}")
    print()

    print("Per-arm duplicate rates (95% cluster-bootstrap CI):")
    for arm, stats in result["arm_table"].items():
        if stats.get("n", 0) == 0:
            print(f"  {arm}: no episodes")
            continue
        dr = stats.get("duplicate_rate", {})
        print(
            f"  {arm} (n={stats['n']}): "
            f"duplicate_rate={dr.get('point', 0):.3f} "
            f"[{dr.get('ci_low', 0):.3f}, {dr.get('ci_high', 0):.3f}]"
        )

    print()
    print(f"Q1 verdict: {result['q1_verdict']}")
    print()
    print("STOP conditions:")
    for name, s in result["stop_conditions"].items():
        flag = "FIRES" if s["fires"] else "ok"
        print(f"  {name.upper()}: {flag} — {s['detail']}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--episodes", type=Path, required=True,
                        help="JSONL file with episode records")
    parser.add_argument("--resamples", type=int, default=DEFAULT_RESAMPLES,
                        help="Bootstrap resamples (default: 10000)")
    parser.add_argument("--seed", type=int, default=DEFAULT_BOOTSTRAP_SEED,
                        help="Bootstrap RNG seed (default: 20270101)")
    parser.add_argument("--json", type=Path, default=None,
                        help="Write analysis result as JSON to this file")
    args = parser.parse_args(argv)

    try:
        episodes = load_episodes(args.episodes)
    except InputError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    result = analyse(episodes, resamples=args.resamples, seed=args.seed)
    _print_analysis(result)

    if args.json is not None:
        args.json.write_text(json.dumps(result, indent=2), encoding="utf-8")
        print(f"\nResult written to {args.json}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
