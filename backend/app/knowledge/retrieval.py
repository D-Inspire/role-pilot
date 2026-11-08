"""Semantic retrieval over the knowledge base with source references (FR-027).

PostgreSQL uses the pgvector ``<=>`` cosine-distance operator; other databases fall back
to an in-process cosine scan (fine for single-user volumes and tests).
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import Float, bindparam, select
from sqlalchemy.orm import Session

from app.ai.embeddings import cosine, get_embedder
from app.core.db import is_postgres
from app.models.knowledge import KnowledgeChunk
from app.models.user import User


def search(db: Session, user: User, query: str, k: int = 8, role: str | None = None) -> list[dict[str, Any]]:
    if not query.strip():
        return []
    vec = get_embedder().embed([query])[0]
    if is_postgres(db):
        from pgvector.sqlalchemy import Vector

        # return_type matters: without it SQLAlchemy types the distance like the vector column and tries to
        # parse the float result as a vector ("'float' object is not subscriptable").
        dist = KnowledgeChunk.embedding.op("<=>", return_type=Float())(bindparam("qv", vec, type_=Vector(len(vec))))
        stmt = select(KnowledgeChunk, dist.label("distance")).where(KnowledgeChunk.user_id == user.id)
        if role:
            stmt = stmt.where(KnowledgeChunk.source_reference["role"].as_string() == role)
        rows = db.execute(stmt.order_by(dist).limit(k)).all()
        scored = [(chunk, 1.0 - float(d)) for chunk, d in rows]
    else:
        chunks = db.scalars(select(KnowledgeChunk).where(KnowledgeChunk.user_id == user.id)).all()
        if role:
            chunks = [c for c in chunks if (c.source_reference or {}).get("role") == role]
        scored = sorted(((c, cosine(vec, c.embedding or [])) for c in chunks), key=lambda x: x[1], reverse=True)[:k]
    return [
        {
            "chunk_id": str(c.id),
            "text": c.chunk_text,
            "score": round(score, 4),
            "source_reference": c.source_reference,
            "timestamp": c.source_timestamp.isoformat() if c.source_timestamp else None,
        }
        for c, score in scored
        if score > 0.05
    ]
