"""Operator commands for one user account, looked up by email.

Usage (from backend/, with the same DATABASE_URL the API uses):
  python scripts/manage_user.py show EMAIL
  python scripts/manage_user.py set-password EMAIL

Passwords are stored only as Argon2 hashes, so they can never be shown — only replaced.
The new password is read from a hidden prompt (never a CLI argument, so it stays out of shell history),
and every session of the user is signed out afterwards.
"""

from __future__ import annotations

import argparse
import getpass
import sys
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from sqlalchemy import func, select  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.core import audit  # noqa: E402
from app.core.db import session_factory  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.models.user import AuthSession, User  # noqa: E402


def _find(db: Session, email: str) -> User:
    user = db.scalar(select(User).where(func.lower(User.email) == email.lower()))
    if user is None:
        sys.exit(f"No user with email {email}")
    return user


def show(db: Session, email: str) -> None:
    user = _find(db, email)
    active = db.scalar(select(func.count()).select_from(AuthSession).where(
        AuthSession.user_id == user.id, AuthSession.revoked_at.is_(None),
        AuthSession.expires_at > datetime.now(UTC))) or 0
    for label, value in [("id", user.id), ("email", user.email), ("name", user.display_name),
                         ("active", user.is_active), ("admin", user.is_admin), ("timezone", user.timezone),
                         ("created", user.created_at), ("signed-in sessions", active)]:
        print(f"{label:>18}: {value}")


def set_password(db: Session, email: str) -> None:
    user = _find(db, email)
    new = getpass.getpass("New password (min 12 characters): ")
    if len(new) < 12:
        sys.exit("Password must be at least 12 characters")
    if getpass.getpass("Repeat new password: ") != new:
        sys.exit("Passwords don't match")
    user.password_hash = hash_password(new)
    now = datetime.now(UTC)
    for sess in db.scalars(select(AuthSession).where(AuthSession.user_id == user.id, AuthSession.revoked_at.is_(None))):
        sess.revoked_at = now
    audit.record(db, user_id=user.id, event_type="auth.password_set_by_operator", resource_type="user",
                 resource_id=user.id)
    db.commit()
    print(f"Password updated for {user.email}; all their sessions were signed out.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=["show", "set-password"])
    parser.add_argument("email")
    args = parser.parse_args()
    with session_factory()() as db:
        (show if args.command == "show" else set_password)(db, args.email)


if __name__ == "__main__":
    main()
