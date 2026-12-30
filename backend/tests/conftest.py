"""Test harness: isolated in-memory DB per test, eager Celery, sandbox integrations."""

from __future__ import annotations

import io
import json
import os
import tempfile
import zipfile
from collections.abc import Iterator
from pathlib import Path
from typing import Any

_TMP = tempfile.mkdtemp(prefix="rolepilot-test-")
os.environ.update({
    "ENVIRONMENT": "test",
    "DATABASE_URL": "sqlite://",
    "CELERY_TASK_ALWAYS_EAGER": "true",
    "STORAGE_DIR": _TMP,
    "INTEGRATIONS_MODE": "sandbox",
    "RESEARCH_PROVIDERS": "fixture",
    "IMAGE_PROVIDERS": "fixture",
    "AI_PROVIDER": "local",
    "EMBEDDING_PROVIDER": "local",
    "JOB_MANUAL_RUN_COOLDOWN_SECONDS": "0",
    "JOB_SCHEDULER_JITTER_SECONDS": "0",
    "LOG_LEVEL": "WARNING",
    "REQUIRE_EMAIL_VERIFICATION": "false",
    "MAIL_CHECK_MX": "false",
    "SECRET_KEY": "test-secret-key-test-secret-key-test-secret-key",
})

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

import app.models  # noqa: E402,F401
from app.core import ratelimit  # noqa: E402
from app.core.db import Base, make_engine, session_factory, set_engine  # noqa: E402
from app.integrations.sandbox import SANDBOX  # noqa: E402

FIXTURES = Path(__file__).parent / "fixtures"
PASSWORD = "correct-horse-battery-staple"


@pytest.fixture(autouse=True)
def _isolated_db() -> Iterator[None]:
    engine = make_engine("sqlite://")
    Base.metadata.create_all(engine)
    set_engine(engine)
    ratelimit.reset()
    SANDBOX.reset()
    from app.applications.connectors import SandboxPartnerConnector

    SandboxPartnerConnector.submissions.clear()
    SandboxPartnerConnector.fail_next.clear()
    yield
    engine.dispose()


@pytest.fixture
def db() -> Iterator[Session]:
    s = session_factory()()
    try:
        yield s
    finally:
        s.close()


@pytest.fixture
def client() -> Iterator[TestClient]:
    from app.main import app

    with TestClient(app) as c:
        yield c


def register_and_login(client: TestClient, email: str = "owner@example.com", tz: str = "Africa/Lagos") -> dict[str, str]:
    r = client.post("/api/v1/auth/register", json={"email": email, "password": PASSWORD, "display_name": "Ada Tester",
                                                   "timezone": tz})
    assert r.status_code == 201, r.text
    r = client.post("/api/v1/auth/login", json={"email": email, "password": PASSWORD, "client": "mobile"})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture
def auth(client: TestClient) -> dict[str, str]:
    return register_and_login(client)


@pytest.fixture
def serve(monkeypatch: pytest.MonkeyPatch):  # type: ignore[no-untyped-def]
    """Serve fixed responses by URL to the link importer, with no network; returns the list of requested URLs."""
    import httpx

    from app.api import jobs as jobs_api

    def install(routes: dict[str, httpx.Response]) -> list[str]:
        seen: list[str] = []

        def handler(request: httpx.Request) -> httpx.Response:
            seen.append(str(request.url))
            return routes.get(str(request.url), httpx.Response(404))

        monkeypatch.setattr(jobs_api, "link_fetch_options",
                            {"transport": httpx.MockTransport(handler), "resolve": False})
        return seen

    return install


def export_zip(name: str, extra: dict[str, bytes] | None = None) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("conversations.json", (FIXTURES / name).read_bytes())
        zf.writestr("user.json", json.dumps({"id": "fixture"}))
        for k, v in (extra or {}).items():
            zf.writestr(k, v)
    return buf.getvalue()


def upload(client: TestClient, auth: dict[str, str], name: str = "chatgpt_conversations.json",
           as_zip: bool = True, provider: str | None = None) -> dict[str, Any]:
    data = export_zip(name) if as_zip else (FIXTURES / name).read_bytes()
    filename = "export.zip" if as_zip else "conversations.json"
    form = {"provider": provider} if provider else {}
    r = client.post("/api/v1/imports", headers=auth, files={"file": (filename, data)}, data=form)
    assert r.status_code == 202, r.text
    r2 = client.get(f"/api/v1/imports/{r.json()['id']}", headers=auth)
    return r2.json()


def onboard(client: TestClient, auth: dict[str, str]) -> dict[str, Any]:
    """Import both fixtures, analyze, approve all proposed pillars."""
    upload(client, auth, "chatgpt_conversations.json")
    upload(client, auth, "claude_conversations.json")
    profile = client.post("/api/v1/profile/analyze", headers=auth).json()
    for p in profile["pillars"]:
        client.patch(f"/api/v1/profile/pillars/{p['id']}", headers=auth, json={"action": "approve"})
    return client.get("/api/v1/profile", headers=auth).json()
