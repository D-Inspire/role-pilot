"""Sent messages (PRD v1.2 MAIL-017/018): every application email RolePilot sent for the user, exactly as sent.

Owner-only. Bodies and addresses are encrypted at rest; the attached CV is an encrypted file served through a
5-minute signed link (like package downloads), so it works from a plain browser link without exposing the API token.
"""

from __future__ import annotations

import uuid
from typing import Any

import jwt
from fastapi import APIRouter, Query
from fastapi.responses import Response
from sqlalchemy import select

from app.applications.assets import EncryptedStorage
from app.core import audit
from app.core.deps import DB, CurrentUser
from app.core.errors import NotFoundError
from app.core.security import create_signed_token, decode_token
from app.models.applications import Application
from app.models.jobs import JobListing
from app.models.mail import SentEmail
from app.models.user import User
from app.schemas.common import Message
from app.schemas.mail import SentEmailDetailOut, SentEmailOut

router = APIRouter(tags=["mail"])
LINK_PURPOSE = "sent_email_attachment"
LINK_TTL_SECONDS = 300


def _owned(db: DB, user: User, sent_id: uuid.UUID) -> SentEmail:
    rec = db.get(SentEmail, sent_id)
    if rec is None or rec.user_id != user.id:
        raise NotFoundError("Sent message not found")
    return rec


def _out(db: DB, rec: SentEmail, detail: bool = False) -> dict[str, Any]:
    app = db.get(Application, rec.application_id) if rec.application_id else None
    listing = db.get(JobListing, app.job_listing_id) if app else None
    out = SentEmailOut.model_validate(rec).model_dump()
    out |= {"employer": listing.employer_name if listing else None, "role": listing.title if listing else None,
            "origin": app.origin if app else None}
    if detail:
        out |= {"body": rec.body, "message_id": rec.message_id}
    return out


@router.get("/sent-emails", response_model=list[SentEmailOut])
def list_sent(db: DB, user: CurrentUser, application_id: uuid.UUID | None = None,
              limit: int = Query(default=100, ge=1, le=500)) -> list[dict[str, Any]]:
    stmt = select(SentEmail).where(SentEmail.user_id == user.id)
    if application_id:
        stmt = stmt.where(SentEmail.application_id == application_id)
    return [_out(db, r) for r in db.scalars(stmt.order_by(SentEmail.created_at.desc()).limit(limit))]


@router.get("/sent-emails/{sent_id}", response_model=SentEmailDetailOut)
def get_sent(sent_id: uuid.UUID, db: DB, user: CurrentUser) -> dict[str, Any]:
    return _out(db, _owned(db, user, sent_id), detail=True)


@router.post("/sent-emails/{sent_id}/attachment-link")
def attachment_link(sent_id: uuid.UUID, db: DB, user: CurrentUser) -> dict[str, Any]:
    rec = _owned(db, user, sent_id)
    if not rec.attachment_storage_ref:
        raise NotFoundError("This message has no stored attachment")
    token = create_signed_token(LINK_PURPOSE, str(rec.id), LINK_TTL_SECONDS, {"uid": str(user.id)})
    return {"url": f"/api/v1/sent-email-attachments/download?token={token}", "expires_in": LINK_TTL_SECONDS}


@router.get("/sent-email-attachments/download", include_in_schema=False)
def attachment_download(token: str, db: DB) -> Response:
    try:
        payload = decode_token(token, LINK_PURPOSE)
        rec = db.get(SentEmail, uuid.UUID(str(payload["sub"])))
    except (jwt.PyJWTError, KeyError, ValueError) as exc:
        raise NotFoundError("Download link expired or invalid") from exc
    if rec is None or str(rec.user_id) != payload.get("uid") or not rec.attachment_storage_ref:
        raise NotFoundError("Attachment not found")
    data = EncryptedStorage().get(rec.attachment_storage_ref)
    return Response(content=data, media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="{rec.attachment_name}"',
                             "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"})


@router.delete("/sent-emails/{sent_id}", response_model=Message)
def delete_sent(sent_id: uuid.UUID, db: DB, user: CurrentUser) -> Message:
    """Removes RolePilot's copy. The email stays in your mailbox's Sent folder and the application is unchanged."""
    rec = _owned(db, user, sent_id)
    if rec.status == "sending":
        from app.core.errors import PolicyViolation

        raise PolicyViolation("This email is still being sent", code="still_sending")
    if rec.attachment_storage_ref:
        EncryptedStorage().delete(rec.attachment_storage_ref)
    audit.record(db, user_id=user.id, event_type="mail.sent_record_deleted", resource_type="sent_email",
                 resource_id=rec.id, metadata={"status": rec.status})
    db.delete(rec)
    db.commit()
    return Message(message="Deleted RolePilot's copy. The email is still in your mailbox's Sent folder.")
