"""API & Services page: external service status, live health checks and the activity log."""

from __future__ import annotations

from typing import Any, Literal

from fastapi import APIRouter, Query

from app.core import ratelimit
from app.core.deps import DB, CurrentUser
from app.system import services

router = APIRouter(prefix="/system", tags=["system"])


@router.get("/features")
def features(user: CurrentUser) -> dict[str, Any]:
    """Which v1.2 features this deployment has switched on, so clients can hide unfinished ones."""
    from app.core.config import get_settings

    s = get_settings()
    return {"link_import_v2": s.link_import_v2_enabled, "email_submission": s.email_submission_enabled}


@router.get("/services")
def list_services(db: DB, user: CurrentUser) -> dict[str, Any]:
    """Every external service RolePilot uses, from config and stored records. Never returns credentials."""
    return services.services_snapshot(db, user)


@router.post("/services/check")
def check_services(db: DB, user: CurrentUser) -> dict[str, Any]:
    """Run live, read-only health checks (no AI quota spent), store them, and return the refreshed snapshot."""
    ratelimit.check(f"services-check:{user.id}", 3, 60)
    services.run_checks(db, user)
    return services.services_snapshot(db, user)


@router.get("/activity")
def activity_log(db: DB, user: CurrentUser, kind: Literal["all", "ai", "events"] = "all",
                 limit: int = Query(default=50, ge=1, le=200)) -> dict[str, Any]:
    return {"items": services.activity(db, user, kind=kind, limit=limit)}
