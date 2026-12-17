"""Gate: the N1 outcomes figure's embedded values equal the paper macros.

Phase 74 (ICML-7). The N1 figure
(``paper-icml/figures/n1-outcomes.pdf``) carries numeric values whose
display strings must equal the generated macros in
``paper/generated/numbers-n1.tex``. The figure's values are frozen into
the sibling file ``paper-icml/figures/n1-outcomes.data.json`` by
``scripts/gen_n1_outcomes_figure.py`` (so this gate does not have to
rasterise the PDF).

This script:

* parses ``numbers-n1.tex`` for the nine macros the figure uses;
* parses the companion data JSON;
* fails on any mismatch, printing exactly which macro drifted.

Shown failing on a scratch copy of ``numbers-n1.tex`` with one macro
nudged by one count. Shown failing on a scratch copy of the data JSON
with one bar shifted.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MACROS = ROOT / "paper" / "generated" / "numbers-n1.tex"
DEFAULT_DATA = ROOT / "paper-icml" / "figures" / "n1-outcomes.data.json"

FIGURE_MACROS = (
    "NegOnlyHTwoShare",
    "NegOnlyHTwoShareLow",
    "NegOnlyHTwoShareHigh",
    "NegOnlyHTwoOracle",
    "NegOnlyHTwoPrimeShare",
    "NegOnlyHTwoPrimeShareLow",
    "NegOnlyHTwoPrimeShareHigh",
    "NegOnlyHTwoPrimeBound",
    "NegOnlyHOneUnsound",
    "NegOnlyHThreeUnsoundLow",
    "NegOnlyHThreeUnsoundHigh",
)

INTEGER_MACROS = frozenset({
    "NegOnlyHOneUnsound",
    "NegOnlyHThreeUnsoundLow",
    "NegOnlyHThreeUnsoundHigh",
})


def _parse_macros(path: Path) -> dict[str, str]:
    text = path.read_text(encoding="utf-8")
    pattern = re.compile(r"\\newcommand\{\\([A-Za-z]+)\}\{(.*?)\}\s*$", re.MULTILINE)
    return {m.group(1): m.group(2) for m in pattern.finditer(text)}


def _macro_to_number(raw: str) -> float:
    s = raw.replace(r"\,", "").replace(r"\ ", "").strip()
    s = s.replace(r"\ensuremath{-}", "-").replace(r"\ensuremath{+}", "+")
    return float(s)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--macros", type=Path, default=DEFAULT_MACROS)
    parser.add_argument("--data", type=Path, default=DEFAULT_DATA)
    arguments = parser.parse_args(argv)

    if not arguments.macros.exists():
        sys.stderr.write(
            f"check_n1_figure_matches_macros: {arguments.macros} missing\n"
        )
        return 1
    if not arguments.data.exists():
        sys.stderr.write(
            f"check_n1_figure_matches_macros: {arguments.data} missing\n"
        )
        return 1

    macros = _parse_macros(arguments.macros)
    data = json.loads(arguments.data.read_text(encoding="utf-8"))

    mismatches: list[str] = []
    for name in FIGURE_MACROS:
        if name not in macros:
            mismatches.append(f"{name}: missing from {arguments.macros}")
            continue
        if name not in data:
            mismatches.append(f"{name}: missing from {arguments.data}")
            continue
        macro_val = _macro_to_number(macros[name])
        data_val = data[name]
        if name in INTEGER_MACROS:
            if int(round(macro_val)) != int(data_val):
                mismatches.append(
                    f"{name}: macros={macros[name]!r}, figure={data_val!r}"
                )
        else:
            if abs(macro_val - float(data_val)) > 5e-4:
                mismatches.append(
                    f"{name}: macros={macro_val}, figure={data_val}"
                )

    if mismatches:
        sys.stderr.write(
            "check_n1_figure_matches_macros: figure and numbers-n1.tex disagree.\n"
        )
        for line in mismatches:
            sys.stderr.write(f"  {line}\n")
        return 1

    print(
        "check_n1_figure_matches_macros: figure and numbers-n1.tex agree on"
        f" {len(FIGURE_MACROS)} macro(s)."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
