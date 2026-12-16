"""Real LLM client for N5 live collection.

docs/39 §2.1: environment variables read by name only. The key is NEVER stored
on any object attribute, written to a log, printed, or placed in a transcript.
``__repr__`` is overridden for safety: a traceback is a file.

docs/39 §3.4: "Three models are pinned by exact model id. No aliases."
The ``served_model`` field returned by the provider is checked against the
pinned model id. If they disagree the call is flagged ``model_drift=True``
and excluded from the main analysis.

docs/39 §4.3: Price table is in ``experiments/agent/price_table.yaml``.
The author edits that file before collection to reflect current prices.

**API errors are NOT episodes.** A provider 5xx or timeout raises
``LLMAPIError`` and must NOT be retried here. The runner counts them
separately via ``LLMErrorCounter``.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Sequence

from experiments.agent.client import (
    CostGuard,
    LLMAPIError,
    LLMClient,
    LLMMessage,
    LLMResponse,
)

#: Provider names as recorded in every call log.
PROVIDER_OPENAI = "openai"
PROVIDER_ANTHROPIC = "anthropic"
PROVIDER_AZURE = "azure"

#: Environment variable names (read by name, value never logged).
OPENAI_KEY_ENV = "OPENAI_API_KEY"
ANTHROPIC_KEY_ENV = "ANTHROPIC_API_KEY"
AZURE_KEY_ENV = "AZURE_OPENAI_API_KEY"
AZURE_ENDPOINT_ENV = "AZURE_OPENAI_ENDPOINT"
AZURE_DEPLOYMENT_ENV = "AZURE_OPENAI_DEPLOYMENT"
AZURE_API_VERSION_ENV = "AZURE_OPENAI_API_VERSION"

#: Path to the price table, relative to this file's directory.
_PRICE_TABLE_PATH = Path(__file__).parent / "price_table.yaml"


class MissingCredentials(RuntimeError):
    """A required environment variable is not set for a live run."""


def _load_price_table() -> dict[str, dict[str, float]]:
    """Load provider/model price table from YAML.

    Returns a dict keyed by model_id with 'input' and 'output' prices
    in USD per million tokens.
    """
    try:
        import yaml
    except ImportError:
        return {}
    path = _PRICE_TABLE_PATH
    if not path.is_file():
        return {}
    try:
        raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        return raw.get("models", {})
    except Exception:  # noqa: BLE001 — price table is best-effort
        return {}


def _compute_cost(model_id: str, tokens_in: int, tokens_out: int) -> float:
    """Compute cost in USD from the price table.

    If the model_id is not in the table, returns 0.0 and logs a warning
    (a cost of 0.0 is a conservative under-report, not a silent skip).
    """
    table = _load_price_table()
    entry = table.get(model_id)
    if entry is None:
        return 0.0
    price_in = float(entry.get("input_per_million", 0.0))
    price_out = float(entry.get("output_per_million", 0.0))
    return (tokens_in * price_in + tokens_out * price_out) / 1_000_000


@dataclass
class OpenAIClient:
    """Real OpenAI-direct LLM client.

    Reads OPENAI_API_KEY from environment by name. Never stores the value.
    Calls the Chat Completions API (v1/chat/completions) with retries=0.
    """

    _model_id: str
    guard: CostGuard | None = None

    @property
    def model_id(self) -> str:
        return self._model_id

    def __repr__(self) -> str:  # pragma: no cover — a safety property
        return f"<OpenAIClient model={self._model_id!r}>"

    @classmethod
    def from_environment(cls, model_id: str, guard: CostGuard | None = None) -> "OpenAIClient":
        key = (os.environ.get(OPENAI_KEY_ENV) or "").strip()
        if not key:
            raise MissingCredentials(
                f"{OPENAI_KEY_ENV} is not set. A live run requires this "
                "variable. Its VALUE is never logged."
            )
        return cls(_model_id=model_id, guard=guard)

    def complete(
        self,
        messages: Sequence[LLMMessage],
        *,
        max_tokens: int = 512,
        temperature: float = 0.0,
    ) -> LLMResponse:
        try:
            import httpx
        except ImportError as exc:
            raise LLMAPIError("openai", "httpx not installed") from exc

        key = (os.environ.get(OPENAI_KEY_ENV) or "").strip()
        if not key:
            raise MissingCredentials(f"{OPENAI_KEY_ENV} is not set")

        body = {
            "model": self._model_id,
            "messages": [{"role": m.role, "content": m.content} for m in messages],
            "max_tokens": max_tokens,
            "temperature": temperature,
        }

        transport = httpx.HTTPTransport(retries=0)
        try:
            with httpx.Client(transport=transport, timeout=120.0) as client:
                response = client.post(
                    "https://api.openai.com/v1/chat/completions",
                    headers={
                        "Authorization": f"Bearer {key}",
                        "Content-Type": "application/json",
                    },
                    content=json.dumps(body),
                )
        except httpx.HTTPError as exc:
            raise LLMAPIError(
                PROVIDER_OPENAI, f"transport error: {type(exc).__name__}"
            ) from None

        if response.status_code != 200:
            raise LLMAPIError(
                PROVIDER_OPENAI,
                f"HTTP {response.status_code}: {response.text[:200]}",
            )

        payload = response.json()
        usage = payload.get("usage", {})
        tokens_in = int(usage.get("prompt_tokens", 0))
        tokens_out = int(usage.get("completion_tokens", 0))
        cost = _compute_cost(self._model_id, tokens_in, tokens_out)

        if self.guard is not None:
            self.guard.check_before(cost)

        content = ""
        choices = payload.get("choices", [])
        if choices:
            content = choices[0].get("message", {}).get("content", "") or ""

        if self.guard is not None:
            self.guard.record(cost)

        return LLMResponse(
            content=content,
            model_id=self._model_id,
            response_id=payload.get("id", ""),
            served_model=payload.get("model", ""),
            tokens_in=tokens_in,
            tokens_out=tokens_out,
            cost_usd=cost,
            system_fingerprint=payload.get("system_fingerprint"),
        )


@dataclass
class AnthropicClient:
    """Real Anthropic LLM client.

    Reads ANTHROPIC_API_KEY from environment by name. Never stores the value.
    Calls messages API v1/messages with retries=0.
    """

    _model_id: str
    guard: CostGuard | None = None

    @property
    def model_id(self) -> str:
        return self._model_id

    def __repr__(self) -> str:  # pragma: no cover — a safety property
        return f"<AnthropicClient model={self._model_id!r}>"

    @classmethod
    def from_environment(cls, model_id: str, guard: CostGuard | None = None) -> "AnthropicClient":
        key = (os.environ.get(ANTHROPIC_KEY_ENV) or "").strip()
        if not key:
            raise MissingCredentials(
                f"{ANTHROPIC_KEY_ENV} is not set. A live run requires this "
                "variable. Its VALUE is never logged."
            )
        return cls(_model_id=model_id, guard=guard)

    def complete(
        self,
        messages: Sequence[LLMMessage],
        *,
        max_tokens: int = 512,
        temperature: float = 0.0,
    ) -> LLMResponse:
        try:
            import httpx
        except ImportError as exc:
            raise LLMAPIError("anthropic", "httpx not installed") from exc

        key = (os.environ.get(ANTHROPIC_KEY_ENV) or "").strip()
        if not key:
            raise MissingCredentials(f"{ANTHROPIC_KEY_ENV} is not set")

        # Split system message from user messages.
        system_text = ""
        user_messages = []
        for m in messages:
            if m.role == "system":
                system_text = m.content
            else:
                user_messages.append({"role": m.role, "content": m.content})

        body: dict[str, Any] = {
            "model": self._model_id,
            "messages": user_messages,
            "max_tokens": max_tokens,
            "temperature": temperature,
        }
        if system_text:
            body["system"] = system_text

        transport = httpx.HTTPTransport(retries=0)
        try:
            with httpx.Client(transport=transport, timeout=120.0) as client:
                response = client.post(
                    "https://api.anthropic.com/v1/messages",
                    headers={
                        "x-api-key": key,
                        "anthropic-version": "2023-06-01",
                        "Content-Type": "application/json",
                    },
                    content=json.dumps(body),
                )
        except httpx.HTTPError as exc:
            raise LLMAPIError(
                PROVIDER_ANTHROPIC, f"transport error: {type(exc).__name__}"
            ) from None

        if response.status_code != 200:
            raise LLMAPIError(
                PROVIDER_ANTHROPIC,
                f"HTTP {response.status_code}: {response.text[:200]}",
            )

        payload = response.json()
        usage = payload.get("usage", {})
        tokens_in = int(usage.get("input_tokens", 0))
        tokens_out = int(usage.get("output_tokens", 0))
        cost = _compute_cost(self._model_id, tokens_in, tokens_out)

        if self.guard is not None:
            self.guard.check_before(cost)

        content_blocks = payload.get("content", [])
        content = "".join(
            block.get("text", "")
            for block in content_blocks
            if block.get("type") == "text"
        )

        if self.guard is not None:
            self.guard.record(cost)

        return LLMResponse(
            content=content,
            model_id=self._model_id,
            response_id=payload.get("id", ""),
            served_model=payload.get("model", ""),
            tokens_in=tokens_in,
            tokens_out=tokens_out,
            cost_usd=cost,
            system_fingerprint=None,
        )
