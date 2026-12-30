"""Connected mailboxes (PRD v1.2 Phase 3, MAIL-005…006a). Each user connects their own; nothing is sent here."""

from __future__ import annotations

import uuid
from typing import Any
from urllib.parse import urlencode

from fastapi import APIRouter, Query
from fastapi.responses import RedirectResponse

from app.core import ratelimit
from app.core.config import get_settings
from app.core.deps import DB, CurrentUser
from app.core.errors import AppError, NotFoundError, ValidationFailed
from app.mail import accounts, app_credentials, setup_guide
from app.models.mail import MailAccount
from app.schemas.common import Message
from app.schemas.mail import (
    DisconnectOut,
    MailAccountOut,
    MailAccountsOut,
    MailAppIn,
    OAuthStartOut,
    SetupGuideOut,
    SmtpAccountIn,
)

router = APIRouter(prefix="/mail-accounts", tags=["mail"])


def _provider(provider: str) -> str:
    if provider not in app_credentials.OAUTH_PROVIDERS:
        raise NotFoundError("Unknown mail provider; use gmail or microsoft")
    return provider


@router.get("", response_model=MailAccountsOut)
def list_mail_accounts(db: DB, user: CurrentUser) -> dict[str, Any]:
    apps = {}
    for p in app_credentials.OAUTH_PROVIDERS:
        creds = app_credentials.get(db, user.id, p)
        apps[p] = {"configured": creds is not None, "client_id_hint": app_credentials.mask(creds.client_id) if creds
                   else None, "tenant": creds.tenant if creds and p == "microsoft" else None}
    return {"accounts": accounts.list_accounts(db, user), "applicant_email": accounts.applicant_email(db, user),
            "apps": apps}


@router.get("/setup", response_model=SetupGuideOut)
def setup(user: CurrentUser) -> dict[str, Any]:
    """Step-by-step guides with the provider console links and the exact redirect URIs to paste."""
    return setup_guide.guide()


@router.put("/apps/{provider}", response_model=Message)
def save_app(provider: str, body: MailAppIn, db: DB, user: CurrentUser) -> Message:
    app_credentials.save(db, user, _provider(provider), body.client_id, body.client_secret, body.tenant)
    return Message(message="Saved. Now choose Connect to sign in to your mailbox.")


@router.delete("/apps/{provider}", response_model=Message)
def remove_app(provider: str, db: DB, user: CurrentUser) -> Message:
    if not app_credentials.remove(db, user, _provider(provider)):
        raise NotFoundError("No saved app for this provider")
    return Message(message="Removed. Mailboxes connected with it will stop working until you add an app again.")


@router.post("/oauth/{provider}/start", response_model=OAuthStartOut)
def oauth_start(provider: str, db: DB, user: CurrentUser,
                client: str = Query(default="web", pattern="^(web|mobile)$")) -> dict[str, Any]:
    ratelimit.check(f"mail_oauth:{user.id}", 20, 3600)
    return accounts.start_oauth(db, user, _provider(provider), client)


@router.get("/oauth/{provider}/callback", include_in_schema=False)
def oauth_callback(provider: str, db: DB, code: str | None = None, state: str | None = None,
                   error: str | None = None) -> RedirectResponse:
    # Connections started in the mobile app return to it through its deep link instead of the web page.
    base = ("rolepilot://app/mailboxes" if state and state.endswith(accounts.MOBILE_STATE_SUFFIX)
            else f"{get_settings().web_base_url}/settings/mailboxes")
    if provider not in app_credentials.OAUTH_PROVIDERS or error or not code or not state:
        return RedirectResponse(f"{base}?{urlencode({'error': error or 'authorization_cancelled'})}")
    try:
        acct = accounts.complete_oauth(db, provider, state, code)
    except AppError as exc:
        return RedirectResponse(f"{base}?{urlencode({'error': exc.code, 'message': exc.message})}")
    return RedirectResponse(f"{base}?{urlencode({'connected': provider, 'email': acct.email_address})}")


@router.post("/smtp", response_model=MailAccountOut, status_code=201)
def add_smtp(body: SmtpAccountIn, db: DB, user: CurrentUser) -> MailAccount:
    """Signs in to check the app password works (nothing is sent), then saves it encrypted."""
    ratelimit.check(f"mail_smtp:{user.id}", 10, 600)  # RolePilot is not an SMTP login prober
    return accounts.add_smtp(db, user, email=body.email_address, display_name=body.display_name, host=body.host,
                             port=body.port, security=body.security, username=body.username, password=body.password)


@router.post("/{account_id}/test", response_model=MailAccountOut)
def test_account(account_id: uuid.UUID, db: DB, user: CurrentUser) -> MailAccount:
    ratelimit.check(f"mail_test:{user.id}", 20, 600)
    return accounts.test(db, user, accounts.get_owned(db, user, account_id))


@router.post("/{account_id}/default", response_model=MailAccountOut)
def make_default(account_id: uuid.UUID, db: DB, user: CurrentUser) -> MailAccount:
    return accounts.set_default(db, user, accounts.get_owned(db, user, account_id))


@router.delete("/{account_id}", response_model=DisconnectOut)
def disconnect(account_id: uuid.UUID, db: DB, user: CurrentUser,
               confirm: bool = Query(default=False)) -> dict[str, Any]:
    if not confirm:
        raise ValidationFailed("Disconnecting deletes the stored sign-in; repeat with confirm=true",
                               code="confirm_required")
    return accounts.disconnect(db, user, accounts.get_owned(db, user, account_id))
