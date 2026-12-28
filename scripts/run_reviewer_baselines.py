"""Collect the two added crash-matrix baselines, B4c and B4r, beside AEP-full.

    AEP_HARNESS_SUSPEND_DISABLED=1 .venv/bin/python scripts/run_reviewer_baselines.py MODE

MODE is ``plan`` (print it and write nothing outside ``.scratch``), ``smoke`` (one small
run per system, read-back class and condition, in ``.scratch``) or ``collect``. It only calls
``experiments/run_matrix.py`` with the registered arguments, so that nothing about the
collection is typed by hand.

``collect`` refuses unless the registration and the code are committed. If it stops, the
same command continues it: a run that has a summary is never repeated.
"""

from __future__ import annotations

import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from experiments import run_matrix  # noqa: E402
from scripts.completion_by_system import SHARED_CRASH_POINTS  # noqa: E402

REGISTRATION = "reports/phase-report-107-reviewer-baselines-prediction-2026-12-28.md"
RESULTS_ROOT = "experiments/results/reviewer-baselines-2026-12-28"
SCRATCH = ROOT / ".scratch" / "phase-107"

SYSTEMS = ("AEP_FULL", "B4C_DURABLE_WORKFLOW_RECORDS_UNKNOWN",
           "B4R_DURABLE_WORKFLOW_READBACK")
SEED = 20260806
#: The smoke run must not show the workload and faults of the collection.
SMOKE_SEED = SEED + 1
#: One point at which AEP-full has an intent, and the one at which it has none.
SMOKE_POINTS = ("before_intent_write", "mid_dispatch")
RUNS_PER_CELL = 3
EXECUTIONS_PER_RUN = 10
WORKERS = 2

FROZEN_PATHS = (REGISTRATION, "aep_core", "experiments", "redis/phase2.conf",
                "scripts/run_reviewer_baselines.py",
                "scripts/analyse_reviewer_baselines.py",
                "scripts/completion_by_system.py", "scripts/check_prereg_order.py",
                "reports/prereg-blobs.json")
#: ``experiments`` holds the results too, and these change while it collects.
NOT_CODE = ":(exclude)experiments/results"


def arguments(root: Path | str, *, points=SHARED_CRASH_POINTS, runs=RUNS_PER_CELL,
              executions=EXECUTIONS_PER_RUN, seed=SEED) -> list[str]:
    repeated = [("--system", SYSTEMS), ("--crash-point", points), ("--regime", ("session-3", "p0"))]
    return ["--results-root", str(root), "--matrix-seed", str(seed),
            "--runs-per-cell", str(runs), "--executions-per-run", str(executions),
            "--workers", str(WORKERS), "--keying", "CALLER_REFERENCE",
            "--rerun-never-started",
            *(word for flag, values in repeated for v in values for word in (flag, v))]


def git(*argv: str) -> str:
    return subprocess.run(["git", "-C", str(ROOT), *argv], capture_output=True,
                          text=True, check=True).stdout.strip()


def refuse_unless_registered() -> None:
    from scripts.check_prereg_order import EXPECTED

    if not git("ls-files", "--", REGISTRATION):
        raise SystemExit(f"REFUSED: {REGISTRATION} is not committed")
    if changed := git("status", "--porcelain", "--", *FROZEN_PATHS, NOT_CODE):
        raise SystemExit(f"REFUSED: uncommitted changes:\n{changed}")
    cell = EXPECTED.get(RESULTS_ROOT)
    if cell is None or cell.prediction != REGISTRATION:
        raise SystemExit(f"REFUSED: {RESULTS_ROOT} is not registered in "
                         "scripts/check_prereg_order.py")


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 1 or argv[0] not in ("plan", "smoke", "collect"):
        print(__doc__)
        return 2
    stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    if argv[0] == "plan":
        return run_matrix.main([*arguments(SCRATCH / f"plan-{stamp}"), "--plan-only"])
    if argv[0] == "smoke":
        return run_matrix.main(arguments(SCRATCH / f"smoke-{stamp}", runs=1, executions=2,
                                         points=SMOKE_POINTS, seed=SMOKE_SEED))
    refuse_unless_registered()
    return run_matrix.main([*arguments(ROOT / RESULTS_ROOT), "--resume"])


if __name__ == "__main__":
    sys.exit(main())
