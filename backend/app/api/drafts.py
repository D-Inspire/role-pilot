"""Content Studio + approvals (Modules E & F)."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, Header, Query
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse
from sqlalchemy import select

from app.content import generation, service
from app.content.platform_adapters import character_count
from app.core import audit, idempotency, ratelimit
from app.core.deps import DB, CurrentUser, get_owned
from app.core.errors import PolicyViolation
from app.knowledge.profile_service import approved_claims
from app.models.content import Approval, Draft, DraftRevision
from app.models.publishing import PublishingJob
from app.models.research import ResearchTopic
from app.models.user import User
from app.policy import approval_rules
from app.publishing import scheduler
from app.publishing.idempotency import job_key
from app.schemas.content import (
    ApprovalOut,
    ApproveIn,
    CancelIn,
    DraftCreateIn,
    DraftDetailOut,
    DraftOut,
    DraftPatchIn,
    FeedbackIn,
    ImagePickIn,
    ManualPublishIn,
    PublishingJobOut,
    RegenerateIn,
    RejectIn,
    ScheduleIn,
    ScheduleOut,
)

router = APIRouter(tags=["drafts"])


def _out(d: Draft) -> DraftOut:
    o = DraftOut.model_validate(d)
    o.character_count = character_count(d.platform, f"{d.hook}\n\n{d.content}" if d.platform != "x" else
                                        f"{d.hook}\n{d.content}", d.thread_parts or None)
    return o


def _detail(db: DB, d: Draft) -> DraftDetailOut:
    base = _out(d).model_dump()
    revisions = db.scalars(select(DraftRevision).where(DraftRevision.draft_id == d.id)
                           .order_by(DraftRevision.revision_number.desc())).all()
    approvals = db.scalars(select(Approval).where(Approval.draft_id == d.id).order_by(Approval.created_at.desc())).all()
    jobs = db.scalars(select(PublishingJob).where(PublishingJob.draft_id == d.id)
                      .order_by(PublishingJob.created_at.desc())).all()
    valid = approval_rules.valid_approval(db, d, None)
    return DraftDetailOut(**base, revisions=revisions, approvals=approvals, jobs=jobs,
                          valid_approval_id=valid.id if valid else None)


def _idem(db: DB, user: User, key: str | None, endpoint: str, body: Any, fn: Any) -> Any:
    rec = idempotency.lookup(db, user.id, key, endpoint, body)
    if rec:
        return JSONResponse(rec.response_body, status_code=rec.response_status)
    result = fn()
    payload = jsonable_encoder(result)
    idempotency.store(db, user.id, key, endpoint, body, 200, payload)
    db.commit()
    return result


@router.post("/drafts", response_model=list[DraftOut], status_code=201)
def create(body: DraftCreateIn, db: DB, user: CurrentUser) -> list[DraftOut]:
    return [_out(d) for d in service.create_drafts(db, user, body.topic_id, body.platforms, tone=body.tone,
                                                   length=body.length, reading_level=body.reading_level,
                                                   audience=body.audience, hook_variant=body.hook_variant)]


@router.get("/drafts", response_model=list[DraftOut])
def list_drafts(db: DB, user: CurrentUser, status: list[str] | None = Query(default=None),
                platform: str | None = None, limit: int = Query(default=100, le=500)) -> list[DraftOut]:
    stmt = select(Draft).where(Draft.user_id == user.id)
    if status:
        stmt = stmt.where(Draft.status.in_(status))
    if platform:
        stmt = stmt.where(Draft.platform == platform)
    return [_out(d) for d in db.scalars(stmt.order_by(Draft.updated_at.desc()).limit(limit))]


@router.get("/drafts/{draft_id}", response_model=DraftDetailOut)
def get_draft(draft_id: uuid.UUID, db: DB, user: CurrentUser) -> DraftDetailOut:
    return _detail(db, get_owned(db, Draft, draft_id, user))


@router.patch("/drafts/{draft_id}", response_model=DraftDetailOut)
def edit(draft_id: uuid.UUID, body: DraftPatchIn, db: DB, user: CurrentUser) -> DraftDetailOut:
    d = get_owned(db, Draft, draft_id, user)
    service.update_draft(db, user, d, hook=body.hook, content=body.content, thread_parts=body.thread_parts,
                         hashtags=body.hashtags, note=body.note)
    return _detail(db, d)


@router.post("/drafts/{draft_id}/regenerate", response_model=DraftDetailOut)
def regenerate(draft_id: uuid.UUID, body: RegenerateIn, db: DB, user: CurrentUser) -> DraftDetailOut:
    d = get_owned(db, Draft, draft_id, user)
    service.regenerate(db, user, d, body.feedback, body.hook_variant)
    return _detail(db, d)


@router.get("/drafts/{draft_id}/hooks")
def hooks(draft_id: uuid.UUID, db: DB, user: CurrentUser) -> dict[str, list[str]]:
    d = get_owned(db, Draft, draft_id, user)
    topic = db.get(ResearchTopic, d.topic_id) if d.topic_id else None
    if topic is None:
        return {"hooks": [d.hook]}
    return {"hooks": generation.hook_variants(topic, approved_claims(db, user), n=6)}


@router.post("/drafts/{draft_id}/submit-for-review", response_model=DraftOut)
def submit_for_review(draft_id: uuid.UUID, db: DB, user: CurrentUser) -> DraftOut:
    return _out(service.submit_for_review(db, user, get_owned(db, Draft, draft_id, user)))


@router.post("/drafts/{draft_id}/approve", response_model=ApprovalOut)
def approve(draft_id: uuid.UUID, body: ApproveIn, db: DB, user: CurrentUser,
            idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")) -> Any:
    d = get_owned(db, Draft, draft_id, user)

    def run() -> ApprovalOut:
        appr = approval_rules.approve(db, user, d, body.revision, body.connected_account_id, body.reason,
                                      body.acknowledge_risks)
        db.commit()
        return ApprovalOut.model_validate(appr)

    return _idem(db, user, idempotency_key, f"approve:{draft_id}", body.model_dump(mode="json"), run)


@router.post("/drafts/{draft_id}/reject", response_model=ApprovalOut)
def reject(draft_id: uuid.UUID, body: RejectIn, db: DB, user: CurrentUser) -> ApprovalOut:
    d = get_owned(db, Draft, draft_id, user)
    appr = approval_rules.reject(db, user, d, body.reason)
    db.commit()
    return ApprovalOut.model_validate(appr)


@router.post("/drafts/{draft_id}/schedule", response_model=ScheduleOut)
def schedule(draft_id: uuid.UUID, body: ScheduleIn, db: DB, user: CurrentUser,
             idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")) -> Any:
    d = get_owned(db, Draft, draft_id, user)

    def run() -> ScheduleOut:
        res = scheduler.schedule(db, user, d, body.connected_account_id, body.scheduled_at)
        db.refresh(res["job"])
        return ScheduleOut(job=PublishingJobOut.model_validate(res["job"]), warnings=res["warnings"])

    return _idem(db, user, idempotency_key, f"schedule:{draft_id}", body.model_dump(mode="json"), run)


@router.post("/drafts/{draft_id}/cancel")
def cancel(draft_id: uuid.UUID, body: CancelIn, db: DB, user: CurrentUser) -> dict[str, Any]:
    return scheduler.cancel(db, user, get_owned(db, Draft, draft_id, user), body.scope)


@router.post("/drafts/{draft_id}/feedback")
def feedback(draft_id: uuid.UUID, body: FeedbackIn, db: DB, user: CurrentUser) -> dict[str, Any]:
    ev = service.add_feedback(db, user, get_owned(db, Draft, draft_id, user), body.rating, body.label, body.comment)
    return {"id": str(ev.id), "recorded": True,
            "note": "Feedback tunes topic ranking and defaults only; it never changes publishing policy."}


@router.get("/drafts/{draft_id}/image/options")
def image_options(draft_id: uuid.UUID, db: DB, user: CurrentUser,
                  q: str | None = Query(default=None, max_length=100)) -> dict[str, Any]:
    """Real, openly licensed photos to choose from (never AI-generated). Defaults to the draft's topic."""
    ratelimit.check(f"image-search:{user.id}", 20, 60)
    return service.image_options(get_owned(db, Draft, draft_id, user), q)


@router.put("/drafts/{draft_id}/image", response_model=DraftDetailOut)
def set_image(draft_id: uuid.UUID, body: ImagePickIn, db: DB, user: CurrentUser) -> DraftDetailOut:
    """Attach a photo picked from the options. A changed photo needs a fresh approval."""
    d = get_owned(db, Draft, draft_id, user)
    service.set_image(db, user, d, body.provider, body.id)
    return _detail(db, d)


@router.delete("/drafts/{draft_id}/image", response_model=DraftDetailOut)
def remove_image(draft_id: uuid.UUID, db: DB, user: CurrentUser) -> DraftDetailOut:
    d = get_owned(db, Draft, draft_id, user)
    service.remove_image(db, user, d)
    return _detail(db, d)


@router.get("/drafts/{draft_id}/manual-copy")
def manual_copy(draft_id: uuid.UUID, db: DB, user: CurrentUser) -> dict[str, Any]:
    return service.manual_copy(get_owned(db, Draft, draft_id, user))


@router.post("/drafts/{draft_id}/mark-published", response_model=PublishingJobOut)
def mark_published(draft_id: uuid.UUID, body: ManualPublishIn, db: DB, user: CurrentUser) -> PublishingJob:
    """Manual-copy fallback: record that the user posted the approved text themselves."""
    d = get_owned(db, Draft, draft_id, user)
    if approval_rules.valid_approval(db, d, None) is None:
        raise PolicyViolation("Approve this revision before marking it published", code="approval_required")
    if body.external_url and not body.external_url.startswith("https://"):
        raise PolicyViolation("external_url must be https")
    key = job_key(d.id, None, d.content_hash)
    job = db.scalar(select(PublishingJob).where(PublishingJob.idempotency_key == key))
    if job is None:
        job = PublishingJob(user_id=user.id, draft_id=d.id, platform=d.platform, trigger="manual", idempotency_key=key,
                            content_hash=d.content_hash, revision_number=d.revision_number)
        db.add(job)
    job.status, job.external_url, job.published_at = "published", body.external_url, datetime.now(UTC)
    job.external_post_id = "manual"
    d.status, d.manually_published = "published", True
    audit.record(db, user_id=user.id, event_type="publishing.manual_published", resource_type="draft",
                 resource_id=d.id, metadata={"url": body.external_url})
    db.commit()
    return job


@router.get("/approvals/queue")
def approval_queue(db: DB, user: CurrentUser) -> dict[str, Any]:
    """Unified review queue (web + mobile): drafts awaiting approval and applications ready for review."""
    from app.models.applications import Application
    from app.models.jobs import JobListing

    drafts = db.scalars(select(Draft).where(Draft.user_id == user.id, Draft.status == "needs_review")
                        .order_by(Draft.created_at)).all()
    apps = db.execute(select(Application, JobListing).join(JobListing, JobListing.id == Application.job_listing_id)
                      .where(Application.user_id == user.id, Application.state.in_(("ready_for_review",
                                                                                    "needs_user_action")))).all()
    return {"drafts": [_out(d) for d in drafts],
            "applications": [{"id": str(a.id), "state": a.state, "job_ref": f"J-{li.ref_number}", "title": li.title,
                              "employer": li.employer_name, "destination_domain": a.destination_domain,
                              "updated_at": a.updated_at} for a, li in apps]}
