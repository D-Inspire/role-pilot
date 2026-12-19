"""Profile, claims, pillars, knowledge search and verified application facts (Module C, JOB-025)."""

from __future__ import annotations

import uuid
from typing import Any

from fastapi import APIRouter, Query
from sqlalchemy import select

from app.applications import applicant
from app.core import audit
from app.core.deps import DB, CurrentUser, get_owned
from app.core.errors import NotFoundError
from app.knowledge import profile_service
from app.knowledge.retrieval import search
from app.models.jobs import VerifiedFact
from app.models.knowledge import ContentPillar, ProfileClaim
from app.schemas.common import Message
from app.schemas.content import ClaimCreateIn, ClaimOut, ClaimPatchIn, PillarOut, PillarPatchIn, ProfileOut
from app.schemas.jobs import ApplicantIn, ApplicantOut, FactIn, FactOut

router = APIRouter(tags=["profile"])
SENSITIVE_FACTS = applicant.SENSITIVE


@router.get("/profile", response_model=ProfileOut)
def get_profile(db: DB, user: CurrentUser) -> dict[str, Any]:
    return profile_service.get_profile(db, user)


@router.post("/profile/analyze", response_model=ProfileOut)
def analyze(db: DB, user: CurrentUser) -> dict[str, Any]:
    """Generate/refresh the profile from approved (included) conversation data only."""
    return profile_service.analyze_profile(db, user)


@router.patch("/profile/claims/{claim_id}", response_model=ClaimOut)
def patch_claim(claim_id: uuid.UUID, body: ClaimPatchIn, db: DB, user: CurrentUser) -> ProfileClaim:
    claim = get_owned(db, ProfileClaim, claim_id, user)
    return profile_service.update_claim(db, user, claim, body.action, body.claim_text, body.feedback)


@router.post("/profile/claims", response_model=ClaimOut, status_code=201)
def add_claim(body: ClaimCreateIn, db: DB, user: CurrentUser) -> ProfileClaim:
    return profile_service.add_user_claim(db, user, body.claim_type, body.subject, body.claim_text)


@router.patch("/profile/pillars/{pillar_id}", response_model=PillarOut)
def patch_pillar(pillar_id: uuid.UUID, body: PillarPatchIn, db: DB, user: CurrentUser) -> ContentPillar:
    pillar = get_owned(db, ContentPillar, pillar_id, user)
    return profile_service.update_pillar(db, user, pillar, body.action, body.name, body.description)


@router.get("/knowledge/search")
def knowledge_search(db: DB, user: CurrentUser, q: str = Query(min_length=2, max_length=300),
                     k: int = Query(default=8, ge=1, le=25)) -> list[dict[str, Any]]:
    return search(db, user, q, k=k)


@router.get("/profile/facts", response_model=list[FactOut])
def list_facts(db: DB, user: CurrentUser) -> list[dict[str, Any]]:
    facts = db.scalars(select(VerifiedFact).where(VerifiedFact.user_id == user.id)).all()
    return [{"fact_key": f.fact_key, "label": f.label, "value": f.value_enc, "is_sensitive": f.is_sensitive,
             "verified_at": f.verified_at} for f in facts]


@router.put("/profile/facts", response_model=FactOut)
def put_fact(body: FactIn, db: DB, user: CurrentUser) -> dict[str, Any]:
    fact = db.scalar(select(VerifiedFact).where(VerifiedFact.user_id == user.id, VerifiedFact.fact_key == body.fact_key))
    if fact is None:
        fact = VerifiedFact(user_id=user.id, fact_key=body.fact_key, value_enc=body.value)
        db.add(fact)
    fact.value_enc = body.value
    fact.label = body.label or applicant.LABELS.get(body.fact_key, body.fact_key.replace("_", " ").title())
    fact.is_sensitive = body.fact_key in SENSITIVE_FACTS
    audit.record(db, user_id=user.id, event_type="facts.updated", resource_type="verified_fact",
                 metadata={"key": body.fact_key})
    db.commit()
    return {"fact_key": fact.fact_key, "label": fact.label, "value": fact.value_enc, "is_sensitive": fact.is_sensitive,
            "verified_at": fact.verified_at}


@router.delete("/profile/facts/{fact_key}", response_model=Message)
def delete_fact(fact_key: str, db: DB, user: CurrentUser) -> Message:
    fact = db.scalar(select(VerifiedFact).where(VerifiedFact.user_id == user.id, VerifiedFact.fact_key == fact_key))
    if fact is None:
        raise NotFoundError("Fact not found")
    db.delete(fact)
    db.commit()
    return Message(message="Deleted")


def _cv_suggestions(db: DB, user: CurrentUser) -> dict[str, str]:
    from app.applications.assets import read_asset_text
    from app.applications.policy import _default_resume

    resume = _default_resume(db, user, None)
    return applicant.extract_from_cv(read_asset_text(resume)) if resume else {}


def _applicant(db: DB, user: CurrentUser) -> dict[str, Any]:
    facts = db.scalars(select(VerifiedFact).where(VerifiedFact.user_id == user.id)).all()
    return applicant.describe({f.fact_key: f.value_enc for f in facts}, _cv_suggestions(db, user))


@router.get("/profile/applicant", response_model=ApplicantOut)
def get_applicant(db: DB, user: CurrentUser) -> dict[str, Any]:
    """Applicant details used to fill every application package."""
    return _applicant(db, user)


@router.put("/profile/applicant", response_model=ApplicantOut)
def put_applicant(body: ApplicantIn, db: DB, user: CurrentUser) -> dict[str, Any]:
    existing = {f.fact_key: f for f in db.scalars(select(VerifiedFact).where(VerifiedFact.user_id == user.id))}
    changed: list[str] = []
    for key, value in body.values.items():
        fact = existing.get(key)
        if not value:
            if fact is not None:
                db.delete(fact)
                changed.append(key)
            continue
        if fact is None:
            fact = VerifiedFact(user_id=user.id, fact_key=key, value_enc=value)
            db.add(fact)
        elif fact.value_enc == value:
            continue
        fact.value_enc = value
        fact.label = applicant.LABELS[key]
        fact.is_sensitive = key in applicant.SENSITIVE
        changed.append(key)
    if changed:  # keys only — values are personal data and never logged
        audit.record(db, user_id=user.id, event_type="facts.updated", resource_type="verified_fact",
                     metadata={"keys": sorted(changed)})
    db.commit()
    return _applicant(db, user)
