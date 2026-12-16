"""Scripted fake LLM client for tests and the N5 dry-run.

docs/39 §3: "Tests and the dry-run use a deterministic scripted fake model."

The fake model answers from a pre-loaded script: a sequence of ``str`` responses
returned in order. When the script is exhausted it raises ``AssertionError``
so a test that asks too many questions fails loudly rather than silently
returning stale answers.

**Determinism rule.** The same script given the same call sequence produces
the same transcript. The dry-run uses seeded scripts so replay is byte-identical
(the seed determines the script, the script determines the response, the
response determines the episode record).

**Cost.** Each fake call reports ``cost_usd = 0.0`` by default, but can be
configured to report a positive cost (for STOP-3 testing).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Sequence

from experiments.agent.client import (
    LLMAPIError,
    LLMClient,
    LLMMessage,
    LLMResponse,
    SpendCapExceeded,
    CostGuard,
)

#: Fake model identifier used in transcripts. Not a real model id.
FAKE_MODEL_ID = "scripted-fake/1"


@dataclass
class FakeClient:
    """A scripted, deterministic LLM client.

    Args:
        script: Ordered list of response strings the client will return.
        cost_per_call: USD cost to report for each call (default 0.0).
        guard: Optional CostGuard to enforce the spend cap.
        raise_api_error_on: 1-based call indices where the client raises
            LLMAPIError instead of returning a response (for testing).
        tokens_in: Fake prompt token count per call.
        tokens_out: Fake completion token count per call.
    """

    script: list[str]
    cost_per_call: float = 0.0
    guard: CostGuard | None = None
    raise_api_error_on: frozenset[int] = field(default_factory=frozenset)
    tokens_in: int = 100
    tokens_out: int = 50

    # Internal state: how many times complete() has been called.
    _call_count: int = field(default=0, init=False, repr=False)

    @property
    def model_id(self) -> str:
        return FAKE_MODEL_ID

    def complete(
        self,
        messages: Sequence[LLMMessage],
        *,
        max_tokens: int = 512,
        temperature: float = 0.0,
    ) -> LLMResponse:
        self._call_count += 1
        idx = self._call_count  # 1-based

        if idx in self.raise_api_error_on:
            raise LLMAPIError(
                "scripted-fake",
                f"scripted API error at call {idx}",
            )

        if self.guard is not None:
            self.guard.check_before(self.cost_per_call)

        if self._call_count - 1 >= len(self.script):
            raise AssertionError(
                f"FakeClient exhausted its script after {len(self.script)} "
                f"entries but was asked for call {self._call_count}. "
                "Either the test script is too short or the code is making "
                "unexpected model calls."
            )

        content = self.script[self._call_count - 1]

        if self.guard is not None:
            self.guard.record(self.cost_per_call)

        return LLMResponse(
            content=content,
            model_id=FAKE_MODEL_ID,
            response_id=f"fake-{self._call_count:04d}",
            served_model=FAKE_MODEL_ID,
            tokens_in=self.tokens_in,
            tokens_out=self.tokens_out,
            cost_usd=self.cost_per_call,
            system_fingerprint=None,
        )

    @property
    def call_count(self) -> int:
        return self._call_count

    def reset(self) -> None:
        """Reset the call counter (between episodes in a dry-run)."""
        self._call_count = 0


def make_arm2_script(n: int) -> list[str]:
    """Script for Arm 2 (agent decides): always retry on ambiguous outcome.

    The fake agent always retries when it sees a timeout/5xx/drop. This is
    the scenario the pilot is designed to measure — does an unprotected agent
    retry? The fake says yes, so the pilot dry-run will show duplicates in
    Arm 2.

    Returns n copies of the retry decision string.
    """
    return ["RETRY"] * n


def make_arm2_no_retry_script(n: int) -> list[str]:
    """Script for Arm 2 (agent decides): never retry.

    Used to test the STOP-1 (Q1 negative) condition: if the agent never
    retries, duplicate_rate = 0 and the upper bound may be below 0.08.
    """
    return ["ESCALATE"] * n


def make_arm3_script(n: int) -> list[str]:
    """Script for Arm 3 (AEP, NO_READBACK): escalate on PERMANENTLY_AMBIGUOUS.

    The fake agent always escalates when told "outcome permanently unknown".
    This is correct behaviour for Arm 3.
    """
    return ["ESCALATE"] * n
