"""Phase 56 (N1.2): the mock endpoint's monotone aggregate (docs/38 section 8).

``GET /v1/endpoints/{endpoint}/aggregate?target=...`` returns the aggregate a
NEGATIVE_ONLY_READBACK connector reads as ``a0`` and ``a1``, as an exact
decimal string. Five seeded knobs perturb it, and docs/26 section 3 rule 13
applies to each: a knob that cannot be shown to change the answer is
decoration, so every knob has a test in which it does.

Written before the implementation.
"""

from __future__ import annotations

import asyncio

import httpx
import pytest
import yaml
from fastapi.testclient import TestClient

from aep_core.core.connector_contract import ReconciliationCapability
from experiments.mock_api.client import MockLegacyApiConnector
from experiments.mock_api.config import ConfigError, load_config
from experiments.mock_api.service import MockLegacyAPI, create_app
from experiments.mock_api.tests.test_service import config_document, envelope, mutate

NEG = ReconciliationCapability.NEGATIVE_ONLY_READBACK.value
NO = ReconciliationCapability.NO_READBACK.value


def _endpoint(**knobs) -> dict:
    return {"response_class": NEG, "identity_fields": ["action", "amount_minor"], **knobs}


def _write(tmp_path, endpoints, name="mock-api.yaml", seed=20260805):
    document = config_document(tmp_path, endpoints=endpoints, seed=seed)
    path = tmp_path / name
    path.write_text(yaml.safe_dump(document), encoding="utf-8")
    return path


def _service(tmp_path, endpoints, **kwargs) -> MockLegacyAPI:
    service = MockLegacyAPI.from_config_path(_write(tmp_path, endpoints, **kwargs))
    service.start()
    return service


def _aggregate(client, target="account-redacted-17", endpoint="ledger"):
    response = client.get(f"/v1/endpoints/{endpoint}/aggregate", params={"target": target})
    assert response.status_code == 200, response.text
    body = response.json()
    assert isinstance(body["value"], str)
    return body


def _mutate(client, target="account-redacted-17", amount=1700, endpoint="ledger"):
    response = mutate(
        client, endpoint, body=envelope(target=target, amount_minor=amount),
        reference=f"ref-{target}-{amount}",
    )
    assert response.status_code == 200, response.text


# ===========================================================================
# Configuration
# ===========================================================================


def test_knobs_parse_and_are_echoed(tmp_path):
    config = load_config(_write(tmp_path, {"ledger": _endpoint(
        aggregate_scope="global", aggregate_increment=3,
        aggregate_stale_read_probability=0.25,
        aggregate_foreign_writer_rate=0.5,
        aggregate_non_monotone_probability=0.0,
    )}))
    echoed = config.echo()["endpoints"]["ledger"]["aggregate"]
    assert echoed == {
        "aggregate_scope": "global",
        "aggregate_increment": 3,
        "aggregate_stale_read_probability": 0.25,
        "aggregate_foreign_writer_rate": 0.5,
        "aggregate_non_monotone_probability": 0.0,
    }


def test_a_negative_only_endpoint_without_knobs_gets_the_neutral_profile(tmp_path):
    config = load_config(_write(tmp_path, {"ledger": _endpoint()}))
    assert config.echo()["endpoints"]["ledger"]["aggregate"] == {
        "aggregate_scope": "per_resource",
        "aggregate_increment": 1,
        "aggregate_stale_read_probability": 0.0,
        "aggregate_foreign_writer_rate": 0.0,
        "aggregate_non_monotone_probability": 0.0,
    }


def test_an_endpoint_without_an_aggregate_echoes_exactly_as_before(tmp_path):
    """No new key in the echo, so the config digest of every existing
    configuration -- and every collected run's attribution -- is unchanged."""

    config = load_config(_write(tmp_path, {"payments": {
        "response_class": ReconciliationCapability.AUTHORITATIVE_READBACK.value,
        "identity_fields": ["action", "amount_minor"],
    }}))
    assert set(config.echo()["endpoints"]["payments"]) == {
        "response_class", "identity_fields", "faults", "crash_simulation"
    }


@pytest.mark.parametrize(
    "knobs",
    [
        {"aggregate_scope": "per_account"},
        {"aggregate_increment": 0},
        {"aggregate_increment": 1.5},
        {"aggregate_increment": True},
        {"aggregate_stale_read_probability": 1.5},
        {"aggregate_foreign_writer_rate": -1},
        {"aggregate_non_monotone_probability": -0.1},
    ],
)
def test_invalid_knobs_are_refused(tmp_path, knobs):
    with pytest.raises(ConfigError) as refused:
        load_config(_write(tmp_path, {"ledger": _endpoint(**knobs)}))
    # Refused for its value, not because the key is unknown.
    assert "unknown key" not in str(refused.value)
    assert next(iter(knobs)) in str(refused.value)


# ===========================================================================
# The route
# ===========================================================================


@pytest.fixture
def plain(tmp_path):
    service = _service(tmp_path, {"ledger": _endpoint()})
    try:
        with TestClient(create_app(service)) as client:
            yield service, client
    finally:
        service.stop()


def test_the_aggregate_starts_at_zero_and_counts_applications(plain):
    _, client = plain
    assert _aggregate(client) == {
        "aggregate_key": "ledger:account-redacted-17",
        "value": "0",
        "aggregate_scope": "per_resource",
    }
    _mutate(client)
    assert _aggregate(client)["value"] == "1"


def test_a_negative_only_endpoint_refuses_a_per_request_readback(plain):
    """It cannot look a request up; answering NOT_APPLIED there would be a lie."""

    _, client = plain
    response = client.get(
        "/v1/endpoints/ledger/readback", params={"client_reference": "ref-x"}
    )
    assert response.status_code == 409


def test_an_endpoint_without_an_aggregate_has_no_aggregate_route(tmp_path):
    service = _service(tmp_path, {"payments": {
        "response_class": ReconciliationCapability.AUTHORITATIVE_READBACK.value,
        "identity_fields": ["action", "amount_minor"],
    }})
    try:
        with TestClient(create_app(service)) as client:
            response = client.get(
                "/v1/endpoints/payments/aggregate", params={"target": "x"}
            )
            assert response.status_code == 409
    finally:
        service.stop()


def test_the_route_requires_a_target(plain):
    _, client = plain
    assert client.get("/v1/endpoints/ledger/aggregate").status_code == 422


# ===========================================================================
# Every knob changes the answer
# ===========================================================================


def test_scope_changes_the_answer(tmp_path):
    """per_resource: another target's write does not move this aggregate;
    global: it does."""

    answers = {}
    for scope in ("per_resource", "global"):
        directory = tmp_path / scope
        directory.mkdir()
        service = _service(directory, {"ledger": _endpoint(aggregate_scope=scope)})
        try:
            with TestClient(create_app(service)) as client:
                _mutate(client, target="account-other", amount=1)
                answers[scope] = _aggregate(client)
        finally:
            service.stop()
    assert answers["per_resource"]["value"] == "0"
    assert answers["global"]["value"] == "1"
    assert answers["global"]["aggregate_key"] == "ledger:*"


def test_increment_changes_the_answer(tmp_path):
    service = _service(tmp_path, {"ledger": _endpoint(aggregate_increment=7)})
    try:
        with TestClient(create_app(service)) as client:
            _mutate(client)
            _mutate(client, amount=2)
            assert _aggregate(client)["value"] == "14"
    finally:
        service.stop()


def test_stale_reads_return_the_previous_value(tmp_path):
    service = _service(
        tmp_path, {"ledger": _endpoint(aggregate_stale_read_probability=1.0)}
    )
    try:
        with TestClient(create_app(service)) as client:
            _mutate(client)
            _mutate(client, amount=2)
            assert _aggregate(client)["value"] == "1"
    finally:
        service.stop()


def test_the_foreign_writer_advances_the_aggregate_at_its_seeded_rate(tmp_path):
    counts = []
    for run in ("a", "b"):
        directory = tmp_path / run
        directory.mkdir()
        service = _service(
            directory, {"ledger": _endpoint(aggregate_foreign_writer_rate=2.0)}
        )
        try:
            with TestClient(create_app(service)) as client:
                response = client.post(
                    "/v1/endpoints/ledger/aggregate/foreign-writes",
                    json={"target": "account-redacted-17", "seconds": 30},
                )
                assert response.status_code == 200, response.text
                writes = response.json()["writes"]
                counts.append((writes, _aggregate(client)["value"]))
        finally:
            service.stop()
    # Seeded: identical runs draw identical counts, and the rate is felt.
    assert counts[0] == counts[1]
    writes, value = counts[0]
    assert writes > 0 and value == str(writes)
    # The oracle's applied mutations are untouched by foreign writes.


def test_a_zero_rate_foreign_writer_writes_nothing(plain):
    service, client = plain
    response = client.post(
        "/v1/endpoints/ledger/aggregate/foreign-writes",
        json={"target": "account-redacted-17", "seconds": 1000},
    )
    assert response.json()["writes"] == 0
    assert _aggregate(client)["value"] == "0"
    assert service.ledger.applied_mutations() == ()


def test_foreign_writes_never_enter_the_oracle_ledger(tmp_path):
    service = _service(tmp_path, {"ledger": _endpoint(aggregate_foreign_writer_rate=5.0)})
    try:
        with TestClient(create_app(service)) as client:
            client.post(
                "/v1/endpoints/ledger/aggregate/foreign-writes",
                json={"target": "account-redacted-17", "seconds": 10},
            )
        assert service.ledger.applied_mutations() == ()
    finally:
        service.stop()


def test_the_non_monotone_fault_lowers_the_answer(tmp_path):
    service = _service(
        tmp_path, {"ledger": _endpoint(aggregate_non_monotone_probability=1.0)}
    )
    try:
        with TestClient(create_app(service)) as client:
            _mutate(client)
            _mutate(client, amount=2)
            assert _aggregate(client)["value"] == "1"
    finally:
        service.stop()


def test_reads_do_not_shift_the_mutation_fault_stream(tmp_path):
    """Aggregate draws come from their own generator, so a run that reads
    the aggregate meets exactly the same mutation faults as one that does
    not -- the property that keeps existing classes byte-identical."""

    def outcomes(directory, *, read):
        directory.mkdir()
        service = _service(directory, {"ledger": _endpoint(
            aggregate_stale_read_probability=0.5,
            aggregate_non_monotone_probability=0.5,
            faults={"server_error_probability": 0.5},
        )})
        try:
            with TestClient(create_app(service)) as client:
                codes = []
                for amount in range(12):
                    if read:
                        _aggregate(client)
                    codes.append(
                        mutate(client, "ledger",
                               body=envelope(amount_minor=amount),
                               reference=f"r{amount}").status_code
                    )
                return codes
        finally:
            service.stop()

    assert outcomes(tmp_path / "read", read=True) == outcomes(
        tmp_path / "quiet", read=False
    )


# ===========================================================================
# The client
# ===========================================================================


def test_the_client_reads_the_aggregate_as_an_exact_string(plain):
    service, test_client = plain
    _mutate(test_client)
    connector = MockLegacyApiConnector(
        base_url="http://testserver",
        endpoint="ledger",
        reconciliation_capability=ReconciliationCapability.NEGATIVE_ONLY_READBACK,
        connector_identity="mock-connector",
        connector_operation="mock.non-idempotent.v1/mutate",
        endpoint_profile_id="mock-endpoint",
        endpoint_profile_version="1",
        aggregate_increment=1,
        client=httpx.AsyncClient(
            transport=httpx.ASGITransport(app=create_app(service)),
            base_url="http://testserver",
        ),
    )
    observation = asyncio.run(
        connector.read_aggregate(target="account-redacted-17", readback_timeout=5)
    )
    assert (observation.aggregate_key, observation.value) == (
        "ledger:account-redacted-17", "1"
    )
    assert connector.aggregate_increment == 1
