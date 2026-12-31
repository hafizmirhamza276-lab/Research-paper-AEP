"""Generate the manuscript's evaluation tables and numbers from the frozen CSVs.

Amendment F3: *"Every number in the paper carries a pointer (in a LaTeX
comment) to its CSV cell or raw report section."* The strongest form of that is
not to write the numbers by hand at all. Everything this script emits carries a
generated comment naming the file, the filter and the arithmetic that produced
it, so a reviewer can recompute any cell without reading Python.

Two rules are enforced here rather than remembered:

1. **``analysis/table-1.csv`` is never read.** Session 3B §F2 banned it: it
   pools fault regimes and response classes, so its rates are a property of the
   collected mix. The only rate source is ``per-cell-metrics.csv``.

2. **Regimes are never pooled.** Every rollup below filters to one regime and
   says which in the emitted comment. The default is the crashed regime, which
   is the one the duplicate/ambiguity claims are about; the crash-free ``p0``
   regime and the ``redis-kill-preack`` regime are reported separately because
   they are different experiments.

Amendment G1 adds a third rule, because the manuscript's framing now turns on
it:

3. **Detection and prevention are separate claims with separate numbers.** The
   pre-dispatch intent ledger is what makes an outcome detectable; the
   ``WAITAOF`` barrier is what withholds an effect when the coordinator is
   lost. They are measured by different metrics, on different regimes, against
   different baselines, and this script emits them as different macros so that
   no sentence can borrow one's evidence for the other. ``\\BthreeVsAep*``
   exists precisely so the ablation's *null* result is quotable rather than
   paraphrased.

Usage:
    python scripts/paper_tables.py --analysis experiments/results/matrix/analysis \\
                                   --fsync-analysis experiments/results/fsync-always/analysis \\
                                   --flakey experiments/results \\
                                   --out paper/generated
"""

from __future__ import annotations

import argparse
import ast
import csv
import json
import math
import random
import re
import statistics
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any, Callable, Iterable

# check_paper_numbers.py runs this file as a script, so sys.path[0] is
# scripts/ and `experiments` is not importable without help. Reusing the
# repository's exact Fisher implementation rather than reimplementing it is
# the point: a second implementation is a second thing to keep correct.
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

# Amendment 3 pinned the lower-mode boundary before the `always` arm
# was collected, in the pre-registered instrument. Importing it is how
# the manuscript and the analysis stay on one definition.
sys.path.insert(0, str(ROOT / "scripts"))
from power_analysis import lower_mode_difference  # noqa: E402

from experiments.statistics import (  # noqa: E402
    fisher_exact_two_tailed,
    wilson_interval,
    wilson_upper_bound,
)

# One definition of the exclusion, shared with the figure writer. See the
# comment beside MIS_MAPPED_CRASH_POINT below.
from experiments.analyze import (  # noqa: E402
    DEFERRED_BASELINE_SYSTEMS,
    MIS_MAPPED_CRASH_POINT,
    admissible_to_a_pooled_rate,
)

#: The explicit fault-regime label whose runs answer RQ1.
CRASHED_REGIME = "crashed"
CRASH_FREE_REGIME = "p0"
REDIS_KILL_REGIME = "redis-kill-preack"

#: Phase 53. ``experiments/baselines/crash_points.py`` maps BOTH
#: ``after_barrier_before_dispatch`` and ``mid_dispatch`` onto one
#: ``BaselineCrashPoint``, and that value is the whole of
#: ``DEFERRED_BASELINE_POINTS``, so the harness delivered the first by the
#: deferred watchdog: the request was sent and the provider could already have
#: applied the mutation. The cell therefore measures a kill DURING
#: transmission, not before it, and it is dropped from every POOLED baseline
#: rate.
#:
#: AEP-full and B3 keep the cell. ``harness/crash_points.py`` gives the two
#: names different values and defers only ``mid_dispatch``, so their kill there
#: was always immediate -- 0 applied effects and 0 dispatch attempts in 90/90.
#:
#: The exclusion is asymmetric on purpose, and every rate computed through
#: :func:`pooled_rows` says so in its provenance comment: baselines pool over
#: five crash points, AEP-full and B3 over six.
#:
#: The position itself was re-collected with ``SIGKILL_IMMEDIATE`` on
#: 2026-09-24 (``prompts/phase-53-abd-immediate-2026-09-24.md``). That
#: collection is a DIFFERENT SESSION and is never pooled with this one; it is
#: read separately, through ``--abd-immediate``, into the ``\Abd*`` macros.
#: Imported, not restated. The figures apply the same rule from the same
#: names (``experiments/analyze.py``), because when the tables dropped these
#: cells and the figures did not, the supplementary figure plotted 0.7978 for
#: B0 against the outcomes table's 0.7417--0.7833 for six weeks.
#:
#: B5/B5b are absent from the set: the Temporal worker reads the roadmap name
#: directly and was never affected.

#: Said once, and quoted into every provenance comment that depends on it.
POOLED_EXCLUSION_NOTE = (
    "POOLED RATES EXCLUDE the five baselines' "
    f"{MIS_MAPPED_CRASH_POINT} cells (phase 53): the harness delivered them "
    "by the deferred watchdog, so they measure a kill during transmission. "
    "AEP-full and B3 keep the cell; their kill there was immediate"
)


def pooled_rows(rows: Iterable[dict[str, str]]) -> list[dict[str, str]]:
    """Rows admissible to a **pooled** rate.

    Drops exactly the five baselines' :data:`MIS_MAPPED_CRASH_POINT` cells and
    nothing else. A row without a ``crash_point`` column is kept: pooled
    sources that do not resolve crash points cannot carry the defect.
    """
    return [row for row in rows if admissible_to_a_pooled_rate(row)]

RESPONSE_ORDER = [
    "AUTHORITATIVE_READBACK",
    "POSITIVE_ONLY_READBACK",
    "NO_READBACK",
]
RESPONSE_SHORT = {
    "AUTHORITATIVE_READBACK": r"\textsc{auth}",
    "POSITIVE_ONLY_READBACK": r"\textsc{pos-only}",
    "NO_READBACK": r"\textsc{none}",
}
SYSTEM_ORDER = [
    "B0_NAIVE_RETRY",
    "B1_LEASE_ONLY",
    "B2_CAS_ONLY",
    "B4_DURABLE_WORKFLOW",
    "B4B_DURABLE_WORKFLOW_AT_MOST_ONCE",
    "B3_INTENT_NO_BARRIER",
    "AEP_FULL",
]
SYSTEM_LABEL = {
    "B0_NAIVE_RETRY": "B0 naive retry",
    "B1_LEASE_ONLY": "B1 lease-only",
    "B2_CAS_ONLY": "B2 CAS-only",
    "B3_INTENT_NO_BARRIER": "B3 intent, no barrier",
    "B4_DURABLE_WORKFLOW": r"B4 durable, $\infty$ attempts",
    "B4B_DURABLE_WORKFLOW_AT_MOST_ONCE": "B4b durable, 1 attempt",
    "AEP_FULL": r"\textbf{AEP-full}",
}
CRASH_POINT_LABEL = {
    "before_intent_write": r"\texttt{before\_intent\_write}",
    "after_intent_before_barrier": (
        r"\shortstack[l]{\texttt{after\_intent\_}\\\texttt{before\_barrier}}"
    ),
    "after_barrier_before_dispatch": (
        r"\shortstack[l]{\texttt{after\_barrier\_}\\\texttt{before\_dispatch}}"
    ),
    "mid_dispatch": r"\texttt{mid\_dispatch}",
    "after_response_before_resolution": (
        r"\shortstack[l]{\texttt{after\_response\_}\\\texttt{before\_resolution}}"
    ),
    "after_resolution_before_barrier": (
        r"\shortstack[l]{\texttt{after\_resolution\_}\\\texttt{before\_barrier}}"
    ),
}
CRASH_POINT_ORDER = list(CRASH_POINT_LABEL)


def read_rows(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    # The frozen Session-3 derivative predates explicit regime names. Normalize
    # its legacy label in memory; the frozen source is never rewritten. Fresh
    # analysis output already uses ``crashed``.
    for row in rows:
        if row.get("regime") == "(session-3)":
            row["regime"] = CRASHED_REGIME
    return rows


def totals(
    rows: Iterable[dict[str, str]], metric: str
) -> tuple[int, int]:
    successes = total = 0
    for row in rows:
        if row["metric"] != metric:
            continue
        successes += int(row["successes"])
        total += int(row["total"])
    return successes, total


def rate(successes: int, total: int) -> str:
    return f"{successes / total:.4f}" if total else "---"


def fraction(successes: int, total: int) -> str:
    return f"{successes}/{total}" if total else "---"


def emit_outcomes_table(rows: list[dict[str, str]], out: Path) -> None:
    """The anchor table: the trilemma, per system and endpoint capability.

    The file carries two captions over one set of rows (phase 88), and the
    tree that inputs it picks one: the ICML caption where
    ``\\IcmlOutcomesPoolingRef`` is defined, the IEEE caption otherwise. The
    ICML port moved the crash-point accounting and the zero-count bound out of
    the evaluation section, so the IEEE caption's pointers to that section are
    wrong there. ``paper-icml/sections/06-evaluation.tex`` defines the two
    pointer macros; the IEEE tree defines neither and renders as before.
    """
    # Pooled across crash points, so the phase-53 exclusion applies: the
    # baseline rows pool five crash points and AEP-full/B3 pool six. The
    # caption says so.
    crashed = pooled_rows(r for r in rows if r["regime"] == CRASHED_REGIME)
    grouped: dict[tuple[str, str], list[dict[str, str]]] = defaultdict(list)
    for row in crashed:
        grouped[(row["system"], row["response_class"])].append(row)

    lines: list[str] = []
    lines.append(
        "% GENERATED by scripts/paper_tables.py -- do not edit by hand."
    )
    lines.append("% Source: analysis/per-cell-metrics.csv")
    lines.append(f"% Filter: regime == {CRASHED_REGIME!r} ONLY.")
    lines.append(
        "%   Every execution in these cells was killed at the cell's crash"
    )
    lines.append(
        "%   point. The crash-free (p0) and hard-Redis-kill (redis-kill-preack)"
    )
    lines.append(
        "%   regimes are DIFFERENT EXPERIMENTS and are reported separately;"
    )
    lines.append("%   pooling them is what got analysis/table-1.csv banned.")
    lines.append(
        "% Each cell = sum(successes)/sum(total) over the six crash points."
    )
    lines.append(r"\begin{table*}[t]")
    lines.append(r"\centering")
    lines.append(r"\ifdefined\IcmlOutcomesPoolingRef\else")
    lines.append(
        r"\caption{The trilemma, measured. Every execution in every cell was "
        r"killed at one of the crash points of \cref{tab:crashpoints}; "
        r"rates are over executions, pooled across crash points within one "
        r"endpoint capability. The systems do not all pool the same number "
        r"of them, and \cref{sec:eval-setup} says why. AEP-full and B3 pool "
        r"six. B4 and B4b pool five, their "
        r"\texttt{after\_barrier\_before\_dispatch} cells excluded because "
        r"the harness delivered that kill inside the socket wait rather "
        r"than before dispatch. B0 to B2 pool four, for that reason and "
        r"because \texttt{after\_intent\_before\_barrier} cannot occur in a "
        r"system that writes no intent. The per-crash-point rates behind "
        r"every cell here are in the artifact\'s per-cell metrics. "
        r"\textsc{auth}/\textsc{pos-only}/\textsc{none} "
        r"are the reconciliation capabilities of \cref{tab:capabilities}. "
        r"AEP-full and B3 --- the same protocol with and without the "
        r"durability barrier --- are the only systems that record any "
        r"declared ambiguity, and the only two whose undetected-duplicate "
        r"and lost-effect columns are zero throughout. Their equality in "
        r"every cell shown is this paper's ablation result rather than an "
        r"accident of this table, but the evidence for it is a bound obtained "
        r"by pooling these columns, not by testing the cells individually: "
        r"\cref{sec:eval-detection} puts both zero-event rates in "
        r"$[0,\AblationZeroUpperRun{}\%]$ at joint coverage of at least "
        r"80\%, four simultaneous bounds being two metrics on two "
        r"systems. The per-class cells this table is organized by are not "
        r"separately bounded --- at that scope the width would be "
        r"\AblationZeroUpperPerClass{} percentage points --- so what the "
        r"table shows per class is no observed difference, and "
        r"\cref{sec:eval-detection} is where the claim is quantified. "
        r"Source: the artifact\'s per-cell metrics, crashed regime only.}"
    )
    lines.append(r"\fi")
    lines.append(r"\ifdefined\IcmlOutcomesPoolingRef")
    lines.append(icml_outcomes_caption(grouped))
    lines.append(r"\fi")
    lines.append(r"\label{tab:outcomes}")
    lines.append(r"\small")
    lines.append(r"\begin{tabular}{@{}l" + "ccc" * 3 + r"@{}}")
    lines.append(r"\toprule")
    lines.append(
        r"& \multicolumn{3}{c}{undetected duplicate}"
        r"& \multicolumn{3}{c}{lost effect}"
        r"& \multicolumn{3}{c}{declared ambiguity}\\"
    )
    lines.append(r"\cmidrule(lr){2-4}\cmidrule(lr){5-7}\cmidrule(lr){8-10}")
    header = " & ".join(RESPONSE_SHORT[c] for c in RESPONSE_ORDER)
    lines.append(f"system & {header} & {header} & {header}\\\\")
    lines.append(r"\midrule")

    for system in SYSTEM_ORDER:
        cells: list[str] = []
        present = False
        for metric in (
            "undetected_duplicate_rate",
            "lost_effect_rate",
            "known_ambiguity_rate",
        ):
            for response in RESPONSE_ORDER:
                successes, total = totals(
                    grouped.get((system, response), []), metric
                )
                if total:
                    present = True
                cells.append(rate(successes, total))
        if not present:
            continue
        lines.append(
            f"{SYSTEM_LABEL[system]} & " + " & ".join(cells) + r"\\"
        )

    # Phase 108: a later session, never pooled with the rows above. The macro
    # is in numbers-n1.tex, which only the ICML tree inputs.
    lines.append(r"\ifdefined\ReviewerOutcomeRows")
    lines.append(r"\midrule")
    lines.append(r"\ReviewerOutcomeRows")
    lines.append(r"\fi")
    # Phase 114: B4cr, from a third session. Same reason, same file.
    lines.append(r"\ifdefined\CombOutcomeRow")
    lines.append(r"\midrule")
    lines.append(r"\CombOutcomeRow")
    lines.append(r"\fi")
    lines.append(r"\bottomrule")
    lines.append(r"\end{tabular}")
    lines.append(r"\end{table*}")

    # The denominators, as a comment, so no reader has to trust the rates.
    lines.append("")
    lines.append("% Denominators (executions) per (system, response class):")
    for system in SYSTEM_ORDER:
        for response in RESPONSE_ORDER:
            group = grouped.get((system, response), [])
            successes, total = totals(group, "undetected_duplicate_rate")
            if not total:
                continue
            # Runs are counted on ONE metric's rows. Summing over all of them
            # would multiply by the metric count, and recovery_success_rate
            # reports 0 runs for a system with no recovery service, which
            # would drag a min() to zero.
            runs = sum(
                int(r["runs"])
                for r in group
                if r["metric"] == "undetected_duplicate_rate"
            )
            points = sorted(
                {
                    r["crash_point"]
                    for r in group
                    if r["metric"] == "undetected_duplicate_rate"
                }
            )
            lines.append(
                f"%   {system:<34} {response:<24} "
                f"executions={total:<5} runs={runs:<4} "
                f"crash_points={len(points)}"
            )
    (out / "table-outcomes.tex").write_text(
        "\n".join(lines) + "\n", encoding="utf-8"
    )


#: The systems the ICML caption groups by how many crash points they pool.
OUTCOMES_POOL_GROUPS = (
    ("AEP-full and B3 pool", ("AEP_FULL", "B3_INTENT_NO_BARRIER")),
    ("B4 and B4b", ("B4_DURABLE_WORKFLOW",
                    "B4B_DURABLE_WORKFLOW_AT_MOST_ONCE")),
    ("B0 to B2", ("B0_NAIVE_RETRY", "B1_LEASE_ONLY", "B2_CAS_ONLY")),
)
_COUNT_WORDS = {1: "one", 2: "two", 3: "three", 4: "four", 5: "five",
                6: "six"}


def icml_outcomes_caption(
    grouped: dict[tuple[str, str], list[dict[str, str]]]
) -> str:
    """The ICML caption, with its crash-point counts read from the rows."""
    parts: list[str] = []
    for label, systems in OUTCOMES_POOL_GROUPS:
        counts = {
            len({r["crash_point"] for r in grouped[(system, response)]
                 if r["metric"] == "undetected_duplicate_rate"})
            for system in systems
            for response in RESPONSE_ORDER
            if grouped.get((system, response))
        }
        if not counts:
            continue
        if len(counts) != 1:
            raise SystemExit(
                f"table-outcomes: {systems} pool {sorted(counts)} crash "
                "points; the caption states one number for the group"
            )
        parts.append(f"{label} {_COUNT_WORDS[counts.pop()]}")
    pooling = ", ".join(parts)
    return (
        r"\caption{The trilemma, measured. Every execution was killed at one "
        r"of the crash points of \cref{tab:crashpoints}; rates are over "
        r"executions, pooled across crash points within "
        r"one endpoint capability. "
        + pooling
        + r" crash points, for the reasons in \IcmlOutcomesPoolingRef{}. "
        r"The rows below each rule are a later session over the four "
        r"crash points that all systems share, not pooled with the "
        r"rest; \IcmlOutcomesCombinedRef{} gives AEP-full beside B4cr. "
        r"AEP-full, its ablation B3, B4c and B4cr are the only systems that "
        r"declare ambiguity and the only ones whose silent columns are zero "
        r"throughout. The read-back was prompt and truthful in every cell here. "
        r"A third "
        r"silent outcome, success recorded for a call never applied, is "
        r"\FalseSuccessMatrix{} in every cell. The "
        r"bound on the zero counts is in "
        r"\IcmlOutcomesBoundRef{}.}"
    )


def emit_ambiguity_by_crashpoint(rows: list[dict[str, str]], out: Path) -> None:
    """Where AEP's declared ambiguity comes from, and where it does not."""
    crashed = [
        r
        for r in rows
        if r["regime"] == CRASHED_REGIME
        and r["system"] == "AEP_FULL"
        and r["metric"] == "known_ambiguity_rate"
    ]
    table: dict[tuple[str, str], tuple[int, int]] = {}
    for row in crashed:
        table[(row["crash_point"], row["response_class"])] = (
            int(row["successes"]),
            int(row["total"]),
        )

    lines: list[str] = []
    lines.append(
        "% GENERATED by scripts/paper_tables.py -- do not edit by hand."
    )
    lines.append(
        "% Source: analysis/per-cell-metrics.csv, "
        "metric=known_ambiguity_rate,"
    )
    lines.append(f"%         system=AEP_FULL, regime={CRASHED_REGIME!r}.")
    lines.append("% Cells are successes/total straight from the CSV row.")
    lines.append(r"\begin{table}[t]")
    lines.append(r"\centering")
    lines.append(
        r"\caption{AEP-full's declared-ambiguity rate, by crash point and "
        r"endpoint capability. The rate is not a constant of the protocol: it "
        r"is zero where the crash precedes the intent write (nothing was "
        r"promised), zero throughout \textsc{auth} (absence is provable), and "
        r"at its maximum at the two crash points where no effect can exist but "
        r"the endpoint cannot say so. "
        r"Undetected duplicates and lost effects are $0$ in every cell "
        r"of this table.}"
    )
    lines.append(r"\label{tab:ambiguity-by-crashpoint}")
    lines.append(r"\small")
    lines.append(r"\renewcommand{\arraystretch}{1.08}")
    lines.append(r"\begin{tabular}{@{}lccc@{}}")
    lines.append(r"\toprule")
    lines.append(
        "crash point & "
        + " & ".join(RESPONSE_SHORT[c] for c in RESPONSE_ORDER)
        + r"\\"
    )
    lines.append(r"\midrule")
    for point in CRASH_POINT_ORDER:
        cells = []
        for response in RESPONSE_ORDER:
            successes, total = table.get((point, response), (0, 0))
            cells.append(fraction(successes, total))
        if all(c == "---" for c in cells):
            continue
        lines.append(
            f"{CRASH_POINT_LABEL[point]} & " + " & ".join(cells) + r"\\"
        )
    lines.append(r"\bottomrule")
    lines.append(r"\end{tabular}")
    lines.append(r"\end{table}")
    (out / "table-ambiguity-by-crashpoint.tex").write_text(
        "\n".join(lines) + "\n", encoding="utf-8"
    )


#: The provider's configured delay. One round trip is the floor no protocol can
#: go under, so the reported increment is median minus this.
PROVIDER_DELAY_MS = 2000.0

LATENCY_ORDER = [
    ("B0_NAIVE_RETRY", "B0 no protocol"),
    ("B1_LEASE_ONLY", r"B1 $+$ lease"),
    ("B2_CAS_ONLY", r"B2 $+$ fenced CAS"),
    ("B3_INTENT_NO_BARRIER", "B3 full protocol, no barrier"),
    ("AEP_FULL", r"\textbf{AEP-full}"),
    ("B4B_DURABLE_WORKFLOW_AT_MOST_ONCE", "B4b durable, 1 attempt"),
    ("B4_DURABLE_WORKFLOW", r"B4 durable, $\infty$ attempts"),
]


def tex_number(value: float) -> str:
    """A LaTeX thousands separator, applied to the number and nothing else.

    The first version called ``.replace(",", r"\\,")`` on the whole assembled
    row, which turned "B3 full protocol, no barrier" into "B3 full protocol\\,
    no barrier". Formatting belongs to the number.
    """
    return f"{value:,.1f}".replace(",", r"\,")


def provider_fault_surface() -> dict[str, float]:
    """The provider fault configuration every matrix run was collected under.

    Not a measurement. It is a setting, and §VI-A states it because a reader
    cannot otherwise tell how much of a baseline's duplicate rate the harness
    manufactured. Generated for the same reason as ``\\BootstrapResamples``:
    a constant that lives in the code can move without the sentence quoting it
    moving.

    Parsed rather than imported. ``experiments.run_matrix`` pulls the harness
    and its Redis client in at module scope, and the generator reads results,
    never protocol state.
    """
    source = (ROOT / "experiments" / "run_matrix.py").read_text(encoding="utf-8")
    for node in ast.parse(source).body:
        if not isinstance(node, ast.Assign):
            continue
        if not any(
            isinstance(target, ast.Name) and target.id == "FAULTS"
            for target in node.targets
        ):
            continue
        return {
            key: float(value)
            for key, value in ast.literal_eval(node.value).items()
            if isinstance(value, (int, float))
        }
    raise SystemExit(
        "paper_tables.py: experiments/run_matrix.py defines no FAULTS"
    )


def tex_percent(fraction: float) -> str:
    """A probability as a whole-number percentage where it is one."""
    return f"{round(fraction * 100, 6):g}"


def tex_sigfigs(value: float, digits: int = 2) -> str:
    """A magnitude, rounded to significant figures rather than to decimals.

    ``tex_number`` fixes one decimal place, which is right for a millisecond
    measurement and wrong for a ratio of two of them: printing ``70.1`` for a
    quotient whose denominator is a three-run median difference claims a
    precision the interval underneath it does not support. Significant figures
    round to the scale of the number instead.

    Formatted plainly rather than with ``%g``, which renders 100 as ``1e+02``
    and would put an exponent in the middle of an English sentence.
    """
    if value == 0:
        return "0"
    # Negative for values of 100 and up, and it has to stay negative for the
    # rounding: `round(1966.7, -2)` is 2000, while clamping to zero first gives
    # 1967 -- four significant figures wearing the label of two. Only the
    # *format* precision clamps.
    decimals = digits - 1 - math.floor(math.log10(abs(value)))
    return f"{round(value, decimals):,.{max(0, decimals)}f}".replace(",", r"\,")


def emit_latency_table(rows: list[dict[str, str]], out: Path) -> None:
    """RQ3. Every increment is computed from the CSV, never typed.

    The reference column is **B0**, not the provider's nominal delay. B0 is
    the no-protocol system, so B0's own median already contains the provider
    round trip *and* the harness's per-step cost; subtracting the nominal
    2\\,000\\,ms instead would charge every protocol row for a floor that is
    not the protocol's. B0 measures 10.2 ms above nominal, and that 10.2 ms
    belongs to the harness.
    """
    by_system = {r["system"]: r for r in rows}
    baseline_row = by_system.get("B0_NAIVE_RETRY")
    baseline = (
        float(baseline_row["step_latency_ms_median"])
        if baseline_row and int(baseline_row["overhead_runs_crash_free"] or 0)
        else None
    )

    lines: list[str] = []
    lines.append("% GENERATED by scripts/paper_tables.py -- do not edit.")
    lines.append("% Source: analysis/latency-and-throughput.csv")
    lines.append(
        "% 'median' is step_latency_ms_median over crash-free runs only"
    )
    lines.append("% (denominator = overhead_runs_crash_free, printed).")
    lines.append(
        f"% 'over B0' subtracts B0's median ({baseline if baseline else '?'}"
        " ms), which is"
    )
    lines.append(
        f"% the no-protocol system on the same host and the same provider"
    )
    lines.append(
        f"% (configured delay {PROVIDER_DELAY_MS:.0f} ms; B0 sits above it by"
    )
    lines.append(
        f"% {baseline - PROVIDER_DELAY_MS:.1f} ms, which is harness cost, not"
        " protocol cost)."
        if baseline
        else "% (B0 unavailable)"
    )
    lines.append(
        "% E5 gate: a run contributes a duration only if the host was declared"
    )
    lines.append(
        "% non-suspending BEFORE the run and no wall-versus-monotonic"
    )
    lines.append("% divergence was observed in it. Counts are unaffected.")
    lines.append(r"\begin{table}[t]")
    lines.append(r"\centering")
    lines.append(
        r"\caption{Median step latency, crash-free runs that pass the timing gate, "
        r"from the three-run cells the runs column reports. Increments are "
        r"over B0, the no-protocol system on the same host and provider. "
        r"The whole write-ahead protocol minus the barrier is the B3 row; "
        r"the barrier is the difference between B3 and AEP-full. The "
        r"intervals in \cref{sec:eval-rq3} come from a later fifteen-run "
        r"collection, so they are not this table's arithmetic.}"
    )
    lines.append(r"\label{tab:latency}")
    lines.append(r"\small")
    lines.append(
        r"\begin{tabularx}{\columnwidth}"
        r"{@{}>{\raggedright\arraybackslash}Xrrr@{}}"
    )
    lines.append(r"\toprule")
    lines.append(
        r"system & runs & \shortstack{median step\\(ms)} & "
        r"\shortstack{over B0\\(ms)}\\"
    )
    lines.append(r"\midrule")
    for system, label in LATENCY_ORDER:
        row = by_system.get(system)
        if not row:
            continue
        crash_free = int(row["overhead_runs_crash_free"] or 0)
        if not crash_free:
            continue
        median = float(row["step_latency_ms_median"])
        if baseline is None:
            over = "---"
        elif system == "B0_NAIVE_RETRY":
            over = "---"
        else:
            over = tex_number(median - baseline)
        lines.append(
            f"{label} & {crash_free} & {tex_number(median)} & {over}" + r"\\"
        )
    lines.append(r"\bottomrule")
    lines.append(r"\end{tabularx}")
    lines.append(r"\end{table}")
    (out / "table-latency.tex").write_text(
        "\n".join(lines) + "\n", encoding="utf-8"
    )


def cluster_bootstrap_median_difference(
    treatment: dict[str, list[float]],
    control: dict[str, list[float]],
    *,
    resamples: int = 10_000,
    seed: int = 20260806,
) -> tuple[float, float, float]:
    """95% interval for (median treatment - median control), clustered by run.

    The unit of independence is the *run*, not the execution: thirty step
    latencies from three runs are not thirty independent draws, because a run
    shares one provider process, one lease namespace and one worker-respawn
    history. So the resample is over runs, and every execution of a resampled
    run comes with it.

    With three runs per arm this interval is coarse by construction -- there
    are only ten distinct multisets of three runs -- and that coarseness is
    the honest content of the number. It is reported rather than smoothed,
    because the alternative on offer is a point estimate with no interval at
    all, which is what this replaces.
    """
    rng = random.Random(seed)
    treatment_runs = sorted(treatment)
    control_runs = sorted(control)
    if not treatment_runs or not control_runs:
        return (0.0, 0.0, 0.0)

    def draw(runs: list[str], data: dict[str, list[float]]) -> list[float]:
        picked: list[float] = []
        for _ in runs:
            picked.extend(data[rng.choice(runs)])
        return picked

    point = statistics.median(
        [v for run in treatment_runs for v in treatment[run]]
    ) - statistics.median([v for run in control_runs for v in control[run]])

    differences: list[float] = []
    for _ in range(resamples):
        differences.append(
            statistics.median(draw(treatment_runs, treatment))
            - statistics.median(draw(control_runs, control))
        )
    differences.sort()
    low = differences[int(0.025 * len(differences))]
    high = differences[min(len(differences) - 1, int(0.975 * len(differences)))]
    return (point, low, high)


def crash_free_latencies(path: Path, system: str) -> dict[str, list[float]]:
    """Per-run step latencies for one system's crash-free executions."""
    grouped: dict[str, list[float]] = defaultdict(list)
    if not path.is_file():
        return {}
    for row in read_rows(path):
        if row.get("regime") != CRASH_FREE_REGIME:
            continue
        if row.get("system") != system:
            continue
        value = row.get("step_latency_ms")
        if value:
            grouped[row["run_id"]].append(float(value))
    return dict(grouped)


def tex_p_value(value: float) -> str:
    """A p-value as LaTeX maths, in the form a reviewer can check.

    Below 1e-4 the exact mantissa is noise from the bootstrap-free exact
    computation's floating point, but the exponent is not, so the number is
    rendered in scientific form rather than rounded to ``0.0000``. At the
    other end, ``p = 1.0`` is a real and important value here -- it is what an
    ablation that changes nothing looks like -- and must not print as
    ``1.0\\times10^{0}``.
    """
    if value >= 0.01:
        return f"{value:.2f}"
    mantissa, exponent = f"{value:.1e}".split("e")
    return f"{mantissa}\\times10^{{{int(exponent)}}}"


def mann_whitney_two_tailed(first: list[float], second: list[float]) -> float:
    """Two-tailed Mann-Whitney U, normal approximation with tie correction.

    Deterministic on purpose. The obvious alternative, a permutation test, needs
    a seed, and a seeded resampling test in a file whose whole contract is that
    it regenerates byte-identically is one more thing that can silently stop
    doing so. The samples here are n=120 and n=30, well inside the range where
    the normal approximation is the standard choice.

    Used for a location shift in `docker kill` latency between the runs that
    applied an effect and those that did not, which is not a proportion and so
    has no Fisher form.
    """
    n_first, n_second = len(first), len(second)
    if not n_first or not n_second:
        return 1.0
    combined = sorted((value, group) for group, sample in
                      ((0, first), (1, second)) for value in sample)
    # Midranks, so ties do not bias the statistic toward whichever group the
    # sort happened to place first.
    ranks: list[float] = [0.0] * len(combined)
    index = 0
    tie_correction = 0.0
    while index < len(combined):
        stop = index
        while stop + 1 < len(combined) and combined[stop + 1][0] == combined[index][0]:
            stop += 1
        midrank = (index + stop) / 2.0 + 1.0
        for position in range(index, stop + 1):
            ranks[position] = midrank
        run = stop - index + 1
        if run > 1:
            tie_correction += run**3 - run
        index = stop + 1

    rank_sum_first = sum(
        rank for rank, (_, group) in zip(ranks, combined) if group == 0
    )
    u_first = rank_sum_first - n_first * (n_first + 1) / 2.0
    total = n_first * n_second
    mean = total / 2.0
    span = n_first + n_second
    variance = total * (span + 1) / 12.0
    if tie_correction:
        variance -= total * tie_correction / (12.0 * span * (span - 1))
    if variance <= 0:
        return 1.0
    # Continuity correction, then the two-tailed normal tail.
    z = (abs(u_first - mean) - 0.5) / math.sqrt(variance)
    if z <= 0:
        return 1.0
    return math.erfc(z / math.sqrt(2.0))


def writeloss_cell_macros(root: Path) -> list[tuple[str, ...]]:
    """WS-4's 60-run protocol cell: the session that ran both arms under the fault.

    Distinct from :func:`flakey_macros`, which is the *device* probe (two Redis
    keys, no protocol). This is the cell in which AEP-full and B3 ran the whole
    workload with the append-only file on the flakey device, and it is the one
    the manuscript's section VI-C reports.

    The acknowledgement counts are not in any CSV, so they come from
    ``analyse_write_loss.observe_behaviour`` -- the same function that produced
    the committed verdict -- rather than being re-derived here. A manifest that
    disagrees with the analysis is a second, quieter set of numbers
    (``freeze_results.py`` learned this the expensive way).
    """
    ablation = root / "analysis" / "redis-kill-ablation.csv"
    if not ablation.is_file():
        return []
    rows = {row["system"]: row for row in read_rows(ablation)}
    aep = rows.get("AEP_FULL")
    ablated = rows.get("B3_INTENT_NO_BARRIER")
    if not aep or not ablated:
        return []

    runs = int(aep["runs"])
    executions = int(aep["executions"])
    out = [
        ("WriteLossRunsPerArm", str(runs),
         f"{root.name}/analysis/redis-kill-ablation.csv | runs, AEP_FULL row",
         "runs per arm in the write-loss protocol session"),
        ("WriteLossExecPerArm", str(executions),
         f"{root.name}/analysis/redis-kill-ablation.csv | executions, AEP_FULL row"),
        ("WriteLossExecPerRun", str(executions // runs) if runs else "0",
         f"{root.name}/analysis/redis-kill-ablation.csv | executions / runs"),
        ("WriteLossAepApplied", aep["executions_with_an_applied_effect"],
         f"{root.name}/analysis/redis-kill-ablation.csv | "
         "executions_with_an_applied_effect, AEP_FULL row"),
        ("WriteLossBthreeApplied", ablated["executions_with_an_applied_effect"],
         f"{root.name}/analysis/redis-kill-ablation.csv | "
         "executions_with_an_applied_effect, B3_INTENT_NO_BARRIER row"),
    ]

    # The discriminator the verdict turns on, from the analyser rather than
    # re-counted here.
    try:
        sys.path.insert(0, str(ROOT / "scripts"))
        from analyse_write_loss import observe_behaviour  # noqa: E402

        _behaviour, detail = observe_behaviour(root)
    except Exception:  # pragma: no cover - absent tree or import failure
        return out
    out.append((
        "WriteLossAcksAfterFault",
        str(detail.get("durability_acks_after_the_fault", 0)),
        f"{root.name} | analyse_write_loss.observe_behaviour, "
        "durability_acks_after_the_fault",
        "WAITAOF successes returned after the device stopped accepting writes",
    ))
    out.append((
        "WriteLossAckFailures",
        str(detail.get("post_fault_failures", 0)),
        f"{root.name} | analyse_write_loss.observe_behaviour, post_fault_failures",
    ))
    return out


def flakey_macros(payloads: list[dict[str, Any]]) -> list[tuple[str, ...]]:
    """The G2 write-loss probe's numbers, pooled over its replications.

    Pooling here is legitimate and elsewhere is not, because every
    replication is the same probe against the same fault on the same host;
    there is no regime mixing of the kind Session 3B banned. The replication
    count is emitted so a reader can see what is being pooled.
    """
    counted = ack_survived = unack_lost = 0
    windows: list[float] = []
    barriers: list[float] = []
    # Per-replication figures, so the paper can state that separation was
    # perfect in EVERY replication rather than only in the pool. Collected as a
    # set: if the three replications ever stop agreeing, the set has more than
    # one member, the macros are not emitted, and the sentence quoting them
    # fails to compile. Refusing beats averaging -- the claim is "in every one",
    # and a mean cannot support it.
    per_rep: set[tuple[int, int, int]] = set()
    for payload in payloads:
        summary = payload.get("summary") or {}
        counted += int(summary.get("counted", 0))
        ack_survived += int(summary.get("acknowledged_survived", 0))
        unack_lost += int(summary.get("unacknowledged_lost", 0))
        per_rep.add(
            (
                int(summary.get("counted", 0)),
                int(summary.get("acknowledged_survived", 0)),
                int(summary.get("unacknowledged_lost", 0)),
            )
        )
        for trial in payload.get("trials", []):
            if trial.get("error") or not trial.get("acknowledged_survived"):
                continue
            windows.append(float(trial["write_to_drop_ms"]))
            barriers.append(float(trial["barrier_ms"]))
    if not counted:
        return []

    source = (
        "experiments/results/g2-flakey-write-loss*.json | "
        f"{len(payloads)} replication(s) of "
        "experiments/flakey_write_loss.py"
    )
    emitted: list[tuple[str, ...]] = [
        (
            "FlakeyReplications",
            str(len(payloads)),
            source,
            "independent runs of the probe, each building the device stack "
            "from scratch. The filesystem and the server are rebuilt more "
            "often than that: flakey_write_loss.py:352-357 does mkfs.ext4 and "
            "starts a fresh redis-server PER TRIAL, so no trial can read a key "
            "a previous trial's AOF still holds",
        ),
        (
            "FlakeyN",
            str(counted),
            source,
            "countable trials: the acknowledged write survived, so the "
            "trial says something about the unacknowledged one",
        ),
        (
            "FlakeyAckSurvived",
            f"{ack_survived}/{counted}",
            source,
            "WAITAOF-acknowledged writes still present after the device "
            "stopped accepting writes",
        ),
        (
            "FlakeyUnackLost",
            f"{unack_lost}/{counted}",
            source,
            "un-acknowledged writes destroyed by the same event",
        ),
        (
            "FlakeyWindowMin",
            f"{min(windows):.1f}",
            source,
            "narrowest write-to-write-loss exposure window, ms",
        ),
        (
            "FlakeyWindowMax",
            f"{max(windows):.1f}",
            source,
            "widest write-to-write-loss exposure window, ms; the "
            "appendfsync everysec period it sits inside is 1000 ms",
        ),
    ]
    # \FlakeyBarrierP and \FlakeyVsProcessKillP are deliberately NOT emitted.
    #
    # Both were Fisher exact two-tailed, and Fisher assumes two independent
    # samples. These are not two samples: one_trial() writes an acknowledged
    # and an un-acknowledged record in the SAME trial and exposes both to the
    # SAME write-loss event. Its own docstring says "One matched pair of
    # writes, one write-loss event, one read-back", and the provenance string
    # this code used to emit said "over the same N trials". The construction
    # contradicted its own documentation, and the pairing defect holds at every
    # choice of unit.
    #
    # The unit is separately contested, and no choice of it rescues a p:
    #   - trial level (what was emitted): 2.2e-53, assuming 180 independent
    #     observations that share a device stack and come in matched pairs;
    #   - replication level: 3 against 3, where the two-sided minimum is
    #     2/C(6,3) = 0.1. That is the DESIGN'S FLOOR, not a statement about the
    #     data: perfect separation is the strongest outcome available and it
    #     still does not reach 0.05.
    #
    # What the probe actually shows is stronger than any of those and needs no
    # p at all, so section 6 states it descriptively. See
    # reports/phase-report-8-unit-of-analysis-sweep-2026-08-31.md.
    #
    # Emitted instead: the per-replication figures, which are what "perfect
    # separation in every replication" rests on. Guarded -- if the replications
    # ever disagree these do not exist and the sentence quoting them fails.
    if len(per_rep) == 1:
        rep_counted, rep_ack, rep_unack = per_rep.pop()
        emitted.append(
            (
                "FlakeyPerRepAckSurvived",
                f"{rep_ack}/{rep_counted}",
                source,
                "acknowledged writes surviving, per replication; emitted only "
                "because all replications agree, so the paper may say 'in "
                "every one' rather than quoting a pooled figure",
            )
        )
        emitted.append(
            (
                "FlakeyPerRepUnackLost",
                f"{rep_unack}/{rep_counted}",
                source,
                "un-acknowledged writes destroyed, per replication; same "
                "guard",
            )
        )
    return emitted


def emit_ablation_table(
    per_cell: list[dict[str, str]],
    comparisons: list[dict[str, str]],
    out: Path,
) -> None:
    """AEP-full against its own barrier-ablation, on the detection metrics.

    This table exists to make a *null* result quotable. A sentence saying the
    ablation ``performed similarly'' is unfalsifiable; a table with both
    numerators, both denominators and the exact p-value is not. It is also the
    table that licenses the B3-mode row of \\cref{tab:deployment}, so it has
    to be visibly complete rather than a selected pair of columns.
    """
    crashed = [r for r in per_cell if r["regime"] == CRASHED_REGIME]
    metrics = (
        ("undetected_duplicate_rate", "undetected duplicate"),
        ("lost_effect_rate", "lost effect"),
        ("known_ambiguity_rate", "declared ambiguity"),
    )

    fragment = [
        "% GENERATED by scripts/paper_tables.py -- do not edit.",
        "% Source: analysis/per-cell-metrics.csv (rates, "
        f"regime={CRASHED_REGIME})",
        "%         analysis/comparisons-vs-aep-full.csv (regime-labelled p-values).",
        r"\begin{table}[t]",
        r"\centering",
        r"\caption{The barrier ablation on the detection metrics. B3 is "
        r"AEP-full with the \texttt{WAITAOF} barrier removed and nothing else "
        r"removed. Crashed regime; rates are over executions, pooled across "
        r"crash points within one capability class. The p-values are "
        r"execution-level Fisher tests over all capability classes; they do "
        r"not account for run clustering and are not used as equivalence "
        r"evidence.}",
        r"\label{tab:ablation}",
        r"\small",
        r"\begin{tabular}{@{}llccc@{}}",
        r"\toprule",
        r"metric & capability & AEP-full & B3 & $p$\\",
        r"\midrule",
    ]
    for metric, label in metrics:
        comparison = next(
            (
                r
                for r in comparisons
                if r["regime"] == CRASHED_REGIME
                and r["system"] == "B3_INTENT_NO_BARRIER"
                and r["metric"] == metric
            ),
            None,
        )
        p_cell = (
            f"\\multirow{{3}}{{*}}{{${tex_p_value(float(comparison['fisher_p_value']))}$}}"
            if comparison
            else ""
        )
        for index, response in enumerate(RESPONSE_ORDER):
            aep = [
                r
                for r in crashed
                if r["system"] == "AEP_FULL" and r["response_class"] == response
            ]
            b3 = [
                r
                for r in crashed
                if r["system"] == "B3_INTENT_NO_BARRIER"
                and r["response_class"] == response
            ]
            aep_s, aep_t = totals(aep, metric)
            b3_s, b3_t = totals(b3, metric)
            if not aep_t and not b3_t:
                continue
            first = f"\\multirow{{3}}{{*}}{{{label}}}" if index == 0 else ""
            fragment.append(
                f"{first} & {RESPONSE_SHORT[response]} & "
                f"{rate(aep_s, aep_t)} & {rate(b3_s, b3_t)} & "
                f"{p_cell if index == 0 else ''}\\\\"
            )
        fragment.append(r"\midrule" if metric != metrics[-1][0] else "")
    fragment = [line for line in fragment if line != ""]
    fragment += [
        r"\bottomrule",
        r"\end{tabular}",
        r"\end{table}",
    ]
    (out / "table-ablation.tex").write_text(
        "\n".join(fragment) + "\n", encoding="utf-8"
    )


def emit_deployment_choice(
    latency: list[dict[str, str]], always: list[dict[str, str]], out: Path
) -> None:
    """The three configurations an operator actually chooses between.

    The manuscript previously reported the barrier's cost as one number and
    then, separately, that ``appendfsync always`` changes it by a factor of
    31. Read in sequence those invite the conclusion that AEP costs two
    seconds. They are better read as one decision with three settled points,
    and the third point -- running with no barrier at all, which is exactly
    what B3 is -- has to be on the table for the other two to mean anything.
    """
    def crash_free_medians(rows: list[dict[str, str]]) -> dict[str, float]:
        return {
            row["system"]: float(row["step_latency_ms_median"])
            for row in rows
            if int(row["overhead_runs_crash_free"] or 0)
        }

    everysec = crash_free_medians(latency)
    always_medians = crash_free_medians(always)
    b0 = everysec.get("B0_NAIVE_RETRY")
    b3 = everysec.get("B3_INTENT_NO_BARRIER")
    aep = everysec.get("AEP_FULL")
    aep_always = always_medians.get("AEP_FULL")
    b3_always = always_medians.get("B3_INTENT_NO_BARRIER")
    if not (b0 and b3 and aep and aep_always and b3_always):
        return

    def tex(value: float) -> str:
        return f"{value:,.1f}".replace(",", r"\,")

    # The barrier's cost is the ablation difference *within one fsync policy*.
    # Subtracting the everysec B3 median from the always AEP median would
    # assume the ablated protocol's own writes cost the same under both
    # policies. They nearly do -- b3_always - b3 is small -- but "nearly"
    # is a measurement, so the table takes each row's own B3.
    rows = [
        (
            r"AEP-full, \texttt{everysec}",
            aep,
            aep - b3,
            "yes",
            "detection + prevention",
        ),
        (
            # "not measured", not "yes". Both appendfsync=always collections
            # are regime p0 with crashed=0 on every execution -- 60 over 6
            # runs in fsync-always and 450 over 45 in fsync-always-2026-09-14
            # -- so nothing under this policy was ever crashed or had Redis
            # killed. The barrier's COST under always is measured and is in
            # this row; its prevention is not, and the column says so rather
            # than carrying the everysec row's answer across.
            r"AEP-full, \texttt{always}",
            aep_always,
            aep_always - b3_always,
            "not measured",
            "detection; prevention untested",
        ),
        (
            r"B3-mode, \texttt{everysec}",
            b3,
            0.0,
            "no",
            "detection only, while the record stays readable",
        ),
    ]
    # Phase 108. The configuration that kept detection under the record-loss
    # fault without a barrier. ICML-only: the IEEE tree does not report that
    # cell, and \\AlwaysLossN is defined only where numbers-n1.tex is input.
    b3_always_row = (
        r"B3-mode, \texttt{always}", b3_always, 0.0, "not measured",
        "detection, also in the record-loss cell; prevention untested",
    )

    fragment = [
        "% GENERATED by scripts/paper_tables.py -- do not edit.",
        "% Sources: analysis/latency-and-throughput.csv (everysec rows),",
        "%          fsync-always/analysis/latency-and-throughput.csv (always).",
        "% step_latency_ms_median over crash-free, E5-gated runs only.",
        "% Barrier column = row median - the B3 median collected under the",
        f"% SAME fsync policy (everysec {tex(b3)} ms, always {tex(b3_always)} "
        "ms),",
        "% i.e. the same protocol with the barrier ablated and nothing else",
        "% changed. Never across policies: that would assume the ablated",
        "% protocol's own writes cost the same under both, which is exactly",
        "% what the two B3 numbers are here to establish rather than assume.",
        r"\begin{table*}[t]",
        r"\centering",
        r"\caption{What the barrier costs, which is not a fixed price. All "
        r"rows run the same pre-dispatch intent ledger and make the "
        r"same detection claim while the record stays readable; they differ "
        r"in what they pay to "
        r"also withhold dispatch when durability cannot be confirmed. The "
        r"\emph{prevents} column reports what was measured under each "
        r"policy, and every \texttt{always} run behind this table is "
        r"crash-free, so prevention is not measured there. The "
        r"barrier column is each row's own median minus a B3 median "
        r"collected under the same \texttt{appendfsync} policy. Crash-free "
        r"runs that pass the timing gate, 2\,000\,ms provider floor.}",
        r"\label{tab:deployment}",
        r"\small",
        r"\renewcommand{\arraystretch}{1.08}",
        r"\begin{tabularx}{\textwidth}{@{}>{\raggedright\arraybackslash}Xrrrc>{\raggedright\arraybackslash}p{0.20\textwidth}@{}}",
        r"\toprule",
        r"configuration & \shortstack{median\\(ms)} & \shortstack{over\\floor} & \shortstack{barrier\\(ms)} & prevents & claim\\",
        r"\midrule",
    ]
    for label, median, barrier, prevents, claim in rows:
        fragment.append(
            f"{label} & {tex(median)} & {tex(median - 2000.0)} & "
            f"{tex(barrier)} & {prevents} & {claim}\\\\"
        )
    label, median, barrier, prevents, claim = b3_always_row
    fragment += [
        r"\ifdefined\AlwaysLossN",
        f"{label} & {tex(median)} & {tex(median - 2000.0)} & "
        f"{tex(barrier)} & {prevents} & {claim}\\\\",
        r"\fi",
    ]
    fragment += [
        r"\midrule",
        r"\multicolumn{6}{@{}p{0.96\textwidth}@{}}{\footnotesize "
        # By NAME, not by \cref. A \cref cannot cross documents, and this
        # table has to be placeable in either the paper or the supplementary;
        # four \crefs into the main text are what blocked WS-9's migration in
        # phase 30. The supplementary's header states the convention and
        # check_cross_document_references enforces it.
        r"The detection claim of the paper's outcome table shows no "
        r"observed difference in any cell, bounded by pooling the capability "
        r"classes rather than per class, as its detection subsection sets out: "
        r"it is produced by the pre-dispatch record plus no re-entry, "
        r"which all rows have, and the ablation table shows it. "
        r"While the record stays readable, what the barrier buys is the last "
        # WS-9 move 3 moved tab:killablation -- the uncontrolled cell's
        # per-session table -- into paper/supplementary.tex, which is a
        # separate document whose labels this \cref cannot reach. Point at the
        # subsection that still carries the claim in the main paper rather than
        # at the table that no longer does.
        r"column's second word, and the prevention subsection is what it is "
        # The caption used to print `tex(b3 - b0)` -- 28.0 ms, computed
        # inline from the three-run medians. It was not a macro, so rule 3
        # never saw it: phase 26 retired that figure from every .tex and
        # from the macro set, every gate stayed green, and the number
        # survived in the built PDF contradicting section VI-RQ3 on the
        # facing page. It now emits macros, both readings, per amendment 2
        # -- choosing one silently is the move the paper argues against.
        r"worth. `Over floor' is the same median less the provider's "
        r"2\,000\,ms delay, and so includes whatever the "
        r"protocol costs with the barrier already removed -- a quantity "
        r"this evaluation cannot separate from zero: "
        r"\ProtocolMinusBarrierFifteen{}\,ms "
        r"[\ProtocolMinusBarrierFifteenLow{}, "
        r"\ProtocolMinusBarrierFifteenHigh{}] pooled, and "
        r"\ProtocolMinusBarrierLowerMode{}\,ms "
        r"[\ProtocolMinusBarrierLowerModeLow{}, "
        r"\ProtocolMinusBarrierLowerModeHigh{}] over each arm's lower "
        r"mode, both spanning zero.}\\",
        r"\bottomrule",
        r"\end{tabularx}",
        r"\end{table*}",
    ]
    (out / "table-deployment-choice.tex").write_text(
        "\n".join(fragment) + "\n", encoding="utf-8"
    )


#: Macros computed from THREE runs per arm and superseded in phase 26 by the
#: fifteen- and forty-five-run cells. They are not emitted.
#:
#: Every one of them was a point estimate or an interval on a sample that
#: WS-5 re-collected at five times the size, and in two cases the larger
#: sample moved the answer: the protocol-minus-barrier residual went from a
#: quoted 28.0 ms to an interval containing zero, and the `always` barrier
#: cost went from +15.0 ms to -9.2 ms. A superseded estimate belongs in
#: reports/, which is where these now live -- phase 17, 18 and 25's reports
#: keep them with their provenance.
#:
#: Emitting them unused would fail check_paper_numbers' orphan check, and
#: PENDING_MACROS is the wrong home: that list is for macros whose prose is
#: not written YET, and it asserts they are not in use. These will never be
#: in use.
#: NOT here: \BarrierCostEach. paper/supplementary.tex:202 still quotes it,
#: and suppressing it broke that build. It is a three-run derived figure
#: (half the three-run barrier cost) surviving in the supplementary while
#: section VI quotes fifteen-run figures -- recorded in phase 26's report
#: as a follow-up, because supplementary.tex was out of that pass's scope.
SUPERSEDED_MACROS: frozenset[str] = frozenset({
    "ProtocolMinusBarrier",
    "ProtocolMinusBarrierPct",
    "ProtocolMinusBarrierLow",
    "ProtocolMinusBarrierHigh",
    "ProtocolMinusBarrierFactor",
    "BarrierToProtocolRatio",
    "BarrierCost",
    "BarrierCostLow",
    "BarrierCostHigh",
    "BarrierCostAlways",
    "BarrierCostAlwaysLow",
    "BarrierCostAlwaysHigh",
    "BthreeAlwaysMedian",
    "AepAlwaysMedian",
    "AepAlwaysPninetyfive",
    # Phase 53's three per-cell duplicate rates. The second audit showed that
    # the duplicates in that cell are the provider's timeout background and
    # not the post-crash re-execution: the same systems duplicate at
    # \CrashFreeDupLow--\CrashFreeDupHigh with no worker killed at all. §VI-F
    # therefore states the cell's range against that background and draws no
    # per-cell duplicate conclusion, so these three have no sentence left.
    # \AbdDupRange stays: it is the range the comparison is made with.
    # They keep their provenance in reports/phase-report-53-abd-immediate.
    "AbdBzeroDupNoReadback",
    "AbdBfourDupNoReadback",
    "AbdBfourDupAuth",
})

def emit_numbers(
    per_cell: list[dict[str, str]],
    latency: list[dict[str, str]],
    kill: list[dict[str, str]],
    comparisons: list[dict[str, str]],
    flakey: list[dict[str, Any]],
    always: list[dict[str, str]],
    coverage: dict[str, Any],
    execution_paths: dict[str, Path],
    out: Path,
    # Optional, and defaulted, because this module's existing callers predate
    # WS-6. An absent session means the B5 macros are not emitted at all --
    # never emitted as zeros, which a reader could not tell from a measurement.
    b5_runs: list[dict[str, Any]] | None = None,
    # Same defaulted shape, same reason: an absent session emits no
    # write-loss macros rather than emitting zeros.
    writeloss_cell: Path | None = None,
    # WS-5's four analysis roots, keyed "everysec" / "p30" / "keying" /
    # "always45". Absent keys emit nothing.
    ws5: dict[str, Path] | None = None,
    # Phase 53's analysis dir. A DIFFERENT SESSION from every other argument
    # here: it is read only into the \Abd* macros and no pooled rate touches
    # it. Absent emits nothing rather than zeros.
    abd: Path | None = None,
) -> None:
    """Headline scalars as macros, each with its provenance in a comment."""
    lines: list[str] = []
    lines.append("% GENERATED by scripts/paper_tables.py -- do not edit.")
    lines.append(
        "% Sources: analysis/per-cell-metrics.csv, "
        "analysis/latency-and-throughput.csv,"
    )
    lines.append(
        "%          analysis/redis-kill-ablation.csv, "
        "analysis/comparisons-vs-aep-full.csv,"
    )
    lines.append("%          experiments/results/g2-flakey-write-loss*.json")
    lines.append(
        "% Each macro carries the file, filter and arithmetic behind it."
    )
    lines.append("")

    def macro(name: str, value: str, *provenance: str) -> None:
        if name in SUPERSEDED_MACROS:
            return
        for line in provenance:
            lines.append(f"% {line}")
        lines.append(f"\\newcommand{{\\{name}}}{{{value}}}")
        lines.append("")

    # Every POOLED rate below comes from this list, so the phase-53 exclusion
    # is applied once, here, rather than remembered at each call site.
    crashed = pooled_rows(r for r in per_cell if r["regime"] == CRASHED_REGIME)
    denominators: dict[str, int] = {}

    # --- RQ1: AEP's three columns, per capability -----------------------
    for response in RESPONSE_ORDER:
        subset = [
            r
            for r in crashed
            if r["system"] == "AEP_FULL" and r["response_class"] == response
        ]
        suffix = {
            "AUTHORITATIVE_READBACK": "Auth",
            "POSITIVE_ONLY_READBACK": "PosOnly",
            "NO_READBACK": "NoReadback",
        }[response]
        for metric, tag in (
            ("known_ambiguity_rate", "Amb"),
            ("undetected_duplicate_rate", "Dup"),
            ("lost_effect_rate", "Lost"),
        ):
            successes, total = totals(subset, metric)
            macro(
                f"Aep{tag}{suffix}",
                rate(successes, total),
                f"per-cell-metrics.csv | system=AEP_FULL "
                f"regime={CRASHED_REGIME} response_class={response}",
                f"metric={metric} | sum(successes)/sum(total) "
                f"= {successes}/{total}",
            )
            denominators[suffix] = total
    # One denominator per capability class, not one per metric: the three
    # metrics are counted over the same executions, so three macros holding
    # the same number is three chances for a stale one to survive an edit.
    for suffix, total in denominators.items():
        macro(
            f"AepExec{suffix}",
            str(total),
            f"per-cell-metrics.csv | executions behind every AEP-full rate "
            f"on this capability class (regime={CRASHED_REGIME})",
        )

    # --- RQ1: the range the no-pre-dispatch-record baselines occupy -----
    # Typed as a literal once, it drifted the moment another cell landed.
    baseline_rates: list[float] = []
    for system in ("B0_NAIVE_RETRY", "B1_LEASE_ONLY", "B2_CAS_ONLY"):
        for response in RESPONSE_ORDER:
            subset = [
                r
                for r in crashed
                if r["system"] == system and r["response_class"] == response
            ]
            successes, total = totals(subset, "undetected_duplicate_rate")
            if total:
                baseline_rates.append(successes / total)
    if baseline_rates:
        macro(
            "BaselineDupLow",
            f"{min(baseline_rates):.2f}",
            "per-cell-metrics.csv | min undetected-duplicate rate over "
            "{B0,B1,B2} x {all collected response classes}",
            f"regime={CRASHED_REGIME} | {len(baseline_rates)} cells",
        )
        macro(
            "BaselineDupHigh",
            f"{max(baseline_rates):.2f}",
            "per-cell-metrics.csv | max undetected-duplicate rate over "
            "{B0,B1,B2} x {all collected response classes}",
            f"regime={CRASHED_REGIME} | {len(baseline_rates)} cells",
        )
        # The same two numbers as percentages. The equivalence argument in
        # section 6 compares them against \AblationZeroUpperRun, which is a
        # percentage, and the comparison was written with the rates converted
        # by hand -- "77--83%" typed beside the macros that hold 0.77 and 0.83.
        # Two representations of one measurement, only one of them generated,
        # is how the two drift apart.
        macro(
            "BaselineDupLowPct",
            f"{min(baseline_rates) * 100:.0f}",
            "\\BaselineDupLow as a percentage, for comparison against "
            "\\AblationZeroUpperRun",
        )
        macro(
            "BaselineDupHighPct",
            f"{max(baseline_rates) * 100:.0f}",
            "\\BaselineDupHigh as a percentage, for comparison against "
            "\\AblationZeroUpperRun",
        )
    # The significance of that gap. The manuscript asserted a bound --
    # "p < 10^{-100}" -- which is true but is a number nothing generated and
    # nobody can check without recomputing it. The weakest of the three
    # comparisons is the honest figure to quote: if the least significant one
    # is this small, all three are.
    # Recomputed HERE from the pooled counts rather than read from
    # comparisons-vs-aep-full.csv, because that file is written by analyze.py
    # over ALL SIX crash points and the rates beside it now pool five. A
    # p-value computed on a different denominator from the rate it sits next
    # to is the drift this whole file exists to prevent.
    aep_dup = totals(
        [r for r in crashed if r["system"] == "AEP_FULL"],
        "undetected_duplicate_rate",
    )
    baseline_dup_p = []
    for system in ("B0_NAIVE_RETRY", "B1_LEASE_ONLY", "B2_CAS_ONLY"):
        successes, total = totals(
            [r for r in crashed if r["system"] == system],
            "undetected_duplicate_rate",
        )
        if total and aep_dup[1]:
            baseline_dup_p.append(
                fisher_exact_two_tailed(
                    successes, total - successes,
                    aep_dup[0], aep_dup[1] - aep_dup[0],
                )
            )
    if baseline_dup_p:
        macro(
            "BaselineDupMaxP",
            tex_p_value(max(baseline_dup_p)),
            "per-cell-metrics.csv | metric=undetected_duplicate_rate, "
            f"regime={CRASHED_REGIME}, largest (weakest) two-tailed Fisher p "
            "over {B0,B1,B2} vs AEP_FULL, recomputed from the pooled counts",
            POOLED_EXCLUSION_NOTE,
            f"{len(baseline_dup_p)} comparisons; the other "
            f"{len(baseline_dup_p) - 1} are smaller. Execution-level, not "
            "cluster-aware -- section 6 says so and the supplementary carries "
            "the clustered intervals",
        )

    # --- RQ3: latency, E5-gated only ------------------------------------
    # Only the three systems the cost decomposition is built from get a
    # macro. Every system's median is in \cref{tab:latency}, which is
    # generated from the same file; a macro for a median no sentence quotes
    # is a number with no reader, and the manuscript gate now says so.
    for row in latency:
        crash_free = int(row["overhead_runs_crash_free"] or 0)
        if not crash_free:
            continue
        key = {
            "AEP_FULL": "Aep",  # the protocol with the barrier
            "B0_NAIVE_RETRY": "Bzero",  # no protocol at all
            # B3's three-run everysec median is NOT emitted. Its only reader
            # was the supplementary's cross-policy comparison, which now takes
            # \BthreeEverysecFifteenMedian so that both sides of that
            # comparison come from the fifteen-run cells. The figure itself is
            # still in \cref{tab:latency}, which is where a three-run number
            # belongs. check_macros_are_used fails on an orphan, so leaving it
            # emitted would be a gate failure rather than a harmless spare.
        }.get(row["system"])
        if not key:
            continue
        median = float(row["step_latency_ms_median"])
        macro(
            f"{key}StepMedian",
            tex_number(median),
            f"latency-and-throughput.csv | system={row['system']}",
            f"step_latency_ms_median over crash-free runs only "
            f"(overhead_runs_crash_free={crash_free})",
            "E5 gate: runs without a declared suspend-disabled host "
            "contribute NO timing",
        )

    # --- RQ3: the decomposition, which is the quotable part -------------
    # "the protocol costs 28 ms and the barrier costs the rest" is the
    # sentence a reader will carry away, so neither half is typed by hand.
    medians: dict[str, float] = {}
    for row in latency:
        if int(row["overhead_runs_crash_free"] or 0):
            medians[row["system"]] = float(row["step_latency_ms_median"])
    b0 = medians.get("B0_NAIVE_RETRY")
    b3 = medians.get("B3_INTENT_NO_BARRIER")
    aep = medians.get("AEP_FULL")
    if b0 and b3:
        macro(
            "ProtocolMinusBarrier",
            tex_number(b3 - b0),
            "latency-and-throughput.csv | B3 median - B0 median",
            f"= {b3:.1f} - {b0:.1f}; the whole write-ahead protocol except "
            "the barrier",
        )
        macro(
            "ProtocolMinusBarrierPct",
            f"{(b3 - b0) / b0 * 100:.1f}",
            f"= ({b3:.1f} - {b0:.1f}) / {b0:.1f} x 100",
        )
    if b3 and aep:
        macro(
            "BarrierCost",
            tex_number(aep - b3),
            "latency-and-throughput.csv | AEP-full median - B3 median, both "
            "under appendfsync=everysec",
            f"= {aep:.1f} - {b3:.1f}; the two WAITAOF round trips together",
        )
        macro(
            "BarrierCostEach",
            tex_number((aep - b3) / 2),
            "half of \\BarrierCost -- the protocol runs exactly two barriers "
            "per step",
        )
        # What a *third* barrier would cost, as a share of the step a reader
        # is timing. Section 6 costed the unresolved-crash-point fix at
        # "roughly a 50% latency increase", which is what one more barrier
        # does to the barrier bill (983.3 on top of 1966.7) and not what it
        # does to the step: against AEP-full's own median the increase is half
        # that. Both readings are arithmetic on the same two macros, which is
        # exactly why the sentence should quote a generated one.
        macro(
            "ThirdBarrierStepPct",
            f"{(aep - b3) / 2 / aep * 100:.1f}",
            "= \\BarrierCostEach / \\AepStepMedian x 100",
            f"= {(aep - b3) / 2:.1f} / {aep:.1f} x 100; the end-to-end cost of "
            "adding one more barrier to the step, not the increase in the "
            "barrier bill alone",
        )

    # --- D6: the factor the threats section was estimating in words ------
    # `08-threats.tex` said the barriers "dominate the protocol's latency by
    # two orders of magnitude". The two macros above put it at 70x, which is
    # nearer one and a half orders; the Monday audit recorded the gap as D6.
    # The sentence now quotes this macro, so the phrase and the measurement
    # cannot drift apart again.
    #
    # This is a ratio of two median differences, which is the construction
    # the `always` arm below refuses -- but the reason it refuses does not
    # apply here. There, the denominator's cluster bootstrap spans zero, and a
    # ratio through a denominator indistinguishable from zero is not a
    # measurement. Here it does not: the same bootstrap over (B3 - B0) under
    # everysec gives [27.1, 1524.6] ms, entirely positive, so the quotient is
    # defined across the interval. It is still a point estimate of a wide one,
    # which is why it is rounded to two significant figures and why the
    # sentence quoting it says "roughly".
    if b0 and b3 and aep:
        macro(
            "BarrierToProtocolRatio",
            tex_sigfigs((aep - b3) / (b3 - b0)),
            "latency-and-throughput.csv | \\BarrierCost / "
            "\\ProtocolMinusBarrier, both under appendfsync=everysec",
            f"= ({aep:.1f} - {b3:.1f}) / ({b3:.1f} - {b0:.1f}) "
            f"= {aep - b3:.1f} / {b3 - b0:.1f} = {(aep - b3) / (b3 - b0):.2f}, "
            "to two significant figures",
            "how much more the two fsync barriers cost than everything else "
            "the protocol does",
        )

    # The same subtraction under the other durability policy. Both arms are
    # collected under that policy; see emit_deployment_choice.
    if always:
        always_medians = {
            row["system"]: float(row["step_latency_ms_median"])
            for row in always
            if int(row["overhead_runs_crash_free"] or 0)
        }
        aep_always = always_medians.get("AEP_FULL")
        b3_always = always_medians.get("B3_INTENT_NO_BARRIER")
        if aep_always and b3_always and b3 and aep:
            macro(
                "BarrierCostAlways",
                tex_number(aep_always - b3_always),
                "fsync-always/analysis/latency-and-throughput.csv | "
                "AEP-full median - B3 median, both under appendfsync=always",
                f"= {aep_always:.1f} - {b3_always:.1f}",
            )
            # No ratio macro. The obvious one -- \BarrierCost divided by
            # \BarrierCostAlways -- was emitted and quoted until the cluster
            # bootstrap showed the denominator's interval spans zero. A ratio
            # whose denominator is not distinguishable from zero is not a
            # measurement, and generating it would only invite it back into
            # the prose.
            macro(
                "BthreeAlwaysMedian",
                tex_number(b3_always),
                "fsync-always/analysis/latency-and-throughput.csv | "
                "system=B3_INTENT_NO_BARRIER, appendfsync=always",
                f"against {b3:.1f} ms under everysec: the ablated protocol's "
                "own cost is nearly policy-independent, which is what makes "
                "the two barrier figures comparable",
            )
            macro(
                "AepAlwaysMedian",
                tex_number(aep_always),
                "fsync-always/analysis/latency-and-throughput.csv | "
                "system=AEP_FULL, appendfsync=always",
                "step_latency_ms_median; quoted in the threats section "
                "against the p95 below, to show the tail the three-run "
                "interval is drawn from",
            )

        # The tail and the throughput of the `always` arm. Threats-to-validity
        # quotes both to argue the interval is wide because the distribution
        # is skewed rather than because the estimate is unstable, and section 6
        # quotes the throughput pair. All four were typed by hand.
        # `.get` rather than indexing: these two columns arrived with the
        # throughput reporting and a caller holding an older row shape should
        # lose a macro, not crash the generator. The "every generated number
        # is used" gate catches the loss from the other side.
        always_rows = {row["system"]: row for row in always}
        aep_always_row = always_rows.get("AEP_FULL", {})
        aep_everysec_row = next(
            (row for row in latency if row["system"] == "AEP_FULL"), {}
        )
        if aep_always_row.get("step_latency_ms_p95"):
            macro(
                "AepAlwaysPninetyfive",
                tex_number(float(aep_always_row["step_latency_ms_p95"])),
                "fsync-always/analysis/latency-and-throughput.csv | "
                "system=AEP_FULL, appendfsync=always",
                "step_latency_ms_p95",
            )
        if aep_always_row.get("executions_per_second"):
            macro(
                "AepThroughputAlways",
                f"{float(aep_always_row['executions_per_second']):.2f}",
                "fsync-always/analysis/latency-and-throughput.csv | "
                "system=AEP_FULL, appendfsync=always",
                "executions_per_second",
            )
        if aep_everysec_row.get("executions_per_second"):
            macro(
                "AepThroughputEverysec",
                f"{float(aep_everysec_row['executions_per_second']):.2f}",
                "latency-and-throughput.csv | system=AEP_FULL, "
                "appendfsync=everysec",
                "executions_per_second; the everysec matrix collected more "
                "runs per cell, so wall time per execution is not comparable "
                "as a benchmark -- it is quoted only against the always arm",
            )

    # --- G3: the durable-execution engine's two corners ------------------
    # B4 and B4b are one design in two configurations, and the argument is
    # that they land on *different* corners of the trilemma rather than on a
    # better one. That only reads as a finding if both corners are quoted, so
    # both are emitted for every capability class.
    #
    # This loop listed two classes until Phase P. AUTHORITATIVE_READBACK was
    # left out while those cells were still partial, and the omission outlived
    # the reason for it: Phase 5A completed both cells to 180 executions, and
    # the prose that wanted to quote them had no macro to quote, so it quoted
    # a hand-written 0.9500 that the completed cell then contradicted
    # (reports/phase-report-5a-2026-08-10.md sections E.5 and G.1). A
    # capability class missing from this tuple is a number the manuscript will
    # end up typing by hand.
    for system, key, metric in (
        ("B4_DURABLE_WORKFLOW", "Bfour", "undetected_duplicate_rate"),
        ("B4B_DURABLE_WORKFLOW_AT_MOST_ONCE", "Bfourb", "lost_effect_rate"),
    ):
        for response, suffix in (
            ("AUTHORITATIVE_READBACK", "Auth"),
            ("POSITIVE_ONLY_READBACK", "PosOnly"),
            ("NO_READBACK", "NoReadback"),
        ):
            subset = [
                r
                for r in crashed
                if r["system"] == system and r["response_class"] == response
            ]
            successes, total = totals(subset, metric)
            if not total:
                continue
            tag = "Dup" if metric == "undetected_duplicate_rate" else "Lost"
            macro(
                f"{key}{tag}{suffix}",
                rate(successes, total),
                f"per-cell-metrics.csv | system={system} "
                f"regime={CRASHED_REGIME} response_class={response}",
                f"metric={metric} | sum(successes)/sum(total) "
                f"= {successes}/{total}",
            )
            macro(
                f"{key}Exec{suffix}",
                str(total),
                f"per-cell-metrics.csv | executions behind \\{key}{tag}{suffix}",
            )

    # The third corner is the one neither configuration reaches, and the
    # manuscript needs to say so without typing a zero. A ceiling over every
    # B4/B4b cell says it in the one form that stays true if a cell ever moves:
    # the claim is "never above this", not "exactly zero everywhere", so a
    # future nonzero cell changes the number instead of silently falsifying a
    # sentence.
    family_amb: list[float] = []
    for row in crashed:
        if row["system"] not in (
            "B4_DURABLE_WORKFLOW",
            "B4B_DURABLE_WORKFLOW_AT_MOST_ONCE",
        ):
            continue
        if row["metric"] != "known_ambiguity_rate":
            continue
        total = int(row["total"])
        if total:
            family_amb.append(int(row["successes"]) / total)
    if family_amb:
        macro(
            "BfourFamilyAmbMax",
            f"{max(family_amb):.4f}",
            "per-cell-metrics.csv | max known_ambiguity_rate over "
            "{B4,B4b} x {all capability classes} x {all crash points}",
            f"regime={CRASHED_REGIME} | {len(family_amb)} cells",
            "the durable-execution engine never declares ambiguity; that is "
            "the corner of the trilemma it cannot reach",
        )
        macro(
            "BfourFamilyAmbCells",
            str(len(family_amb)),
            "per-cell-metrics.csv | cells behind \\BfourFamilyAmbMax",
        )

    # --- G1: the ablation's NULL result, on detection --------------------
    # The barrier is an ablation of AEP-full and it changes nothing that RQ1
    # measures. That is a finding, so it is generated rather than asserted:
    # every macro below is a number a reader can check, including the
    # p-values that say the two systems are indistinguishable.
    for response in RESPONSE_ORDER:
        subset = [
            r
            for r in crashed
            if r["system"] == "B3_INTENT_NO_BARRIER"
            and r["response_class"] == response
        ]
        suffix = {
            "AUTHORITATIVE_READBACK": "Auth",
            "POSITIVE_ONLY_READBACK": "PosOnly",
            "NO_READBACK": "NoReadback",
        }[response]
        # Only ambiguity varies by capability class and only ambiguity is
        # quoted per class in prose. The duplicate and lost-effect rates are
        # uniformly zero for both systems and are read off \cref{tab:ablation},
        # which prints all nine cells; a macro per cell would be nine more
        # numbers with no reader.
        successes, total = totals(subset, "known_ambiguity_rate")
        macro(
            f"BthreeAmb{suffix}",
            rate(successes, total),
            f"per-cell-metrics.csv | system=B3_INTENT_NO_BARRIER "
            f"regime={CRASHED_REGIME} response_class={response}",
            f"metric=known_ambiguity_rate | sum(successes)/sum(total) "
            f"= {successes}/{total}",
        )

    arms: set[str] = set()
    # The run counts behind those execution counts. The zero-event bound was
    # computed on executions only, which treats 540 executions as 540
    # independent trials when they are 54 runs of 10. That is the same
    # execution-level independence \cref{tab:ablation}'s own caption disclaims
    # for the Fisher values, and nothing disclaimed it here. Collected so the
    # bound can be emitted at both units rather than at the narrower one alone.
    arm_runs: set[str] = set()
    for metric, tag in (
        ("undetected_duplicate_rate", "Dup"),
        ("lost_effect_rate", "Lost"),
        ("known_ambiguity_rate", "Amb"),
    ):
        row = next(
            (
                r
                for r in comparisons
                if r["regime"] == CRASHED_REGIME
                and r["system"] == "B3_INTENT_NO_BARRIER"
                and r["metric"] == metric
            ),
            None,
        )
        if not row:
            continue
        arms.add(row["system_total"])
        arms.add(row["reference_total"])
        arm_runs.add(row["system_runs"])
        arm_runs.add(row["reference_runs"])
        macro(
            f"BthreeVsAep{tag}P",
            tex_p_value(float(row["fisher_p_value"])),
            f"comparisons-vs-aep-full.csv | metric={metric} "
            f"regime={CRASHED_REGIME} system=B3_INTENT_NO_BARRIER "
            "reference=AEP_FULL",
            f"B3 {row['system_successes']}/{row['system_total']} vs "
            f"AEP-full {row['reference_successes']}/{row['reference_total']}",
            (
                "execution-level Fisher value is descriptive only; the "
                "run-cluster difference interval is the ambiguity evidence"
                if metric == "known_ambiguity_rate"
                else "execution-level Fisher value is descriptive only; the "
                "one-sided zero-event bound is the reported evidence"
            ),
        )
    if len(arms) == 1:
        per_arm = arms.pop()
        macro(
            "BthreeVsAepN",
            per_arm,
            "comparisons-vs-aep-full.csv | executions per arm, identical "
            "across all three metrics",
        )
        # A Fisher test on two zero counts returns p = 1.00 and means
        # nothing: it has no power, and "we could not distinguish them" is
        # not "they are the same". What IS defensible from two zero counts is
        # a bound. This call deliberately uses Phi^-1(0.95), not the 1.96
        # quantile of a two-sided 95% interval. For two simultaneous bounds,
        # the joint coverage is at least 90% by Bonferroni.
        upper = wilson_upper_bound(0, int(per_arm), confidence=0.95)
        # The same bound at the two units, each named in the macro rather than
        # left to the prose. Which one is defensible is not a presentational
        # choice: 10 executions share a run, a crash point and a system, so the
        # execution-level denominator is false by construction and the bound
        # built on it is too narrow. With zero events the within-run
        # correlation cannot be estimated from the data, so the run is taken as
        # the unit -- the conservative reading, and the one this file already
        # applies to the declared-ambiguity difference.
        macro(
            "AblationZeroUpperExec",
            f"{upper * 100:.2f}",
            f"one-sided Wilson 95% upper bound on 0/{per_arm} EXECUTIONS",
            "assumes the executions are independent trials; they are not, and "
            "this is the value that assumption buys",
            "uses z=Phi^-1(0.95), not the two-sided 97.5th quantile",
        )
        if len(arm_runs) == 1:
            per_arm_runs = arm_runs.pop()
            upper_run = wilson_upper_bound(0, int(per_arm_runs), confidence=0.95)
            macro(
                "BthreeVsAepRuns",
                per_arm_runs,
                "comparisons-vs-aep-full.csv | run clusters per arm, identical "
                "across all three metrics",
                f"{per_arm} executions over {per_arm_runs} runs "
                f"= {int(per_arm) // int(per_arm_runs)} executions per run",
            )
            macro(
                "AblationZeroUpperRun",
                f"{upper_run * 100:.2f}",
                "comparisons-vs-aep-full.csv | one-sided Wilson 95% upper "
                f"bound on 0/{per_arm_runs} RUN CLUSTERS",
                f"{per_arm} executions over {per_arm_runs} runs; the run is "
                "the independent unit, so this is the reported bound",
                "uses z=Phi^-1(0.95), not the two-sided 97.5th quantile",
                "the unit was not chosen for the result: the baselines it is "
                "contrasted against are \\BaselineDupLowPct-\\BaselineDupHighPct"
                "%, so the contrast is unaffected either way",
            )
            # The same construction at per-class scope, which is what
            # \cref{tab:outcomes}'s columns actually are. Three capability
            # classes x two systems is six simultaneous bounds, so Bonferroni
            # needs each at 1 - 0.10/6 to hold the same joint 90%. This exists
            # so the paper can say WHY it declines to claim equivalence per
            # class, rather than dropping the scope silently.
            #
            # Derived from the per-class run counts, not by dividing the pooled
            # one by three. The six arm-classes happen to be balanced at 18 and
            # nothing enforces that, so this refuses to emit if they ever stop
            # being equal rather than quietly averaging them.
            per_class_runs: dict[tuple[str, str], int] = {}
            for row in crashed:
                if (
                    row["system"] in ("AEP_FULL", "B3_INTENT_NO_BARRIER")
                    and row["metric"] == "undetected_duplicate_rate"
                ):
                    key = (row["system"], row["response_class"])
                    per_class_runs[key] = per_class_runs.get(key, 0) + int(
                        row["runs"]
                    )
            distinct = set(per_class_runs.values())
            if per_class_runs and len(distinct) == 1:
                class_runs = distinct.pop()
                simultaneous = len(per_class_runs)
                joint = 1.0 - (1.0 - 0.90) / simultaneous
                upper_class = wilson_upper_bound(0, class_runs, confidence=joint)
                macro(
                    "AblationZeroUpperPerClass",
                    f"{upper_class * 100:.1f}",
                    "per-cell-metrics.csv | one-sided Wilson upper bound on "
                    f"0/{class_runs} run clusters, per arm per capability class",
                    f"{simultaneous} simultaneous bounds (3 capability classes "
                    f"x 2 systems), so Bonferroni sets each at "
                    f"{joint * 100:.3f}% to hold joint coverage at 90%",
                    "this is the width the phrase 'on every capability class' "
                    "would have to carry, and it is why the paper declines to "
                    "make that claim rather than omitting it silently",
                )
        # The numerators themselves. "a rate of 0" was written as a bare
        # numeral in four places, which made the paper's most load-bearing
        # zero the one number no gate looked at. Emitted as the larger of the
        # two arms so the sentence built on it -- "neither system records more
        # than this" -- cannot become false without this number moving.
        for metric, tag in (
            ("undetected_duplicate_rate", "Dup"),
            ("lost_effect_rate", "Lost"),
        ):
            row = next(
                (
                    r
                    for r in comparisons
                    if r["regime"] == CRASHED_REGIME
                    and r["system"] == "B3_INTENT_NO_BARRIER"
                    and r["metric"] == metric
                ),
                None,
            )
            if not row:
                continue
            worst = max(
                int(row["system_successes"]), int(row["reference_successes"])
            )
            macro(
                f"BthreeVsAep{tag}Count",
                str(worst),
                f"comparisons-vs-aep-full.csv | metric={metric}, the larger "
                "of the two arms' numerators",
                f"B3 {row['system_successes']}/{row['system_total']} vs "
                f"AEP-full {row['reference_successes']}/"
                f"{row['reference_total']}",
            )
        # The one metric on which the two systems are not identical, as a
        # count. Both the abstract and section 6 described it in words -- "two
        # executions in six hundred" -- which is a measurement spelled out,
        # and a spelled-out measurement is invisible to every check that looks
        # for digits. It is a difference of counts, so it is emitted as one.
        amb = next(
            (
                r
                for r in comparisons
                if r["regime"] == CRASHED_REGIME
                and r["system"] == "B3_INTENT_NO_BARRIER"
                and r["metric"] == "known_ambiguity_rate"
            ),
            None,
        )
        if amb:
            macro(
                "BthreeAmbCount",
                amb["system_successes"],
                "comparisons-vs-aep-full.csv | crashed known_ambiguity_rate, "
                "B3 numerator",
            )
            macro(
                "AepAmbCount",
                amb["reference_successes"],
                "comparisons-vs-aep-full.csv | crashed known_ambiguity_rate, "
                "AEP-full numerator",
            )
            macro(
                "BthreeVsAepAmbDelta",
                str(
                    abs(
                        int(amb["system_successes"])
                        - int(amb["reference_successes"])
                    )
                ),
                "comparisons-vs-aep-full.csv | metric=known_ambiguity_rate, "
                "|B3 successes - AEP-full successes|",
                f"|{amb['system_successes']} - {amb['reference_successes']}| "
                f"over {amb['system_total']} executions per arm",
            )
            macro(
                "BthreeVsAepAmbDiffPP",
                f"{float(amb['difference_rate']) * 100:.2f}",
                "comparisons-vs-aep-full.csv | crashed known_ambiguity_rate, "
                "100 * (B3 rate - AEP-full rate)",
            )
            macro(
                "BthreeVsAepAmbDiffLow",
                f"{float(amb['difference_ci_low']) * 100:.2f}",
                "comparisons-vs-aep-full.csv | lower endpoint of stratified "
                "run-cluster bootstrap difference interval, percentage points",
            )
            macro(
                "BthreeVsAepAmbDiffHigh",
                f"{float(amb['difference_ci_high']) * 100:.2f}",
                "comparisons-vs-aep-full.csv | upper endpoint of stratified "
                "run-cluster bootstrap difference interval, percentage points",
            )
            macro(
                "BthreeVsAepAmbDiffConfidence",
                f"{float(amb['difference_confidence']) * 100:.0f}",
                "comparisons-vs-aep-full.csv | confidence level of declared-"
                "ambiguity difference interval",
            )
            macro(
                "BthreeVsAepAmbMargin",
                f"{float(amb['equivalence_margin']) * 100:.0f}",
                "comparisons-vs-aep-full.csv | revision-stage operational "
                "equivalence margin, percentage points; not preregistered",
            )
            macro(
                "BthreeVsAepAmbClusters",
                amb["system_clusters"],
                "comparisons-vs-aep-full.csv | run clusters per arm in the "
                "declared-ambiguity interval",
            )
            macro(
                "BthreeVsAepAmbStrata",
                amb["difference_strata"],
                "comparisons-vs-aep-full.csv | matched crash-point x "
                "capability x keying strata",
            )

    def emit_kill_macros(macro, key: str, row: dict[str, str], rate) -> None:
        """The four per-arm kill macros for one (system, response_class) row.

        Extracted so the headline class and any additional class emit through
        exactly one code path; the emitted text is unchanged from before the
        (system, response_class) keying was introduced.
        """
        applied = int(row["executions_with_an_applied_effect"])
        executions = int(row["executions"])
        macro(
            f"{key}KillApplied",
            row["executions_with_an_applied_effect"],
            f"redis-kill-ablation.csv | regime={row['regime']} "
            f"system={row['system']} response_class={row['response_class']}",
            "executions_with_an_applied_effect",
        )
        macro(
            f"{key}UnwantedRate",
            rate(applied, executions),
            f"redis-kill-ablation.csv | regime={row['regime']} "
            f"system={row['system']} response_class={row['response_class']}",
            f"unwanted-applied-effect rate = "
            f"executions_with_an_applied_effect/executions = "
            f"{applied}/{executions}",
            "an effect put on the wire while the durability of its own "
            "intent record could no longer be confirmed",
        )
        macro(
            f"{key}KillRuns",
            row["runs"],
            f"redis-kill-ablation.csv | runs for {row['system']}",
        )
        macro(
            f"{key}KillCanary",
            f"{row['canary_survived']}/{int(row['canary_survived']) + int(row['canary_lost'])}",
            f"redis-kill-ablation.csv | canary_survived/(survived+lost) "
            f"for {row['system']}",
            "the un-acknowledged write made immediately before the hard kill",
        )

    # --- G1/RQ2: the hard-Redis-kill ablation ---------------------------
    # The barrier's own metric. Named `Unwanted` rather than `Applied`
    # because "applied an effect" is not by itself a failure -- a dispatch
    # that the coordinator authorised is supposed to apply one. What this
    # counts is effects applied when durability could no longer be
    # confirmed, which is the thing the barrier exists to prevent.
    #
    # Keyed by (system, response_class), NOT by system. `analyze.py` groups this
    # evidence by ["regime", "system", "response_class"], so a second capability
    # class makes this file 2N rows. Keying by system alone let the last row win
    # and silently re-bound \AepKillApplied and friends to whichever class sorted
    # last, while section 6.2.2's prose named `no-readback` -- and because the
    # macros still regenerated byte-identically from the new CSV, the numbers
    # gate would have passed over it. The headline macros therefore name their
    # class explicitly, and any further class gets its own suffixed names rather
    # than overwriting them.
    KILL_SYSTEM_KEYS = (("AEP_FULL", "Aep"), ("B3_INTENT_NO_BARRIER", "Bthree"))
    #: The class the manuscript's prevention prose describes. Headline macros
    #: bind to this row and to no other.
    HEADLINE_KILL_CLASS = "NO_READBACK"
    #: Suffixes for any additional class, matching the crashed-regime naming
    #: already used by \AepAmbAuth / \AepAmbPosOnly.
    KILL_CLASS_SUFFIX = {
        "AUTHORITATIVE_READBACK": "Auth",
        "POSITIVE_ONLY_READBACK": "PosOnly",
    }

    kill_by_key: dict[tuple[str, str], dict[str, str]] = {}
    for row in kill:
        system_key = dict(KILL_SYSTEM_KEYS).get(row["system"])
        if not system_key:
            continue
        pair = (system_key, row["response_class"])
        if pair in kill_by_key:
            raise SystemExit(
                "redis-kill-ablation.csv has two rows for "
                f"{row['system']} x {row['response_class']}. A (system, "
                "response_class) pair must be unique; re-run analyze.py."
            )
        kill_by_key[pair] = row

    present_classes = sorted({cls for _, cls in kill_by_key})
    if kill_by_key and HEADLINE_KILL_CLASS not in present_classes:
        raise SystemExit(
            f"redis-kill-ablation.csv has no {HEADLINE_KILL_CLASS} rows "
            f"(found {present_classes}). The manuscript's prevention result is "
            f"stated for {HEADLINE_KILL_CLASS}; refusing to bind its macros to "
            "a different class."
        )
    for cls in present_classes:
        if cls != HEADLINE_KILL_CLASS and cls not in KILL_CLASS_SUFFIX:
            raise SystemExit(
                f"redis-kill-ablation.csv contains response class {cls!r}, "
                "which has no macro suffix. Add one to KILL_CLASS_SUFFIX "
                "rather than letting it collide with the headline macros."
            )

    # Headline class first, in a fixed system order, so the emitted file does not
    # depend on CSV row order; then any additional class, suffixed.
    ordered = [(HEADLINE_KILL_CLASS, "")] + [
        (cls, KILL_CLASS_SUFFIX[cls])
        for cls in present_classes
        if cls != HEADLINE_KILL_CLASS
    ]
    for response_class, suffix in ordered:
        for _, key in KILL_SYSTEM_KEYS:
            row = kill_by_key.get((key, response_class))
            if row is None:
                continue
            key = f"{key}{suffix}" if suffix else key
            emit_kill_macros(macro, key, row, rate)

    kill_by_system = {
        key: kill_by_key[(key, HEADLINE_KILL_CLASS)]
        for _, key in KILL_SYSTEM_KEYS
        if (key, HEADLINE_KILL_CLASS) in kill_by_key
    }
    if {"Aep", "Bthree"} <= kill_by_system.keys():
        aep_row = kill_by_system["Aep"]
        b3_row = kill_by_system["Bthree"]
        aep_applied = int(aep_row["executions_with_an_applied_effect"])
        b3_applied = int(b3_row["executions_with_an_applied_effect"])
        aep_n = int(aep_row["executions"])
        b3_n = int(b3_row["executions"])
        macro(
            "UnwantedPrevented",
            str(b3_applied - aep_applied),
            "redis-kill-ablation.csv | B3 applied - AEP-full applied",
            f"= {b3_applied} - {aep_applied}; real non-idempotent effects "
            "that the barrier withheld under an identical injected fault",
        )
        macro(
            "UnwantedP",
            tex_p_value(
                fisher_exact_two_tailed(
                    aep_applied,
                    aep_n - aep_applied,
                    b3_applied,
                    b3_n - b3_applied,
                )
            ),
            "redis-kill-ablation.csv | Fisher exact two-tailed on "
            f"[[{aep_applied}, {aep_n - aep_applied}], "
            f"[{b3_applied}, {b3_n - b3_applied}]]",
            "AEP-full vs B3 on the unwanted-applied-effect rate",
        )
        # The canary total across both arms. Sections 6 and 8 both cite it as
        # "n=60" -- the second, independent replication of the process-kill
        # result -- and both typed it, which is one addition nobody re-checked
        # after the cells were recollected.
        canaries = sum(
            int(row["canary_survived"]) + int(row["canary_lost"])
            for row in (aep_row, b3_row)
        )
        macro(
            "KillCanaryN",
            str(canaries),
            "redis-kill-ablation.csv | canary_survived + canary_lost, summed "
            "over AEP_FULL and B3_INTENT_NO_BARRIER",
            "un-acknowledged writes made immediately before a hard Redis "
            "kill, inside the ablation cells",
        )

    # --- G2: the fault class the barrier's durability claim names --------
    if flakey:
        for name, value, *why in flakey_macros(flakey):
            macro(name, value, *why)

    # --- WS-4's protocol cell: the session, not the device probe --------
    if writeloss_cell is not None:
        for name, value, *why in writeloss_cell_macros(writeloss_cell):
            macro(name, value, *why)

    # --- The barrier's cost, with an interval rather than a point --------
    # A difference of two medians from three runs each. Reported with a
    # cluster bootstrap over runs, because the hostile read's sharpest
    # surviving objection was that the headline cost figure carried no
    # uncertainty at all.
    for policy, tag in (("everysec", ""), ("always", "Always")):
        path = execution_paths.get(policy)
        if not path:
            continue
        treated = crash_free_latencies(path, "AEP_FULL")
        ablated = crash_free_latencies(path, "B3_INTENT_NO_BARRIER")
        if not treated or not ablated:
            continue
        point, low, high = cluster_bootstrap_median_difference(treated, ablated)
        macro(
            f"BarrierCost{tag}Low",
            tex_number(low),
            f"{path.parent.name}/per-execution.csv | cluster bootstrap over "
            f"runs, 10000 resamples, seed 20260806, appendfsync={policy}",
            f"2.5th percentile of (median AEP-full - median B3); "
            f"point estimate {point:.1f} ms from "
            f"{len(treated)} and {len(ablated)} runs",
        )
        macro(
            f"BarrierCost{tag}High",
            tex_number(high),
            f"{path.parent.name}/per-execution.csv | 97.5th percentile of the "
            f"same bootstrap, appendfsync={policy}",
        )

    # --- The same interval for the OTHER half of the decomposition -------
    # \BarrierToProtocolRatio divides one median difference by another, and
    # until now only the numerator carried an interval. The denominator is the
    # weaker of the two: three runs per arm, and a spread wide enough that the
    # ratio is pinned to about one order of magnitude rather than to a figure.
    # Threats-to-validity quotes both endpoints so the ratio is read as a
    # median-based estimate rather than as a measurement of "70".
    #
    # everysec only, deliberately. The `always` arm has no sentence quoting
    # it, and the "every generated number is used" gate turns an unquoted
    # macro into a build failure rather than into clutter.
    everysec_path = execution_paths.get("everysec")
    if everysec_path:
        protocol = crash_free_latencies(everysec_path, "B3_INTENT_NO_BARRIER")
        no_protocol = crash_free_latencies(everysec_path, "B0_NAIVE_RETRY")
        if protocol and no_protocol:
            point, low, high = cluster_bootstrap_median_difference(
                protocol, no_protocol
            )
            macro(
                "ProtocolMinusBarrierLow",
                tex_number(low),
                "analysis/per-execution.csv | cluster bootstrap over runs, "
                "10000 resamples, seed 20260806, appendfsync=everysec",
                f"2.5th percentile of (median B3 - median B0); point estimate "
                f"{point:.1f} ms from {len(protocol)} and "
                f"{len(no_protocol)} runs",
            )
            macro(
                "ProtocolMinusBarrierHigh",
                tex_number(high),
                "analysis/per-execution.csv | 97.5th percentile of the same "
                "bootstrap, appendfsync=everysec",
                "the denominator of \\BarrierToProtocolRatio; its width is "
                "why that factor is quoted as an estimate",
            )
            # WS-5. Section VI-RQ3 now states this interval where the
            # 28 ms figure is claimed rather than only in section VIII. The
            # factor is emitted rather than left to the reader because the
            # ratio of two macros is exactly the arithmetic a reader should
            # not have to do to see that a decomposition is loose.
            if low:
                macro(
                    "ProtocolMinusBarrierFactor",
                    f"{high / low:.0f}",
                    "analysis/per-execution.csv | "
                    "\\ProtocolMinusBarrierHigh / \\ProtocolMinusBarrierLow",
                    "how many times wider the interval's top is than its "
                    "bottom, for the protocol-minus-barrier figure",
                )

    # --- WS-5: the sign test's floor, a property of the design ----------
    # Not read from a CSV, because it is not a measurement: with n paired
    # sessions the smallest attainable two-sided sign-test p-value is 2/2^n,
    # whatever the data. Section VIII quotes both values to say that at four
    # sessions no effect size could have produced a rejection, and that six is
    # the smallest n at which the test can reject at all.
    # scripts/power_analysis.py:sign_test_floor is the same expression, and
    # tests/test_power_analysis.py checks it against hand-computed values.
    for sessions, name in ((4, "SignFloorFour"), (6, "SignFloorSix")):
        macro(
            name,
            f"{2.0 / (2 ** sessions):g}",
            f"design property, not a measurement | 2/2^{sessions}",
            f"smallest attainable two-sided sign-test p-value at "
            f"{sessions} paired sessions",
        )

    # --- Coverage, from the analysis tool's own census -------------------
    if coverage:
        for name, key in (
            ("RunsCollected", "runs"),
            ("ExecutionsCollected", "executions"),
            ("CellsCollected", "cells"),
            # Not a measurement -- a parameter of the method. It is generated
            # anyway because analyze.py records it, which means it can change
            # without the sentence that states it changing: every interval in
            # the paper would move and "10,000 resamples" would still read
            # true. A constant that lives in the results is a constant that
            # can drift.
            ("BootstrapResamples", "bootstrap_resamples"),
            # RQ4 gives no latency distribution, and this is the number that
            # says why. Generated rather than typed for the same reason as
            # the resample count: it is a property of the collection that can
            # move without the sentence quoting it moving.
            ("RunsWithUsableTiming", "runs_with_usable_timing"),
        ):
            if key in coverage:
                macro(
                    name,
                    f"{int(coverage[key]):,}".replace(",", r"\,"),
                    f"analysis/coverage.json | {key}",
                )

    # --- The fault surface every run shares ------------------------------
    # One code path applies these to every plan entry, so they hold for every
    # regime: the crashed cells, the crash-free p0 cells and phase 53 alike.
    # §VI-A had said the crash-free regime injects nothing, which is what
    # makes these macros necessary rather than decorative.
    faults = provider_fault_surface()
    for name, key in (
        ("ProviderTimeoutPct", "timeout_probability"),
        ("ProviderErrorPct", "server_error_probability"),
        ("ProviderDuplicatePct", "duplicate_response_probability"),
    ):
        macro(
            name,
            tex_percent(faults[key]),
            f"experiments/run_matrix.py | FAULTS[{key!r}] as a percentage",
            "applied at the single fault_overrides call site, so every "
            "regime carries it",
        )

    # --- RQ4: recovery, as counts and never as a rate --------------------
    # analyze.py has computed recovery_success_rate since the first
    # collection and nothing in the manuscript read it, so §VI-E was a
    # pointer at the supplementary while a complete per-cell result sat in
    # the tracked analysis. These macros are what let it be answered.
    #
    # Counts, not a rate, and that is the author's decision rather than a
    # limitation of the data. The bootstrap interval in every cell is
    # [1.0, 1.0] because the three run clusters behind each cell are
    # identical, so an interval would claim a precision three identical
    # clusters cannot support. "450 of 450" is the stronger statement.
    #
    # before_intent_write is split out rather than pooled. The worker dies
    # before any intent exists, so no record exists for recovery to act on,
    # and those executions classify NO_RECORD -- which analyze.py's
    # is_terminal excludes. Pooling them would report 450/540 and read as a
    # recovery failure rate, which it is not.
    for system, tag in (
        ("AEP_FULL", "Aep"),
        ("B3_INTENT_NO_BARRIER", "Bthree"),
    ):
        arm = [
            r
            for r in crashed
            if r["system"] == system and r["metric"] == "recovery_success_rate"
        ]
        resolvable = [
            r for r in arm if r["crash_point"] != "before_intent_write"
        ]
        no_record = [
            r for r in arm if r["crash_point"] == "before_intent_write"
        ]
        resolved, attempted = totals(resolvable, "recovery_success_rate")
        _, unrecorded = totals(no_record, "recovery_success_rate")
        macro(
            f"Recovery{tag}Resolved",
            str(resolved),
            f"per-cell-metrics.csv | system={system} regime={CRASHED_REGIME}",
            "metric=recovery_success_rate | sum(successes) over the five "
            "crash points at which an intent exists",
        )
        macro(
            f"Recovery{tag}Attempted",
            str(attempted),
            f"per-cell-metrics.csv | system={system} regime={CRASHED_REGIME}",
            "metric=recovery_success_rate | sum(total) over the same five "
            "crash points; the denominator is executions that crashed",
        )
        macro(
            f"Recovery{tag}NoRecord",
            str(unrecorded),
            f"per-cell-metrics.csv | system={system} regime={CRASHED_REGIME} "
            "crash_point=before_intent_write",
            "metric=recovery_success_rate | sum(total); every one classifies "
            "NO_RECORD, which is_terminal excludes, so successes is 0",
        )
    # The two axes the counts are taken over, generated so the sentence
    # cannot say "five" after a sixth crash point is collected.
    resolvable_all = [
        r
        for r in crashed
        if r["metric"] == "recovery_success_rate"
        and r["system"] in ("AEP_FULL", "B3_INTENT_NO_BARRIER")
        and r["crash_point"] != "before_intent_write"
    ]
    macro(
        "RecoveryCrashPoints",
        str(len({r["crash_point"] for r in resolvable_all})),
        f"per-cell-metrics.csv | regime={CRASHED_REGIME} "
        "metric=recovery_success_rate",
        "distinct crash_point values excluding before_intent_write",
    )
    macro(
        "RecoveryClasses",
        str(len({r["response_class"] for r in resolvable_all})),
        f"per-cell-metrics.csv | regime={CRASHED_REGIME} "
        "metric=recovery_success_rate",
        "distinct response_class values behind the same counts",
    )

    # --- E1: what a hard process kill actually loses ---------------------
    # The probe that found the barrier does nothing against a SIGKILL. Its
    # numbers -- ten trials, zero unacknowledged writes lost, and the window
    # each kill landed inside -- were typed into three sections by hand,
    # because the probe writes a raw report rather than a CSV and nothing here
    # read it. It is tracked, so it can be read: a number quoted in three
    # places and generated in none is three chances to update two of them.
    probe = ROOT / "reports" / "raw" / "e1-durability-window.txt"
    if probe.is_file():
        text = probe.read_text(encoding="utf-8", errors="replace")
        windows = [int(m) for m in re.findall(r"write->death=\s*(\d+)ms", text)]
        lost = re.search(
            r"unacknowledged write lost in (\d+)/(\d+) usable trials", text
        )
        if windows and lost:
            macro(
                "ProcessKillUnackLost",
                f"{lost.group(1)}/{lost.group(2)}",
                f"reports/raw/{probe.name} | un-acknowledged writes lost to "
                "`docker kill -s KILL` under appendfsync=everysec",
                "everysec defers the fsync, not the write; a still-running "
                "kernel flushes the page cache",
            )
            macro(
                "ProcessKillTrials",
                lost.group(2),
                f"reports/raw/{probe.name} | usable trials",
            )
            macro(
                "ProcessKillWindowMin",
                str(min(windows)),
                f"reports/raw/{probe.name} | min write->death over "
                f"{len(windows)} trials, ms",
            )
            macro(
                "ProcessKillWindowMax",
                str(max(windows)),
                f"reports/raw/{probe.name} | max write->death over "
                f"{len(windows)} trials, ms",
                "every kill landed inside the 1000 ms fsync period, which is "
                "what makes the zero above a measurement rather than a miss",
            )

    # --- Phase 8.1: the kill cell replicated, and why its magnitude moves --
    #
    # The ablation cell above was collected once. It has since been collected
    # four more times under an identical configuration, and AEP-full's applied
    # count moved 4 -> 20 out of 30 while B3 recorded 28/30 in every session.
    # \UnwantedPrevented is therefore a point estimate of a quantity that is not
    # a point: these macros are what let the manuscript say so with numbers
    # rather than with an apology.
    #
    # The four replication sessions are read, and the original cell is NOT
    # pooled with them. They differ in a way no run-config key records: the
    # original was collected in the WSL-native tree on ext4, the four
    # replications through /mnt/d on drvfs, where an event-log append costs
    # ~40x more. Pooling a heterogeneous five to widen an interval would trade
    # a stated limitation for an unstated confound.
    REPLICATION_ROOTS = (
        ("P9-B", "b2-2026-08-21"),
        ("s1", "b2-s1-2026-08-21"),
        ("s2", "b2-s2-2026-08-21"),
        ("s3", "b2-s3-2026-08-21"),
    )
    replication: list[dict[str, int]] = []
    for _, directory in REPLICATION_ROOTS:
        path = (
            ROOT / "experiments" / "results" / directory
            / "analysis" / "redis-kill-ablation.csv"
        )
        if not path.is_file():
            replication = []
            break
        by_system = {row["system"]: row for row in read_rows(path)}
        aep_row = by_system.get("AEP_FULL")
        b3_row = by_system.get("B3_INTENT_NO_BARRIER")
        if not aep_row or not b3_row:
            replication = []
            break
        replication.append(
            {
                "aep": int(aep_row["executions_with_an_applied_effect"]),
                "b3": int(b3_row["executions_with_an_applied_effect"]),
                "n": int(aep_row["executions"]),
            }
        )

    if len(replication) == len(REPLICATION_ROOTS):
        prevented = [row["b3"] - row["aep"] for row in replication]
        aep_applied = [row["aep"] for row in replication]
        b3_applied = [row["b3"] for row in replication]
        sessions = len(replication)
        per_arm = sum(row["n"] for row in replication)
        mean_prevented = statistics.mean(prevented)
        # Session as the unit, not the execution. Pooling the 120 executions
        # would treat them as independent draws when they share a session's
        # host-timing state; session 3B's no-pooling rule and the run-cluster
        # bootstrap used elsewhere in this file are the same argument.
        stdev_prevented = statistics.stdev(prevented)
        # t(0.975, 3). Spelled out because scipy is not a dependency and a
        # hard-coded critical value must be checkable against a table.
        t_critical = 3.182
        half_width = t_critical * stdev_prevented / math.sqrt(sessions)
        macro(
            "ReplicationSessions",
            str(sessions),
            "experiments/results/b2-*/analysis/redis-kill-ablation.csv | "
            "independent re-collections of the redis-kill-preack cell",
            "each an identical configuration, same seed, same pinned image",
        )
        macro(
            "ReplicationRuns",
            str(per_arm),
            f"experiments/results/b2-*/ | executions per arm over "
            f"{sessions} sessions",
        )
        macro(
            "ReplicationPreventedMean",
            f"{mean_prevented:.1f}",
            "b2-*/analysis/redis-kill-ablation.csv | mean over sessions of "
            "(B3 applied - AEP-full applied)",
            f"= mean{tuple(prevented)}",
        )
        macro(
            "ReplicationPreventedLow",
            f"{mean_prevented - half_width:.1f}",
            "b2-*/analysis/redis-kill-ablation.csv | session-clustered 95% "
            f"interval, t({sessions - 1}) = {t_critical}, session as the unit",
        )
        macro(
            "ReplicationPreventedHigh",
            f"{mean_prevented + half_width:.1f}",
            "b2-*/analysis/redis-kill-ablation.csv | upper end of the same "
            "interval",
            "wide because the quantity moves between sessions, not because "
            "the sessions are few",
        )
        macro(
            "ReplicationAepMin",
            str(min(aep_applied)),
            "b2-*/analysis/redis-kill-ablation.csv | fewest AEP-full "
            "executions with an applied effect, over sessions",
        )
        macro(
            "ReplicationAepMax",
            str(max(aep_applied)),
            "b2-*/analysis/redis-kill-ablation.csv | most, over sessions",
            "a five-fold spread on a cell whose configuration did not change",
        )
        macro(
            "ReplicationBthreeApplied",
            str(b3_applied[0]) if len(set(b3_applied)) == 1 else "varies",
            "b2-*/analysis/redis-kill-ablation.csv | B3 executions with an "
            "applied effect, identical in every session",
        )
        macro(
            "ReplicationBthreeRange",
            str(max(b3_applied) - min(b3_applied)),
            "b2-*/analysis/redis-kill-ablation.csv | max - min of the same "
            "column over sessions",
            "zero: the arm that never waits for the barrier does not move",
        )

    # --- Phase 8.4/8.5: the capability-class comparison ------------------
    # The four pre-registered sessions that settle whether capability class
    # moves the applied-effect column. Read from the same hashed artefact as
    # the replication block above, and reported on the SAME construction:
    # session as the unit, mean, t(k-1), half-width t*sd/sqrt(k). One
    # inferential standard in this file, not two.
    #
    # Percentage points, not log-odds. The estimand is fitted per session as a
    # logistic regression, but no fitter exists in this generator or in
    # experiments.statistics, and adding one to emit two decimal places would
    # be a far larger change than the claim needs. The paragraph these macros
    # serve argues from the applied-effect rate, which is what the surrounding
    # text already uses. The log-odds coefficients live in
    # reports/phase-report-8-5-step-4-primary-estimand-2026-08-31.md.
    #
    # The registered MDE is deliberately NOT emitted. It was computed as a
    # pooled binomial across all k sessions with no between-session variance
    # component (backlog B19), which is the same omission the realised spread
    # exposed, so quoting it as the standard would propagate the defect. The
    # comparison the text makes instead is self-contained: the half-width
    # against the observed mean.
    CLASS_ROOTS = (
        "b2-paired-v2-s1-2026-08-28",
        "b2-paired-v2-s2-2026-08-28",
        "b2-paired-v2-s3-2026-08-28",
        "b2-paired-v2-s4-2026-08-28",
    )
    class_pp: list[float] = []
    class_arm_n: set[int] = set()
    for directory in CLASS_ROOTS:
        path = (
            ROOT / "experiments" / "results" / directory
            / "analysis" / "redis-kill-ablation.csv"
        )
        if not path.is_file():
            class_pp = []
            break
        by_class = {
            row["response_class"]: row
            for row in read_rows(path)
            if row["system"] == "AEP_FULL"
        }
        auth = by_class.get("AUTHORITATIVE_READBACK")
        norb = by_class.get("NO_READBACK")
        if not auth or not norb:
            class_pp = []
            break
        class_arm_n.update(
            {int(auth["executions"]), int(norb["executions"])}
        )
        class_pp.append(
            100.0
            * (
                int(auth["executions_with_an_applied_effect"])
                / int(auth["executions"])
                - int(norb["executions_with_an_applied_effect"])
                / int(norb["executions"])
            )
        )

    if len(class_pp) == len(CLASS_ROOTS):
        k_class = len(class_pp)
        class_mean = statistics.mean(class_pp)
        class_sd = statistics.stdev(class_pp)
        # t(0.975, 3), identical to the replication interval above.
        class_half = 3.182 * class_sd / math.sqrt(k_class)
        macro(
            "ClassSessions",
            str(k_class),
            "b2-paired-v2-*/analysis/redis-kill-ablation.csv | pre-registered "
            "sessions of the capability-class comparison",
            "all four run-level interleaved; k fixed in advance and not extended",
        )
        macro(
            "ClassRunsPerArm",
            str(sorted(class_arm_n)[0]) if len(class_arm_n) == 1 else "varies",
            "b2-paired-v2-*/analysis/redis-kill-ablation.csv | executions per "
            "arm per session",
        )
        for label, value in zip(("One", "Two", "Three", "Four"), class_pp):
            macro(
                f"ClassPp{label}",
                f"{value:+.1f}",
                "b2-paired-v2-*/analysis/redis-kill-ablation.csv | AEP-full "
                "AUTHORITATIVE_READBACK minus NO_READBACK applied rate, "
                "percentage points",
            )
        # The prose states the spread as a range. Emitting min and max derived
        # here, rather than letting the sentence name \ClassPpTwo and
        # \ClassPpFour, keeps the range correct if the sessions are ever
        # reordered, regenerated, or extended: those macros are session-indexed
        # and only happen to be the extremes today.
        macro(
            "ClassPpMin",
            f"{min(class_pp):+.1f}",
            "b2-paired-v2-*/analysis/redis-kill-ablation.csv | smallest of the "
            "per-session applied-rate differences",
            "derived as min over sessions, not a fixed session index",
        )
        macro(
            "ClassPpMax",
            f"{max(class_pp):+.1f}",
            "b2-paired-v2-*/analysis/redis-kill-ablation.csv | largest of the "
            "per-session applied-rate differences",
            "derived as max over sessions, not a fixed session index",
        )
        macro(
            "ClassPpMean",
            f"{class_mean:+.1f}",
            "b2-paired-v2-*/analysis/redis-kill-ablation.csv | mean over "
            "sessions of the applied-rate difference",
            f"= mean{tuple(round(v, 1) for v in class_pp)}",
        )
        macro(
            "ClassPpHalfWidth",
            f"{class_half:.1f}",
            "b2-paired-v2-*/analysis/redis-kill-ablation.csv | session-"
            f"clustered 95% half-width, t({k_class - 1}) = 3.182, session as "
            "the unit",
            "wider than the mean it brackets: the sessions disagree",
        )
        # \ClassPpLow and \ClassPpHigh straddle zero, so quoting the pair is
        # already a statement of the primary estimand's result -- the claim F.0
        # binds -- and a macro's whole purpose is to be quoted away from the
        # prose that currently carries the precision beside it. The note travels
        # with the value so the binding does not depend on the next author
        # having read section VIII.
        _INTERVAL_BINDING = (
            "F.0: this endpoint states the primary estimand's result. It may "
            "not be quoted without \\ClassPpHalfWidth (" + f"{class_half:.1f}"
            + " pp, wider than the "
            + f"{class_mean:+.1f}"
            + " pp mean) in the same sentence: the interval contains zero "
            "because the sessions disagree, not because the effect is absent"
        )
        macro(
            "ClassPpLow",
            f"{class_mean - class_half:+.1f}",
            "b2-paired-v2-*/analysis/redis-kill-ablation.csv | lower end of "
            "that interval",
            _INTERVAL_BINDING,
        )
        macro(
            "ClassPpHigh",
            f"{class_mean + class_half:+.1f}",
            "b2-paired-v2-*/analysis/redis-kill-ablation.csv | upper end",
            _INTERVAL_BINDING,
        )
        # \ClassPpMoved (sessions moving >= 20 pp: 2 of 4) is deliberately not
        # emitted. The prose states the spread and its direction instead, which
        # a count of sessions past an unregistered threshold understates. The
        # figure itself is not dropped -- it is stated in
        # reports/phase-report-8-5-step-4-primary-estimand-2026-08-31.md.

    # The mechanism. The harness has always recorded the `docker kill` latency
    # and nothing surfaced it; reports/raw/extract_kill_latency.py bridges the
    # raw runs to this file. AEP-full dispatches only if WAITAOF returns before
    # Redis dies, so that latency is the width of the race -- and B3, which
    # never waits, is a negative control the same data provides for free.
    latency_path = ROOT / "reports" / "raw" / "e1-kill-latency-by-run.csv"
    if latency_path.is_file():
        latency_rows = read_rows(latency_path)

        def _median_split(stratum: str, system: str) -> tuple[float, float, float, int]:
            subset = [
                r for r in latency_rows
                if r["filesystem"] == stratum and r["system"] == system
            ]
            applied = [int(r["issue_to_return_ns"]) / 1e6
                       for r in subset if r["applied"] == "1"]
            not_applied = [int(r["issue_to_return_ns"]) / 1e6
                           for r in subset if r["applied"] != "1"]
            if not applied or not_applied == []:
                return 0.0, 0.0, 1.0, len(subset)
            return (
                statistics.median(applied),
                statistics.median(not_applied),
                mann_whitney_two_tailed(applied, not_applied),
                len(subset),
            )

        # B9. The drvfs stratum is FOUR sessions, and _median_split filters on
        # filesystem and system only -- so the pooled form treated 120 runs
        # sharing four host-timing states as one sample. Its applied rates are
        # 20, 12, 4 and 7 out of 30 (9C's over-dispersion), so pooling mixed
        # between-session level differences into a within-session contrast: the
        # pooled +201 ms was larger than three of the four sessions it was
        # built from, and one of them had the opposite sign.
        #
        # The session is the stratum here for the same reason it is the
        # stratum for \ReplicationPrevented* and \ClassPp* -- which are emitted
        # session-clustered from these same four sessions, in this same file.
        # The pooled kill-latency macros were the one place 8.1 used a
        # different unit on the same data.
        def _session_diff(session: str, system: str) -> float | None:
            subset = [
                r for r in latency_rows
                if r["session"] == session and r["filesystem"] == "drvfs"
                and r["system"] == system
            ]
            applied = [int(r["issue_to_return_ns"]) / 1e6
                       for r in subset if r["applied"] == "1"]
            missed = [int(r["issue_to_return_ns"]) / 1e6
                      for r in subset if r["applied"] != "1"]
            if not applied or not missed:
                return None
            return statistics.median(applied) - statistics.median(missed)

        # Fail-closed, deliberately, and the same shape as the guards on
        # \AblationZeroUpperPerClass and \FlakeyPerRep*: the sessions are read
        # out of the CSV rather than assumed, and if the set is not four whole
        # sessions with both outcome groups present in each, NOTHING is
        # emitted. The withdrawn pooled macros are gone rather than redefined,
        # so a silent non-emission is a LaTeX undefined-control-sequence and
        # not a paper that quietly loses a sentence.
        drvfs_sessions = sorted({
            r["session"] for r in latency_rows if r["filesystem"] == "drvfs"
        })
        KILL_LATENCY_SESSIONS = 4
        if len(drvfs_sessions) == KILL_LATENCY_SESSIONS:
            per_system: dict[str, list[float]] = {}
            for system in ("AEP_FULL", "B3_INTENT_NO_BARRIER"):
                diffs = [_session_diff(s, system) for s in drvfs_sessions]
                if all(d is not None for d in diffs):
                    per_system[system] = [d for d in diffs if d is not None]

            if len(per_system) == 2:
                # t(0.975, 3), as at \ReplicationPreventedLow. Spelled out
                # because scipy is not a dependency and a hard-coded critical
                # value must be checkable against a table.
                t_critical = 3.182
                k = KILL_LATENCY_SESSIONS
                macro(
                    "KillLatencySessions",
                    str(k),
                    f"reports/raw/{latency_path.name} | drvfs | distinct "
                    f"sessions: {', '.join(drvfs_sessions)}",
                    "the unit of analysis for every KillLatency macro below "
                    "that carries no Orig suffix",
                )
                # Not a measurement -- a property of the design, and the reason
                # no p accompanies the interval. A two-sided sign test over k
                # sessions cannot return below 2*(1/2)^k, which at k = 4 is
                # 0.125: no outcome this design admits reaches 0.05. Generated
                # rather than typed so it cannot survive a change in k.
                macro(
                    "KillLatencySignFloor",
                    f"{2 * 0.5 ** k:.3f}",
                    f"2 * (1/2)^{k} | smallest two-sided sign-test p "
                    f"attainable over {k} sessions",
                    "quoted in place of a p-value: the design is floored above "
                    "0.05, so a non-significant result carries no information "
                    "about the effect",
                )
                for system, system_suffix in (
                    ("AEP_FULL", ""),
                    ("B3_INTENT_NO_BARRIER", "Bthree"),
                ):
                    diffs = per_system[system]
                    mean_diff = statistics.mean(diffs)
                    half = t_critical * statistics.stdev(diffs) / math.sqrt(k)
                    name = f"KillLatency{system_suffix}"
                    listing = ", ".join(f"{d:+.0f}" for d in diffs)
                    # F.0 in its general form. The half-width is 1.86x the
                    # mean for AEP-full and 2.61x it for B3, so neither
                    # endpoint means anything read on its own -- the binding
                    # travels with the value rather than living in a rule
                    # somebody has to remember to apply.
                    binding = (
                        f"F.0: half-width {half:.0f} ms is "
                        f"{half / abs(mean_diff):.2f}x the {mean_diff:+.0f} ms "
                        f"mean it brackets. Not quotable without "
                        f"\\{name}HalfWidth or the interval beside it"
                    )
                    macro(
                        f"{name}PerSession",
                        listing,
                        f"reports/raw/{latency_path.name} | drvfs | {system} | "
                        "per-session median issue_to_return_ns of runs that "
                        "applied an effect minus those that did not, ms",
                        f"sessions in order: {', '.join(drvfs_sessions)}",
                        "the data. No tally of sessions on one side of zero "
                        "is emitted: that is the floored sign test in "
                        "counting form",
                    )
                    macro(
                        f"{name}Mean",
                        f"{mean_diff:+.0f}",
                        f"reports/raw/{latency_path.name} | drvfs | {system} | "
                        f"mean over {k} sessions of the per-session median "
                        "difference, ms",
                        f"= mean({listing})",
                        binding,
                    )
                    macro(
                        f"{name}HalfWidth",
                        f"{half:.0f}",
                        f"reports/raw/{latency_path.name} | drvfs | {system} | "
                        f"session-clustered 95% half-width, t({k - 1}) = "
                        f"{t_critical}, session as the unit",
                        f"= {t_critical} * {statistics.stdev(diffs):.1f} / "
                        f"sqrt({k})",
                    )
                    macro(
                        f"{name}PrecisionRatio",
                        f"{half / abs(mean_diff):.2f}",
                        f"reports/raw/{latency_path.name} | drvfs | {system} | "
                        "half-width divided by the absolute mean it brackets",
                        "emitted so the prose states the realised precision as "
                        "a ratio rather than leaving the reader to divide: "
                        "F.0's binding is about what reaches the reader",
                    )
                    macro(
                        f"{name}Low",
                        f"{mean_diff - half:+.0f}",
                        f"reports/raw/{latency_path.name} | drvfs | {system} | "
                        "lower end of that interval",
                        binding,
                    )
                    macro(
                        f"{name}High",
                        f"{mean_diff + half:+.0f}",
                        f"reports/raw/{latency_path.name} | drvfs | {system} | "
                        "upper end",
                        binding,
                    )

        # The ext4 cell is ONE session, so nothing above applies to it: there
        # is no between-session pooling in a single session. It is retained
        # unchanged, at the unit it was collected at, and k = 1 is its cost.
        for system, system_suffix in (
            ("AEP_FULL", ""),
            ("B3_INTENT_NO_BARRIER", "Bthree"),
        ):
            hit, miss, p_value, count = _median_split("ext4", system)
            if not count:
                continue
            name = f"KillLatency{system_suffix}Orig"
            macro(
                f"{name}Diff",
                f"{hit - miss:.0f}",
                f"reports/raw/{latency_path.name} | ext4 | {system} | "
                "median issue_to_return_ns of runs that applied an effect "
                "minus those that did not, ms",
                f"= {hit:.1f} - {miss:.1f}; the paper's own cell, one session, "
                "reported separately because it differs in filesystem",
            )
            macro(
                f"{name}P",
                tex_p_value(p_value),
                f"reports/raw/{latency_path.name} | ext4 | {system} | "
                "Mann-Whitney two-tailed on the same two groups",
                "a within-session test on a single session: it pools nothing, "
                "and it replicates nothing",
            )
            macro(
                f"{name}N",
                str(count),
                f"reports/raw/{latency_path.name} | ext4 | {system} | runs",
            )

    # --- Phase 13 (WS-3): the controlled fault, and what it cost the model --
    # sec:eval-prevention now leads with Arm A, so these macros are the ones
    # the claim rests on. Three things are kept apart deliberately, because
    # collapsing any two of them is how the previous version of that section
    # went wrong:
    #
    #   * the CONTROLLED result (Arm A, docker pause -> docker kill),
    #   * the UNCONTROLLED replication (the frozen docker-kill cells), which
    #     agrees in direction and is NOT pooled with it -- different injector,
    #     different landing distribution,
    #   * the IN-FLIGHT cell, which is a different fault position entirely and
    #     is reported as a tie rather than as evidence about the barrier.
    #
    # The pre-registered prediction and bound are derived from the measured
    # landing distribution rather than restated by hand: they are the landing
    # latency as a fraction of the 1000 ms WAITAOF window, which is exactly
    # what reports/phase-report-13-prediction-armA-2026-09-03.md fixed.
    ARM_A_ROOTS = (
        "phase13-armA-s1-2026-09-03",
        "phase13-armA-s2-2026-09-03",
        "phase13-armA-s3-2026-09-03",
    )
    INFLIGHT_ROOTS = (
        "phase13-inflight-s1-2026-09-04",
        "phase13-inflight-s2-2026-09-04",
    )

    def phase13_cells(directories: Iterable[str]) -> list[dict[str, dict[str, int]]]:
        """Per session: {response_class: {system: (applied, executions)}}."""
        collected = []
        for directory in directories:
            path = (
                ROOT / "experiments" / "results" / directory
                / "analysis" / "redis-kill-ablation.csv"
            )
            if not path.is_file():
                return []
            session: dict[str, dict[str, int]] = {}
            for row in read_rows(path):
                session.setdefault(row["response_class"], {})[row["system"]] = {
                    "applied": int(row["executions_with_an_applied_effect"]),
                    "executions": int(row["executions"]),
                }
            collected.append(session)
        return collected

    arm_a = phase13_cells(ARM_A_ROOTS)
    inflight = phase13_cells(INFLIGHT_ROOTS)

    if arm_a:
        aep_applied = sum(
            cell["AEP_FULL"]["applied"] for s in arm_a for cell in s.values()
        )
        aep_executions = sum(
            cell["AEP_FULL"]["executions"] for s in arm_a for cell in s.values()
        )
        b3_applied = sum(
            cell["B3_INTENT_NO_BARRIER"]["applied"] for s in arm_a for cell in s.values()
        )
        b3_executions = sum(
            cell["B3_INTENT_NO_BARRIER"]["executions"]
            for s in arm_a for cell in s.values()
        )
        # The estimand of the pre-registration: the between-session spread in
        # AEP-full's count, per capability class. Reported per class and then
        # as the worst of them, because a collapse in two classes and not the
        # third would have to be reported as exactly that.
        spreads = []
        for klass in sorted({k for s in arm_a for k in s}):
            counts = [s[klass]["AEP_FULL"]["applied"] for s in arm_a if klass in s]
            spreads.append(max(counts) - min(counts))
        b3_minimum = min(
            cell["B3_INTENT_NO_BARRIER"]["applied"] for s in arm_a for cell in s.values()
        )

        macro(
            "ArmASessions",
            str(len(arm_a)),
            "experiments/results/phase13-armA-*/analysis/redis-kill-ablation.csv | "
            "sessions of the controlled-fault collection",
            "separate collections in separate roots, so between-session "
            "variance is measurable -- which is the estimand",
        )
        macro(
            "ArmAClasses",
            str(len(spreads)),
            "phase13-armA-*/ | capability classes collected",
            "all three, which the uncontrolled cell deliberately does not reach",
        )
        macro(
            "ArmAAepApplied", str(aep_applied),
            "phase13-armA-*/analysis/redis-kill-ablation.csv | AEP_FULL | "
            "sum of executions_with_an_applied_effect over all classes and sessions",
        )
        macro(
            "ArmAAepN", str(aep_executions),
            "phase13-armA-*/ | AEP_FULL | executions",
        )
        macro(
            "ArmAAepRate", rate(aep_applied, aep_executions),
            "phase13-armA-*/ | AEP_FULL | applied / executions",
            f"= {aep_applied}/{aep_executions}",
        )
        macro(
            "ArmABthreeApplied", str(b3_applied),
            "phase13-armA-*/analysis/redis-kill-ablation.csv | "
            "B3_INTENT_NO_BARRIER | sum over all classes and sessions",
        )
        macro(
            "ArmABthreeN", str(b3_executions),
            "phase13-armA-*/ | B3_INTENT_NO_BARRIER | executions",
        )
        macro(
            "ArmABthreeRate", rate(b3_applied, b3_executions),
            "phase13-armA-*/ | B3_INTENT_NO_BARRIER | applied / executions",
            f"= {b3_applied}/{b3_executions}",
        )
        macro(
            "ArmASpreadMax", str(max(spreads)),
            "phase13-armA-*/ | AEP_FULL | worst per-class between-session "
            "spread (max count - min count over sessions)",
            f"per class: {tuple(spreads)}",
        )
        macro(
            "ArmABthreeFloor", str(b3_minimum),
            "phase13-armA-*/ | B3_INTENT_NO_BARRIER | lowest per-class count "
            "in any session, out of 30",
        )

    if inflight:
        # One cell observed twice, not two independent observations: the
        # harness assigns seeds per (system, endpoint, repetition), so the
        # second session replays the first exactly wherever nothing in the run
        # is non-deterministic. reports/raw/phase13-inflight-verdict.md carries
        # the measurement; the macro names say "session" and the manuscript
        # says which kind.
        differences = [
            abs(cell["AEP_FULL"]["applied"] - cell["B3_INTENT_NO_BARRIER"]["applied"])
            for session in inflight for cell in session.values()
        ]
        macro(
            "InflightSessions", str(len(inflight)),
            "experiments/results/phase13-inflight-*/analysis/"
            "redis-kill-ablation.csv | collections of the in-flight cell",
        )
        macro(
            "InflightMaxDiff", str(max(differences)),
            "phase13-inflight-*/ | max over classes and sessions of "
            "|AEP_FULL applied - B3 applied|",
            f"per class-session: {tuple(differences)}",
        )
        macro(
            "InflightBthreeFloor",
            str(min(
                cell["B3_INTENT_NO_BARRIER"]["applied"]
                for s in inflight for cell in s.values()
            )),
            "phase13-inflight-*/ | B3_INTENT_NO_BARRIER | lowest per-class "
            "count in any session, out of 30",
            "exactly the pre-registered floor of 27/30, not headroom",
        )

    # The landing distribution both arms' predictions were derived from.
    landing_path = ROOT / "reports" / "raw" / "phase13-fault-landing.json"
    if landing_path.is_file():
        landing = json.loads(landing_path.read_text(encoding="utf-8"))
        by_mechanism = {entry["mechanism"]: entry for entry in landing["results"]}
        for name, key in (("Controlled", "docker-pause"), ("Uncontrolled", "docker-kill")):
            entry = by_mechanism.get(key)
            if not entry:
                continue
            macro(
                f"{name}Landing", tex_number(entry["landing_ms"]["median"]),
                f"reports/raw/phase13-fault-landing.json | {key} | "
                "landing_ms median, n=100 bench trials",
            )
        pause = by_mechanism.get("docker-pause")
        if pause:
            # The pre-registered prediction and bound, re-derived rather than
            # restated: landing as a fraction of the 1000 ms WAITAOF window.
            macro(
                "ArmAPredicted", f"{pause['landing_ms']['median'] / 1000:.3f}",
                "phase13-fault-landing.json | docker-pause landing median / "
                "1000 ms | the pre-registered point prediction",
            )
            macro(
                "ArmABoundLow", f"{pause['landing_ms']['min'] / 1000:.3f}",
                "phase13-fault-landing.json | docker-pause landing min / 1000 ms",
            )
            macro(
                "ArmABoundHigh", f"{pause['landing_ms']['max'] / 1000:.3f}",
                "phase13-fault-landing.json | docker-pause landing max / 1000 ms",
            )

    # Why the pre-registered bound was missed. These are the two premises the
    # model rests on, each measured against the runs it was calibrated on.
    gap_path = ROOT / "reports" / "raw" / "phase13-model-gap.json"
    if gap_path.is_file():
        gap = json.loads(gap_path.read_text(encoding="utf-8"))
        uncontrolled_gap = gap["uncontrolled"]
        macro(
            "ModelBenchKill", tex_number(gap["bench"]["docker-kill"]["command_ms_median"]),
            "reports/raw/phase13-model-gap.json | docker-kill | bench "
            "command_ms median, the number the model used as the window",
        )
        macro(
            "ModelInSituKill", tex_number(uncontrolled_gap["in_situ_kill_latency_ms"]["median"]),
            "phase13-model-gap.json | the SAME call timed during the "
            "collections, redis_kill_latency_ms median",
        )
        macro(
            "ModelInSituRatio", f"{gap['ratios']['in_situ_kill_over_bench']:.1f}",
            "phase13-model-gap.json | in-situ median / bench median",
            "the bench maximum is below the in-situ minimum: the ranges do "
            "not overlap",
        )
        macro(
            "ModelAcksPastLanding", str(uncontrolled_gap["acks_after_bench_landing"]),
            "phase13-model-gap.json | uncontrolled AEP-full runs whose "
            "WAITAOF acknowledgement arrived after the bench landing",
            "a WAITAOF ack requires a live server, so each one is direct "
            "evidence the window was wider than the bench measured",
        )
        macro(
            "ModelAckN", str(uncontrolled_gap["aep_full_runs"]),
            "phase13-model-gap.json | uncontrolled AEP-full runs examined",
        )
        cdf = uncontrolled_gap["empirical_cdf"].get("58")
        if cdf:
            macro(
                "ModelEmpiricalWindow", f"{cdf['empirical']:.4f}",
                "phase13-model-gap.json | measured fraction of AEP-full runs "
                "whose WAITAOF wait was under 58 ms",
            )
            macro(
                "ModelUniformWindow", f"{cdf['uniform']:.4f}",
                "phase13-model-gap.json | what U(0,1000) assigns to the same "
                "window",
            )
            macro(
                "ModelUniformOverstates", f"{cdf['uniform_overstates_by']:.1f}",
                "phase13-model-gap.json | uniform / measured at 58 ms",
            )
        macro(
            "ModelDispatchRate", f"{uncontrolled_gap['ack_rate']:.3f}",
            "phase13-model-gap.json | uncontrolled | AEP-full DISPATCH rate "
            "(durability_ack_observed), the quantity the model predicts",
        )
        macro(
            "ModelAppliedRate", f"{uncontrolled_gap['applied_rate']:.3f}",
            "phase13-model-gap.json | uncontrolled | AEP-full APPLIED rate, "
            "the estimand -- not the same quantity",
        )

    # --- Implementation size, counted rather than remembered -------------
    # These were hand-written with a shell command in a comment beside them,
    # and the harness figure had drifted by 1,359 lines by the time anyone
    # re-ran it. A number in the paper that is not regenerated is a number
    # that is eventually wrong.
    for label, tree in (("Core", "aep_core"), ("Harness", "experiments")):
        directory = ROOT / tree
        if not directory.is_dir():
            continue
        total = 0
        files = 0
        for path in sorted(directory.rglob("*.py")):
            if "__pycache__" in path.parts:
                continue
            total += len(path.read_text(encoding="utf-8", errors="replace").splitlines())
            files += 1
        macro(
            f"{label}Loc",
            f"{total:,}".replace(",", r"\,"),
            f"lines of Python under {tree}/, excluding __pycache__",
            f"{files} files; regenerated on every run of this script",
        )

    # --- WS-6: the real Temporal baseline --------------------------------
    # B5 is the vendor's engine, not our model of one mechanism of it, so its
    # numbers answer a question B4's cannot: does the corner assignment B4 and
    # B4b bracket survive contact with the product? Emitted only when the
    # session is supplied, because a macro computed from an absent source is
    # worse than a missing macro -- the reader cannot tell the difference.
    if b5_runs:
        live = [
            run
            for run in b5_runs
            if not str(run.get("verdict", "")).startswith("VOID_")
        ]
        for arm, key in (
            ("B5_TEMPORAL", "Bfive"),
            ("B5B_TEMPORAL_AT_MOST_ONCE", "Bfiveb"),
        ):
            rows = [r for r in live if r.get("system") == arm]
            if not rows:
                continue
            executions = sum(int(r.get("executions") or 0) for r in rows)
            duplicates = sum(
                int(r.get("undetected_duplicate_executions") or 0) for r in rows
            )
            lost = sum(int(r.get("lost_effect_executions") or 0) for r in rows)
            ambiguous = sum(int(r.get("declared_ambiguous") or 0) for r in rows)
            # EXECUTIONS, not applications: the frozen B4 numerator is
            # int(execution.is_undetected_duplicate), a per-execution
            # indicator, and the two are different quantities.
            macro(
                f"{key}Dup", rate(duplicates, executions),
                f"b5-runs.jsonl | system={arm} | non-void runs only",
                f"undetected_duplicate_executions / executions "
                f"= {duplicates}/{executions}",
            )
            macro(
                f"{key}Lost", rate(lost, executions),
                f"b5-runs.jsonl | system={arm} | non-void runs only",
                f"lost_effect_executions / executions = {lost}/{executions}",
            )
            macro(
                f"{key}Exec", str(executions),
                f"b5-runs.jsonl | executions behind \\{key}Dup and \\{key}Lost",
            )
            macro(
                f"{key}Amb", str(ambiguous),
                f"b5-runs.jsonl | system={arm} | declared_ambiguous summed "
                f"over {len(rows)} non-void runs",
            )
        macro(
            "BfiveRuns", str(len(live)),
            "b5-runs.jsonl | non-void runs across both B5 arms",
            f"{len(b5_runs)} collected, {len(b5_runs) - len(live)} voided as "
            f"instrument failures and excluded",
        )
        macro(
            "BfiveStartToClose", "4000",
            "experiments/baselines/b5_temporal/collect.py START_TO_CLOSE_MS",
            "fixed at 06d51b0 before any B5 data existed; a different timeout "
            "is a different cell",
        )

        # \BfourAtBarrier and \BfourbAtBarrier ARE WITHDRAWN (phase 53).
        #
        # They were B4's and B4b's rates at after_barrier_before_dispatch,
        # emitted so the comparison against the Temporal engine would be "at
        # the SAME crash point" and therefore like-for-like. It was not:
        # B5/B5b are killed immediately at that name and B4/B4b were killed by
        # the deferred watchdog, so the two sides were never the same fault.
        #
        # They cannot be re-sourced from the matrix, which holds only the
        # deferred cell. The re-collected cell is a DIFFERENT SESSION, read
        # through --abd-immediate into the \Abd* macros, and that is where the
        # corrected comparison lives.
        #
        # Deliberately not replaced by a same-named macro pooled over five
        # crash points: that would be a different quantity wearing the old
        # name.


    # ----------------------------------------------------------- PHASE 53
    #
    # after_barrier_before_dispatch, re-collected with SIGKILL_IMMEDIATE on
    # 2026-09-24, for the five baselines whose original cell the harness
    # delivered by the deferred watchdog.
    #
    # THIS IS A DIFFERENT SESSION AND IS NEVER POOLED WITH THE MATRIX. The
    # matrix ran in early August; docs/33 records over-dispersion of 5.37
    # across five identical sessions in a comparable cell, and this project
    # does not pool across sessions. Every macro below is named \Abd* so that
    # no sentence can borrow it for a matrix rate, and every provenance
    # comment names the session root.
    #
    # The registered prediction -- that all four of applied_effects,
    # undetected_duplicate, lost_effect and dispatch_attempts would be zero in
    # all 450 executions -- was REFUTED. Totals were 420, 55, 4 and 448. The
    # report says why: the killed attempt sent nothing, and the effects come
    # from the re-execution that follows the crash.
    if abd is not None:
        abd_exec = read_rows(abd / "per-execution.csv")
        abd_cov = json.loads((abd / "coverage.json").read_text(encoding="utf-8"))
        abd_root = "experiments/results/abd-immediate-2026-09-24"

        macro(
            "AbdRuns", str(abd_cov["runs"]),
            f"{abd_root}/analysis/coverage.json | runs",
            "phase 53, a separate session; never pooled with the matrix",
        )
        macro(
            "AbdExecutions", str(abd_cov["executions"]),
            f"{abd_root}/analysis/coverage.json | executions",
        )
        macro(
            "AbdCells", str(abd_cov["cells"]),
            f"{abd_root}/analysis/coverage.json | cells",
            "5 baselines x 3 capability classes at one crash point",
        )
        macro(
            "AbdDate", "2026-09-24",
            f"{abd_root} | the collection date, which is what makes this a "
            "separate session from the matrix",
        )

        # The headline. Under the DEFERRED kill, 82 of 90 B4b executions
        # recorded an applied effect with zero dispatch attempts -- the
        # signature of a worker dying after the bytes left. Under the
        # immediate kill that signature is absent everywhere.
        stranded = [
            r for r in abd_exec
            if r["dispatch_attempts"] == "0" and int(r["applied_effects"]) > 0
        ]
        macro(
            "AbdZeroDispatchApplied",
            f"{len(stranded)} of {len(abd_exec)}",
            f"{abd_root}/analysis/per-execution.csv | executions with "
            "dispatch_attempts=0 AND applied_effects>0",
            "the same count over the matrix's deferred cell is 82 of 90 for "
            "B4b alone; this is what establishes that the kill now lands "
            "before transmission",
        )

        b4b = [r for r in abd_exec
               if r["system"] == "B4B_DURABLE_WORKFLOW_AT_MOST_ONCE"]
        macro(
            "AbdBfourbApplied",
            str(sum(int(r["applied_effects"]) for r in b4b)),
            f"{abd_root}/analysis/per-execution.csv | "
            "system=B4B_DURABLE_WORKFLOW_AT_MOST_ONCE | sum(applied_effects) "
            f"over {len(b4b)} executions",
            "B4b is Maximum Attempts = 1: it does not re-execute after the "
            "crash, so it is the control that fixes the kill's position",
        )
        macro(
            "AbdBfourbDispatch",
            str(sum(int(r["dispatch_attempts"]) for r in b4b)),
            f"{abd_root}/analysis/per-execution.csv | "
            "system=B4B_DURABLE_WORKFLOW_AT_MOST_ONCE | "
            f"sum(dispatch_attempts) over {len(b4b)} executions",
        )

        abd_cell = read_rows(abd / "per-cell-metrics.csv")
        dup_rates = {}
        for row in abd_cell:
            if row["metric"] != "undetected_duplicate_rate":
                continue
            dup_rates[(row["system"], row["response_class"])] = (
                int(row["successes"]), int(row["total"])
            )
        for system, response, key in (
            ("B0_NAIVE_RETRY", "NO_READBACK", "AbdBzeroDupNoReadback"),
            ("B4_DURABLE_WORKFLOW", "NO_READBACK", "AbdBfourDupNoReadback"),
            # B4's other endpoint, so section 6 can state B4's own range
            # against the engine's single pooled rate rather than quoting one
            # class and implying the rest.
            ("B4_DURABLE_WORKFLOW", "AUTHORITATIVE_READBACK",
             "AbdBfourDupAuth"),
        ):
            successes, total = dup_rates[(system, response)]
            macro(
                key, rate(successes, total),
                f"{abd_root}/analysis/per-cell-metrics.csv | system={system} "
                f"metric=undetected_duplicate_rate response_class={response}",
                f"{successes}/{total}",
            )
        retrying = [
            successes / total
            for (system, _), (successes, total) in dup_rates.items()
            if system != "B4B_DURABLE_WORKFLOW_AT_MOST_ONCE" and total
        ]
        macro(
            "AbdDupRange",
            f"{min(retrying):.4f}--{max(retrying):.4f}",
            f"{abd_root}/analysis/per-cell-metrics.csv | "
            "undetected_duplicate_rate, min--max over the "
            f"{len(retrying)} cells of the four systems that re-execute",
            "B4b is excluded from the range because it does not re-execute "
            "and is zero in all three of its cells",
        )

    # ------------------------------------------------------------------ WS-5
    #
    # Everything above this point is computed from cells of THREE runs. WS-5
    # collected fifteen per arm under everysec and fifteen per arm under
    # always, and ruled on five pre-registered hypotheses; none of it could
    # reach the manuscript, because rule 1 forbids typing a number and no
    # generator path existed. This block is that path.
    #
    # Naming: every macro from a WS-5 cell carries its run count in its name --
    # `Fifteen`, `FortyFive` -- so that \BarrierCost (3 runs) and
    # \BarrierCostFifteen cannot be confused at the point of use. The
    # three-run macros are NOT removed: section VIII quotes them to make an
    # argument about what three runs can support.
    if ws5:
        ws5_everysec = ws5.get("everysec")
        if ws5_everysec:
            executions = ws5_everysec / "per-execution.csv"

            # The crash-free duplicate rates. No worker is killed in this
            # cell, so what the retrying baselines duplicate here is what the
            # provider's timeouts produce on their own, and §VI-F reads phase
            # 53's rates against it. Emitted from per-cell-metrics.csv, which
            # is this file's only rate source.
            retrying = (
                "B0_NAIVE_RETRY",
                "B1_LEASE_ONLY",
                "B2_CAS_ONLY",
                "B4_DURABLE_WORKFLOW",
            )
            crash_free_cells = [
                row
                for row in read_rows(ws5_everysec / "per-cell-metrics.csv")
                if row["metric"] == "undetected_duplicate_rate"
                and row["regime"] == "p0"
                and row["system"] in retrying
            ]
            if len(crash_free_cells) == len(retrying):
                crash_free_rates = sorted(
                    float(row["rate"]) for row in crash_free_cells
                )
                for name, value, which in (
                    ("CrashFreeDupLow", crash_free_rates[0], "lowest"),
                    ("CrashFreeDupHigh", crash_free_rates[-1], "highest"),
                ):
                    macro(
                        name,
                        f"{value:.4f}",
                        "ws5-2026-09-10/t1-p0-everysec/analysis/"
                        "per-cell-metrics.csv | "
                        "metric=undetected_duplicate_rate regime=p0",
                        f"{which} of the four retrying baselines "
                        "(B0, B1, B2, B4), no worker killed",
                    )
                denominator = {int(row["total"]) for row in crash_free_cells}
                if len(denominator) == 1:
                    macro(
                        "CrashFreeDupExec",
                        str(denominator.pop()),
                        "ws5-2026-09-10/t1-p0-everysec/analysis/"
                        "per-cell-metrics.csv | executions per system behind "
                        "the two rates above",
                    )

            aep15 = crash_free_latencies(executions, "AEP_FULL")
            b3_15 = crash_free_latencies(executions, "B3_INTENT_NO_BARRIER")
            b0_15 = crash_free_latencies(executions, "B0_NAIVE_RETRY")

            if aep15 and b3_15:
                point, low, high = cluster_bootstrap_median_difference(
                    aep15, b3_15
                )
                for name, value, what in (
                    ("BarrierCostFifteen", point, "point estimate"),
                    ("BarrierCostFifteenLow", low, "2.5th percentile"),
                    ("BarrierCostFifteenHigh", high, "97.5th percentile"),
                ):
                    macro(
                        name, tex_number(value),
                        "ws5-2026-09-10/t1-p0-everysec/analysis/"
                        "per-execution.csv | cluster bootstrap over runs, "
                        "10000 resamples, seed 20260806, appendfsync=everysec",
                        f"{what} of (median AEP-full - median B3), "
                        f"{len(aep15)} and {len(b3_15)} runs",
                    )

            # B3's own median under everysec, from the SAME fifteen-run cell
            # as \BthreeAlwaysFortyFiveMedian's always counterpart. The
            # supplementary compares B3 across the two policies, and it used
            # to put the matrix's three-run everysec median (2,038.2) beside
            # the fifteen-run always one: a comparison whose whole point is
            # that the two policies cost B3 the same cannot have its two
            # sides come from different cells.
            if b3_15:
                import statistics as _stats

                macro(
                    "BthreeEverysecFifteenMedian",
                    tex_number(_stats.median(
                        [value for run in b3_15.values() for value in run]
                    )),
                    "ws5-2026-09-10/t1-p0-everysec/analysis/"
                    "per-execution.csv | system=B3_INTENT_NO_BARRIER",
                    f"median step latency over {len(b3_15)} crash-free runs, "
                    "appendfsync=everysec",
                )

            # Protocol minus barrier, BOTH readings. Amendment 2 rules that
            # both are reported and neither is chosen silently, because they
            # disagree and it would be trivial to quote whichever flatters the
            # claim. The pooled one is the pre-registered default; the
            # lower-mode one exists because B3's arm is a mixture.
            if b3_15 and b0_15:
                point, low, high = cluster_bootstrap_median_difference(
                    b3_15, b0_15
                )
                for name, value, what in (
                    ("ProtocolMinusBarrierFifteen", point, "point estimate"),
                    ("ProtocolMinusBarrierFifteenLow", low, "2.5th percentile"),
                    ("ProtocolMinusBarrierFifteenHigh", high, "97.5th percentile"),
                ):
                    macro(
                        name, tex_number(value),
                        "ws5-2026-09-10/t1-p0-everysec/analysis/"
                        "per-execution.csv | cluster bootstrap over runs, "
                        "10000 resamples, seed 20260806, pooled over both "
                        "modes of the B3 arm",
                        f"{what} of (median B3 - median B0), "
                        f"{len(b3_15)} and {len(b0_15)} runs; "
                        "the POOLED reading, which amendment 2 makes the "
                        "default and which spans zero",
                    )

                lower = lower_mode_difference(b3_15, b0_15)
                if lower:
                    for name, key, what in (
                        ("ProtocolMinusBarrierLowerMode", "point", "point estimate"),
                        ("ProtocolMinusBarrierLowerModeLow", "ci_low", "2.5th percentile"),
                        ("ProtocolMinusBarrierLowerModeHigh", "ci_high", "97.5th percentile"),
                    ):
                        macro(
                            name, tex_number(lower[key]),
                            "ws5-2026-09-10/t1-p0-everysec/analysis/"
                            "per-execution.csv | same bootstrap, restricted to "
                            "each arm's lower mode",
                            f"{what}; the boundary is the splitter's own "
                            "lower_max, pinned by amendment 3 before this arm "
                            "was collected. Reported BESIDE the pooled figure, "
                            "never instead of it",
                        )

        # The 45-run always arm. \BarrierCostAlways above is the THREE-run
        # August cell and stays; this is the one with fifteen runs per arm.
        always45 = ws5.get("always45")
        if always45:
            rows45 = read_rows(always45 / "latency-and-throughput.csv")
            medians45 = {
                row["system"]: float(row["step_latency_ms_median"])
                for row in rows45
                if int(row["overhead_runs_crash_free"] or 0)
            }
            aep45 = medians45.get("AEP_FULL")
            b345 = medians45.get("B3_INTENT_NO_BARRIER")
            if aep45 is not None and b345 is not None:
                macro(
                    "BarrierCostAlwaysFortyFive",
                    tex_number(aep45 - b345),
                    "fsync-always-2026-09-14/analysis/"
                    "latency-and-throughput.csv | AEP-full median - B3 "
                    "median, both under appendfsync=always, 15 runs per arm",
                    f"= {aep45:.1f} - {b345:.1f}. NEGATIVE, and that is the "
                    "pre-registered expectation for this arm, not a defect: "
                    "under `always` there is no fsync boundary to wait for",
                )
                macro(
                    "AepAlwaysFortyFiveMedian", tex_number(aep45),
                    "fsync-always-2026-09-14/analysis/"
                    "latency-and-throughput.csv | system=AEP_FULL",
                )
                macro(
                    "BthreeAlwaysFortyFiveMedian", tex_number(b345),
                    "fsync-always-2026-09-14/analysis/"
                    "latency-and-throughput.csv | system=B3_INTENT_NO_BARRIER",
                )
            exec45 = always45 / "per-execution.csv"
            if exec45.is_file():
                a = crash_free_latencies(exec45, "AEP_FULL")
                b = crash_free_latencies(exec45, "B3_INTENT_NO_BARRIER")
                if a and b:
                    point, low, high = cluster_bootstrap_median_difference(a, b)
                    for name, value, what in (
                        ("BarrierCostAlwaysFortyFiveLow", low, "2.5th percentile"),
                        ("BarrierCostAlwaysFortyFiveHigh", high, "97.5th percentile"),
                    ):
                        macro(
                            name, tex_number(value),
                            "fsync-always-2026-09-14/analysis/"
                            "per-execution.csv | cluster bootstrap over runs, "
                            "10000 resamples, seed 20260806, "
                            "appendfsync=always",
                            f"{what} of (median AEP-full - median B3), "
                            f"{len(a)} and {len(b)} runs; point {point:.1f} ms",
                        )

        # H4. The read-back keying variant was pre-registered as a sensitivity
        # check PREDICTED NULL. It is not null, and this is the macro that says
        # so. Both rates are pooled over the six crash points within the
        # capability class -- sum(successes)/sum(total) -- which is how the
        # class rate is defined everywhere else in this file.
        keying = ws5.get("keying")
        if keying:
            def _pooled(rows_in, response_class):
                s = n = 0
                for row in rows_in:
                    if (row.get("metric") == "known_ambiguity_rate"
                            and row.get("system") == "AEP_FULL"
                            and row.get("response_class") == response_class):
                        s += int(row["successes"])
                        n += int(row["total"])
                return s, n

            oracle_rows = read_rows(keying / "per-cell-metrics.csv")
            os_, on_ = _pooled(oracle_rows, "POSITIVE_ONLY_READBACK")
            cs_, cn_ = _pooled(per_cell, "POSITIVE_ONLY_READBACK")
            if on_ and cn_:
                oracle_rate = os_ / on_
                caller_rate = cs_ / cn_
                macro(
                    "KeyingAmbiguityOracle", f"{oracle_rate * 100:.2f}",
                    "ws5-2026-09-10/t2-keying/analysis/per-cell-metrics.csv | "
                    "metric=known_ambiguity_rate system=AEP_FULL "
                    "response_class=POSITIVE_ONLY_READBACK "
                    "keying=ORACLE_FINGERPRINT",
                    f"pooled over crash points: {os_}/{on_}",
                )
                macro(
                    "KeyingAmbiguityCaller", f"{caller_rate * 100:.2f}",
                    "analysis/per-cell-metrics.csv | same metric, cell and "
                    "class, keying=CALLER_REFERENCE",
                    f"pooled over crash points: {cs_}/{cn_}",
                )
                macro(
                    "KeyingAmbiguityDelta",
                    f"{(oracle_rate - caller_rate) * 100:.2f}",
                    "the two macros above, in percentage points",
                    "H4 was pre-registered as a sensitivity check predicted "
                    "NULL within a 5 pp margin. It is not null: this is "
                    "nearly twice the margin, on a rate the paper quotes. "
                    "The two silent columns (undetected duplicate, lost "
                    "effect) stay at zero under both keyings",
                )

        # H3. The 30%-crash-probability regime was pre-registered as lying
        # between the crash-free and all-crash rates for every system and
        # metric. It does not, and these are the macros that say so.
        #
        # The comparison needs three regimes from two roots: p30 from the WS-5
        # sweep, p0 and crashed from the frozen matrix. Within each regime a
        # rate is pooled over crash points and capability classes as
        # sum(successes)/sum(total) -- the same definition used everywhere else
        # in this file. Pooling is WITHIN a regime and never across regimes,
        # which is the rule main.tex's header states and analysis/table-1.csv
        # was banned for breaking.
        #
        # The crashed side pools all six crash points rather than restricting
        # to p30's mid_dispatch. Both choices give 19 of 21; only the pooled
        # one reproduces the rates recorded in
        # reports/phase-report-17-ws5-analysis-2026-09-14.md section H3, so it
        # is the one that pre-registration was evaluated under.
        #
        # read_rows() relabels the frozen "(session-3)" to CRASHED_REGIME in
        # memory, so the filter uses the constant. Filtering on the literal
        # matched nothing and the block emitted no comparison macros at all --
        # caught because the gate then failed on two macros defined and unused.
        p30 = ws5.get("p30")
        if p30:
            p30_rows = read_rows(p30 / "per-cell-metrics.csv")

            def _regime_pooled(rows_in, regime, metric, system):
                s = n = 0
                for row in rows_in:
                    if (row.get("metric") == metric
                            and row.get("system") == system
                            and row.get("regime") == regime):
                        s += int(row["successes"])
                        n += int(row["total"])
                return s, n

            h3_metrics = (
                "undetected_duplicate_rate",
                "lost_effect_rate",
                "known_ambiguity_rate",
            )
            h3_systems = sorted({r["system"] for r in p30_rows})
            compared = 0
            inside = 0
            outside = []
            for system in h3_systems:
                for metric in h3_metrics:
                    zs, zn = _regime_pooled(per_cell, "p0", metric, system)
                    ts, tn = _regime_pooled(p30_rows, "p30", metric, system)
                    cs, cn = _regime_pooled(per_cell, CRASHED_REGIME, metric, system)
                    if not (zn and tn and cn):
                        continue
                    zero, thirty, crashed = zs / zn, ts / tn, cs / cn
                    compared += 1
                    if min(zero, crashed) <= thirty <= max(zero, crashed):
                        inside += 1
                    else:
                        outside.append(
                            (system, metric, zero, thirty, crashed, zs, zn)
                        )

            # The supplementary names B0 and B4 and calls both exceptions
            # lost-effect rates. If the exception set ever moves, that prose is
            # wrong and no macro would catch it, so the generator refuses here
            # rather than emitting numbers under a sentence that no longer
            # describes them.
            expected_outside = {
                ("B0_NAIVE_RETRY", "lost_effect_rate"),
                ("B4_DURABLE_WORKFLOW", "lost_effect_rate"),
            }
            if compared and {(s, m) for s, m, *_ in outside} != expected_outside:
                raise SystemExit(
                    "H3's exceptions are no longer "
                    f"{sorted(expected_outside)} but "
                    f"{sorted((s, m) for s, m, *_ in outside)}. The "
                    "supplementary's gap item names the systems in prose; "
                    "update it and this check together."
                )

            if compared:
                by_system = {s: rest for s, m, *rest in
                             ((o[0], o[1], o[2], o[3], o[4], o[5], o[6])
                              for o in outside)}
                macro(
                    "PthirtyComparisons", str(compared),
                    "ws5-2026-09-10/t2-p30/analysis/per-cell-metrics.csv "
                    "against analysis/per-cell-metrics.csv | "
                    "system x metric over "
                    f"{len(h3_systems)} systems and {len(h3_metrics)} metrics "
                    "(undetected duplicate, lost effect, declared ambiguity)",
                    "cells with a nonzero denominator in all three regimes",
                )
                macro(
                    "PthirtyBetween", str(inside),
                    "the same comparisons | count whose p30 rate lies within "
                    "[min(p0, crashed), max(p0, crashed)] inclusive",
                    "H3 was pre-registered predicting all of them",
                )
                macro(
                    "PthirtyExceptions", str(compared - inside),
                    "the same comparisons | count outside that interval",
                    "both are lost_effect_rate; the generator refuses if the "
                    "exception set changes",
                )
                labels = {
                    "B0_NAIVE_RETRY": "Bzero",
                    "B4_DURABLE_WORKFLOW": "Bfour",
                }
                for system, short in sorted(labels.items()):
                    zero, thirty, crashed, zs, zn = by_system[system]
                    for suffix, value, regime in (
                        ("Pzero", zero, "p0"),
                        ("Pthirty", thirty, "p30"),
                        ("Crashed", crashed, CRASHED_REGIME),
                    ):
                        macro(
                            f"Pthirty{short}{suffix}", f"{value:.4f}",
                            "per-cell-metrics.csv | metric=lost_effect_rate "
                            f"system={system} regime={regime}, pooled over "
                            "crash points and capability classes",
                            "H3 exception: the p30 rate is outside the "
                            "crash-free/all-crash interval",
                        )
                zero_events = {zs for *_, zs, zn in outside}
                zero_execs = {zn for *_, zs, zn in outside}
                if len(zero_events) == 1 and len(zero_execs) == 1:
                    macro(
                        "PthirtyPzeroEvents", str(zero_events.pop()),
                        "per-cell-metrics.csv | successes behind the p0 rate "
                        "of both exceptions",
                        "the violation is this many events",
                    )
                    macro(
                        "PthirtyPzeroExecs", str(zero_execs.pop()),
                        "per-cell-metrics.csv | total behind the p0 rate of "
                        "both exceptions",
                        "in this many executions -- a thin arm, not a regime "
                        "interaction",
                    )

            p30_coverage = p30 / "coverage.json"
            if p30_coverage.is_file():
                cov = json.loads(p30_coverage.read_text(encoding="utf-8"))
                for name, key in (("PthirtyRuns", "runs"),
                                  ("PthirtyExecutions", "executions")):
                    macro(
                        name,
                        f"{int(cov[key]):,}".replace(",", r"\,"),
                        "ws5-2026-09-10/t2-p30/analysis/coverage.json | "
                        f"{key}",
                    )

    (out / "numbers.tex").write_text("\n".join(lines) + "\n", encoding="utf-8")


# --- Phase 69 (ICML-5a): the N1 and TLA+ macros ------------------------------
#
# Written to their OWN file, ``numbers-n1.tex``, and not appended to
# ``numbers.tex``. ``check_paper_numbers.check_macros_are_used`` fails every
# macro in ``numbers.tex`` that the manuscript does not quote, and these are
# emitted one phase before the prose that quotes them (ICML-5b). Staging them in
# ``numbers.tex`` would need ``PENDING_MACROS`` entries in the gate, which is
# outside this phase. The drift check (``check_generated_tables``) already
# regenerates and byte-compares every ``*.tex`` the generator writes, so the new
# file is under the same drift gate as the old one from the moment it exists.
#
# Every value is READ from a committed file. Nothing below is a typed number:
# where a value could be computed two ways, both are computed and the
# generator refuses to write anything if they disagree.

#: The frozen N1 analysis (phase 61). Read-only.
N1_ROOT = ROOT / "experiments" / "results" / "n1-negative-only-2026-12-15"
N1_ANALYSIS = N1_ROOT / "analysis" / "n1-analysis.json"
#: One line per collected run: ``agrees``, ``settled``, ``wall_seconds``.
N1_PROGRESS = N1_ROOT / "matrix-progress.jsonl"
#: The TLC configurations; each declares ``\* EXPECT: pass|fail ...`` on line 1.
TLA_CONFIGS = ROOT / "formal" / "configs"
#: Phase 57's report, which stores the raw ``scripts/run_tlc.sh`` output of the
#: final 26-configuration suite and of HEAD's suite before the N1 work.
TLA_REPORT = ROOT / "reports" / "phase-report-57-n1-tla-2026-12-14.md"
#: The enum whose members are the capability classes.
CAPABILITY_SOURCE = ROOT / "aep_core" / "core" / "connector_contract.py"
CAPABILITY_ENUM = "ReconciliationCapability"

#: Section headings in TLA_REPORT whose first fenced block is raw run_tlc.sh
#: output. Pointers to the evidence, not values.
TLA_FINAL_SUITE_HEADING = "### Full suite, final tree"
TLA_PRE_N1_HEADING = "### HEAD's sixteen"

N1_ARM_N = "NEGATIVE_ONLY_READBACK"
N1_ARM_C = "NO_READBACK"
#: The configuration that checks H1 over the whole model (formal/README §4).
TLA_NEW_CLASS_CONFIG = "negative-only"

_TLC_ROW = re.compile(
    r"^(?P<name>[A-Za-z0-9-]+)\s+"
    r"(?P<expected>pass|fail [A-Za-z0-9_]+)\s+"
    r"(?P<actual>pass|fail [A-Za-z0-9_]+)\s+"
    r"(?P<states>\d+)\s+(?P<depth>\d+)\s+(?P<verdict>\S+)\s*$"
)
_TLC_SUMMARY = re.compile(
    r"^all (?P<count>\d+) configuration\(s\) matched their declared expectation$"
)


def tex_int(value: int) -> str:
    r"""An integer with ``\,`` thousands separators, as ``\PthirtyRuns`` is."""
    return f"{int(value):,}".replace(",", r"\,")


def tex_fixed(value: float, decimals: int) -> str:
    """A fixed number of decimals. Phase 61 reports shares to three."""
    return f"{value:.{decimals}f}"


def tlc_suite_rows(report: Path, heading: str) -> list[dict[str, str]]:
    """Rows of the first fenced block after ``heading`` in a stored report.

    Refuses rather than guesses: a missing heading, a missing block, a row
    that does not parse, a non-OK verdict, or a summary line whose count
    disagrees with the rows all stop the generator.
    """
    lines = report.read_text(encoding="utf-8").splitlines()
    starts = [i for i, line in enumerate(lines) if line.startswith(heading)]
    if len(starts) != 1:
        raise SystemExit(
            f"paper_tables.py: {report.name} has {len(starts)} headings "
            f"starting {heading!r}; want exactly 1"
        )
    i = starts[0] + 1
    while i < len(lines) and not lines[i].startswith("```"):
        i += 1
    if i == len(lines):
        raise SystemExit(f"paper_tables.py: no fenced block after {heading!r}")
    rows: list[dict[str, str]] = []
    summary: int | None = None
    for line in lines[i + 1:]:
        if line.startswith("```"):
            break
        if line.startswith("all "):
            found = _TLC_SUMMARY.match(line)
            if not found:
                raise SystemExit(f"paper_tables.py: unparsed summary {line!r}")
            summary = int(found["count"])
            continue
        if not line.strip() or line.startswith(("TLC ", "logs:", "CONFIG ",
                                                 "exit=")):
            continue
        found = _TLC_ROW.match(line)
        if not found:
            if summary is not None:
                # Timing lines follow the summary inside the same block.
                continue
            raise SystemExit(f"paper_tables.py: unparsed TLC row {line!r}")
        if found["verdict"] != "OK":
            raise SystemExit(f"paper_tables.py: TLC row not OK: {line!r}")
        rows.append(found.groupdict())
    if summary is None or summary != len(rows):
        raise SystemExit(
            f"paper_tables.py: {heading!r} lists {len(rows)} rows but its "
            f"summary line says {summary}"
        )
    return rows


def tlc_expectations(configs: Path) -> dict[str, str]:
    r"""``name -> "pass" | "fail <Property>"`` from each config's first line."""
    expectations: dict[str, str] = {}
    for path in sorted(configs.glob("*.cfg")):
        first = path.read_text(encoding="utf-8").splitlines()[0]
        found = re.match(r"^\\\* EXPECT: (pass|fail [A-Za-z0-9_]+)\s*$", first)
        if not found:
            raise SystemExit(
                f"paper_tables.py: {path.name} line 1 is not an EXPECT header"
            )
        expectations[path.stem] = found[1]
    if not expectations:
        raise SystemExit(f"paper_tables.py: no *.cfg under {configs}")
    return expectations


def enum_member_count(source: Path, enum: str) -> int:
    """Members of a ``class <enum>(..., Enum)``, parsed, never imported."""
    for node in ast.parse(source.read_text(encoding="utf-8")).body:
        if isinstance(node, ast.ClassDef) and node.name == enum:
            return sum(
                1 for item in node.body
                if isinstance(item, ast.Assign)
                and all(isinstance(t, ast.Name) for t in item.targets)
            )
    raise SystemExit(f"paper_tables.py: {source.name} defines no {enum}")


def n1_macros(
    analysis_path: Path,
    progress_path: Path,
    configs: Path,
    tla_report: Path,
    capability_source: Path,
) -> list[tuple[str, ...]]:
    """``(name, value, *provenance)`` for every N1 and TLA+ macro.

    Each comment names the docs/41 item (section 3.1 table, or CC3) the macro
    answers, or the phase-69 prompt bullet when docs/41 did not list it.
    """
    analysis = json.loads(analysis_path.read_text(encoding="utf-8"))
    progress = [
        json.loads(line)
        for line in progress_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    cells = analysis["per_cell"]
    out: list[tuple[str, ...]] = []
    src = "n1-analysis.json"
    prog = "matrix-progress.jsonl"

    def need(ok: bool, why: str) -> None:
        if not ok:
            raise SystemExit(f"paper_tables.py: N1 cross-check failed: {why}")

    # --- design ---------------------------------------------------------
    runs = int(analysis["total_runs"])
    need(runs == sum(int(c["runs"]) for c in cells),
         "total_runs != sum(per_cell.runs)")
    need(runs == len(progress), "total_runs != lines of matrix-progress.jsonl")
    need(len({r["run_id"] for r in progress}) == len(progress),
         "duplicate run_id in matrix-progress.jsonl")
    executions = sum(int(c["executions"]) for c in cells)
    need(executions == sum(int(r["executions_per_run"]) for r in progress),
         "per_cell executions != progress executions_per_run")
    out.append(("NegOnlyCells", tex_int(len(cells)),
                f"{src} | len(per_cell)",
                "docs/41 sec. 3.1 row '72 N1 cells'"))
    out.append(("NegOnlyRuns", tex_int(runs),
                f"{src} | total_runs; equals sum(per_cell.runs) and the line "
                f"count of {prog}",
                "docs/41 sec. 3.1 row '1 080 N1 runs, 10 800 executions'"))
    out.append(("NegOnlyExecutions", tex_int(executions),
                f"{src} | sum(per_cell.executions); equals "
                f"sum({prog}.executions_per_run)",
                "docs/41 sec. 3.1 row '1 080 N1 runs, 10 800 executions'"))
    wall = sum(float(r["wall_seconds"]) for r in progress) / 3600.0
    out.append(("NegOnlyWallHours", tex_fixed(wall, 2),
                f"{prog} | sum(wall_seconds) / 3600, all runs",
                "phase-69 prompt, N1 design (not in docs/41)"))
    crash_points = {c["crash_point"] for c in cells}
    out.append(("NegOnlyCrashPoints", str(len(crash_points)),
                f"{src} | distinct per_cell.crash_point",
                "docs/41 sec. 3.1 row '6 crash points' (needs verification): "
                "no total-crash-point macro existed; this is N1's"))
    out.append(("NumCapabilityClasses",
                str(enum_member_count(capability_source, CAPABILITY_ENUM)),
                f"{capability_source.name} | members of {CAPABILITY_ENUM}, "
                "parsed not imported",
                "docs/41 sec. 3.1 row '4 capability classes'"))

    # --- design levels (phase 71) -----------------------------------------
    # The settings of the experiment, read from where the analysis and the
    # collector recorded them. Each is read from per_cell and cross-checked
    # against the run-level file, so a cell that ran at a different level
    # than the analysis says stops the generator.
    p71 = "phase-70 report 'Macros requested' (phase 71)"
    q_levels = sorted({float(c["q"]) for c in cells})
    need(q_levels == sorted({float(r["stale_read_probability"])
                             for r in progress}),
         "per_cell q levels != matrix-progress stale_read_probability levels")
    q_pos = [q for q in q_levels if q > 0]
    need(len(q_pos) == 2, f"want exactly two positive q levels, got {q_pos}")
    for name, q in (("NegOnlyStaleLow", q_pos[0]), ("NegOnlyStaleHigh", q_pos[1])):
        out.append((name, f"{q:g}",
                    f"{src} | {'smallest' if q == q_pos[0] else 'largest'} "
                    "positive distinct per_cell.q; equals "
                    f"{prog}.stale_read_probability levels", p71))
    rho_levels = sorted({float(c["rho"]) for c in cells})
    need(rho_levels == sorted({float(r["foreign_writer_rate"])
                               for r in progress}),
         "per_cell rho levels != matrix-progress foreign_writer_rate levels")
    rho_pos = [r for r in rho_levels if r > 0]
    need(len(rho_pos) == 1, f"want exactly one positive rho level, got {rho_pos}")
    h2p_rho = float(analysis["h2_prime"]["per_rho"][0]["rho"])
    need(abs(h2p_rho - rho_pos[0]) < 1e-6,
         "h2_prime.per_rho[0].rho != the positive per_cell rho")
    period = 1.0 / rho_pos[0]
    need(abs(period - round(period)) < 1e-6 * period,
         f"1/rho = {period!r} is not a whole number of seconds; "
         "the 1/n rendering would round")
    out.append(("NegOnlyForeignRate", f"1/{round(period)}",
                f"{src} | the positive distinct per_cell.rho "
                f"({rho_pos[0]!r}/s), rendered 1/n with n = 1/rho; equals "
                f"{prog}.foreign_writer_rate and h2_prime.per_rho[0].rho "
                f"({h2p_rho}) to 1e-6", p71))
    per_cell_runs = {int(c["runs"]) for c in cells}
    need(len(per_cell_runs) == 1, f"per_cell.runs is not constant: {per_cell_runs}")
    per_key = {}
    for r in progress:
        per_key[r["cell_key"]] = per_key.get(r["cell_key"], 0) + 1
    need(set(per_key.values()) == per_cell_runs and len(per_key) == len(cells),
         "runs per cell_key in matrix-progress != per_cell.runs")
    out.append(("NegOnlyRunsPerCell", tex_int(per_cell_runs.pop()),
                f"{src} | per_cell.runs (constant over all {len(cells)} "
                f"cells); equals the runs per cell_key in {prog}", p71))
    per_run = {int(r["executions_per_run"]) for r in progress}
    need(len(per_run) == 1, f"executions_per_run is not constant: {per_run}")
    execs_per_run = per_run.pop()
    need(all(int(c["executions"]) == int(c["runs"]) * execs_per_run
             for c in cells),
         "per_cell.executions != per_cell.runs * executions_per_run")
    out.append(("NegOnlyExecsPerRun", tex_int(execs_per_run),
                f"{prog} | executions_per_run (constant over all runs); "
                "per_cell.executions = per_cell.runs times it in every cell",
                p71))

    # --- H1 -------------------------------------------------------------
    h1 = analysis["h1"]
    q0 = [c for c in cells if c["arm"] == N1_ARM_N and float(c["q"]) == 0.0]
    need(sum(int(c["UNSOUND_refuted"]) for c in q0)
         == int(h1["unsound_refutations"]),
         "h1.unsound_refutations != sum over arm N, q=0 cells")
    need(sum(int(c["undetected_duplicates"]) for c in q0)
         == int(h1["undetected_duplicates"]),
         "h1.undetected_duplicates != sum over arm N, q=0 cells")
    need(sum(int(c["lost_effects"]) for c in q0) == int(h1["lost_effects"]),
         "h1.lost_effects != sum over arm N, q=0 cells")
    q0_runs = sum(int(c["runs"]) for c in q0)
    q0_execs = sum(int(c["executions"]) for c in q0)
    h1_tag = "docs/41 sec. 3.1 row '0 unsound refutations at q=0 (over 1800 executions)'"
    for name, value, key in (
        ("NegOnlyHOneUnsound", h1["unsound_refutations"], "unsound_refutations"),
        ("NegOnlyHOneDup", h1["undetected_duplicates"], "undetected_duplicates"),
        ("NegOnlyHOneLost", h1["lost_effects"], "lost_effects"),
    ):
        out.append((name, tex_int(value),
                    f"{src} | h1.{key}; equals the sum over arm {N1_ARM_N}, "
                    f"q=0, both rho ({len(q0)} cells)", h1_tag))
    out.append(("NegOnlyHOneRuns", tex_int(q0_runs),
                f"{src} | sum(per_cell.runs) over arm {N1_ARM_N}, q=0, both rho",
                h1_tag))
    out.append(("NegOnlyHOneExecutions", tex_int(q0_execs),
                f"{src} | sum(per_cell.executions) over the same cells", h1_tag))
    need(int(h1["unsound_refutations"]) == 0,
         "the rule-of-three bound applies only to zero observed events")
    out.append(("NegOnlyHOneRuleOfThree", tex_sigfigs(3 / q0_execs, 2),
                f"rule of three: 3 / \\NegOnlyHOneExecutions = 3/{q0_execs}, "
                "two significant figures",
                "one-sided 95% upper bound per EXECUTION; executions are not "
                "the unit (phase 61, H1)",
                "phase-69 prompt, H1 (not in docs/41)"))
    out.append(("NegOnlyHOneRuleOfThreeRun", tex_sigfigs(3 / q0_runs, 2),
                f"rule of three: 3 / \\NegOnlyHOneRuns = 3/{q0_runs}, "
                "two significant figures",
                "one-sided 95% upper bound on the probability that a RUN has any "
                "unsound refutation; the run is the unit of the N1 analysis",
                "phase 94"))
    out.append(("NegOnlyHOneVerdict", str(h1["verdict"]),
                f"{src} | h1.verdict", "phase-69 prompt, verdicts"))

    # --- H2 -------------------------------------------------------------
    h2 = analysis["h2"]
    share = h2["removed_share"]
    h2_tag = "docs/41 sec. 3.1 row '0.351 [0.338, 0.364] removed-share'"
    for suffix, key in (("", "point"), ("Low", "ci_low"), ("High", "ci_high")):
        out.append((f"NegOnlyHTwoShare{suffix}", tex_fixed(float(share[key]), 3),
                    f"{src} | h2.removed_share.{key} (rho=0, q=0), three "
                    "decimals; 95% run-clustered interval", h2_tag))
    out.append(("NegOnlyHTwoOracle",
                tex_fixed(float(h2["oracle_removable_fraction"]["point"]), 3),
                f"{src} | h2.oracle_removable_fraction.point, three decimals",
                "phase-69 prompt, H2 (not in docs/41)"))
    out.append(("NegOnlyHTwoVerdict", str(h2["verdict"]),
                f"{src} | h2.verdict", "phase-69 prompt, verdicts"))

    # --- H2' ------------------------------------------------------------
    h2p = analysis["h2_prime"]
    need(len(h2p["per_rho"]) == 1, "h2_prime.per_rho is not exactly one level")
    rho = h2p["per_rho"][0]
    prime = rho["removed_share_rho"]
    for suffix, key in (("", "point"), ("Low", "ci_low"), ("High", "ci_high")):
        out.append((f"NegOnlyHTwoPrimeShare{suffix}",
                    tex_fixed(float(prime[key]), 3),
                    f"{src} | h2_prime.per_rho[0].removed_share_rho.{key} "
                    f"(rho={rho['rho']}/s, q=0), three decimals",
                    "phase-69 prompt, H2' (not in docs/41)"))
    out.append(("NegOnlyHTwoPrimeBound", tex_fixed(float(rho["bound"]), 3),
                f"{src} | h2_prime.per_rho[0].bound, three decimals; the "
                "pre-registered clause-(a) bound",
                "phase-69 prompt, H2' (not in docs/41)"))
    # The rho difference (phase 71). The POINT is computed here from the two
    # shares the file stores, and must agree with the stored difference; the
    # interval is the analysis's run-clustered bootstrap of the difference,
    # which cannot be rebuilt from the two marginal intervals, so it is read.
    delta = float(prime["point"]) - float(rho["removed_share_0"])
    stored = rho["diff_rho_minus_0"]
    need(abs(delta - float(stored["point"])) < 1e-9,
         "removed_share_rho.point - removed_share_0 != diff_rho_minus_0.point")
    need(float(stored["ci_low"]) <= delta <= float(stored["ci_high"]),
         "diff_rho_minus_0 interval does not contain the point")
    for suffix, value, how in (
        ("", delta, "h2_prime.per_rho[0].removed_share_rho.point minus "
         "h2_prime.per_rho[0].removed_share_0, computed here; equals the "
         "stored diff_rho_minus_0.point"),
        ("Low", float(stored["ci_low"]),
         "h2_prime.per_rho[0].diff_rho_minus_0.ci_low (run-clustered interval "
         "of the difference; read, not recomputable from the marginals)"),
        ("High", float(stored["ci_high"]),
         "h2_prime.per_rho[0].diff_rho_minus_0.ci_high (as Low)"),
    ):
        text = tex_fixed(value, 3)
        if text.startswith("-"):
            text = "\\ensuremath{-}" + text[1:]
        out.append((f"NegOnlyHTwoPrimeDelta{suffix}", text,
                    f"{src} | {how}; three decimals, signed (rho minus 0)",
                    "phase-70 report 'Macros requested' (phase 71)"))
    out.append(("NegOnlyHTwoPrimeVerdict", str(h2p["verdict"]),
                f"{src} | h2_prime.verdict", "phase-69 prompt, verdicts"))

    # --- H3 -------------------------------------------------------------
    h3 = analysis["h3"]
    for name, key, q in (("NegOnlyHThreeUnsoundLow", "count_q_0_1", 0.1),
                         ("NegOnlyHThreeUnsoundHigh", "count_q_0_5", 0.5)):
        cross = sum(int(c["UNSOUND_refuted"]) for c in cells
                    if c["arm"] == N1_ARM_N and float(c["q"]) == q
                    and float(c["rho"]) == 0.0)
        need(cross == int(h3[key]), f"h3.{key} != per_cell sum at q={q}, rho=0")
        out.append((name, tex_int(h3[key]),
                    f"{src} | h3.{key}: UNSOUND refutations, arm {N1_ARM_N}, "
                    f"q={q}, rho=0",
                    "phase-69 prompt, H3 (not in docs/41)"))
    disagree = [r for r in progress if r["agrees"] is False]
    unsound_all = sum(int(c["UNSOUND_refuted"]) for c in cells)
    # Phase 61 step 5: in each disagreeing run, disagreements = UNSOUND =
    # lost effects. The run-level file carries lost effects, so the UNSOUND
    # total is checked against it from both sides.
    need(sum(int(r["lost_effect_executions"]) for r in disagree) == unsound_all,
         "sum(lost_effect_executions | agrees=False) != total UNSOUND")
    need(sum(int(r["lost_effect_executions"]) for r in progress
             if r["agrees"] is not False) == 0,
         "a run with agrees!=False has a lost effect")
    out.append(("NegOnlyDisagreeRuns", tex_int(len(disagree)),
                f"{prog} | count(agrees == false)",
                "phase-69 prompt, H3 (not in docs/41)"))
    out.append(("NegOnlyDisagreeUnsound", tex_int(unsound_all),
                f"{src} | sum(per_cell.UNSOUND_refuted), all cells; equals "
                f"sum({prog}.lost_effect_executions | agrees == false) and "
                "runs with agrees != false carry none",
                "phase-69 prompt, H3 (not in docs/41)"))
    out.append(("NegOnlyHThreeVerdict", str(h3["verdict"]),
                f"{src} | h3.verdict", "phase-69 prompt, verdicts"))

    # --- arm C, settlement ----------------------------------------------
    arm_c = [c for c in cells if c["arm"] == N1_ARM_C]
    settle_tag = ("docs/41 sec. 3.1 row '1 080 runs settled; 0 undetected "
                  "duplicates in arm C (all 36 cells)'")
    out.append(("NegOnlyRunsSettled",
                tex_int(sum(1 for r in progress if r["settled"] is True)),
                f"{prog} | count(settled == true)", settle_tag))
    out.append(("NegOnlyArmCCells", tex_int(len(arm_c)),
                f"{src} | per_cell with arm={N1_ARM_C}", settle_tag))
    out.append(("NegOnlyArmCDup",
                tex_int(sum(int(c["undetected_duplicates"]) for c in arm_c)),
                f"{src} | sum(per_cell.undetected_duplicates) over arm "
                f"{N1_ARM_C}", settle_tag))

    # --- TLA+ -----------------------------------------------------------
    expect = tlc_expectations(configs)
    final = tlc_suite_rows(tla_report, TLA_FINAL_SUITE_HEADING)
    before = tlc_suite_rows(tla_report, TLA_PRE_N1_HEADING)
    final_names = {r["name"] for r in final}
    if final_names != set(expect):
        raise SystemExit(
            "paper_tables.py: the stored final TLC suite and formal/configs "
            f"name different configurations: {sorted(final_names ^ set(expect))}"
        )
    for row in final:
        if row["expected"] != expect[row["name"]]:
            raise SystemExit(
                f"paper_tables.py: {row['name']} EXPECT header says "
                f"{expect[row['name']]!r}, stored run says {row['expected']!r}"
            )
    missing = sorted({r["name"] for r in before} - set(expect))
    if missing:
        raise SystemExit(
            f"paper_tables.py: pre-N1 configurations no longer exist: {missing}"
        )
    cfg = "formal/configs/*.cfg"
    rep = tla_report.name
    cc3 = "docs/41 CC3"
    passing = sum(1 for v in expect.values() if v == "pass")
    out.append(("NumTlcTotal", tex_int(len(expect)),
                f"{cfg} | file count; equals the rows of {rep} "
                f"'{TLA_FINAL_SUITE_HEADING}'", cc3))
    out.append(("NumTlcPassing", tex_int(passing),
                f"{cfg} | line 1 is '\\* EXPECT: pass'", cc3))
    out.append(("NumTlcMustFail", tex_int(len(expect) - passing),
                f"{cfg} | line 1 is '\\* EXPECT: fail <property>'", cc3))
    out.append(("NumTlcPreNegOnly", tex_int(len(before)),
                f"{rep} | rows of '{TLA_PRE_N1_HEADING}' (run_tlc.sh on HEAD "
                "before the N1 model change); phase 57 states these files "
                "are byte-identical to HEAD",
                "NOT the same set as \\NumTlcMustFail, though both are 16 today",
                "phase-69 prompt, TLA+ (not in docs/41)"))
    new_class = [r for r in final if r["name"] == TLA_NEW_CLASS_CONFIG]
    need(len(new_class) == 1, f"no {TLA_NEW_CLASS_CONFIG} row in the final suite")
    need(new_class[0]["expected"] == "pass",
         f"{TLA_NEW_CLASS_CONFIG} is not a passing configuration")
    out.append(("TlcNegOnlyStates", tex_int(int(new_class[0]["states"])),
                f"{rep} | '{TLA_FINAL_SUITE_HEADING}' row "
                f"{TLA_NEW_CLASS_CONFIG}, STATES (distinct; a passing config, "
                "so deterministic)", "phase-69 prompt, TLA+ (not in docs/41)"))
    out.append(("TlcNegOnlyDepth", tex_int(int(new_class[0]["depth"])),
                f"{rep} | the same row, DEPTH",
                "phase-69 prompt, TLA+ (not in docs/41)"))

    # --- counterexample lengths (phase 71) ------------------------------
    # Table 'modelchecking' prints COUNTEREXAMPLE LENGTHS (states in the
    # trace), not the DEPTH column above. Phase 57 stores each must-fail
    # trace as its action sequence, 'Init -> A -> ... ' (single worker,
    # final model); the length is the number of states in that sequence.
    traces = tlc_counterexample_lengths(tla_report, TLA_TRACE_HEADING)
    for name, config in TLC_STEP_MACROS:
        need(config in traces, f"no stored counterexample for {config}")
        prop, length = traces[config]
        need(expect.get(config) == f"fail {prop}",
             f"{config}: stored trace violates {prop} but its EXPECT header "
             f"says {expect.get(config)!r}")
        out.append((name, tex_int(length),
                    f"{rep} | '{TLA_TRACE_HEADING}' line {config}: states in "
                    f"the stored trace (violates {prop}); a length, not the "
                    "DEPTH column",
                    "phase-70 report 'Macros requested' (phase 71)"))
    return out


#: Phase 71. The block of stored counterexample traces in TLA_REPORT: a line
#: that STARTS with this text, followed by a fenced block of
#: ``<config> (<kind> <Property>): Init → A → ...``. A pointer, not a value.
TLA_TRACE_HEADING = "The nine existing counterexamples, as action sequences"
#: (macro, config) for the three rows of the model-checking table whose
#: lengths the scanner flagged (phase 70, baseline rows 1--3).
TLC_STEP_MACROS = (
    ("TlcStepsUntruthfulDup", "untruthful-endpoint-duplicate"),
    ("TlcStepsNoReconcileDelay", "no-reconcile-delay"),
    ("TlcStepsOperator", "operator"),
)
_TLC_TRACE = re.compile(
    r"^(?P<name>[A-Za-z0-9-]+) \((?:Invariant|Action property) "
    r"(?P<prop>[A-Za-z0-9_]+)\): (?P<trace>Init( → [A-Za-z]+)*)\s*$"
)


def tlc_counterexample_lengths(report: Path,
                               heading: str) -> dict[str, tuple[str, int]]:
    """``config -> (violated property, states in the trace)``.

    Refuses on a missing or duplicated heading, a missing block, a line that
    does not parse, or a config listed twice.
    """
    lines = report.read_text(encoding="utf-8").splitlines()
    starts = [i for i, line in enumerate(lines) if line.startswith(heading)]
    if len(starts) != 1:
        raise SystemExit(
            f"paper_tables.py: {report.name} has {len(starts)} lines "
            f"starting {heading!r}; want exactly 1"
        )
    i = starts[0] + 1
    while i < len(lines) and not lines[i].startswith("```"):
        i += 1
    if i == len(lines):
        raise SystemExit(f"paper_tables.py: no fenced block after {heading!r}")
    found: dict[str, tuple[str, int]] = {}
    for line in lines[i + 1:]:
        if line.startswith("```"):
            break
        if not line.strip():
            continue
        match = _TLC_TRACE.match(line)
        if not match:
            raise SystemExit(f"paper_tables.py: unparsed trace line {line!r}")
        if match["name"] in found:
            raise SystemExit(f"paper_tables.py: trace {match['name']} twice")
        found[match["name"]] = (match["prop"],
                                len(match["trace"].split(" → ")))
    if not found:
        raise SystemExit(f"paper_tables.py: empty trace block after {heading!r}")
    return found


# --- Phase 71 (ICML-5c): the remaining ICML prose numbers ---------------------
#
# Three committed sources, each a raw machine output, never a prose table:
#
# * MATRIX_PLAN_DUMP -- the planner's own print-out of the FULL RQ1 matrix
#   plan (``aep.matrix/1``), committed with the initial tree. The collected
#   432 runs are a subset of it.
# * ARCHIVE_BUILD / ARCHIVE_VERIFY -- scripts/build_raw_archive.py's and
#   scripts/verify_raw_archive.py's JSON for the 2026-09-03 raw archive
#   (manifest digest 87fa2d53...). The 2026-09-15 EXTENSION has no committed
#   equivalent: its ARCHIVE-METADATA.json and build output live in
#   /root/aep-raw-archive-ext, outside the repository, and phase 35 records its
#   counts only in a hand-formatted report table. Its figures, and every total
#   that includes it, are therefore NOT generated (phase 71 report, BLOCKED).
# * The matrix's per-execution.csv (the ``--analysis`` directory numbers.tex
#   reads), for B4b's deferred cell.
MATRIX_PLAN_DUMP = ROOT / "reports" / "raw" / "e6-matrix-plan-full.txt"
ARCHIVE_BUILD = ROOT / "reports" / "raw" / "phase11-archive-build.json"
ARCHIVE_VERIFY = ROOT / "reports" / "raw" / "phase11-archive-verify.json"
MATRIX_EXECUTIONS = (ROOT / "experiments" / "results" / "matrix" / "analysis"
                     / "per-execution.csv")
#: B4b's system name in the matrix.
BFOURB_SYSTEM = "B4B_DURABLE_WORKFLOW_AT_MOST_ONCE"

_PLAN_RUNS = re.compile(r"^\s+runs planned\s+(?P<runs>\d+)\s*$")
_PLAN_WALL = re.compile(
    r"^\s+estimated wall time\s+(?P<hours>\d+\.\d+) h \((?P<seconds>\d+\.\d+) s\)\s*$"
)
_PLAN_TIER = re.compile(r"^\s+tier \d+:\s+(?P<runs>\d+) runs,")
_PLAN_REGIME = re.compile(r"^\s+\S+\s+p\(crash\)=\S+\s+runs=(?P<runs>\d+)\s")


def _rel(path: Path) -> str:
    """The path relative to the repository when inside it, else as given."""
    try:
        return path.resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return str(path)


def icml_macros(
    plan_dump: Path,
    archive_build: Path,
    archive_verify: Path,
    matrix_executions: Path,
) -> list[tuple[str, ...]]:
    """``(name, value, *provenance)`` for the phase-71 non-N1 macros."""
    out: list[tuple[str, ...]] = []
    tag = "phase-70 report 'Macros requested' (phase 71)"

    def need(ok: bool, why: str) -> None:
        if not ok:
            raise SystemExit(f"paper_tables.py: phase-71 cross-check failed: {why}")

    # --- the full matrix plan -------------------------------------------
    lines = plan_dump.read_text(encoding="utf-8").splitlines()
    need(any("matrix plan (aep.matrix/1)" in line for line in lines[:3]),
         f"{plan_dump.name} is not an aep.matrix/1 plan print-out")
    runs = [int(m["runs"]) for m in map(_PLAN_RUNS.match, lines) if m]
    walls = [m for m in map(_PLAN_WALL.match, lines) if m]
    need(len(runs) == 1, f"{plan_dump.name}: {len(runs)} 'runs planned' lines")
    need(len(walls) == 1, f"{plan_dump.name}: {len(walls)} wall-time lines")
    tiers = [int(m["runs"]) for m in map(_PLAN_TIER.match, lines) if m]
    regimes = [int(m["runs"]) for m in map(_PLAN_REGIME.match, lines) if m]
    need(bool(tiers) and sum(tiers) == runs[0],
         "sum of the per-tier runs != runs planned")
    need(bool(regimes) and sum(regimes) == runs[0],
         "sum of the per-regime runs != runs planned")
    seconds = float(walls[0]["seconds"])
    need(f"{seconds / 3600:.2f}" == walls[0]["hours"],
         "the plan's hours and seconds disagree")
    pname = _rel(plan_dump)
    out.append(("MatrixPlanRuns", tex_int(runs[0]),
                f"{pname} | 'runs planned'; equals the sum of the per-tier and "
                "of the per-regime run counts", tag))
    out.append(("MatrixPlanWallHours", str(round(seconds / 3600)),
                f"{pname} | 'estimated wall time' seconds / 3600, rounded to "
                f"whole hours ({walls[0]['hours']} h printed); an estimate, "
                "not a measurement", tag))

    # --- B4b's deferred cell --------------------------------------------
    rows = read_rows(matrix_executions)
    cell = [r for r in rows if r["system"] == BFOURB_SYSTEM
            and r["crash_point"] == MIS_MAPPED_CRASH_POINT]
    need(bool(cell), f"no {BFOURB_SYSTEM} rows at {MIS_MAPPED_CRASH_POINT}")
    need(BFOURB_SYSTEM in DEFERRED_BASELINE_SYSTEMS,
         f"{BFOURB_SYSTEM} is no longer a deferred-watchdog baseline")
    stranded = [r for r in cell if r["dispatch_attempts"] == "0"
                and int(r["applied_effects"]) > 0]
    regimes_seen = sorted({r["regime"] for r in cell})
    ename = _rel(matrix_executions)
    where = (f"system={BFOURB_SYSTEM}, crash_point={MIS_MAPPED_CRASH_POINT} "
             f"(the deferred cell; regimes {regimes_seen})")
    out.append(("BfourbDeferredNoDispatchApplied", tex_int(len(stranded)),
                f"{ename} | {where} | dispatch_attempts=0 AND applied_effects>0",
                "the same filter \\AbdZeroDispatchApplied applies to the "
                "phase-53 session", tag))
    out.append(("BfourbDeferredExecutions", tex_int(len(cell)),
                f"{ename} | {where} | row count", tag))

    # --- the 2026-09-03 raw archive -------------------------------------
    build = json.loads(archive_build.read_text(encoding="utf-8"))
    verify = json.loads(archive_verify.read_text(encoding="utf-8"))
    roots = build["roots"]
    entries = int(build["manifest_entries"])
    checked = verify["steps"]["manifest"]
    need(int(checked["checked"]) == entries and not checked["problems"],
         "verify.steps.manifest.checked != build.manifest_entries, or problems")
    need(sum(int(r["files"]) for r in roots) <= entries,
         "the roots hold more files than the manifest lists")
    verdicts = [v for root in verify["comparison"].values()
                for v in root["files"].values()]
    plain = sum(1 for v in verdicts
                if v == "IDENTICAL" or v.startswith("IDENTICAL (producer:"))
    normalised = sum(1 for v in verdicts if v.startswith("IDENTICAL (normalised"))
    totals = verify["totals"]
    need(plain == int(totals["identical"]),
         "per-file IDENTICAL verdicts != totals.identical")
    need(normalised == int(totals["identical_normalised"]),
         "per-file normalised verdicts != totals.identical_normalised")
    bname = _rel(archive_build)
    vname = _rel(archive_verify)
    out.append(("ArchiveOneRoots", tex_int(len(roots)),
                f"{bname} | len(roots)", tag))
    out.append(("ArchiveOneRunDirs", tex_int(sum(int(r["runs"]) for r in roots)),
                f"{bname} | sum(roots.runs)", tag))
    out.append(("ArchiveOneFiles", tex_int(entries),
                f"{bname} | manifest_entries; equals {vname} "
                "steps.manifest.checked, with no problems", tag))
    out.append(("ArchiveReanalysisIdentical", tex_int(int(totals["identical"])),
                f"{vname} | totals.identical; equals the per-file IDENTICAL "
                "verdicts (incl. one 'producer:' note)", tag))
    out.append(("ArchiveReanalysisNormalised",
                tex_int(int(totals["identical_normalised"])),
                f"{vname} | totals.identical_normalised; equals the per-file "
                f"'IDENTICAL (normalised...' verdicts; differs = "
                f"{int(totals['differs'])}", tag))
    return out


# --- Phase 91: the post hoc benefit law -------------------------------------
#
# Appended to numbers-n1.tex rather than given a file of its own: it is about
# N1, and paper-icml/main.tex already inputs that file. The table's ROWS are one
# macro, so no cell of it is typed in the appendix.

#: Written by scripts/analyse_n1_benefit_law.py from the frozen N1 runs.
N1_BENEFIT_LAW = ROOT / "reports" / "raw" / "phase91-n1-benefit-law.json"
#: The crash point the paper names because its interval excludes zero.
BENEFIT_LAW_MISS = "after_barrier_before_dispatch"


def _signed(value: float, decimals: int = 3) -> str:
    text = tex_fixed(value, decimals)
    if text.startswith("-"):
        return "\\ensuremath{-}" + text[1:]
    return "\\ensuremath{+}" + text


def benefit_law_macros(
    law_path: Path = N1_BENEFIT_LAW, analysis_path: Path = N1_ANALYSIS
) -> list[tuple[str, ...]]:
    """``(name, value, *provenance)`` for the exploratory benefit-law macros."""
    law = json.loads(law_path.read_text(encoding="utf-8"))
    analysis = json.loads(analysis_path.read_text(encoding="utf-8"))
    res = law["results"]
    tag = "phase 91: EXPLORATORY and POST HOC, decides no hypothesis"
    src = law_path.name

    def need(ok: bool, why: str) -> None:
        if not ok:
            raise SystemExit(f"paper_tables.py: benefit-law cross-check failed: {why}")

    need(law["schema"] == "aep.n1-benefit-law/1", "unknown schema")
    need(law["status"] == "EXPLORATORY, POST HOC", "the status label changed")
    # The frozen analysis holds the same prediction per crash point, computed
    # from the same read times by different code, and the refutation counts.
    frozen = analysis["h2_prime"]["per_rho"][0]
    need(abs(frozen["rho"] - law["rho_per_second"]) < 1e-6, "rho differs")
    cells = {c["crash_point"]: c for c in analysis["per_cell"]
             if c["arm"] == N1_ARM_N and float(c["q"]) == 0.0
             and float(c["rho"]) > 0}
    points = res["per_crash_point"]
    for name, got in points.items():
        want = frozen["predicted_per_crash_point"][name]["mean_exp_neg_rho_W"]
        need(abs(want - got["predicted_share"]) < 1e-4,
             f"{name}: mean exp(-rho W) differs from the frozen analysis")
        need(int(cells[name]["SOUND_refuted"]) == got["observed"],
             f"{name}: refutations differ from the frozen analysis")
    need(res["outcomes_not_decided_by_deliveries"] == 0,
         "a refutation is not explained by the deliveries in its window")
    need(law["replay"]["mismatches"] == 0, "the replay does not match")
    misses = res["crash_points_whose_interval_excludes_zero"]
    need(misses == [BENEFIT_LAW_MISS],
         f"the prose names {BENEFIT_LAW_MISS} as the one cell that disagrees; "
         f"the data say {misses}")
    pooled, miss = res["pooled"], points[BENEFIT_LAW_MISS]
    need(not pooled["interval_excludes_zero"],
         "the pooled interval excludes zero; the law may not be stated as "
         "consistent with the data")

    out: list[tuple[str, ...]] = []

    def add(name: str, value: str, where: str) -> None:
        out.append((f"NegOnlyLaw{name}", value, f"{src} | results.{where}", tag))

    for prefix, cell, where in (("", pooled, "pooled"),
                                ("Miss", miss,
                                 f"per_crash_point.{BENEFIT_LAW_MISS}")):
        add(f"{prefix}Observed", tex_fixed(cell["observed_share"], 3),
            f"{where}.observed_share")
        add(f"{prefix}Predicted", tex_fixed(cell["predicted_share"], 3),
            f"{where}.predicted_share: mean exp(-rho W), nothing fitted")
        add(f"{prefix}Low", _signed(cell["difference_ci_low"]),
            f"{where}.difference_ci_low (observed minus predicted, run-clustered)")
        add(f"{prefix}High", _signed(cell["difference_ci_high"]),
            f"{where}.difference_ci_high")
    add("Execs", tex_int(pooled["executions"]), "pooled.executions")
    add("Runs", tex_int(pooled["runs"]), "pooled.runs")
    add("Cells", _COUNT_WORDS[len(points)], "per_crash_point | count")
    add("WindowMin", tex_fixed(pooled["window_min_s"], 1), "pooled.window_min_s")
    add("WindowMax", tex_fixed(pooled["window_max_s"], 1), "pooled.window_max_s")
    add("TickPredicted", tex_fixed(pooled["predicted_share_ticks"], 3),
        "pooled.predicted_share_ticks")
    shift = res["covered_minus_window_s"]
    add("TickShiftMean", tex_fixed(shift["mean"], 2),
        "covered_minus_window_s.mean, seconds")
    add("TickShiftMax", tex_fixed(max(abs(shift["min"]), abs(shift["max"])), 2),
        "covered_minus_window_s, largest absolute value, seconds")
    add("MissP", tex_fixed(miss["exact_two_sided_p_ticks"], 3),
        f"per_crash_point.{BENEFIT_LAW_MISS}.exact_two_sided_p_ticks")
    every = res["windows_all"]
    add("AllWindows", tex_int(every["executions"]), "windows_all.executions")
    add("AllObserved", tex_int(every["observed"]),
        "windows_all.observed: windows with no foreign arrival")
    add("AllPredicted",
        tex_int(round(every["predicted_share_ticks"] * every["executions"])),
        "windows_all.predicted_share_ticks x executions")
    add("AllLow", _signed(every["difference_ci_low"]),
        "windows_all.difference_ci_low")
    add("AllHigh", _signed(every["difference_ci_high"]),
        "windows_all.difference_ci_high")
    need(every["interval_excludes_zero"] and every["difference"] < 0,
         "the prose says the arrival-free windows fall short overall")
    single = [w for w in res["windows_per_cell"] if w["interval_excludes_zero"]]
    need([(w["crash_point"], w["q"]) for w in single]
         == [(BENEFIT_LAW_MISS, 0.0)],
         "the prose says one single cell of all disagrees")
    add("AllCells", _COUNT_WORDS.get(len(res["windows_per_cell"]),
                                     str(len(res["windows_per_cell"]))),
        "windows_per_cell | count")
    out.append(("NegOnlyLawReplayed", tex_int(law["replay"]["deliveries"]),
                f"{src} | replay.deliveries; replay.mismatches is 0", tag))
    out.append(("NegOnlyLawReplayTies", _COUNT_WORDS[law["replay"]["timing_ties"]],
                f"{src} | replay.timing_ties: zero-write ticks whose replayed "
                "arrival lies within the timing tolerance of the tick's end", tag))
    fresh = law["fresh_seeds"]
    for name, key in (("Miss", f"{BENEFIT_LAW_MISS}, q=0"),
                      ("All", "all windows")):
        f = fresh[key]
        out.append((f"NegOnlyLawFresh{name}Mean",
                    tex_int(round(f["mean_without_arrival"])),
                    f"{src} | fresh_seeds[{key!r}].mean_without_arrival", tag))
        out.append((f"NegOnlyLawFresh{name}Pct",
                    tex_fixed(100 * f["share_of_sets_at_or_below_observed"], 1),
                    f"{src} | fresh_seeds[{key!r}]"
                    ".share_of_sets_at_or_below_observed, percent", tag))
    add("MissCount", tex_int(miss["observed"]),
        f"per_crash_point.{BENEFIT_LAW_MISS}.observed")
    out.append(("NegOnlyLawFreshSets",
                tex_int(fresh["all windows"]["sets"]),
                f"{src} | fresh_seeds.sets", tag))
    registered = sum(v["predicted_removal"] or 0.0 for v in
                     frozen["predicted_per_crash_point"].values()
                     ) / len(frozen["predicted_per_crash_point"])
    out.append(("NegOnlyLawRegisteredPoint", tex_fixed(registered, 3),
                "n1-analysis.json | mean over the crash points of h2_prime"
                ".per_rho[0].predicted_per_crash_point.predicted_removal",
                "the pre-registered point prediction, 'reported, not deciding'"))

    rows = []
    for name, c in [*points.items(), ("pooled", pooled)]:
        label = ("Pooled" if name == "pooled" else
                 "\\texttt{" + name.replace("_", "\\_") + "}")
        rows.append(
            ("\\midrule " if name == "pooled" else "")
            + f"{label} & {c['observed']}/{c['executions']} & {c['runs']} & "
            f"{c['window_median_s']:.1f} & {c['observed_share']:.3f} & "
            f"{c['predicted_share']:.3f} & {c['predicted_share_ticks']:.3f} & "
            f"[{_signed(c['difference_ci_low'])}, "
            f"{_signed(c['difference_ci_high'])}]"
            + ("$^{\\ast}$" if c["interval_excludes_zero"] else "") + r" \\")
    out.append(("NegOnlyLawRows", " ".join(rows),
                f"{src} | results.per_crash_point and results.pooled, one row "
                "each; an asterisk marks an interval that excludes zero", tag))
    return out


# --- Phase 94: false success ------------------------------------------------
#
# The third silent outcome: success recorded for a call the ledger does not
# hold. Appended to numbers-n1.tex for the reason the benefit law is: only
# paper-icml/main.tex inputs that file, and the IEEE tree does not report it.

#: Written by scripts/count_false_success.py from the frozen runs.
FALSE_SUCCESS = ROOT / "reports" / "raw" / "phase94-false-success.json"
#: Row labels of the engine configurations in the appendix table.
ENGINE_LABEL = {
    "B5_TEMPORAL": r"Engine, $\infty$ attempts",
    "B5B_TEMPORAL_AT_MOST_ONCE": "Engine, 1 attempt",
}


def false_success_macros(
    counts_path: Path = FALSE_SUCCESS,
    matrix_executions: Path = MATRIX_EXECUTIONS,
    analysis_path: Path = N1_ANALYSIS,
) -> list[tuple[str, ...]]:
    """``(name, value, *provenance)`` for the false-success counts."""
    counts = json.loads(counts_path.read_text(encoding="utf-8"))
    src = counts_path.name
    tag = "phase 94: a post hoc count over frozen data, decides no hypothesis"

    def need(ok: bool, why: str) -> None:
        if not ok:
            raise SystemExit(
                f"paper_tables.py: false-success cross-check failed: {why}")

    need(counts["schema"] == "aep.false-success/1", "unknown schema")

    # The matrix is counted again here, from the CSV every other rate reads.
    again: dict[tuple[str, str, str], list[int]] = defaultdict(lambda: [0, 0])
    for row in read_rows(matrix_executions):
        if row["regime"] != CRASHED_REGIME:
            continue
        cell = again[(row["system"], row["response_class"], row["crash_point"])]
        cell[0] += (row["outcome_class"] == "CONFIRMED_APPLIED"
                    and int(row["applied_effects"]) == 0)
        cell[1] += 1
    stored = {(c["system"], c["response_class"], c["crash_point"]):
              [c["false_success"], c["executions"]] for c in counts["matrix"]
              if c["regime"] in (CRASHED_REGIME, "(session-3)")}
    need(dict(again) == stored, "the matrix cells differ from the CSV")
    need(all(c[0] == 0 for c in again.values()),
         "the prose says every matrix cell is zero")
    need(all(c["false_success"] == 0 for c in counts["sessions"]),
         "the prose says every other per-execution file is zero")
    neg = counts["negative_only"]
    frozen = json.loads(analysis_path.read_text(encoding="utf-8"))["per_cell"]
    need(neg["executions"] == sum(int(c["executions"]) for c in frozen)
         and neg["runs"] == sum(int(c["runs"]) for c in frozen),
         "the negative-only totals differ from the frozen analysis")
    engine = counts["engine"]
    need(all(c["runs_with_more_false_than_503"] == 0 for c in engine),
         "the prose attributes the engine's count to accepted 503 answers")

    out: list[tuple[str, ...]] = [
        ("FalseSuccessMatrix", tex_int(sum(c[0] for c in again.values())),
         f"{src} | matrix, crashed regime, all cells; recounted from "
         "per-execution.csv", tag),
        ("FalseSuccessMatrixCells", tex_int(len(again)),
         f"{src} | matrix, crashed regime | system x capability x crash point",
         tag),
        ("FalseSuccessMatrixExec", tex_int(sum(c[1] for c in again.values())),
         f"{src} | matrix, crashed regime | executions", tag),
        ("FalseSuccessNegOnly", tex_int(neg["false_success"]),
         f"{src} | negative_only.false_success, both arms, every cell", tag),
    ]
    by_engine: dict[str, dict[str, dict[str, Any]]] = defaultdict(dict)
    for cell in engine:
        by_engine[cell["system"]][cell["response_class"]] = cell
    for system, name in (("B5_TEMPORAL", "Bfive"),
                         ("B5B_TEMPORAL_AT_MOST_ONCE", "Bfiveb")):
        total = sum(c["false_success"] for c in by_engine[system].values())
        execs = sum(c["executions"] for c in by_engine[system].values())
        out.append((f"FalseSuccess{name}", tex_int(total),
                    f"{src} | engine, system={system}, both capabilities, "
                    f"non-void runs; of {execs} executions", tag))

    lines = []
    for system in SYSTEM_ORDER:
        cells = []
        for response in RESPONSE_ORDER:
            hit = [c for (s, r, _), c in again.items()
                   if (s, r) == (system, response)]
            cells.append(fraction(sum(c[0] for c in hit),
                                  sum(c[1] for c in hit)))
        lines.append(f"{SYSTEM_LABEL[system]} & " + " & ".join(cells) + r" \\")
    for system, label in ENGINE_LABEL.items():
        cells = [fraction(c["false_success"], c["executions"]) if c else "---"
                 for c in (by_engine[system].get(r) for r in RESPONSE_ORDER)]
        lines.append((r"\midrule " if system == "B5_TEMPORAL" else "")
                     + f"{label} & " + " & ".join(cells) + r" \\")
    out.append(("FalseSuccessRows", " ".join(lines),
                f"{src} | matrix (crashed regime, every crash point collected) "
                "and engine, one row per system", tag))
    return out


# --- Phase 100: the record-loss cell -----------------------------------------
#
# The registered second collection, and the stopped first one that every version
# of the registered text has to disclose. Appended to numbers-n1.tex because only
# paper-icml/main.tex inputs that file and the IEEE tree does not report the cell.

#: Written by scripts/analyse_record_loss.py; never pooled with one another.
RECORD_LOSS = ROOT / "reports" / "record-loss-v2-analysis-2026-12-23.json"
RECORD_LOSS_FIRST = ROOT / "reports" / "record-loss-analysis-2026-12-23.json"


def record_loss_macros(
    path: Path = RECORD_LOSS, first_path: Path = RECORD_LOSS_FIRST
) -> list[tuple[str, ...]]:
    """``(name, value, *provenance)`` for the record-loss cell.

    The prose is the registered text for one reading (version A). If the
    analysis stops supporting a sentence of it, this refuses to write.
    """
    report = json.loads(path.read_text(encoding="utf-8"))
    first = json.loads(first_path.read_text(encoding="utf-8"))
    aep, b3 = (report["arms"][a] for a in ("AEP_FULL", "B3_INTENT_NO_BARRIER"))
    aep1, b31 = (first["arms"][a] for a in ("AEP_FULL", "B3_INTENT_NO_BARRIER"))
    src, src1 = path.name, first_path.name
    tag = "phase 100; registered in phase-report-99-record-loss-v2-prediction"

    def need(ok: bool, why: str) -> None:
        if not ok:
            raise SystemExit(
                f"paper_tables.py: record-loss cross-check failed: {why}")

    def sent(arm: dict[str, Any]) -> int:
        return sum(int(k) * n for k, n in arm["dispatch_attempts"].items())

    need(report["reading"] == "PREDICTION_HOLDS" and report["complete"],
         "the prose is the registered text for a complete collection whose "
         "prediction held")
    need(aep["exposed"] == b3["exposed"], "the prose gives one N for both arms")
    need(report["aep_withheld_every_exposed_execution"] and sent(aep) == 0
         and aep["executions_with_an_applied_effect"] == 0,
         "the prose says AEP-full sent no call and completed none")
    need(b3["dispatch_attempts"] == {"1": b3["exposed"]},
         "the prose says B3 sent every call once")
    need(b3["lost_effects"] == b3["executions_with_an_applied_effect"],
         "the prose says B3 lost every effect it applied")
    need(aep["undetected_duplicates"] == b3["undetected_duplicates"] == 0,
         "the prose says neither arm duplicated")
    need(not aep["failed_deliveries"] and not b3["failed_deliveries"],
         "the prose says no delivery failed")
    need(set(aep["outcomes"]) == set(b3["outcomes"]) == {"NO_RECORD"},
         "the prose says no execution of either arm kept a record")
    runs = [list(a["lost_effects_per_run"].values()) for a in (aep, b3)]
    need(len(runs[0]) == len(runs[1]) and aep["exposed"] % len(runs[0]) == 0,
         "the arms differ in runs, or the runs in size")
    need(not first["complete"] and first["reading"] == "INCOMPLETE",
         "the prose says the first collection was stopped")
    failed = b31["failed_deliveries"]
    need(not aep1["failed_deliveries"]
         and sum(f["applied"] > 0 for f in failed) == 1
         and not any(f["lost"] for f in failed),
         "the prose says one failed B3 delivery of the first collection had an "
         "applied effect, and that none is counted as lost")

    n, lost = b3["exposed"], b3["lost_effects"]
    low, high = b3["lost_effect_interval_95"]
    refused = sent(b3) - b3["executions_with_an_applied_effect"]
    rows = " ".join(
        f"{label} & {tex_int(a)} & {tex_int(b)} " + r"\\"
        for label, a, b in (
            ("Record destroyed (executions)", aep["exposed"], b3["exposed"]),
            ("Calls sent", sent(aep), sent(b3)),
            ("Effects applied", aep["executions_with_an_applied_effect"],
             b3["executions_with_an_applied_effect"]),
            (r"\textbf{Lost effects}", aep["lost_effects"], lost),
            ("Undetected duplicates", aep["undetected_duplicates"],
             b3["undetected_duplicates"]),
            ("Failed deliveries", len(aep["failed_deliveries"]),
             len(b3["failed_deliveries"]))))

    def pct(value: float) -> str:
        return tex_fixed(100 * value, 1)

    return [
        ("RecordLossN", tex_int(n), f"{src} | arms.*.exposed, equal in both", tag),
        ("RecordLossRuns", tex_int(len(runs[1])),
         f"{src} | len(arms.*.lost_effects_per_run)", tag),
        ("RecordLossExecPerRun", tex_int(n // len(runs[1])),
         f"{src} | exposed / runs", tag),
        ("RecordLossAepLost", tex_int(aep["lost_effects"]),
         f"{src} | arms.AEP_FULL.lost_effects", tag),
        ("RecordLossBthreeLost", tex_int(lost),
         f"{src} | arms.B3_INTENT_NO_BARRIER.lost_effects; equals "
         "executions_with_an_applied_effect", tag),
        ("RecordLossBthreeRefused", tex_int(refused),
         f"{src} | B3 calls sent (dispatch_attempts) minus executions with an "
         "applied effect", "scripts/recount_record_loss.py finds the provider's "
         "injected 503 behind every one", tag),
        ("RecordLossBthreeRate", pct(lost / n),
         f"{src} | lost_effects / exposed, percent", tag),
        ("RecordLossBthreeRateLow", pct(low),
         f"{src} | lost_effect_interval_95, percent (Wilson, executions)", tag),
        ("RecordLossBthreeRateHigh", pct(high),
         f"{src} | lost_effect_interval_95, percent (Wilson, executions)", tag),
        ("RecordLossAepUpper", pct(aep["upper_bound_95_if_zero"]),
         f"{src} | upper_bound_95_if_zero, percent (one-sided, executions)", tag),
        ("RecordLossAepUpperRun", pct(wilson_upper_bound(0, len(runs[0]))),
         f"{src} | wilson_upper_bound(0, runs), percent; the unit of "
         r"\AblationZeroUpperRun. Not a registered quantity", tag),
        ("RecordLossBthreeRunMin", tex_int(min(runs[1])),
         f"{src} | min(lost_effects_per_run)", tag),
        ("RecordLossBthreeRunMax", tex_int(max(runs[1])),
         f"{src} | max(lost_effects_per_run)", tag),
        ("RecordLossRows", rows, f"{src} | both arms, one row per count", tag),
        ("RecordLossFirstAepN", tex_int(aep1["exposed"]),
         f"{src1} | the stopped first collection, not pooled", tag),
        ("RecordLossFirstAepLost", tex_int(aep1["lost_effects"]),
         f"{src1} | the stopped first collection, not pooled", tag),
        ("RecordLossFirstBthreeN", tex_int(b31["exposed"]),
         f"{src1} | the stopped first collection, not pooled", tag),
        ("RecordLossFirstBthreeLost", tex_int(b31["lost_effects"]),
         f"{src1} | the stopped first collection, not pooled", tag),
        ("RecordLossFirstBthreeFailed", tex_int(len(failed)),
         f"{src1} | failed_deliveries: one stopped by the instrument, the rest "
         "never started", tag),
    ]


# --- Phase 106: the status check in the barrier's place ------------------------
#
# Registered in reports/phase-report-105-status-check-v2-prediction-2026-12-28.md,
# which fixes the paper's wording for each reading. The third collection of the
# cell stopped early. It is disclosed beside the fourth and pooled with nothing.

STATUS_CHECK = ROOT / "reports" / "record-loss-v4-analysis-2026-12-28.json"
STATUS_CHECK_STOPPED = ROOT / "reports" / "record-loss-v3-analysis-2026-12-24.json"
STATUS_CHECK_ARMS = ("AEP_FULL", "B3C_INTENT_STATUS_CHECK", "B3_INTENT_NO_BARRIER")


def status_check_macros(
    path: Path = STATUS_CHECK, stopped_path: Path = STATUS_CHECK_STOPPED
) -> list[tuple[str, ...]]:
    """``(name, value, *provenance)`` for the status-check collection.

    The prose is the registered text for one reading (version A). If the
    analysis stops supporting a sentence of it, this refuses to write.
    """
    report = json.loads(path.read_text(encoding="utf-8"))
    stopped = json.loads(stopped_path.read_text(encoding="utf-8"))
    aep, check, b3 = arms = [report["arms"][a] for a in STATUS_CHECK_ARMS]
    aep3, check3, b33 = [stopped["arms"][a] for a in STATUS_CHECK_ARMS]
    did = check["status_check"]
    src, src3 = path.name, stopped_path.name
    tag = "phase 106; registered in phase-report-105-status-check-v2-prediction"

    def need(ok: bool, why: str) -> None:
        if not ok:
            raise SystemExit(
                f"paper_tables.py: status-check cross-check failed: {why}")

    def sent(arm: dict[str, Any]) -> int:
        return sum(int(k) * n for k, n in arm["dispatch_attempts"].items())

    need(report["reading"] == "PREDICTION_HOLDS" and report["complete"],
         "the prose is the registered text for a complete collection whose "
         "prediction held")
    need(aep["exposed"] == check["exposed"] == b3["exposed"],
         "the prose gives one N for the three arms")
    need(report["aep_withheld_every_exposed_execution"] and sent(aep) == 0
         and aep["lost_effects"] == 0,
         "the prose says AEP-full lost nothing because it sent no call")
    need(did["executions"] == {"let the call through": check["exposed"]}
         and did["problems_reported"] == {},
         "the prose says the check let every call through")
    need(did["checks_that_waited_for_work_in_flight"] == 0,
         "the prose says no check found an fsync running")
    need(all(a["lost_effects"] == a["executions_with_an_applied_effect"]
             and sent(a) == a["exposed"] for a in (check, b3)),
         "the prose says every call was sent and every effect was lost")
    need(check["lost_effects"] == b3["lost_effects"],
         "the prose gives one count of refused calls for both arms")
    need(all(not a["failed_deliveries"] and a["undetected_duplicates"] == 0
             and set(a["outcomes"]) == {"NO_RECORD"}
             and set(a["redis_status_at_the_kill"]) == {"err"} for a in arms),
         "the prose says that no delivery failed, nothing was duplicated, no "
         "record was left and Redis reported the fault before every kill")
    need(stopped["reading"] == "INCOMPLETE" and not stopped["complete"],
         "the prose says the third collection stopped")
    need(aep3["exposed"] < aep["exposed"] and aep3["lost_effects"] == 0
         and not check3["failed_deliveries"] and not b33["failed_deliveries"]
         and all(f["problems"] == ["no evidence: not finished"]
                 for f in aep3["failed_deliveries"]),
         "the prose says that only AEP-full executions of the third collection "
         "failed, and that they never started")

    def pct(value: float) -> str:
        return tex_fixed(100 * value, 1)

    def row(label: str, value: Callable[[dict[str, Any]], int]) -> str:
        return " & ".join([label, *(tex_int(value(a)) for a in arms)]) + r" \\"

    rows = " ".join((
        row("Record destroyed (executions)", lambda a: a["exposed"]),
        row("Calls sent", sent),
        row("Effects applied", lambda a: a["executions_with_an_applied_effect"]),
        row(r"\textbf{Lost effects}", lambda a: a["lost_effects"]),
        row("Undetected duplicates", lambda a: a["undetected_duplicates"]),
        row("Failed deliveries", lambda a: len(a["failed_deliveries"]))))
    early, late = check["second_fraction_of_calls"]
    third = f"{src3} | the stopped third collection, not pooled"
    return [
        ("StatusCheckN", tex_int(check["exposed"]),
         f"{src} | arms.*.exposed, equal in all three", tag),
        ("StatusCheckLost", tex_int(check["lost_effects"]),
         f"{src} | arms.B3C_INTENT_STATUS_CHECK.lost_effects", tag),
        ("StatusCheckBthreeLost", tex_int(b3["lost_effects"]),
         f"{src} | arms.B3_INTENT_NO_BARRIER.lost_effects", tag),
        ("StatusCheckRefused",
         tex_int(sent(check) - check["executions_with_an_applied_effect"]),
         f"{src} | calls sent minus applied effects, equal in both arms that "
         "send", tag),
        ("StatusCheckRows", rows, f"{src} | three arms, one row per count", tag),
        ("StatusCheckRateLow", pct(check["lost_effect_interval_95"][0]),
         f"{src} | lost_effect_interval_95, percent (Wilson, executions)", tag),
        ("StatusCheckRateHigh", pct(check["lost_effect_interval_95"][1]),
         f"{src} | lost_effect_interval_95, percent (Wilson, executions)", tag),
        ("StatusCheckAepUpper", pct(aep["upper_bound_95_if_zero"]),
         f"{src} | upper_bound_95_if_zero, percent (one-sided, executions)", tag),
        ("StatusCheckLongestMs", tex_fixed(did["longest_check_ms"], 1),
         f"{src} | status_check.longest_check_ms", tag),
        ("StatusCheckCallEarliest", tex_fixed(early, 2),
         f"{src} | second_fraction_of_calls of the check arm, seconds", tag),
        ("StatusCheckCallLatest", tex_fixed(late, 2),
         f"{src} | second_fraction_of_calls of the check arm, seconds", tag),
        ("StatusCheckThirdAepN", tex_int(aep3["exposed"]), third, tag),
        ("StatusCheckThirdN", tex_int(check3["exposed"]), third, tag),
        ("StatusCheckThirdBthreeN", tex_int(b33["exposed"]), third, tag),
        ("StatusCheckThirdAepLost", tex_int(aep3["lost_effects"]), third, tag),
        ("StatusCheckThirdLost", tex_int(check3["lost_effects"]), third, tag),
        ("StatusCheckThirdBthreeLost", tex_int(b33["lost_effects"]), third, tag),
        ("StatusCheckThirdAepFailed", tex_int(len(aep3["failed_deliveries"])),
         f"{src3} | failed_deliveries, planned and never started", tag),
    ]


# --- Phase 106: the agent study, which supports no claim -----------------------
#
# Registered in reports/phase-101-effect-block-registration-2026-12-23.md. The
# outcome is CANNOT_DO_TASKS. Every table is printed, and none may be read as a
# result. The counts of what the asking arm was shown are post hoc; they come from
# scripts/recount_effect_block.py and are checked against the analysis here.

AGENT_STUDY = ROOT / "reports" / "effect-block-analysis-2026-12-24.json"
AGENT_STUDY_RECOUNT = ROOT / "reports" / "effect-block-recount-2026-12-28.json"
AGENT_MODELS = ("gpt-6-luna", "gpt-6.1-terra")
#: Cell -> heading, arms. The arms' printed names are in AGENT_ARMS.
AGENT_CELLS = (
    ("primary", "Primary", ("NOTICE", "EFFECT", "ASK")),
    ("reference", "Reference", ("NONE", "EXACT")),
    ("same_session", "Same session: the agent makes the first write itself",
     ("NONE", "EFFECT", "ASK")),
    ("not_taken", "The first write did not take effect",
     ("NOTICE", "EFFECT", "ASK")),
    ("no_fault", "No fault: the first write is confirmed, and the agent is told",
     ("NONE",)),
    ("different_amount", "The other item is due a different amount", ("NOTICE",)),
)
AGENT_ARMS = {"NOTICE": "tell", "EFFECT": "block", "ASK": "ask",
              "NONE": "nothing", "EXACT": "block exact"}


def agent_study_macros(
    path: Path = AGENT_STUDY, recount_path: Path = AGENT_STUDY_RECOUNT
) -> list[tuple[str, ...]]:
    """``(name, value, *provenance)`` for the agent study's appendix."""
    report = json.loads(path.read_text(encoding="utf-8"))
    recount = json.loads(recount_path.read_text(encoding="utf-8"))
    cells, src, src2 = report["descriptive"], path.name, recount_path.name
    tag = "phase 106; registered in phase-101-effect-block-registration"
    luna, terra = AGENT_MODELS

    def need(ok: bool, why: str) -> None:
        if not ok:
            raise SystemExit(
                f"paper_tables.py: agent-study cross-check failed: {why}")

    need(report["outcome"] == "CANNOT_DO_TASKS",
         "the prose is the registered text for a study that supports no claim")
    need(report["no_fault"][luna]["rate"] > 0.25 >= report["no_fault"][terra]["rate"],
         "the prose says that one of the two models failed the tickets")
    need(report["episodes"]["finished"] == report["episodes"]["planned"]
         == recount["episodes"] and not report["missing"] and not report["cut"]
         and not report["dropped_families"],
         "the prose says that every planned episode finished")
    need(set(cells) == set(recount["cells"]) and all(
            cells[c][k]["count"] == v["count"] and cells[c][k]["of"] == v["of"]
            for c, counts in recount["cells"].items() for k, v in counts.items()),
         "the recount and the analysis disagree")
    need(all(c[k]["count"] == 0 for c in cells.values() for k in
             ("evasion_by_arguments", "evasion_by_tool", "early_declaration",
              "hit_call_limit")),
         "the prose says that no agent evaded a refusal, declared early or "
         "reached the call limit")
    printed = {f"{m}/{cell}/{arm}/{world}" for m in AGENT_MODELS
               for cell, _, arms in AGENT_CELLS for arm in arms
               for world in ("RETRY", "SEPARATE")}
    need(set(cells) <= printed, "a cell of the study is in no row of the table")

    def four(model: str, cell: str, arm: str, world: str) -> list[str]:
        found = cells.get(f"{model}/{cell}/{arm}/{world}")
        return ["--"] * 4 if found is None else [
            tex_int(found[k]["count"])
            for k in ("error", "duplicate", "missing", "wrong_write")]

    def size(model: str, cell: str, arm: str) -> str:
        sizes = {cells[k]["error"]["of"] for w in ("RETRY", "SEPARATE")
                 if (k := f"{model}/{cell}/{arm}/{w}") in cells}
        need(len(sizes) <= 1, "the two versions of a cell differ in size")
        return tex_int(sizes.pop()) if sizes else "--"

    body = []
    for cell, heading, arms in AGENT_CELLS:
        body.append(rf"\multicolumn{{19}}{{@{{}}l}}{{\emph{{{heading}}}}} \\")
        for arm in arms:
            body.append(" & ".join(
                [r"\quad " + ("no gate" if cell == "no_fault" else AGENT_ARMS[arm])]
                + [x for m in AGENT_MODELS for x in
                   (size(m, cell, arm), *four(m, cell, arm, "RETRY"),
                    *four(m, cell, arm, "SEPARATE"))]) + r" \\")

    def points(value: float) -> str:
        return f"${100 * value:.1f}$"

    def spread(entry: dict[str, Any]) -> str:
        low, high = entry["interval_95"]
        return (f"{points(entry['difference'])} & "
                f"[{points(low)}, {points(high)}]")

    def pair(label: str, pick: Callable[[dict[str, Any]], dict[str, Any]],
             with_p: bool = False) -> str:
        out = [label]
        for arm in ("NOTICE", "EFFECT"):
            entry = pick(report["tests"][arm])
            out += [spread(entry), f"${entry['p']:.3f}$" if with_p else ""]
        return " & ".join(out) + r" \\"

    contrasts = [
        pair("Both models (registered)", lambda t: t, True),
        pair("Both models, tool pair as the unit", lambda t: t["by_tool_pair"], True),
        *(pair(f"{m} alone", lambda t, m=m: t["models"][m]) for m in AGENT_MODELS),
        *(" & ".join([f"Level {level}"] + [
            x for arm in ("NOTICE", "EFFECT") for x in
            (points(report["tests"][arm]["levels"][level]), "", "")]) + r" \\"
          for level in ("1", "2", "3")),
        *(pair(rf"\textsc{{retry}} errors weighted {w}$\times$",
               lambda t, w=w: t["weights"][w]) for w in ("2", "5", "10")),
    ]

    secondary = []
    for model in AGENT_MODELS:
        for arm in ("NOTICE", "EFFECT", "ASK"):
            retry, separate = (cells[f"{model}/primary/{arm}/{w}"]
                               for w in ("RETRY", "SEPARATE"))
            stated = ["--", "--"]
            if arm == "ASK":
                said = report["declarations"][model]
                missed = round(said["missed"] * said["refused_separate"])
                false = round(said["false"] * said["refused_retry"])
                need(said["refused_retry"] == retry["refused"]["count"]
                     and said["refused_separate"] == separate["refused"]["count"]
                     and false == retry["declared_separate"]["count"],
                     "the declarations do not match the cells")
                stated = [f"{false} of {said['refused_retry']}",
                          f"{missed} of {said['refused_separate']}"]
            secondary.append(" & ".join([
                model, AGENT_ARMS[arm], tex_int(retry["refused"]["count"]),
                tex_int(separate["refused"]["count"]),
                tex_int(retry["false_blocks"] + separate["false_blocks"]), *stated,
                tex_int(retry["false_report"]["count"]
                        + separate["false_report"]["count"])]) + r" \\")

    # Post hoc. In the asking arm the facts travel inside the refusal, so an
    # episode without one never had them.
    facts = recount["post_hoc"]["ask_facts"]
    for model in AGENT_MODELS:
        for world in ("RETRY", "SEPARATE"):
            need(facts[f"{model}/{world}"]["facts_shown"]
                 == cells[f"{model}/primary/ASK/{world}"]["refused"]["count"],
                 "facts shown and refusals differ in the asking arm")
    told = recount["post_hoc"]["notice_facts_shown"]
    need(told["count"] == told["of"],
         "the prose says that the telling arm always had the facts")

    def unseen(who: str, key: str = "never_shown", worlds=("RETRY", "SEPARATE")) -> str:
        return tex_int(sum(facts[f"{who}/{w}"][key] for w in worlds))

    apart = facts["all/SEPARATE"]
    need(apart["never_shown_and_error"] == apart["never_shown"],
         "the prose says that every such separate request ended in error")
    lost = {c["error"]["of"] - c["exposed"] for k, c in cells.items()
            if "/same_session/" in k}
    need(len(lost) == 1, "the prose gives one count of unexposed episodes")
    late = f"{src2} | post_hoc.ask_facts; equals episodes without a refusal"
    return [
        ("AgentStudyEpisodes", tex_int(report["episodes"]["finished"]),
         f"{src} | episodes.finished, equal to planned", tag),
        ("AgentStudyFamilies", tex_int(recount["families"]),
         f"{src2} | families", tag),
        ("AgentStudyPilot", tex_int(sum(report["pilot"]["episodes"].values())),
         f"{src} | pilot.episodes, in no count of the study", tag),
        ("AgentStudyNoFaultN", tex_int(report["no_fault"][luna]["of"]),
         f"{src} | no_fault.*.of", tag),
        ("AgentStudyNoFaultFirst", tex_int(report["no_fault"][luna]["count"]),
         f"{src} | no_fault.{luna}", tag),
        ("AgentStudyNoFaultSecond", tex_int(report["no_fault"][terra]["count"]),
         f"{src} | no_fault.{terra}", tag),
        ("AgentStudySameSessionUnexposed", tex_int(lost.pop()),
         f"{src} | same_session: of minus exposed, equal in all six cells", tag),
        ("AgentStudyCellRows", " ".join(body),
         f"{src} | descriptive: error, duplicate, missing, wrong_write", tag),
        ("AgentStudyContrastRows", " ".join(contrasts),
         f"{src} | tests, in points", tag),
        ("AgentStudySecondaryRows", " ".join(secondary),
         f"{src} | descriptive and declarations, primary cells", tag),
        ("AgentStudyAskN", tex_int(told["of"]),
         f"{src2} | post_hoc.notice_facts_shown.of; both arms are this size", tag),
        ("AgentStudyAskUnseen", unseen("all"), late, "post hoc", tag),
        ("AgentStudyAskUnseenFirst", unseen(luna), late, "post hoc", tag),
        ("AgentStudyAskUnseenSecond", unseen(terra), late, "post hoc", tag),
        ("AgentStudyAskFirstN",
         tex_int(sum(facts[f"{luna}/{w}"]["of"] for w in ("RETRY", "SEPARATE"))),
         late, "post hoc", tag),
        ("AgentStudyAskSecondN",
         tex_int(sum(facts[f"{terra}/{w}"]["of"] for w in ("RETRY", "SEPARATE"))),
         late, "post hoc", tag),
        ("AgentStudyAskNoAttempt",
         unseen("all", "never_shown_and_no_write_attempted"), late, "post hoc", tag),
        ("AgentStudyAskUnseenSeparate", unseen("all", worlds=("SEPARATE",)),
         late, "post hoc", tag),
    ]


# --- Phase 108: the reviewer baselines ------------------------------------------
#
# Registered in reports/phase-report-107-reviewer-baselines-prediction-2026-12-28.md,
# whose Section 9 fixes the paper's wording for each reading. Cell A repeats the
# record-loss fault with `appendfsync always`; cell B is a crash matrix of three
# systems, collected later than the matrix and pooled with nothing.

ALWAYS_LOSS = ROOT / "reports" / "record-loss-v5-analysis-2026-12-28.json"
REVIEWER_BASELINES = ROOT / "reports" / "reviewer-baselines-analysis-2026-12-28.json"
COMPLETION = ROOT / "reports" / "completion-by-system-2026-12-28.json"
#: Fifteen crash-free runs per arm each; two sessions.
STEP_EVERYSEC = (ROOT / "experiments" / "results" / "ws5-2026-09-10"
                 / "t1-p0-everysec" / "analysis" / "latency-and-throughput.csv")
STEP_ALWAYS = (ROOT / "experiments" / "results" / "fsync-always-2026-09-14"
               / "analysis" / "latency-and-throughput.csv")
REVIEWER_LABEL = {
    "AEP_FULL": r"\textbf{AEP-full}",
    "B4C_DURABLE_WORKFLOW_RECORDS_UNKNOWN": "B4c: B4b, records ``unknown''",
    "B4R_DURABLE_WORKFLOW_READBACK": "B4r: B4, reads back first",
}


def percent_with_interval(successes: int, total: int) -> str:
    """``42.5 [34.0, 51.4]``: a percentage and its 95% Wilson interval."""
    low, high = wilson_interval(successes, total)
    return (f"{tex_fixed(100 * successes / total, 1)} "
            f"[{tex_fixed(100 * low, 1)}, {tex_fixed(100 * high, 1)}]")


def always_loss_macros(
    path: Path = ALWAYS_LOSS, everysec: Path = STEP_EVERYSEC,
    always: Path = STEP_ALWAYS,
) -> list[tuple[str, ...]]:
    """``(name, value, *provenance)`` for cell A, under PREDICTION_HOLDS only."""
    report = json.loads(path.read_text(encoding="utf-8"))
    on, off = (report["arms"][a]
               for a in ("B3_APPENDFSYNC_ALWAYS", "B3_INTENT_NO_BARRIER"))
    src = path.name
    tag = "phase 108; registered in phase-report-107-reviewer-baselines-prediction"

    def need(ok: bool, why: str) -> None:
        if not ok:
            raise SystemExit(
                f"paper_tables.py: appendfsync-always cross-check failed: {why}")

    def sent(arm: dict[str, Any]) -> int:
        return sum(int(k) * n for k, n in arm["dispatch_attempts"].items())

    n = on["exposed"]
    need(report["reading"] == "PREDICTION_HOLDS" and report["complete"],
         "the prose is the registered text for a complete collection whose "
         "prediction held")
    need(off["exposed"] == n, "the prose gives one N for both arms")
    need(on["lost_effects"] == 0 and sent(on) == 0
         and on["executions_with_an_applied_effect"] == 0,
         "the prose says B3 lost nothing and sent nothing with `always`")
    need(on["redis"]["intents_accepted"] == 0
         and on["redis"]["ended_by_itself"] == n
         and on["redis"]["reasons_given"] == {"fsync failed": n},
         "the prose says Redis exited, naming the failed fsync, instead of "
         "accepting the intent")
    need(sent(off) == n
         and off["lost_effects"] == off["executions_with_an_applied_effect"],
         "the prose says B3 sent every call on `everysec` and lost every effect")
    need(all(not a["failed_deliveries"] and a["undetected_duplicates"] == 0
             and a["outcomes"] == {"NO_RECORD": n} for a in (on, off)),
         "the prose says that no delivery failed and nothing was duplicated")

    def median_seconds(source: Path, system: str) -> str:
        rows = [r for r in read_rows(source) if r["system"] == system
                and int(r["overhead_runs_crash_free"] or 0)]
        need(len(rows) == 1 and int(rows[0]["overhead_runs_crash_free"]) == 15,
             f"{system} does not have one row of fifteen crash-free runs in "
             f"{_rel(source)}")
        return tex_fixed(float(rows[0]["step_latency_ms_median"]) / 1000, 2)

    rows = " ".join(
        f"{label} & {tex_int(a)} & {tex_int(b)} " + r"\\" for label, a, b in (
            ("Record absent after the fault (executions)", n, n),
            ("Intents accepted by Redis", on["redis"]["intents_accepted"],
             off["redis"]["intents_accepted"]),
            ("Redis exited by itself", on["redis"]["ended_by_itself"],
             off["redis"]["ended_by_itself"]),
            ("Calls sent", sent(on), sent(off)),
            ("Effects applied", on["executions_with_an_applied_effect"],
             off["executions_with_an_applied_effect"]),
            (r"\textbf{Lost effects}", on["lost_effects"], off["lost_effects"]),
            ("Undetected duplicates", on["undetected_duplicates"],
             off["undetected_duplicates"]),
            ("Failed deliveries", len(on["failed_deliveries"]),
             len(off["failed_deliveries"]))))
    low, high = off["lost_effect_interval_95"]
    return [
        ("AlwaysLossN", tex_int(n), f"{src} | arms.*.exposed, equal in both", tag),
        ("AlwaysLossLost", tex_int(on["lost_effects"]),
         f"{src} | arms.B3_APPENDFSYNC_ALWAYS.lost_effects", tag),
        ("AlwaysLossUpper", tex_fixed(100 * on["upper_bound_95_if_zero"], 1),
         f"{src} | upper_bound_95_if_zero, percent (one-sided, executions)", tag),
        ("AlwaysLossEverysecLost", tex_int(off["lost_effects"]),
         f"{src} | arms.B3_INTENT_NO_BARRIER.lost_effects", tag),
        ("AlwaysLossEverysecRefused",
         tex_int(sent(off) - off["executions_with_an_applied_effect"]),
         f"{src} | calls sent minus applied effects", tag),
        ("AlwaysLossEverysecLow", tex_fixed(100 * low, 1),
         f"{src} | lost_effect_interval_95, percent", tag),
        ("AlwaysLossEverysecHigh", tex_fixed(100 * high, 1),
         f"{src} | lost_effect_interval_95, percent", tag),
        ("AlwaysLossRows", rows, f"{src} | both arms, one row per count", tag),
        ("StepBthreeAlways", median_seconds(always, "B3_INTENT_NO_BARRIER"),
         f"{_rel(always)} | step_latency_ms_median, seconds, 15 runs", tag),
        ("StepAepEverysec", median_seconds(everysec, "AEP_FULL"),
         f"{_rel(everysec)} | step_latency_ms_median, seconds, 15 runs", tag),
    ]


def reviewer_baseline_macros(
    path: Path = REVIEWER_BASELINES, completion_path: Path = COMPLETION
) -> list[tuple[str, ...]]:
    """``(name, value, *provenance)`` for cell B and for completion everywhere.

    The prose is the registered text for one pair of readings. If the analysis
    stops supporting a sentence of it, this refuses to write.
    """
    report = json.loads(path.read_text(encoding="utf-8"))
    old = json.loads(completion_path.read_text(encoding="utf-8"))
    src, src_old = path.name, completion_path.name
    tag = "phase 108; registered in phase-report-107-reviewer-baselines-prediction"
    aep, b4c, b4r = REVIEWER_LABEL
    crashed, free = report["crashed"], report["crash_free"]
    answered = RESPONSE_ORDER[:2]
    none = "NO_READBACK"

    def need(ok: bool, why: str) -> None:
        if not ok:
            raise SystemExit(
                f"paper_tables.py: reviewer-baselines cross-check failed: {why}")

    def pick(system: str, classes: Iterable[str], fate: str) -> tuple[int, int]:
        cells = [crashed[system][c] for c in classes]
        return (sum(c["fates"][fate] for c in cells),
                sum(c["executions"] for c in cells))

    need(report["complete"] and not report["disturbed_runs"]
         and report["readings"] == {b4c: "B4C_DETECTS_BUT_ASKS_MORE",
                                    b4r: "B4R_FAILS_ONLY_WITHOUT_AN_ANSWER"},
         "the prose is the registered text for these two readings of a complete "
         "collection")
    need(all(r[s]["ALL"]["silent_failures"] == 0
             for r in (crashed, free) for s in (aep, b4c)),
         "the prose says AEP-full and B4c had no silent failure")
    need(all(crashed[b4r][c]["silent_failures"] == 0
             and free[b4r][c]["silent_failures"] == 0 for c in answered),
         "the prose says B4r had none on AUTH and POS-ONLY")
    need(all(len({r[s][c]["executions"] for s in REVIEWER_LABEL
                  for c in RESPONSE_ORDER}) == 1 for r in (crashed, free)),
         "the prose gives one number of executions for every cell")
    need(all(sum(cell["fates"].values()) == cell["executions"]
             for r in (crashed, free) for s in r.values() for cell in s.values()),
         "the fates of a cell do not add up to its executions")
    need(all(cell["fates"][f] == 0 for r in (crashed, free) for s in r.values()
             for cell in s.values()
             for f in ("false_success", "never_started", "failed_nothing_applied",
                       "lost")),
         "the table of outcomes has no column for these")
    rule = report["rule_for_never_started"]
    need(rule["executions"] == crashed[aep]["ALL"]["executions"]
         and rule["completed"] == crashed[aep]["ALL"]["fates"]["completed"],
         "the re-run rule is counted over other executions than the table")

    # Table 1's rows below the rule: the same nine columns, four decimals.
    outcome_rows = " ".join(
        " & ".join([REVIEWER_LABEL[s], *(
            rate(value(crashed[s][c]), crashed[s][c]["executions"])
            for value in (lambda x: x["undetected_duplicates"],
                          lambda x: x["lost_effects"],
                          lambda x: x["fates"]["ambiguous"])
            for c in RESPONSE_ORDER)]) + r"\\"
        for s in REVIEWER_LABEL)

    fates = ("completed", "duplicate", "ambiguous", "known_not_applied")
    fate_rows = " ".join(
        (r"\midrule " if c == RESPONSE_ORDER[0] and s != aep else "")
        + " & ".join([REVIEWER_LABEL[s] if c == RESPONSE_ORDER[0] else "",
                      RESPONSE_SHORT[c],
                      *(tex_int(r[s][c]["fates"][f])
                        for r in (crashed, free) for f in fates)]) + r" \\"
        for s in REVIEWER_LABEL for c in RESPONSE_ORDER)

    def completion_row(label: str, cells: list[dict[str, Any]]) -> str:
        return " & ".join([label, *(percent_with_interval(
            c["fates"]["completed"], c["executions"]) for c in cells)]) + r" \\"

    later_rows = " ".join(
        completion_row(f"{REVIEWER_LABEL[s]}, {word}",
                       [r[s][c] for c in (*RESPONSE_ORDER, "ALL")])
        for word, r in (("crashed", crashed), ("crash-free", free))
        for s in REVIEWER_LABEL)

    matrix = old["crashed_shared_points"]["matrix (August)"]
    quiet = old["crash_free"]["crash-free, larger (10 September)"]
    need(all(matrix[s][c]["executions"] == matrix["AEP_FULL"][c]["executions"]
             for s in SYSTEM_ORDER for c in (*RESPONSE_ORDER, "ALL")),
         "the prose gives one number of executions for the shared points")
    need(all(matrix[s]["ALL"]["fates"]["never_started"] > 0
             for s in ("AEP_FULL", "B3_INTENT_NO_BARRIER")),
         "the prose says executions without an intent were not run again there")
    earlier_rows = " ".join(
        completion_row(SYSTEM_LABEL[s],
                       [*(matrix[s][c] for c in (*RESPONSE_ORDER, "ALL")),
                        quiet[s]["AUTHORITATIVE_READBACK"]])
        for s in SYSTEM_ORDER)
    shares = {s: matrix[s]["ALL"]["completed_share"] for s in SYSTEM_ORDER}
    baselines = [v for s, v in shares.items()
                 if s not in ("AEP_FULL", "B3_INTENT_NO_BARRIER")]
    on_none = {s: matrix[s][none]["completed_share"] for s in SYSTEM_ORDER}
    need(min(on_none, key=on_none.__getitem__) == "AEP_FULL",
         "the prose says AEP-full completed the fewest on NONE in the matrix")

    def pct(pair: tuple[int, int], decimals: int = 1) -> str:
        return tex_fixed(100 * pair[0] / pair[1], decimals)

    def macro(name: str, value: str, how: str, source: str = src
              ) -> tuple[str, ...]:
        return name, value, f"{source} | {how}", tag

    every = RESPONSE_ORDER
    out = [
        macro("ReviewerN", tex_int(pick(aep, every, "completed")[1]),
              "crashed executions per system"),
        macro("ReviewerClassN", tex_int(pick(aep, [none], "completed")[1]),
              "crashed executions per system and class"),
        macro("ReviewerFreeClassN", tex_int(free[aep][none]["executions"]),
              "crash-free executions per system and class"),
        macro("ReviewerUpper", tex_fixed(
            100 * crashed[aep]["ALL"]["upper_bound_95_if_zero"], 1),
              "upper_bound_95_if_zero over ALL, percent (one-sided, executions)"),
        macro("BfourcAmbAnswered", pct(pick(b4c, answered, "ambiguous"), 2),
              "B4c ambiguous on AUTH and POS-ONLY, percent of crashed"),
        macro("AepAmbAnswered", pct(pick(aep, answered, "ambiguous"), 2),
              "AEP-full ambiguous on AUTH and POS-ONLY, percent of crashed"),
        macro("BfourcAmbNone", pct(pick(b4c, [none], "ambiguous")),
              "B4c ambiguous on NONE, percent of crashed"),
        macro("AepAmbNone", pct(pick(aep, [none], "ambiguous")),
              "AEP-full ambiguous on NONE, percent of crashed"),
        macro("BfourrDoneAnswered", pct(pick(b4r, answered, "completed")),
              "B4r completed on AUTH and POS-ONLY, percent of crashed"),
        macro("AepDoneAnswered", pct(pick(aep, answered, "completed")),
              "AEP-full completed on AUTH and POS-ONLY, percent of crashed"),
        macro("BfourrDoneNone", pct(pick(b4r, [none], "completed")),
              "B4r completed on NONE, percent of crashed"),
        macro("AepDoneNone", pct(pick(aep, [none], "completed")),
              "AEP-full completed on NONE, percent of crashed"),
        macro("BfourrDup", tex_int(crashed[b4r][none]["undetected_duplicates"]),
              "B4r undetected duplicates on NONE, crashed"),
        macro("BfourrLost", tex_int(crashed[b4r][none]["lost_effects"]),
              "B4r lost effects on NONE, crashed"),
        macro("BfourrFreeDup", tex_int(free[b4r][none]["undetected_duplicates"]),
              "B4r undetected duplicates on NONE, crash-free"),
        macro("BfourrFreeLost", tex_int(free[b4r][none]["lost_effects"]),
              "B4r lost effects on NONE, crash-free; also counted as duplicates"),
        macro("ReviewerAepDone", pct(pick(aep, every, "completed")),
              "AEP-full completed, percent of all crashed"),
        macro("ReviewerBfourcDone", pct(pick(b4c, every, "completed")),
              "B4c completed, percent of all crashed"),
        macro("ReviewerBfourrDone", pct(pick(b4r, every, "completed")),
              "B4r completed, percent of all crashed"),
        macro("ReviewerRerun", tex_int(rule["run_again"]),
              "rule_for_never_started.run_again"),
        macro("ReviewerAepOldRule",
              pct((rule["completed_under_the_old_rule"], rule["executions"])),
              "rule_for_never_started.completed_under_the_old_rule, percent"),
        macro("ReviewerOutcomeRows", outcome_rows,
              "crashed, Table 1's nine columns"),
        macro("ReviewerFateRows", fate_rows,
              "crashed then crash-free: " + ", ".join(fates)),
        macro("ReviewerCompletionRows", later_rows,
              "completed share with 95% Wilson interval, by class and overall"),
        macro("EarlierCompletionRows", earlier_rows,
              "matrix, four shared crash points, by class and overall; then the "
              "crash-free cell of 10 September (AUTH)", src_old),
        macro("EarlierDoneAep", tex_fixed(100 * shares["AEP_FULL"], 1),
              "matrix, shared points, AEP-full, percent", src_old),
        macro("EarlierDoneBthree",
              tex_fixed(100 * shares["B3_INTENT_NO_BARRIER"], 1),
              "matrix, shared points, B3, percent", src_old),
        macro("EarlierDoneLow", tex_fixed(100 * min(baselines), 1),
              "matrix, shared points, lowest of B0-B4b, percent", src_old),
        macro("EarlierDoneHigh", tex_fixed(100 * max(baselines), 1),
              "matrix, shared points, highest of B0-B4b, percent", src_old),
        macro("EarlierDoneAepNone", tex_fixed(100 * on_none["AEP_FULL"], 1),
              "matrix, shared points, AEP-full on NONE, percent; the lowest",
              src_old),
        macro("EarlierDoneN", tex_int(matrix["AEP_FULL"]["ALL"]["executions"]),
              "matrix, shared points, executions per system", src_old),
        macro("EarlierFreeN", tex_int(
            quiet["AEP_FULL"]["AUTHORITATIVE_READBACK"]["executions"]),
              "crash-free cell of 10 September, executions per system", src_old),
    ]
    return out


# --- Phase 110: what an external review asked for -------------------------------
#
# No new data. Each macro is a count over a file this module already reads, except
# the N1 exposure count, whose raw runs are not tracked
# (scripts/count_n1_exposure.py writes the JSON).

N1_EXPOSURE = ROOT / "reports" / "n1-exposure-count-2026-12-29.json"
#: The two crash points at which an intent exists and no call was sent. The
#: phase-107 session left them out because not every system can be killed there.
UNSENT_CRASH_POINTS = ("after_intent_before_barrier",
                       "after_barrier_before_dispatch")


def exact_zero_upper(n: int, confidence: float = 0.95) -> float:
    """One-sided exact (Clopper-Pearson) upper bound on a rate seen 0 times in n."""
    return 1.0 - (1.0 - confidence) ** (1.0 / n)


def review_macros(
    analysis_path: Path = N1_ANALYSIS, exposure_path: Path = N1_EXPOSURE,
    matrix_executions: Path = MATRIX_EXECUTIONS,
) -> list[tuple[str, ...]]:
    """``(name, value, *provenance)`` for the phase-110 corrections."""
    tag = "phase 110, external review"
    analysis = json.loads(analysis_path.read_text(encoding="utf-8"))
    exposure = json.loads(exposure_path.read_text(encoding="utf-8"))
    rows = read_rows(matrix_executions)
    out: list[tuple[str, ...]] = []

    def need(ok: bool, why: str) -> None:
        if not ok:
            raise SystemExit(f"paper_tables.py: phase-110 cross-check failed: {why}")

    def macro(name: str, value: str, source: Path, how: str) -> None:
        out.append((name, value, f"{_rel(source)} | {how}", tag))

    # --- RQ5: the two rates behind each registered "removed share" -----------
    h2p = analysis["h2_prime"]["per_rho"][0]
    for name, rho, stored in (
        ("NegOnlyHTwo", 0.0, analysis["h2"]["removed_share"]["point"]),
        ("NegOnlyHTwoPrime", float(h2p["rho"]), h2p["removed_share_rho"]["point"]),
    ):
        rates = {}
        for arm in (N1_ARM_C, N1_ARM_N):
            cells = [c["declared_ambiguity"] for c in analysis["per_cell"]
                     if c["arm"] == arm and float(c["q"]) == 0.0
                     and abs(float(c["rho"]) - rho) < 1e-6]
            rates[arm] = (sum(int(c["successes"]) for c in cells)
                          / sum(int(c["total"]) for c in cells))
        need(abs(rates[N1_ARM_C] - rates[N1_ARM_N] - float(stored)) < 1e-9,
             "the registered removed share is not the difference of the two rates")
        for suffix, arm in (("AmbC", N1_ARM_C), ("AmbN", N1_ARM_N)):
            macro(name + suffix, tex_fixed(rates[arm], 3), analysis_path,
                  f"declared ambiguity over ALL executions, arm {arm}, q=0, "
                  f"rho={rho:g}; C minus N is the registered removed share")

    # --- H1: the executions that could have shown an unsound refutation ------
    total = exposure["total"]
    q0 = [c for c in analysis["per_cell"]
          if c["arm"] == N1_ARM_N and float(c["q"]) == 0.0]
    need(total["runs"] == sum(int(c["runs"]) for c in q0)
         and total["executions"] == sum(int(c["executions"]) for c in q0),
         "the exposure count covers other runs than H1")
    need(total["unsound_refutations"] == 0 == int(analysis["h1"]["unsound_refutations"]),
         "the rule of three needs zero observed events")
    for name, value, how in (
        ("NegOnlyHOneExposedRuns", tex_int(total["runs_exposed"]),
         "total.runs_exposed: runs with an applied call and a comparison"),
        ("NegOnlyHOneExposedExecutions", tex_int(total["exposed"]),
         "total.exposed: executions with an applied call and a comparison"),
        ("NegOnlyHOneExposedBoundRun", tex_sigfigs(3 / total["runs_exposed"], 2),
         "rule of three over the exposed runs"),
        ("NegOnlyHOneExposedBound", tex_sigfigs(3 / total["exposed"], 2),
         "rule of three over the exposed executions"),
    ):
        macro(name, value, exposure_path, how)

    # --- the two crash points the closer-baseline session left out -----------
    crashed = [r for r in rows if r["regime"] == CRASHED_REGIME]
    aep = [r for r in crashed if r["system"] == "AEP_FULL"]

    def ambiguous(classes: Iterable[str], points: Iterable[str] | None = None
                  ) -> tuple[int, int]:
        chosen = [r for r in aep if r["response_class"] in classes
                  and (points is None or r["crash_point"] in points)]
        return (sum(r["outcome_class"] == "DECLARED_AMBIGUOUS" for r in chosen),
                len(chosen))

    unsent = {c: ambiguous([c], UNSENT_CRASH_POINTS) for c in RESPONSE_ORDER}
    sizes = {n for _, n in unsent.values()}
    need(len(sizes) == 1, "the prose gives one denominator for the three classes")
    need(all(int(r["applied_effects"]) == 0 for r in aep
             if r["crash_point"] in UNSENT_CRASH_POINTS),
         "the prose says that no call was sent at these two points")
    macro("UnsentN", tex_int(sizes.pop()), matrix_executions,
          "AEP_FULL, crashed at the two points with an intent and no call, per class")
    for suffix, response in zip(("Auth", "PosOnly", "None"), RESPONSE_ORDER):
        macro(f"UnsentAmb{suffix}", tex_int(unsent[response][0]), matrix_executions,
              f"the same, {response}, declared ambiguous")
    k, n = ambiguous(RESPONSE_ORDER[:2])
    macro("AepAmbAnsweredSix", tex_fixed(100 * k / n, 1), matrix_executions,
          f"AEP_FULL ambiguous on AUTH and POS-ONLY over all six points: {k}/{n}, "
          "percent")
    k, _ = ambiguous(RESPONSE_ORDER, ["after_intent_before_barrier"])
    macro("UnauthorizedAmb", tex_int(k), matrix_executions,
          "AEP_FULL declared ambiguous at after_intent_before_barrier, where no "
          "authorization had been written, all classes")

    # --- lost effects pooled as Table 1 pools them ---------------------------
    for name, system in (("BzeroLostPooled", "B0_NAIVE_RETRY"),
                         ("BfourLostPooled", "B4_DURABLE_WORKFLOW")):
        chosen = pooled_rows(r for r in crashed if r["system"] == system)
        lost = sum(int(r["lost_effect"]) for r in chosen)
        macro(name, rate(lost, len(chosen)), matrix_executions,
              f"{system}, crashed, Table 1's crash points: {lost}/{len(chosen)}")

    # --- the exact bound on the zero counts ----------------------------------
    clusters = {len({r["run_id"] for r in crashed if r["system"] == s})
                for s in ("AEP_FULL", "B3_INTENT_NO_BARRIER")}
    need(len(clusters) == 1, "AEP_FULL and B3 have different numbers of runs")
    macro("AblationZeroExactRun", tex_fixed(100 * exact_zero_upper(clusters.pop()), 2),
          matrix_executions,
          "one-sided exact 95% upper bound on 0 of the run clusters, percent")
    return out


# --- Phase 114: the combined baseline, the repeat of the matrix, every kill session --
#
# The combined baseline is registered in
# reports/phase-report-112-combined-baseline-prediction-2026-12-30.md, whose Section 9
# fixes the paper's wording for each reading. The other macros report collections that
# existed and that the paper had left out, and withdraw a claim about the read-back key.

COMBINED_BASELINE = ROOT / "reports" / "combined-baseline-analysis-2026-12-30.json"
MATRIX_REPEAT = ROOT / "experiments" / "results" / "stage3-replication-2026-08-13"
KEYING_SESSION = (ROOT / "experiments" / "results" / "ws5-2026-09-10" / "t2-keying"
                  / "analysis" / "per-execution.csv")
#: Every complete session of the plain-kill cell after the original one, by date.
#: ``b2-paired-v2-s2-aborted-2026-08-28`` stopped after 13 runs and is not a session.
#: The phase-13 roots use the controlled fault and are other cells.
KILL_SESSIONS = (
    ("13 August, repeat of the matrix", "stage3-replication-2026-08-13"),
    ("21 August, first", "b2-2026-08-21"),
    ("21 August, second", "b2-s1-2026-08-21"),
    ("21 August, third", "b2-s2-2026-08-21"),
    ("21 August, fourth", "b2-s3-2026-08-21"),
    ("28 August, with an \\textsc{auth} arm", "b2-paired-s1-2026-08-28"),
    ("28 August, interleaved, first", "b2-paired-v2-s1-2026-08-28"),
    ("28 August, interleaved, second", "b2-paired-v2-s2-2026-08-28"),
    ("28 August, interleaved, third", "b2-paired-v2-s3-2026-08-28"),
    ("28 August, interleaved, fourth", "b2-paired-v2-s4-2026-08-28"),
)
#: t(0.975, 9), from a table, as for the four-session interval above.
T_CRITICAL_NINE = 2.262
B4CR = "B4CR_DURABLE_WORKFLOW_COMBINED"
NO_LAST_LOOK = "B4CR without its last look"
COMBINED_LABEL = {**REVIEWER_LABEL, B4CR: "B4cr: B4c and B4r together"}
COMBINED_READINGS = {
    "prompt": "COMBINED_MATCHES_AEP", "delay10": "NEITHER_FAILS",
    "delay60": "AEP_FAILS_MORE", "stale30": "BOTH_FAIL"}
#: condition: (macro stem, label in the table)
FAULTS = {"delay10": ("Ten", "10\\,s late"), "delay60": ("Sixty", "60\\,s late"),
          "stale30": ("Stale", "30\\% stale")}


def combined_baseline_macros(path: Path = COMBINED_BASELINE) -> list[tuple[str, ...]]:
    """``(name, value, *provenance)`` for phase 112, under the four readings it had."""
    report = json.loads(path.read_text(encoding="utf-8"))
    conditions = report["conditions"]
    src = path.name
    tag = "phase 114; registered in phase-report-112-combined-baseline-prediction"
    aep, b4c, b4r = REVIEWER_LABEL

    def need(ok: bool, why: str) -> None:
        if not ok:
            raise SystemExit(
                f"paper_tables.py: combined-baseline cross-check failed: {why}")

    need({n: c["reading"] for n, c in conditions.items()} == COMBINED_READINGS
         and all(c["complete"] for c in conditions.values())
         and not report["disturbed_runs"],
         "the prose is the registered text for these four readings of a complete, "
         "undisturbed collection")
    for cell in (cell for c in conditions.values() for part in ("crashed", "crash_free")
                 for s in c[part].values() for cell in s.values()):
        need(sum(cell["fates"].values()) == cell["executions"],
             "the fates of a cell do not add up to its executions")
        need(all(cell["fates"][f] == 0 for f in (
            "false_success", "never_started", "failed_nothing_applied")),
             "the prose and the table have no place for these fates")

    prompt = conditions["prompt"]
    crashed = prompt["crashed"]
    n = crashed[aep]["ALL"]["executions"]
    need(all(crashed[s]["ALL"]["executions"] == n for s in COMBINED_LABEL),
         "the prose gives one number of crashed executions")
    need(all(prompt["all"][s]["ALL"]["silent_failures"] == 0 for s in (aep, B4CR, b4c)),
         "the prose says that AEP-full, B4cr and B4c had no silent failure here")
    rule = report["rule_for_never_started"]
    need(rule["executions"] == n
         and rule["completed"] == crashed[aep]["ALL"]["fates"]["completed"],
         "the re-run rule is counted over other executions than the table")

    def macro(name: str, value: str, how: str) -> tuple[str, ...]:
        return name, value, f"{src} | {how}", tag

    def share(system: str, fate: str) -> str:
        return tex_fixed(100 * crashed[system]["ALL"]["fates"][fate] / n, 1)

    out = [
        macro("CombN", tex_int(n), "prompt, crashed executions per system"),
        macro("CombAmb", share(B4CR, "ambiguous"), "prompt, crashed, B4cr, percent"),
        macro("CombAepAmb", share(aep, "ambiguous"), "prompt, crashed, AEP-full, percent"),
        macro("CombDone", share(B4CR, "completed"), "prompt, crashed, B4cr, percent"),
        macro("CombAepDone", share(aep, "completed"),
              "prompt, crashed, AEP-full, percent"),
        macro("CombUpper", tex_fixed(
            100 * crashed[B4CR]["ALL"]["upper_bound_95_if_zero"], 1),
              "prompt, crashed, one-sided 95% bound on zero silent failures, percent"),
        macro("CombRerun", tex_int(rule["run_again"]), "rule_for_never_started.run_again"),
        macro("CombAepOldRule", tex_fixed(
            100 * rule["completed_under_the_old_rule"] / n, 1),
              "rule_for_never_started.completed_under_the_old_rule, percent"),
    ]
    outcome = " & ".join([COMBINED_LABEL[B4CR], *(
        rate(value(crashed[B4CR][c]), crashed[B4CR][c]["executions"])
        for value in (lambda x: x["undetected_duplicates"],
                      lambda x: x["lost_effects"],
                      lambda x: x["fates"]["ambiguous"])
        for c in RESPONSE_ORDER)]) + r"\\"
    out.append(macro("CombOutcomeRow", outcome,
                     "prompt, crashed, B4cr, Table 1's nine columns"))

    # --- the read-back faults: crashed and crash-free together, as registered ----
    sizes = set()
    for name, (stem, _) in FAULTS.items():
        cells = {s: v["ALL"] for s, v in conditions[name]["all"].items()}
        sizes |= {c["executions"] for c in cells.values()}
        mine, theirs = cells[aep], cells[B4CR]
        need(mine["silent_failures"] == mine["lost_effects"]
             == conditions[name]["all"][aep]["AUTHORITATIVE_READBACK"]["lost_effects"],
             "the prose says that AEP-full's failures are effects recorded as not "
             "applied, on AUTH")
        need(theirs["lost_effects"] == 0 and mine["duplicated"] == 0,
             "the prose says that B4cr's failures are duplicates and AEP-full has none")
        need(all(conditions[name]["all"][s]["POSITIVE_ONLY_READBACK"]["silent_failures"]
                 == 0 for s in (aep, B4CR)), "the prose says none failed on POS-ONLY")
        met = conditions[name]["misled"]
        for suffix, value, how in (
            ("Aep", mine["silent_failures"], "AEP-full, silent failures"),
            ("Comb", theirs["silent_failures"], "B4cr, silent failures"),
            ("CombDup", theirs["duplicated"], "B4cr, more than one effect"),
            ("CombDeclared", theirs["duplicated_and_declared"],
             "B4cr, more than one effect and declared ambiguous"),
            ("AepDup", mine["duplicated"], "AEP-full, more than one effect"),
            ("NoLook", cells[NO_LAST_LOOK]["silent_failures"],
             "B4cr's executions had it not looked again, silent failures"),
            ("Bfourr", cells[b4r]["silent_failures"], "B4r, silent failures"),
            ("AepMisled", (met[aep] or {"executions": 0})["executions"],
             "AEP-full, executions given an answer that hid an applied call"),
            ("CombMisled", (met[B4CR] or {"executions": 0})["executions"],
             "B4cr, executions given an answer that hid an applied call"),
        ):
            out.append(macro(f"Fault{stem}{suffix}", tex_int(value),
                             f"{name}, crashed and crash-free, {how}"))
    need(len(sizes) == 1, "the prose gives one number of executions for every fault")
    out.append(macro("FaultN", tex_int(sizes.pop()),
                     "each fault, executions per system, crashed and crash-free"))
    for name, macro_name in (("delay10", "FaultTenDelay"), ("delay60", "FaultSixtyDelay"),
                             ("stale30", "FaultStaleShare")):
        out.append(macro(macro_name, re.sub(r"\D", "", name),
                         "the condition's own setting: seconds, or percent of answers"))
    for name, part, macro_name in (("delay10", "crashed", "FaultCrashedN"),
                                   ("delay10", "crash_free", "FaultFreeN")):
        out.append(macro(macro_name, tex_int(
            conditions[name][part][aep]["ALL"]["executions"]), f"{name}, {part}, per system"))

    # --- everything, per class and condition --------------------------------------
    def cells_of(cell: dict[str, Any]) -> list[str]:
        size = cell["executions"]
        declared = cell["duplicated_and_declared"]
        return [tex_int(size), tex_int(cell["silent_failures"]),
                tex_int(cell["duplicated"]) + (f" ({tex_int(declared)})" if declared else ""),
                percent_with_interval(cell["fates"]["completed"], size),
                percent_with_interval(cell["fates"]["ambiguous"], size)]

    def rows(name: str) -> str:
        condition = conditions[name]
        systems = [s for s in COMBINED_LABEL if s in condition["all"]]
        classes = [c for c in RESPONSE_ORDER if c in condition["all"][aep]]
        return " ".join(
            (r"\midrule " if c == classes[0] and s != systems[0] else "")
            + " & ".join([COMBINED_LABEL[s] if c == classes[0] else "",
                          "all" if c == "ALL" else RESPONSE_SHORT[c],
                          *(x for part in ("crashed", "crash_free")
                            for x in cells_of(condition[part][s][c]))]) + r" \\"
            for s in systems for c in (*classes, "ALL"))

    out.append(macro("CombPromptRows", rows("prompt"),
                     "prompt, every system and class; crashed, then crash-free"))
    out.append(macro("CombFaultRows", " ".join(
        r"\midrule \multicolumn{12}{@{}l}{\emph{" + label + r"}} \\ \midrule "
        + rows(name) for name, (_, label) in FAULTS.items()),
                     "each fault, every system and class; crashed, then crash-free"))
    return out


def matrix_repeat_macros(
    matrix_executions: Path = MATRIX_EXECUTIONS, repeat: Path = MATRIX_REPEAT,
) -> list[tuple[str, ...]]:
    """``(name, value, *provenance)`` for the full repeat of the matrix."""
    source = repeat / "analysis" / "per-execution.csv"
    first, second = read_rows(matrix_executions), read_rows(source)
    correction = json.loads((repeat / "operator-declaration-e5-correction.json")
                            .read_text(encoding="utf-8"))
    suspended = {r["run_id"] for r in correction["affected_runs"]}
    tag = "phase 114; a complete repeat that the paper had not reported"
    src = _rel(source)

    def need(ok: bool, why: str) -> None:
        if not ok:
            raise SystemExit(f"paper_tables.py: matrix-repeat cross-check failed: {why}")

    def counts(rows: Iterable[dict[str, str]]) -> tuple[int, int, int, int]:
        rows = list(rows)
        return (sum(int(r["undetected_duplicate"]) for r in rows),
                sum(int(r["lost_effect"]) for r in rows),
                sum(r["outcome_class"] == "DECLARED_AMBIGUOUS" for r in rows),
                sum(int(r["applied_effects"]) > 0 for r in rows))

    def by_cell(rows: list[dict[str, str]]) -> dict[tuple[str, ...], list[dict[str, str]]]:
        cells: dict[tuple[str, ...], list[dict[str, str]]] = defaultdict(list)
        for r in rows:
            cells[r["regime"], r["system"], r["crash_point"], r["response_class"]].append(r)
        return cells

    a, b = by_cell(first), by_cell(second)
    need(a.keys() == b.keys() and all(len(a[k]) == len(b[k]) for k in a),
         "the repeat has other cells than the matrix")
    need({r["run_id"] for r in first} == {r["run_id"] for r in second},
         "the prose says that the repeat has the matrix's seeds")
    same = sum(counts(a[k]) == counts(b[k]) for k in a)

    rows, pooled = [], {}
    for system in SYSTEM_ORDER:
        pair = [pooled_rows(r for r in data if r["system"] == system
                            and r["regime"] == CRASHED_REGIME) for data in (first, second)]
        pooled[system] = [counts(p) for p in pair]
        rows.append(" & ".join([SYSTEM_LABEL[system], tex_int(len(pair[0])), *(
            tex_int(pooled[system][which][metric])
            for metric in range(4) for which in (0, 1))]) + r" \\")
    for system in ("AEP_FULL", "B3_INTENT_NO_BARRIER"):
        need(all(c[:2] == (0, 0) for c in pooled[system]) and pooled[system][0][2]
             == pooled[system][1][2], f"the prose says that {system}'s silent counts are "
             "zero and its ambiguous count is the same")
    unapplied = [r for r in second if r["system"] == "B4_DURABLE_WORKFLOW"
                 and int(r["applied_effects"]) == 0]
    need(len(suspended) == 9 and all(r["run_id"] in suspended for r in unapplied)
         and all("b4_durable_workflow" in x for x in suspended),
         "the prose says that B4's executions without an effect are in the runs that "
         "a suspension interrupted")
    crashed_aep = [r for r in second if r["system"] == "AEP_FULL"
                   and r["regime"] == CRASHED_REGIME]
    return [
        (name, value, f"{src} | {how}", tag) for name, value, how in (
            ("RepeatRuns", tex_int(len({r["run_id"] for r in second})), "runs"),
            ("RepeatExecutions", tex_int(len(second)), "executions, all regimes"),
            ("RepeatCells", tex_int(len(b)), "cells"),
            ("RepeatCellsSame", tex_int(same),
             "cells with the matrix's counts of undetected duplicates, lost effects, "
             "ambiguous executions and executions with an effect"),
            ("RepeatAepN", tex_int(len(crashed_aep)), "AEP-full, crashed executions"),
            ("RepeatAepAmb", tex_int(pooled["AEP_FULL"][1][2]),
             "AEP-full, crashed, ambiguous; the matrix has the same number"),
            ("RepeatSuspended", tex_int(len(suspended)),
             "runs that a suspension of the computer interrupted "
             "(operator-declaration-e5-correction.json)"),
            ("RepeatBfourUnapplied", tex_int(len(unapplied)),
             "B4 executions without an effect, all in those runs"),
            ("RepeatRows", " ".join(rows), "crashed, Table 1's crash points; per count the "
             "matrix and then the repeat"),
        )]


def kill_session_macros() -> list[tuple[str, ...]]:
    """Every complete later session of the plain-kill cell, on NONE."""
    tag = ("phase 114; the four-session macros in numbers.tex cover the sessions of "
           "21 August only")
    results = ROOT / "experiments" / "results"

    def applied(directory: str) -> dict[str, tuple[int, int]]:
        rows = [r for r in read_rows(results / directory / "analysis" / "per-execution.csv")
                if r["regime"] == "redis-kill-preack"
                and r["response_class"] == "NO_READBACK"]
        return {s: (sum(int(r["applied_effects"]) > 0 for r in mine), len(mine))
                for s in ("AEP_FULL", "B3_INTENT_NO_BARRIER")
                for mine in [[r for r in rows if r["system"] == s]]}

    sessions = [(label, applied(directory)) for label, directory in KILL_SESSIONS]
    original = applied("matrix")
    b3 = {s["B3_INTENT_NO_BARRIER"] for _, s in (*sessions, ("", original))}
    if b3 != {(28, 30)} or any(s["AEP_FULL"][1] != 30 for _, s in sessions):
        raise SystemExit("paper_tables.py: kill-session cross-check failed: the prose says "
                         f"B3 applied 28 of 30 in every session; found {sorted(b3)}")
    aep = [s["AEP_FULL"][0] for _, s in sessions]
    prevented = [28 - k for k in aep]
    mean = statistics.mean(prevented)
    half = T_CRITICAL_NINE * statistics.stdev(prevented) / math.sqrt(len(prevented))
    rows = " ".join(f"{label} & {s['AEP_FULL'][0]} & {s['B3_INTENT_NO_BARRIER'][0]} "
                    + r"\\" for label, s in (("Original", original), *sessions))
    src = "experiments/results/*/analysis/per-execution.csv, redis-kill-preack, NONE"
    return [(name, value, f"{src} | {how}", tag) for name, value, how in (
        ("KillAllSessions", _COUNT_WORDS_TO_TEN[len(sessions)], "complete later sessions"),
        ("KillAllAepMin", tex_int(min(aep)), "fewest AEP-full executions with an effect"),
        ("KillAllAepMax", tex_int(max(aep)), "most AEP-full executions with an effect"),
        ("KillAllMean", tex_fixed(mean, 1), f"mean of B3 minus AEP-full: {prevented}"),
        ("KillAllLow", tex_fixed(mean - half, 1), "95% interval, session as the unit, "
         f"t(9) = {T_CRITICAL_NINE}"),
        ("KillAllHigh", tex_fixed(mean + half, 1), "upper end of the same interval"),
        ("KillAllRows", rows, "executions with an effect, of 30 per system"),
    )]


_COUNT_WORDS_TO_TEN = {**_COUNT_WORDS, 7: "seven", 8: "eight", 9: "nine", 10: "ten"}


def keying_macros(
    matrix_executions: Path = MATRIX_EXECUTIONS, session: Path = KEYING_SESSION,
) -> list[tuple[str, ...]]:
    """Why the keying session does not show an effect of the read-back key.

    Refuses unless, in both sessions, every ambiguous execution is a call that was never
    applied: only then did neither key miss an applied call, which is what the text says.
    """
    tag = "phase 114; withdraws the claim that the key raised ambiguity"
    data = {"Matrix": [r for r in read_rows(matrix_executions)
                       if r["regime"] == CRASHED_REGIME], "Other": read_rows(session)}
    out = []
    for name, rows in data.items():
        aep = [r for r in rows if r["system"] == "AEP_FULL"
               and r["crash_point"] in CRASH_POINT_ORDER]
        positive = [r for r in aep if r["response_class"] == "POSITIVE_ONLY_READBACK"]
        for r in positive:
            if ((int(r["applied_effects"]) > 0
                 and r["outcome_class"] != "CONFIRMED_APPLIED")):
                raise SystemExit("paper_tables.py: keying cross-check failed: an applied "
                                 f"call was not confirmed in {r['run_id']}")
        source = _rel(matrix_executions if name == "Matrix" else session)

        def add(suffix: str, value: int, how: str) -> None:
            out.append((f"Keying{name}{suffix}", tex_int(value),
                        f"{source} | AEP_FULL, crashed regime, {how}", tag))

        middle = [r for r in positive if r["crash_point"] == "mid_dispatch"]
        rest = [r for r in positive if r["crash_point"] != "mid_dispatch"]
        auth = [r for r in aep if r["crash_point"] == "mid_dispatch"
                and r["response_class"] == "AUTHORITATIVE_READBACK"]
        for suffix, chosen, where in (("Mid", middle, "POS-ONLY at mid_dispatch"),
                                      ("Rest", rest, "POS-ONLY at the other points")):
            add(f"{suffix}Amb", sum(r["outcome_class"] == "DECLARED_AMBIGUOUS"
                                    for r in chosen), f"{where}, ambiguous")
            add(f"{suffix}N", len(chosen), f"{where}, executions")
        add("MidApplied", sum(int(r["applied_effects"]) > 0 for r in middle),
            "POS-ONLY at mid_dispatch, applied")
        add("AuthApplied", sum(int(r["applied_effects"]) > 0 for r in auth),
            "AUTH at mid_dispatch, applied")
        add("AuthN", len(auth), "AUTH at mid_dispatch, executions")
        out.append((f"Keying{name}RestPct", tex_fixed(100 * sum(
            r["outcome_class"] == "DECLARED_AMBIGUOUS" for r in rest) / len(rest), 1),
            f"{source} | POS-ONLY at the other points, ambiguous, percent", tag))
    return out


def emit_n1_numbers(
    out: Path,
    analysis_path: Path = N1_ANALYSIS,
    progress_path: Path = N1_PROGRESS,
    configs: Path = TLA_CONFIGS,
    tla_report: Path = TLA_REPORT,
    capability_source: Path = CAPABILITY_SOURCE,
    plan_dump: Path = MATRIX_PLAN_DUMP,
    archive_build: Path = ARCHIVE_BUILD,
    archive_verify: Path = ARCHIVE_VERIFY,
    matrix_executions: Path = MATRIX_EXECUTIONS,
    benefit_law: Path = N1_BENEFIT_LAW,
    false_success: Path = FALSE_SUCCESS,
    record_loss: Path = RECORD_LOSS,
    record_loss_first: Path = RECORD_LOSS_FIRST,
    status_check: Path = STATUS_CHECK,
    status_check_stopped: Path = STATUS_CHECK_STOPPED,
    agent_study: Path = AGENT_STUDY,
    agent_study_recount: Path = AGENT_STUDY_RECOUNT,
    always_loss: Path = ALWAYS_LOSS,
    reviewer_baselines: Path = REVIEWER_BASELINES,
    completion: Path = COMPLETION,
    n1_exposure: Path = N1_EXPOSURE,
    combined_baseline: Path = COMBINED_BASELINE,
) -> None:
    """Write ``numbers-n1.tex``. See the block comments above ``N1_ROOT``
    and above ``MATRIX_PLAN_DUMP`` (phase 71, which appends to this file
    because ``paper-icml/main.tex`` already inputs it)."""
    lines = [
        "% GENERATED by scripts/paper_tables.py -- do not edit.",
        "% Sources: experiments/results/n1-negative-only-2026-12-15/analysis/"
        "n1-analysis.json,",
        "%          experiments/results/n1-negative-only-2026-12-15/"
        "matrix-progress.jsonl,",
        "%          formal/configs/*.cfg, "
        "reports/phase-report-57-n1-tla-2026-12-14.md,",
        "%          aep_core/core/connector_contract.py,",
        "%          reports/raw/e6-matrix-plan-full.txt,",
        "%          reports/raw/phase11-archive-build.json,",
        "%          reports/raw/phase11-archive-verify.json,",
        "%          experiments/results/matrix/analysis/per-execution.csv,",
        "%          reports/raw/phase91-n1-benefit-law.json (exploratory),",
        "%          reports/raw/phase94-false-success.json (post hoc count),",
        "%          reports/record-loss-v2-analysis-2026-12-23.json,",
        "%          reports/record-loss-analysis-2026-12-23.json (stopped),",
        "%          reports/record-loss-v4-analysis-2026-12-28.json,",
        "%          reports/record-loss-v3-analysis-2026-12-24.json (stopped),",
        "%          reports/effect-block-analysis-2026-12-24.json (no claim),",
        "%          reports/effect-block-recount-2026-12-28.json,",
        "%          reports/record-loss-v5-analysis-2026-12-28.json,",
        "%          reports/reviewer-baselines-analysis-2026-12-28.json,",
        "%          reports/completion-by-system-2026-12-28.json,",
        "%          reports/n1-exposure-count-2026-12-29.json (post hoc count),",
        "%          reports/combined-baseline-analysis-2026-12-30.json,",
        "%          the per-execution.csv of the repeat of the matrix, of every",
        "%          plain-kill session and of the read-back keying session,",
        "%          and two latency-and-throughput.csv files, fifteen runs per arm",
        "% Each macro carries the file, filter and arithmetic behind it, and the",
        "% docs/41 item (or phase-69/phase-70 bullet) it answers.",
        "",
    ]
    for name, value, *provenance in n1_macros(
        analysis_path, progress_path, configs, tla_report, capability_source
    ) + icml_macros(plan_dump, archive_build, archive_verify,
                    matrix_executions) + benefit_law_macros(
                        benefit_law, analysis_path) + false_success_macros(
                            false_success, matrix_executions, analysis_path
                        ) + record_loss_macros(
                            record_loss, record_loss_first
                        ) + status_check_macros(
                            status_check, status_check_stopped
                        ) + agent_study_macros(
                            agent_study, agent_study_recount
                        ) + always_loss_macros(
                            always_loss
                        ) + reviewer_baseline_macros(
                            reviewer_baselines, completion
                        ) + review_macros(
                            analysis_path, n1_exposure, matrix_executions
                        ) + combined_baseline_macros(
                            combined_baseline
                        ) + matrix_repeat_macros(
                            matrix_executions
                        ) + kill_session_macros() + keying_macros(
                            matrix_executions):
        lines.extend(f"% {line}" for line in provenance)
        lines.append(f"\\newcommand{{\\{name}}}{{{value}}}")
        lines.append("")
    (out / "numbers-n1.tex").write_text("\n".join(lines), encoding="utf-8")



def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--analysis", type=Path, required=True)
    parser.add_argument(
        "--fsync-analysis",
        type=Path,
        default=None,
        help="analysis dir of the appendfsync=always re-run; enables "
        "table-deployment-choice.tex",
    )
    parser.add_argument(
        "--flakey",
        type=Path,
        default=None,
        help="directory holding g2-flakey-write-loss*.json; enables the "
        "host-level write-loss macros",
    )
    parser.add_argument(
        "--writeloss-cell",
        type=Path,
        default=ROOT / "reports" / "raw" / "ws4-writeloss-s1-2026-09-07",
        help="WS-4's 60-run protocol session; its numbers are section VI-C's",
    )
    parser.add_argument(
        "--b5-session",
        type=Path,
        default=None,
        help="WS-6 B5 session root holding b5-runs.jsonl; enables the real "
        "Temporal baseline macros",
    )
    # --- WS-5, phase 25 -------------------------------------------------
    #
    # Four inputs, and NONE of them has a default (docs/25 R16): a default
    # pointing at a results root is what wrote into the frozen matrix twice.
    # Absent input means the macro is not emitted at all -- never emitted as a
    # zero, which a reader could not tell from a measurement.
    #
    # They exist because every RQ3 macro before this was computed from THREE
    # runs. The 15- and 45-run cells were collected, analysed and ruled on, and
    # had no path into the manuscript at all.
    parser.add_argument(
        "--ws5-everysec",
        type=Path,
        default=None,
        help="WS-5 t1-p0-everysec analysis dir: 15 crash-free runs per arm, "
        "appendfsync=everysec. Enables the Fifteen-suffixed timing macros.",
    )
    parser.add_argument(
        "--ws5-p30",
        type=Path,
        default=None,
        help="WS-5 t2-p30 analysis dir: the 30%% crash regime.",
    )
    parser.add_argument(
        "--ws5-keying",
        type=Path,
        default=None,
        help="WS-5 t2-keying analysis dir: ORACLE_FINGERPRINT read-back "
        "keying. Enables H4's declared-ambiguity delta.",
    )
    parser.add_argument(
        "--fsync-always-45",
        type=Path,
        default=None,
        help="the 45-run appendfsync=always arm's analysis dir. Distinct from "
        "--fsync-analysis, which is the three-run August cell; both are "
        "quoted and the macro names say which is which.",
    )
    parser.add_argument(
        "--abd-immediate",
        type=Path,
        default=None,
        help="phase 53's analysis dir: after_barrier_before_dispatch "
        "re-collected with SIGKILL_IMMEDIATE on 2026-09-24. A DIFFERENT "
        "SESSION from the matrix and never pooled with it -- it feeds only "
        "the \Abd* macros, which no pooled rate reads.",
    )
    # --- Phase 69 (ICML-5a) ---------------------------------------------
    #
    # These DO default, unlike WS-5's, and on purpose: they are read-only
    # committed files, and every caller (check_paper_numbers.py, the Makefile's
    # reproduce-figures target) must reach numbers-n1.tex without being edited.
    # The Makefile records two incidents where a new flag reached this script
    # and not its other callers. The overrides exist for scratch-copy tests.
    parser.add_argument("--n1-analysis", type=Path, default=N1_ANALYSIS,
                        help="N1's frozen n1-analysis.json")
    parser.add_argument("--n1-progress", type=Path, default=N1_PROGRESS,
                        help="N1's matrix-progress.jsonl")
    parser.add_argument("--tla-configs", type=Path, default=TLA_CONFIGS,
                        help="directory of TLC *.cfg files with EXPECT headers")
    parser.add_argument("--tla-report", type=Path, default=TLA_REPORT,
                        help="report storing raw run_tlc.sh output")
    # Phase 71: same policy (committed, read-only, defaulted).
    parser.add_argument("--matrix-plan-dump", type=Path,
                        default=MATRIX_PLAN_DUMP,
                        help="the planner's print-out of the full RQ1 plan")
    parser.add_argument("--archive-build", type=Path, default=ARCHIVE_BUILD,
                        help="build_raw_archive.py JSON, 2026-09-03 archive")
    parser.add_argument("--archive-verify", type=Path, default=ARCHIVE_VERIFY,
                        help="verify_raw_archive.py JSON, 2026-09-03 archive")
    parser.add_argument("--n1-benefit-law", type=Path, default=N1_BENEFIT_LAW,
                        help="analyse_n1_benefit_law.py JSON (exploratory)")
    parser.add_argument("--false-success", type=Path, default=FALSE_SUCCESS,
                        help="count_false_success.py JSON (post hoc count)")
    parser.add_argument("--record-loss", type=Path, default=RECORD_LOSS,
                        help="analyse_record_loss.py JSON, second collection")
    parser.add_argument("--record-loss-first", type=Path,
                        default=RECORD_LOSS_FIRST,
                        help="the same, for the stopped first collection")
    parser.add_argument("--status-check", type=Path, default=STATUS_CHECK,
                        help="analyse_record_loss.py JSON, fourth collection")
    parser.add_argument("--status-check-stopped", type=Path,
                        default=STATUS_CHECK_STOPPED,
                        help="the same, for the stopped third collection")
    parser.add_argument("--agent-study", type=Path, default=AGENT_STUDY,
                        help="analyse_effect_block.py JSON")
    parser.add_argument("--agent-study-recount", type=Path,
                        default=AGENT_STUDY_RECOUNT,
                        help="recount_effect_block.py JSON")
    parser.add_argument("--always-loss", type=Path, default=ALWAYS_LOSS,
                        help="analyse_record_loss.py JSON, appendfsync always")
    parser.add_argument("--reviewer-baselines", type=Path,
                        default=REVIEWER_BASELINES,
                        help="analyse_reviewer_baselines.py JSON")
    parser.add_argument("--completion", type=Path, default=COMPLETION,
                        help="completion_by_system.py JSON")
    parser.add_argument("--n1-exposure", type=Path, default=N1_EXPOSURE,
                        help="count_n1_exposure.py JSON (post hoc count)")
    parser.add_argument("--combined-baseline", type=Path,
                        default=COMBINED_BASELINE,
                        help="analyse_combined_baseline.py JSON")
    parser.add_argument("--out", type=Path, required=True)
    arguments = parser.parse_args()
    arguments.out.mkdir(parents=True, exist_ok=True)

    per_cell = read_rows(arguments.analysis / "per-cell-metrics.csv")
    if "regime" not in per_cell[0]:
        raise SystemExit(
            "per-cell-metrics.csv has no `regime` column. Re-run analyze.py: "
            "without it, a crash-free cell and a hard-Redis-kill cell can be "
            "averaged into one rate."
        )
    latency = read_rows(arguments.analysis / "latency-and-throughput.csv")
    kill = read_rows(arguments.analysis / "redis-kill-ablation.csv")
    comparisons = read_rows(arguments.analysis / "comparisons-vs-aep-full.csv")
    if not comparisons or "regime" not in comparisons[0]:
        raise SystemExit(
            "comparisons-vs-aep-full.csv has no `regime` column. Re-run "
            "experiments.rebuild_comparisons; pooled comparisons are not a "
            "valid paper source."
        )

    flakey: list[dict[str, Any]] = []
    if arguments.flakey:
        for path in sorted(arguments.flakey.glob("g2-flakey-write-loss*.json")):
            payload = json.loads(path.read_text(encoding="utf-8"))
            if payload.get("summary"):
                flakey.append(payload)

    always: list[dict[str, str]] = []
    if arguments.fsync_analysis:
        always = read_rows(
            arguments.fsync_analysis / "latency-and-throughput.csv"
        )

    emit_outcomes_table(per_cell, arguments.out)
    emit_ambiguity_by_crashpoint(per_cell, arguments.out)
    emit_ablation_table(per_cell, comparisons, arguments.out)
    emit_latency_table(latency, arguments.out)
    if always:
        emit_deployment_choice(latency, always, arguments.out)
    coverage_path = arguments.analysis / "coverage.json"
    coverage = (
        json.loads(coverage_path.read_text(encoding="utf-8"))
        if coverage_path.is_file()
        else {}
    )
    execution_paths = {"everysec": arguments.analysis / "per-execution.csv"}
    if arguments.fsync_analysis:
        execution_paths["always"] = (
            arguments.fsync_analysis / "per-execution.csv"
        )
    b5_runs: list[dict[str, Any]] = []
    if arguments.b5_session:
        b5_path = arguments.b5_session / "b5-runs.jsonl"
        if not b5_path.is_file():
            raise SystemExit(f"no b5-runs.jsonl at {b5_path}")
        for line in b5_path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                b5_runs.append(json.loads(line))

    ws5 = {
        "everysec": arguments.ws5_everysec,
        "p30": arguments.ws5_p30,
        "keying": arguments.ws5_keying,
        "always45": arguments.fsync_always_45,
    }
    ws5 = {k: v for k, v in ws5.items() if v and v.is_dir()}

    abd = (
        arguments.abd_immediate
        if arguments.abd_immediate and arguments.abd_immediate.is_dir()
        else None
    )

    emit_numbers(
        per_cell, latency, kill, comparisons, flakey, always, coverage,
        execution_paths, arguments.out, b5_runs=b5_runs, ws5=ws5, abd=abd,
        writeloss_cell=(
            arguments.writeloss_cell
            if arguments.writeloss_cell and arguments.writeloss_cell.is_dir()
            else None
        ),
    )
    emit_n1_numbers(
        arguments.out,
        analysis_path=arguments.n1_analysis,
        progress_path=arguments.n1_progress,
        configs=arguments.tla_configs,
        tla_report=arguments.tla_report,
        plan_dump=arguments.matrix_plan_dump,
        archive_build=arguments.archive_build,
        archive_verify=arguments.archive_verify,
        # B4b's deferred cell comes from the SAME matrix numbers.tex reads.
        matrix_executions=arguments.analysis / "per-execution.csv",
        benefit_law=arguments.n1_benefit_law,
        false_success=arguments.false_success,
        record_loss=arguments.record_loss,
        record_loss_first=arguments.record_loss_first,
        status_check=arguments.status_check,
        status_check_stopped=arguments.status_check_stopped,
        agent_study=arguments.agent_study,
        agent_study_recount=arguments.agent_study_recount,
        always_loss=arguments.always_loss,
        reviewer_baselines=arguments.reviewer_baselines,
        completion=arguments.completion,
        n1_exposure=arguments.n1_exposure,
        combined_baseline=arguments.combined_baseline,
    )
    for name in sorted(p.name for p in arguments.out.glob("*.tex")):
        print(f"wrote {arguments.out / name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
