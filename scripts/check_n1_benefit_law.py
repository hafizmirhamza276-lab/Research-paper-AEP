"""Fail when the exploratory benefit-law numbers or their label drift.

Phase 91. The paper compares the N1 benefit under foreign writers with
exp(-rho W), after the fact. This gate holds that comparison to its sources:

* **rows -> results.** Every result in the JSON is recomputed from its rows,
  bootstrap intervals included, and must be identical.
* **frozen analysis.** The pre-registered analysis computed the mean of
  exp(-rho W) and the refutation count per crash point with other code. Both
  must agree with the rows.
* **raw runs -> rows.** Where the frozen run directories are present, rows and
  generator replay are extracted again and must be identical. A clone or the
  review supplement has no run directories; the gate then says SKIP.
* **macros.** Every ``\\NegOnlyLaw*`` macro in ``numbers-n1.tex`` equals what the
  generator makes of the JSON.
* **prose.** Every paragraph that quotes one of those macros says "exploratory"
  and "post hoc". While a crash point disagrees, the main text names it beside
  the pooled value. If the pooled interval excluded zero, the main text could
  not quote the law at all.

It does not decide whether the law holds for real foreign writers: the
harness's writer is a Poisson generator, so nothing here could.

Usage:
    python scripts/check_n1_benefit_law.py
    python scripts/check_n1_benefit_law.py --json F --generated DIR --paper DIR
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.analyse_n1_benefit_law import (  # noqa: E402
    ROW_FIELDS, extract, results)
from scripts.paper_tables import (  # noqa: E402
    N1_ANALYSIS, N1_BENEFIT_LAW, N1_ROOT, benefit_law_macros)

MACRO = re.compile(r"\\NegOnlyLaw[A-Za-z]+")
#: The law as the main text writes it.
LAW = r"e^{-\rho W}"


def _differences(want, got, where: str = "") -> list[str]:
    """Paths at which two JSON values differ (the first few)."""
    if isinstance(want, dict) and isinstance(got, dict):
        return [d for key in sorted(set(want) | set(got))
                for d in _differences(want.get(key), got.get(key),
                                      f"{where}.{key}" if where else key)]
    if isinstance(want, list) and isinstance(got, list) \
            and len(want) == len(got):
        return [d for i, pair in enumerate(zip(want, got))
                for d in _differences(*pair, f"{where}[{i}]")]
    return [] if want == got else [f"{where}: {got!r}, recomputed {want!r}"]


def check_results(law: dict) -> list[str]:
    if law["row_fields"] != list(ROW_FIELDS):
        return [f"row fields are {law['row_fields']}, want {list(ROW_FIELDS)}"]
    again = json.loads(json.dumps(results(law)))
    return _differences(again, law["results"])[:8]


def check_frozen(law: dict, analysis: dict) -> list[str]:
    import math

    out = []
    frozen = analysis["h2_prime"]["per_rho"][0]
    rho = frozen["rho"]
    for point, want in frozen["predicted_per_crash_point"].items():
        rows = [dict(zip(ROW_FIELDS, r)) for r in law["rows"]
                if law["cells"][r[0]] == {"crash_point": point, "q": 0.0}]
        rows = [r for r in rows if r["applied"] == 0]
        if want["mean_exp_neg_rho_W"] is None:
            if rows:
                out.append(f"{point}: rows where the frozen analysis has none")
            continue
        mean = sum(math.exp(-rho * r["window_ms"] / 1000)
                   for r in rows) / max(1, len(rows))
        if abs(mean - want["mean_exp_neg_rho_W"]) > 1e-9:
            out.append(f"{point}: mean exp(-rho W) is {mean:.6f}, the frozen "
                       f"analysis has {want['mean_exp_neg_rho_W']:.6f}")
        cell = [c for c in analysis["per_cell"]
                if c["arm"] == "NEGATIVE_ONLY_READBACK" and c["q"] == 0
                and c["rho"] > 0 and c["crash_point"] == point]
        refuted = sum(r["refuted"] for r in rows)
        if len(cell) != 1 or cell[0]["SOUND_refuted"] != refuted:
            out.append(f"{point}: {refuted} refutations, the frozen analysis "
                       f"has {[c['SOUND_refuted'] for c in cell]}")
    return out


def check_raw(law: dict, root: Path) -> list[str] | None:
    """``None`` when the run directories are not in this tree."""
    if not any(root.glob("*/summary.json")):
        return None
    data, _ = extract(root)
    data = json.loads(json.dumps(data))
    return _differences(data, {key: law[key] for key in data})[:8]


def check_macros(json_path: Path, generated: Path, analysis: Path) -> list[str]:
    text = (generated / "numbers-n1.tex").read_text(encoding="utf-8")
    have = dict(re.findall(
        r"(?m)^\\newcommand\{\\(NegOnlyLaw[A-Za-z]+)\}\{(.*)\}\s*$", text))
    try:
        want = {name: value for name, value, *_ in
                benefit_law_macros(json_path, analysis)}
    except SystemExit as exc:
        return [str(exc)]
    return [f"\\{name}: {have.get(name)!r}, generated {want.get(name)!r}"
            for name in sorted(set(have) | set(want))
            if have.get(name) != want.get(name)]


def check_prose(law: dict, paper: Path) -> list[str]:
    out = []
    quoted = 0
    for path in [*sorted((paper / "sections").glob("*.tex")),
                 paper / "main.tex", paper / "appendix.tex"]:
        text = re.sub(r"(?m)^[ \t]*%.*\n?", "",
                      path.read_text(encoding="utf-8"))
        body = path.name != "appendix.tex"
        for para in re.split(r"\n\s*\n", text):
            # The main text states the law without its numbers (phase 94), so
            # there the formula counts as a quotation too.
            if not MACRO.search(para) and not (body and LAW in para):
                continue
            quoted += 1
            where = f"{path.name}: {' '.join(para.split())[:60]!r}"
            for label in ("exploratory", "post hoc"):
                if label not in " ".join(para.split()).lower():
                    out.append(f"{where} quotes the law without {label!r}")
            if not body:
                continue
            if law["results"]["pooled"]["interval_excludes_zero"]:
                out.append(f"{where} quotes the law in the main text, but the "
                           "pooled interval excludes zero")
            if law["results"]["crash_points_whose_interval_excludes_zero"] \
                    and r"\NegOnlyLawMissObserved" not in para \
                    and "one crash point fell short" not in " ".join(
                        para.split()):
                out.append(f"{where} quotes the law and does not name the "
                           "crash point that disagrees")
    if not quoted:
        out.append("no paragraph quotes the benefit law; drop its macros")
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", type=Path, default=N1_BENEFIT_LAW)
    parser.add_argument("--analysis", type=Path, default=N1_ANALYSIS)
    parser.add_argument("--results-root", type=Path, default=N1_ROOT)
    parser.add_argument("--generated", type=Path,
                        default=ROOT / "paper" / "generated")
    parser.add_argument("--paper", type=Path, default=ROOT / "paper-icml")
    args = parser.parse_args(argv)
    law = json.loads(args.json.read_text(encoding="utf-8"))
    analysis = json.loads(args.analysis.read_text(encoding="utf-8"))

    groups: list[tuple[str, list[str] | None, str]] = [
        ("results follow from the rows", check_results(law), ""),
        ("rows agree with the pre-registered analysis's own prediction",
         check_frozen(law, analysis), ""),
        ("rows and replay follow from the frozen runs",
         check_raw(law, args.results_root), "no run directories in this tree"),
        ("macros follow from the JSON",
         check_macros(args.json, args.generated, args.analysis), ""),
        ("every quotation is labeled, and the disagreement is named",
         check_prose(law, args.paper)
         if (args.paper / "main.tex").is_file() else None,
         "no paper source in this tree"),
    ]
    total = 0
    for title, problems, why in groups:
        if problems is None:
            print(f"  SKIP  {title}: {why}")
            continue
        print(f"  {'FAIL' if problems else 'PASS'}  {title}")
        for problem in problems:
            print(f"        {problem}")
        total += len(problems)
    print(f"benefit law (exploratory, post hoc): {total} problem(s)")
    return 1 if total else 0


if __name__ == "__main__":
    raise SystemExit(main())
