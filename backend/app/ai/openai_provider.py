"""OpenAI-compatible chat providers via the REST API with bounded timeouts.

OpenAI itself plus services that expose the same ``/chat/completions`` contract: Google
Gemini, Groq, OpenRouter and a local Ollama server. Several of these have free tiers.
"""

from __future__ import annotations

from dataclasses import dataclass

import httpx
from pydantic import SecretStr

from app.ai.base import LLMResult
from app.core.config import get_settings


class TruncatedOutput(RuntimeError):
    """The model hit the token limit before finishing its answer."""


def uses_reasoning(provider: str, model: str) -> bool:
    """Models that spend hidden reasoning tokens and accept ``reasoning_effort`` on this endpoint."""
    return provider == "gemini" or (provider == "groq" and model.startswith("openai/gpt-oss"))


@dataclass(frozen=True)
class CompatibleEndpoint:
    name: str
    base_url: str
    model: str
    api_key: str | None  # None = no auth header (local Ollama)


def endpoint_for(name: str) -> CompatibleEndpoint | None:
    """Resolve a provider name to its endpoint, or ``None`` when it isn't configured."""
    s = get_settings()

    def key(secret: SecretStr) -> str:
        return secret.get_secret_value()

    if name == "openai" and s.openai_api_key:
        return CompatibleEndpoint("openai", s.openai_base_url, s.openai_model, key(s.openai_api_key))
    if name == "gemini" and s.gemini_api_key:
        return CompatibleEndpoint("gemini", "https://generativelanguage.googleapis.com/v1beta/openai",
                                  s.gemini_model, key(s.gemini_api_key))
    if name == "groq" and s.groq_api_key:
        return CompatibleEndpoint("groq", "https://api.groq.com/openai/v1", s.groq_model, key(s.groq_api_key))
    if name == "openrouter" and s.openrouter_api_key:
        return CompatibleEndpoint("openrouter", "https://openrouter.ai/api/v1", s.openrouter_model,
                                  key(s.openrouter_api_key))
    if name == "ollama":
        return CompatibleEndpoint("ollama", s.ollama_base_url, s.ollama_model, None)
    return None


class OpenAIProvider:
    def __init__(self, endpoint: CompatibleEndpoint | None = None,
                 transport: httpx.BaseTransport | None = None) -> None:
        s = get_settings()
        endpoint = endpoint or endpoint_for("openai")
        assert endpoint is not None
        self.name = endpoint.name
        self.model = endpoint.model
        headers = {"Authorization": f"Bearer {endpoint.api_key}"} if endpoint.api_key else {}
        self._client = httpx.Client(
            base_url=endpoint.base_url,
            headers=headers,
            timeout=s.ai_timeout_seconds,
            transport=transport,
        )
        self._retries = s.ai_max_retries

    def complete(self, system: str, user: str, *, max_tokens: int = 2000) -> LLMResult | None:
        payload: dict[str, object] = {
            "model": self.model,
            "max_tokens": max_tokens,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        }
        if uses_reasoning(self.name, self.model):
            # Hidden "thinking" counts against max_tokens; keep it short so the answer isn't cut off.
            payload["reasoning_effort"] = "low"
        last_exc: Exception | None = None
        for _ in range(self._retries + 1):
            try:
                resp = self._client.post("/chat/completions", json=payload)
                if resp.status_code == 429:
                    # Quota or rate limit: hand over to the next provider in the chain right away.
                    raise httpx.HTTPStatusError("rate limited", request=resp.request, response=resp)
                if resp.status_code in (500, 502, 503, 504):
                    last_exc = httpx.HTTPStatusError("retryable", request=resp.request, response=resp)
                    continue
                resp.raise_for_status()
                data = resp.json()
                usage = data.get("usage") or {}
                if data["choices"][0].get("finish_reason") == "length":
                    # Cut off before finishing: unusable, so let the next provider try (not retried here).
                    raise TruncatedOutput(f"{self.name} stopped at the {max_tokens}-token limit")
                return LLMResult(
                    text=data["choices"][0]["message"]["content"] or "",
                    model=data.get("model", self.model),
                    provider=self.name,
                    input_tokens=int(usage.get("prompt_tokens", 0)),
                    output_tokens=int(usage.get("completion_tokens", 0)),
                )
            except (httpx.TimeoutException, httpx.TransportError) as exc:
                last_exc = exc
        if last_exc:
            raise last_exc
        return None
