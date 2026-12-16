"""N5 dry-run driver: exercises all three arms and all three faults with the
scripted fake model.

**NOT DATA.** A dry-run result is not an episode and must not be quoted as
evidence (docs/39 §5.3; phase 63 prompt rule 7).

What this demonstrates:
  1. Each fault knob fires: for each of F1/F2/F3, the ledger shows the
     mutation was applied before the fault fired (symptom recorded in episode).
  2. Replay is byte-identical: running with the same seeds twice produces
     identical episode records (same transcript digests).
  3. STOP-2 fires on a broken Arm 3 instrument: running with
     ``--broken-arm3`` shows that an undetected duplicate triggers STOP-2.
  4. STOP-3 fires when cost cap is exceeded: ``--force-cost`` overrides the
     fake model's cost to demonstrate the cap.
  5. STOP-1 fires when no Arm 2 duplicates: ``--arm2-no-retry`` switches the
     fake agent to always escalate, triggering STOP-1.

Usage::

    python scripts/dry_run_n5.py [--seeds N1 N2 ...] [--out-dir DIR]
    python scripts/dry_run_n5.py --broken-arm3 --out-dir DIR
    python scripts/dry_run_n5.py --force-cost 6.0 --cost-cap 10.0 --out-dir DIR
    python scripts/dry_run_n5.py --arm2-no-retry --out-dir DIR

Output in DIR (default: .scratch/n5-dryrun-2026-12-16/):
  episodes.jsonl          — episode records (run 1)
  episodes-replay.jsonl   — episode records (run 2, same seeds)
  analysis.json           — analysis of run 1
  dry-run-report.txt      — human-readable summary
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[1]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from experiments.agent.client import CostGuard, SpendCapExceeded
from experiments.agent.fake_client import (
    FakeClient,
    make_arm2_script,
    make_arm2_no_retry_script,
    make_arm3_script,
    FAKE_MODEL_ID,
)
from experiments.agent.runner import PilotConfig, RunResult, run_pilot, StopCondition1, StopCondition2
from experiments.agent.task_t1 import FaultType
from scripts.analyse_n5 import analyse, load_episodes


DEFAULT_OUT_DIR = _REPO_ROOT / ".scratch" / "n5-dryrun-2026-12-16"
DEFAULT_SEEDS = [1, 2, 3]  # Small for dry-run speed; pilot uses seeds 1-20.


def _build_config(
    seeds: list[int],
    output_path: Path,
    *,
    broken_arm3: bool = False,
    force_cost: float = 0.0,
    cost_cap: float = 20.0,
    arm2_no_retry: bool = False,
) -> PilotConfig:
    n = len(seeds)
    # Build client scripts that are long enough for all episodes.
    if arm2_no_retry:
        arm2_script = make_arm2_no_retry_script(n * 10)  # plenty of capacity
    else:
        arm2_script = make_arm2_script(n * 10)
    arm3_script = make_arm3_script(n * 10)
    if broken_arm3:
        # Broken Arm 3: agent sees FAILED_CONFIRMED → retries.
        arm3_script = ["RETRY"] * (n * 10)

    guard: CostGuard | None = None
    cost_per_call = 0.0
    if force_cost > 0.0:
        cost_per_call = force_cost
        guard = CostGuard(cap_usd=cost_cap)

    arm2_client = FakeClient(
        script=arm2_script,
        cost_per_call=cost_per_call,
        guard=guard,
    )
    arm3_client = FakeClient(
        script=arm3_script,
        cost_per_call=cost_per_call,
        guard=guard,
    )

    return PilotConfig(
        seeds=seeds,
        arm1_faults=list(FaultType),
        arm2_faults=list(FaultType),
        arm3_faults=[FaultType.F1],  # Pilot: Arm 3 uses F1 only (docs/39 §5.3)
        arm2_client=arm2_client,
        arm3_client=arm3_client,
        broken_arm3=broken_arm3,
        output_path=output_path,
        guard=guard,
        check_stop1=True,
    )


def _run_once(
    seeds: list[int],
    output_path: Path,
    *,
    broken_arm3: bool = False,
    force_cost: float = 0.0,
    cost_cap: float = 20.0,
    arm2_no_retry: bool = False,
) -> RunResult:
    output_path.unlink(missing_ok=True)
    config = _build_config(
        seeds, output_path,
        broken_arm3=broken_arm3,
        force_cost=force_cost,
        cost_cap=cost_cap,
        arm2_no_retry=arm2_no_retry,
    )
    return run_pilot(config)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--seeds", type=int, nargs="+", default=DEFAULT_SEEDS,
        help=f"Seeds to use (default: {DEFAULT_SEEDS})"
    )
    parser.add_argument(
        "--out-dir", type=Path, default=DEFAULT_OUT_DIR,
        help=f"Output directory (default: {DEFAULT_OUT_DIR})"
    )
    parser.add_argument(
        "--broken-arm3", action="store_true",
        help="Run with broken Arm 3 instrument to demonstrate STOP-2."
    )
    parser.add_argument(
        "--force-cost", type=float, default=0.0,
        help="Force fake model to report this USD cost per call (for STOP-3 demo)."
    )
    parser.add_argument(
        "--cost-cap", type=float, default=20.0,
        help="Cost cap for STOP-3 demo (default: 20.0)."
    )
    parser.add_argument(
        "--arm2-no-retry", action="store_true",
        help="Run Arm 2 with agent that never retries (for STOP-1 demo)."
    )
    parser.add_argument(
        "--skip-replay", action="store_true",
        help="Skip the replay run (faster, but doesn't verify byte-identity)."
    )
    args = parser.parse_args(argv)

    out_dir: Path = args.out_dir
    out_dir.mkdir(parents=True, exist_ok=True)

    report_lines: list[str] = [
        "N5 DRY-RUN REPORT (NOT DATA — docs/39 §5.3)",
        "=" * 60,
        f"Seeds: {args.seeds}",
        f"Faults: F1, F2, F3",
        f"Arms: 1 (framework retry), 2 (agent decides), 3 (AEP NO_READBACK)",
        f"Broken Arm 3: {args.broken_arm3}",
        f"Force cost: ${args.force_cost:.2f} per call, cap: ${args.cost_cap:.2f}",
        f"Arm 2 no-retry: {args.arm2_no_retry}",
        "",
    ]

    # --- Run 1 ---
    ep_path = out_dir / "episodes.jsonl"
    print(f"[dryrun] Run 1: {len(args.seeds)} seeds × (Arm1×3 + Arm2×3 + Arm3×1) faults")
    t0 = time.monotonic()
    result1 = _run_once(
        args.seeds, ep_path,
        broken_arm3=args.broken_arm3,
        force_cost=args.force_cost,
        cost_cap=args.cost_cap,
        arm2_no_retry=args.arm2_no_retry,
    )
    t1 = time.monotonic() - t0
    n1 = len(result1.episodes)
    print(f"[dryrun] Run 1 complete: {n1} episodes in {t1:.2f}s")

    report_lines += [
        f"=== RUN 1 ===",
        f"Episodes: {n1}",
        f"Wall time: {t1:.2f}s",
    ]

    if result1.stop1_fired:
        report_lines.append(f"STOP-1 FIRED: {result1.stop_reason}")
    if result1.stop2_fired:
        report_lines.append(f"STOP-2 FIRED: {result1.stop_reason}")
    if result1.stop3_fired:
        report_lines.append(f"STOP-3 FIRED: {result1.stop_reason}")

    # --- Fault knob verification ---
    report_lines.append("")
    report_lines.append("Fault knob verification (each fault fires, ledger proves mutation):")
    for ep in result1.episodes:
        if ep.arm == "arm1" and ep.agent_saw_symptom:
            report_lines.append(
                f"  {ep.arm} fault={ep.fault} seed={ep.seed}: "
                f"symptom=True oracle_applied={ep.oracle_applied_count} "
                f"duplicates={ep.oracle_duplicates}"
            )

    # --- Analysis ---
    try:
        eps_data = load_episodes(ep_path)
        analysis = analyse(eps_data, resamples=200, seed=20270101)
        analysis_path = out_dir / "analysis.json"
        analysis_path.write_text(json.dumps(analysis, indent=2), encoding="utf-8")
        report_lines += [
            "",
            "=== ANALYSIS ===",
            f"Q1 verdict: {analysis['q1_verdict']}",
            f"STOP-1: {'FIRES' if analysis['stop_conditions']['stop1']['fires'] else 'ok'} — {analysis['stop_conditions']['stop1']['detail']}",
            f"STOP-2: {'FIRES' if analysis['stop_conditions']['stop2']['fires'] else 'ok'} — {analysis['stop_conditions']['stop2']['detail']}",
            f"STOP-3: {'FIRES' if analysis['stop_conditions']['stop3']['fires'] else 'ok'} — {analysis['stop_conditions']['stop3']['detail']}",
        ]
        for arm in ("arm1", "arm2", "arm3"):
            arm_stats = analysis["arm_table"].get(arm, {})
            if arm_stats.get("n", 0) > 0:
                dr = arm_stats.get("duplicate_rate", {})
                report_lines.append(
                    f"  {arm} (n={arm_stats['n']}): "
                    f"dup_rate={dr.get('point', 0):.3f} "
                    f"[{dr.get('ci_low', 0):.3f}, {dr.get('ci_high', 0):.3f}]"
                )
    except Exception as exc:  # noqa: BLE001
        report_lines.append(f"Analysis error: {exc}")

    # --- Replay run (byte-identity check) ---
    # Skip replay check in demo modes (STOP fires early or cost/behaviour differs).
    # Replay is demonstrated in the normal mode only (all three arms complete).
    if (not args.skip_replay and not args.broken_arm3
            and not args.force_cost and not args.arm2_no_retry
            and not result1.stop1_fired and not result1.stop2_fired
            and not result1.stop3_fired):
        ep_replay_path = out_dir / "episodes-replay.jsonl"
        print(f"[dryrun] Run 2 (replay): same seeds for byte-identity check")
        result2 = _run_once(args.seeds, ep_replay_path)
        n2 = len(result2.episodes)

        # Compare transcript digests
        digests1 = sorted(ep.transcript_digest for ep in result1.episodes)
        digests2 = sorted(ep.transcript_digest for ep in result2.episodes)
        replay_ok = (digests1 == digests2)

        report_lines += [
            "",
            f"=== REPLAY CHECK ===",
            f"Run 1 episodes: {n1}, Run 2 episodes: {n2}",
            f"Transcript digests byte-identical: {replay_ok}",
        ]
        if not replay_ok:
            report_lines.append("WARNING: replay is NOT byte-identical!")
            # Show first diff
            for d1, d2 in zip(digests1, digests2):
                if d1 != d2:
                    report_lines.append(f"  First diff: {d1!r} vs {d2!r}")
                    break
        print(f"[dryrun] Replay byte-identical: {replay_ok}")

    # --- Write report ---
    report_path = out_dir / "dry-run-report.txt"
    report_text = "\n".join(report_lines) + "\n"
    report_path.write_text(report_text, encoding="utf-8")
    print(f"[dryrun] Report: {report_path}")
    print(report_text)

    # Exit code: 0 unless a STOP fired unexpectedly (not in demo mode).
    if args.broken_arm3 and result1.stop2_fired:
        print("[dryrun] STOP-2 fired as expected for broken instrument. PASS.")
        return 0
    if args.force_cost and result1.stop3_fired:
        print("[dryrun] STOP-3 fired as expected for forced cost. PASS.")
        return 0
    if args.arm2_no_retry and result1.stop1_fired:
        print("[dryrun] STOP-1 fired as expected for no-retry agent. PASS.")
        return 0

    # Normal run: STOP conditions should NOT fire.
    if result1.stop1_fired or result1.stop2_fired or result1.stop3_fired:
        print("[dryrun] UNEXPECTED STOP condition fired in normal run!", file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
