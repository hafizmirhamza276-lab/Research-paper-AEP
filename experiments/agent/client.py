"""Provider-agnostic LLM client interface for N5.

docs/39 §4.1: "Multi-provider LLM client (OpenAI direct, Anthropic)".
docs/39 §3.4: "Three models are pinned by exact model id. No aliases."

The interface is a Protocol so that FakeClient and RealClient can be used
interchangeably without inheritance. The only public seam is ``complete()``.

**Key never stored.** The real client reads its key from an environment variable
by name only and never places the value on any object attribute, in a log,
in a transcript, or in a raised exception.

**Cost cap.** A hard per-run cumulative spend limit (default 20 USD, the STOP-3
condition from docs/39 §5.3) is enforced by ``CostGuard``. When the cap is hit
the guard raises ``SpendCapExceeded``; the runner treats this as a STOP-3 and
aborts without collecting any more episodes.

**API errors vs tool retries.** A failed LLM call (network error, 5xx from
provider) is NOT an episode. It is counted separately in ``LLMErrorCounter``
and must not be retried in a way that makes it look like an agent decision.
"""

from __future__ import annotations

import hashlib
import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol, Sequence, runtime_checkable

#: Default hard spend cap in USD. STOP-3 from docs/39 §5.3.
DEFAULT_SPEND_CAP_USD: float = 20.0

#: Schema version for LLM call records.
LLM_CALL_SCHEMA = "aep.n5-llm-call/1"

#: Schema version for episode records.
EPISODE_SCHEMA = "aep.n5-episode/1"


@dataclass(frozen=True)
class LLMResponse:
    """Everything the wrapper reads back after one successful LLM call.

    ``response_id`` is the provider's own identifier (used for deduplication).
    ``served_model`` is what the response declared (checked against pinned id).
    ``cost_usd`` is computed from ``tokens_in * price_in + tokens_out * price_out``.
    """

    content: str
    model_id: str
    response_id: str
    served_model: str
    tokens_in: int
    tokens_out: int
    cost_usd: float
    # Optional: system_fingerprint from OpenAI; None for providers that lack it.
    system_fingerprint: str | None = None


@dataclass(frozen=True)
class LLMMessage:
    role: str  # "system" | "user" | "assistant"
    content: str


class SpendCapExceeded(RuntimeError):
    """Cumulative cost reached the hard cap. STOP-3 from docs/39 §5.3."""

    def __init__(self, cumulative_usd: float, cap_usd: float) -> None:
        super().__init__(
            f"Cumulative cost ${cumulative_usd:.4f} reached the hard cap "
            f"${cap_usd:.4f} (STOP-3, docs/39 §5.3). "
            f"Aborting before the next episode."
        )
        self.cumulative_usd = cumulative_usd
        self.cap_usd = cap_usd


class LLMAPIError(RuntimeError):
    """A provider-side error that is NOT an episode and NOT an agent retry.

    Counted separately by LLMErrorCounter and never retried as a tool call.
    """

    def __init__(self, provider: str, detail: str) -> None:
        super().__init__(f"{provider} API error: {detail}")
        self.provider = provider
        self.detail = detail


@runtime_checkable
class LLMClient(Protocol):
    """The one seam every arm uses to call the model.

    Args:
        messages: Conversation so far (system + user turns).
        max_tokens: Hard output token limit.
        temperature: Sampling temperature (0.0 for deterministic fake).

    Returns:
        LLMResponse on success.

    Raises:
        LLMAPIError: Provider returned an error. NOT an episode; counted
            separately by the runner.
        SpendCapExceeded: Cumulative cost hit the hard cap (STOP-3).
    """

    @property
    def model_id(self) -> str:
        """The pinned model id this client will request."""
        ...

    def complete(
        self,
        messages: Sequence[LLMMessage],
        *,
        max_tokens: int = 512,
        temperature: float = 0.0,
    ) -> LLMResponse: ...


class CostGuard:
    """Enforces the hard per-run cumulative spend cap.

    Persisted to a JSON file so the cap survives a worker restart.
    ``check_before(cost)`` raises ``SpendCapExceeded`` if adding ``cost``
    would exceed the cap; ``record(cost)`` registers a completed call's cost.
    Both must be called in that order per call.

    Thread-safety: not needed for the pilot (single-threaded runner).
    """

    def __init__(
        self,
        cap_usd: float = DEFAULT_SPEND_CAP_USD,
        journal: Path | None = None,
    ) -> None:
        self._cap = cap_usd
        self._journal = journal
        self._cumulative: float = self._load()

    # -- persistence -------------------------------------------------------
    def _load(self) -> float:
        if self._journal is None or not self._journal.is_file():
            return 0.0
        try:
            data = json.loads(self._journal.read_text(encoding="utf-8"))
            return float(data.get("cumulative_usd", 0.0))
        except (json.JSONDecodeError, KeyError, TypeError, ValueError):
            return 0.0

    def _save(self) -> None:
        if self._journal is None:
            return
        self._journal.write_text(
            json.dumps({"cumulative_usd": self._cumulative, "cap_usd": self._cap},
                       indent=2),
            encoding="utf-8",
        )

    # -- public API --------------------------------------------------------
    @property
    def cumulative_usd(self) -> float:
        return self._cumulative

    @property
    def cap_usd(self) -> float:
        return self._cap

    def check_before(self, cost: float) -> None:
        """Raise SpendCapExceeded if adding cost would breach the cap."""
        if self._cumulative + cost > self._cap:
            raise SpendCapExceeded(self._cumulative + cost, self._cap)

    def record(self, cost: float) -> None:
        """Register a completed call's cost (call AFTER check_before passes)."""
        self._cumulative += cost
        self._save()

    def reset(self) -> None:
        """Reset the counter to zero (testing only)."""
        self._cumulative = 0.0
        self._save()


class LLMErrorCounter:
    """Counts API errors that are NOT episodes.

    Tracks provider errors separately so the runner can report them without
    inflating episode counts or treat them as agent retry decisions.
    """

    def __init__(self) -> None:
        self._counts: dict[str, int] = {}

    def record(self, provider: str) -> None:
        self._counts[provider] = self._counts.get(provider, 0) + 1

    @property
    def counts(self) -> dict[str, int]:
        return dict(self._counts)

    @property
    def total(self) -> int:
        return sum(self._counts.values())


def compute_transcript_digest(events: Sequence[Any]) -> str:
    """SHA-256 of the JSON-serialised event sequence.

    Identical episodes with the same seed must produce the same digest.
    The input is serialised with sort_keys=True so dict ordering is not
    a source of non-determinism.
    """
    text = json.dumps(list(events), sort_keys=True, default=str)
    return "sha256:" + hashlib.sha256(text.encode("utf-8")).hexdigest()
