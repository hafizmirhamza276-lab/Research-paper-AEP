"""B4cr: B4c and B4r in one system, as strong as we could reasonably make it.

B4r looks before it retries but sends again whenever the provider does not confirm the
call. B4c never fails silently but gives up on every execution it is unsure about. Together:

==============================  ====================================================
what the provider says          what B4cr does
==============================  ====================================================
applied                         record it, send nothing
not applied (AUTH only), and    send again
the call can no longer land
applied more than once          record "unknown"
cannot say, or no answer        ask again, as often and as long as AEP-full does;
                                then record "unknown"
no read-back at all             record "unknown" at once, as B4c does
==============================  ====================================================

**When "not applied" is believed.** AEP-full does not ask before
``client timeout + settlement lag + buffer`` has passed since its record. B4cr takes the
same time from the same ``ConnectorPolicy``. It asks earlier too, because "applied" is
good news at any time, but it does not act on an early "not applied".

**After a second call was accepted, it looks once more.** Sending again rests on the claim
that the first call was not applied. If the provider then shows anything but exactly one
effect, that claim is in doubt and the record says "unknown". Neither B4c, B4r nor AEP-full
does this. It is here because it costs one question and a careful engineer could add it.
The record has its own word for it, so that the analysis can also give the result without it.

B4's module is untouched: this one adds a class that shares its history and its barrier.
"""

from __future__ import annotations

import asyncio
import random
import time
from typing import Any, Awaitable, Callable

from aep_core.core.connector_contract import (
    ReadbackResult,
    ReconciliationCapability,
    declared_capability,
)
from aep_core.core.exceptions import LockAcquisitionError
from aep_core.core.request_binding import ExactMutationRequest, ReconciliationContext

from experiments.baselines.b4_durable_workflow import (
    ACTIVITY_COMPLETED,
    ACTIVITY_SCHEDULED,
    UNLIMITED_ACTIVITY_ATTEMPTS,
    DurableWorkflowRunner,
    call_reference,
    read_history,
)
from experiments.baselines.common import (
    STATUS_APPLIED,
    STATUS_FAILED,
    STATUS_REFUSED,
    STATUS_TO_CLASS,
    STATUS_UNKNOWN,
    STATUS_UNKNOWN_AFTER_RESEND,
    Verdict,
    acquire_lease_or_wait,
    exact_bytes,
    transmit_once,
)
from experiments.baselines.contract import ExecutionOutcome, OutcomeClass, SystemId

SYSTEM = SystemId.B4CR_DURABLE_WORKFLOW_COMBINED

#: The classes whose provider can be asked about one call.
ASKABLE = frozenset({ReconciliationCapability.AUTHORITATIVE_READBACK,
                     ReconciliationCapability.POSITIVE_ONLY_READBACK})

DEFAULT_KEEP_ASKING_SECONDS = 120.0


class CombinedWorkflowRunner(DurableWorkflowRunner):
    """See the module's table. History, barrier, lease and memoisation are B4's."""

    def __init__(
        self,
        *,
        keep_asking_seconds: float = DEFAULT_KEEP_ASKING_SECONDS,
        clock: Callable[[], float] = time.time,
        sleep: Callable[[float], Awaitable[Any]] = asyncio.sleep,
        random_source: random.Random | None = None,
        **shared: Any,
    ) -> None:
        super().__init__(system=SYSTEM,
                         activity_maximum_attempts=UNLIMITED_ACTIVITY_ATTEMPTS,
                         records_unknown=True, reads_back_before_retry=True, **shared)
        self.keep_asking_seconds = float(keep_asking_seconds)
        self.clock, self.sleep = clock, sleep
        self.random = random_source or random.Random()

    # -- the lease ---------------------------------------------------------

    async def _hold(self, execution_id: str, token: str) -> None:
        """Extend the lease, or stop: whoever has lost it may neither send nor record."""
        if not await self.lock_manager.renew_lock(
                execution_id, token, extend_ms=self.policy.lock_ttl_seconds * 1000):
            raise LockAcquisitionError(f"B4cr lost the lease of {execution_id}")

    async def _wait(self, seconds: float, execution_id: str, token: str) -> None:
        step = self.policy.lock_ttl_seconds / 3
        while seconds > 0:
            await self.sleep(min(step, seconds))
            seconds -= step
            await self._hold(execution_id, token)

    # -- the question ------------------------------------------------------

    async def _ask(self, execution_id: str, step_id: str) -> ReadbackResult:
        reference = call_reference(execution_id, step_id)
        context = ReconciliationContext(
            execution_id=execution_id, step_id=step_id, intent_id=reference,
            correlation_id=reference, connector_operation=self.profile.connector_operation,
            redacted_target="redacted", request_fingerprint=reference, attempt_count=0)
        try:
            observation = await self.connector.read_back(
                context=context, readback_timeout=self.policy.client_timeout_seconds)
        except Exception:  # noqa: BLE001 -- no answer is not an answer
            return ReadbackResult.UNKNOWN
        return observation.result

    async def _find_out(self, execution_id: str, step_id: str, token: str,
                        sent_at: float) -> str:
        """``STATUS_APPLIED``, ``STATUS_REFUSED`` (nothing was applied) or ``STATUS_UNKNOWN``."""
        capability = declared_capability(self.connector)
        if capability not in ASKABLE:
            return STATUS_UNKNOWN
        proves_absence = capability is ReconciliationCapability.AUTHORITATIVE_READBACK
        settled_at = (sent_at + self.policy.client_timeout_seconds
                      + self.policy.settlement_lag_seconds
                      + self.policy.buffer_margin_seconds)
        asked = 0
        while True:
            # Read before the question: an answer may not count as later than it is.
            settled = self.clock() >= settled_at
            answer = await self._ask(execution_id, step_id)
            if answer is ReadbackResult.APPLIED:
                return STATUS_APPLIED
            if answer is ReadbackResult.CONFLICT:
                return STATUS_UNKNOWN
            if not settled:
                await self._wait(settled_at - self.clock(), execution_id, token)
                continue
            if answer is ReadbackResult.NOT_APPLIED:
                # A positive-only provider may not say this. AEP-full declares then, too.
                return STATUS_REFUSED if proves_absence else STATUS_UNKNOWN
            asked += 1
            wait = self.random.uniform(0, self.policy.backoff_ceiling(asked))
            if (asked >= self.policy.max_reconciliation_attempts
                    or self.clock() + wait > settled_at + self.keep_asking_seconds):
                return STATUS_UNKNOWN
            await self._wait(wait, execution_id, token)

    # -- the activity ------------------------------------------------------

    async def execute(self, *, execution_id: str, step_id: str,
                      request: ExactMutationRequest) -> ExecutionOutcome:
        token, _ = await acquire_lease_or_wait(
            self.lock_manager, execution_id, ttl_seconds=self.policy.lock_ttl_seconds,
            wait_seconds=self.lease_wait_seconds)
        try:
            await self._checkpoint("BEFORE_ANY_WRITE")
            history = await read_history(self.redis, execution_id)
            completed = [e for e in history if e.get("event") == ACTIVITY_COMPLETED]
            if completed:
                return self._outcome(execution_id,
                                     str(completed[-1].get("status", STATUS_FAILED)), 0)

            scheduled = [e for e in history if e.get("event") == ACTIVITY_SCHEDULED]
            # A call that may have been sent and whose outcome is not known, if any.
            open_since = float(scheduled[-1]["at"]) if scheduled else None
            number, sent, status = len(scheduled), 0, None
            payload = exact_bytes(self.profile, request)

            while status is None:
                if open_since is not None:
                    status = await self._find_out(execution_id, step_id, token, open_since)
                    if status != STATUS_REFUSED or sent >= self.max_attempts:
                        break
                    status = None
                    await self._hold(execution_id, token)
                number += 1
                open_since = self.clock()
                # One record for every call, not one for every run of the activity: the
                # time to wait is counted from the call that is open.
                await self._append(execution_id, {
                    "event": ACTIVITY_SCHEDULED, "step_id": step_id, "attempt": number,
                    "at": open_since})
                await self._checkpoint("AFTER_PRE_DISPATCH_RECORD_BEFORE_BARRIER")
                await self._checkpoint("BEFORE_REQUEST_TRANSMISSION")
                sent += 1
                verdict = await transmit_once(
                    self.connector, exact_request_bytes=payload,
                    client_reference=call_reference(execution_id, step_id),
                    client_timeout=self.policy.client_timeout_seconds)
                await self._checkpoint("AFTER_RESPONSE_BEFORE_RECORD")
                if verdict is Verdict.REFUSED:
                    status = STATUS_REFUSED
                elif verdict is Verdict.APPLIED:
                    status = STATUS_APPLIED
                    if number > 1 and (await self._ask(execution_id, step_id)
                                       is not ReadbackResult.APPLIED):
                        status = STATUS_UNKNOWN_AFTER_RESEND

            await self._hold(execution_id, token)
            await self._append(execution_id, {
                "event": ACTIVITY_COMPLETED, "step_id": step_id, "attempt": number,
                "status": status, "dispatch_attempts": sent})
            await self._checkpoint("AFTER_RECORD_BEFORE_BARRIER")
            return self._outcome(execution_id, status, sent)
        finally:
            await self.lock_manager.release_lock(execution_id, token)

    def _outcome(self, execution_id: str, status: str, sent: int) -> ExecutionOutcome:
        return ExecutionOutcome(
            system=self.system, execution_id=execution_id, status=status,
            outcome_class=STATUS_TO_CLASS.get(status, OutcomeClass.UNVERIFIED_FAILURE),
            dispatch_attempts=sent)
