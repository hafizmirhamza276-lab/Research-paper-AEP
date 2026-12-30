"""The EVALUATION composition every harness process builds.

Amendment C2: *"Every harness-driven run -- including every crash point --
executes the workflow in EVALUATION mode with no test flags."* Session 1's
report named ``experiments/mock_api/tests/test_evaluation_dispatch.py``
``_evaluation_runner`` as the composition the crash matrix should be ported to.
This is that composition, moved out of a test module so that worker processes,
the recovery process, and the tests all build the same one.

What "no test flags" means concretely, and what a test here asserts:

* ``mode=DispatchMode.EVALUATION`` -- so ``validate_startup`` takes the branch
  that shares every requirement with ``PRODUCTION``;
* neither of the two test-authorisation keywords ``WriteAheadRunner`` accepts
  is passed anywhere in this package, so both keep their ``False`` defaults --
  a property enforced by a source gate in ``tests/test_composition.py`` rather
  than by discipline, which is why they are not spelled out here;
* the barrier is ``RealWaitAofDurabilityBarrier`` -- real ``WAITAOF`` against
  real Redis 7.2 with AOF;
* the vault is ``EvaluationRedisRequestVault`` -- durable, ``test_only=False``,
  with its two declared weaknesses (shared trust domain, operator-supplied
  keys) recorded in ``docs/22-formal-model.md``;
* the connector is a real HTTP client to a MockLegacyAPI in another process.

The only respect in which this differs from ``PRODUCTION`` is the connector
endpoint, and that is enforced by ``WriteAheadRunner.validate_startup`` rather
than promised here.

**Key material.** The evaluation vault and the commitment keyring take
operator-supplied keys. They are derived deterministically from the run id so
that a run is reproducible, and they are *never* written to the run log -- only
their key ids are. They protect nothing of value: the workload carries no real
secret. That is a property of the workload, not a licence to treat this as a
production key path.
"""

from __future__ import annotations

import hashlib
from typing import Any, Callable, Mapping

from aep_core.core.connector_contract import ReconciliationCapability
from aep_core.core.durability import RealWaitAofDurabilityBarrier
from aep_core.core.intent_recovery import (
    IntentRecoveryService,
    RecoveryConnectorConfig,
)
from aep_core.core.intent_workflow import DispatchMode, WriteAheadRunner
from aep_core.core.intents import IntentLedgerStore
from aep_core.core.locks import DistributedLockManager
from aep_core.core.request_binding import CommitmentKeyring, RequestBindingService
from aep_core.core.request_vault import EvaluationRedisRequestVault
from aep_core.core.storage import AEPExecutionState, AEPStatus, RedisStorageAdapter

from experiments.baselines import (
    b0_naive_retry,
    b1_lease_only,
    b2_cas_only,
    b4_durable_workflow,
    b4cr_combined,
)
from experiments.baselines.b3_no_barrier import NoBarrierDurabilityBarrier
from experiments.baselines.b3c_status_check import StatusCheckBarrier
from experiments.baselines.common import acquire_lease_or_wait
from experiments.baselines.contract import SystemId
from experiments.baselines.crash_points import BaselineCrashPoint
from experiments.baselines.intent_classifier import NO_INTENT, classify_intent_state
from experiments.harness.crash_points import CrashPoint
from experiments.harness.workload import (
    CONNECTOR_OPERATION,
    WorkloadItem,
    harness_profile,
    identity_descriptor,
    index_by_execution_id,
)
from experiments.mock_api.client import MockLegacyApiConnector
from experiments.mock_api.config import load_config

#: Capability classes whose connectors read a monotone aggregate.
#: Imported from the production contract so this module shares the same table
#: the protocol uses, rather than maintaining a local copy.
from aep_core.core.connector_contract import AGGREGATE_READBACK_CAPABILITIES

#: The systems that are ``WriteAheadRunner``. They differ in the barrier.
INTENT_SYSTEMS = (
    SystemId.AEP_FULL,
    SystemId.B3_INTENT_NO_BARRIER,
    SystemId.B3C_INTENT_STATUS_CHECK,
)

#: The systems that are ``DurableWorkflowRunner``.
DURABLE_WORKFLOW_SYSTEMS = (
    SystemId.B4_DURABLE_WORKFLOW,
    SystemId.B4B_DURABLE_WORKFLOW_AT_MOST_ONCE,
    SystemId.B4C_DURABLE_WORKFLOW_RECORDS_UNKNOWN,
    SystemId.B4R_DURABLE_WORKFLOW_READBACK,
)

VAULT_KEY_ID = "eval-vault-key-1"
COMMITMENT_KEY_ID = "eval-commitment-key-1"


class AggregateLoggingConnector:
    """A harness-side wrapper around :class:`MockLegacyApiConnector`.

    Intercepts :meth:`read_aggregate` calls to log each read as an
    ``aggregate_read`` event in the run log, and passes everything else
    through to the inner connector unchanged.  Used ONLY when
    ``declared_capability`` is set on the run configuration.
    """

    #: Delegate attribute access for attributes this wrapper does not override.
    def __init__(
        self,
        inner: MockLegacyApiConnector,
        *,
        emit: Any,
        role: str,
    ) -> None:
        self._inner = inner
        self._emit = emit
        self._role = role

    def __getattr__(self, name: str) -> Any:  # pragma: no cover -- delegation
        return getattr(self._inner, name)

    async def read_aggregate(
        self, *, target: str, readback_timeout: float
    ) -> Any:
        """Read and log the aggregate for ``target``."""
        # execution_id is encoded in the target by the workload module:
        # target = "account-{execution_id}"
        execution_id = target[len("account-"):] if target.startswith("account-") else target
        try:
            obs = await self._inner.read_aggregate(
                target=target, readback_timeout=readback_timeout
            )
            self._emit(
                "aggregate_read",
                execution_id=execution_id,
                role=self._role,
                target=target,
                aggregate_key=obs.aggregate_key,
                value=obs.value,
                ok=True,
                error=None,
            )
            return obs
        except Exception as error:
            self._emit(
                "aggregate_read",
                execution_id=execution_id,
                role=self._role,
                target=target,
                aggregate_key=None,
                value=None,
                ok=False,
                error=str(error),
            )
            raise

    async def mutate(self, **kwargs: Any) -> Any:
        return await self._inner.mutate(**kwargs)

    async def transmit(self, **kwargs: Any) -> Any:
        return await self._inner.transmit(**kwargs)

    async def read_back(self, **kwargs: Any) -> Any:
        return await self._inner.read_back(**kwargs)

    async def aclose(self) -> None:
        await self._inner.aclose()

#: Every Redis key prefix this harness is responsible for creating. Used by
#: the run's own cleanup, which is scoped to the executions it created rather
#: than to the namespace -- ``aep:*`` is the namespace AEP uses in production.
RUN_KEY_PREFIXES = ("aep:state:", "aep:lock:", "aep:dispatch-auth:")


def derive_key(run_id: str, purpose: str) -> bytes:
    """32 bytes of deterministic key material for one run and one purpose."""
    return hashlib.sha256(f"aep-harness|{run_id}|{purpose}".encode("utf-8")).digest()


def endpoint_capability(config) -> ReconciliationCapability:
    """The endpoint's *declared* reconciliation capability.

    When ``config.declared_capability`` is set it overrides the value from the
    mock configuration file; this is what lets the N1 arm tell the connector
    it speaks NEGATIVE_ONLY_READBACK while the physical endpoint's mock config
    still carries NO_READBACK.  When it is ``None`` the capability is read from
    the mock API's configuration file, exactly as before.

    Nothing else from the mock config file reaches the connector -- in
    particular not ``ledger_path``.
    """
    if getattr(config, "declared_capability", None) is not None:
        return ReconciliationCapability(config.declared_capability)
    return load_config(config.mock_api_config_path).endpoint(config.endpoint).response_class


def build_connector(
    config,
    *,
    items: Mapping[str, WorkloadItem] | None = None,
    client: Any = None,
    emit: Any = None,
    role: str = "worker",
) -> MockLegacyApiConnector | AggregateLoggingConnector:
    """The evaluation connector, optionally able to describe past mutations.

    When ``items`` is supplied the connector can answer an
    ``ORACLE_FINGERPRINT`` read-back, because it can reconstruct the identity
    of the mutation an execution made from the execution id alone. It sends
    that description on every read-back regardless of the run's keying; the
    service decides which input it consults.

    When ``emit`` is provided and the run declares a capability in
    :data:`AGGREGATE_READBACK_CAPABILITIES`, the returned connector is wrapped
    in :class:`AggregateLoggingConnector` which records every aggregate read as
    an ``aggregate_read`` event.  The wrapper is used ONLY in this case, so
    existing runs that do not set ``declared_capability`` are unaffected.
    """
    resolver: Callable[[Any], Mapping[str, Any]] | None = None
    if items:
        lookup = dict(items)

        def resolve(context) -> Mapping[str, Any]:
            item = lookup.get(context.execution_id)
            if item is None:
                raise KeyError(
                    f"no workload item for execution {context.execution_id!r}; "
                    "the connector cannot describe a mutation it never made"
                )
            return identity_descriptor(item)

        resolver = resolve

    capability = endpoint_capability(config)
    # Pass aggregate_increment when the class reads an aggregate (N1).
    aggregate_increment: int | None = None
    if capability in AGGREGATE_READBACK_CAPABILITIES:
        ep_config = load_config(config.mock_api_config_path).endpoint(config.endpoint)
        if ep_config.aggregate is not None:
            aggregate_increment = ep_config.aggregate.increment

    profile = harness_profile()
    inner = MockLegacyApiConnector(
        base_url=config.mock_api_base_url,
        endpoint=config.endpoint,
        reconciliation_capability=capability,
        connector_identity=profile.connector_identity,
        connector_operation=profile.connector_operation,
        endpoint_profile_id=profile.endpoint_profile_id,
        endpoint_profile_version=profile.endpoint_profile_version,
        client=client,
        readback_identity_resolver=resolver,
        aggregate_increment=aggregate_increment,
    )

    # Wrap with the logging adapter only when both conditions hold: the run
    # declares a capability (N1 arm only) and an event emitter was supplied.
    if emit is not None and getattr(config, "declared_capability", None) is not None:
        return AggregateLoggingConnector(inner, emit=emit, role=role)
    return inner


def build_binding_service(config, redis_client) -> RequestBindingService:
    """Durable evaluation vault plus a dedicated commitment keyring."""
    return RequestBindingService(
        profile=harness_profile(),
        commitment_keys=CommitmentKeyring(
            keys={COMMITMENT_KEY_ID: derive_key(config.run_id, "commitment")},
            active_key_id=COMMITMENT_KEY_ID,
        ),
        vault=EvaluationRedisRequestVault(
            redis_client=redis_client,
            encryption_keys={VAULT_KEY_ID: derive_key(config.run_id, "vault")},
            active_key_id=VAULT_KEY_ID,
        ),
    )


def build_barrier(config):
    """The durability barrier the run's system declares it has.

    B3 gets the ablated barrier from ``experiments/baselines/b3_no_barrier.py`` --
    same startup validation, no per-dispatch ``WAITAOF``. Selecting it from the
    descriptor rather than from a flag means "B3 has no barrier" is read from
    the same table the paper prints. B3c has no barrier either and reads Redis's
    persistence status in its place (``b3c_status_check.py``).
    """
    if config.system is SystemId.B3C_INTENT_STATUS_CHECK:
        return StatusCheckBarrier()
    if not config.descriptor.uses_durability_barrier:
        return NoBarrierDurabilityBarrier()
    return RealWaitAofDurabilityBarrier()


def build_runner(
    config,
    *,
    redis_client,
    lock_manager: DistributedLockManager,
    connector,
    crash_injector=None,
) -> WriteAheadRunner:
    """The runner AEP-full, B3 and B3c execute with. No test authorisation exists."""
    barrier, policy = build_barrier(config), config.policy()
    if isinstance(barrier, StatusCheckBarrier):  # it checks again before the call
        connector = barrier.guard(connector, redis_client, policy.durability_timeout_ms)
    return WriteAheadRunner(
        store=IntentLedgerStore(redis_client),
        lock_manager=lock_manager,
        connector=connector,
        barrier=barrier,
        policy=policy,
        connector_name=CONNECTOR_OPERATION,
        binding_service=build_binding_service(config, redis_client),
        crash_injector=crash_injector,
        crash_point_enum=CrashPoint if crash_injector is not None else None,
        mode=DispatchMode.EVALUATION,
    )


class _IntentSystemAdapter:
    """Present ``WriteAheadRunner`` through the baselines' outcome vocabulary.

    AEP-full and B3 return an ``IntentRecord``; the baselines return an
    ``ExecutionOutcome``. The worker should not have to know which, so the two
    protocol systems are wrapped rather than the four baselines being made to
    imitate an intent ledger they do not have.
    """

    def __init__(self, runner: WriteAheadRunner, system: SystemId) -> None:
        self.runner = runner
        self.system = system

    @property
    def mode(self):
        return self.runner.mode

    @property
    def barrier(self):
        return self.runner.barrier

    @property
    def binding_service(self):
        return self.runner.binding_service

    async def validate_startup(self) -> None:
        await self.runner.validate_startup()

    async def execute(self, *, execution_id: str, step_id: str, request):
        resolved = await self.runner.execute(
            execution_id=execution_id, step_id=step_id, request=request
        )
        return classify_intent_state(
            resolved.status.value,
            system=self.system,
            execution_id=execution_id,
            # One transmission per intent, by construction. It is asserted by
            # the ledger cross-check rather than counted here: this number is
            # what the protocol *claims*, and the oracle is what checks it.
            dispatch_attempts=1,
            intent_id=resolved.intent_id,
        )


def build_system(
    config,
    *,
    redis_client,
    lock_manager: DistributedLockManager,
    connector,
    crash_injector=None,
):
    """The runner for whichever of the six systems this run measures."""
    system = config.system
    if system in INTENT_SYSTEMS:
        return _IntentSystemAdapter(
            build_runner(
                config,
                redis_client=redis_client,
                lock_manager=lock_manager,
                connector=connector,
                crash_injector=crash_injector,
            ),
            system,
        )

    shared = {
        "redis_client": redis_client,
        "connector": connector,
        "profile": harness_profile(),
        "policy": config.policy(),
        "max_attempts": config.max_dispatch_attempts,
        "crash_injector": crash_injector,
        "crash_point_enum": (
            BaselineCrashPoint if crash_injector is not None else None
        ),
    }
    if system is SystemId.B0_NAIVE_RETRY:
        return b0_naive_retry.NaiveRetryRunner(**shared)
    if system is SystemId.B1_LEASE_ONLY:
        return b1_lease_only.LeaseOnlyRunner(lock_manager=lock_manager, **shared)
    if system is SystemId.B2_CAS_ONLY:
        return b2_cas_only.CasOnlyRunner(
            lock_manager=lock_manager,
            storage_adapter=RedisStorageAdapter(redis_client),
            **shared,
        )
    if system is SystemId.B4CR_DURABLE_WORKFLOW_COMBINED:
        return b4cr_combined.CombinedWorkflowRunner(
            lock_manager=lock_manager,
            barrier=RealWaitAofDurabilityBarrier(),
            # AEP-full's recovery stops asking when the run's deadline has passed.
            keep_asking_seconds=config.recovery_deadline_seconds,
            **shared,
        )
    if system in DURABLE_WORKFLOW_SYSTEMS:
        # One class for the family. B4b's Maximum Attempts = 1 is read
        # from the descriptor's `redispatches_on_replay`, so "B4b does not
        # re-send" is the same fact the paper's system table prints rather
        # than a second, independently maintained switch. The other two switches
        # come from the same table for the same reason: only B4c can declare that
        # it does not know, and only B4r sends a reference, which it does to ask.
        return b4_durable_workflow.DurableWorkflowRunner(
            lock_manager=lock_manager,
            barrier=RealWaitAofDurabilityBarrier(),
            system=system,
            activity_maximum_attempts=(
                b4_durable_workflow.UNLIMITED_ACTIVITY_ATTEMPTS
                if config.descriptor.redispatches_on_replay
                else 1
            ),
            records_unknown=config.descriptor.can_declare_ambiguity,
            reads_back_before_retry=config.descriptor.sends_client_reference,
            **shared,
        )
    raise KeyError(f"no runner is registered for {system}")


async def classify_execution(config, redis_client, execution_id: str):
    """What the run's system says about one execution, after everything.

    Read from whichever durable record that system keeps -- the intent ledger,
    a raw key, a fenced state, an event history -- and returned in the shared
    vocabulary the metrics use. This is the *only* place the harness looks at
    a system's internal state, and it never looks at the ground-truth ledger:
    keeping those two readers apart is what makes the reconciliation a check
    rather than a restatement.
    """
    system = config.system
    if system in INTENT_SYSTEMS:
        store = IntentLedgerStore(redis_client)
        try:
            state = await store.get_execution(execution_id)
        except Exception as error:  # noqa: BLE001 -- a corrupt state is a result
            return classify_intent_state(
                f"UNREADABLE:{type(error).__name__}",
                system=system,
                execution_id=execution_id,
            )
        if state is None or not state.intent_ledger:
            return classify_intent_state(
                NO_INTENT, system=system, execution_id=execution_id
            )
        intent = sorted(
            state.intent_ledger.values(), key=lambda item: item.prepared_at
        )[-1]
        return classify_intent_state(
            intent.status.value,
            system=system,
            execution_id=execution_id,
            intent_id=intent.intent_id,
        )

    if system in (*DURABLE_WORKFLOW_SYSTEMS, SystemId.B4CR_DURABLE_WORKFLOW_COMBINED):
        return await b4_durable_workflow.classify(
            redis_client, execution_id, system=system
        )

    classifier = {
        SystemId.B0_NAIVE_RETRY: b0_naive_retry.classify,
        SystemId.B1_LEASE_ONLY: b1_lease_only.classify,
        SystemId.B2_CAS_ONLY: b2_cas_only.classify,
    }[system]
    return await classifier(redis_client, execution_id)


def build_recovery_service(
    config,
    *,
    redis_client,
    lock_manager: DistributedLockManager,
    connector,
    scan_failure_alert=None,
    recovery_lag_alert=None,
    crash_injector=None,
) -> IntentRecoveryService:
    """The recovery loop, with its scan-failure stream wired to the run log.

    ``scan_failure_alert`` is the component ``reports/phase-report-1b`` F7
    said nothing in the repository consumed. Amendment C4 makes consuming it a
    requirement, and the runner measures the latency between poisoning an
    execution and this callback firing.
    """
    return IntentRecoveryService(
        store=IntentLedgerStore(redis_client),
        lock_manager=lock_manager,
        connectors={
            CONNECTOR_OPERATION: RecoveryConnectorConfig(
                connector=connector,
                barrier=RealWaitAofDurabilityBarrier(),
                policy=config.policy(),
            )
        },
        crash_injector=crash_injector,
        crash_point_enum=CrashPoint if crash_injector is not None else None,
        scan_failure_alert=scan_failure_alert,
        recovery_lag_alert=recovery_lag_alert,
    )


async def seed_execution_state(
    *,
    storage_adapter: RedisStorageAdapter,
    lock_manager,
    execution_id: str,
    lease_wait_seconds: float = 30.0,
) -> None:
    """Create the execution state the write-ahead workflow requires to exist.

    Idempotent, and it waits for the lease. Both were learned from the matrix
    rather than reasoned out (see
    ``experiments/harness/tests/test_seed_idempotence.py``): B2 is the only
    system that both uses the fenced write path and re-executes a crashed
    execution, so it is the only one that reaches this function twice for one
    execution id -- and when it did, ``expected_version=0`` raised
    ``StaleWriteError``, the re-execution never transmitted, and B2's cell
    reported lost effects instead of the duplicates it actually causes.
    """
    if await storage_adapter.get_state(execution_id) is not None:
        # Already seeded, and possibly already worked on. Re-seeding would
        # reset a version and a status that the run is about to be judged by.
        return
    token, _waited = await acquire_lease_or_wait(
        lock_manager,
        execution_id,
        ttl_seconds=60,
        wait_seconds=lease_wait_seconds,
    )
    try:
        if await storage_adapter.get_state(execution_id) is not None:
            # Another worker seeded it while this one waited for the lease.
            return
        await storage_adapter.save_state(
            AEPExecutionState(execution_id=execution_id, status=AEPStatus.IDLE),
            expected_version=0,
            lock_token=token,
            ttl_seconds=3600,
        )
    finally:
        await lock_manager.release_lock(execution_id, token)


async def delete_run_keys(redis_client, execution_ids) -> int:
    """Remove the keys one run created, and only those.

    Scoped to this run's execution identifiers rather than to ``aep:*``:
    ``aep:*`` is precisely the namespace AEP uses in production, so a
    namespace-wide sweep in a harness that a mis-pointed ``REDIS_URL`` could
    reach is the failure ``tests/conftest.py``'s marker guard exists to
    prevent. Vault objects are keyed by an opaque locator and are left to
    their own expiry.
    """
    keys: list[str] = []
    for execution_id in execution_ids:
        keys.append(f"aep:state:{execution_id}")
        keys.append(f"aep:lock:{execution_id}")
        # The baselines keep their records outside the protocol's namespace,
        # so the run has to name them here or a matrix would accumulate one
        # key per execution per cell for the whole of its retention.
        keys.append(f"aep:b0:result:{execution_id}")
        keys.append(f"aep:b1:state:{execution_id}")
        keys.append(f"aep:b4:history:{execution_id}")
        for pattern in (
            f"aep:dispatch-auth:{execution_id}:*",
            # A quarantined payload is never removed by the protocol, so a
            # poisoned execution is re-isolated on every subsequent scan pass
            # and leaves one quarantine record per pass. Correct behaviour --
            # an operator is meant to find them -- but the harness created
            # them, so the harness removes them.
            f"aep:poison:{execution_id}:*",
        ):
            async for key in redis_client.scan_iter(match=pattern, count=100):
                keys.append(key if isinstance(key, str) else key.decode())
    removed = 0
    for start in range(0, len(keys), 500):
        batch = keys[start : start + 500]
        if batch:
            removed += int(await redis_client.unlink(*batch))
    return removed
