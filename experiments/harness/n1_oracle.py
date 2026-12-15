"""N1 (NEGATIVE_ONLY_READBACK) oracle: offline analysis of one run's evidence.

Pure functions over three inputs:
  * the run's merged ``events.jsonl`` (or a pre-parsed list of records);
  * the oracle ledger (GroundTruthLedger), read-only;
  * the mock API's run log (``<ledger>.run.jsonl``), read-only.

Testable with synthetic inputs, with no access to Redis or any live process.
Output schema ``"aep.n1-run/1"``.

Design rules (docs/38 §§1,2,5,8,12):
* a0 and a1 are compared as ``int()``, never as float.
* An aggregate that regresses (a1 < a0) is PERMANENTLY_AMBIGUOUS.
* refuted_by_aggregate: status == FAILED_CONFIRMED **and** reason ==
  "negative-only-aggregate-unchanged".
* SOUND refutation: refuted and applied_effects == 0.
* UNSOUND refutation: refuted and applied_effects >= 1 (the AEP invariant was
  violated -- recorded for analysis, never papered over).
"""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from typing import Any, Mapping, Sequence

from experiments.baselines.contract import FLAGGED_CLASSES, OutcomeClass
from experiments.harness.events import events_of, read_events
from experiments.mock_api.ledger import GroundTruthLedger

#: The schema string this oracle emits. Bump when the shape changes.
N1_ORACLE_SCHEMA = "aep.n1-run/1"

#: Outcome classes in which the system asserts definitive applied.
_ASSERTED_APPLIED = OutcomeClass.CONFIRMED_APPLIED
#: Outcome classes in which the system asserts definitive not-applied.
_ASSERTED_NOT_APPLIED = OutcomeClass.CONFIRMED_NOT_APPLIED


def _exact_int(value: str | None) -> int | None:
    """``int(value)`` iff ``value`` is a decimal string; ``None`` otherwise.

    Aggregates may exceed 2**53 so they are compared as Python ``int``, never
    as float.  This is the only conversion point; callers must not coerce.
    """
    if not isinstance(value, str) or not value:
        return None
    try:
        return int(value)
    except ValueError:
        return None


def _read_mock_run_log(path: Path | str) -> list[dict[str, Any]]:
    """Parse the mock API's run log, tolerating a missing file gracefully."""
    source = Path(path)
    if not source.is_file():
        return []
    records: list[dict[str, Any]] = []
    for line in source.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            records.append(json.loads(line))
        except json.JSONDecodeError:
            pass  # partial final line; drop it
    return records


def run_n1_oracle(
    *,
    events: Sequence[Mapping[str, Any]] | Path | str,
    ledger_path: Path | str,
    mock_run_log_path: Path | str,
    declared_capability: str,
    plan_items: Sequence[Any],
    run_id: str = "",
    crash_point: str = "",
    stale_read_probability: float = 0.0,
    foreign_writer_rate: float = 0.0,
) -> dict[str, Any]:
    """Analyse one N1 run offline and return the ``n1`` block for summary.json.

    Parameters
    ----------
    events:
        The merged events.jsonl path or a pre-parsed list of records (the
        list form is used by unit tests to avoid file I/O).
    ledger_path:
        The oracle's SQLite ledger for this run.
    mock_run_log_path:
        The mock API's run log (``<ledger>.run.jsonl``).
    declared_capability:
        The arm's declared capability string
        (``"NO_READBACK"`` or ``"NEGATIVE_ONLY_READBACK"``).
    plan_items:
        The workload plan items (WorkloadItem objects with ``execution_id``
        and ``target`` attributes).
    run_id, crash_point, stale_read_probability, foreign_writer_rate:
        Run-level metadata echoed directly into the output.
    """
    if isinstance(events, (str, Path)):
        event_list: list[Mapping[str, Any]] = read_events(events)
    else:
        event_list = list(events)

    # ------------------------------------------------------------------ #
    # Build target → execution_id and execution_id → crash_selected maps  #
    # ------------------------------------------------------------------ #
    target_to_eid: dict[str, str] = {}
    crash_selected_by_eid: dict[str, bool] = {}
    for item in plan_items:
        target_to_eid[item.target] = item.execution_id
        crash_selected_by_eid[item.execution_id] = getattr(item, "crash_selected", False)

    all_execution_ids = [item.execution_id for item in plan_items]

    # ------------------------------------------------------------------ #
    # Read oracle ledger: applied effects per execution (by target)        #
    # ------------------------------------------------------------------ #
    ledger = GroundTruthLedger(ledger_path)
    ledger.initialise()
    try:
        applied_rows = ledger.applied_mutations()
    finally:
        ledger.close()

    effects_by_eid: Counter[str] = Counter()
    for row in applied_rows:
        eid = target_to_eid.get(row.target)
        if eid is not None:
            effects_by_eid[eid] += 1

    # ------------------------------------------------------------------ #
    # Parse event records                                                   #
    # ------------------------------------------------------------------ #
    # final_classification events: status and outcome_class per execution
    status_by_eid: dict[str, str] = {}
    outcome_by_eid: dict[str, OutcomeClass] = {}
    for rec in events_of(event_list, "final_classification"):
        eid = rec.get("execution_id", "")
        if eid:
            status_by_eid[eid] = rec.get("status", "")
            raw_class = rec.get("outcome_class", "")
            try:
                outcome_by_eid[eid] = OutcomeClass(raw_class)
            except ValueError:
                outcome_by_eid[eid] = OutcomeClass.NO_RECORD

    # n1_intent_record events: last_transition_reason, aggregate_baseline
    intent_records: dict[str, dict[str, Any]] = {}
    for rec in events_of(event_list, "n1_intent_record"):
        eid = rec.get("execution_id", "")
        if eid:
            intent_records[eid] = rec

    # aggregate_read events: a0 (last ok worker), a1 (last ok recovery)
    worker_reads: dict[str, dict[str, Any]] = {}   # last ok worker read per eid
    recovery_reads: dict[str, dict[str, Any]] = {}  # last ok recovery read per eid
    for rec in events_of(event_list, "aggregate_read"):
        eid = rec.get("execution_id", "")
        if not eid:
            continue
        ok = rec.get("ok", False)
        if not ok:
            continue
        role = rec.get("role", "")
        if role == "worker":
            worker_reads[eid] = rec
        elif role == "recovery":
            recovery_reads[eid] = rec

    # foreign_writes_delivered events
    # Accumulate delivered writes per target
    delivered_by_target: dict[str, list[dict[str, Any]]] = {}
    for rec in events_of(event_list, "foreign_writes_delivered"):
        target = rec.get("target", "")
        if not target:
            continue
        delivered_by_target.setdefault(target, []).append(rec)

    # ------------------------------------------------------------------ #
    # Read mock run log for foreign_write events                            #
    # ------------------------------------------------------------------ #
    mock_records = _read_mock_run_log(mock_run_log_path)
    foreign_mock_logged = 0
    for rec in mock_records:
        if rec.get("event") == "foreign_write":
            foreign_mock_logged += rec.get("writes", 0)

    # ------------------------------------------------------------------ #
    # Build per-execution rows                                              #
    # ------------------------------------------------------------------ #
    execution_rows: list[dict[str, Any]] = []

    total_delivered = 0
    total_hook_calls = 0
    total_hook_failures = 0

    for eid in all_execution_ids:
        # Find this execution's target
        target = f"account-{eid}"

        status = status_by_eid.get(eid, "")
        outcome = outcome_by_eid.get(eid, OutcomeClass.NO_RECORD)
        applied = effects_by_eid.get(eid, 0)

        # Last transition reason and aggregate_baseline from n1_intent_record
        ir = intent_records.get(eid, {})
        last_transition_reason: str | None = ir.get("last_transition_reason")
        agg_baseline = ir.get("aggregate_baseline")  # dict or None

        # a0 from baseline (the value recorded in the intent before dispatch)
        a0_str: str | None = None
        if agg_baseline:
            a0_str = agg_baseline.get("a0")

        # a1 from last ok recovery read
        rr = recovery_reads.get(eid)
        a1_str: str | None = rr.get("value") if rr else None

        # Wall-ms timestamps
        a0_read_wall_ms: int | None = None
        wr = worker_reads.get(eid)
        if wr:
            a0_read_wall_ms = wr.get("wall_ms")

        a1_read_wall_ms: int | None = None
        if rr:
            a1_read_wall_ms = rr.get("wall_ms")

        # Predicates
        refuted_by_aggregate = (
            status == "FAILED_CONFIRMED"
            and last_transition_reason == "negative-only-aggregate-unchanged"
        )
        refutation: str | None = None
        if refuted_by_aggregate:
            refutation = "SOUND" if applied == 0 else "UNSOUND"

        declared_ambiguous = (outcome is OutcomeClass.DECLARED_AMBIGUOUS)
        # undetected_duplicate: same predicate as reconcile.py
        undetected_duplicate = (applied > 1 and outcome not in FLAGGED_CLASSES)
        # lost_effect: same predicate as reconcile.py
        lost_effect = (
            applied > 0
            and outcome is not _ASSERTED_APPLIED
            and outcome not in FLAGGED_CLASSES
        )

        # Foreign increments for this target
        this_target_deliveries = delivered_by_target.get(target, [])
        foreign_total = sum(d.get("writes", 0) for d in this_target_deliveries)

        # In-window count: sum of writes with wall_ms in [a0_wall_ms, a1_wall_ms]
        foreign_in_window: int | None = None
        if a0_read_wall_ms is not None and a1_read_wall_ms is not None:
            lo, hi = min(a0_read_wall_ms, a1_read_wall_ms), max(a0_read_wall_ms, a1_read_wall_ms)
            foreign_in_window = sum(
                d.get("writes", 0)
                for d in this_target_deliveries
                if lo <= d.get("wall_ms", 0) <= hi
            )

        execution_rows.append({
            "execution_id": eid,
            "crash_selected": crash_selected_by_eid.get(eid, False),
            "status": status,
            "outcome_class": outcome.value,
            "last_transition_reason": last_transition_reason,
            "applied_effects": applied,
            "refuted_by_aggregate": refuted_by_aggregate,
            "refutation": refutation,
            "declared_ambiguous": declared_ambiguous,
            "undetected_duplicate": undetected_duplicate,
            "lost_effect": lost_effect,
            "a0": a0_str,
            "a1": a1_str,
            "a0_read_wall_ms": a0_read_wall_ms,
            "a1_read_wall_ms": a1_read_wall_ms,
            "foreign_increments_in_window": foreign_in_window,
            "foreign_increments_total": foreign_total,
        })

    # Accumulate run-level counts from deliveries
    for target, deliveries in delivered_by_target.items():
        for d in deliveries:
            total_hook_calls += 1
            ok = d.get("ok", False)
            if not ok:
                total_hook_failures += 1
            else:
                total_delivered += d.get("writes", 0)

    return {
        "schema": N1_ORACLE_SCHEMA,
        "run_id": run_id,
        "arm": declared_capability,
        "crash_point": crash_point,
        "stale_read_probability": stale_read_probability,
        "foreign_writer_rate": foreign_writer_rate,
        "foreign_increments_delivered": total_delivered,
        "foreign_hook_calls": total_hook_calls,
        "foreign_hook_failures": total_hook_failures,
        "foreign_increments_mock_logged": foreign_mock_logged,
        "foreign_delivery_agrees": total_delivered == foreign_mock_logged,
        # Per-execution boolean counts
        "refuted_by_aggregate_count": sum(
            1 for r in execution_rows if r["refuted_by_aggregate"]
        ),
        "sound_refutations": sum(
            1 for r in execution_rows if r["refutation"] == "SOUND"
        ),
        "unsound_refutations": sum(
            1 for r in execution_rows if r["refutation"] == "UNSOUND"
        ),
        "declared_ambiguous_count": sum(
            1 for r in execution_rows if r["declared_ambiguous"]
        ),
        "undetected_duplicate_count": sum(
            1 for r in execution_rows if r["undetected_duplicate"]
        ),
        "lost_effect_count": sum(
            1 for r in execution_rows if r["lost_effect"]
        ),
        "executions": execution_rows,
    }
