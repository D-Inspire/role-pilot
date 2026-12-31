"""Hand one confirmed application email to the user's own mailbox provider (MAIL-010/011).

Every failure is classified by whether the email may already have left:

* ``auth`` / ``rejected`` / ``not_sent`` — definitely not sent (safe to fix and try again);
* ``uncertain`` — the request reached the provider but the answer was lost. Never retried automatically: the user
  checks their Sent folder (MAIL-011).
"""

from __future__ import annotations

import base64
import smtplib
from dataclasses import dataclass
from email.message import EmailMessage

import httpx
from sqlalchemy.orm import Session

from app.mail import accounts, oauth, smtp
from app.models.mail import MailAccount

TIMEOUT = 30.0


class SendError(Exception):
    def __init__(self, kind: str, message: str) -> None:
        super().__init__(message)
        self.kind, self.message = kind, message  # auth | rejected | not_sent | uncertain


@dataclass
class SendResult:
    provider_message_id: str | None


def _http(url: str, token: str, *, json: dict[str, str] | None = None, content: bytes | None = None,
          content_type: str | None = None) -> httpx.Response:
    headers = {"Authorization": f"Bearer {token}"} | ({"Content-Type": content_type} if content_type else {})
    try:
        with httpx.Client(transport=oauth.transport, timeout=TIMEOUT) as c:
            return c.post(url, headers=headers, json=json, content=content)
    except (httpx.ConnectError, httpx.ConnectTimeout) as exc:
        raise SendError("not_sent", "Couldn't reach your email provider. Nothing was sent.") from exc
    except httpx.HTTPError as exc:  # read timeout etc.: the provider may have received it
        raise SendError("uncertain", "Your email provider didn't answer in time, so it may or may not have sent.") from exc


def _classify(r: httpx.Response, provider: str) -> None:
    if r.status_code in (200, 201, 202):
        return
    if r.status_code in (401, 403):
        raise SendError("auth", f"{provider} refused to send for this mailbox. Reconnect it in Mailboxes.")
    if r.status_code == 429:
        raise SendError("not_sent", f"{provider} is rate-limiting this mailbox. Nothing was sent; try later.")
    if r.status_code >= 500:
        raise SendError("uncertain", f"{provider} had an error (HTTP {r.status_code}) and may or may not have sent.")
    raise SendError("rejected", f"{provider} rejected the email (HTTP {r.status_code}).")


def _oauth_token(db: Session, acct: MailAccount) -> str:
    try:
        return accounts.oauth_tokens(db, acct).access_token
    except oauth.MailAuthError as exc:
        raise SendError("auth" if exc.kind in ("expired", "config", "consent") else "not_sent", exc.message) from exc


def send(db: Session, acct: MailAccount, msg: EmailMessage) -> SendResult:
    raw = msg.as_bytes()
    if acct.provider == "gmail":
        token = _oauth_token(db, acct)
        r = _http("https://gmail.googleapis.com/gmail/v1/users/me/messages/send", token,
                  json={"raw": base64.urlsafe_b64encode(raw).decode()})
        _classify(r, "Gmail")
        return SendResult(str(r.json().get("id") or "") or None)
    if acct.provider == "microsoft":
        token = _oauth_token(db, acct)
        r = _http("https://graph.microsoft.com/v1.0/me/sendMail", token, content=base64.b64encode(raw),
                  content_type="text/plain")
        _classify(r, "Outlook")
        return SendResult(None)  # Graph's sendMail returns 202 with no id; our Message-ID identifies it
    password = accounts.smtp_password(db, acct)
    if password is None:
        raise SendError("auth", "The app password for this mailbox is missing. Add it again in Mailboxes.")
    try:
        conn = smtp.open_session(acct.smtp_host or "", acct.smtp_port or 587, acct.smtp_security or "starttls",
                                 acct.smtp_username or acct.email_address, password)
    except smtp.SMTPCheckError as exc:
        raise SendError("auth" if exc.kind == "auth" else "not_sent", exc.message) from exc
    try:
        refused = conn.send_message(msg)
    except smtplib.SMTPRecipientsRefused as exc:
        raise SendError("rejected", "The mail server refused the recipient address.") from exc
    except (smtplib.SMTPSenderRefused, smtplib.SMTPDataError) as exc:
        raise SendError("rejected", f"The mail server refused the email ({exc.smtp_code}).") from exc
    except (OSError, smtplib.SMTPException) as exc:
        raise SendError("uncertain", "The connection to your mail server dropped while sending.") from exc
    finally:
        try:
            conn.quit()
        except (OSError, smtplib.SMTPException):
            pass
    if refused:
        raise SendError("rejected", "The mail server refused the recipient address.")
    return SendResult(None)
