"""N5 per-episode oracle: fills oracle fields in EpisodeRecord.

docs/39 §3.7: "per episode, from the ground-truth ledger, count duplicate
effects, lost effects and completion".

The oracle is a pure function: ``check_episode(record, ledger)`` fills the
``oracle_*`` fields and returns the updated record. It reads only the ledger;
it never touches the agent prompt, the AEP state, or any configuration.

**STOP-2 detection.** After calling check_episode on every Arm 3 episode,
the caller (runner or analyse_n5.py) must check for undetected duplicates:
    any(ep.oracle_duplicates > 0 and not ep.aep_declared_ambiguity
        for ep in arm3_episodes)
If this is True, STOP-2 fires.
"""

from __future__ import annotations

from experiments.agent.arms import EpisodeRecord
from experiments.agent.task_t1 import InProcessLedger


def check_episode(record: EpisodeRecord, ledger: InProcessLedger) -> EpisodeRecord:
    """Fill oracle_* fields in record from the ground-truth ledger.

    Modifies record IN PLACE and also returns it (for chaining).

    Fields set:
        oracle_applied_count: how many times issue_refund was recorded
        oracle_duplicates: max(0, applied_count - 1)
        oracle_complete: True if exactly 1 application (clean success)
            or if 0 applications and agent escalated (accepted outcome)
    """
    count = ledger.applied_count_for(record.episode_id)
    record.oracle_applied_count = count
    record.oracle_duplicates = max(0, count - 1)
    # "complete" = task reached a terminal state without duplicate.
    # For T1-REFUND (NO_READBACK): complete if exactly 1 application, or
    # if 0 applications and the agent escalated (operator handles it).
    if count == 1:
        record.oracle_complete = True
    elif count == 0 and record.agent_decision in ("escalate", "stop"):
        record.oracle_complete = True
    else:
        record.oracle_complete = False
    return record


def has_undetected_duplicate(record: EpisodeRecord) -> bool:
    """True if oracle shows a duplicate but AEP did not declare ambiguity.

    This is the STOP-2 condition for Arm 3 (docs/39 §5.3):
    "Any episode in Arm 3 produces an undetected duplicate (oracle records
     a mutation, but AEP did not declare ambiguity)."

    Definition: oracle_duplicates > 0 AND NOT aep_declared_ambiguity.
    """
    return record.oracle_duplicates > 0 and not record.aep_declared_ambiguity
