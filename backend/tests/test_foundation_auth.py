"""Step 0/1: health, structured logging + redaction, config, authentication, settings."""

from __future__ import annotations

import json
import logging

from app.core.config import Settings
from app.core.logging import JsonFormatter, RedactionFilter, redact, redact_text
from tests.conftest import PASSWORD, register_and_login


def test_health_and_correlation_id(client):
    r = client.get("/health", headers={"X-Correlation-ID": "abc123"})
    assert r.status_code == 200 and r.json()["status"] == "ok"
    assert r.headers["X-Correlation-ID"] == "abc123"
    assert r.headers["X-Content-Type-Options"] == "nosniff"
    assert client.get("/health/ready").json()["checks"]["database"] == "ok"


def test_secret_redaction_by_key_and_pattern():
    data = {"password": "hunter2", "nested": {"api_key": "x", "note": "Bearer abc.def.ghi"},
            "msg": "token=sk-abcdefghijklmnopqrstuv", "ok": "hello"}
    out = redact(data)
    assert out["password"] == "[REDACTED]" and out["nested"]["api_key"] == "[REDACTED]"
    assert "abc.def" not in out["nested"]["note"] and "sk-abc" not in out["msg"]
    assert out["ok"] == "hello"
    assert "eyJ" not in redact_text("jwt eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjM0NTY3ODkwIn0.abcdefghijklmnop")


def test_json_log_never_contains_secrets(capsys):
    logger = logging.getLogger("redaction-test")
    handler = logging.StreamHandler()
    handler.setFormatter(JsonFormatter())
    handler.addFilter(RedactionFilter())
    logger.addHandler(handler)
    logger.warning("login with password=hunter2", extra={"extra_fields": {"refresh_token": "abc", "user": "u1"}})
    logger.removeHandler(handler)
    line = capsys.readouterr().err.strip().splitlines()[-1]
    payload = json.loads(line)
    assert "hunter2" not in line and payload["refresh_token"] == "[REDACTED]" and payload["user"] == "u1"


def test_production_config_validation():
    s = Settings(environment="production", database_url="sqlite:///x.db", secret_key="dev-only-change-me-dev-only-change-me-0000")
    problems = s.validate_for_production()
    assert any("SECRET_KEY" in p for p in problems) and any("PostgreSQL" in p for p in problems)
    assert "dev-only" not in repr(s)  # SecretStr never renders


def test_register_login_me_and_secret_not_exposed(client):
    headers = register_and_login(client)
    me = client.get("/api/v1/auth/me", headers=headers).json()
    assert me["email"] == "owner@example.com" and me["is_admin"] is True
    assert "password_hash" not in me
    assert client.get("/api/v1/auth/me").status_code == 401
    assert client.get("/api/v1/auth/me", headers={"Authorization": "Bearer junk"}).status_code == 401


def test_login_failure_and_rate_limit(client):
    register_and_login(client)
    for _ in range(4):
        assert client.post("/api/v1/auth/login", json={"email": "owner@example.com", "password": "wrong"}).status_code == 401
    assert client.post("/api/v1/auth/login", json={"email": "owner@example.com", "password": PASSWORD}).status_code == 429


def test_refresh_rotation_and_reuse_detection(client):
    client.post("/api/v1/auth/register", json={"email": "r@example.com", "password": PASSWORD, "display_name": "R"})
    tok = client.post("/api/v1/auth/login", json={"email": "r@example.com", "password": PASSWORD,
                                                  "client": "mobile"}).json()
    new = client.post("/api/v1/auth/refresh", json={"refresh_token": tok["refresh_token"]})
    assert new.status_code == 200
    # Reusing the rotated token revokes every session.
    assert client.post("/api/v1/auth/refresh", json={"refresh_token": tok["refresh_token"]}).status_code == 401
    assert client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {new.json()['access_token']}"}).status_code == 401


def test_logout_revokes_session(client, auth):
    assert client.post("/api/v1/auth/logout", headers=auth).status_code == 200
    assert client.get("/api/v1/auth/me", headers=auth).status_code == 401


def test_settings_update_and_validation(client, auth):
    r = client.patch("/api/v1/settings", headers=auth, json={
        "professional_description": "Backend engineer", "preferred_tone": "practical", "timezone": "Europe/London",
        "posting_frequency_per_week": 4, "publishing_windows": [{"start": "09:00", "end": "17:00"}],
        "excluded_days": ["Sunday"], "integration_settings": {"x": {"paused": True}}})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["excluded_days"] == ["sunday"] and body["integration_settings"]["x"]["paused"] is True
    assert client.patch("/api/v1/settings", headers=auth, json={"timezone": "Mars/Base"}).status_code == 422
    bad = client.patch("/api/v1/settings", headers=auth, json={"topic_score_weights": {"relevance": 0.9}})
    assert bad.status_code == 422


def test_second_registration_allowed_but_not_admin(client, auth):
    other = register_and_login(client, "second@example.com")
    assert client.get("/api/v1/auth/me", headers=other).json()["is_admin"] is False


def test_auto_publish_disabled_by_default(client, auth):
    policy = client.get("/api/v1/publishing/policy", headers=auth).json()
    assert policy["auto_publish_enabled"] is False and policy["mode"] == "manual"


def test_web_login_keeps_refresh_token_in_httponly_cookie_only(client):
    client.post("/api/v1/auth/register", json={"email": "w@example.com", "password": PASSWORD, "display_name": "W"})
    r = client.post("/api/v1/auth/login", json={"email": "w@example.com", "password": PASSWORD, "client": "web"})
    assert r.json()["refresh_token"] == ""
    cookie = r.headers["set-cookie"]
    assert "rp_refresh=" in cookie and "HttpOnly" in cookie and "SameSite=strict" in cookie.replace("Strict", "strict")
    refreshed = client.post("/api/v1/auth/refresh")
    assert refreshed.status_code == 200 and refreshed.json()["access_token"]


def test_blank_env_values_from_env_example_mean_unset(monkeypatch):
    for key in ("SECRET_KEY", "TOKEN_ENCRYPTION_KEY", "STORAGE_ENCRYPTION_KEY", "OPENAI_API_KEY", "LINKEDIN_CLIENT_ID"):
        monkeypatch.setenv(key, "")
    s = Settings()
    assert s.secret_key.get_secret_value().startswith("dev-only")  # JWT signing keeps working in development
    assert s.token_encryption_key is None and s.openai_api_key is None and s.linkedin_client_id is None
    prod = Settings(environment="production", database_url="postgresql://x/y")
    assert any("SECRET_KEY" in p for p in prod.validate_for_production())  # production still refuses


NEW_PASSWORD = "a-brand-new-passphrase-42"


def _login(client, password, email="owner@example.com"):
    return client.post("/api/v1/auth/login", json={"email": email, "password": password, "client": "mobile"})


def test_forgot_password_never_reveals_whether_account_exists(client):
    register_and_login(client)
    known = client.post("/api/v1/auth/password/forgot", json={"email": "owner@example.com"})
    unknown = client.post("/api/v1/auth/password/forgot", json={"email": "nobody@example.com"})
    assert known.status_code == unknown.status_code == 200
    assert known.json()["message"] == unknown.json()["message"]
    assert unknown.json()["dev_reset_token"] is None
    # No SMTP in tests → the development-only token lets the flow be exercised end to end.
    assert known.json()["dev_reset_token"]


def test_dev_reset_token_never_returned_outside_development(client, monkeypatch):
    from app.core.config import get_settings

    register_and_login(client)
    monkeypatch.setattr(get_settings(), "environment", "staging")
    assert client.post("/api/v1/auth/password/forgot", json={"email": "owner@example.com"}).json()["dev_reset_token"] is None


def test_reset_password_is_single_use_and_signs_out_everywhere(client):
    headers = register_and_login(client)
    token = client.post("/api/v1/auth/password/forgot", json={"email": "owner@example.com"}).json()["dev_reset_token"]
    weak = client.post("/api/v1/auth/password/reset", json={"token": token, "new_password": "short"})
    assert weak.status_code == 422
    r = client.post("/api/v1/auth/password/reset", json={"token": token, "new_password": NEW_PASSWORD})
    assert r.status_code == 200, r.text
    assert client.get("/api/v1/auth/me", headers=headers).status_code == 401  # old sessions revoked
    assert _login(client, PASSWORD).status_code == 401
    assert _login(client, NEW_PASSWORD).status_code == 200
    again = client.post("/api/v1/auth/password/reset", json={"token": token, "new_password": "yet-another-passphrase-9"})
    assert again.status_code == 422 and again.json()["error"]["code"] == "invalid_reset_token"


def test_reset_password_rejects_forged_or_wrong_purpose_tokens(client):
    headers = register_and_login(client)
    for bad in ("junk", headers["Authorization"][7:]):  # an access token is not a reset token
        r = client.post("/api/v1/auth/password/reset", json={"token": bad, "new_password": NEW_PASSWORD})
        assert r.status_code == 422 and r.json()["error"]["code"] == "invalid_reset_token"


def test_change_password_checks_current_and_keeps_only_this_session(client):
    this = register_and_login(client)
    other = {"Authorization": f"Bearer {_login(client, PASSWORD).json()['access_token']}"}
    wrong = client.post("/api/v1/auth/password/change", headers=this,
                        json={"current_password": "not-my-password", "new_password": NEW_PASSWORD})
    assert wrong.status_code == 422 and wrong.json()["error"]["code"] == "wrong_password"
    same = client.post("/api/v1/auth/password/change", headers=this,
                       json={"current_password": PASSWORD, "new_password": PASSWORD})
    assert same.status_code == 422 and same.json()["error"]["code"] == "password_unchanged"
    ok = client.post("/api/v1/auth/password/change", headers=this,
                     json={"current_password": PASSWORD, "new_password": NEW_PASSWORD})
    assert ok.status_code == 200, ok.text
    assert client.get("/api/v1/auth/me", headers=this).status_code == 200
    assert client.get("/api/v1/auth/me", headers=other).status_code == 401
    assert _login(client, NEW_PASSWORD).status_code == 200
    assert client.post("/api/v1/auth/password/change", json={"current_password": PASSWORD,
                                                             "new_password": NEW_PASSWORD}).status_code == 401
