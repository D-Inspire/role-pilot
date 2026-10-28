"""Claude provider (optional) using the official Anthropic Python SDK.

Data sent: only the minimised, redacted prompt built by the caller (see PROVIDERS.md).
"""

from __future__ import annotations

from typing import cast

import anthropic
from anthropic.types.beta import BetaMessageParam, BetaOutputConfigParam

from app.ai.base import LLMResult
from app.core.config import get_settings


class AnthropicProvider:
    name = "anthropic"

    def __init__(self) -> None:
        s = get_settings()
        self.model = s.anthropic_model
        self._effort = s.anthropic_effort
        api_key = s.anthropic_api_key.get_secret_value() if s.anthropic_api_key else None
        # With no explicit key the SDK resolves credentials from the environment.
        self._client = anthropic.Anthropic(
            api_key=api_key, timeout=s.ai_timeout_seconds, max_retries=s.ai_max_retries
        )

    def complete(self, system: str, user: str, *, max_tokens: int = 2000) -> LLMResult | None:
        messages: list[BetaMessageParam] = [{"role": "user", "content": user}]
        output_config = cast(BetaOutputConfigParam, {"effort": self._effort})
        response = self._client.beta.messages.create(
            model=self.model,
            max_tokens=max(max_tokens, 4000),
            system=system,
            messages=messages,
            output_config=output_config,
            # Server-side fallback: if a safety classifier declines, the API re-runs the
            # request on an appropriate fallback model inside the same call.
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
        )
        if response.stop_reason == "refusal":
            return None  # caller falls back to the deterministic template path
        text = "".join(block.text for block in response.content if block.type == "text")
        return LLMResult(
            text=text,
            model=response.model,
            provider=self.name,
            input_tokens=response.usage.input_tokens,
            output_tokens=response.usage.output_tokens,
        )
