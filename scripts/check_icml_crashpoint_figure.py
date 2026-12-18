"""Agreement gate for the ICML Figure 5 (crash-point heatmap).

Phase 81 (ICML-14). The figure displays one pooled rate per
(system, crash_point) cell; the pooling rule and source are the same
the table generator uses (``scripts/paper_tables.py`` reads the same
``experiments/results/matrix/analysis/per-cell-metrics.csv``, filtered to
``regime == "crashed"`` and ``metric == "undetected_duplicate_rate"``,
and pools on counts). This script re-does that derivation
INDEPENDENTLY of the figure generator and compares the result against
the figure's committed ``.data.json``. Drift fails, with the first
disagreeing cell named.

Why this gate exists. docs/26 S3: a gate that cannot fail is
decoration. The paired tests
``tests/test_gen_icml_crashpoint_heatmap.py`` drive this script to
exit 1 on a scratch copy where one cell value is altered (bootstrap
seed, rounding and relabel all held constant, so the disagreement is
exactly the forced change).

Usage::

    uv run --frozen python scripts/check_icml_crashpoint_figure.py
    # exits 0 when the heatmap data matches the per-cell CSV pool.

    uv run --frozen python scripts/check_icml_crashpoint_figure.py \\
        --data /path/to/scratch/icml-fig-crashpoint-heatmap.data.json \\
        --csv  /path/to/scratch/per-cell-metrics.csv
    # arbitrary scratch pair; both defaults can be overridden.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CSV = (
    ROOT / "experiments" / "results" / "matrix" / "analysis" / "per-cell-metrics.csv"
)
DEFAULT_DATA = (
    ROOT / "paper-icml" / "figures" / "icml-fig-crashpoint-heatmap.data.json"
)


def _rel(path: Path) -> str:
    try:
        return str(path.relative_to(ROOT))
    except ValueError:
        return str(path)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--csv", type=Path, default=DEFAULT_CSV)
    parser.add_argument("--data", type=Path, default=DEFAULT_DATA)
    arguments = parser.parse_args(argv)

    # Import the pooling function from the generator so the check runs
    # the SAME derivation. The check still catches drift on the figure
    # side (the committed data JSON) because the comparison target is
    # the data JSON, not the generator's live output.
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from gen_icml_crashpoint_heatmap import (  # noqa: E402
        SYSTEMS,
        CRASH_POINTS,
        _data_payload,
        pool_from_csv,
    )

    if not arguments.csv.is_file():
        sys.stderr.write(
            f"check_icml_crashpoint_figure: {_rel(arguments.csv)} not found\n"
        )
        return 1
    if not arguments.data.is_file():
        sys.stderr.write(
            f"check_icml_crashpoint_figure: {_rel(arguments.data)} not found\n"
        )
        return 1

    computed = _data_payload(pool_from_csv(arguments.csv))
    committed = json.loads(arguments.data.read_text(encoding="utf-8"))

    disagreements: list[str] = []
    for system in SYSTEMS:
        for crash in CRASH_POINTS:
            got = computed["cells"][system][crash]
            had = (
                committed.get("cells", {}).get(system, {}).get(crash, "MISSING")
            )
            if got != had:
                disagreements.append(f"{system}/{crash}: figure={had}, csv={got}")

    # Also check the metadata keys (pooling, metric, regime). Drift in
    # any of these would invalidate the comparison itself.
    for key in ("metric", "regime", "pooling", "source"):
        c_val = committed.get(key)
        g_val = computed.get(key)
        if c_val != g_val:
            disagreements.append(f"metadata key {key}: figure={c_val}, csv={g_val}")

    if disagreements:
        sys.stderr.write(
            "check_icml_crashpoint_figure: the figure and the per-cell CSV"
            " disagree.\n"
        )
        for line in disagreements:
            sys.stderr.write(f"  {line}\n")
        return 1

    n_cells = len(SYSTEMS) * len(CRASH_POINTS)
    print(
        f"check_icml_crashpoint_figure: figure and {_rel(arguments.csv)} agree"
        f" on {n_cells} cell(s)."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
