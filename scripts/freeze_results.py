"""Freeze the results directory: manifest the cells, then digest them.

Amendment F0(iv). A results tree that keeps changing is not evidence, and a
tree whose contents nobody enumerated is not reproducible. This writes:

  MANIFEST.md   -- run counts per cell, keyed the way the paper quotes them
                   (regime, system, crash point, response class, keying),
                   plus the totals a reader can check the tables against.
  MANIFEST.csv  -- the same, machine-readable.
  SHA256SUMS    -- over the manifest and every analysis output, so a later
                   reader can tell whether the numbers moved.

**It reads runs through ``experiments.analyze.load_run``, deliberately.** The
first version re-derived the regime, the response class and the execution
count from ``run-config.json`` and ``summary.json`` itself, and got all three
wrong: ``executions`` is spelled ``executions_planned``, ``response_class`` is
not in the run config at all (it is a property of the endpoint), and the
resulting manifest reported 0 executions across 37 cells where the analysis
saw 2 720 across 91. A manifest that disagrees with the analysis is worse than
no manifest -- it is a second, quieter set of numbers. Sharing the loader
makes agreement structural.

N1 mode
-------
On the N1 results root (``n1-negative-only-2026-12-15``), every cell collapses
to one of six keys when keyed by (regime_label, system, crash_point,
response_class, readback_keying) alone, because arm, stale-read probability q,
and foreign-writer rate rho are not part of that key.  Pass ``--n1`` to extend
each row with three extra columns -- ``declared_capability`` (the arm name),
``stale_read_probability`` and ``foreign_writer_rate`` -- by loading the N1
runs through ``scripts.analyse_n1.load_results``, the same loader the
pre-registered analysis uses, so the manifest and the analysis cannot
disagree.  Default output (flag absent) is byte-identical to earlier freeze
runs: same CSV columns, same MANIFEST.md text, same SHA256SUMS.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from experiments.analyze import load_run  # noqa: E402

SKIP_DIRECTORIES = {"analysis"}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _fmt_q(q: float) -> str:
    """Format stale_read_probability deterministically. Uses repr()."""
    return repr(q)


def _fmt_rho(rho: float) -> str:
    """Format foreign_writer_rate deterministically. 6 decimal places."""
    return f"{rho:.6f}"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results-root", type=Path, required=True)
    parser.add_argument("--label", default="")
    parser.add_argument(
        "--n1",
        action="store_true",
        help=(
            "N1 mode: extend each manifest cell with declared_capability, "
            "stale_read_probability and foreign_writer_rate columns by "
            "loading runs through scripts.analyse_n1.load_results. "
            "Default output (flag absent) is byte-identical to earlier "
            "freeze runs."
        ),
    )
    arguments = parser.parse_args(argv)
    root: Path = arguments.results_root
    n1_mode: bool = arguments.n1

    # --- N1 pre-load: build directory-name -> RunData mapping ----------------
    # Only built when --n1 is passed; in default mode this block is never entered
    # and the import of scripts.analyse_n1 never happens, so the default code
    # path remains unchanged.
    n1_map: dict[str, Any] = {}       # dir_name -> RunData
    n1_all_run_ids: set[str] = set()  # all run_ids seen by the N1 loader

    if n1_mode:
        from scripts.analyse_n1 import load_results as _n1_load_results  # noqa: PLC0415
        n1_runs, _ = _n1_load_results(root)
        n1_all_run_ids = {r.run_id for r in n1_runs}
        # Build the directory-name mapping by re-reading summary.json.
        # We match on directory name rather than run_id because the run_id in
        # events.jsonl (config["run_id"], used by load_run) and in the n1 block
        # of summary.json (n1["run_id"], used by load_results) are set by the
        # same harness initialisation but their equality is not structurally
        # enforced. The directory containing both files is the unambiguous key.
        n1_by_run_id: dict[str, Any] = {r.run_id: r for r in n1_runs}
        for entry in sorted(root.iterdir()):
            if not entry.is_dir():
                continue
            summary = entry / "summary.json"
            if not summary.exists():
                continue
            try:
                data: dict[str, Any] = json.loads(
                    summary.read_text(encoding="utf-8")
                )
            except (OSError, ValueError):
                continue
            if "n1" not in data:
                continue
            n1_run_id = str(data["n1"].get("run_id", ""))
            if n1_run_id in n1_by_run_id:
                n1_map[entry.name] = n1_by_run_id[n1_run_id]

    cells: dict[tuple[str, ...], list[str]] = defaultdict(list)
    incomplete: list[str] = []
    executions = 0
    crashed_executions = 0
    # Fail-closed tracking for N1 mode.
    unmatched_lr: list[str] = []  # dirs: load_run OK, no N1 entry
    matched_n1_run_ids: set[str] = set()

    for directory in sorted(p for p in root.iterdir() if p.is_dir()):
        if directory.name in SKIP_DIRECTORIES:
            continue
        run = load_run(directory)
        if run is None:
            # No merged log or no ledger: an interrupted attempt, which is not
            # a result and must not be counted as an empty one.
            incomplete.append(directory.name)
            continue

        if n1_mode:
            n1_data = n1_map.get(directory.name)
            if n1_data is None:
                # This run was loaded by load_run but has no N1 entry.
                # Fail closed: a manifest that covers only some arms is worse
                # than no manifest.
                unmatched_lr.append(directory.name)
                continue
            matched_n1_run_ids.add(n1_data.run_id)
            key: tuple[str, ...] = (
                run.regime_label,
                run.system,
                run.crash_point,
                run.response_class,
                run.readback_keying,
                n1_data.arm,
                _fmt_q(n1_data.stale_read_probability),
                _fmt_rho(n1_data.foreign_writer_rate),
            )
        else:
            key = (
                run.regime_label,
                run.system,
                run.crash_point,
                run.response_class,
                run.readback_keying,
            )
        cells[key].append(run.run_id)
        executions += len(run.executions)
        crashed_executions += sum(1 for e in run.executions if e.crashed)

    # --- Fail-closed N1 cross-check ------------------------------------------
    if n1_mode:
        unmatched_n1_ids = n1_all_run_ids - matched_n1_run_ids
        if unmatched_lr or unmatched_n1_ids:
            msg_parts: list[str] = []
            if unmatched_lr:
                msg_parts.append(
                    f"{len(unmatched_lr)} run(s) returned by load_run with no "
                    f"N1 entry: {unmatched_lr[:5]!r}"
                )
            if unmatched_n1_ids:
                ids_sample = sorted(unmatched_n1_ids)[:5]
                msg_parts.append(
                    f"{len(unmatched_n1_ids)} N1 run_id(s) not matched by "
                    f"load_run: {ids_sample!r}"
                )
            raise SystemExit("--n1 loader mismatch: " + "; ".join(msg_parts))

    # --- Build rows ----------------------------------------------------------
    if n1_mode:
        rows = [
            {
                "regime": key[0],
                "system": key[1],
                "crash_point": key[2],
                "response_class": key[3],
                "readback_keying": key[4],
                "declared_capability": key[5],
                "stale_read_probability": key[6],
                "foreign_writer_rate": key[7],
                "runs": len(cells[key]),
            }
            for key in sorted(cells)
        ]
    else:
        rows = [
            {
                "regime": key[0],
                "system": key[1],
                "crash_point": key[2],
                "response_class": key[3],
                "readback_keying": key[4],
                "runs": len(cells[key]),
            }
            for key in sorted(cells)
        ]

    if not rows:
        raise SystemExit(f"no completed runs under {root}")

    csv_path = root / "MANIFEST.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    cells_by_regime = Counter(row["regime"] for row in rows)
    runs_by_regime: Counter[str] = Counter()
    for row in rows:
        runs_by_regime[row["regime"]] += row["runs"]

    lines: list[str] = []
    title = f" -- {arguments.label}" if arguments.label else ""
    lines.append(f"# Results manifest{title}")
    lines.append("")

    if n1_mode:
        lines.append(
            "Run counts per cell, keyed by "
            "`(regime, system, crash point, response class, read-back keying, "
            "declared capability, stale-read probability q, foreign-writer rate rho)`. "
            "The first five dimensions are as in the standard freeze (see "
            "`scripts/freeze_results.py` docstring for the reason each is in "
            "the key). The three N1 dimensions are loaded from the `n1` block "
            "in each run's `summary.json` via `scripts.analyse_n1.load_results`, "
            "the same loader the pre-registered analysis uses, so this manifest "
            "and the N1 analysis (analysis/n1-analysis.json) are produced by "
            "the same loader as the pre-registered analysis."
        )
    else:
        lines.append(
            "Run counts per cell, keyed the way the paper quotes them. A cell is "
            "`(regime, system, crash point, response class, read-back keying)`. "
            "The regime is part of the key because pooling regimes is what "
            "disqualified the summary table as a source: a crash-free run and a "
            "run in which every execution was killed are different experiments, "
            "not repetitions of one."
        )
    lines.append("")

    if n1_mode:
        lines.append(
            "Produced by `scripts/freeze_results.py --n1`, which loads each run "
            "through both `experiments.analyze.load_run` and "
            "`scripts.analyse_n1.load_results`, so these counts and the N1 "
            "analysis (analysis/n1-analysis.json) are produced by the same "
            "loader as the pre-registered analysis."
        )
    else:
        lines.append(
            "Produced by `scripts/freeze_results.py`, which loads each run "
            "through the same `experiments.analyze.load_run` the analysis uses, "
            "so these counts and the CSVs cannot disagree."
        )
    lines.append("")
    lines.append("## Totals")
    lines.append("")
    lines.append(f"- completed runs: **{sum(runs_by_regime.values())}**")
    lines.append(f"- executions: **{executions}**")
    lines.append(f"- of which crashed: **{crashed_executions}**")
    lines.append(f"- cells: **{len(rows)}**")
    lines.append(
        f"- directories with no parsing log (interrupted, not counted): "
        f"**{len(incomplete)}**"
    )
    lines.append("")
    lines.append("## By regime")
    lines.append("")
    lines.append("| regime | cells | runs |")
    lines.append("|---|---|---|")
    for regime in sorted(cells_by_regime):
        lines.append(
            f"| `{regime}` | {cells_by_regime[regime]} | "
            f"{runs_by_regime[regime]} |"
        )
    lines.append("")
    lines.append("## Cells")
    lines.append("")

    if n1_mode:
        lines.append(
            "| regime | system | crash point | response class | keying | "
            "declared capability | q | rho | runs |"
        )
        lines.append("|---|---|---|---|---|---|---|---|---|")
        for row in rows:
            lines.append(
                f"| `{row['regime']}` | {row['system']} | "
                f"`{row['crash_point']}` "
                f"| {row['response_class']} | {row['readback_keying']} | "
                f"{row['declared_capability']} | "
                f"{row['stale_read_probability']} | "
                f"{row['foreign_writer_rate']} | "
                f"{row['runs']} |"
            )
    else:
        lines.append(
            "| regime | system | crash point | response class | keying | runs |"
        )
        lines.append("|---|---|---|---|---|---|")
        for row in rows:
            lines.append(
                f"| `{row['regime']}` | {row['system']} | `{row['crash_point']}` "
                f"| {row['response_class']} | {row['readback_keying']} | "
                f"{row['runs']} |"
            )

    if incomplete:
        lines.append("")
        lines.append("## Directories without a parsing run log")
        lines.append("")
        lines.append(
            "Interrupted attempts. They contribute nothing to any number in "
            "the paper, and are listed so the difference between the "
            "directory count and the run count is accounted for rather than "
            "noticed."
        )
        lines.append("")
        for name in incomplete:
            lines.append(f"- `{name}`")

    manifest_path = root / "MANIFEST.md"
    # newline="\n" because MANIFEST.md is HASHED into SHA256SUMS below. Without
    # it, write_text translates to \r\n on Windows and the manifest's content
    # digest becomes platform-dependent -- a defect no path-spelling fix
    # repairs, since the bytes themselves differ.
    manifest_path.write_text(
        "\n".join(lines) + "\n", encoding="utf-8", newline="\n"
    )

    analysis = root / "analysis"
    digested = [manifest_path, csv_path]
    if analysis.is_dir():
        digested += sorted(p for p in analysis.glob("*") if p.is_file())
    # as_posix() because str(PurePath) renders "analysis\per-execution.csv" on
    # Windows, naming a file that does not exist under that spelling; and
    # newline="\n" for the same reason as MANIFEST.md above. The committed
    # convention is forward slashes and LF, and a manifest is only useful if it
    # verifies on the platform the reviewer happens to have.
    sums = [
        f"{sha256(path)}  {path.relative_to(root).as_posix()}"
        for path in digested
    ]
    (root / "SHA256SUMS").write_text(
        "\n".join(sums) + "\n", encoding="utf-8", newline="\n"
    )

    print(f"wrote {manifest_path}")
    print(f"wrote {csv_path}")
    print(f"wrote {root / 'SHA256SUMS'}  ({len(sums)} files)")
    print()
    print(
        f"completed runs {sum(runs_by_regime.values())}   "
        f"executions {executions} ({crashed_executions} crashed)   "
        f"cells {len(rows)}   incomplete dirs {len(incomplete)}"
    )
    for name in incomplete:
        print(f"  incomplete: {name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
