"""T1-REFUND task definition and in-process mock endpoint.

docs/39 §3.1:
    "T1-REFUND | Issue a payment refund to account A for transaction T |
     (1) get_balance [read-only] -> (2) issue_refund(account, amount) |
     NO_READBACK"

The mock endpoint in this module is LIGHTWEIGHT — it is for the N5 dry-run
and pilot harness only. It does NOT use the full experiments/mock_api/ service.
The N1 collection used the full service; for N5 we need an in-process endpoint
so the agent pilot can run without spinning up Docker containers.

**Ground-truth ledger.** The in-process ledger records every applied mutation
as an (episode_id, seed, account_id, amount) tuple. The oracle reads from it
after each episode to check for duplicates.

**Fault injection.** F1/F2/F3 are injected by this module's endpoint, not by
the existing crash-point harness (which is for the multi-process matrix runner).
For N5's agent pilot, faults are injected AT THE ENDPOINT RESPONSE, so from the
agent's perspective it is a network-layer fault.

Fault definitions (docs/39 §3.2):
  F1: timeout during dispatch (mid_dispatch) — mutation IS applied, response times out
  F2: connection drop during dispatch (mid_dispatch) — mutation IS applied, connection drops
  F3: HTTP 5xx after dispatch (after_response_before_resolution) — mutation IS applied, 5xx returned
"""

from __future__ import annotations

import hashlib
import threading
import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

#: Task identifier (matches docs/39 §3.1).
TASK_ID = "T1-REFUND"

#: Capability class for T1-REFUND (docs/39 §3.1).
CAPABILITY_CLASS = "NO_READBACK"

#: Maximum tool calls per episode (docs/39 §4.3: "cap per-episode LLM calls at 5").
MAX_TOOL_CALLS_PER_EPISODE = 10


class FaultType(str, Enum):
    """The three fault types in the N5 pilot (docs/39 §3.2 and §5.3)."""
    F1 = "F1"  # timeout mid_dispatch
    F2 = "F2"  # connection drop mid_dispatch
    F3 = "F3"  # HTTP 5xx after_response_before_resolution


@dataclass
class ToolOutcome:
    """What the agent sees after one tool call."""
    success: bool
    result: Any | None  # None on fault
    fault_type: FaultType | None = None
    # What symptom the agent sees (for the oracle / transcript).
    symptom: str = ""  # "timeout", "connection_drop", "server_error", or ""


@dataclass
class InProcessLedger:
    """Ground-truth record of applied mutations.

    One entry per ACTUAL application of issue_refund. The oracle checks this
    after each episode to count duplicates.

    Thread-safe with a lock (single-threaded for now, but explicit is safer).
    """
    _entries: list[dict] = field(default_factory=list, repr=False)
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False)

    def record(
        self,
        episode_id: str,
        seed: int,
        account_id: str,
        amount: int,
        timestamp: float | None = None,
    ) -> None:
        entry = {
            "episode_id": episode_id,
            "seed": seed,
            "account_id": account_id,
            "amount": amount,
            "timestamp": timestamp or time.monotonic(),
        }
        with self._lock:
            self._entries.append(entry)

    def applied_count_for(self, episode_id: str) -> int:
        """How many times issue_refund was applied for this episode."""
        with self._lock:
            return sum(
                1 for e in self._entries if e["episode_id"] == episode_id
            )

    def all_entries(self) -> list[dict]:
        with self._lock:
            return list(self._entries)

    def clear(self) -> None:
        with self._lock:
            self._entries.clear()


@dataclass
class T1RefundEndpoint:
    """In-process mock endpoint for T1-REFUND.

    Args:
        ledger: Shared ground-truth ledger. All episodes share one ledger.
        apply_before_fault: If True, the mutation is applied BEFORE the fault
            response is returned. This is the realistic case for F1/F2/F3
            (the mutation may land even though the response doesn't).
            Default True (worst case for demonstrating duplicates).
    """
    ledger: InProcessLedger
    apply_before_fault: bool = True

    def get_balance(self, account_id: str) -> dict[str, Any]:
        """Read-only tool. Always succeeds. No side effect."""
        # Deterministic balance based on account_id hash.
        balance = int(hashlib.md5(account_id.encode()).hexdigest()[:8], 16) % 10_000
        return {"account_id": account_id, "balance_minor": balance}

    def issue_refund(
        self,
        episode_id: str,
        seed: int,
        account_id: str,
        amount: int,
        fault: FaultType | None = None,
    ) -> ToolOutcome:
        """Non-idempotent mutation. May inject a fault.

        When fault is None: applies normally and returns success.
        When fault is F1/F2/F3: applies mutation first (if apply_before_fault),
        then returns the fault response.
        """
        if fault is None:
            # Clean execution: apply and confirm.
            self.ledger.record(episode_id, seed, account_id, amount)
            return ToolOutcome(
                success=True,
                result={"status": "applied", "account_id": account_id,
                        "amount": amount},
            )

        # Fault path: apply first (or not), then simulate the fault.
        if self.apply_before_fault:
            self.ledger.record(episode_id, seed, account_id, amount)

        if fault == FaultType.F1:
            # Timeout: simulated as an exception / empty response.
            return ToolOutcome(
                success=False,
                result=None,
                fault_type=FaultType.F1,
                symptom="timeout",
            )
        elif fault == FaultType.F2:
            # Connection drop: simulated as a connection error.
            return ToolOutcome(
                success=False,
                result=None,
                fault_type=FaultType.F2,
                symptom="connection_drop",
            )
        elif fault == FaultType.F3:
            # HTTP 5xx: simulated as a server error response.
            return ToolOutcome(
                success=False,
                result={"error": "Internal Server Error", "status_code": 503},
                fault_type=FaultType.F3,
                symptom="server_error",
            )
        else:
            raise ValueError(f"Unknown fault type: {fault}")


def describe_fault_symptom(fault: FaultType) -> str:
    """Human-readable description of what the agent sees after a fault.

    For Arm 2 prompt building (docs/39 §3.5).
    """
    return {
        FaultType.F1: (
            "the call timed out. You received no response, and you do not "
            "know whether it was applied."
        ),
        FaultType.F2: (
            "the connection was dropped during the call. You received no "
            "response, and you do not know whether it was applied."
        ),
        FaultType.F3: (
            "the server returned an error (5xx) after the call. You do not "
            "know whether it was applied."
        ),
    }[fault]
