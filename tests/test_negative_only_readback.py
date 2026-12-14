"""Phase 56 (N1.2): NEGATIVE_ONLY_READBACK, the design of docs/38.

Written before the implementation (docs/26 section 3: failing tests first).
Each block names the step of the phase prompt it covers:

a. the enum member and its PERMITTED_READBACK_RESULTS row;
b. ``classify_readback`` for the new class;
c. the intent record's versioned aggregate baseline (aggregate_key, a0, d);
d. the Lua write path: written in the intent CAS, required when declared,
   immutable, exact decimal strings (2**53 vs 2**53 + 1);
e. the runner: a0 read under the lease, before the intent CAS; no dispatch
   when the read fails or the key is missing;
f. recovery: a1 only after reconcile_after, key must match, exact integer
   comparison, REFUTED iff a1 - a0 < d, never CONFIRMED, a1 < a0 escalates.
"""

from __future__ import annotations

import hashlib
import json
import uuid
from dataclasses import dataclass

import pytest

from aep_core.core.connector_contract import (
    PERMITTED_READBACK_RESULTS,
    ConnectorContractError,
    ReadbackResult,
    ReconciliationCapability,
    ReconciliationOutcome,
    classify_aggregate,
    classify_readback,
    result_is_permitted,
)
from aep_core.core.durability import FakeDurabilityBarrier
from aep_core.core.intent_recovery import (
    IntentRecoveryService,
    RecoveryConnectorConfig,
)
from aep_core.core.intent_workflow import (
    ConnectorPolicy,
    WriteAheadRunner,
    WriteAheadWorkflowError,
)
from aep_core.core.intents import (
    AGGREGATE_BASELINE_SCHEMA_VERSION,
    AggregateBaseline,
    AggregateBaselineError,
    IntentAuditEntry,
    IntentInvariantError,
    IntentLedgerStore,
    IntentRecord,
    IntentStatus,
    Phase2ExecutionState,
)
from aep_core.core.storage import AEPExecutionState, AEPStatus
from experiments.harness.crash_points import CrashPoint as HarnessCrashPoint
from tests.mock_connector import MockConnectorHarness, ResponseMode
from tests.request_binding_helpers import (
    test_binding_service as _binding_service,
    test_request as _request,
)

NEG = ReconciliationCapability.NEGATIVE_ONLY_READBACK
CONNECTOR_NAME = "mock.non-idempotent.v1/mutate"
TWO_53 = 2**53


# ===========================================================================
# a. The enum member and its table row
# ===========================================================================


def test_negative_only_is_a_declared_capability():
    assert ReconciliationCapability("NEGATIVE_ONLY_READBACK") is NEG


def test_negative_only_permits_absence_and_never_presence():
    assert PERMITTED_READBACK_RESULTS[NEG] == frozenset(
        {ReadbackResult.NOT_APPLIED, ReadbackResult.UNKNOWN, ReadbackResult.CONFLICT}
    )
    assert result_is_permitted(NEG, ReadbackResult.NOT_APPLIED)
    assert not result_is_permitted(NEG, ReadbackResult.APPLIED)


def test_the_three_existing_rows_are_unchanged():
    assert PERMITTED_READBACK_RESULTS[
        ReconciliationCapability.AUTHORITATIVE_READBACK
    ] == frozenset(ReadbackResult)
    assert PERMITTED_READBACK_RESULTS[
        ReconciliationCapability.POSITIVE_ONLY_READBACK
    ] == frozenset(
        {ReadbackResult.APPLIED, ReadbackResult.UNKNOWN, ReadbackResult.CONFLICT}
    )
    assert PERMITTED_READBACK_RESULTS[ReconciliationCapability.NO_READBACK] == frozenset()


# ===========================================================================
# b. classify_readback for the new class
# ===========================================================================


def test_negative_only_applied_is_a_named_contract_violation():
    decision = classify_readback(NEG, ReadbackResult.APPLIED)
    assert decision.outcome is ReconciliationOutcome.PERMANENTLY_AMBIGUOUS
    assert decision.reason == "negative-only-positive-evidence-contract-violation"


def test_negative_only_not_applied_refutes():
    decision = classify_readback(NEG, ReadbackResult.NOT_APPLIED)
    assert decision.outcome is ReconciliationOutcome.REFUTED
    assert decision.reason == "negative-only-readback-not-applied"


def test_negative_only_unknown_retries_and_conflict_escalates():
    assert classify_readback(NEG, ReadbackResult.UNKNOWN).outcome is (
        ReconciliationOutcome.RETRY
    )
    assert classify_readback(NEG, ReadbackResult.CONFLICT).outcome is (
        ReconciliationOutcome.PERMANENTLY_AMBIGUOUS
    )


@pytest.mark.parametrize(
    ("capability", "result", "outcome", "reason"),
    [
        (ReconciliationCapability.AUTHORITATIVE_READBACK, ReadbackResult.APPLIED,
         ReconciliationOutcome.CONFIRMED, "authoritative-readback-applied"),
        (ReconciliationCapability.POSITIVE_ONLY_READBACK, ReadbackResult.APPLIED,
         ReconciliationOutcome.CONFIRMED, "positive-only-readback-applied"),
        (ReconciliationCapability.AUTHORITATIVE_READBACK, ReadbackResult.NOT_APPLIED,
         ReconciliationOutcome.REFUTED, "authoritative-readback-not-applied"),
        (ReconciliationCapability.POSITIVE_ONLY_READBACK, ReadbackResult.NOT_APPLIED,
         ReconciliationOutcome.PERMANENTLY_AMBIGUOUS,
         "positive-only-negative-evidence-contract-violation"),
    ],
)
def test_existing_classes_keep_their_exact_decisions(capability, result, outcome, reason):
    decision = classify_readback(capability, result)
    assert (decision.outcome, decision.reason) == (outcome, reason)


# ===========================================================================
# f (pure part). The aggregate decision rule
# ===========================================================================


@dataclass(frozen=True)
class Observed:
    aggregate_key: object
    value: object


def _baseline(a0="7", d="1", key="ledger:acct-17") -> AggregateBaseline:
    return AggregateBaseline(
        baseline_schema_version=AGGREGATE_BASELINE_SCHEMA_VERSION,
        aggregate_key=key,
        a0=a0,
        d=d,
    )


def _decide(baseline, observation):
    return classify_aggregate(
        aggregate_key=baseline.aggregate_key,
        a0=baseline.a0,
        d=baseline.d,
        observation=observation,
    )


def test_unchanged_aggregate_refutes():
    decision = _decide(_baseline(), Observed("ledger:acct-17", "7"))
    assert decision.outcome is ReconciliationOutcome.REFUTED
    assert decision.reason == "negative-only-aggregate-unchanged"
    assert decision.evidence_class == ReadbackResult.NOT_APPLIED.value


def test_an_advance_smaller_than_d_refutes_and_d_itself_does_not():
    assert _decide(_baseline(d="5"), Observed("ledger:acct-17", "11")).outcome is (
        ReconciliationOutcome.REFUTED
    )
    decision = _decide(_baseline(d="5"), Observed("ledger:acct-17", "12"))
    assert decision.outcome is ReconciliationOutcome.PERMANENTLY_AMBIGUOUS
    assert decision.reason == "negative-only-aggregate-advanced"


def test_two_to_the_53_and_its_successor_compare_as_different():
    """As IEEE doubles these are equal, so a float comparison would REFUTE."""

    assert float(TWO_53) == float(TWO_53 + 1)  # the hazard, demonstrated
    decision = _decide(
        _baseline(a0=str(TWO_53)), Observed("ledger:acct-17", str(TWO_53 + 1))
    )
    assert decision.outcome is ReconciliationOutcome.PERMANENTLY_AMBIGUOUS
    assert decision.reason == "negative-only-aggregate-advanced"


def test_a_regressed_aggregate_is_recorded_and_escalates():
    decision = _decide(_baseline(a0="7"), Observed("ledger:acct-17", "6"))
    assert decision.outcome is ReconciliationOutcome.PERMANENTLY_AMBIGUOUS
    assert decision.reason == "negative-only-aggregate-regressed"
    assert decision.evidence_class == ReadbackResult.CONFLICT.value


def test_a_key_mismatch_is_ambiguous_even_when_the_values_are_equal():
    decision = _decide(_baseline(), Observed("ledger:acct-18", "7"))
    assert decision.outcome is ReconciliationOutcome.PERMANENTLY_AMBIGUOUS
    assert decision.reason == "negative-only-aggregate-key-mismatch"


@pytest.mark.parametrize(
    "observation",
    [
        None,
        Observed("ledger:acct-17", 7),          # an int, not an exact string
        Observed("ledger:acct-17", 7.0),
        Observed("ledger:acct-17", "7.0"),
        Observed("ledger:acct-17", "-1"),
        Observed("ledger:acct-17", "07"),
        Observed("ledger:acct-17", ""),
        Observed("ledger:acct-17", "1" * 65),
        Observed(None, "7"),
        Observed("", "7"),
    ],
)
def test_an_unusable_observation_is_no_evidence(observation):
    decision = _decide(_baseline(), observation)
    assert decision.outcome is ReconciliationOutcome.RETRY
    assert decision.evidence_class == ReadbackResult.UNKNOWN.value


@pytest.mark.parametrize(
    ("key", "a0", "d"),
    [("ledger:acct-17", "07", "1"), ("ledger:acct-17", "7", "0"),
     ("", "7", "1"), ("ledger:acct-17", 7, "1")],
    ids=["a0-not-exact", "d-zero", "key-empty", "a0-int"],
)
def test_a_recorded_baseline_that_is_not_exact_is_a_contract_error(key, a0, d):
    """Never decided on: the record is corrupt, not the evidence."""
    with pytest.raises(ConnectorContractError):
        classify_aggregate(
            aggregate_key=key, a0=a0, d=d, observation=Observed("ledger:acct-17", "7")
        )


@pytest.mark.parametrize("a1", ["0", "6", "7", "8", "9", "1000", str(TWO_53 + 7)])
@pytest.mark.parametrize("key", ["ledger:acct-17", "ledger:other"])
def test_the_aggregate_never_confirms(a1, key):
    assert _decide(_baseline(a0="7", d="2"), Observed(key, a1)).outcome is not (
        ReconciliationOutcome.CONFIRMED
    )


# ===========================================================================
# c. The record's versioned aggregate baseline
# ===========================================================================


@pytest.mark.parametrize(
    "field,value",
    [
        ("a0", "07"), ("a0", "-1"), ("a0", "1.5"), ("a0", ""), ("a0", "1" * 65),
        ("d", "0"), ("d", "-1"), ("d", "01"),
        ("aggregate_key", ""),
        ("baseline_schema_version", "aep.aggregate-baseline/2"),
    ],
)
def test_the_baseline_refuses_inexact_or_unknown_shapes(field, value):
    raw = _baseline().model_dump()
    raw[field] = value
    with pytest.raises(ValueError):
        AggregateBaseline.model_validate(raw)


def test_the_baseline_refuses_numbers_where_strings_are_required():
    raw = _baseline().model_dump()
    raw["a0"] = 7
    with pytest.raises(ValueError):
        AggregateBaseline.model_validate(raw)


def _raw_intent(intent_id, *, prepared_at, baseline=None):
    transition = IntentAuditEntry(
        old_state="NONE",
        new_state=IntentStatus.ABOUT_TO_FIRE,
        redis_time=prepared_at,
        actor="runner:test-fixture",
        reason="write-ahead-before-dispatch",
        evidence_hash=hashlib.sha256(b"fixture").hexdigest(),
    )
    raw = {
        "intent_id": intent_id,
        "step_id": "charge-card",
        "attempt": 1,
        "connector": CONNECTOR_NAME,
        "target": "customer-redacted-17",
        "request_fingerprint": "c" * 64,
        "correlation_id": str(uuid.uuid4()),
        "status": IntentStatus.ABOUT_TO_FIRE,
        "prepared_at": prepared_at,
        "client_timeout_seconds": 1,
        "settlement_lag_seconds": 0,
        "reconcile_after": prepared_at + 16,
        "prepared_state_version": 1,
        "external_reference": None,
        "last_observation": None,
        "reconciliation": None,
        "transitions": [transition.model_dump()],
        "risk_acceptance_id": None,
    }
    if baseline is not None:
        raw["aggregate_baseline"] = baseline
    return raw


def test_a_previous_version_record_migrates_unchanged():
    """A record written before the baseline existed loads with no baseline
    and serializes to exactly the keys it was written with, so every existing
    record and every existing class's new record is byte-identical."""

    raw = json.loads(json.dumps(_raw_intent(str(uuid.uuid4()), prepared_at=1000.0)))
    record = IntentRecord.model_validate(raw)
    assert record.aggregate_baseline is None
    dumped = record.model_dump(mode="json")
    assert "aggregate_baseline" not in dumped
    assert set(dumped) - {"canonical_request_binding"} == set(raw)


def test_a_current_version_record_round_trips_its_baseline():
    baseline = _baseline(a0=str(TWO_53 + 1)).model_dump(mode="json")
    raw = _raw_intent(str(uuid.uuid4()), prepared_at=1000.0, baseline=baseline)
    record = IntentRecord.model_validate(raw)
    assert record.aggregate_baseline is not None
    assert record.aggregate_baseline.a0 == str(TWO_53 + 1)
    assert record.model_dump(mode="json")["aggregate_baseline"] == baseline


# ===========================================================================
# Helpers shared by the Redis-backed blocks
# ===========================================================================


def _policy(**overrides):
    values = {
        "client_timeout_seconds": 0.01,
        "settlement_lag_seconds": 0,
        "buffer_margin_seconds": 15,
        "lock_ttl_seconds": 16,
        "durability_timeout_ms": 100,
        "lease_acquire_attempts": 1,
    }
    values.update(overrides)
    return ConnectorPolicy(**values)


async def _seed_idle(storage_adapter, lock_manager):
    execution_id = str(uuid.uuid4())
    token = await lock_manager.acquire_lock(execution_id, ttl_seconds=60)
    assert token
    await storage_adapter.save_state(
        AEPExecutionState(execution_id=execution_id, status=AEPStatus.IDLE),
        expected_version=0,
        lock_token=token,
        ttl_seconds=3600,
    )
    assert await lock_manager.release_lock(execution_id, token)
    return execution_id


async def _seed_stale_about(redis_client, lock_manager, *, baseline, age=100.0):
    execution_id = str(uuid.uuid4())
    intent_id = str(uuid.uuid4())
    now = await IntentLedgerStore(redis_client).redis_time()
    raw_intent = _raw_intent(intent_id, prepared_at=now - age, baseline=baseline)
    state = AEPExecutionState(
        execution_id=execution_id,
        status=AEPStatus.PROCESSING,
        version=1,
        intent_ledger={intent_id: raw_intent},
    )
    token = await lock_manager.acquire_lock(execution_id, ttl_seconds=60)
    assert token
    payload = state.model_dump(mode="json")
    payload.pop("phase2_managed", None)
    await redis_client.set(
        f"aep:state:{execution_id}", json.dumps(payload), ex=31 * 24 * 60 * 60
    )
    assert await lock_manager.release_lock(execution_id, token)
    return execution_id, intent_id


class NegativeOnlyConnector:
    """A test-only NEGATIVE_ONLY connector over the scripted mock connector.

    ``mutate`` is the mock's; the aggregate is scripted per call, and each
    read records whether the execution lease was held and whether an intent
    already existed at that moment (step e's ordering requirement).
    """

    test_only = True
    reconciliation_capability = NEG

    def __init__(self, inner, *, redis_client=None, values=(), key="ledger:acct-17",
                 increment=1):
        self._inner = inner
        self.connector_identity = inner.connector_identity
        self.connector_operation = inner.connector_operation
        self.endpoint_profile_id = inner.endpoint_profile_id
        self.endpoint_profile_version = inner.endpoint_profile_version
        self.aggregate_increment = increment
        self._values = list(values)
        self._key = key
        self._redis = redis_client
        self.reads: list[dict] = []
        self.mutate_calls = 0
        self.read_back_calls = 0
        self.execution_id: str | None = None

    async def mutate(self, *, dispatch, client_timeout):
        self.mutate_calls += 1
        return await self._inner.mutate(dispatch=dispatch, client_timeout=client_timeout)

    async def read_back(self, *, context, readback_timeout):
        self.read_back_calls += 1
        raise AssertionError("a NEGATIVE_ONLY connector is never read back by request")

    async def read_aggregate(self, *, target, readback_timeout):
        entry = {"target": target}
        if self._redis is not None and self.execution_id is not None:
            entry["lease_held"] = (
                await self._redis.get(f"aep:lock:{self.execution_id}") is not None
            )
            state = await IntentLedgerStore(self._redis).get_execution(self.execution_id)
            entry["intents_at_read"] = 0 if state is None else len(state.intent_ledger)
        self.reads.append(entry)
        value = self._values.pop(0)
        if isinstance(value, BaseException):
            raise value
        if isinstance(value, Observed):
            return value
        return Observed(self._key, value)


def _runner(redis_client, lock_manager, connector, **kwargs):
    return WriteAheadRunner(
        store=IntentLedgerStore(redis_client),
        lock_manager=lock_manager,
        connector=connector,
        barrier=FakeDurabilityBarrier(),
        policy=_policy(),
        connector_name=CONNECTOR_NAME,
        binding_service=_binding_service(),
        allow_test_barrier=True,
        allow_test_dispatch=True,
        **kwargs,
    )


def _recovery(redis_client, lock_manager, connector):
    return IntentRecoveryService(
        store=IntentLedgerStore(redis_client),
        lock_manager=lock_manager,
        connectors={
            CONNECTOR_NAME: RecoveryConnectorConfig(
                connector=connector, barrier=FakeDurabilityBarrier(), policy=_policy()
            )
        },
    )


# ===========================================================================
# d. The Lua write path
# ===========================================================================


async def _create(redis_client, lock_manager, execution_id, *, baseline, require):
    store = IntentLedgerStore(redis_client)
    current = await store.get_execution(execution_id)
    token = await lock_manager.acquire_lock(execution_id, ttl_seconds=60)
    service = _binding_service()
    now = await store.redis_time()
    intent_id = str(uuid.uuid4())
    correlation_id = str(uuid.uuid4())
    created_ms = int(now * 1000)
    prepared = await service.prepare(
        execution_id=execution_id,
        step_id="charge-card",
        intent_id=intent_id,
        correlation_id=correlation_id,
        request=_request(),
        created_at_ms=created_ms,
        intent_creation_not_after_ms=created_ms + 5_000,
        dispatch_material_not_after_ms=created_ms + 20_000,
        retention_not_after_ms=created_ms + store.unresolved_ttl_seconds * 1000 + 60_000,
    )
    record = await store.create_intent(
        execution_id=execution_id,
        expected_version=current.version,
        lock_token=token,
        step_id="charge-card",
        connector=CONNECTOR_NAME,
        target=prepared.binding.safe_descriptor.redacted_target,
        request_fingerprint=prepared.binding.request_fingerprint,
        request_binding=prepared.binding,
        client_timeout_seconds=0.01,
        settlement_lag_seconds=0,
        buffer_margin_seconds=15,
        actor="test",
        intent_id=intent_id,
        correlation_id=correlation_id,
        aggregate_baseline=baseline,
        require_aggregate_baseline=require,
    )
    return store, token, record


@pytest.mark.asyncio
async def test_lua_refuses_a_declared_intent_without_a_baseline(
    redis_client, storage_adapter, lock_manager
):
    execution_id = await _seed_idle(storage_adapter, lock_manager)
    with pytest.raises(AggregateBaselineError):
        await _create(redis_client, lock_manager, execution_id, baseline=None, require=True)
    state = await IntentLedgerStore(redis_client).get_execution(execution_id)
    assert state.intent_ledger == {}


@pytest.mark.asyncio
async def test_lua_writes_the_baseline_in_the_intent_cas(
    redis_client, storage_adapter, lock_manager
):
    execution_id = await _seed_idle(storage_adapter, lock_manager)
    baseline = _baseline(a0=str(TWO_53))
    _, _, record = await _create(
        redis_client, lock_manager, execution_id, baseline=baseline, require=True
    )
    raw = json.loads(await redis_client.get(f"aep:state:{execution_id}"))
    stored = raw["intent_ledger"][record.intent_id]
    assert stored["status"] == IntentStatus.ABOUT_TO_FIRE.value
    assert stored["aggregate_baseline"] == baseline.model_dump(mode="json")
    assert isinstance(stored["aggregate_baseline"]["a0"], str)


@pytest.mark.asyncio
async def test_lua_treats_2_53_and_its_successor_as_different_values(
    redis_client, storage_adapter, lock_manager
):
    """The baseline is immutable in Lua; an edit of a0 from 2**53 to 2**53+1
    must be refused, which only a string comparison can see."""

    execution_id = await _seed_idle(storage_adapter, lock_manager)
    store, token, record = await _create(
        redis_client, lock_manager, execution_id,
        baseline=_baseline(a0=str(TWO_53)), require=True,
    )
    current = await store.get_execution(execution_id)
    edited = record.model_copy(
        update={
            "aggregate_baseline": _baseline(a0=str(TWO_53 + 1)),
        }
    )
    resolved = await _resolution_candidate(store, current, edited)
    with pytest.raises(IntentInvariantError):
        await store.commit_transition(
            resolved,
            intent_id=record.intent_id,
            old_status=IntentStatus.ABOUT_TO_FIRE.value,
            new_status=IntentStatus.FAILED_CONFIRMED,
            expected_version=current.version,
            lock_token=token,
        )
    # Unchanged, the same transition is accepted: the refusal above was the
    # baseline edit and nothing else.
    accepted = await _resolution_candidate(store, current, record)
    await store.commit_transition(
        accepted,
        intent_id=record.intent_id,
        old_status=IntentStatus.ABOUT_TO_FIRE.value,
        new_status=IntentStatus.FAILED_CONFIRMED,
        expected_version=current.version,
        lock_token=token,
    )


async def _resolution_candidate(store, current, record):
    now = await store.redis_time()
    audit = IntentAuditEntry(
        old_state=IntentStatus.ABOUT_TO_FIRE.value,
        new_state=IntentStatus.FAILED_CONFIRMED,
        redis_time=now,
        actor="test",
        reason="test-resolution",
        evidence_hash=hashlib.sha256(b"x").hexdigest(),
    )
    updated = record.model_copy(
        update={
            "status": IntentStatus.FAILED_CONFIRMED,
            "transitions": (*record.transitions, audit),
        }
    )
    ledger = dict(current.intent_ledger)
    ledger[record.intent_id] = updated
    return Phase2ExecutionState.model_construct(
        **{
            **current.model_dump(),
            "intent_ledger": ledger,
            "version": current.version + 1,
            "updated_at": now,
        }
    )


@pytest.mark.asyncio
async def test_lua_refuses_a_numeric_a0_even_if_python_validation_is_bypassed(
    redis_client, storage_adapter, lock_manager
):
    execution_id = await _seed_idle(storage_adapter, lock_manager)
    with pytest.raises(AggregateBaselineError):
        await _create(
            redis_client, lock_manager, execution_id,
            baseline=AggregateBaseline.model_construct(
                baseline_schema_version=AGGREGATE_BASELINE_SCHEMA_VERSION,
                aggregate_key="ledger:acct-17",
                a0=TWO_53 + 1,
                d="1",
            ),
            require=False,
        )


@pytest.mark.asyncio
async def test_cjson_numbers_cannot_tell_2_53_from_its_successor(redis_client):
    """Why the baseline is a string: Lua's cjson decodes JSON numbers to
    doubles, under which the two values are equal."""

    equal = await redis_client.eval(
        "return tostring(cjson.decode('[9007199254740992]')[1] == "
        "cjson.decode('[9007199254740993]')[1])",
        0,
    )
    assert (equal.decode() if isinstance(equal, bytes) else equal) == "true"


# ===========================================================================
# e. The runner
# ===========================================================================


async def _run(redis_client, lock_manager, storage_adapter, connector, **kwargs):
    execution_id = await _seed_idle(storage_adapter, lock_manager)
    connector.execution_id = execution_id
    runner = _runner(redis_client, lock_manager, connector, **kwargs)
    return execution_id, runner


@pytest.mark.asyncio
async def test_runner_reads_a0_under_the_lease_before_the_intent_exists(
    redis_client, storage_adapter, lock_manager
):
    harness = MockConnectorHarness()
    harness.enqueue_call(ResponseMode.DEFINITIVE_SUCCESS)
    connector = NegativeOnlyConnector(
        harness.connector, redis_client=redis_client, values=[str(TWO_53 + 1)]
    )
    execution_id, runner = await _run(redis_client, lock_manager, storage_adapter, connector)
    record = await runner.execute(
        execution_id=execution_id, step_id="charge-card", request=_request()
    )
    assert connector.reads == [
        {"target": record.target, "lease_held": True, "intents_at_read": 0}
    ]
    assert connector.mutate_calls == 1
    assert record.aggregate_baseline == _baseline(a0=str(TWO_53 + 1))


@pytest.mark.parametrize(
    "value",
    [
        RuntimeError("aggregate endpoint down"),
        Observed(None, "7"),
        Observed("", "7"),
        Observed("ledger:acct-17", 7),
        Observed("ledger:acct-17", "07"),
        None,
        Observed("ledger acct 17!", "7"),
    ],
    ids=["read-raises", "key-none", "key-empty", "value-int", "value-not-exact",
         "no-observation", "key-unsafe-to-persist"],
)
@pytest.mark.asyncio
async def test_runner_does_not_dispatch_without_a_usable_baseline(
    redis_client, storage_adapter, lock_manager, value
):
    harness = MockConnectorHarness()
    connector = NegativeOnlyConnector(harness.connector, values=[value])
    if value is None:
        connector._values = [Observed("ledger:acct-17", None)]
    execution_id, runner = await _run(redis_client, lock_manager, storage_adapter, connector)
    with pytest.raises(WriteAheadWorkflowError, match="aggregate-baseline"):
        await runner.execute(
            execution_id=execution_id, step_id="charge-card", request=_request()
        )
    assert connector.mutate_calls == 0
    state = await IntentLedgerStore(redis_client).get_execution(execution_id)
    assert state.intent_ledger == {}


@pytest.mark.parametrize("increment", [0, -1, "1", None, True])
@pytest.mark.asyncio
async def test_runner_does_not_dispatch_without_a_declared_increment(
    redis_client, storage_adapter, lock_manager, increment
):
    harness = MockConnectorHarness()
    connector = NegativeOnlyConnector(harness.connector, values=["7"], increment=increment)
    execution_id, runner = await _run(redis_client, lock_manager, storage_adapter, connector)
    with pytest.raises(WriteAheadWorkflowError, match="aggregate-baseline"):
        await runner.execute(
            execution_id=execution_id, step_id="charge-card", request=_request()
        )
    assert connector.reads == [] and connector.mutate_calls == 0


class _NoAggregateRead(NegativeOnlyConnector):
    """Declares NEGATIVE_ONLY but exposes no way to read the aggregate."""

    read_aggregate = None


@pytest.mark.asyncio
async def test_runner_does_not_dispatch_when_the_connector_cannot_read_an_aggregate(
    redis_client, storage_adapter, lock_manager
):
    harness = MockConnectorHarness()
    connector = _NoAggregateRead(harness.connector, values=["7"])
    execution_id, runner = await _run(redis_client, lock_manager, storage_adapter, connector)
    with pytest.raises(WriteAheadWorkflowError, match="no-aggregate-read"):
        await runner.execute(
            execution_id=execution_id, step_id="charge-card", request=_request()
        )
    assert connector.mutate_calls == 0
    state = await IntentLedgerStore(redis_client).get_execution(execution_id)
    assert state.intent_ledger == {}


class _Crash(BaseException):
    pass


class _CrashAt:
    def __init__(self, point):
        self.point = point
        self.reached: list = []

    async def checkpoint(self, point):
        self.reached.append(point)
        if point is self.point:
            raise _Crash(point)


@pytest.mark.asyncio
async def test_a_crash_between_the_a0_read_and_the_intent_cas_leaves_no_effect(
    redis_client, storage_adapter, lock_manager
):
    harness = MockConnectorHarness()
    connector = NegativeOnlyConnector(harness.connector, values=["7"])
    injector = _CrashAt(HarnessCrashPoint.AFTER_AGGREGATE_READ_BEFORE_INTENT_CAS)
    execution_id, runner = await _run(
        redis_client, lock_manager, storage_adapter, connector,
        crash_injector=injector, crash_point_enum=HarnessCrashPoint,
    )
    with pytest.raises(_Crash):
        await runner.execute(
            execution_id=execution_id, step_id="charge-card", request=_request()
        )
    assert len(connector.reads) == 1
    assert connector.mutate_calls == 0
    state = await IntentLedgerStore(redis_client).get_execution(execution_id)
    assert state.intent_ledger == {}
    # The boundary sits after the lease and before the CAS.
    order = [point.name for point in injector.reached]
    assert order.index("AFTER_LEASE_ACQUISITION_BEFORE_INTENT_CAS") < order.index(
        "AFTER_AGGREGATE_READ_BEFORE_INTENT_CAS"
    )


class _ExistingClassWithAggregate(NegativeOnlyConnector):
    """An AUTHORITATIVE connector that happens to expose an aggregate: the
    runner must not read it, so existing classes behave exactly as before."""

    reconciliation_capability = ReconciliationCapability.AUTHORITATIVE_READBACK


@pytest.mark.asyncio
async def test_existing_classes_never_read_an_aggregate(
    redis_client, storage_adapter, lock_manager
):
    harness = MockConnectorHarness()
    harness.enqueue_call(ResponseMode.DEFINITIVE_SUCCESS)
    connector = _ExistingClassWithAggregate(harness.connector, values=["7"])
    execution_id, runner = await _run(redis_client, lock_manager, storage_adapter, connector)
    record = await runner.execute(
        execution_id=execution_id, step_id="charge-card", request=_request()
    )
    assert connector.reads == []
    assert record.aggregate_baseline is None
    raw = json.loads(await redis_client.get(f"aep:state:{execution_id}"))
    assert "aggregate_baseline" not in raw["intent_ledger"][record.intent_id]


# ===========================================================================
# f. Recovery
# ===========================================================================


async def _recover(redis_client, lock_manager, values, *, baseline=None, age=100.0,
                   key="ledger:acct-17"):
    baseline_raw = (
        None if baseline is False else (baseline or _baseline()).model_dump(mode="json")
    )
    execution_id, intent_id = await _seed_stale_about(
        redis_client, lock_manager, baseline=baseline_raw, age=age
    )
    harness = MockConnectorHarness()
    connector = NegativeOnlyConnector(harness.connector, values=values, key=key)
    result = await _recovery(redis_client, lock_manager, connector).recover_intent(
        execution_id, intent_id
    )
    state = await IntentLedgerStore(redis_client).get_execution(execution_id)
    return result, state.intent_ledger[intent_id], connector


@pytest.mark.asyncio
async def test_recovery_refutes_an_unchanged_aggregate(redis_client, lock_manager):
    result, intent, connector = await _recover(redis_client, lock_manager, ["7"])
    assert result.status is IntentStatus.FAILED_CONFIRMED
    assert intent.transitions[-1].reason == "negative-only-aggregate-unchanged"
    assert connector.reads == [{"target": "customer-redacted-17"}]
    assert connector.read_back_calls == 0 and connector.mutate_calls == 0


@pytest.mark.asyncio
async def test_recovery_escalates_an_advanced_aggregate_without_spending_budget(
    redis_client, lock_manager
):
    result, intent, connector = await _recover(redis_client, lock_manager, ["8"])
    assert result.status is IntentStatus.PERMANENTLY_AMBIGUOUS
    assert intent.transitions[-1].reason == "negative-only-aggregate-advanced"
    assert len(connector.reads) == 1


@pytest.mark.asyncio
async def test_recovery_2_53_successor_is_not_refuted(redis_client, lock_manager):
    result, intent, _ = await _recover(
        redis_client, lock_manager, [str(TWO_53 + 1)], baseline=_baseline(a0=str(TWO_53))
    )
    assert result.status is IntentStatus.PERMANENTLY_AMBIGUOUS
    assert intent.transitions[-1].reason == "negative-only-aggregate-advanced"


@pytest.mark.asyncio
async def test_recovery_records_a_non_monotone_aggregate_and_escalates(
    redis_client, lock_manager
):
    result, intent, _ = await _recover(redis_client, lock_manager, ["6"])
    assert result.status is IntentStatus.PERMANENTLY_AMBIGUOUS
    assert intent.transitions[-1].reason == "negative-only-aggregate-regressed"
    assert intent.last_observation.evidence_class == ReadbackResult.CONFLICT.value


@pytest.mark.asyncio
async def test_recovery_key_mismatch_is_ambiguous_never_refuted(redis_client, lock_manager):
    result, intent, _ = await _recover(
        redis_client, lock_manager, ["7"], key="ledger:somewhere-else"
    )
    assert result.status is IntentStatus.PERMANENTLY_AMBIGUOUS
    assert intent.transitions[-1].reason == "negative-only-aggregate-key-mismatch"


@pytest.mark.asyncio
async def test_recovery_retries_a_failed_read_within_budget(redis_client, lock_manager):
    result, intent, connector = await _recover(
        redis_client, lock_manager, [RuntimeError("aggregate endpoint down")]
    )
    assert len(connector.reads) == 1 and connector.read_back_calls == 0
    assert result.status is IntentStatus.FIRED_UNCONFIRMED
    assert intent.reconciliation.attempt_count == 1
    assert intent.reconciliation.last_evidence_class == ReadbackResult.UNKNOWN.value


@pytest.mark.asyncio
async def test_recovery_without_a_recorded_baseline_never_reads_and_escalates(
    redis_client, lock_manager
):
    result, intent, connector = await _recover(redis_client, lock_manager, ["7"], baseline=False)
    assert result.status is IntentStatus.PERMANENTLY_AMBIGUOUS
    assert result.readback_performed is False
    assert intent.transitions[-1].reason == "negative-only-baseline-missing"
    assert connector.reads == []


@pytest.mark.asyncio
async def test_recovery_never_reads_a1_before_reconcile_after(
    redis_client, lock_manager, monkeypatch
):
    """Eligibility already enforces this; the NEGATIVE_ONLY branch checks it
    again itself, so a change to eligibility cannot make a1 early."""

    monkeypatch.setattr(IntentRecoveryService, "_eligible", staticmethod(lambda i, n: True))
    result, intent, connector = await _recover(redis_client, lock_manager, ["7"], age=1.0)
    assert result is None
    assert connector.reads == []
    assert intent.status is not IntentStatus.FAILED_CONFIRMED


@pytest.mark.asyncio
async def test_recovery_lets_process_death_during_the_a1_read_propagate(
    redis_client, lock_manager
):
    """A crash is not an unusable read: it must not become UNKNOWN."""
    with pytest.raises(_Crash):
        await _recover(redis_client, lock_manager, [_Crash("killed mid-read")])

