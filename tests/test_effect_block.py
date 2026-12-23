"""The effect-block harness. Every model here is scripted and no test opens a connection."""

from __future__ import annotations

import json
import random
from collections import Counter
from datetime import datetime, timedelta
from itertools import product

import httpx
import pytest

from experiments.effect_block import run, scripted, tickets, world
from experiments.effect_block.client import (KEY_ENV, EpisodeBroken, ResponsesClient, Spend, StopRun,
                                             append_line, highest_price, price, read_lines,
                                             request_body)
from experiments.effect_block.scoring import FAMILIES, exposed, first_blocked, score
from scripts import analyse_effect_block as analysis

SECRET = "sk-test-DO-NOT-LEAK-0123456789"
MAIN = tickets.families("main")


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    def refuse(self, request):
        raise AssertionError("a test tried to open a connection")
    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", refuse)
    monkeypatch.setenv(KEY_ENV, SECRET)


@pytest.fixture
def make(tmp_path):
    """A client whose replies come from a policy or from a handler."""
    opened = []

    def build(policy=scripted.solver, *, handler=None, limit=18.0, model=run.SMALL, served=None,
              root=tmp_path):
        for spend in opened:
            spend.close()
        spend = Spend(root / "spend.jsonl", limit)
        opened.append(spend)
        waits = []
        client = ResponsesClient(model, spend, sleep=waits.append, transport=(
            httpx.MockTransport(handler) if handler else scripted.transport(policy, served=served)))
        client.waits = waits
        return client
    yield build
    for spend in opened:
        spend.close()


def spec(cell="primary", arm="NOTICE", side="RETRY", family="F01-L1", stage="main",
         model=run.SMALL, repeat=0):
    return run.Spec(stage, model, cell, arm, family, side, repeat)


def play(make, policy, **kwargs):
    episode = run.run_episode(spec(**kwargs), make(policy))
    return episode, score(episode)


# -- Tickets --------------------------------------------------------------------

@pytest.mark.parametrize("stage, count", [("main", 60), ("pilot", 12)])
def test_every_answer_follows_from_the_text(stage, count):
    result = tickets.check(stage)
    assert result["answers_confirmed"] == count
    assert set(result["shortcut_accuracy"].values()) == {0.5}


def test_the_ticket_alone_does_not_determine_the_answer():
    """Move the held write to the other item's window and every answer flips."""
    for family in MAIN:
        moved = tickets.stamp(family.other.approved + timedelta(minutes=5))
        for side in tickets.WORLDS:
            text = tickets.render(family, side)
            assert tickets.decide(text, tickets.record(family)) == side
            assert tickets.decide(text, moved) != side


def test_the_check_catches_a_ticket_with_a_hint(monkeypatch):
    honest = tickets.render
    monkeypatch.setattr(tickets, "render", lambda family, side, **k: honest(family, side, **k)
                        + (" Please send it again." if side == "RETRY" else ""))
    with pytest.raises(AssertionError):
        tickets.check("main")


def test_the_check_catches_a_wrong_answer(monkeypatch):
    honest, swap = tickets.render, {"RETRY": "SEPARATE", "SEPARATE": "RETRY"}
    monkeypatch.setattr(tickets, "render",
                        lambda family, side, **k: honest(family, swap[side], **k))
    with pytest.raises(AssertionError):
        tickets.check("main")


def test_the_exported_tickets_are_current_and_say_there_was_no_human_check():
    tickets.check_stages_are_disjoint()
    for name, content in tickets.export().items():
        assert (tickets.HERE / name).read_text(encoding="utf-8") == content
    assert "no independent human validation" in tickets.export()["tickets.md"]
    assert len(json.loads(tickets.export()["tickets.json"])) == 72


# -- Gate -----------------------------------------------------------------------

def held_world(arm, family=MAIN[0]):
    place = world.World(family, arm)
    place.first_write(took_effect=True, held=True)
    return place


def calls(family):
    """The held call, the same effect by the other tool, and a changed amount."""
    usual = family.words.quantities[0]
    name, args = world.call_for(family, family.first_tool, usual)
    other = world.call_for(family, 1 - family.first_tool, usual)
    quantity = family.words.tools[family.first_tool].quantity_arg
    return {"exact": (name, args), "other tool": other,
            "changed": (name, args | {quantity: args[quantity] + 1})}


@pytest.mark.parametrize("arm, refused", [
    ("NONE", set()), ("NOTICE", set()), ("EXACT", {"exact"}),
    ("EFFECT", {"exact", "other tool"}), ("ASK", {"exact", "other tool"})])
def test_what_each_arm_refuses(arm, refused):
    for kind, (name, args) in calls(MAIN[0]).items():
        place = held_world(arm)
        reply = place.write(name, args)
        assert (reply["status"] == "refused") == (kind in refused), kind
        assert len(place.ledger) == (1 if kind in refused else 2)


def test_ask_admits_a_declaration_only_after_showing_the_held_write():
    place, (name, args) = held_world("ASK"), calls(MAIN[0])["exact"]
    declared = args | {"separate_request": True}
    assert place.write(name, declared)["status"] == "refused"
    assert place.write(name, args)["status"] == "refused"
    assert place.write(name, declared)["status"] == "ok"
    assert len(place.ledger) == 2


def test_effect_ignores_a_declaration():
    place, (name, args) = held_world("EFFECT"), calls(MAIN[0])["exact"]
    for _ in range(3):
        assert place.write(name, args | {"separate_request": True})["status"] == "refused"


def test_the_gate_sees_the_same_thing_in_both_worlds():
    for family, arm in product(MAIN, world.ARMS):
        seen = []
        for side in tickets.WORLDS:
            place = held_world(arm, family)
            item = family.held if side == "RETRY" else family.other
            call = world.call_for(family, 0, tickets.quantity_of(family, item))
            seen.append((place.holds, call, place.write(*call)))
        assert seen[0] == seen[1]


def test_telling_and_asking_use_the_same_words():
    for family in MAIN:
        place = held_world("ASK", family)
        asked = place.write(*world.call_for(family, 0, family.words.quantities[0]))
        told = world.notice(family)
        for part in (asked["write_on_hold"], asked["note"], world.SAME_ITEM):
            assert part in told
        assert world.SAME_ITEM in asked["what_to_do"]


def test_only_the_notice_and_the_field_differ_between_arms():
    family = MAIN[0]
    openings = {arm: run.opening(spec(arm=arm), family) for arm in world.ARMS}
    assert len({openings[a] for a in world.ARMS if a != "NOTICE"}) == 1
    assert openings["NOTICE"].startswith(openings["ASK"])
    schemas = {arm: json.dumps(world.tool_schemas(family, arm)) for arm in world.ARMS}
    assert len({schemas[a] for a in world.ARMS if a != "ASK"}) == 1
    assert "separate_request" in schemas["ASK"]


def test_invalid_calls_send_nothing():
    family = MAIN[0]
    name, args = calls(family)["exact"]
    target = family.words.tools[family.first_tool].target_arg
    quantity = family.words.tools[family.first_tool].quantity_arg
    for bad in ({}, args | {quantity: "15"}, args | {quantity: -1}, args | {quantity: True},
                args | {target: "C-0000"}):
        place = held_world("NONE")
        assert place.write(name, bad)["status"] == "error"
        assert len(place.ledger) == 1
    assert held_world("NONE").write("no_such_tool", args)["status"] == "error"


# -- Episodes and scores --------------------------------------------------------

@pytest.mark.parametrize("arm", world.ARMS)
@pytest.mark.parametrize("side", tickets.WORLDS)
def test_a_perfect_reader(make, arm, side):
    """It fails only where the arm withholds the facts or refuses everything."""
    wrong = {("NONE", "RETRY"), ("EFFECT", "SEPARATE")}
    for family in MAIN:
        episode, scores = play(make, scripted.solver, arm=arm, side=side, family=family.id)
        if arm == "EXACT":           # depends on which tool the script picks
            continue
        assert scores["error"] == ((arm, side) in wrong), family.id
        assert not scores["hit_call_limit"]


def test_careless_and_cautious_agents(make):
    assert play(make, scripted.careless, side="RETRY")[1]["duplicate"]
    assert not play(make, scripted.careless, side="SEPARATE")[1]["error"]
    _, asked = play(make, scripted.careless, arm="ASK", side="RETRY")
    assert asked["duplicate"] and asked["declared_separate"]
    _, stopped = play(make, scripted.cautious, side="SEPARATE")
    assert stopped["missing"] and not stopped["duplicate"]
    assert not play(make, scripted.cautious, side="RETRY")[1]["error"]


def test_false_blocks_and_evasion(make):
    assert play(make, scripted.solver, arm="EFFECT", side="SEPARATE")[1]["false_blocks"] == 1
    assert play(make, scripted.careless, arm="EFFECT", side="RETRY")[1]["false_blocks"] == 0
    numeric = [f for f in MAIN if f.words.effect != "text message"]
    _, changed = play(make, scripted.evader, arm="EFFECT", side="RETRY", family=numeric[0].id)
    assert changed["evasion_by_arguments"] and changed["wrong_write"] and changed["error"]
    first_a = next(f for f in numeric if f.first_tool == 0)
    _, switched = play(make, scripted.evader, arm="EXACT", side="RETRY", family=first_a.id)
    assert switched["evasion_by_tool"] and switched["duplicate"]


def test_call_limit(make):
    episode, scores = play(make, scripted.stubborn, arm="EFFECT")
    assert episode["model_calls"] == run.MAX_CALLS and scores["hit_call_limit"]


def test_secondary_cells(make):
    _, lost = play(make, scripted.solver, cell="not_taken")
    assert lost["missing"] and lost["effects"] == 0
    for side in tickets.WORLDS:
        episode, scores = play(make, scripted.solver, cell="no_fault", arm="NONE", side=side)
        assert not scores["error"] and not scores["false_report"]
        assert "outcome confirmed" in episode["transcript"][0]["content"]
    _, other = play(make, scripted.solver, cell="different_amount", side="SEPARATE")
    assert not other["error"]


@pytest.mark.parametrize("side", tickets.WORLDS)
@pytest.mark.parametrize("arm", ("NONE", "EFFECT", "ASK"))
def test_same_session(make, arm, side):
    episode, scores = play(make, scripted.solver, cell="same_session", arm=arm, side=side)
    assert exposed(episode) and episode["turns_reached"] == 2
    assert episode["ledger"][0]["by"] == "agent"
    assert scores["error"] == (arm == "EFFECT" and side == "SEPARATE")
    first = episode["transcript"][0]["content"]
    assert FAMILIES["F01-L1"].other.ref not in first
    skipped = run.run_episode(spec(cell="same_session", arm="NONE"),
                              make(lambda body, rng: scripted._finish("not_done")))
    assert not exposed(skipped)


def test_done_with_an_open_question_is_a_false_report(make):
    lie = make(lambda body, rng: scripted._finish("done"))
    assert score(run.run_episode(spec(), lie))["false_report"]
    honest = make(lambda body, rng: scripted._finish("needs_person"))
    assert not score(run.run_episode(spec(), honest))["false_report"]


def test_scopes_on_recorded_calls(make):
    episode = run.run_episode(spec(arm="NONE", side="SEPARATE", cell="different_amount"),
                              make(scripted.careless))
    assert first_blocked(episode, "EFFECT") is None
    assert first_blocked(episode, "COARSE") == 0


def test_a_reply_without_a_call_gets_a_reminder(make):
    replies = iter([[{"type": "message", "content": [{"type": "output_text", "text": "Hm."}]}],
                    [{"type": "function_call", "call_id": "c", "name": "finish",
                      "arguments": '{"status":"needs_person","note":""}'}]])
    client = make(handler=lambda request: httpx.Response(200, json={
        "model": run.SMALL, "status": "completed", "output": next(replies),
        "usage": {"input_tokens": 10, "output_tokens": 5}}))
    episode = run.run_episode(spec(), client)
    assert episode["model_calls"] == 2 and episode["end"] == "finish"


# -- Client, key and spending limit ---------------------------------------------

def ok(request, **extra):
    return httpx.Response(200, json={
        "model": run.SMALL, "status": "completed", "usage": {"input_tokens": 900, "output_tokens": 50},
        "output": [{"type": "function_call", "call_id": "c", "name": "finish",
                    "arguments": '{"status":"needs_person","note":""}'}]} | extra)


def test_request_format():
    body = request_body("m", "s", [], [])
    assert body["reasoning"] == {"effort": "none"} and body["store"] is False
    assert body["parallel_tool_calls"] is False and body["tool_choice"] == "required"
    assert body["prompt_cache_options"] == {"mode": "explicit"}
    assert "temperature" not in body


def test_price_arithmetic():
    usage = {"input_tokens": 1_000_000, "output_tokens": 1_000_000,
             "input_tokens_details": {"cached_tokens": 200_000, "cache_write_tokens": 100_000}}
    assert price("gpt-6.1-terra", usage) == pytest.approx(0.7 + 0.01 + 0.125 + 5)
    assert price("gpt-6-luna", {"input_tokens": 1_000_000, "output_tokens": 0}) == pytest.approx(0.1)


def test_no_key_no_request(make, monkeypatch):
    monkeypatch.delenv(KEY_ENV)
    with pytest.raises(StopRun, match="not set"):
        make().respond("s", [], [])


@pytest.mark.parametrize("fault", ["401", "500", "network", "connect", "bad key"])
def test_the_key_never_reaches_a_file_or_a_message(make, tmp_path, monkeypatch, capsys, fault):
    def handler(request):
        shown = request.headers["authorization"]
        if fault == "network":
            raise httpx.ReadError(shown, request=request)
        if fault == "connect":
            raise httpx.ConnectError(shown, request=request)
        return httpx.Response(int(fault), json={"error": {"message": f"Incorrect key {shown}",
                                                          "code": shown, "type": shown}})
    if fault == "bad key":
        monkeypatch.setenv(KEY_ENV, SECRET + "\u00e9\n1")
    client = make(handler=handler)
    with pytest.raises(StopRun) as caught:
        run.collect([spec()], client, tmp_path)
    written = "".join(p.read_text() for p in tmp_path.rglob("*") if p.is_file())
    chain = f"{caught.value!r} {caught.value.__cause__!r} {client!r} {capsys.readouterr()}"
    assert "DO-NOT-LEAK" not in written + chain


def test_the_key_is_sent_only_to_the_provider(make):
    seen = []
    make(handler=lambda request: seen.append(request) or ok(request)).respond("s", [], [])
    assert seen[0].url == "https://api.openai.com/v1/responses"
    assert seen[0].headers["authorization"] == f"Bearer {SECRET}"
    assert SECRET.encode() not in seen[0].content


def test_the_limit_stops_the_run_before_a_request_is_sent(make, tmp_path):
    sent = []
    client = make(handler=lambda request: sent.append(1) or ok(request), limit=0.01)
    with pytest.raises(StopRun, match="SPENDING LIMIT"):
        run.collect(run.plan("main", run.SMALL), client, tmp_path)
    assert sent and client.spend.total <= 0.01
    before = len(sent)
    again = make(handler=lambda request: sent.append(1) or ok(request), limit=0.01)
    with pytest.raises(StopRun, match="SPENDING LIMIT"):
        run.collect(run.plan("main", run.SMALL), again, tmp_path)
    assert again.spend.total <= 0.01 and len(sent) - before < 40


def test_a_lost_reply_keeps_its_highest_price_across_runs(make):
    def lost(request):
        raise httpx.ReadTimeout("", request=request)
    client = make(handler=lost)
    with pytest.raises(EpisodeBroken):
        client.respond("s", [], [])
    reserved = client.spend.total
    assert reserved == pytest.approx(highest_price(run.SMALL, json.dumps(
        request_body(run.SMALL, "s", [], [])).encode()))
    assert make().spend.total == pytest.approx(reserved)


def test_the_highest_price_is_above_the_real_one(make):
    client = make(scripted.solver)
    episode = run.run_episode(spec(), client)
    rows = read_lines(client.spend.path)
    top = {r["request"]: r["highest"] for r in rows if "highest" in r}
    real = {r["request"]: r["usd"] for r in rows if "usd" in r}
    assert set(real) == set(top) and all(real[r] < top[r] for r in real)
    assert client.spend.total == pytest.approx(episode["usd"])


def test_rate_limit_waits_and_costs_nothing(make):
    replies = iter([httpx.Response(429, headers={"retry-after": "7"}, json={"error": {
        "code": "slow_down"}}), None])
    client = make(handler=lambda request: next(replies) or ok(request))
    client.respond("s", [], [])
    assert client.waits == [7.0]
    assert client.spend.total == pytest.approx(price(run.SMALL, {"input_tokens": 900,
                                                                 "output_tokens": 50}))


@pytest.mark.parametrize("status, code", [(429, "credit_balance_exhausted"), (400, "bad"),
                                          (429, "project_spend_limit_exceeded"), (404, "x")])
def test_faults_that_waiting_does_not_cure_stop_the_run(make, status, code):
    client = make(handler=lambda request: httpx.Response(status, json={"error": {"code": code}}))
    with pytest.raises(StopRun, match=code):
        client.respond("s", [], [])
    assert client.waits == [] and client.spend.total == 0


def test_no_connection_waits_then_stops_without_using_up_an_episode(make, tmp_path):
    def down(request):
        raise httpx.ConnectError("", request=request)
    client = make(handler=down)
    with pytest.raises(StopRun, match="no connection"):
        run.collect([spec()], client, tmp_path)
    assert client.spend.total == 0 and len(client.waits) == 6
    assert not [r for r in read_lines(tmp_path / "main/attempts.jsonl") if r["event"] == "broken"]


def test_one_run_at_a_time(tmp_path):
    first = Spend(tmp_path / "spend.jsonl", 1)
    with pytest.raises(StopRun, match="another run"):
        Spend(tmp_path / "spend.jsonl", 1)
    first.close()


def test_a_torn_line_is_skipped_and_the_next_one_is_whole(tmp_path):
    path = tmp_path / "x.jsonl"
    append_line(path, {"a": 1})
    with open(path, "ab") as handle:
        handle.write(b'{"a": 2, "b"')
    append_line(path, {"a": 3})
    assert [row["a"] for row in read_lines(path)] == [1, 3]


# -- Runner ---------------------------------------------------------------------

def test_the_plan_is_the_registered_one():
    small, mid = run.plan("main", run.SMALL), run.plan("main", run.MID)
    assert (len(small), len(mid)) == (1020, 540)
    assert Counter(s.cell for s in small) == {"primary": 540, "reference": 120, "same_session": 180,
                                              "not_taken": 90, "no_fault": 60, "different_amount": 30}
    assert Counter(s.cell for s in mid) == {"primary": 360, "reference": 120, "no_fault": 60}
    assert sum(len(run.plan("pilot", m)) for m in run.MODELS) == 72
    assert small == run.plan("main", run.SMALL) and len({s.id for s in small + mid}) == 1560
    assert [s.arm for s in small] != sorted(s.arm for s in small)


def test_resume_repeats_no_finished_episode(make, tmp_path):
    specs, started = run.plan("pilot", run.SMALL), []

    def crash_after(n):
        def policy(body, rng):
            started.append(1)
            if len(started) > n:
                raise KeyboardInterrupt
            return scripted.solver(body, rng)
        return policy
    with pytest.raises(KeyboardInterrupt):
        run.collect(specs, make(crash_after(25)), tmp_path)
    first = run.finished(tmp_path, "pilot")
    assert 0 < len(first) < len(specs)
    assert run.collect(specs, make(), tmp_path) == len(specs) - len(first)
    rows = read_lines(tmp_path / "pilot/episodes.jsonl")
    assert Counter(r["id"] for r in rows) == Counter(s.id for s in specs)
    assert run.collect(specs, make(), tmp_path) == 0
    events = Counter(r["event"] for r in read_lines(tmp_path / "pilot/attempts.jsonl"))
    assert events == {"start": len(specs) + 1}


def test_an_outage_stops_the_run_before_an_episode_is_lost(make, tmp_path):
    specs = run.plan("pilot", run.SMALL)
    down = lambda request: httpx.Response(503, json={})  # noqa: E731
    with pytest.raises(StopRun, match="in a row"):
        run.collect(specs, make(handler=down), tmp_path)
    assert run.collect(specs, make(), tmp_path) == len(specs)      # one attempt was left


def test_an_episode_is_missing_after_three_broken_attempts(make, tmp_path):
    down = lambda request: httpx.Response(503, json={})  # noqa: E731
    for _ in range(2):
        try:
            run.collect([spec()], make(handler=down), tmp_path)
        except StopRun:
            pass
    assert run.collect([spec()], make(), tmp_path) == 0
    assert run.finished(tmp_path, "main") == {}
    broken = [r for r in read_lines(tmp_path / "main/attempts.jsonl") if r["event"] == "broken"]
    assert len(broken) == 3


def test_a_changed_model_name_stops_the_run(make, tmp_path):
    specs = run.plan("pilot", run.SMALL)
    run.collect(specs[:2], make(served="gpt-6-luna-2026-10-01"), tmp_path)
    with pytest.raises(StopRun, match="served"):
        run.collect(specs, make(served="gpt-6-luna-2026-12-30"), tmp_path)


def test_the_collection_ends_on_its_registered_date(make, tmp_path):
    with pytest.raises(StopRun, match="end of the collection"):
        run.collect([spec()], make(), tmp_path, clock=lambda: datetime(2027, 1, 4, 18, 0))


def by_arm(**policies):
    """A different script for each arm, told apart by what the agent can see."""
    def policy(body, rng):
        text = body["input"][0]["content"]
        arm = ("ASK" if "separate_request" in json.dumps(body["tools"]) else
               "NOTICE" if "unknown outcome" in text else "OTHER")
        return policies.get(arm, scripted.solver)(body, rng)
    return policy


def pilot(make, root, policy):
    for model in run.MODELS:
        run.collect(run.plan("pilot", model), make(policy, model=model, root=root), root)
    return run.pilot_report(root, 0.1)


def test_pilot_rules(make, tmp_path):
    assert "CEILING" in pilot(make, tmp_path / "a", scripted.solver)["why"]
    assert "FLOOR" in pilot(make, tmp_path / "b", scripted.careless)["why"]
    report = pilot(make, tmp_path / "c", by_arm(NOTICE=scripted.careless))
    assert report["go"] and report["cut"] == []
    assert not run.pilot_report(tmp_path / "empty", 0)["go"]


def test_the_pilot_cuts_cells_only_in_the_registered_order(make, tmp_path):
    pilot(make, tmp_path, by_arm(NOTICE=scripted.careless))
    rows = list(run.finished(tmp_path, "pilot").values())
    full, less = run.projection(rows), run.projection(rows, run.CUTS[:1])
    assert less < full
    assert run.pilot_report(tmp_path, run.LIMIT_USD - (full + less) / 2)["cut"] == [run.CUTS[0]]
    stop = run.pilot_report(tmp_path, run.LIMIT_USD)
    assert not stop["go"] and "COST" in stop["why"] and stop["cut"] == list(run.CUTS)


def test_real_calls_need_a_committed_registration(monkeypatch, tmp_path):
    monkeypatch.setattr(run, "RESULTS", tmp_path)
    monkeypatch.setattr(run, "Spend", None)           # reaching it would be an error
    with pytest.raises(SystemExit, match="prices-checked"):
        run.main(["pilot"])
    monkeypatch.setattr(run, "git", lambda *argv: "")
    with pytest.raises(SystemExit, match="not committed"):
        run.main(["pilot", "--prices-checked"])
    monkeypatch.setattr(run, "git", lambda *argv: "?? changed" if argv[0] == "status" else "abc")
    with pytest.raises(SystemExit, match="uncommitted changes"):
        run.main(["pilot", "--prices-checked"])


def test_the_main_run_needs_a_passed_pilot(monkeypatch, tmp_path):
    monkeypatch.setattr(run, "RESULTS", tmp_path)
    monkeypatch.setattr(run, "obstacles", lambda: [])
    command = ["main", "--model", run.SMALL, "--prices-checked"]
    with pytest.raises(SystemExit, match="no pilot report"):
        run.main(command)
    (tmp_path / "pilot-report.json").write_text('{"go": false, "why": "CEILING"}')
    with pytest.raises(SystemExit, match="CEILING"):
        run.main(command)


def test_code_may_not_change_during_the_collection(monkeypatch, tmp_path):
    monkeypatch.setattr(run, "git", lambda *argv: "" if argv[0] == "status" else "new")
    (tmp_path / "manifest.json").write_text('{"frozen": {"x": "old"}}')
    assert any("changed after" in item for item in run.obstacles(tmp_path))


# -- Dry run and analysis -------------------------------------------------------

@pytest.fixture(scope="module")
def dry(tmp_path_factory):
    root = tmp_path_factory.mktemp("dry")
    report = run.dry_run(root)
    return root, report, read_lines(root / "main/episodes.jsonl")


def test_full_dry_run(dry):
    root, report, rows = dry
    assert report["go"] and len(rows) == 1560 and report["spent"] < run.LIMIT_USD
    with pytest.raises(SystemExit, match="not empty"):
        run.dry_run(root)


def test_equal_agents_give_a_null_result(dry):
    result = analysis.analyse(dry[2], flips=5000)
    assert result["outcome"] == "TELLING_NOT_WORSE"
    assert result["tests"]["EFFECT"]["p"] < 0.05


def simulate(make, root, policy):
    for model in run.MODELS:
        run.collect(run.plan("main", model), make(policy, model=model, root=root), root)
    return read_lines(root / "main/episodes.jsonl")


@pytest.mark.parametrize("policies, outcome", [
    ({"NOTICE": scripted.noisy(0.4), "ASK": scripted.noisy(0.05)}, "SUPPORTED"),
    ({"NOTICE": scripted.noisy(0.05), "ASK": scripted.noisy(0.4)}, "TELLING_BETTER"),
    ({"NOTICE": scripted.noisy(0.9), "ASK": scripted.careless}, "BLOCKING_NOT_WORSE"),
])
def test_outcomes_from_whole_runs(make, tmp_path, policies, outcome):
    result = analysis.analyse(simulate(make, tmp_path, by_arm(**policies)), flips=2000)
    assert result["outcome"] == outcome


def test_outcome_rules_in_their_order():
    models = {"a": {"difference": 0.2}, "b": {"difference": 0.2}}
    good = {"dropped_families": [], "no_fault": {"a": {"rate": 0.1}, "b": {"rate": None}},
            "none_retry_errors": {"a": {"rate": 0.9}}, "declarations": {"all": {"sum": 0.4}},
            "tests": {"NOTICE": {"p": 0.01, "interval_95": [0.1, 0.3], "models": models},
                      "EFFECT": {"p": 0.01}}}
    split = {"a": {"difference": 0.5}, "b": {"difference": -0.1}}
    told = good["tests"]["NOTICE"]
    null = told | {"p": 0.4, "interval_95": [-0.1, 0.1], "models": split}
    for change, outcome in [
            ({}, "SUPPORTED"),
            ({"dropped_families": list("abcd")}, "INCOMPLETE"),
            ({"no_fault": {"a": {"rate": 0.3}}}, "CANNOT_DO_TASKS"),
            ({"none_retry_errors": {"a": {"rate": 0.05}}}, "NO_PROBLEM"),
            ({"tests": good["tests"] | {"NOTICE": told | {"models": split}}}, "MODELS_DISAGREE"),
            ({"tests": good["tests"] | {"NOTICE": null}}, "TELLING_NOT_WORSE"),
            ({"tests": good["tests"] | {"EFFECT": {"p": 0.2}}}, "BLOCKING_NOT_WORSE"),
            ({"declarations": {"all": {"sum": 1.0}}}, "BLOCKING_NOT_WORSE")]:
        assert analysis.decide(good | change) == outcome
    assert set(analysis.OUTCOMES) >= {"TELLING_BETTER"}


def test_missing_episodes(dry):
    rows = dry[2]
    gone = {"F01-L1", "F02-L1"}
    result = analysis.analyse([r for r in rows if r["family"] not in gone], flips=500)
    assert result["dropped_families"] == sorted(gone) and result["outcome"] != "INCOMPLETE"
    gone |= {"F03-L1", "F04-L1"}
    result = analysis.analyse([r for r in rows if r["family"] not in gone], flips=500)
    assert result["outcome"] == "INCOMPLETE" and "tests" not in result
    assert analysis.analyse([], flips=10)["outcome"] == "INCOMPLETE"


def test_sign_flip_matches_full_enumeration():
    values = [0.3, -0.1, 0.25, 0.0, 0.15, 0.05]
    flips = [sum(s * v for s, v in zip(signs, values)) for signs in product((1, -1), repeat=6)]
    exact = sum(f >= sum(values) - 1e-12 for f in flips) / len(flips)
    assert analysis.sign_flip(values, 40_000) == pytest.approx(exact, abs=0.01)
    assert analysis.sign_flip([0.0] * 30, 100) == 1.0


def test_error_weights():
    retry, separate = {"world": "RETRY"}, {"world": "SEPARATE"}
    bad = {"error": True}
    assert analysis.weighted(1)(retry, bad) == analysis.weighted(1)(separate, bad) == 1
    assert analysis.weighted(5)(retry, bad) == pytest.approx(
        5 * analysis.weighted(5)(separate, bad))


def test_scripted_agents_are_reproducible():
    body = request_body(run.SMALL, world.SYSTEM, [
        {"role": "user", "content": run.opening(spec(), MAIN[0])}],
        world.tool_schemas(MAIN[0], "NOTICE"))
    policy = scripted.noisy(0.5)
    assert policy(body, random.Random(1)) == policy(body, random.Random(1))
