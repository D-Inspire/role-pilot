"""FastAPI dependencies: authentication and server-side authorization (SEC-005)."""

from __future__ import annotations

import uuid
from collections.abc import Iterator
from datetime import UTC, datetime
from typing import Annotated, TypeVar

import jwt
from fastapi import Depends, Header, Request
from sqlalchemy.orm import Session

from app.core.db import Base, get_db
from app.core.errors import AuthError, NotFoundError
from app.core.security import decode_token
from app.models.user import AuthSession, User

T = TypeVar("T", bound=Base)


def db_session() -> Iterator[Session]:
    yield from get_db()


DB = Annotated[Session, Depends(db_session)]


def current_user(request: Request, db: DB, authorization: Annotated[str | None, Header()] = None) -> User:
    token: str | None = None
    if authorization and authorization.lower().startswith("bearer "):
        token = authorization[7:].strip()
    if not token:
        raise AuthError("Authentication required")
    try:
        payload = decode_token(token, "access")
    except jwt.ExpiredSignatureError as exc:
        raise AuthError("Access token expired", code="token_expired") from exc
    except jwt.PyJWTError as exc:
        raise AuthError("Invalid access token") from exc
    try:
        user_id = uuid.UUID(payload["sub"])
        session_id = uuid.UUID(payload["sid"])
    except (KeyError, ValueError) as exc:
        raise AuthError("Invalid access token") from exc
    session = db.get(AuthSession, session_id)
    if session is None or session.revoked_at is not None or session.user_id != user_id:
        raise AuthError("Session revoked")
    if session.expires_at < datetime.now(UTC):
        raise AuthError("Session expired")
    user = db.get(User, user_id)
    if user is None or not user.is_active:
        raise AuthError("User inactive")
    request.state.user_id = user.id
    return user


CurrentUser = Annotated[User, Depends(current_user)]


def get_owned(db: Session, model: type[T], resource_id: uuid.UUID, user: User, owner_field: str = "user_id") -> T:
    """Load a resource and enforce ownership. Unowned resources are reported as 404 (no existence leak)."""
    obj = db.get(model, resource_id)
    if obj is None or getattr(obj, owner_field) != user.id:
        raise NotFoundError(f"{model.__name__} not found")
    return obj


def require_admin(user: CurrentUser) -> User:
    if not user.is_admin:
        from app.core.errors import PermissionDeniedError

        raise PermissionDeniedError("Administrator permission required")
    return user


AdminUser = Annotated[User, Depends(require_admin)]
