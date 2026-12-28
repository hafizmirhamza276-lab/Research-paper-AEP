"""Recount the record-loss cell from its raw files, without the analysis code.

    python scripts/recount_record_loss.py reports/raw/record-loss-v3-2026-12-24 \
        --against reports/record-loss-v3-analysis-2026-12-24.json

It imports nothing from this repository, so an error in ``experiments/analyze.py``
or ``scripts/analyse_record_loss.py`` cannot repeat itself here. Every count is
taken from two sources that were written by different processes: the harness's
events, and the provider's own ledger and log. Exit status 1 on any disagreement.

A lost effect is an effect in the provider's ledger with no confirmed or
ambiguous outcome in the caller's records. The checks for a destroyed record are
Section 5 of the registration, written out again here. The arms are the ones the
manifest names, or AEP-full and B3 for the collections that name none.
"""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from collections import Counter
from pathlib import Path

ARMS = ("AEP_FULL", "B3_INTENT_NO_BARRIER")

#: Registration, Section 5, for a device that refuses writes.
DESTROYED = {
    "armed": True, "settings": "yes everysec", "probe_before": "written",
    "probe_after_switch": "EIO", "probe_before_kill": "EIO", "block_after": "A",
    "probe_restored": "written", "canary_accepted": True, "record_accepted": True,
    "canary_in_memory": True, "record_in_memory": True, "exit_code": "137",
    "same_container": True, "restarted": True, "baseline_on_disk": True,
    "baseline_after": True, "canary_on_disk": False, "canary_after": False,
    "record_on_disk": False, "record_after": False, "ledger_write_ok": True,
}

#: The same for a Redis with ``appendfsync always``: no canary is written, and what
#: Redis did with the intent is a result and not a condition.
DESTROYED_ALWAYS = {
    **{k: v for k, v in DESTROYED.items()
       if not k.startswith("canary_")
       and k not in ("record_accepted", "record_in_memory", "exit_code")},
    "settings": "yes always",
}


def lines(path: Path) -> list[dict]:
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x]


def recount_run(directory: Path) -> list[dict]:
    """One row per execution of the run, from the raw files alone."""
    events = lines(directory / "events.jsonl")
    # immutable: SQLite must not create files beside frozen data.
    database = sqlite3.connect(
        f"file:{directory / 'ground_truth.sqlite3'}?mode=ro&immutable=1", uri=True)
    try:
        ledger = Counter(t for (t,) in database.execute(
            "SELECT target FROM applied_mutations"))
    finally:
        database.close()
    provider = Counter(e["event"] for e in lines(directory / "ground_truth.run.jsonl"))
    refused_with = Counter(
        (e["status"], e["reason"]) for e in lines(directory / "ground_truth.run.jsonl")
        if e["event"] == "mutation_refused")
    if provider["mutation_applied"] != sum(ledger.values()):
        raise SystemExit(f"{directory}: the provider's log and ledger disagree")

    def by_execution(name: str) -> dict[str, list[dict]]:
        found: dict[str, list[dict]] = {}
        for e in events:
            if e["event"] == name:
                found.setdefault(e["execution_id"], []).append(e)
        return found

    sent, final = by_execution("provider_request_transmitted"), by_execution(
        "final_classification")
    answered, failed = by_execution("provider_response_received"), by_execution(
        "provider_request_failed")
    evidence = {e["evidence"]["execution_id"]: e["evidence"]
                for e in events if e["event"] == "exposure_evidence"}
    items = next(e for e in events if e["event"] == "run_started")["workload"]["items"]
    rows = []
    for item in items:
        execution, seen = item["execution_id"], evidence.get(item["execution_id"], {})
        outcomes = [e["outcome_class"] for e in final.get(execution, [])]
        applied = ledger.pop(item["target"], 0)
        unseen = applied and outcomes and outcomes[0] not in (
            "CONFIRMED_APPLIED", "DECLARED_AMBIGUOUS")
        rows.append({
            "id": execution, "amount": item["amount_minor"],
            "exposed": len(outcomes) == 1 and not seen.get("error") and all(
                seen.get(k) == v for k, v in (
                    DESTROYED_ALWAYS if seen.get("appendfsync") == "always"
                    else DESTROYED).items())
            and bool(seen.get("ledger_devices"))
            and seen.get("fault_device") not in (None, *seen["ledger_devices"]),
            "sent": len(sent.get(execution, [])), "applied": applied,
            "answered": len(answered.get(execution, [])),
            "error": len(failed.get(execution, [])),
            "outcome": outcomes[0] if outcomes else None,
            "lost": bool(unseen),
            "undetected_duplicate": applied > 1 and outcomes[:1] != ["DECLARED_AMBIGUOUS"],
        })
    if ledger:
        raise SystemExit(f"{directory}: the ledger holds effects of no execution: {ledger}")
    if sum(r["sent"] for r in rows) != sum(
            provider[k] for k in ("mutation_applied", "mutation_refused")):
        raise SystemExit(f"{directory}: calls sent and calls received disagree")
    for row in rows:
        row["refusals_in_run"] = dict(
            (f"{status} {reason}", n) for (status, reason), n in refused_with.items())
    return rows


def recount(root: Path) -> dict[str, dict]:
    manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    arms = tuple(manifest.get("arms", ARMS))
    result, workloads = {}, {arm: {} for arm in arms}
    for arm in arms:
        runs = {r["run_id"]: recount_run(root / r["directory"])
                for r in manifest["runs"] if r["arm"] == arm and r["kind"] != "sham"
                and (root / r["directory"] / "events.jsonl").is_file()}
        workloads[arm] = {run: [(r["id"], r["amount"]) for r in rows]
                          for run, rows in runs.items()}
        rows = [r for rs in runs.values() for r in rs if r["exposed"]]
        refusals: Counter[str] = Counter()
        for rs in runs.values():
            refusals.update(rs[0]["refusals_in_run"])
        result[arm] = {
            "attempted": sum(map(len, runs.values())), "exposed": len(rows),
            "calls_sent": sum(r["sent"] for r in rows),
            "executions_with_an_applied_effect": sum(r["applied"] > 0 for r in rows),
            "effects_applied": sum(r["applied"] for r in rows),
            "lost_effects": sum(r["lost"] for r in rows),
            "undetected_duplicates": sum(r["undetected_duplicate"] for r in rows),
            "sent_but_not_applied": sum(r["sent"] > 0 and not r["applied"] for r in rows),
            "applied_and_answered": sum(r["applied"] > 0 and r["answered"] > 0 for r in rows),
            "applied_and_not_answered": sum(r["applied"] > 0 and r["error"] > 0 for r in rows),
            "refused_by_the_provider": dict(refusals),
            "outcomes": dict(Counter(r["outcome"] for r in rows)),
            "lost_effects_per_run": {run: sum(r["lost"] and r["exposed"] for r in rs)
                                     for run, rs in runs.items()},
        }
    for other in arms[1:]:
        common = set(workloads[arms[0]]) & set(workloads[other])
        if any(workloads[arms[0]][r] != workloads[other][r] for r in common):
            raise SystemExit(f"{arms[0]} and {other} did not run the same executions")
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("root", type=Path)
    parser.add_argument("--against", type=Path)
    arguments = parser.parse_args(argv)
    counts = recount(arguments.root)
    print(json.dumps(counts, indent=2))
    if arguments.against is None:
        return 0
    analysis = json.loads(arguments.against.read_text(encoding="utf-8"))["arms"]
    shared = ("attempted", "exposed", "lost_effects", "undetected_duplicates",
              "executions_with_an_applied_effect", "outcomes", "lost_effects_per_run")
    if set(counts) != set(analysis):
        print(f"arms: recount {sorted(counts)}, analysis {sorted(analysis)}")
        return 1
    problems = [f"{arm}: {name}: recount {counts[arm][name]}, analysis {analysis[arm][name]}"
                for arm in counts for name in shared
                if counts[arm][name] != analysis[arm][name]]
    sent = {arm: sum(int(k) * n for k, n in analysis[arm]["dispatch_attempts"].items())
            for arm in counts}
    problems += [f"{arm}: calls sent: recount {counts[arm]['calls_sent']}, analysis {sent[arm]}"
                 for arm in counts if counts[arm]["calls_sent"] != sent[arm]]
    print("\n".join(problems) or "the recount agrees with the analysis")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
