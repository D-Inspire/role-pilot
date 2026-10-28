"""OpenAI-compatible providers (incl. free tiers) and the provider fallback chain."""

from __future__ import annotations

from collections.abc import Iterator

import httpx
import pytest
from pydantic import ValidationError
from sqlalchemy import select

from app.ai import base
from app.ai.openai_provider import CompatibleEndpoint, OpenAIProvider, endpoint_for
from app.core.config import Settings, get_settings
from app.models.system import AIUsage


@pytest.fixture
def settings_env(monkeypatch: pytest.MonkeyPatch) -> Iterator[pytest.MonkeyPatch]:
    get_settings.cache_clear()
    yield monkeypatch
    get_settings.cache_clear()


def _ok(text: str = "draft") -> httpx.Response:
    return httpx.Response(200, json={"model": "m", "choices": [{"message": {"content": text}}],
                                     "usage": {"prompt_tokens": 10, "completion_tokens": 5}})


def _provider(name: str, handler: httpx.MockTransport, api_key: str | None = "k") -> OpenAIProvider:
    return OpenAIProvider(CompatibleEndpoint(name, "https://example.test/v1", "m", api_key), transport=handler)


def test_chain_order_skips_unconfigured_and_duplicates(settings_env):
    settings_env.setenv("AI_PROVIDER", "gemini")
    settings_env.setenv("AI_FALLBACK_PROVIDERS", "groq,openrouter,gemini,ollama,local")
    settings_env.setenv("GEMINI_API_KEY", "g-key")
    settings_env.setenv("GROQ_API_KEY", "q-key")
    settings_env.setenv("OPENROUTER_API_KEY", "")  # blank = not configured, so skipped
    assert [p.name for p in base.get_llm_chain()] == ["gemini", "groq", "ollama"]
    assert base.get_llm().name == "gemini"


def test_endpoints_for_free_providers(settings_env):
    settings_env.setenv("GEMINI_API_KEY", "g-key")
    settings_env.setenv("GROQ_API_KEY", "q-key")
    settings_env.setenv("OPENROUTER_API_KEY", "o-key")
    gemini, groq, openrouter, ollama = (endpoint_for(n) for n in ("gemini", "groq", "openrouter", "ollama"))
    assert gemini and gemini.base_url.startswith("https://generativelanguage.googleapis.com/")
    assert groq and groq.base_url == "https://api.groq.com/openai/v1" and groq.api_key == "q-key"
    assert openrouter and openrouter.base_url == "https://openrouter.ai/api/v1"
    assert ollama and ollama.api_key is None  # local server, no key
    assert endpoint_for("openai") is None  # no key configured


def test_local_ollama_sends_no_authorization_header():
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return _ok()

    result = _provider("ollama", httpx.MockTransport(handler), api_key=None).complete("s", "u")
    assert result and result.text == "draft" and result.provider == "ollama"
    assert "authorization" not in seen[0].headers
    assert seen[0].url.path == "/v1/chat/completions"


def test_quota_exhausted_falls_through_to_next_provider(db, monkeypatch):
    calls: list[str] = []

    def limited(request: httpx.Request) -> httpx.Response:
        calls.append("gemini")
        return httpx.Response(429, json={"error": "quota"})

    def healthy(request: httpx.Request) -> httpx.Response:
        calls.append("groq")
        return _ok("from groq")

    chain = [_provider("gemini", httpx.MockTransport(limited)), _provider("groq", httpx.MockTransport(healthy))]
    monkeypatch.setattr(base, "get_llm_chain", lambda: chain)
    result = base.tracked_complete(db, None, "draft_generation", "sys", "user")
    assert result and result.text == "from groq" and result.provider == "groq"
    assert calls == ["gemini", "groq"]  # a 429 is not retried against the exhausted provider
    rows = db.scalars(select(AIUsage)).all()
    assert sorted((r.provider, r.success) for r in rows) == [("gemini", False), ("groq", True)]


def test_every_provider_failing_returns_none_for_template_fallback(db, monkeypatch):
    def down(request: httpx.Request) -> httpx.Response:
        return httpx.Response(503)

    chain = [_provider("groq", httpx.MockTransport(down)), _provider("openrouter", httpx.MockTransport(down))]
    monkeypatch.setattr(base, "get_llm_chain", lambda: chain)
    assert base.tracked_complete(db, None, "draft_generation", "sys", "user") is None
    assert len(db.scalars(select(AIUsage)).all()) == 2


def test_unknown_fallback_provider_is_rejected():
    with pytest.raises(ValidationError):
        Settings(ai_fallback_providers="groq,not-a-provider")
