"""Agreement gate for the ICML Figure 3 (trade per system).

Phase 81 (ICML-14). Re-pools the per-cell CSV independently of the
figure generator and compares cell-by-cell against the committed
``icml-fig-trade-by-system.data.json``. Drift fails, with the first
disagreeing (system, metric) named.

Usage::

    uv run --frozen python scripts/check_icml_trade_figure.py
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
    ROOT / "paper-icml" / "figures" / "icml-fig-trade-by-system.data.json"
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

    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from gen_icml_trade_by_system import SYSTEMS, pool_from_csv  # noqa: E402

    if not arguments.csv.is_file():
        sys.stderr.write(
            f"check_icml_trade_figure: {_rel(arguments.csv)} not found\n"
        )
        return 1
    if not arguments.data.is_file():
        sys.stderr.write(
            f"check_icml_trade_figure: {_rel(arguments.data)} not found\n"
        )
        return 1

    computed = pool_from_csv(arguments.csv)
    committed = json.loads(arguments.data.read_text(encoding="utf-8"))

    disagreements: list[str] = []
    for system in SYSTEMS:
        for metric in ("undetected_duplicate_rate", "known_ambiguity_rate"):
            got = computed["cells"][system][metric]
            had = committed.get("cells", {}).get(system, {}).get(metric)
            if got != had:
                disagreements.append(f"{system}/{metric}: figure={had}, csv={got}")

    for key in ("regime", "pooling", "interval", "source"):
        if committed.get(key) != computed.get(key):
            disagreements.append(
                f"metadata key {key}: figure={committed.get(key)}, csv={computed.get(key)}"
            )

    if disagreements:
        sys.stderr.write(
            "check_icml_trade_figure: the figure and the per-cell CSV disagree.\n"
        )
        for line in disagreements:
            sys.stderr.write(f"  {line}\n")
        return 1

    print(
        f"check_icml_trade_figure: figure and {_rel(arguments.csv)} agree on"
        f" {len(SYSTEMS) * 2} metric(s)."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
