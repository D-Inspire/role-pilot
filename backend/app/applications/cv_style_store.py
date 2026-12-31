"""Where a CV's style comes from (CVD-007/008): the style frozen on the package's confirmation if there is one,
otherwise the user's default from Settings → CV design, otherwise the built-in default."""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.applications.cv_styles import safe, validate
from app.core import audit
from app.models.applications import ApplicationConfirmation, ApplicationPackage, CvStyleSettings


def user_style(db: Session, user_id: uuid.UUID) -> dict[str, Any]:
    rec = db.get(CvStyleSettings, user_id)
    return safe(rec.style if rec else None)


def is_custom(db: Session, user_id: uuid.UUID) -> bool:
    return db.get(CvStyleSettings, user_id) is not None


def save(db: Session, user_id: uuid.UUID, raw: dict[str, Any]) -> dict[str, Any]:
    style = validate(raw)
    rec = db.get(CvStyleSettings, user_id)
    if rec is None:
        db.add(CvStyleSettings(user_id=user_id, style=style))
    else:
        rec.style = style
    audit.record(db, user_id=user_id, event_type="cv_style.saved", resource_type="user", resource_id=user_id,
                 metadata={"template": style["template"], "font": style["font"], "palette": style["palette"]})
    db.commit()
    return style


def reset(db: Session, user_id: uuid.UUID) -> dict[str, Any]:
    rec = db.get(CvStyleSettings, user_id)
    if rec is not None:
        db.delete(rec)
        db.commit()
    return safe(None)


def style_for_package(db: Session, pkg: ApplicationPackage) -> dict[str, Any]:
    """A confirmed package keeps the style it was confirmed with; otherwise today's default applies."""
    conf = db.scalar(select(ApplicationConfirmation).where(
        ApplicationConfirmation.package_id == pkg.id, ApplicationConfirmation.used.is_(True),
        ApplicationConfirmation.cv_style_snapshot.is_not(None)).order_by(ApplicationConfirmation.requested_at.desc()))
    return safe(conf.cv_style_snapshot) if conf else user_style(db, pkg.user_id)
