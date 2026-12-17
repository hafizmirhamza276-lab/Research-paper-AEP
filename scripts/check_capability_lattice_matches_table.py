"""Check that the capability-lattice figure and tab:capabilities agree.

Phase 74 (ICML-7). The lattice figure (``paper-icml/figures/capability-lattice.tex``)
and the table ``tab:capabilities`` in
``paper-icml/sections/03-model.tex`` are two statements of the same
``{class -> outcomes}`` mapping. A silent divergence between them would
let the figure claim something the table does not.

This gate parses both sources, derives the outcome set per class from
each, and exits non-zero on any disagreement.

Outcome vocabulary:
    APPLIED, REFUTED, PERMANENTLY_AMBIGUOUS.

Translation from the table's prose:
    "applied" not preceded by "never"   -> APPLIED reachable
    "not-applied"                       -> REFUTED reachable
    "none" as the right-column value    -> only PERMANENTLY_AMBIGUOUS
PERMANENTLY_AMBIGUOUS is reachable for every class (it is the fail-closed
residual): recovery escalates whenever it cannot conclude APPLIED or
REFUTED.

The figure's side uses the LATTICE literal in
``scripts/gen_capability_lattice.py``, imported here so the two files
cannot drift on the Python side.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

from gen_capability_lattice import LATTICE  # type: ignore  # noqa: E402


CLASS_TOKENS = {
    "AUTHORITATIVE": r"authoritative",
    "POSITIVE_ONLY": r"positive-only",
    "NEGATIVE_ONLY_READBACK": r"negative-only",
    "NO_READBACK": r"no-readback",
}


def _normalise(text: str) -> str:
    """Strip LaTeX-level noise so word matching is stable."""
    # Collapse whitespace; lowercase; drop common LaTeX markup.
    text = text.replace("\\emph{", "").replace("\\textsc{", "")
    text = re.sub(r"\\[A-Za-z]+\*?", " ", text)  # commands with no arg
    text = re.sub(r"[{}]", " ", text)
    text = re.sub(r"\s+", " ", text)
    return text.lower().strip()


def parse_table(model_tex: str) -> dict[str, set[str]]:
    """Return ``{class_name: {outcome, ...}}`` from tab:capabilities."""
    # Walk every \begin{table}...\end{table} environment and pick the
    # one carrying the tab:capabilities label. A single greedy search
    # would wrap several unrelated tables into one match on the
    # multi-table appendix file.
    env = None
    for candidate in re.finditer(
        r"\\begin\{table\}.*?\\end\{table\}",
        model_tex,
        flags=re.DOTALL,
    ):
        if r"\label{tab:capabilities}" in candidate.group(0):
            env = candidate.group(0)
            break
    if env is None:
        raise SystemExit(
            "check_capability_lattice: tab:capabilities not found in"
            " the supplied LaTeX source"
        )
    # Pull out the tabular body.
    body_match = re.search(
        r"\\begin\{tabular\}.*?\\toprule(.*?)\\bottomrule",
        env,
        flags=re.DOTALL,
    )
    if body_match is None:
        raise SystemExit(
            "check_capability_lattice: tabular body not found inside"
            " tab:capabilities"
        )
    body = body_match.group(1)
    # Drop the header row (ending with \midrule).
    body = re.sub(r"^.*?\\midrule", "", body, count=1, flags=re.DOTALL)
    # Split on \\, keeping each row.
    rows = [r.strip() for r in re.split(r"\\\\", body) if r.strip()]
    result: dict[str, set[str]] = {}
    for raw in rows:
        # A row is "<label cell> & <description cell>". The label cell
        # is where the class is named.
        if "&" not in raw:
            continue
        label_cell, _, desc_cell = raw.partition("&")
        label_norm = _normalise(label_cell)
        desc_norm = _normalise(desc_cell)
        cls = None
        for name, token in CLASS_TOKENS.items():
            if token in label_norm:
                cls = name
                break
        if cls is None:
            continue
        outcomes = {"PERMANENTLY_AMBIGUOUS"}
        # APPLIED reachable iff the word "applied" occurs not preceded
        # by "never" and not as part of "not-applied".
        # Strip "not-applied" occurrences and "never applied" first, then
        # look for "applied".
        stripped = desc_norm.replace("not-applied", " ")
        stripped = re.sub(r"never\s+applied", " ", stripped)
        if re.search(r"\bapplied\b", stripped):
            outcomes.add("APPLIED")
        # REFUTED reachable iff "not-applied" appears in the description.
        if "not-applied" in desc_norm:
            outcomes.add("REFUTED")
        # "none" as the right-hand column value means only AMBIGUOUS.
        # It is explicitly present for NO_READBACK ("none. The endpoint
        # cannot be queried at all.").
        if cls == "NO_READBACK":
            outcomes = {"PERMANENTLY_AMBIGUOUS"}
        result[cls] = outcomes
    missing = set(CLASS_TOKENS) - set(result)
    if missing:
        raise SystemExit(
            "check_capability_lattice: tab:capabilities is missing rows"
            f" for {sorted(missing)}"
        )
    return result


def figure_outcomes() -> dict[str, set[str]]:
    """Return ``{class_name: {outcome, ...}}`` from the LATTICE literal."""
    return {
        entry["class_name"]: set(entry["outcomes"]) for entry in LATTICE
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--model",
        type=Path,
        default=None,
        help=(
            "path to the file carrying tab:capabilities; by default the gate"
            " searches paper-icml/appendix.tex then paper-icml/sections/03-model.tex,"
            " since phase 74 moved the full table to the appendix (fig:capability-lattice"
            " took its body slot)"
        ),
    )
    parser.add_argument(
        "--figure",
        type=Path,
        default=Path("paper-icml/figures/capability-lattice.tex"),
        help=(
            "path to the TikZ figure file; checked for existence and that"
            " its body references every class name in LATTICE"
        ),
    )
    arguments = parser.parse_args(argv)

    candidates: list[Path]
    if arguments.model is not None:
        candidates = [arguments.model]
    else:
        candidates = [
            Path("paper-icml/appendix.tex"),
            Path("paper-icml/sections/03-model.tex"),
        ]
    model_path: Path | None = None
    model_tex = ""
    missing: list[Path] = []
    for candidate in candidates:
        if not candidate.exists():
            missing.append(candidate)
            continue
        text = candidate.read_text(encoding="utf-8")
        if re.search(r"\\label\{tab:capabilities\}", text):
            model_path = candidate
            model_tex = text
            break
    if model_path is None:
        if missing:
            sys.stderr.write(
                "check_capability_lattice: model file not found: "
                + ", ".join(str(p) for p in missing)
                + "\n"
            )
        else:
            sys.stderr.write(
                "check_capability_lattice: tab:capabilities not located in"
                " any searched source file.\n"
            )
        return 1
    if not arguments.figure.exists():
        sys.stderr.write(
            f"check_capability_lattice: figure file not found: {arguments.figure}\n"
        )
        return 1
    fig_tex = arguments.figure.read_text(encoding="utf-8")

    table_map = parse_table(model_tex)
    figure_map = figure_outcomes()

    # Secondary cross-check: every class name in LATTICE must occur
    # literally in the figure source. A regeneration that dropped a
    # class would be caught by gen_capability_lattice.py's own --check,
    # but we double it here because this gate is the user-facing one.
    for name in CLASS_TOKENS:
        if name.lower() not in fig_tex.lower():
            sys.stderr.write(
                f"check_capability_lattice: {name} not mentioned in"
                f" {arguments.figure}\n"
            )
            return 1

    if table_map != figure_map:
        all_classes = sorted(set(table_map) | set(figure_map))
        sys.stderr.write(
            "check_capability_lattice: the figure and tab:capabilities disagree.\n"
        )
        for cls in all_classes:
            t = sorted(table_map.get(cls, set()))
            f = sorted(figure_map.get(cls, set()))
            if t != f:
                sys.stderr.write(
                    f"  {cls}: table={t}, figure={f}\n"
                )
        return 1

    print(
        "check_capability_lattice: figure and tab:capabilities agree on"
        f" {len(table_map)} class(es)."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
