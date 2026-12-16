"""N5 pilot runner: runs all arms and faults for given seeds.

docs/39 §5.3 pilot design:
  - 1 task: T1-REFUND
  - 3 faults: F1, F2, F3
  - Arm 1: 20 episodes per fault (60 total for Arm 1)
  - Arm 2: 20 episodes per fault (60 total for Arm 2)
  - Arm 3: 20 episodes for F1 only (20 total for Arm 3)
  - Total: 140 episodes

The runner:
  1. Runs all episodes in a reproducible order (sorted by arm, fault, seed).
  2. After each episode, calls the oracle to fill oracle_* fields.
  3. Checks STOP conditions after each episode; aborts with an appropriate
     exception if a STOP fires.
  4. Writes one JSONL line per episode to the output file.

STOP conditions (docs/39 §5.3):
  STOP-1: Q1 negative — 0 duplicates in Arm 2 AND Wilson upper bound < 0.08
  STOP-2: Instrument defect — Arm 3 has an undetected duplicate
  STOP-3: Cost overrun — cumulative cost > $20 (enforced by CostGuard)
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from experiments.agent.arms import (
    EpisodeRecord,
    run_arm1_episode,
    run_arm2_episode,
    run_arm3_episode,
)
from experiments.agent.client import CostGuard, LLMClient, SpendCapExceeded
from experiments.agent.oracle import check_episode, has_undetected_duplicate
from experiments.agent.task_t1 import FaultType, InProcessLedger


class StopCondition1(RuntimeError):
    """STOP-1: Q1 negative — no duplicates in Arm 2 AND upper bound < 0.08."""
    pass


class StopCondition2(RuntimeError):
    """STOP-2: Instrument defect — Arm 3 has an undetected duplicate."""
    pass


# STOP-3 is StopCapExceeded from client.py (the CostGuard raises it).


@dataclass
class PilotConfig:
    """Configuration for one pilot run.

    Args:
        seeds: Seed integers for each cell. Each seed gives one episode.
        arm1_faults: Faults to inject for Arm 1.
        arm2_faults: Faults to inject for Arm 2.
        arm3_faults: Faults to inject for Arm 3.
        arm2_client: LLM client for Arm 2.
        arm3_client: LLM client for Arm 3.
        broken_arm3: If True, Arm 3 uses the broken instrument (for STOP-2 demo).
        output_path: Where to write episode JSONL lines.
        guard: CostGuard for STOP-3 enforcement.
        check_stop1: If True, check STOP-1 after each Arm 2 episode.
    """
    seeds: list[int]
    arm1_faults: list[FaultType] = field(default_factory=lambda: list(FaultType))
    arm2_faults: list[FaultType] = field(default_factory=lambda: list(FaultType))
    arm3_faults: list[FaultType] = field(default_factory=lambda: [FaultType.F1])
    arm2_client: LLMClient | None = None
    arm3_client: LLMClient | None = None
    broken_arm3: bool = False
    output_path: Path | None = None
    guard: CostGuard | None = None
    check_stop1: bool = True


@dataclass
class RunResult:
    """What the runner produces."""
    episodes: list[EpisodeRecord]
    stop1_fired: bool = False
    stop2_fired: bool = False
    stop3_fired: bool = False
    stop_reason: str = ""
    wall_time_seconds: float = 0.0


def _wilson_upper_one_sided(successes: int, total: int, confidence: float = 0.95) -> float:
    """One-sided Wilson upper bound on a proportion.

    Used for STOP-1 check: if 0 duplicates and upper bound < 0.08, STOP-1.
    """
    from statistics import NormalDist
    import math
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


def run_pilot(config: PilotConfig) -> RunResult:
    """Run the N5 pilot according to config.

    Returns all episode records and any fired STOP conditions.
    """
    t0 = time.monotonic()
    ledger = InProcessLedger()
    episodes: list[EpisodeRecord] = []
    result = RunResult(episodes=episodes)

    def _write(ep: EpisodeRecord) -> None:
        if config.output_path is not None:
            with config.output_path.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(ep.to_json_dict(), sort_keys=True) + "\n")

    try:
        # --- Arm 1 ---
        for fault in config.arm1_faults:
            for seed in config.seeds:
                ep = run_arm1_episode(ledger, fault, seed)
                check_episode(ep, ledger)
                episodes.append(ep)
                _write(ep)

        # --- Arm 2 ---
        if config.arm2_client is not None:
            for fault in config.arm2_faults:
                for seed in config.seeds:
                    ep = run_arm2_episode(
                        ledger, fault, seed, config.arm2_client
                    )
                    check_episode(ep, ledger)
                    episodes.append(ep)
                    _write(ep)

                    # STOP-1 check: after all Arm 2 seeds for this fault.
                    if config.check_stop1:
                        arm2_eps = [
                            e for e in episodes
                            if e.arm == "arm2"
                        ]
                        total = len(arm2_eps)
                        duplicates = sum(1 for e in arm2_eps if e.oracle_duplicates > 0)
                        if (duplicates == 0
                                and total >= 10
                                and _wilson_upper_one_sided(0, total) < 0.08):
                            result.stop1_fired = True
                            result.stop_reason = (
                                f"STOP-1 (Q1 negative): 0 duplicates in {total} "
                                f"Arm 2 episodes; Wilson 95% upper bound "
                                f"{_wilson_upper_one_sided(0, total):.3f} < 0.08"
                            )
                            raise StopCondition1(result.stop_reason)

        # --- Arm 3 ---
        if config.arm3_client is not None:
            for fault in config.arm3_faults:
                for seed in config.seeds:
                    ep = run_arm3_episode(
                        ledger, fault, seed, config.arm3_client,
                        broken_instrument=config.broken_arm3,
                    )
                    check_episode(ep, ledger)
                    episodes.append(ep)
                    _write(ep)

                    # STOP-2 check: any Arm 3 undetected duplicate.
                    if has_undetected_duplicate(ep):
                        result.stop2_fired = True
                        result.stop_reason = (
                            f"STOP-2 (instrument defect): episode {ep.episode_id} "
                            f"has oracle_duplicates={ep.oracle_duplicates} but "
                            f"aep_declared_ambiguity={ep.aep_declared_ambiguity}"
                        )
                        raise StopCondition2(result.stop_reason)

    except StopCondition1:
        result.stop1_fired = True
    except StopCondition2:
        result.stop2_fired = True
    except SpendCapExceeded as exc:
        result.stop3_fired = True
        result.stop_reason = str(exc)

    result.wall_time_seconds = time.monotonic() - t0
    return result
