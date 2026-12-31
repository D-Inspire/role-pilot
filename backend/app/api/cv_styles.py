"""CV designer API (PRD v1.2 CVD-001…010): the catalogue, the user's default style, and real PDF previews.

Previews are served through a 5-minute signed link (the style is inside the signed token), so web can open them in
a new tab and mobile in the system browser without exposing the API token.
"""

from __future__ import annotations

import json
import uuid
from typing import Any

import jwt
from fastapi import APIRouter
from fastapi.responses import Response
from sqlalchemy import select

from app.applications import cv_style_store, documents
from app.applications.cv_styles import catalog, validate
from app.core import ratelimit
from app.core.deps import DB, CurrentUser
from app.core.errors import NotFoundError
from app.core.security import create_signed_token, decode_token
from app.models.applications import Application, ApplicationPackage
from app.models.user import User
from app.schemas.cv import CvCatalogOut, CvPreviewIn, CvStyleIn, CvStyleOut

router = APIRouter(tags=["cv"])
PREVIEW_PURPOSE = "cv_style_preview"
PREVIEW_TTL_SECONDS = 300

SAMPLE_CV = """# {name}
**Senior Software Engineer**
{email} · +234 800 000 0000 · Lagos, Nigeria
https://linkedin.com/in/example · https://github.com/example

## Professional Summary
Product-minded engineer who builds reliable web platforms and APIs, with a focus on clear code and calm releases.

## Core Skills
**Aligned with this role:** Python · FastAPI · PostgreSQL · React
**Additional:** Docker · TypeScript · CI/CD · Testing

## Selected Highlights
- Led the migration of a payments API to FastAPI with zero downtime.
- Introduced automated tests that caught regressions before every release.

## Professional Experience
### **Senior Engineer** · Example Ltd · 2021 – present
- Own the core API used by every product team.
- Mentor three engineers and run the weekly architecture review.
### **Software Engineer** · Sample Co · 2018 – 2021
- Built the customer dashboard in React and TypeScript.

## Education
- BSc Computer Science, University of Lagos, 2018

## Certifications
- AWS Certified Developer – Associate

## Languages
English (fluent), Yorùbá (native)
"""


def _sample(db: DB, user: User, application_id: uuid.UUID | None) -> tuple[str, str]:
    from app.applications.package_builder import load_facts

    facts = load_facts(db, user)
    name = facts.get("full_name") or user.display_name or "Ada Tester"
    pkg = None
    if application_id:
        app = db.get(Application, application_id)
        if app is None or app.user_id != user.id:
            raise NotFoundError("Application not found")
        pkg = db.get(ApplicationPackage, app.package_id) if app.package_id else None
    else:
        pkg = db.scalar(select(ApplicationPackage).where(ApplicationPackage.user_id == user.id)
                        .order_by(ApplicationPackage.created_at.desc()).limit(1))
    if pkg is not None:
        return pkg.resume_text, name
    return SAMPLE_CV.format(name=name, email=facts.get("email") or user.email), name


@router.get("/cv-styles/catalog", response_model=CvCatalogOut)
def get_catalog(user: CurrentUser) -> dict[str, Any]:
    return catalog()


@router.get("/me/cv-style", response_model=CvStyleOut)
def get_style(db: DB, user: CurrentUser) -> dict[str, Any]:
    return {"style": cv_style_store.user_style(db, user.id), "is_default": not cv_style_store.is_custom(db, user.id)}


@router.put("/me/cv-style", response_model=CvStyleOut)
def put_style(body: CvStyleIn, db: DB, user: CurrentUser) -> dict[str, Any]:
    """Saved as the default for every CV (downloads and email attachments). Confirmed packages keep their style."""
    return {"style": cv_style_store.save(db, user.id, body.model_dump()), "is_default": False}


@router.delete("/me/cv-style", response_model=CvStyleOut)
def reset_style(db: DB, user: CurrentUser) -> dict[str, Any]:
    return {"style": cv_style_store.reset(db, user.id), "is_default": True}


@router.post("/cv-styles/preview-link")
def preview_link(body: CvPreviewIn, db: DB, user: CurrentUser) -> dict[str, Any]:
    """A short-lived link to a real PDF of a style (unsaved edits included) applied to your latest CV or a sample."""
    ratelimit.check(f"cv_preview:{user.id}", 60, 600)
    style = validate(body.style.model_dump()) if body.style else cv_style_store.user_style(db, user.id)
    if body.application_id:
        _sample(db, user, body.application_id)  # ownership check now, not at download time
    extra = {"uid": str(user.id), "style": json.dumps(style, separators=(",", ":")),
             "app": str(body.application_id) if body.application_id else ""}
    token = create_signed_token(PREVIEW_PURPOSE, str(user.id), PREVIEW_TTL_SECONDS, extra)
    return {"url": f"/api/v1/cv-styles/preview?token={token}", "expires_in": PREVIEW_TTL_SECONDS}


@router.get("/cv-styles/preview", include_in_schema=False)
def preview(token: str, db: DB) -> Response:
    try:
        payload = decode_token(token, PREVIEW_PURPOSE)
        user = db.get(User, uuid.UUID(str(payload["uid"])))
        style = validate(json.loads(str(payload["style"])))
        app_id = uuid.UUID(payload["app"]) if payload.get("app") else None
    except (jwt.PyJWTError, KeyError, ValueError) as exc:
        raise NotFoundError("Preview link expired or invalid") from exc
    if user is None:
        raise NotFoundError("Preview link expired or invalid")
    markdown, name = _sample(db, user, app_id)
    data = documents.render_cv(markdown, name=name, style=style)
    return Response(content=data, media_type="application/pdf",
                    headers={"Content-Disposition": 'inline; filename="CV-preview.pdf"', "Cache-Control": "no-store",
                             "X-Content-Type-Options": "nosniff"})
