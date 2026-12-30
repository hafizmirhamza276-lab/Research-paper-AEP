"""Phase 112: a read-back that is late or stale hides effects and never invents one."""

from __future__ import annotations

import json

import pytest
from fastapi.testclient import TestClient

from experiments.mock_api.config import ConfigError, load_config
from experiments.mock_api.service import MockLegacyAPI, create_app
from experiments.mock_api.supervisor import render_config
from experiments.mock_api.tests.test_service import envelope

TEMPLATE = "experiments/configs/matrix.yaml"


@pytest.fixture
def provider(tmp_path, monkeypatch):
    clock = {"ms": 1_000_000}
    monkeypatch.setattr("experiments.mock_api.service._now_ms", lambda: clock["ms"])
    started = []

    def start(name="one", seed=1, **faults):
        path = render_config(TEMPLATE, tmp_path / f"{name}.yaml", seed=seed,
                             ledger_path=tmp_path / f"{name}.sqlite3", fault_overrides=faults)
        api = MockLegacyAPI(load_config(path))
        api.start()
        started.append(api)
        client = TestClient(create_app(api))
        return api, clock, client

    yield start
    for api in started:
        api.stop()


def send(client, endpoint="payments"):
    assert client.post(f"/v1/endpoints/{endpoint}/mutations", content=json.dumps(envelope()),
                       headers={"x-aep-client-reference": "ref"}).status_code == 200


def ask(client, endpoint="payments"):
    return client.post(f"/v1/endpoints/{endpoint}/readback",
                       json={"client_reference": "ref"}).json()["result"]


def served(api):
    return [e for e in map(json.loads, api.run_log_path.read_text().splitlines())
            if e["event"] == "readback_served"]


@pytest.mark.parametrize("endpoint, before", [("payments", "NOT_APPLIED"),
                                              ("notifications", "UNKNOWN")])
def test_a_late_read_back_shows_a_call_only_after_the_delay(provider, endpoint, before):
    api, clock, client = provider(readback_visibility_delay_seconds=10.0)
    send(client, endpoint)
    clock["ms"] += 9_999
    assert ask(client, endpoint) == before
    clock["ms"] += 1
    assert ask(client, endpoint) == "APPLIED"
    assert [(e["applied"], e["visible"]) for e in served(api)] == [(1, 0), (1, 1)]


def test_a_stale_answer_omits_only_the_newest_call(provider):
    _, clock, client = provider(readback_stale_probability=1.0)
    send(client)
    assert ask(client) == "NOT_APPLIED"
    clock["ms"] += 5
    send(client)
    assert ask(client) == "APPLIED"  # two were applied, and one is hidden


def test_nothing_is_invented_where_nothing_was_applied(provider):
    api, _, client = provider(readback_stale_probability=0.5,
                              readback_visibility_delay_seconds=1.0)
    assert {ask(client) for _ in range(20)} == {"NOT_APPLIED"}
    assert not any(e["stale"] for e in served(api))


def test_stale_answers_are_a_function_of_the_seed_at_the_configured_rate(provider):
    def pattern(name, seed):
        api, _, client = provider(name, seed=seed, readback_stale_probability=0.3)
        send(client)
        return [ask(client) for _ in range(300)]

    first = pattern("a", 1)
    assert first == pattern("b", 1) != pattern("c", 2)
    assert 0.2 < first.count("NOT_APPLIED") / 300 < 0.4


def test_the_faults_of_a_mutation_do_not_move(provider):
    """The same seed gives the same timeouts and errors, whatever is asked in between."""
    drawn = []
    for name, faults in (("plain", {}), ("stale", {"readback_stale_probability": 0.5})):
        api, _, client = provider(name, timeout_probability=0.0, **faults)
        send(client)
        ask(client)
        drawn.append([api._random.random() for _ in range(5)])
    assert drawn[0] == drawn[1]


def test_without_the_faults_nothing_changes(provider, tmp_path):
    """Neither the digest of a configuration nor the run log of a service."""
    api, _, client = provider()
    send(client)
    assert ask(client) == "APPLIED" and served(api) == []
    explicit = render_config(TEMPLATE, tmp_path / "zero.yaml", seed=1,
                             ledger_path=api.config.ledger_path, fault_overrides={
                                 "readback_visibility_delay_seconds": 0.0,
                                 "readback_stale_probability": 0.0})
    assert load_config(explicit).config_digest == api.config.config_digest
    assert "readback" not in json.dumps(api.config.endpoint("payments").faults.echo())


@pytest.mark.parametrize("bad", [{"readback_stale_probability": 1.5},
                                 {"readback_visibility_delay_seconds": -1},
                                 {"readback_delay": 3}])
def test_a_mistyped_fault_is_refused(tmp_path, bad):
    with pytest.raises(ConfigError):
        render_config(TEMPLATE, tmp_path / "x.yaml", ledger_path=tmp_path / "x", seed=1,
                      fault_overrides=bad)
