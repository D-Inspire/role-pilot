"""API & Services page: inventory, live checks, activity log - and that no credential ever leaks."""

from __future__ import annotations

from collections.abc import Iterator

import httpx
import pytest
from fastapi.testclient import TestClient

from app.core import ratelimit
from app.core.config import get_settings
from app.core.db import session_factory
from app.models.system import AIUsage
from app.system import services
from tests.conftest import register_and_login

GEMINI_KEY = "AIza-test-gemini-secret-0001"
GROQ_KEY = "gsk_test_groq_secret_0002"


@pytest.fixture
def ai_keys(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    monkeypatch.setenv("AI_PROVIDER", "gemini")
    monkeypatch.setenv("AI_FALLBACK_PROVIDERS", "groq,openrouter")
    monkeypatch.setenv("GEMINI_API_KEY", GEMINI_KEY)
    monkeypatch.setenv("GROQ_API_KEY", GROQ_KEY)
    monkeypatch.setenv("OPENROUTER_API_KEY", "")
    get_settings.cache_clear()
    ratelimit.reset()
    yield
    services.transport = None
    get_settings.cache_clear()


def _mock_network(request: httpx.Request) -> httpx.Response:
    auth = request.headers.get("Authorization", "")
    if request.url.host == "generativelanguage.googleapis.com":
        return httpx.Response(401, json={"error": f"bad key {auth}"})  # server echoes the key: must never surface
    if request.url.host == "api.groq.com":
        return httpx.Response(200, json={"data": [{"id": get_settings().groq_model}, {"id": "other"}]})
    return httpx.Response(404)


def test_requires_sign_in(client):
    assert client.get("/api/v1/system/services").status_code == 401
    assert client.post("/api/v1/system/services/check").status_code == 401


def test_snapshot_lists_chain_in_order_and_never_returns_keys(client, auth, ai_keys):
    r = client.get("/api/v1/system/services", headers=auth)
    assert r.status_code == 200
    assert GEMINI_KEY not in r.text and GROQ_KEY not in r.text
    ai = r.json()["ai"]
    rows = {p["key"]: p for p in ai["providers"]}
    assert [p["key"] for p in ai["providers"]] == ["gemini", "groq", "openrouter", "local"]
    assert rows["gemini"]["role"] == "main" and rows["groq"]["role"] == "backup 1"
    assert rows["gemini"]["configured"] and rows["gemini"]["status"] == "unknown"
    assert rows["openrouter"]["status"] == "not_configured"  # blank key is skipped, not an error
    assert rows["local"]["status"] == "healthy"
    assert ai["configured_main"] == "Google Gemini" and ai["last_answered_by"] is None
    research = {p["key"]: p for p in r.json()["research"]}
    assert research["fixture"]["sample_data"] and research["brave"]["status"] == "off"


def test_recent_ai_calls_drive_status_and_current_provider(client, auth, ai_keys):
    with session_factory()() as db:
        db.add_all([AIUsage(provider="gemini", model="m", purpose="draft", success=False, latency_ms=900),
                    AIUsage(provider="groq", model="m", purpose="draft", success=True, latency_ms=300)])
        db.commit()
    ai = client.get("/api/v1/system/services", headers=auth).json()["ai"]
    rows = {p["key"]: p for p in ai["providers"]}
    assert rows["gemini"]["status"] == "failing" and rows["groq"]["status"] == "healthy"
    assert ai["last_answered_by"] == "Groq" and ai["first_ready"] == "Groq"
    assert ai["calls_24h"] == 2 and ai["failures_24h"] == 1


def test_live_check_reports_each_service_and_is_logged(client, auth, ai_keys):
    services.transport = httpx.MockTransport(_mock_network)
    r = client.post("/api/v1/system/services/check", headers=auth)
    assert r.status_code == 200, r.text
    assert GEMINI_KEY not in r.text and GROQ_KEY not in r.text
    body = r.json()
    rows = {p["key"]: p for p in body["ai"]["providers"]}
    assert rows["gemini"]["status"] == "failing" and rows["gemini"]["detail"] == "Key rejected (401)"
    assert rows["groq"]["status"] == "healthy"
    assert body["last_checked_at"] is not None
    assert {p["key"]: p for p in body["research"]}["fixture"]["status"] == "healthy"

    events = client.get("/api/v1/system/activity?kind=events", headers=auth).json()["items"]
    check = next(e for e in events if e["service"] == "services")
    assert check["detail"] == "1 service(s) need attention"
    log = client.get("/api/v1/audit", headers=auth).text
    assert GEMINI_KEY not in log and GROQ_KEY not in log


def test_activity_merges_ai_calls_and_events(client, auth, ai_keys):
    with session_factory()() as db:
        db.add(AIUsage(provider="groq", model="llama", purpose="draft_generation", success=True, latency_ms=250,
                       input_tokens=10, output_tokens=5))
        db.commit()
    items = client.get("/api/v1/system/activity", headers=auth).json()["items"]
    ai = [i for i in items if i["kind"] == "ai"]
    assert ai and ai[0]["service"] == "Groq" and ai[0]["status"] == "completed"
    assert ai[0]["detail"] == "llama - 250 ms - 15 tokens"
    assert client.get("/api/v1/system/activity?kind=bogus", headers=auth).status_code == 422


def test_live_checks_are_rate_limited(client, auth, ai_keys):
    services.transport = httpx.MockTransport(_mock_network)
    for _ in range(3):
        assert client.post("/api/v1/system/services/check", headers=auth).status_code == 200
    assert client.post("/api/v1/system/services/check", headers=auth).status_code == 429


def test_live_check_flags_a_retired_model_even_when_the_key_works(client, auth, ai_keys):
    """Free model lineups change: a valid key with a retired model makes every real call 404."""
    services.transport = httpx.MockTransport(
        lambda r: httpx.Response(200, json={"data": [{"id": "models/some-new-model"}]}))
    rows = {p["key"]: p for p in client.post("/api/v1/system/services/check", headers=auth).json()["ai"]["providers"]}
    assert rows["groq"]["status"] == "failing"
    assert "no longer offered" in rows["groq"]["detail"] and "GROQ_MODEL" in rows["groq"]["detail"]


def test_v12_feature_flags(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    headers = register_and_login(client)
    assert client.get("/api/v1/system/features").status_code == 401
    assert client.get("/api/v1/system/features", headers=headers).json() == {"link_import_v2": True,
                                                                             "email_submission": False}
    monkeypatch.setattr(get_settings(), "email_submission_enabled", True)
    assert client.get("/api/v1/system/features", headers=headers).json()["email_submission"] is True
