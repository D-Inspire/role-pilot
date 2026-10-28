"""Draft quality report (Phase 7): aggregates verification outcomes to spot systematic problems."""

from __future__ import annotations

from collections import Counter
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.content import Draft
from app.models.user import User


def quality_report(db: Session, user: User) -> dict[str, Any]:
    drafts = db.scalars(select(Draft).where(Draft.user_id == user.id)).all()
    check_status: dict[str, Counter[str]] = {}
    for d in drafts:
        for r in d.verification_results or []:
            if r.get("check") == "note":
                continue
            check_status.setdefault(r["check"], Counter())[r["status"]] += 1
    return {
        "drafts": len(drafts),
        "risk_levels": dict(Counter(d.risk_level for d in drafts)),
        "verification": dict(Counter(d.verification_status for d in drafts)),
        "flags": dict(Counter(f for d in drafts for f in d.risk_flags or [])),
        "checks": {k: dict(v) for k, v in check_status.items()},
        "models": dict(Counter(d.generation_model for d in drafts)),
        "prompt_versions": dict(Counter(d.prompt_version for d in drafts)),
    }
