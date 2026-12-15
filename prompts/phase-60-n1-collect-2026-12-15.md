# Phase 60 - N1.4b-2: collect the NEGATIVE_ONLY_READBACK experiment

Issued by the author on 2026-12-15, after the pre-registration commit bb44175
(reports/phase-report-58-n1-prediction-2026-12-15.md) and the gate registration
(Phase 59, commits 709b8f2, c2bb3f1, 7061312).

Instruction: collect exactly the design pre-registered in that file, section 6, with no change.
Results root: experiments/results/n1-negative-only-2026-12-15

Command:

    R=experiments/results/n1-negative-only-2026-12-15
    docker compose -f compose.phase2.yml up -d --wait
    docker exec aep-phase2-redis72 redis-cli -n 15 SET aep:test-instance-marker 1
    AEP_HARNESS_SUSPEND_DISABLED=1 uv run --frozen python -m experiments.run_matrix \
      --results-root "$R" --regime n1 --max-tier 6 --redis-url redis://127.0.0.1:6381/15

Resume after an interruption: the same command with --resume.

Host: machine A300704, WSL2 Ubuntu 26.04.1, native Docker Engine, AC power, standby,
hibernation and lid-close sleep disabled on 2026-12-15. dm-flakey is unavailable on this
host and is not used by this experiment.

Stopping rule: collect all 1 080 planned runs; no early stopping on any outcome.
No other work uses Docker or Redis on this host during collection.
