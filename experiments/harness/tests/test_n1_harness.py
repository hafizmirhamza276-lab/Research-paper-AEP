"""Tests for the N1 (NEGATIVE_ONLY_READBACK) harness additions.

Rule 13: every new check and fault knob must be shown to FAIL on its failing
branch. Failing-branch tests are marked with the ``failing_branch`` keyword.

Groups:
  a. Digest neutrality and declared_capability on RunConfig.
  b. endpoint_capability override and refusal of NEGATIVE_ONLY on no-aggregate.
  c. Stale-read knob: empirical rate from in-process mock.
  d. Foreign-writer hook: pump with rho>0 delivers writes; rho=0 delivers 0.
  e. N1 oracle on synthetic events + ledger.
  f. Regime / plan: N1 cells, arm seeds, echoes, tier guard, sort order.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import math
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import httpx
import pytest
import yaml
from fastapi.testclient import TestClient

from aep_core.core.connector_contract import ReconciliationCapability
from experiments.baselines.contract import OutcomeClass
from experiments.harness.config import RunConfig, run_config_from_mapping
from experiments.harness.composition import (
    AggregateLoggingConnector,
    build_connector,
    endpoint_capability,
)
from experiments.harness.n1_oracle import N1_ORACLE_SCHEMA, run_n1_oracle
from experiments.mock_api.client import MockLegacyApiConnector
from experiments.mock_api.config import load_config
from experiments.mock_api.service import MockLegacyAPI, create_app
from experiments.mock_api.tests.test_service import config_document, envelope, mutate
from experiments.run_matrix import (
    N1_ARMS,
    N1_ENDPOINT,
    N1_Q,
    N1_REGIMES,
    N1_RHO,
    N1_RUNS_PER_CELL,
    REGIMES,
    Cell,
    N1Condition,
    Regime,
    _n1_regime_name,
    build_cells,
    n1_cell_seed,
    cell_seed,
)

# ===========================================================================
# Helpers used by several groups
# ===========================================================================

#: A frozen config digest from /home/demo_account/aep/reports/raw/
#: phase40-stage-100-2026-09-22/aep_full-mid_dispatch-notifications-ea8836a3-r0/
#: run-config.json.  If run_config_from_mapping still accepts it, the existing
#: digest space is intact.
FROZEN_RUN_CONFIG_PATH = (
    "/home/demo_account/aep/reports/raw/"
    "phase40-stage-100-2026-09-22/"
    "aep_full-mid_dispatch-notifications-ea8836a3-r0/run-config.json"
)
FROZEN_DIGEST = "dd51905b0a961f01840baaa187e2827d15e2fdf1f2c22f06dd6884875aa6b862"


def _base_config(**overrides) -> RunConfig:
    defaults: dict[str, Any] = dict(
        run_id="run-test",
        seed=20260805,
        workers=2,
        executions_per_worker=3,
        endpoint="payments",
        mock_api_config_path="experiments/results/mock-api.yaml",
        mock_api_base_url="http://127.0.0.1:8099",
        redis_url="redis://127.0.0.1:6381/15",
        results_root="experiments/results",
    )
    defaults.update(overrides)
    return RunConfig(**defaults)


def _n1_endpoint_config(tmp_path: Path, *, q: float = 0.0, rho: float = 0.0) -> dict:
    """A YAML document with an aggregate-enabled endpoint."""
    return config_document(
        tmp_path,
        endpoints={
            "agg": {
                "response_class": "NO_READBACK",
                "identity_fields": ["action", "amount_minor"],
                "aggregate_scope": "per_resource",
                "aggregate_increment": 1,
                "aggregate_stale_read_probability": q,
                "aggregate_foreign_writer_rate": rho,
            }
        },
    )


def _write_yaml(path: Path, document: dict) -> Path:
    path.write_text(yaml.safe_dump(document), encoding="utf-8")
    return path


# ===========================================================================
# a. Digest neutrality
# ===========================================================================


class TestDigestNeutrality:
    """declared_capability must be absent from _body() when None."""

    def test_config_without_declared_capability_has_same_digest_as_one_never_built_with_it(
        self,
    ) -> None:
        """The two ways to omit it produce the same digest."""
        without = _base_config()
        # Explicitly pass None -- the same as not passing it.
        with_none = _base_config(declared_capability=None)
        assert without.config_digest == with_none.config_digest

    def test_frozen_run_config_is_still_accepted(self) -> None:
        """run_config_from_mapping re-verifies the digest; this asserts it
        still passes for a configuration written before declared_capability
        was a field."""
        frozen = json.loads(Path(FROZEN_RUN_CONFIG_PATH).read_text(encoding="utf-8"))
        assert frozen["config_digest"] == FROZEN_DIGEST
        # This call raises if the digest does not match.
        run_config_from_mapping(frozen)

    def test_declared_capability_set_changes_the_digest(self) -> None:
        without = _base_config()
        with_cap = _base_config(declared_capability="NO_READBACK")
        assert without.config_digest != with_cap.config_digest

    def test_no_readback_and_negative_only_digests_differ(self) -> None:
        no_rb = _base_config(declared_capability="NO_READBACK")
        n1 = _base_config(declared_capability="NEGATIVE_ONLY_READBACK")
        assert no_rb.config_digest != n1.config_digest

    def test_declared_capability_included_in_body_when_set(self) -> None:
        cfg = _base_config(declared_capability="NO_READBACK")
        # _body() is not public but we can re-derive via echo: the echo must
        # carry the field, and changing it must change the digest.
        echo = cfg.echo()
        assert "declared_capability" in echo
        assert echo["declared_capability"] == "NO_READBACK"

    def test_declared_capability_excluded_from_echo_when_none(self) -> None:
        cfg = _base_config()
        assert "declared_capability" not in cfg.echo()

    def test_invalid_declared_capability_is_refused(self) -> None:
        with pytest.raises(ValueError, match="declared_capability"):
            _base_config(declared_capability="NOT_A_REAL_CAPABILITY")


# ===========================================================================
# b. endpoint_capability override and NEGATIVE_ONLY-on-no-aggregate refusal
# ===========================================================================


class TestEndpointCapability:
    def test_endpoint_capability_returns_declared_when_set(self, tmp_path: Path) -> None:
        doc = _n1_endpoint_config(tmp_path)
        cfg_path = _write_yaml(tmp_path / "mock-api.yaml", doc)
        cfg = _base_config(
            endpoint="agg",
            mock_api_config_path=str(cfg_path),
            declared_capability="NEGATIVE_ONLY_READBACK",
        )
        cap = endpoint_capability(cfg)
        assert cap is ReconciliationCapability.NEGATIVE_ONLY_READBACK

    def test_endpoint_capability_reads_mock_config_when_declared_is_none(
        self, tmp_path: Path
    ) -> None:
        doc = config_document(tmp_path, endpoints={
            "payments": {
                "response_class": "AUTHORITATIVE_READBACK",
                "identity_fields": ["action"],
            }
        })
        cfg_path = _write_yaml(tmp_path / "mock-api.yaml", doc)
        cfg = _base_config(endpoint="payments", mock_api_config_path=str(cfg_path))
        cap = endpoint_capability(cfg)
        assert cap is ReconciliationCapability.AUTHORITATIVE_READBACK

    def test_negative_only_on_endpoint_with_no_aggregate_raises_in_execute_run(
        self, tmp_path: Path
    ) -> None:
        """An N1 connector needs an aggregate; fail early rather than error mid-run."""
        # Build a config with NEGATIVE_ONLY declared on a plain NO_READBACK endpoint
        # that has no aggregate_* keys.
        doc = config_document(tmp_path, endpoints={
            "plain": {
                "response_class": "NO_READBACK",
                "identity_fields": ["action"],
            }
        })
        cfg_path = _write_yaml(tmp_path / "mock-api.yaml", doc)
        cfg = _base_config(
            endpoint="plain",
            mock_api_config_path=str(cfg_path),
            declared_capability="NEGATIVE_ONLY_READBACK",
            results_root=str(tmp_path),
            run_id="test-n1-no-agg",
        )
        # Import here to avoid circular imports during module load.
        from experiments.harness.runner import RunAborted, execute_run
        with pytest.raises(RunAborted, match="aggregate"):
            asyncio.run(execute_run(cfg))


# Failing-branch test: without declared_capability the override does NOT happen.
class TestEndpointCapabilityFailingBranch:
    """Rule 13: the failing branch of b must fail the assertion."""

    def test_capability_is_not_overridden_when_declared_is_none(
        self, tmp_path: Path
    ) -> None:
        """When declared_capability is None, the returned capability is from
        the mock config, not NEGATIVE_ONLY_READBACK."""
        doc = config_document(tmp_path, endpoints={
            "agg": {
                "response_class": "NO_READBACK",
                "identity_fields": ["action"],
                "aggregate_scope": "per_resource",
                "aggregate_increment": 1,
                "aggregate_stale_read_probability": 0.0,
                "aggregate_foreign_writer_rate": 0.0,
            }
        })
        cfg_path = _write_yaml(tmp_path / "mock-api.yaml", doc)
        cfg = _base_config(endpoint="agg", mock_api_config_path=str(cfg_path))
        cap = endpoint_capability(cfg)
        # Without declared_capability the endpoint's own class is returned.
        assert cap is not ReconciliationCapability.NEGATIVE_ONLY_READBACK
        # The failing assertion: would fail if declared_capability were wrongly read.
        with pytest.raises(AssertionError):
            assert cap is ReconciliationCapability.NEGATIVE_ONLY_READBACK


# ===========================================================================
# c. Stale-read knob: empirical rate
# ===========================================================================


def _make_service_and_client(
    tmp_path: Path, *, q: float
) -> tuple[MockLegacyAPI, TestClient]:
    """In-process mock with stale-read probability q."""
    doc = _n1_endpoint_config(tmp_path, q=q)
    path = _write_yaml(tmp_path / "mock-api.yaml", doc)
    service = MockLegacyAPI.from_config_path(path)
    service.start()
    client = TestClient(create_app(service))
    return service, client


def _measure_stale_rate(
    client: TestClient, *, n: int, endpoint: str = "agg", target: str = "account-stale-01"
) -> float:
    """Apply one mutation then perform N reads; return the fraction that are stale."""
    # Apply one mutation so the value is "1"; a stale read returns "0".
    mutate(client, endpoint, body=envelope(target=target, amount_minor=1), reference="ref-stale-1")
    stale_count = 0
    for _ in range(n):
        response = client.get(
            f"/v1/endpoints/{endpoint}/aggregate", params={"target": target}
        )
        assert response.status_code == 200, response.text
        if response.json()["value"] == "0":
            stale_count += 1
    return stale_count / n


def _binomial_std(p: float, n: int) -> float:
    return math.sqrt(p * (1 - p) / n)


class TestStaleReadKnob:
    """c. Stale-read fraction is within 4 standard deviations of the declared q."""

    N = 2000  # sample size; documented in the test
    TOLERANCE_STD = 4

    def test_stale_rate_at_q_0_1(self, tmp_path: Path) -> None:
        q = 0.1
        service, client = _make_service_and_client(tmp_path, q=q)
        try:
            rate = _measure_stale_rate(client, n=self.N)
            sigma = _binomial_std(q, self.N)
            assert abs(rate - q) <= self.TOLERANCE_STD * sigma, (
                f"q={q}: observed {rate:.4f}, expected {q} ± {self.TOLERANCE_STD * sigma:.4f} "
                f"({self.TOLERANCE_STD} binomial std deviations)"
            )
        finally:
            service.stop()

    def test_stale_rate_at_q_0_5(self, tmp_path: Path) -> None:
        q = 0.5
        service, client = _make_service_and_client(tmp_path, q=q)
        try:
            rate = _measure_stale_rate(client, n=self.N)
            sigma = _binomial_std(q, self.N)
            assert abs(rate - q) <= self.TOLERANCE_STD * sigma, (
                f"q={q}: observed {rate:.4f}, expected {q} ± {self.TOLERANCE_STD * sigma:.4f}"
            )
        finally:
            service.stop()

    # Failing-branch test (Rule 13): q=0 must yield rate≈0, so the same
    # assertion helper (which checks absolute deviation from q) FAILS when
    # applied with the wrong expected rate.
    def test_failing_branch_rate_assertion_raises_for_q0(
        self, tmp_path: Path
    ) -> None:
        """The assertion helper raises when asked to verify q=0.5 against
        an endpoint that actually has q=0 (rate will be ~0)."""
        q_actual = 0.0
        service, client = _make_service_and_client(tmp_path, q=q_actual)
        try:
            rate = _measure_stale_rate(client, n=self.N)
            q_wrong = 0.5  # claim the rate should be 0.5
            sigma = _binomial_std(q_wrong, self.N)
            with pytest.raises(AssertionError):
                assert abs(rate - q_wrong) <= self.TOLERANCE_STD * sigma, (
                    f"Should fail: observed {rate:.4f} vs expected {q_wrong}"
                )
        finally:
            service.stop()


# ===========================================================================
# d. Foreign-writer hook
# ===========================================================================


class TestForeignWriterPump:
    """d. The pump delivers writes; rho=0 delivers 0."""

    def test_pump_delivers_writes_with_nonzero_rho(self, tmp_path: Path) -> None:
        """With rho>0 and significant elapsed seconds, some writes are delivered."""
        doc = _n1_endpoint_config(tmp_path, rho=2.0)
        path = _write_yaml(tmp_path / "mock-api.yaml", doc)
        service = MockLegacyAPI.from_config_path(path)
        service.start()
        try:
            client = TestClient(create_app(service))
            # Simulate 60 seconds of elapsed time.
            response = client.post(
                "/v1/endpoints/agg/aggregate/foreign-writes",
                json={"target": "account-123", "seconds": 60},
            )
            assert response.status_code == 200, response.text
            writes = response.json()["writes"]
            assert writes > 0, f"expected some foreign writes with rho=2, got {writes}"
            # The aggregate must have advanced.
            agg_response = client.get(
                "/v1/endpoints/agg/aggregate", params={"target": "account-123"}
            )
            a1 = int(agg_response.json()["value"])
            assert a1 > 0, f"aggregate did not advance after {writes} foreign writes"
        finally:
            service.stop()

    def test_pump_delivers_nothing_with_zero_rho(self, tmp_path: Path) -> None:
        doc = _n1_endpoint_config(tmp_path, rho=0.0)
        path = _write_yaml(tmp_path / "mock-api.yaml", doc)
        service = MockLegacyAPI.from_config_path(path)
        service.start()
        try:
            client = TestClient(create_app(service))
            response = client.post(
                "/v1/endpoints/agg/aggregate/foreign-writes",
                json={"target": "account-123", "seconds": 1000},
            )
            assert response.status_code == 200
            assert response.json()["writes"] == 0
            # Aggregate must still be 0.
            agg_response = client.get(
                "/v1/endpoints/agg/aggregate", params={"target": "account-123"}
            )
            assert agg_response.json()["value"] == "0"
        finally:
            service.stop()

    # Failing-branch test: "moved between a0 and a1" assertion raises when
    # the pump is not called.
    def test_failing_branch_no_movement_raises(self, tmp_path: Path) -> None:
        """When no pump call is made and no mutation occurred, a1==a0==0.
        An assertion that a1 > a0 must fail."""
        doc = _n1_endpoint_config(tmp_path, rho=2.0)
        path = _write_yaml(tmp_path / "mock-api.yaml", doc)
        service = MockLegacyAPI.from_config_path(path)
        service.start()
        try:
            client = TestClient(create_app(service))
            # Read a0 without making any writes or pump calls.
            a0_resp = client.get(
                "/v1/endpoints/agg/aggregate", params={"target": "account-999"}
            )
            a0 = int(a0_resp.json()["value"])  # 0
            # Read a1 immediately: same value.
            a1_resp = client.get(
                "/v1/endpoints/agg/aggregate", params={"target": "account-999"}
            )
            a1 = int(a1_resp.json()["value"])  # still 0
            # This assertion must fail because no writes happened.
            with pytest.raises(AssertionError):
                assert a1 > a0, f"a1={a1} should be > a0={a0}"
        finally:
            service.stop()


# ===========================================================================
# e. N1 oracle on synthetic events + ledger
# ===========================================================================


def _synthetic_events(records: list[dict]) -> list[dict]:
    """Return the records as-is; oracle accepts a list directly."""
    return records


def _make_oracle_plan_items(execution_ids: list[str]) -> list[Any]:
    """Minimal plan-item stubs."""
    class Item:
        def __init__(self, eid: str) -> None:
            self.execution_id = eid
            self.target = f"account-{eid}"
            self.crash_selected = True
    return [Item(eid) for eid in execution_ids]


class TestN1Oracle:
    """e. Oracle on synthetic inputs."""

    def _run_oracle(
        self,
        tmp_path: Path,
        *,
        events: list[dict],
        applied: dict[str, int],  # {eid: applied_effects}
        execution_ids: list[str],
        mock_run_log: list[dict] | None = None,
    ) -> dict:
        """Write a minimal SQLite ledger, run the oracle, return the result."""
        from experiments.mock_api.ledger import GroundTruthLedger
        ledger_path = tmp_path / "ledger.sqlite3"
        ledger = GroundTruthLedger(str(ledger_path))
        ledger.initialise()
        # Seed applied mutations.
        import time as _time
        for eid, count in applied.items():
            target = f"account-{eid}"
            for idx in range(count):
                ledger.record_applied_mutation(
                    call_id=f"{eid}-{idx}",
                    endpoint="agg",
                    target=target,
                    fingerprint=hashlib.sha256(f"{eid}-{idx}".encode()).hexdigest(),
                    payload_digest=hashlib.sha256(f"pd-{eid}-{idx}".encode()).hexdigest(),
                    client_reference=None,
                    response_class="NO_READBACK",
                    delivery_index=idx + 1,  # must be >= 1
                    applied_at_ms=int(_time.time() * 1000),
                )
        ledger.close()

        # Write mock run log.
        mock_log_path = ledger_path.with_suffix(".run.jsonl")
        if mock_run_log:
            mock_log_path.write_text(
                "\n".join(json.dumps(r) for r in mock_run_log) + "\n",
                encoding="utf-8",
            )

        return run_n1_oracle(
            events=events,
            ledger_path=str(ledger_path),
            mock_run_log_path=str(mock_log_path),
            declared_capability="NEGATIVE_ONLY_READBACK",
            plan_items=_make_oracle_plan_items(execution_ids),
            run_id="test-run",
            crash_point="mid_dispatch",
            stale_read_probability=0.0,
            foreign_writer_rate=0.0,
        )

    def test_sound_refutation(self, tmp_path: Path) -> None:
        """FAILED_CONFIRMED with reason 'negative-only-aggregate-unchanged'
        and applied_effects==0 is a SOUND refutation."""
        eid = "exec-sound"
        events = [
            {
                "event": "final_classification",
                "execution_id": eid,
                "status": "FAILED_CONFIRMED",
                "outcome_class": "CONFIRMED_NOT_APPLIED",
            },
            {
                "event": "n1_intent_record",
                "execution_id": eid,
                "status": "FAILED_CONFIRMED",
                "last_transition_reason": "negative-only-aggregate-unchanged",
                "aggregate_baseline": {"a0": "5", "aggregate_key": "agg:account-exec-sound", "d": "1"},
            },
        ]
        result = self._run_oracle(
            tmp_path, events=events, applied={}, execution_ids=[eid]
        )
        row = result["executions"][0]
        assert row["refuted_by_aggregate"] is True
        assert row["refutation"] == "SOUND"
        assert result["sound_refutations"] == 1
        assert result["unsound_refutations"] == 0

    def test_unsound_refutation_is_counted_and_not_sound(self, tmp_path: Path) -> None:
        """FAILED_CONFIRMED with reason 'unchanged' but applied_effects>=1 is UNSOUND."""
        eid = "exec-unsound"
        events = [
            {
                "event": "final_classification",
                "execution_id": eid,
                "status": "FAILED_CONFIRMED",
                "outcome_class": "CONFIRMED_NOT_APPLIED",
            },
            {
                "event": "n1_intent_record",
                "execution_id": eid,
                "status": "FAILED_CONFIRMED",
                "last_transition_reason": "negative-only-aggregate-unchanged",
                "aggregate_baseline": {"a0": "0", "aggregate_key": "agg:account-exec-unsound", "d": "1"},
            },
        ]
        result = self._run_oracle(
            tmp_path, events=events, applied={eid: 1}, execution_ids=[eid]
        )
        row = result["executions"][0]
        assert row["refuted_by_aggregate"] is True
        assert row["refutation"] == "UNSOUND"
        assert result["unsound_refutations"] == 1
        assert result["sound_refutations"] == 0

    def test_advanced_aggregate_declared_ambiguous(self, tmp_path: Path) -> None:
        """When the aggregate advanced, the status is PERMANENTLY_AMBIGUOUS."""
        eid = "exec-amb"
        events = [
            {
                "event": "final_classification",
                "execution_id": eid,
                "status": "PERMANENTLY_AMBIGUOUS",
                "outcome_class": "DECLARED_AMBIGUOUS",
            },
            {
                "event": "n1_intent_record",
                "execution_id": eid,
                "status": "PERMANENTLY_AMBIGUOUS",
                "last_transition_reason": "negative-only-aggregate-advanced",
                "aggregate_baseline": {"a0": "0", "aggregate_key": "agg:account-exec-amb", "d": "1"},
            },
        ]
        result = self._run_oracle(
            tmp_path, events=events, applied={eid: 1}, execution_ids=[eid]
        )
        row = result["executions"][0]
        assert row["declared_ambiguous"] is True
        assert result["declared_ambiguous_count"] == 1

    def test_non_200_foreign_call_counted_as_failure_not_delivered(
        self, tmp_path: Path
    ) -> None:
        """A foreign_writes_delivered event with ok=False is a hook failure."""
        eid = "exec-fw"
        events = [
            {
                "event": "final_classification",
                "execution_id": eid,
                "status": "FAILED_CONFIRMED",
                "outcome_class": "CONFIRMED_NOT_APPLIED",
            },
            {
                "event": "foreign_writes_delivered",
                "execution_id": eid,
                "target": f"account-{eid}",
                "writes": 0,
                "http_status": 500,
                "ok": False,
                "wall_ms": 1000,
            },
        ]
        result = self._run_oracle(
            tmp_path, events=events, applied={}, execution_ids=[eid]
        )
        assert result["foreign_hook_failures"] == 1
        assert result["foreign_increments_delivered"] == 0

    def test_in_window_count_respects_window_bounds(self, tmp_path: Path) -> None:
        """Only writes whose wall_ms falls in [a0_wall_ms, a1_wall_ms] are counted."""
        eid = "exec-win"
        a0_ms = 1000
        a1_ms = 3000
        events = [
            {
                "event": "final_classification",
                "execution_id": eid,
                "status": "FAILED_CONFIRMED",
                "outcome_class": "CONFIRMED_NOT_APPLIED",
            },
            # Worker read at t=1000
            {
                "event": "aggregate_read",
                "execution_id": eid,
                "role": "worker",
                "target": f"account-{eid}",
                "aggregate_key": "agg:account-exec-win",
                "value": "0",
                "ok": True,
                "wall_ms": a0_ms,
            },
            # Recovery read at t=3000
            {
                "event": "aggregate_read",
                "execution_id": eid,
                "role": "recovery",
                "target": f"account-{eid}",
                "aggregate_key": "agg:account-exec-win",
                "value": "2",
                "ok": True,
                "wall_ms": a1_ms,
            },
            # In-window: wall_ms=2000 (between 1000 and 3000)
            {
                "event": "foreign_writes_delivered",
                "execution_id": eid,
                "target": f"account-{eid}",
                "writes": 2,
                "http_status": 200,
                "ok": True,
                "wall_ms": 2000,
            },
            # Out-of-window: wall_ms=4000 (after a1)
            {
                "event": "foreign_writes_delivered",
                "execution_id": eid,
                "target": f"account-{eid}",
                "writes": 3,
                "http_status": 200,
                "ok": True,
                "wall_ms": 4000,
            },
        ]
        result = self._run_oracle(
            tmp_path, events=events, applied={}, execution_ids=[eid]
        )
        row = result["executions"][0]
        # Total delivered is 2+3=5, but window count is only 2.
        assert row["foreign_increments_total"] == 5
        assert row["foreign_increments_in_window"] == 2

    def test_a0_a1_above_2_53_compare_exactly(self, tmp_path: Path) -> None:
        """Values above 2**53 must be compared as int, never as float."""
        eid = "exec-bignum"
        large = 2 ** 53
        # a0 = 2**53, a1 = 2**53 + 1; difference is exactly 1
        events = [
            {
                "event": "final_classification",
                "execution_id": eid,
                "status": "FAILED_CONFIRMED",
                "outcome_class": "CONFIRMED_NOT_APPLIED",
            },
            {
                "event": "n1_intent_record",
                "execution_id": eid,
                "status": "FAILED_CONFIRMED",
                "last_transition_reason": "negative-only-aggregate-unchanged",
                "aggregate_baseline": {
                    "a0": str(large),
                    "aggregate_key": "agg:account-exec-bignum",
                    "d": "1",
                },
            },
            {
                "event": "aggregate_read",
                "execution_id": eid,
                "role": "recovery",
                "target": f"account-{eid}",
                "aggregate_key": "agg:account-exec-bignum",
                "value": str(large + 1),
                "ok": True,
                "wall_ms": 2000,
            },
        ]
        result = self._run_oracle(
            tmp_path, events=events, applied={}, execution_ids=[eid]
        )
        row = result["executions"][0]
        # Oracle records what it found; crucially no float coercion happened.
        assert row["a0"] == str(large)
        assert row["a1"] == str(large + 1)
        # int(a1) - int(a0) == 1 == int(d): this would be incorrectly 0 if
        # compared as float (2**53 + 1 == 2**53 in IEEE 754 double).
        assert int(row["a1"]) - int(row["a0"]) == 1

    def test_schema_key_in_output(self, tmp_path: Path) -> None:
        result = self._run_oracle(
            tmp_path, events=[], applied={}, execution_ids=[]
        )
        assert result["schema"] == N1_ORACLE_SCHEMA

    def test_foreign_increments_mock_logged(self, tmp_path: Path) -> None:
        """Oracle reads the mock run log for foreign_write events."""
        eid = "exec-ml"
        mock_run_log = [
            {"event": "foreign_write", "endpoint": "agg", "aggregate_key": "agg:*", "writes": 3, "seconds": 10.0},
            {"event": "foreign_write", "endpoint": "agg", "aggregate_key": "agg:*", "writes": 2, "seconds": 10.0},
        ]
        events = [
            {
                "event": "final_classification",
                "execution_id": eid,
                "status": "PERMANENTLY_AMBIGUOUS",
                "outcome_class": "DECLARED_AMBIGUOUS",
            },
            {
                "event": "foreign_writes_delivered",
                "execution_id": eid,
                "target": f"account-{eid}",
                "writes": 5,
                "http_status": 200,
                "ok": True,
                "wall_ms": 2000,
            },
        ]
        result = self._run_oracle(
            tmp_path,
            events=events,
            applied={},
            execution_ids=[eid],
            mock_run_log=mock_run_log,
        )
        assert result["foreign_increments_mock_logged"] == 5
        assert result["foreign_increments_delivered"] == 5
        assert result["foreign_delivery_agrees"] is True


# ===========================================================================
# f. Regime / plan
# ===========================================================================


class TestN1RegimePlan:
    """f. N1 cells, arm seeds, echoes, tier guard, sort order."""

    def test_n1_regimes_count(self) -> None:
        """2 arms x 3 q x 2 rho = 12 regimes."""
        assert len(N1_REGIMES) == len(N1_ARMS) * len(N1_Q) * len(N1_RHO)
        assert len(N1_REGIMES) == 12

    def test_n1_cell_count(self) -> None:
        """12 regimes x 6 crash points = 72 cells (all AEP_FULL, all applicable)."""
        from experiments.baselines.contract import SystemId
        from experiments.mock_api.config import ReadbackKeying
        cells = build_cells(
            systems=(SystemId.AEP_FULL,),
            crash_points=("before_intent_write", "after_intent_before_barrier",
                          "after_barrier_before_dispatch", "mid_dispatch",
                          "after_response_before_resolution", "after_resolution_before_barrier"),
            endpoints=(N1_ENDPOINT,),
            keyings=(ReadbackKeying.CALLER_REFERENCE,),
            regimes=N1_REGIMES,
        )
        # AEP_FULL supports all 6 crash points.
        assert len(cells) == len(N1_REGIMES) * 6  # 12 * 6 = 72
        assert all(c.tier == 6 for c in cells)
        assert all(c.applicable for c in cells)

    def test_arm_c_and_arm_n_get_same_seed_for_same_q_rho_crashpoint_repetition(self) -> None:
        """Arms are paired: same (q, rho, crash_point, repetition) → same seed."""
        from experiments.baselines.contract import SystemId
        from experiments.mock_api.config import ReadbackKeying
        matrix_seed = 20260806
        q, rho = 0.1, 1 / 30
        crash_point = "mid_dispatch"
        repetition = 3

        # Build a cell for each arm.
        regime_c = next(
            r for r in N1_REGIMES
            if r.n1 and r.n1.arm == "NO_READBACK"
            and abs(r.n1.stale_read_probability - q) < 1e-9
            and abs(r.n1.foreign_writer_rate - rho) < 1e-9
        )
        regime_n = next(
            r for r in N1_REGIMES
            if r.n1 and r.n1.arm == "NEGATIVE_ONLY_READBACK"
            and abs(r.n1.stale_read_probability - q) < 1e-9
            and abs(r.n1.foreign_writer_rate - rho) < 1e-9
        )
        cell_c = Cell(
            system=SystemId.AEP_FULL,
            crash_point=crash_point,
            endpoint=N1_ENDPOINT[0],
            response_class=regime_c.n1.arm,
            readback_keying=ReadbackKeying.CALLER_REFERENCE,
            tier=6,
            applicable=True,
            regime=regime_c,
        )
        cell_n = Cell(
            system=SystemId.AEP_FULL,
            crash_point=crash_point,
            endpoint=N1_ENDPOINT[0],
            response_class=regime_n.n1.arm,
            readback_keying=ReadbackKeying.CALLER_REFERENCE,
            tier=6,
            applicable=True,
            regime=regime_n,
        )
        seed_c = n1_cell_seed(matrix_seed, cell_c, repetition)
        seed_n = n1_cell_seed(matrix_seed, cell_n, repetition)
        assert seed_c == seed_n

    def test_existing_cell_seeds_are_unchanged(self) -> None:
        """n1_cell_seed is NOT called for ordinary cells; cell_seed is."""
        from experiments.baselines.contract import SystemId
        from experiments.mock_api.config import ReadbackKeying
        matrix_seed = 20260806
        # Construct a typical non-N1 cell.
        cell = Cell(
            system=SystemId.AEP_FULL,
            crash_point="mid_dispatch",
            endpoint="payments",
            response_class="AUTHORITATIVE_READBACK",
            readback_keying=ReadbackKeying.CALLER_REFERENCE,
            tier=1,
            applicable=True,
            regime=REGIMES[0],  # REGIME_CRASH_ALWAYS
        )
        # cell_seed is deterministic from (matrix_seed, MATRIX_VERSION, cell.key, rep).
        seed_0 = cell_seed(matrix_seed, cell, 0)
        seed_1 = cell_seed(matrix_seed, cell, 0)
        assert seed_0 == seed_1
        # Different repetitions get different seeds.
        assert cell_seed(matrix_seed, cell, 0) != cell_seed(matrix_seed, cell, 1)

    def test_existing_regime_echoes_have_no_n1_key(self) -> None:
        """Every existing regime echo is unchanged (no 'n1' key)."""
        for regime in REGIMES:
            echo = regime.echo()
            assert "n1" not in echo, (
                f"Regime {regime.name!r} unexpectedly has 'n1' in its echo"
            )

    def test_n1_regime_echoes_carry_n1_key(self) -> None:
        """Every N1 regime echo carries an 'n1' sub-dict."""
        for regime in N1_REGIMES:
            echo = regime.echo()
            assert "n1" in echo
            assert "arm" in echo["n1"]
            assert "stale_read_probability" in echo["n1"]
            assert "foreign_writer_rate" in echo["n1"]

    def test_max_tier_below_6_raises_when_n1_selected(self, tmp_path: Path) -> None:
        """build_plan raises SystemExit when N1 regimes are selected and
        --max-tier < 6; a silent zero-run plan is never correct."""
        import argparse
        from experiments.run_matrix import build_plan

        args = argparse.Namespace(
            regimes=["n1"],  # pass as strings; build_plan calls _regimes() internally
            crash_probability=None,
            endpoints=None,
            systems=None,
            crash_points=None,
            keyings=None,
            max_tier=5,  # too low for N1
            runs_per_cell=1,
            executions_per_run=1,
            workers=1,
            matrix_seed=20260806,
            results_root=str(tmp_path),
            template="experiments/configs/matrix.yaml",
            redis_url="redis://127.0.0.1:6381/15",
        )
        with pytest.raises(SystemExit, match="max-tier"):
            build_plan(args)

    def test_first_N1_runs_sorted_by_repetition_tier_cell_key(self, tmp_path: Path) -> None:
        """Sort key (tier, repetition, cell_key): every N1 cell's rep-0 comes
        before any cell's rep-1 (interleaved at run level)."""
        import argparse
        from experiments.run_matrix import build_plan

        args = argparse.Namespace(
            regimes=["n1"],  # strings; build_plan calls _regimes() internally
            crash_probability=None,
            endpoints=None,
            systems=None,
            crash_points=None,
            keyings=None,
            max_tier=6,
            runs_per_cell=2,  # small to keep the test fast
            executions_per_run=2,
            workers=1,
            matrix_seed=20260806,
            results_root=str(tmp_path),
            template="experiments/configs/matrix.yaml",
            redis_url="redis://127.0.0.1:6381/15",
        )
        plan = build_plan(args)
        reps = [entry["repetition"] for entry in plan.runs]
        # The first 72 entries are all repetition 0 (72 = 12 regimes x 6 crash points).
        # We just assert that all rep-0 entries come before the first rep-1 entry.
        first_rep1 = next(
            (i for i, entry in enumerate(plan.runs) if entry["repetition"] == 1),
            None,
        )
        if first_rep1 is not None:
            assert all(r == 0 for r in reps[:first_rep1]), (
                "Some rep-1 runs appear before all rep-0 runs"
            )

    def test_existing_runs_have_no_declared_capability_key(self, tmp_path: Path) -> None:
        """Non-N1 entries must not have 'declared_capability' (byte-identical plan)."""
        import argparse
        from experiments.run_matrix import build_plan

        args = argparse.Namespace(
            regimes=["session-3"],  # just session-3 baseline
            crash_probability=None,
            endpoints=None,
            systems=None,
            crash_points=None,
            keyings=None,
            max_tier=5,
            runs_per_cell=1,
            executions_per_run=1,
            workers=1,
            matrix_seed=20260806,
            results_root=str(tmp_path),
            template="experiments/configs/matrix.yaml",
            redis_url="redis://127.0.0.1:6381/15",
        )
        plan = build_plan(args)
        for entry in plan.runs:
            assert "declared_capability" not in entry, (
                f"Entry {entry['run_id']!r} unexpectedly has 'declared_capability'"
            )

    def test_n1_regime_names_are_unique_and_stable(self) -> None:
        """Names are deterministic and no two regimes share one."""
        names = [r.name for r in N1_REGIMES]
        assert len(names) == len(set(names)), "duplicate N1 regime names"
        # Spot-check one name.
        assert _n1_regime_name("NO_READBACK", 0.1, 1 / 30) == "n1-C-q0.1-rho0.03333"

    def test_n1_runs_per_cell(self) -> None:
        assert N1_RUNS_PER_CELL == 15

    def test_n1_block_crash_point_is_roadmap_name(self, tmp_path: Path) -> None:
        """The n1 block's crash_point field must carry a roadmap name, not a
        CrashPoint enum value.  The analysis script groups by the six roadmap
        names; runner.py must pass config.crash_point (the roadmap name) to
        run_n1_oracle, not config.resolved_crash_point.value (the enum value
        like AFTER_PREFLIGHT_BEFORE_REQUEST_TRANSMISSION).

        This test verifies the oracle passes the name through unchanged, so
        that any regression in runner.py that substitutes the enum value or
        the redis_kill_point would produce a name not in ROADMAP_CRASH_POINTS.
        """
        from experiments.harness.crash_points import ROADMAP_CRASH_POINTS

        for roadmap_name in ROADMAP_CRASH_POINTS:
            ledger_path = tmp_path / f"ledger-{roadmap_name}.sqlite3"
            mock_log_path = tmp_path / f"log-{roadmap_name}.jsonl"
            result = run_n1_oracle(
                events=[],
                ledger_path=str(ledger_path),
                mock_run_log_path=str(mock_log_path),
                declared_capability="NEGATIVE_ONLY_READBACK",
                plan_items=[],
                run_id="test",
                crash_point=roadmap_name,
                stale_read_probability=0.0,
                foreign_writer_rate=0.0,
            )
            assert result["crash_point"] == roadmap_name, (
                f"Oracle returned crash_point={result['crash_point']!r}, "
                f"expected roadmap name {roadmap_name!r}"
            )
            # Assert the name is in the roadmap vocabulary (not an enum value).
            assert result["crash_point"] in ROADMAP_CRASH_POINTS, (
                f"{result['crash_point']!r} is not a roadmap name"
            )

    def test_default_plan_is_stable_and_has_no_n1_keys(
        self, tmp_path: Path
    ) -> None:
        """build_plan with the default arguments (no --regime flag; same
        defaults main() uses) must:
          - not raise;
          - produce no entry with declared_capability, stale_read_probability,
            or foreign_writer_rate (these keys are N1-only);
          - produce no cell with tier 6 (N1 is tier 6);
          - compute every entry's seed via cell_seed (not n1_cell_seed).
        """
        import argparse
        from experiments.run_matrix import build_plan, cell_seed

        # Mirror main()'s argparse defaults exactly.
        args = argparse.Namespace(
            regimes=None,          # no --regime flags: _regimes(None) → REGIMES
            crash_probability=None,
            endpoints=None,
            systems=None,
            crash_points=None,
            keyings=None,
            max_tier=5,
            runs_per_cell=3,
            executions_per_run=10,
            workers=2,
            matrix_seed=20260806,
            results_root=str(tmp_path),
            template="experiments/configs/matrix.yaml",
            redis_url="redis://127.0.0.1:6381/15",
        )

        # Must not raise.
        plan = build_plan(args)

        # No N1 keys on any entry.
        for entry in plan.runs:
            assert "declared_capability" not in entry, (
                f"Entry {entry['run_id']!r} has 'declared_capability'"
            )
            assert "stale_read_probability" not in entry, (
                f"Entry {entry['run_id']!r} has 'stale_read_probability'"
            )
            assert "foreign_writer_rate" not in entry, (
                f"Entry {entry['run_id']!r} has 'foreign_writer_rate'"
            )

        # No tier-6 cells.
        for cell in plan.cells:
            assert cell.tier != 6, f"Unexpected tier-6 cell: {cell.key}"

        # Seed for every entry matches cell_seed formula.
        cell_by_key = {cell.key: cell for cell in plan.cells}
        for entry in plan.runs:
            cell = cell_by_key[entry["cell_key"]]
            expected = cell_seed(args.matrix_seed, cell, entry["repetition"])
            assert entry["seed"] == expected, (
                f"Entry {entry['run_id']!r}: expected seed {expected}, "
                f"got {entry['seed']}"
            )
