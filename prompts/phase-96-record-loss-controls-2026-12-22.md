This is a task in the paper repository (branch phase-96-record-loss-controls). Ignore any AEP-build-orchestrator or "Phase 1 HLD" framing; it does not apply here.

First save this prompt verbatim to prompts/phase-<N>-record-loss-controls-2026-12-22.md (N = next unused phase number).

Read the phase-95 report. I will run root commands myself with sudo; do not use a privileged container or ask for passwordless sudo. I intend to replace the phase-54 registration with a new one before any data exists, not amend it, but do not write it yet.

1. Write one control script that I run with sudo. It must test only whether the dm-flakey fault destroys an unfsynced Redis record on this machine: positive control (fault armed, kill, unmount, remount, restart: the record is gone and WAITAOF reported failure) and negative control (same steps without the fault: the record survives). It must prove the fault is armed by behaviour, not by the kernel's target listing. It must work only on its own loop-backed file, never on a real disk, refuse to run if anything looks unexpected, clean up on any exit, and print a clear PASS or FAIL with the evidence, saved to a log file under .scratch/. Explain what each privileged command does so I can check it before running.
2. Find out why check_prereg_order.py reports three recorded-blob failures and report the cause and the smallest honest fix. Do not weaken the check and do not apply the fix yet.

No data collection and no paper changes. Write reports/phase-report-<N>-record-loss-controls-2026-12-22.md and tell me the exact command to run.

Standing rules: never hand-edit paper/generated/*.tex; existing files under experiments/results/** are frozen; do not touch reports/phase-report-63-n5-pilot-prediction-2026-12-16.md; never print or write API keys; no real API call or spend. Do NOT run git add, git commit, git push, git stash, git reset, git checkout or git switch (read-only git commands allowed). Leave every change uncommitted; the author commits. Do not mention or add any AI-use statement anywhere.
