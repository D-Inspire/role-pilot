"""Topic discovery & ranking (Module D)."""

from __future__ import annotations

import uuid
from typing import Any

from fastapi import APIRouter, Query
from sqlalchemy import select

from app.core.deps import DB, CurrentUser, get_owned
from app.models.research import ResearchTopic
from app.research import topic_discovery
from app.schemas.content import DiscoverIn, DiscoverOut, TopicActionIn, TopicOut

router = APIRouter(tags=["topics"])


@router.get("/topics", response_model=list[TopicOut])
def list_topics(db: DB, user: CurrentUser, status: str | None = Query(default=None),
                include_excluded: bool = False, limit: int = Query(default=50, le=200)) -> list[ResearchTopic]:
    stmt = select(ResearchTopic).where(ResearchTopic.user_id == user.id)
    if status:
        stmt = stmt.where(ResearchTopic.research_status == status)
    elif not include_excluded:
        stmt = stmt.where(ResearchTopic.research_status.not_in(("excluded", "duplicate", "rejected")))
    return list(db.scalars(stmt.order_by(ResearchTopic.score.desc(), ResearchTopic.created_at.desc()).limit(limit)))


@router.post("/topics/discover", response_model=DiscoverOut)
def discover(db: DB, user: CurrentUser, body: DiscoverIn | None = None) -> dict[str, Any]:
    from app.core import ratelimit

    ratelimit.check(f"discover:{user.id}", 10, 3600)
    return topic_discovery.discover(db, user, body.pillar_ids if body else None)


@router.get("/topics/{topic_id}", response_model=TopicOut)
def get_topic(topic_id: uuid.UUID, db: DB, user: CurrentUser) -> ResearchTopic:
    return get_owned(db, ResearchTopic, topic_id, user)


@router.post("/topics/{topic_id}/action", response_model=TopicOut)
def topic_action(topic_id: uuid.UUID, body: TopicActionIn, db: DB, user: CurrentUser) -> ResearchTopic:
    return topic_discovery.set_topic_status(db, user, get_owned(db, ResearchTopic, topic_id, user), body.action)


@router.post("/topics/{topic_id}/alternatives", response_model=list[TopicOut])
def alternatives(topic_id: uuid.UUID, db: DB, user: CurrentUser) -> list[ResearchTopic]:
    return topic_discovery.alternatives(db, user, get_owned(db, ResearchTopic, topic_id, user))
