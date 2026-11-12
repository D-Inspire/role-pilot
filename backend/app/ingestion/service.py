"""Import orchestration: staging, parsing, dedup, privacy filtering, statistics, deletion."""

from __future__ import annotations

import logging
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.core import audit
from app.core.config import get_settings
from app.core.errors import NotFoundError, ValidationFailed
from app.core.logging import log_event
from app.core.security import sha256_hex, storage_encryptor
from app.core.text import content_hash
from app.ingestion import chatgpt, claude, claude_memory
from app.ingestion.filters import evaluate
from app.ingestion.parser import (
    EXPORT_EXTENSIONS,
    UPLOAD_CONVERSATIONS_HINT,
    ParseReport,
    companion_file_kind,
    describe_shape,
    detect_provider,
    load_export_json,
)
from app.models.imports import Conversation, ConversationImport, ConversationMessage
from app.models.knowledge import KnowledgeChunk
from app.models.user import User

logger = logging.getLogger(__name__)


def _stage_dir() -> Path:
    d = Path(get_settings().storage_dir) / "imports"
    d.mkdir(parents=True, exist_ok=True)
    return d


def create_import(db: Session, user: User, filename: str, data: bytes, provider: str | None) -> ConversationImport:
    s = get_settings()
    safe_name = Path(filename or "upload").name[:255]
    if not safe_name.lower().endswith(EXPORT_EXTENSIONS):
        raise ValidationFailed("Unsupported file type. Upload the .zip export or conversations.json",
                               code="unsupported_file_type")
    if len(data) == 0:
        raise ValidationFailed("Uploaded file is empty", code="empty_file")
    if len(data) > s.max_upload_mb * 1024 * 1024:
        from app.core.errors import PayloadTooLarge

        raise PayloadTooLarge(f"Upload exceeds {s.max_upload_mb} MB limit")
    if provider is not None and provider not in ("chatgpt", "claude"):
        raise ValidationFailed("provider must be 'chatgpt' or 'claude'")
    imp = ConversationImport(
        user_id=user.id,
        provider=provider or "chatgpt",
        source_filename=safe_name,
        file_sha256=sha256_hex(data),
        import_status="pending",
        validation_report={"provider_hint": provider},
    )
    db.add(imp)
    db.flush()
    # The raw export is sensitive: stage it encrypted and delete it after processing.
    path = _stage_dir() / f"{imp.id}.bin"
    path.write_bytes(storage_encryptor().encrypt(data))
    imp.staged_path = str(path)
    audit.record(db, user_id=user.id, event_type="import.created", resource_type="conversation_import",
                 resource_id=imp.id, metadata={"filename": safe_name, "size": len(data)})
    db.commit()
    return imp


def _parse(provider: str, payload: Any) -> ParseReport:
    max_chars = get_settings().max_message_chars
    return chatgpt.parse(payload, max_chars) if provider == "chatgpt" else claude.parse(payload, max_chars)


def process_import(db: Session, import_id: uuid.UUID) -> ConversationImport:
    imp = db.get(ConversationImport, import_id)
    if imp is None:
        raise NotFoundError("Import not found")
    if imp.import_status not in ("pending", "failed"):
        return imp
    user = db.get(User, imp.user_id)
    assert user is not None
    imp.import_status = "processing"
    imp.started_at = datetime.now(UTC)
    imp.progress_percent = 5
    db.commit()
    staged = Path(imp.staged_path) if imp.staged_path else None
    try:
        if not staged or not staged.exists():
            raise ValidationFailed("Staged upload is missing; please re-upload", code="staged_missing")
        data = storage_encryptor().decrypt(staged.read_bytes())
        payload, warnings = load_export_json(imp.source_filename, data)
        hint = (imp.validation_report or {}).get("provider_hint")
        memories = claude_memory.is_memory_export(payload)
        detected = "claude" if memories else detect_provider(payload)
        if detected is None and (kind := companion_file_kind(payload)):
            raise ValidationFailed(f"This file is {kind}, not your conversations. {UPLOAD_CONVERSATIONS_HINT}",
                                   code="not_conversations_file")
        if detected is None:
            raise ValidationFailed("Unrecognised export format (expected ChatGPT or Claude conversations). "
                                   f"The file contains {describe_shape(payload)}.", code="unknown_format")
        if hint and hint != detected:
            warnings.append(f"File looks like a {detected} export; '{hint}' was selected. Using {detected}.")
        imp.provider = detected
        report = (claude_memory.parse(payload, get_settings().max_message_chars) if memories
                  else _parse(detected, payload))
        report.warnings.extend(warnings)
        new_message_ids = _persist(db, user, imp, report)
        imp.validation_report = {
            "provider_hint": hint,
            "detected_provider": detected,
            "kind": "claude_memory" if memories else "conversations",
            "warnings": report.warnings[:200],
            "rejected_records": report.rejected[:200],
        }
        imp.rejected_count = len(report.rejected)
        imp.progress_percent = 85
        db.commit()
        from app.knowledge.indexing import index_messages

        index_messages(db, user, new_message_ids)
        imp.import_status = "completed_with_errors" if (report.rejected or imp.failed_count) else "completed"
        imp.progress_percent = 100
        imp.completed_at = datetime.now(UTC)
        audit.record(db, user_id=user.id, event_type="import.completed", resource_type="conversation_import",
                     resource_id=imp.id, actor_type="worker",
                     metadata={"conversations": imp.conversation_count, "new_messages": imp.new_message_count,
                               "duplicates": imp.duplicate_count, "excluded": imp.excluded_count,
                               "rejected": imp.rejected_count})
        db.commit()
    except ValidationFailed as exc:
        db.rollback()
        imp = db.get(ConversationImport, import_id)  # type: ignore[assignment]
        assert imp is not None
        imp.import_status = "failed"
        imp.error_message = exc.message
        imp.completed_at = datetime.now(UTC)
        db.commit()
    except Exception as exc:  # never leak raw content in errors
        db.rollback()
        log_event(logger, "import failed", logging.ERROR, import_id=str(import_id), error=type(exc).__name__)
        imp = db.get(ConversationImport, import_id)  # type: ignore[assignment]
        assert imp is not None
        imp.import_status = "failed"
        imp.error_message = "Unexpected error while processing the export"
        imp.completed_at = datetime.now(UTC)
        db.commit()
    finally:
        final = db.get(ConversationImport, import_id)
        if final is not None and staged and staged.exists() and final.import_status != "pending":
            staged.unlink(missing_ok=True)
            final.staged_path = None
            db.commit()
    assert final is not None
    return final


def _persist(db: Session, user: User, imp: ConversationImport, report: ParseReport) -> list[uuid.UUID]:
    """Upsert conversations and insert only new messages (FR-012, FR-015)."""
    new_ids: list[uuid.UUID] = []
    total = max(len(report.conversations), 1)
    for i, pc in enumerate(report.conversations):
        conv = db.scalar(
            select(Conversation).where(
                Conversation.user_id == user.id,
                Conversation.provider == report.provider,
                Conversation.external_conversation_id == pc.external_id,
            )
        )
        if conv is None:
            conv = Conversation(
                user_id=user.id,
                import_id=imp.id,
                provider=report.provider,
                external_conversation_id=pc.external_id,
                title=pc.title,
                created_at_source=pc.created_at,
                updated_at_source=pc.updated_at,
            )
            db.add(conv)
            db.flush()
        elif conv.deleted_at is not None:
            # User deleted this conversation previously; never resurrect it silently.
            imp.excluded_count += len(pc.messages)
            continue
        imp.conversation_count += 1
        existing = {
            (row[0], row[1])
            for row in db.execute(
                select(ConversationMessage.external_message_id, ConversationMessage.content_hash).where(
                    ConversationMessage.conversation_id == conv.id
                )
            )
        }
        existing_ids = {e[0] for e in existing}
        sensitive_cats: set[str] = set(conv.sensitive_categories or [])
        for pm in pc.messages:
            imp.message_count += 1
            h = content_hash(pm.role, pm.content)
            # Identity is the provider's message id; identical text in two different messages
            # (e.g. two "thanks") must both be kept, so content hashes are not used for dedup.
            if pm.external_id[:255] in existing_ids:
                imp.duplicate_count += 1
                continue
            try:
                fr = evaluate(pm.content, user.excluded_categories or [], user.excluded_keywords or [])
                included = fr.include and conv.privacy_status == "included"
                msg = ConversationMessage(
                    conversation_id=conv.id,
                    external_message_id=pm.external_id[:255],
                    role=pm.role,
                    content=pm.content,
                    source_timestamp=pm.timestamp,
                    content_hash=h,
                    included_in_analysis=included,
                    exclusion_reason=fr.reason if not fr.include else (None if included else "conversation_excluded"),
                    sensitive_categories=fr.categories,
                    injection_suspected=fr.injection_suspected,
                )
                db.add(msg)
                db.flush()
                existing_ids.add(pm.external_id[:255])
                sensitive_cats.update(fr.categories)
                imp.new_message_count += 1
                if included:
                    new_ids.append(msg.id)
                else:
                    imp.excluded_count += 1
            except Exception:
                imp.failed_count += 1
        conv.sensitive_categories = sorted(sensitive_cats)
        conv.message_count = db.scalar(
            select(func.count()).select_from(ConversationMessage).where(ConversationMessage.conversation_id == conv.id)
        ) or 0
        imp.progress_percent = 5 + int(75 * (i + 1) / total)
    db.flush()
    return new_ids


def set_conversation_privacy(db: Session, user: User, conv: Conversation, privacy_status: str,
                             reason: str | None) -> Conversation:
    if privacy_status not in ("included", "excluded"):
        raise ValidationFailed("privacy_status must be 'included' or 'excluded'")
    conv.privacy_status = privacy_status
    conv.excluded_reason = reason if privacy_status == "excluded" else None
    msgs = db.scalars(select(ConversationMessage).where(ConversationMessage.conversation_id == conv.id)).all()
    reindex: list[uuid.UUID] = []
    for m in msgs:
        if privacy_status == "excluded":
            m.included_in_analysis = False
            m.exclusion_reason = m.exclusion_reason or "conversation_excluded"
        elif m.exclusion_reason == "conversation_excluded":
            m.included_in_analysis = True
            m.exclusion_reason = None
            reindex.append(m.id)
    if privacy_status == "excluded":
        # Excluded conversations must never remain in analysis: drop chunks + evidence.
        message_ids = [m.id for m in msgs]
        db.execute(delete(KnowledgeChunk).where(KnowledgeChunk.conversation_id == conv.id))
        from app.knowledge.profile_service import remove_evidence_for_messages

        remove_evidence_for_messages(db, user, set(message_ids))
    audit.record(db, user_id=user.id, event_type="conversation.privacy_changed", resource_type="conversation",
                 resource_id=conv.id, metadata={"privacy_status": privacy_status})
    db.commit()
    if reindex:
        from app.knowledge.indexing import index_messages

        index_messages(db, user, reindex)
    return conv


def set_message_inclusion(db: Session, user: User, msg: ConversationMessage, include: bool) -> ConversationMessage:
    conv = db.get(Conversation, msg.conversation_id)
    assert conv is not None
    if include:
        if conv.privacy_status != "included":
            raise ValidationFailed("Include the conversation before including individual messages")
        if msg.exclusion_reason and msg.exclusion_reason.startswith("sensitive:credentials"):
            raise ValidationFailed("Messages containing credentials can never be included in analysis",
                                   code="credentials_never_included")
        msg.included_in_analysis = True
        msg.exclusion_reason = None
        db.commit()
        from app.knowledge.indexing import index_messages

        index_messages(db, user, [msg.id])
    else:
        msg.included_in_analysis = False
        msg.exclusion_reason = "user_excluded"
        db.execute(delete(KnowledgeChunk).where(KnowledgeChunk.message_id == msg.id))
        from app.knowledge.profile_service import remove_evidence_for_messages

        remove_evidence_for_messages(db, user, {msg.id})
        db.commit()
    audit.record(db, user_id=user.id, event_type="message.inclusion_changed", resource_type="conversation_message",
                 resource_id=msg.id, metadata={"included": include})
    db.commit()
    return msg


def delete_conversations(db: Session, user: User, conversations: list[Conversation],
                         keep_tombstone: bool = True) -> dict[str, Any]:
    """Hard-delete messages + chunks/embeddings and remove derived evidence (FR-016).

    Deleting individual conversations keeps a content-free tombstone so re-importing the same export doesn't bring
    them back. Deleting a whole import (``keep_tombstone=False``) removes the rows entirely, so the user can start over
    by uploading the file again.
    """
    from app.knowledge.profile_service import remove_evidence_for_messages

    conv_ids = [c.id for c in conversations]
    if not conv_ids:
        return {"conversations": 0, "messages": 0, "chunks": 0, "claims_updated": 0}
    message_ids = set(
        db.scalars(select(ConversationMessage.id).where(ConversationMessage.conversation_id.in_(conv_ids))).all()
    )
    chunk_count = db.scalar(
        select(func.count()).select_from(KnowledgeChunk).where(KnowledgeChunk.conversation_id.in_(conv_ids))
    ) or 0
    db.execute(delete(KnowledgeChunk).where(KnowledgeChunk.conversation_id.in_(conv_ids)))
    claims_updated = remove_evidence_for_messages(db, user, message_ids)
    db.execute(delete(ConversationMessage).where(ConversationMessage.conversation_id.in_(conv_ids)))
    now = datetime.now(UTC)
    for c in conversations:
        if not keep_tombstone:
            db.delete(c)
            continue
        # Keep a tombstone (no content) so re-imports don't resurrect deleted conversations.
        c.deleted_at = now
        c.title = "[deleted]"
        c.message_count = 0
        c.privacy_status = "excluded"
        c.excluded_reason = "deleted_by_user"
    report = {
        "conversations": len(conv_ids),
        "messages": len(message_ids),
        "chunks_and_embeddings": chunk_count,
        "claims_updated": claims_updated,
    }
    audit.record(db, user_id=user.id, event_type="conversation.deleted", resource_type="conversation",
                 metadata=report)
    db.commit()
    return report


def delete_import(db: Session, user: User, imp: ConversationImport) -> dict[str, Any]:
    convs = list(db.scalars(select(Conversation).where(Conversation.import_id == imp.id,
                                                       Conversation.deleted_at.is_(None))).all())
    report = delete_conversations(db, user, convs, keep_tombstone=False)
    if imp.staged_path:
        Path(imp.staged_path).unlink(missing_ok=True)
    audit.record(db, user_id=user.id, event_type="import.deleted", resource_type="conversation_import",
                 resource_id=imp.id, metadata=report)
    db.delete(imp)
    db.commit()
    return report


def import_stats(db: Session, user: User) -> dict[str, Any]:
    q = select(
        func.coalesce(func.sum(ConversationImport.message_count), 0),
        func.coalesce(func.sum(ConversationImport.excluded_count), 0),
        func.coalesce(func.sum(ConversationImport.rejected_count), 0),
        func.coalesce(func.sum(ConversationImport.failed_count), 0),
        func.coalesce(func.sum(ConversationImport.duplicate_count), 0),
    ).where(ConversationImport.user_id == user.id)
    processed, excluded, rejected, failed, dup = db.execute(q).one()
    convs = db.scalar(select(func.count()).select_from(Conversation).where(
        Conversation.user_id == user.id, Conversation.deleted_at.is_(None))) or 0
    included = db.scalar(select(func.count()).select_from(Conversation).where(
        Conversation.user_id == user.id, Conversation.deleted_at.is_(None),
        Conversation.privacy_status == "included")) or 0
    return {"processed": int(processed), "excluded": int(excluded), "rejected": int(rejected),
            "failed": int(failed), "duplicates": int(dup), "conversations": convs,
            "conversations_included": included}
