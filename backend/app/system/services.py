"""External service inventory, live health checks and activity log (the "API & Services" page).

Nothing here ever returns a credential: only whether one is configured. Live checks use free,
read-only calls (model listings, key info, a one-result search, an SMTP handshake) so they never
spend AI quota. The latest check is stored as a ``services.checked`` audit event, which is how the
results survive restarts and are shared between the API and worker processes.
"""

from __future__ import annotations

import smtplib
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
from sqlalchemy import or_, select, text
from sqlalchemy.orm import Session

from app.core import audit
from app.core.config import get_settings
from app.models.jobs import JobSource
from app.models.publishing import ConnectedAccount
from app.models.system import AIUsage, AuditEvent
from app.models.user import User

CHECK_TIMEOUT_SECONDS = 8.0
CHECK_EVENT = "services.checked"

# Tests swap this for an httpx.MockTransport; production uses the real network.
transport: httpx.BaseTransport | None = None

AI_LABELS = {
    "local": "Built-in templates", "gemini": "Google Gemini", "groq": "Groq", "openrouter": "OpenRouter",
    "ollama": "Ollama (your computer)", "openai": "OpenAI", "anthropic": "Anthropic Claude",
}
RESEARCH_LABELS = {"fixture": "Sample sources (offline)", "hackernews": "Hacker News", "arxiv": "arXiv",
                   "brave": "Brave Search"}
SOCIAL_LABELS = {"linkedin": "LinkedIn", "facebook": "Facebook Pages", "x": "X"}

Probe = Callable[[], str]


def _iso(dt: datetime | None) -> str | None:
    if dt is None:
        return None
    return (dt if dt.tzinfo else dt.replace(tzinfo=UTC)).isoformat()


def _client(**kwargs: Any) -> httpx.Client:
    return httpx.Client(timeout=CHECK_TIMEOUT_SECONDS, transport=transport, **kwargs)


def ai_chain() -> list[str]:
    s = get_settings()
    return [n for n in dict.fromkeys([s.ai_provider, *s.ai_fallback_providers]) if n != "local"]


def _ai_configured(name: str) -> bool:
    if name in ("local", "ollama"):
        return True
    if name == "anthropic":
        return bool(get_settings().anthropic_api_key)
    from app.ai.openai_provider import endpoint_for

    return endpoint_for(name) is not None


# --------------------------------------------------------------------------- live probes

def _ai_probe(name: str) -> Probe:
    def run() -> str:
        if name == "anthropic":
            key = get_settings().anthropic_api_key
            assert key is not None
            with _client() as c:
                c.get("https://api.anthropic.com/v1/models", headers={
                    "x-api-key": key.get_secret_value(), "anthropic-version": "2023-06-01"}).raise_for_status()
            return "Key accepted"
        from app.ai.openai_provider import endpoint_for

        ep = endpoint_for(name)
        assert ep is not None
        headers = {"Authorization": f"Bearer {ep.api_key}"} if ep.api_key else {}
        models_url = f"{ep.base_url.rstrip('/')}/models"
        with _client() as c:
            if name == "openrouter":  # its model list is public, so check the key itself as well
                c.get("https://openrouter.ai/api/v1/key", headers=headers).raise_for_status()
            r = c.get(models_url, headers=headers)
            r.raise_for_status()
        # A valid key is not enough: free model lineups change, and a retired model makes every call 404.
        offered = {str(m.get("id", "")).removeprefix("models/") for m in (r.json().get("data") or [])
                   if isinstance(m, dict)}
        if offered and ep.model not in offered:
            raise RuntimeError(f"Key works, but model '{ep.model}' is no longer offered. "
                               f"Update {name.upper()}_MODEL in your settings.")
        return f"Key accepted · model {ep.model} available" if ep.api_key else f"Reachable · model {ep.model}"
    return run


def _research_probe(name: str) -> Probe:
    def run() -> str:
        from app.research import provider as rp

        if name == "fixture":
            return "Bundled sample data - not live research"
        provider: rp.ResearchProvider
        if name == "hackernews":
            provider = rp.HackerNewsProvider(transport=transport)
        elif name == "arxiv":
            provider = rp.ArxivProvider(transport=transport)
        else:
            provider = rp.BraveSearchProvider(transport=transport)
        results = provider.search("software", limit=1)
        return f"Search works ({len(results)} result)" if results else "Reachable, no results for the test search"
    return run


def _smtp_probe() -> str:
    s = get_settings()
    assert s.smtp_host
    with smtplib.SMTP(s.smtp_host, s.smtp_port, timeout=CHECK_TIMEOUT_SECONDS) as smtp:
        smtp.starttls()
        if s.smtp_username and s.smtp_password:
            smtp.login(s.smtp_username, s.smtp_password.get_secret_value())
    return "Signed in to the mail server (no email sent)"


def _fcm_probe() -> str:
    from app.notifications.service import _fcm_access_token

    _fcm_access_token()
    return "Service account accepted by Google"


def _redis_probe() -> str:
    import redis

    redis.Redis.from_url(get_settings().redis_url, socket_timeout=2).ping()
    return "Responding"


def _worker_probe() -> str:
    from app.workers.celery_app import celery_app

    replies = celery_app.control.ping(timeout=2.0)
    if not replies:
        raise RuntimeError("No background worker answered")
    return f"{len(replies)} worker(s) responding"


_HTTP_MESSAGES = {401: "Key rejected (401)", 402: "Out of credit (402)", 403: "Access denied (403)",
                  404: "Not found (404) - check the model or address", 429: "Rate limit or free quota reached (429)"}


def _run(probe: Probe) -> dict[str, Any]:
    start = time.monotonic()
    try:
        detail, status = probe(), "healthy"
    except httpx.HTTPStatusError as exc:
        code = exc.response.status_code
        detail, status = _HTTP_MESSAGES.get(code, f"Service error (HTTP {code})"), "failing"
    except httpx.TimeoutException:
        detail, status = "Timed out", "failing"
    except (httpx.TransportError, OSError):
        detail, status = "Not reachable", "failing"
    except Exception as exc:  # never leak exception text: it can contain URLs or server replies
        detail, status = str(exc) if isinstance(exc, RuntimeError) else f"Check failed ({type(exc).__name__})", "failing"
    return {"status": status, "detail": detail[:200], "latency_ms": int((time.monotonic() - start) * 1000),
            "checked_at": datetime.now(UTC).isoformat()}


def run_checks(db: Session, user: User) -> dict[str, dict[str, Any]]:
    """Probe every configured service in parallel and store the results as an audit event."""
    s = get_settings()
    probes: dict[str, Probe] = {}
    for name in ai_chain():
        if _ai_configured(name):
            probes[f"ai:{name}"] = _ai_probe(name)
    for name in s.research_providers:
        if name in RESEARCH_LABELS and (name != "brave" or s.brave_api_key):
            probes[f"research:{name}"] = _research_probe(name)
    if s.smtp_host:
        probes["notify:email"] = _smtp_probe
    if s.fcm_project_id and s.fcm_service_account_json:
        probes["notify:push"] = _fcm_probe
    if not s.celery_task_always_eager:
        probes["infra:queue"] = _redis_probe
        probes["infra:worker"] = _worker_probe

    with ThreadPoolExecutor(max_workers=8) as pool:
        futures = {key: pool.submit(_run, probe) for key, probe in probes.items()}
        results = {key: f.result() for key, f in futures.items()}
    results["infra:database"] = _database_check(db)

    failing = sorted(k for k, r in results.items() if r["status"] != "healthy")
    audit.record(db, user_id=user.id, event_type=CHECK_EVENT, resource_type="system", actor_type="user",
                 metadata={"results": results, "failing": failing})
    db.commit()
    return results


def _database_check(db: Session) -> dict[str, Any]:
    def probe() -> str:
        db.execute(text("SELECT 1"))
        return "Responding"
    return _run(probe)


# --------------------------------------------------------------------------- snapshot

def _last_check(db: Session, user: User) -> tuple[dict[str, dict[str, Any]], str | None]:
    event = db.scalar(select(AuditEvent).where(AuditEvent.user_id == user.id, AuditEvent.event_type == CHECK_EVENT)
                      .order_by(AuditEvent.created_at.desc()).limit(1))
    if not event:
        return {}, None
    return dict((event.event_metadata or {}).get("results") or {}), _iso(event.created_at)


def _usage_rows(db: Session, user: User, since: datetime) -> list[AIUsage]:
    return list(db.scalars(select(AIUsage).where(or_(AIUsage.user_id == user.id, AIUsage.user_id.is_(None)),
                                                 AIUsage.created_at >= since)
                           .order_by(AIUsage.created_at.desc()).limit(1000)))


def _newer(check: dict[str, Any] | None, call_at: datetime | None) -> bool:
    if not check:
        return False
    if call_at is None:
        return True
    checked = datetime.fromisoformat(check["checked_at"])
    return checked >= (call_at if call_at.tzinfo else call_at.replace(tzinfo=UTC))


def services_snapshot(db: Session, user: User) -> dict[str, Any]:
    """Everything the page shows, built from config + stored records (no network calls)."""
    s = get_settings()
    checks, checked_at = _last_check(db, user)
    now = datetime.now(UTC)
    usage = _usage_rows(db, user, now - timedelta(hours=24))

    # --- AI providers, in the order RolePilot tries them
    chain = ai_chain()
    ai_rows: list[dict[str, Any]] = []
    for position, name in enumerate([*chain, "local"]):
        rows = [u for u in usage if u.provider == name]
        last = rows[0] if rows else None
        check = checks.get(f"ai:{name}")
        configured = _ai_configured(name)
        if not configured:
            status, detail = "not_configured", "No key set - skipped"
        elif name == "local":
            status, detail = "healthy", "Always available as the last resort"
        elif _newer(check, last.created_at if last else None):
            status, detail = check["status"], check["detail"]  # type: ignore[index]
        elif last:
            status = "healthy" if last.success else "failing"
            detail = "Last call succeeded" if last.success else "Last call failed - the next provider was used"
        else:
            status, detail = "unknown", "Not used in the last 24 hours. Run a check to test the key."
        ai_rows.append({
            "key": name, "name": AI_LABELS.get(name, name),
            "role": "last resort" if name == "local" else ("main" if position == 0 else f"backup {position}"),
            "model": _ai_model(name), "configured": configured, "status": status, "detail": detail,
            "calls_24h": len(rows), "failures_24h": sum(1 for u in rows if not u.success),
            "avg_latency_ms": int(sum(u.latency_ms for u in rows) / len(rows)) if rows else None,
            "last_used_at": _iso(last.created_at) if last else None,
        })
    answered = next((u for u in usage if u.success), None)
    first_ready = next((r for r in ai_rows if r["configured"] and r["status"] != "failing"), None)

    # --- research
    research = []
    for name in dict.fromkeys([*s.research_providers, "hackernews", "arxiv", "brave"]):
        if name not in RESEARCH_LABELS:
            continue
        active = name in s.research_providers
        needs_key = name == "brave"
        configured = not needs_key or bool(s.brave_api_key)
        check = checks.get(f"research:{name}")
        if not active:
            status, detail = "off", "Not in RESEARCH_PROVIDERS"
        elif not configured:
            status, detail = "not_configured", "Needs BRAVE_API_KEY (paid plan) - skipped"
        elif check:
            status, detail = check["status"], check["detail"]
        else:
            status, detail = "unknown", "Run a check to test it"
        research.append({"key": name, "name": RESEARCH_LABELS[name], "active": active, "needs_key": needs_key,
                         "configured": configured, "status": status, "detail": detail,
                         "sample_data": name == "fixture"})

    # --- social publishing (connection status lives on the user's connected accounts)
    accounts = db.scalars(select(ConnectedAccount).where(ConnectedAccount.user_id == user.id)).all()
    creds = {"linkedin": bool(s.linkedin_client_id and s.linkedin_client_secret),
             "facebook": bool(s.meta_app_id and s.meta_app_secret), "x": bool(s.x_client_id and s.x_client_secret)}
    enabled = {"linkedin": s.linkedin_enabled, "facebook": s.facebook_enabled, "x": s.x_enabled}
    social = []
    for platform, label in SOCIAL_LABELS.items():
        mine = [a for a in accounts if a.platform == platform]
        if s.integrations_mode == "sandbox":
            status, detail = ("connected", "Simulator account connected") if mine else ("off", "Simulator mode")
        elif not enabled[platform]:
            status, detail = "off", f"{platform.upper()}_ENABLED is false"
        elif not creds[platform]:
            status, detail = "not_configured", "Client ID/secret missing"
        elif not mine:
            status, detail = "unknown", "Ready - connect an account on Connected Accounts"
        else:
            status = mine[0].authorization_status
            detail = mine[0].last_error or "Connected"
        social.append({"key": platform, "name": label, "enabled": enabled[platform], "configured": creds[platform],
                       "status": status, "detail": detail[:200],
                       "accounts": [{"display_name": a.display_name, "authorization_status": a.authorization_status,
                                     "sandbox": a.is_sandbox, "last_verified_at": _iso(a.last_verified_at)}
                                    for a in mine]})

    # --- job sources (health is updated by every search run)
    jobs = []
    for src in db.scalars(select(JobSource).order_by(JobSource.display_name)).all():
        status = "paused" if src.paused else (src.health_status if src.enabled else "off")
        jobs.append({"key": src.provider_key, "name": src.display_name, "enabled": src.enabled,
                     "paused": src.paused, "status": status, "terms_review": src.terms_review_status,
                     "last_success_at": _iso(src.last_success_at), "last_error": src.last_error_code,
                     "last_request_at": _iso(src.last_request_at)})

    # --- notifications + infrastructure
    def from_check(key: str, configured: bool, missing: str) -> dict[str, Any]:
        if not configured:
            return {"status": "not_configured", "detail": missing}
        c = checks.get(key)
        return {"status": c["status"], "detail": c["detail"]} if c else {"status": "unknown",
                                                                         "detail": "Run a check to test it"}

    notifications = [
        {"key": "email", "name": "Email (SMTP)", "configured": bool(s.smtp_host),
         **from_check("notify:email", bool(s.smtp_host), "SMTP_HOST not set - email alerts off")},
        {"key": "push", "name": "Phone push (Firebase)",
         "configured": bool(s.fcm_project_id and s.fcm_service_account_json),
         **from_check("notify:push", bool(s.fcm_project_id and s.fcm_service_account_json),
                      "FCM settings not set - in-app notifications only")},
    ]
    eager = s.celery_task_always_eager
    infrastructure = [
        {"key": "database", "name": "Database", "configured": True, "status": "healthy",
         "detail": "Responding" if "infra:database" not in checks else checks["infra:database"]["detail"]},
        {"key": "queue", "name": "Job queue (Redis)", "configured": not eager,
         **(({"status": "healthy", "detail": "Not needed - jobs run inline"}) if eager
            else from_check("infra:queue", True, ""))},
        {"key": "worker", "name": "Background worker", "configured": not eager,
         **(({"status": "healthy", "detail": "Not needed - jobs run inline"}) if eager
            else from_check("infra:worker", True, ""))},
    ]

    return {
        "generated_at": now.isoformat(),
        "last_checked_at": checked_at,
        "mode": {"environment": s.environment, "integrations": s.integrations_mode},
        "ai": {
            "configured_main": AI_LABELS.get(s.ai_provider, s.ai_provider),
            "first_ready": first_ready["name"] if first_ready else AI_LABELS["local"],
            "last_answered_by": AI_LABELS.get(answered.provider, answered.provider) if answered else None,
            "last_answered_at": _iso(answered.created_at) if answered else None,
            "calls_24h": len(usage), "failures_24h": sum(1 for u in usage if not u.success),
            "providers": ai_rows,
        },
        "research": research, "social": social, "jobs": jobs,
        "notifications": notifications, "infrastructure": infrastructure,
    }


def _ai_model(name: str) -> str | None:
    s = get_settings()
    return {"gemini": s.gemini_model, "groq": s.groq_model, "openrouter": s.openrouter_model,
            "ollama": s.ollama_model, "openai": s.openai_model, "anthropic": s.anthropic_model}.get(name)


# --------------------------------------------------------------------------- activity log

def activity(db: Session, user: User, *, kind: str = "all", limit: int = 50) -> list[dict[str, Any]]:
    """Recent AI calls and recorded events, newest first. Never includes message or post content."""
    items: list[dict[str, Any]] = []
    if kind in ("all", "ai"):
        for u in db.scalars(select(AIUsage).where(or_(AIUsage.user_id == user.id, AIUsage.user_id.is_(None)))
                            .order_by(AIUsage.created_at.desc()).limit(limit)):
            items.append({"at": _iso(u.created_at), "kind": "ai", "service": AI_LABELS.get(u.provider, u.provider),
                          "action": u.purpose.replace("_", " "), "status": "completed" if u.success else "failed",
                          "detail": f"{u.model} - {u.latency_ms} ms - {u.input_tokens + u.output_tokens} tokens"})
    if kind in ("all", "events"):
        for e in db.scalars(select(AuditEvent).where(AuditEvent.user_id == user.id)
                            .order_by(AuditEvent.created_at.desc()).limit(limit)):
            meta = e.event_metadata or {}
            detail = (f"{len(meta.get('failing') or [])} service(s) need attention"
                      if e.event_type == CHECK_EVENT else e.resource_type.replace("_", " "))
            items.append({"at": _iso(e.created_at), "kind": "event", "service": e.event_type.split(".")[0],
                          "action": e.event_type.split(".", 1)[-1].replace("_", " "),
                          "status": "failed" if ("failed" in e.event_type or "blocked" in e.event_type) else None,
                          "detail": detail, "actor": e.actor_type})
    items.sort(key=lambda i: i["at"] or "", reverse=True)
    return items[:limit]
