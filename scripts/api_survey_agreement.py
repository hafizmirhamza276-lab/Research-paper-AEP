#!/usr/bin/env python3
"""Phase 116: compare the author's blind sheet with coder A's sealed codes.

Codes, class mapping and GO rule: docs/45-api-survey-pilot-protocol.md, Sections 4 to 7.
It refuses to run, and shows nothing of coder A's codes, until every cell is filled in.

  python3 scripts/api_survey_agreement.py            # after the sheet is complete
  python3 scripts/api_survey_agreement.py --check    # only look for gaps and typing errors
"""
from __future__ import annotations

import argparse
import csv
import random
import statistics
import sys
from collections import Counter
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent / "reports" / "api-survey-pilot"
CANNOT = "CANNOT_CODE"
CODES = {
    "key": {"REQUIRED", "OPTIONAL", "NO", "SILENT"},
    "key_retention": {"BOUNDED", "UNBOUNDED", "SILENT", "NA"},
    "reference": {"UNIQUE", "NOT_UNIQUE", "UNSTATED", "NO", "SILENT"},
    "reference_search": {"YES", "LIST_ONLY", "NO", "SILENT", "NA"},
    "prove_applied": {"YES", "MATCH_ONLY", "NO", "SILENT"},
    "prove_not_applied": {"YES", "IF_FRESH", "NO", "SILENT"},
    "visibility_delay": {"IMMEDIATE", "BOUNDED", "UNBOUNDED", "SILENT"},
    "aggregate": {"NEVER_FALLS", "CAN_FALL", "UNSTATED", "SILENT"},
    "timeout_advice": {"RETRY_WITH_KEY", "RETRY", "CHECK_FIRST", "DO_NOT_RETRY", "CONTACT",
                       "SILENT"},
}
VARIABLES = list(CODES)


def aep_class(codes: dict[str, str], lenient: bool) -> str:
    """Section 5. Rules in order."""
    applied, absent = codes["prove_applied"], codes["prove_not_applied"]
    aggregate, delay = codes["aggregate"], codes["visibility_delay"]
    if CANNOT in (applied, absent, aggregate):
        return CANNOT
    proves_absence = absent == "YES" or (lenient and absent == "IF_FRESH")
    if applied == "YES":
        return "AUTHORITATIVE_READBACK" if proves_absence else "POSITIVE_ONLY_READBACK"
    fresh = {"IMMEDIATE", "BOUNDED"} | ({"SILENT"} if lenient else set())
    if proves_absence or (aggregate == "NEVER_FALLS" and delay in fresh):
        return "NEGATIVE_ONLY_READBACK"
    if applied in ("SILENT", "NO") and aggregate == "SILENT":
        return "NO_READBACK"
    return "FITS_NONE"


def percent(a: list[str], b: list[str]) -> float:
    return sum(x == y for x, y in zip(a, b)) / len(a)


def kappa(a: list[str], b: list[str]) -> float:
    n, ca, cb = len(a), Counter(a), Counter(b)
    expected = sum(ca[c] * cb[c] for c in set(a) | set(b)) / n**2
    return float("nan") if expected == 1 else (percent(a, b) - expected) / (1 - expected)


def ac1(a: list[str], b: list[str], categories: int) -> float:
    """Gwet's AC1. ``categories`` is the number of codes the codebook allows."""
    n, both = len(a), Counter(a) + Counter(b)
    shares = [count / (2 * n) for count in both.values()]
    expected = sum(p * (1 - p) for p in shares) / (categories - 1)
    return (percent(a, b) - expected) / (1 - expected)


def interval(a: list[str], b: list[str], rounds: int = 5000) -> tuple[float, float]:
    rng, n = random.Random(116), len(a)
    draws = sorted(
        percent([a[i] for i in pick], [b[i] for i in pick])
        for pick in ([rng.randrange(n) for _ in range(n)] for _ in range(rounds)))
    return draws[int(0.025 * rounds)], draws[int(0.975 * rounds) - 1]


def read_blind(path: Path) -> tuple[dict[str, dict[str, str]], list[float], list[str]]:
    codes, minutes, problems = {}, [], []
    with path.open(newline="", encoding="utf-8-sig") as handle:
        for row in csv.DictReader(handle):
            item = {v: (row.get(v) or "").strip().upper() for v in VARIABLES}
            for variable, code in item.items():
                if not code:
                    problems.append(f"{row['id']} {variable}: empty")
                elif code != CANNOT and code not in CODES[variable]:
                    problems.append(f"{row['id']} {variable}: '{code}' is not a code")
            try:
                minutes.append(float((row.get("minutes") or "").replace(",", ".")))
            except ValueError:
                problems.append(f"{row['id']} minutes: not a number")
            codes[row["id"]] = item
    return codes, minutes, problems


def read_sealed(path: Path) -> dict[str, dict[str, str]]:
    codes: dict[str, dict[str, str]] = {}
    with path.open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            codes.setdefault(row["id"], {})[row["variable"]] = row["code"]
    return codes


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--blind", type=Path, default=BASE / "blind-sheet.csv")
    parser.add_argument("--sealed", type=Path, default=BASE / "sealed" / "coder-a-codes.csv")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()

    author, minutes, problems = read_blind(args.blind)
    if problems:
        print(f"The sheet is not complete: {len(problems)} cells to fix.")
        print("\n".join("  " + p for p in problems[:40]))
        return 1
    if args.check:
        print("The sheet is complete. Run again without --check.")
        return 0

    sealed = read_sealed(args.sealed)
    if set(sealed) != set(author):
        raise SystemExit("the two files do not hold the same endpoints")
    ids = sorted(author)
    for codes in (author, sealed):
        for item in codes.values():
            item["class_strict"] = aep_class(item, lenient=False)
            item["class_lenient"] = aep_class(item, lenient=True)
    both = [i for i in ids if CANNOT not in (author[i]["class_strict"], sealed[i]["class_strict"])]
    print(f"Endpoints: {len(ids)}. Coded by both: {len(both)}.")
    if not both:
        print("Outcome: NO-GO")
        return 0

    print(f"\nAgreement on the {len(both)} endpoints coded by both")
    print(f"{'variable':<20}{'agree':>7}{'95% interval':>17}{'kappa':>8}{'AC1':>8}")
    result = {}
    for variable in VARIABLES + ["class_strict", "class_lenient"]:
        a, b = [author[i][variable] for i in both], [sealed[i][variable] for i in both]
        # Five classes; for a variable, its codes plus CANNOT_CODE.
        size = 5 if variable.startswith("class") else len(CODES[variable]) + 1
        low, high = interval(a, b)
        result[variable] = (percent(a, b), ac1(a, b, size))
        print(f"{variable:<20}{percent(a, b):>7.0%}{f'{low:.0%} to {high:.0%}':>17}"
              f"{kappa(a, b):>8.2f}{ac1(a, b, size):>8.2f}")
    print("kappa is 'nan' when both coders used one single code throughout")

    print("\nDisagreements (author / coder A)")
    for i in ids:
        for variable in VARIABLES:
            if author[i][variable] != sealed[i][variable]:
                print(f"  {i} {variable}: {author[i][variable]} / {sealed[i][variable]}")

    print("\nClasses (author / coder A)")
    top = {}
    for reading in ("class_strict", "class_lenient"):
        mine = Counter(author[i][reading] for i in ids if author[i][reading] != CANNOT)
        other = Counter(sealed[i][reading] for i in ids if sealed[i][reading] != CANNOT)
        top[reading] = max(mine.values()) / sum(mine.values())
        for name in sorted(set(mine) | set(other)):
            print(f"  {reading:<14}{name:<24}{mine[name]:>3} /{other[name]:>3}")

    strict, strict_ac1 = result["class_strict"]
    good = sum(result[v][0] >= 0.80 for v in VARIABLES)
    middle = statistics.median(minutes)
    checks = {
        f"G1 coded by both >= 16 ({len(both)})": len(both) >= 16,
        f"G2 strict class >= 80% and AC1 >= 0.60 ({strict:.0%}, {strict_ac1:.2f})":
            strict >= 0.80 and strict_ac1 >= 0.60,
        f"G3 variables with >= 80% agreement: at least 7 of 9 ({good})": good >= 7,
        f"G4 median minutes <= 30 ({middle:g})": middle <= 30,
        f"G5 no class above 85% under both readings ({min(top.values()):.0%})":
            min(top.values()) <= 0.85,
    }
    print("\nRule fixed before the author's codes were seen")
    for name, passed in checks.items():
        print(f"  {'pass' if passed else 'FAIL'}  {name}")
    no_go = len(both) < 12 or strict < 0.60 or min(top.values()) > 0.85
    print("Outcome:", "GO" if all(checks.values()) else "NO-GO" if no_go else "REVISE")
    return 0


if __name__ == "__main__":
    sys.exit(main())
