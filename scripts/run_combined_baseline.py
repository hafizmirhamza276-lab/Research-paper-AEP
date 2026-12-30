"""Collect the combined baseline B4cr beside AEP-full, B4c and B4r.

    AEP_HARNESS_SUSPEND_DISABLED=1 .venv/bin/python scripts/run_combined_baseline.py MODE

MODE is ``plan`` (print it), ``smoke`` (a few small runs with another seed, in ``.scratch``;
it checks the machinery and prints no outcome) or ``collect``. Like
``run_reviewer_baselines.py`` it only calls ``experiments/run_matrix.py`` with the
registered arguments.

``collect`` refuses unless the registration and the code are committed. If it stops, the
same command continues it: a run that has a summary is never repeated.
"""

from __future__ import annotations

import contextlib
import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from experiments import run_matrix  # noqa: E402
from scripts.completion_by_system import SHARED_CRASH_POINTS  # noqa: E402

REGISTRATION = "reports/phase-report-112-combined-baseline-prediction-2026-12-30.md"
PROMPT = "prompts/phase-112-combined-baseline-2026-12-30.md"
RESULTS_ROOT = "experiments/results/combined-baseline-2026-12-30"
SCRATCH = ROOT / ".scratch" / "phase-112"

AEP, B4C, B4R, B4CR = SYSTEMS = (
    "AEP_FULL", "B4C_DURABLE_WORKFLOW_RECORDS_UNKNOWN",
    "B4R_DURABLE_WORKFLOW_READBACK", "B4CR_DURABLE_WORKFLOW_COMBINED")
#: B4c never asks, so a fault of the read-back cannot reach it.
ASKING_SYSTEMS = (AEP, B4R, B4CR)
PROMPT_REGIMES = ("session-3", "p0")
FAULT_REGIMES = tuple(r.name for r in run_matrix.READBACK_REGIMES)

#: Not the seed of the matrix and of phase 107, whose workloads and faults are known.
SEED = 20261230
SMOKE_SEED = 77112
RUNS_PER_CELL = 3
EXECUTIONS_PER_RUN = 10
WORKERS = 2

FROZEN_PATHS = (REGISTRATION, PROMPT, "aep_core", "experiments", "redis/phase2.conf",
                "scripts/run_combined_baseline.py", "scripts/analyse_combined_baseline.py",
                "scripts/predict_combined_baseline.py",
                "scripts/analyse_reviewer_baselines.py", "scripts/completion_by_system.py",
                "scripts/check_prereg_order.py", "reports/prereg-blobs.json")
#: ``experiments`` holds the results too, and these change while it collects.
NOT_CODE = ":(exclude)experiments/results"


def arguments(root: Path | str, *, systems, regimes, points=SHARED_CRASH_POINTS,
              endpoints=(), runs=RUNS_PER_CELL, executions=EXECUTIONS_PER_RUN,
              seed=SEED) -> list[str]:
    repeated = [("--system", systems), ("--crash-point", points), ("--regime", regimes),
                ("--endpoint", endpoints)]
    return ["--results-root", str(root), "--matrix-seed", str(seed),
            "--runs-per-cell", str(runs), "--executions-per-run", str(executions),
            "--workers", str(WORKERS), "--keying", "CALLER_REFERENCE",
            "--rerun-never-started",
            *(word for flag, values in repeated for v in values for word in (flag, v))]


def parts(root: Path) -> list[list[str]]:
    """The two calls of the collection. They share no run, and each has its directory,
    because the matrix driver writes one plan per results root."""
    return [arguments(root / "prompt", systems=SYSTEMS, regimes=PROMPT_REGIMES),
            arguments(root / "faulty", systems=ASKING_SYSTEMS, regimes=FAULT_REGIMES)]


def smoke_parts(root: Path) -> list[list[str]]:
    small = {"runs": 1, "executions": 2, "seed": SMOKE_SEED}
    crashed = tuple(run_matrix.READBACK_FAULTS)
    return [
        arguments(root / "prompt", systems=SYSTEMS, regimes=("session-3",),
                  points=("mid_dispatch",), **small),
        arguments(root / "faulty", systems=ASKING_SYSTEMS, regimes=crashed,
                  endpoints=("payments",), **small),
        arguments(root / "faulty-positive-only", systems=(B4CR,), regimes=("rb-delay60",),
                  endpoints=("notifications",), **small)]


def without_summary(root: Path) -> list[str]:
    """Planned runs that failed and left no result. The same command runs them again."""
    return [entry["run_id"] for path in sorted(root.glob("*/matrix-plan.json"))
            for entry in json.loads(path.read_text(encoding="utf-8"))["runs"]
            if not (path.parent / entry["run_id"] / "summary.json").is_file()]


def check_smoke(root: Path) -> list[str]:
    """Problems of the machinery. It reads no outcome and compares no systems."""
    problems, runs, served = [], 0, 0
    for plan_path in sorted(root.glob("*/matrix-plan.json")):
        for entry in json.loads(plan_path.read_text(encoding="utf-8"))["runs"]:
            directory = plan_path.parent / entry["run_id"]
            runs += 1
            if not (directory / "summary.json").is_file():
                problems.append(f"{entry['run_id']}: no summary")
                continue
            provider = [json.loads(line) for line in (
                directory / "ground_truth.run.jsonl").read_text(encoding="utf-8").splitlines()]
            faults = provider[0]["config"]["endpoints"][entry["endpoint"]]["faults"]
            wanted = entry.get("readback_fault", {})
            if {k: v for k, v in faults.items() if k.startswith("readback_")} != wanted:
                problems.append(f"{entry['run_id']}: the provider had other read-back settings")
            answers = sum(e["event"] == "readback_served" for e in provider)
            served += answers
            if bool(answers) != bool(wanted):
                problems.append(f"{entry['run_id']}: {answers} answers logged")
    print(f"MACHINERY CHECK ONLY: {runs} runs, {served} answers under a read-back fault")
    return problems


def git(*argv: str) -> str:
    return subprocess.run(["git", "-C", str(ROOT), *argv], capture_output=True,
                          text=True, check=True).stdout.strip()


def refuse_unless_registered() -> None:
    from scripts.check_prereg_order import EXPECTED

    for path in (REGISTRATION, PROMPT):
        if not git("ls-tree", "HEAD", "--", path):
            raise SystemExit(f"REFUSED: {path} is not committed")
    if changed := git("status", "--porcelain", "--", *FROZEN_PATHS, NOT_CODE):
        raise SystemExit(f"REFUSED: uncommitted changes:\n{changed}")
    cell = EXPECTED.get(RESULTS_ROOT)
    if cell is None or (cell.prediction, cell.prompt) != (REGISTRATION, PROMPT):
        raise SystemExit(f"REFUSED: {RESULTS_ROOT} is not registered in "
                         "scripts/check_prereg_order.py")


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 1 or argv[0] not in ("plan", "smoke", "collect"):
        print(__doc__)
        return 2
    stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    if argv[0] == "plan":
        return max(run_matrix.main([*part, "--plan-only"])
                   for part in parts(SCRATCH / f"plan-{stamp}"))
    if argv[0] == "smoke":
        root = SCRATCH / f"smoke-{stamp}"
        root.mkdir(parents=True)
        # Kept off the screen: the driver names runs that contradict the ledger, which is
        # an outcome, and nobody should see one before the registration is committed.
        with (root / "smoke.log").open("w", encoding="utf-8") as log:
            with contextlib.redirect_stdout(log):
                for part in smoke_parts(root):
                    run_matrix.main(part)
        problems = check_smoke(root)
        print("\n".join(problems) or "RESULT: PASS")
        return 1 if problems else 0
    refuse_unless_registered()
    for part in parts(ROOT / RESULTS_ROOT):
        # 1 means that a run failed or contradicts the ledger. With a read-back that lies,
        # the second is a result and not an error, so the other part is still collected.
        if (status := run_matrix.main([*part, "--resume"])) not in (0, 1):
            return status
    if missing := without_summary(ROOT / RESULTS_ROOT):
        print(f"NOT COMPLETE: {len(missing)} runs have no summary. Run this command again.")
        return 1
    print("COMPLETE: every planned run has a summary.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
