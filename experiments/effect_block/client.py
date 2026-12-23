"""The model client and the spending limit.

**Key.** ``OPENAI_API_KEY`` is read from the environment at the moment of each
request. It is put in one header and nowhere else. No error text carries a
response body, because the provider's 401 body repeats part of the key.

**Spending limit.** Before a request is sent, its highest possible price is
written to ``spend.jsonl`` and synced. If the total would pass the limit, the
request is not sent and the run stops. After the reply the real price replaces
the highest one. A request whose reply was lost keeps its highest price. The
limit therefore holds across crashes and resumed runs.
"""

from __future__ import annotations

import fcntl
import json
import os
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

import httpx

KEY_ENV = "OPENAI_API_KEY"
URL = "https://api.openai.com/v1/responses"
PRICES = json.loads((Path(__file__).with_name("prices.json")).read_text(encoding="utf-8"))
MAX_OUTPUT_TOKENS = 400
#: Room for what the provider adds to a request, in tokens.
HIDDEN_TOKENS = 1000
#: Waits before a request that was not processed (rate limit, no connection) is sent again.
WAITS = 6
#: 429 codes that waiting does not cure.
EXHAUSTED = ("credit", "quota", "spend_limit", "usage_limit")


class StopRun(RuntimeError):
    """The run must end now. Finished episodes stay; the next run resumes."""


class EpisodeBroken(RuntimeError):
    """A network or provider fault. The episode restarts from the beginning."""


class NotSent(RuntimeError):
    """No connection was made, so the provider never saw the request."""


# -- Files that survive a crash -------------------------------------------------

def append_line(path: Path, row: dict[str, Any]) -> None:
    """Append one JSON line and sync it. A torn last line is closed off first."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "ab+") as handle:
        handle.seek(0, os.SEEK_END)
        if handle.tell():
            handle.seek(-1, os.SEEK_END)
            if handle.read(1) != b"\n":
                handle.write(b"\n")
        handle.write(json.dumps(row, sort_keys=True).encode() + b"\n")
        handle.flush()
        os.fsync(handle.fileno())


def read_lines(path: Path) -> list[dict[str, Any]]:
    """Every whole line. A line torn by a crash is skipped."""
    rows = []
    if path.exists():
        for line in path.read_bytes().split(b"\n"):
            try:
                rows.append(json.loads(line))
            except ValueError:
                continue
    return [row for row in rows if isinstance(row, dict)]


# -- Spending limit -------------------------------------------------------------

@dataclass
class Spend:
    path: Path
    limit: float
    _open: dict[int, float] = field(default_factory=dict)
    settled: float = 0.0
    _next: int = 0

    def __post_init__(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        # One process at a time: two would each see only their own requests.
        self._lock = open(self.path.with_suffix(".lock"), "w")  # noqa: SIM115
        try:
            fcntl.flock(self._lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            raise StopRun("another run is using this spending ledger") from None
        for row in read_lines(self.path):
            if "highest" in row:
                self._open[row["request"]] = row["highest"]
                self._next = max(self._next, row["request"] + 1)
            elif row["request"] in self._open:
                del self._open[row["request"]]
                self.settled += row["usd"]

    def close(self) -> None:
        self._lock.close()

    @property
    def total(self) -> float:
        """Settled prices, plus the highest price of every request without one."""
        return self.settled + sum(self._open.values())

    def reserve(self, highest: float, model: str) -> int:
        if self.total + highest > self.limit:
            raise StopRun(f"SPENDING LIMIT: {self.total:.4f} USD used or reserved. The next request "
                          f"could cost {highest:.4f} and pass the limit of {self.limit:.2f} USD.")
        request, self._next = self._next, self._next + 1
        append_line(self.path, {"request": request, "highest": highest, "model": model})
        self._open[request] = highest
        return request

    def settle(self, request: int, usd: float) -> None:
        append_line(self.path, {"request": request, "usd": usd})
        del self._open[request]
        self.settled += usd


def price(model: str, usage: dict[str, Any]) -> float:
    rate = PRICES["models"][model]
    details = usage.get("input_tokens_details") or {}
    cached = int(details.get("cached_tokens") or 0)
    written = int(details.get("cache_write_tokens") or 0)
    plain = int(usage["input_tokens"]) - cached - written
    return (plain * rate["input"] + cached * rate["cached_input"] + written * rate["cache_write"]
            + int(usage["output_tokens"]) * rate["output"]) / 1e6


def highest_price(model: str, body: bytes) -> float:
    """A token is at least one byte, so the body's bytes bound its tokens."""
    rate = PRICES["models"][model]
    return ((len(body) + HIDDEN_TOKENS) * rate["cache_write"]
            + MAX_OUTPUT_TOKENS * rate["output"]) / 1e6


# -- Client ---------------------------------------------------------------------

@dataclass
class Reply:
    items: list[dict[str, Any]]      # to be sent back as history
    calls: list[dict[str, Any]]      # {"id", "name", "arguments"}
    usage: dict[str, Any]
    served_model: str
    usd: float


def request_body(model: str, system: str, history: list[dict[str, Any]],
                 tools: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "model": model,
        "instructions": system,
        "input": history,
        "tools": tools,
        "tool_choice": "required",
        "parallel_tool_calls": False,
        "reasoning": {"effort": "none"},
        "max_output_tokens": MAX_OUTPUT_TOKENS,
        "store": False,
        # Explicit mode without a breakpoint: no cache reads and no cache writes.
        "prompt_cache_options": {"mode": "explicit"},
    }


@dataclass
class ResponsesClient:
    model: str
    spend: Spend
    transport: httpx.BaseTransport | None = None
    sleep: Callable[[float], None] = time.sleep

    def __post_init__(self) -> None:
        if self.model not in PRICES["models"]:
            raise StopRun(f"no price is recorded for {self.model}")
        self._http = httpx.Client(transport=self.transport or httpx.HTTPTransport(retries=0),
                                  timeout=120.0)

    def __repr__(self) -> str:
        return f"<ResponsesClient {self.model}>"

    def _send(self, body: bytes) -> httpx.Response:
        key = os.environ.get(KEY_ENV, "").strip()
        if not key:
            raise StopRun(f"{KEY_ENV} is not set")
        try:
            return self._http.post(URL, content=body, headers={
                "Authorization": f"Bearer {key}", "Content-Type": "application/json"})
        except (httpx.ConnectError, httpx.ConnectTimeout) as error:
            raise NotSent(type(error).__name__) from None
        except httpx.HTTPError as error:
            raise EpisodeBroken(f"network: {type(error).__name__}") from None
        except Exception as error:  # e.g. a key that is not a legal header value
            raise StopRun(f"request not sent: {type(error).__name__}") from None

    def respond(self, system: str, history: list[dict[str, Any]],
                tools: list[dict[str, Any]]) -> Reply:
        body = json.dumps(request_body(self.model, system, history, tools)).encode()
        for attempt in range(WAITS + 1):
            request = self.spend.reserve(highest_price(self.model, body), self.model)
            try:
                response = self._send(body)   # a lost reply keeps its highest price
            except NotSent as error:
                self.spend.settle(request, 0.0)
                if attempt == WAITS:
                    raise StopRun(f"no connection to the provider: {error}") from None
                self.sleep(min(60.0, 2.0 ** (attempt + 1)))
                continue
            status = response.status_code
            if status == 200:
                break
            code = self._code(response)
            if status >= 500:                 # may have been billed: keep the highest price
                raise EpisodeBroken(f"provider: HTTP {status} {code}")
            self.spend.settle(request, 0.0)   # refused before any work
            if status != 429 or any(word in code for word in EXHAUSTED):
                raise StopRun(f"provider refused the request: HTTP {status} {code}")
            if attempt == WAITS:
                raise StopRun("rate limit: still refused after waiting")
            self.sleep(self._wait(response, attempt))
        try:
            payload = response.json()
            usd = price(self.model, payload["usage"])
            output, served = payload["output"], payload["model"]
        except (ValueError, KeyError, TypeError):
            raise EpisodeBroken("provider: reply could not be read") from None
        self.spend.settle(request, usd)
        if payload.get("status") == "failed":
            raise EpisodeBroken("provider: status failed")
        items, calls = [], []
        for item in output:
            if item["type"] == "function_call":
                items.append({"type": "function_call", "call_id": item["call_id"],
                              "name": item["name"], "arguments": item["arguments"]})
                calls.append({"id": item["call_id"], "name": item["name"],
                              "arguments": item["arguments"]})
            elif item["type"] == "message":
                text = "".join(part.get("text", "") for part in item["content"])
                items.append({"role": "assistant", "content": text})
            else:                             # reasoning: replayed as received
                items.append(item)
        return Reply(items, calls, payload["usage"], served, usd)

    @staticmethod
    def _code(response: httpx.Response) -> str:
        """The provider's error code only. Its message can repeat part of the key."""
        try:
            error = response.json()["error"]
            code = str(error.get("code") or error.get("type") or "")
        except (ValueError, KeyError, TypeError, AttributeError):
            return ""
        return code if code.replace("_", "").isalnum() and len(code) < 60 else ""

    @staticmethod
    def _wait(response: httpx.Response, attempt: int) -> float:
        try:
            return min(60.0, max(1.0, float(response.headers["retry-after"])))
        except (KeyError, ValueError):
            return min(60.0, 2.0 ** (attempt + 1))
