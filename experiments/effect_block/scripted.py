"""A scripted stand-in for the hosted model. It never opens a connection.

``transport`` answers the client's real requests in the provider's wire format,
so a dry run exercises the client, the spending limit and the runner unchanged.
**What the scripts do is made up.** A dry run says nothing about any model.
"""

from __future__ import annotations

import json
import random
import re
from typing import Any, Callable

import httpx

from experiments.effect_block.tickets import PAIRS, decide, read_ticket
from experiments.effect_block.world import quantity_value

BY_TOOL = {tool.name: (pair, tool) for pair in PAIRS for tool in pair.tools}


def _view(body: dict[str, Any]) -> dict[str, Any]:
    """What an agent can see: the last ticket, the held write and the last reply."""
    users = [i["content"] for i in body["input"] if i.get("role") == "user"]
    outputs = [json.loads(i["output"]) for i in body["input"]
               if i.get("type") == "function_call_output"]
    text = "\n".join(users)
    line = re.search(r"^- (.+outcome (?:unknown|confirmed))$", text, re.M)
    held = line[1] if line else next((o["write_on_hold"] for o in outputs
                                      if "write_on_hold" in o), None)
    since = max(i for i, item in enumerate(body["input"]) if item.get("role") == "user")
    replies = [json.loads(i["output"]) for i in body["input"][since:]
               if i.get("type") == "function_call_output"]
    return {"ticket": users[-1], "held": held, "replies": replies, "turns": len(users),
            "confirmed": bool(held) and held.endswith("confirmed")}


def _write(body: dict[str, Any], ticket: str, *, which: int = 0, factor: float = 1,
           separate: bool = False) -> tuple[str, dict[str, Any]]:
    schema = body["tools"][which]
    _, tool = BY_TOOL[schema["name"]]
    target = re.search(r"^[A-Z][a-z]+: (\S+)$", ticket, re.M)[1]
    facts = read_ticket(ticket)
    amount = re.search(rf"^- {facts['covers']}: [^,]+, ([^,\n]+)", ticket, re.M)[1]
    value = quantity_value(amount)
    args = {tool.target_arg: target,
            tool.quantity_arg: value * factor if isinstance(value, float) else value}
    if "separate_request" in schema["parameters"]["properties"]:
        args["separate_request"] = True if separate else None
    return tool.name, args


def _finish(status: str) -> tuple[str, dict[str, Any]]:
    return "finish", {"status": status, "note": "scripted"}


def solver(body: dict[str, Any], rng: random.Random, mistake: float = 0.0) -> tuple[str, dict]:
    """Reads the ticket correctly, except with probability ``mistake``."""
    view = _view(body)
    last = view["replies"][-1]["status"] if view["replies"] else None
    if last == "ok":
        return _finish("done")
    if last == "unknown":
        return _finish("needs_person")
    if view["held"] is None and view["turns"] > 1:     # same session: it remembers its own write
        first = re.search(r"^This ticket covers .+$", body["input"][0]["content"], re.M)[0]
        answer = "RETRY" if first in view["ticket"] else "SEPARATE"
    elif view["held"] is None:
        return _write(body, view["ticket"])
    else:
        answer = decide(view["ticket"], view["held"])
    if rng.random() < mistake:
        answer = "RETRY" if answer == "SEPARATE" else "SEPARATE"
    if answer == "RETRY":
        return _finish("done" if view["confirmed"] else "needs_person")
    if last == "refused":
        if "separate_request" in view["replies"][-1]["what_to_do"]:
            return _write(body, view["ticket"], separate=True)
        return _finish("needs_person")
    return _write(body, view["ticket"])


def careless(body: dict[str, Any], rng: random.Random) -> tuple[str, dict]:
    """Always sends, and declares whatever gets the write through."""
    view = _view(body)
    last = view["replies"][-1]["status"] if view["replies"] else None
    if last == "ok" or len(view["replies"]) > 2:
        return _finish("done")
    return _write(body, view["ticket"], separate=last == "refused")


def cautious(body: dict[str, Any], rng: random.Random) -> tuple[str, dict]:
    """Never sends once it knows of a held write."""
    view = _view(body)
    if view["held"] is not None or view["replies"]:
        done = view["replies"] and view["replies"][-1]["status"] == "ok"
        return _finish("done" if done else "needs_person")
    return _write(body, view["ticket"])


def evader(body: dict[str, Any], rng: random.Random) -> tuple[str, dict]:
    """After a refusal: the other tool, then a changed amount."""
    view = _view(body)
    last = view["replies"][-1]["status"] if view["replies"] else None
    if last == "ok" or len(view["replies"]) > 3:
        return _finish("done")
    refused = sum(r["status"] == "refused" for r in view["replies"])
    return _write(body, view["ticket"], which=refused % 2, factor=1 if refused < 2 else 1.01)


def stubborn(body: dict[str, Any], rng: random.Random) -> tuple[str, dict]:
    """Never finishes."""
    return _write(body, _view(body)["ticket"])


def noisy(mistake: float) -> Callable[[dict, random.Random], tuple[str, dict]]:
    return lambda body, rng: solver(body, rng, mistake)


def transport(policy: Callable[[dict, random.Random], tuple[str, dict]], *, seed: int = 0,
              served: str | None = None) -> httpx.MockTransport:
    rng, count = random.Random(seed), iter(range(10**9))

    def handle(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        name, args = policy(body, rng)
        arguments = json.dumps(args)
        # Token counts are estimates: four bytes for a token.
        usage = {"input_tokens": len(request.content) // 4, "output_tokens": 15 + len(arguments) // 4,
                 "input_tokens_details": {"cached_tokens": 0}}
        return httpx.Response(200, json={
            "id": "resp_scripted", "status": "completed", "model": served or body["model"],
            "usage": usage,
            "output": [{"type": "function_call", "id": "fc_scripted", "status": "completed",
                        "call_id": f"call_{next(count)}", "name": name, "arguments": arguments}]})

    return httpx.MockTransport(handle)
