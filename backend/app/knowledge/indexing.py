"""Chunking + embedding of *included* messages into the searchable knowledge base."""

from __future__ import annotations

import uuid

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.ai.embeddings import get_embedder
from app.ingestion.filters import redact_for_analysis
from app.models.imports import Conversation, ConversationMessage
from app.models.knowledge import KnowledgeChunk
from app.models.user import User

CHUNK_CHARS = 1000
OVERLAP = 150


def chunk_text(text: str, size: int = CHUNK_CHARS, overlap: int = OVERLAP) -> list[str]:
    text = text.strip()
    if len(text) <= size:
        return [text] if text else []
    chunks: list[str] = []
    start = 0
    while start < len(text):
        end = min(len(text), start + size)
        if end < len(text):
            cut = text.rfind("\n", start + size // 2, end)
            if cut == -1:
                cut = text.rfind(". ", start + size // 2, end)
            if cut != -1:
                end = cut + 1
        chunks.append(text[start:end].strip())
        if end >= len(text):
            break
        start = max(end - overlap, start + 1)
    return [c for c in chunks if c]


def index_messages(db: Session, user: User, message_ids: list[uuid.UUID]) -> int:
    if not message_ids:
        return 0
    embedder = get_embedder()
    created = 0
    for batch_start in range(0, len(message_ids), 200):
        batch = message_ids[batch_start : batch_start + 200]
        rows = db.execute(
            select(ConversationMessage, Conversation)
            .join(Conversation, Conversation.id == ConversationMessage.conversation_id)
            .where(
                ConversationMessage.id.in_(batch),
                ConversationMessage.included_in_analysis.is_(True),
                Conversation.user_id == user.id,
                Conversation.privacy_status == "included",
                Conversation.deleted_at.is_(None),
            )
        ).all()
        pending: list[tuple[ConversationMessage, Conversation, int, str]] = []
        for msg, conv in rows:
            db.execute(delete(KnowledgeChunk).where(KnowledgeChunk.message_id == msg.id))
            for i, chunk in enumerate(chunk_text(redact_for_analysis(msg.content))):
                pending.append((msg, conv, i, chunk))
        vectors = embedder.embed([p[3] for p in pending]) if pending else []
        for (msg, conv, i, chunk), vec in zip(pending, vectors, strict=True):
            db.add(
                KnowledgeChunk(
                    user_id=user.id,
                    message_id=msg.id,
                    conversation_id=conv.id,
                    chunk_index=i,
                    chunk_text=chunk,
                    embedding=vec,
                    embedding_model=embedder.model,
                    source_timestamp=msg.source_timestamp,
                    source_reference={
                        "conversation_id": str(conv.id),
                        "message_id": str(msg.id),
                        "conversation_title": conv.title,
                        "provider": conv.provider,
                        "role": msg.role,
                        "timestamp": msg.source_timestamp.isoformat() if msg.source_timestamp else None,
                    },
                )
            )
            created += 1
        db.commit()
    return created
