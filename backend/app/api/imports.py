"""Conversation imports, conversation/message privacy controls, deletion (Module B)."""

from __future__ import annotations

import uuid
from typing import Any

from fastapi import APIRouter, BackgroundTasks, File, Form, Query, UploadFile
from sqlalchemy import func, select

from app.core.config import get_settings
from app.core.deps import DB, CurrentUser, get_owned
from app.core.errors import NotFoundError, PayloadTooLarge, ValidationFailed
from app.ingestion import service
from app.models.imports import Conversation, ConversationImport, ConversationMessage
from app.schemas.content import (
    BulkDeleteIn,
    ConversationOut,
    ImportOut,
    MessageInclusionIn,
    MessageOut,
    PrivacyIn,
)

router = APIRouter(tags=["imports"])


@router.post("/imports", response_model=ImportOut, status_code=202)
async def upload_import(db: DB, user: CurrentUser, background: BackgroundTasks, file: UploadFile = File(...),
                        provider: str | None = Form(default=None)) -> ConversationImport:
    """Upload an authorized ChatGPT or Claude export (.zip or conversations.json)."""
    limit = get_settings().max_upload_mb * 1024 * 1024
    data = await file.read(limit + 1)
    if len(data) > limit:
        raise PayloadTooLarge(f"Upload exceeds {get_settings().max_upload_mb} MB")
    imp = service.create_import(db, user, file.filename or "upload", data, provider)
    from app.workers.tasks import process_import_task

    # Queue only after the 202 is sent: when tasks run inline (CELERY_TASK_ALWAYS_EAGER, no Redis) a large export takes
    # minutes to process, and the upload must not wait for that — progress is polled via GET /imports.
    background.add_task(process_import_task.delay, str(imp.id))
    db.refresh(imp)
    return imp


@router.get("/imports", response_model=list[ImportOut])
def list_imports(db: DB, user: CurrentUser) -> list[ConversationImport]:
    return list(db.scalars(select(ConversationImport).where(ConversationImport.user_id == user.id)
                           .order_by(ConversationImport.created_at.desc())).all())


@router.get("/imports/stats")
def stats(db: DB, user: CurrentUser) -> dict[str, Any]:
    return service.import_stats(db, user)


@router.get("/imports/{import_id}", response_model=ImportOut)
def get_import(import_id: uuid.UUID, db: DB, user: CurrentUser) -> ConversationImport:
    return get_owned(db, ConversationImport, import_id, user)


@router.delete("/imports/{import_id}")
def delete_import(import_id: uuid.UUID, db: DB, user: CurrentUser,
                  confirm: bool = Query(default=False)) -> dict[str, Any]:
    if not confirm:
        raise ValidationFailed("Deleting imported data is permanent; repeat with confirm=true", code="confirm_required")
    imp = get_owned(db, ConversationImport, import_id, user)
    return service.delete_import(db, user, imp)


@router.get("/conversations", response_model=list[ConversationOut])
def list_conversations(db: DB, user: CurrentUser, privacy_status: str | None = None, q: str | None = None,
                       limit: int = Query(default=100, le=500), offset: int = 0) -> list[Conversation]:
    stmt = select(Conversation).where(Conversation.user_id == user.id, Conversation.deleted_at.is_(None))
    if privacy_status:
        stmt = stmt.where(Conversation.privacy_status == privacy_status)
    if q:
        stmt = stmt.where(func.lower(Conversation.title).contains(q.lower()[:100]))
    return list(db.scalars(stmt.order_by(Conversation.created_at_source.desc()).limit(limit).offset(offset)).all())


@router.patch("/conversations/{conversation_id}", response_model=ConversationOut)
def set_privacy(conversation_id: uuid.UUID, body: PrivacyIn, db: DB, user: CurrentUser) -> Conversation:
    conv = get_owned(db, Conversation, conversation_id, user)
    if conv.deleted_at:
        raise NotFoundError("Conversation not found")
    return service.set_conversation_privacy(db, user, conv, body.privacy_status, body.reason)


@router.get("/conversations/{conversation_id}/messages", response_model=list[MessageOut])
def list_messages(conversation_id: uuid.UUID, db: DB, user: CurrentUser) -> list[ConversationMessage]:
    conv = get_owned(db, Conversation, conversation_id, user)
    return list(db.scalars(select(ConversationMessage).where(ConversationMessage.conversation_id == conv.id)
                           .order_by(ConversationMessage.source_timestamp)).all())


@router.patch("/messages/{message_id}", response_model=MessageOut)
def set_message(message_id: uuid.UUID, body: MessageInclusionIn, db: DB, user: CurrentUser) -> ConversationMessage:
    msg = db.get(ConversationMessage, message_id)
    conv = db.get(Conversation, msg.conversation_id) if msg else None
    if msg is None or conv is None or conv.user_id != user.id:
        raise NotFoundError("Message not found")
    return service.set_message_inclusion(db, user, msg, body.included)


@router.post("/conversations/delete")
def delete_conversations(body: BulkDeleteIn, db: DB, user: CurrentUser) -> dict[str, Any]:
    if not body.confirm:
        raise ValidationFailed("Deletion is permanent; set confirm=true", code="confirm_required")
    convs = list(db.scalars(select(Conversation).where(Conversation.user_id == user.id,
                                                       Conversation.id.in_(body.conversation_ids),
                                                       Conversation.deleted_at.is_(None))).all())
    if len(convs) != len(set(body.conversation_ids)):
        raise NotFoundError("One or more conversations were not found")
    return service.delete_conversations(db, user, convs)
