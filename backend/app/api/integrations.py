"""Connected accounts (Module G). OAuth only — social passwords are never requested or stored."""

from __future__ import annotations

import uuid
from typing import Any
from urllib.parse import urlencode

from fastapi import APIRouter, Query
from fastapi.responses import RedirectResponse
from sqlalchemy import select

from app.core.config import get_settings
from app.core.deps import DB, CurrentUser, get_owned
from app.core.errors import AppError, NotFoundError
from app.integrations import app_credentials, service
from app.integrations.registry import get_adapter
from app.models.publishing import ConnectedAccount
from app.schemas.common import Message
from app.schemas.content import AccountOut, AccountStatusIn, AppCredentialsIn

router = APIRouter(tags=["integrations"])


@router.get("/integrations")
def list_integrations(db: DB, user: CurrentUser) -> dict[str, Any]:
    s = get_settings()
    accounts = db.scalars(select(ConnectedAccount).where(ConnectedAccount.user_id == user.id)).all()
    platforms = []
    for p in ("linkedin", "facebook", "x"):
        adapter = get_adapter(p)
        flag = {"linkedin": s.linkedin_enabled, "facebook": s.facebook_enabled, "x": s.x_enabled}[p]
        own = app_credentials.user_credentials(db, user.id, p)
        id_label, secret_label = app_credentials.LABELS[p]
        platforms.append({
            "platform": p, "capability_flag_enabled": flag, "mode": "live" if own else s.integrations_mode,
            "available": bool(own) or flag or s.integrations_mode == "sandbox",
            # Bring-your-own developer app: the user's own credentials (masked) and what to register with the platform.
            "own_app": {"configured": own is not None, "client_id_hint": app_credentials.mask(own.client_id) if own else None,
                        "has_secret": bool(own and own.client_secret)},
            "shared_app_configured": app_credentials.shared_credentials(p) is not None,
            "redirect_uri": adapter.redirect_uri(),
            "developer_portal": app_credentials.DEVELOPER_PORTALS[p],
            "credential_labels": {"client_id": id_label, "client_secret": secret_label},
            "required_permissions": list(adapter.required_scopes),
            "capabilities": adapter.capabilities.__dict__,
            "settings": (user.integration_settings or {}).get(p, {}),
            "manual_fallback": True,
            "notes": {"facebook": "Pages only. Personal profiles use the manual-copy workflow.",
                      "x": "Verify current API write access, quotas and pricing before enabling.",
                      "linkedin": "Member posting via w_member_social; analytics need extra approval."}[p],
        })
    return {"platforms": platforms, "accounts": [AccountOut.model_validate(a) for a in accounts]}


@router.put("/integrations/{platform}/app-credentials", response_model=Message)
def save_app_credentials(platform: str, body: AppCredentialsIn, db: DB, user: CurrentUser) -> Message:
    app_credentials.save(db, user, platform, body.client_id, body.client_secret)
    return Message(message=f"Saved. Connecting {platform} now uses your own developer app.")


@router.delete("/integrations/{platform}/app-credentials", response_model=Message)
def remove_app_credentials(platform: str, db: DB, user: CurrentUser) -> Message:
    if not app_credentials.remove(db, user, platform):
        raise NotFoundError("No saved app credentials for this platform")
    return Message(message="Removed. Accounts you already connected keep working until you disconnect them.")


@router.post("/integrations/{platform}/connect")
def connect(platform: str, db: DB, user: CurrentUser,
            client: str = Query(default="web", pattern="^(web|mobile)$")) -> dict[str, Any]:
    return service.start_connect(db, user, platform, client)


@router.get("/integrations/{platform}/callback", include_in_schema=False)
def callback(platform: str, db: DB, code: str | None = None, state: str | None = None,
             error: str | None = None) -> RedirectResponse:
    # Connections started in the mobile app return to it through its deep link instead of the web page.
    web = "rolepilot://app" if state and state.endswith(service.MOBILE_STATE_SUFFIX) else get_settings().web_base_url
    if error or not code or not state:
        return RedirectResponse(f"{web}/accounts?{urlencode({'error': error or 'authorization_cancelled'})}")
    try:
        accounts = service.complete_connect(db, platform, state, code)
    except AppError as exc:
        return RedirectResponse(f"{web}/accounts?{urlencode({'error': exc.code})}")
    return RedirectResponse(f"{web}/accounts?{urlencode({'connected': platform, 'count': len(accounts)})}")


@router.get("/integrations/sandbox/authorize", include_in_schema=False)
def sandbox_authorize(platform: str, state: str) -> RedirectResponse:
    """Sandbox-only stand-in for the provider consent screen."""
    if get_settings().integrations_mode != "sandbox":
        raise NotFoundError("Not found")
    s = get_settings()
    return RedirectResponse(f"{s.api_base_url}{s.api_prefix}/integrations/{platform}/callback?"
                            + urlencode({"code": f"sandbox-{uuid.uuid4().hex[:8]}", "state": state}))


@router.post("/integrations/{account_id}/verify", response_model=AccountOut)
def verify(account_id: uuid.UUID, db: DB, user: CurrentUser) -> ConnectedAccount:
    return service.verify_account(db, user, get_owned(db, ConnectedAccount, account_id, user))


@router.patch("/integrations/{account_id}", response_model=AccountOut)
def set_status(account_id: uuid.UUID, body: AccountStatusIn, db: DB, user: CurrentUser) -> ConnectedAccount:
    return service.set_account_status(db, user, get_owned(db, ConnectedAccount, account_id, user), body.status)


@router.delete("/integrations/{account_id}")
def disconnect(account_id: uuid.UUID, db: DB, user: CurrentUser, confirm: bool = Query(default=False)) -> dict[str, Any]:
    if not confirm:
        from app.core.errors import ValidationFailed

        raise ValidationFailed("Disconnecting revokes access; repeat with confirm=true", code="confirm_required")
    return service.disconnect(db, user, get_owned(db, ConnectedAccount, account_id, user))
