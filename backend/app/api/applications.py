"""Applications API: package review, confirmation challenge, confirm-submit, manual handoff,
cancellation and reconciliation (§B.6, §B.9). Also CV/asset storage (JOB-025)."""

from __future__ import annotations

import uuid
from typing import Any

from fastapi import APIRouter, File, Header, Query, UploadFile
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse, Response
from sqlalchemy import select

from app.applications import assets, documents, policy
from app.core import idempotency, ratelimit
from app.core.deps import DB, CurrentUser, get_owned
from app.core.errors import PayloadTooLarge
from app.models.applications import Application, ApplicationAsset, ApplicationEvent
from app.models.jobs import JobListing
from app.schemas.jobs import (
    ApplicationDetailOut,
    ApplicationOut,
    AssetOut,
    ConfirmSubmitIn,
    JobListingOut,
    MarkSubmittedIn,
    PackageOut,
    PackagePatchIn,
    RecipientIn,
    RecipientInfoOut,
)
from app.schemas.mail import EmailOutcomeIn, EmailPreviewOut

router = APIRouter(tags=["applications"])


def _detail(db: DB, app: Application) -> ApplicationDetailOut:
    pkg = policy.current_package(db, app)
    events = db.scalars(select(ApplicationEvent).where(ApplicationEvent.application_id == app.id)
                        .order_by(ApplicationEvent.created_at.desc()).limit(100)).all()
    listing = db.get(JobListing, app.job_listing_id)
    return ApplicationDetailOut(**ApplicationOut.model_validate(app).model_dump(),
                                package=PackageOut.model_validate(pkg) if pkg else None, events=events,
                                listing=JobListingOut.model_validate(listing) if listing else None)


@router.get("/applications", response_model=list[ApplicationOut])
def list_apps(db: DB, user: CurrentUser, state: str | None = None) -> list[Application]:
    stmt = select(Application).where(Application.user_id == user.id)
    if state:
        stmt = stmt.where(Application.state == state)
    return list(db.scalars(stmt.order_by(Application.updated_at.desc())))


@router.get("/applications/{application_id}", response_model=ApplicationDetailOut)
def get_app(application_id: uuid.UUID, db: DB, user: CurrentUser) -> ApplicationDetailOut:
    return _detail(db, get_owned(db, Application, application_id, user))


@router.patch("/applications/{application_id}/package", response_model=ApplicationDetailOut)
def patch_package(application_id: uuid.UUID, body: PackagePatchIn, db: DB, user: CurrentUser) -> ApplicationDetailOut:
    app = get_owned(db, Application, application_id, user)
    policy.revise(db, user, app, cover_letter_text=body.cover_letter_text, resume_text=body.resume_text,
                  answers=body.answers, instruction=body.instruction)
    return _detail(db, app)


@router.post("/applications/{application_id}/regenerate", response_model=ApplicationDetailOut)
def regenerate_package(application_id: uuid.UUID, db: DB, user: CurrentUser) -> ApplicationDetailOut:
    """Rebuild the package from the latest Applicant details and CV (never submits)."""
    ratelimit.check(f"regenerate:{user.id}", 30, 3600)
    app = get_owned(db, Application, application_id, user)
    policy.regenerate(db, user, app)
    return _detail(db, app)


@router.post("/applications/{application_id}/documents/{kind}/download-link")
def document_link(application_id: uuid.UUID, kind: str, db: DB, user: CurrentUser) -> dict[str, Any]:
    """A 5-minute link to the current package's CV or cover letter as a PDF — for manual submission."""
    if kind not in documents.KINDS:
        from app.core.errors import NotFoundError

        raise NotFoundError("Unknown document; use cv or cover_letter")
    ratelimit.check(f"doc_link:{user.id}", 60, 3600)
    app = get_owned(db, Application, application_id, user)
    pkg = policy.current_package(db, app)
    if pkg is None:
        from app.core.errors import NotFoundError

        raise NotFoundError("This application has no package yet")
    token = documents.download_token(str(pkg.id), str(user.id), kind)
    return {"url": f"/api/v1/application-documents/download?token={token}", "expires_in": documents.LINK_TTL_SECONDS,
            "revision": pkg.revision}


@router.get("/application-documents/download", include_in_schema=False)
def document_download(token: str, db: DB) -> Response:
    name, data = documents.resolve(db, token)
    return Response(content=data, media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="{name}"',
                             "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"})


@router.get("/applications/{application_id}/recipient-candidates", response_model=RecipientInfoOut)
def recipient_candidates(application_id: uuid.UUID, db: DB, user: CurrentUser) -> dict[str, Any]:
    """Email addresses found in the job (pattern matching only, never chosen by AI) and the current recipient."""
    from app.applications import recipient

    return recipient.info(db, get_owned(db, Application, application_id, user))


@router.patch("/applications/{application_id}/email", response_model=RecipientInfoOut)
def set_recipient(application_id: uuid.UUID, body: RecipientIn, db: DB, user: CurrentUser,
                  idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")) -> Any:
    """Choose who the application will be emailed to. Sends nothing; invalidates any pending confirmation."""
    from app.applications import recipient

    ratelimit.check(f"recipient:{user.id}", 60, 3600)
    app = get_owned(db, Application, application_id, user)
    endpoint = f"set_recipient:{application_id}"
    payload = body.model_dump(mode="json")
    rec = idempotency.lookup(db, user.id, idempotency_key, endpoint, payload)
    if rec:
        return JSONResponse(rec.response_body, status_code=rec.response_status)
    if "email_subject" in body.model_fields_set:
        recipient.set_subject(db, user, app, body.email_subject)
    result = (recipient.set_recipient(db, user, app, body.recipient_email)
              if "recipient_email" in body.model_fields_set else recipient.info(db, app))
    idempotency.store(db, user.id, idempotency_key, endpoint, payload, 200, jsonable_encoder(result))
    db.commit()
    return result


@router.get("/applications/{application_id}/email-preview", response_model=EmailPreviewOut)
def email_preview(application_id: uuid.UUID, db: DB, user: CurrentUser) -> dict[str, Any]:
    """The exact email that would be sent (From, To, subject, body, attachment), or why email isn't available."""
    from app.applications import email_submission

    return email_submission.preview(db, user, get_owned(db, Application, application_id, user))


@router.post("/applications/{application_id}/email-outcome", response_model=ApplicationOut)
def email_outcome(application_id: uuid.UUID, body: EmailOutcomeIn, db: DB, user: CurrentUser) -> Application:
    """After an unclear send: the user checked their Sent folder and reports whether the email is there."""
    from app.applications import email_submission

    return email_submission.report_outcome(db, user, get_owned(db, Application, application_id, user), body.sent)


@router.post("/applications/{application_id}/request-confirmation")
def request_confirmation(application_id: uuid.UUID, db: DB, user: CurrentUser) -> dict[str, Any]:
    ratelimit.check(f"confirm_req:{user.id}", 30, 3600)
    return policy.request_confirmation(db, user, get_owned(db, Application, application_id, user))


@router.post("/applications/{application_id}/confirm-submit")
def confirm_submit(application_id: uuid.UUID, body: ConfirmSubmitIn, db: DB, user: CurrentUser,
                   idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")) -> Any:
    app = get_owned(db, Application, application_id, user)
    endpoint = f"confirm_submit:{application_id}"
    payload = body.model_dump(mode="json")
    rec = idempotency.lookup(db, user.id, idempotency_key, endpoint, payload)
    if rec:
        return JSONResponse(rec.response_body, status_code=rec.response_status)
    result = policy.confirm_submit(db, user, app, confirmation_id=body.confirmation_id, challenge=body.challenge,
                                   job_id=body.job_id, package_hash=body.package_hash,
                                   destination_domain=body.destination_domain, attachments_hash=body.attachments_hash,
                                   acknowledge_warnings=body.acknowledge_warnings, actor="user")
    idempotency.store(db, user.id, idempotency_key, endpoint, payload, 200, jsonable_encoder(result))
    db.commit()
    return result


@router.post("/applications/{application_id}/mark-submitted", response_model=ApplicationOut)
def mark_submitted(application_id: uuid.UUID, body: MarkSubmittedIn, db: DB, user: CurrentUser) -> Application:
    return policy.mark_submitted_manually(db, user, get_owned(db, Application, application_id, user), body.reference)


@router.post("/applications/{application_id}/cancel")
def cancel(application_id: uuid.UUID, db: DB, user: CurrentUser) -> dict[str, Any]:
    return policy.cancel(db, user, get_owned(db, Application, application_id, user))


@router.post("/applications/{application_id}/reconcile")
def reconcile(application_id: uuid.UUID, db: DB, user: CurrentUser) -> dict[str, Any]:
    return policy.reconcile(db, user, get_owned(db, Application, application_id, user))


@router.post("/applications/{application_id}/state", response_model=ApplicationOut)
def set_state(application_id: uuid.UUID, db: DB, user: CurrentUser,
              target: str = Query(pattern="^(rejected|archived|shortlisted)$")) -> Application:
    return policy.set_state(db, user, get_owned(db, Application, application_id, user), target)


# ---------------------------------------------------------------- assets ------------------------------
@router.get("/assets", response_model=list[AssetOut])
def list_assets(db: DB, user: CurrentUser) -> list[ApplicationAsset]:
    return list(db.scalars(select(ApplicationAsset).where(ApplicationAsset.user_id == user.id,
                                                          ApplicationAsset.deleted_at.is_(None))
                           .order_by(ApplicationAsset.created_at.desc())))


@router.post("/assets", response_model=AssetOut, status_code=201)
async def upload_asset(db: DB, user: CurrentUser, file: UploadFile = File(...),
                       asset_type: str = Query(default="resume", pattern="^(resume|portfolio|other)$"),
                       make_default: bool = True) -> ApplicationAsset:
    data = await file.read(assets.MAX_ASSET_BYTES + 1)
    if len(data) > assets.MAX_ASSET_BYTES:
        raise PayloadTooLarge("Files must be 5 MB or smaller")
    return assets.upload_asset(db, user, file.filename or "upload", data, asset_type, make_default)


@router.post("/assets/{asset_id}/download-link")
def download_link(asset_id: uuid.UUID, db: DB, user: CurrentUser) -> dict[str, Any]:
    a = get_owned(db, ApplicationAsset, asset_id, user)
    if a.deleted_at:
        from app.core.errors import NotFoundError

        raise NotFoundError("File not found")
    return {"token": assets.download_token(a), "expires_in": 300,
            "url": f"/api/v1/assets/download?token={assets.download_token(a)}"}


@router.get("/assets/download", include_in_schema=False)
def download(token: str, db: DB) -> Response:
    asset, data = assets.resolve_download(db, token)
    return Response(content=data, media_type=asset.mime_type,
                    headers={"Content-Disposition": f'attachment; filename="{asset.filename}"',
                             "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"})


@router.delete("/assets/{asset_id}")
def delete_asset(asset_id: uuid.UUID, db: DB, user: CurrentUser, confirm: bool = False) -> dict[str, Any]:
    if not confirm:
        from app.core.errors import ValidationFailed

        raise ValidationFailed("Deleting a file is permanent; repeat with confirm=true", code="confirm_required")
    return assets.delete_asset(db, user, get_owned(db, ApplicationAsset, asset_id, user))
