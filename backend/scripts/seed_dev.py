"""Seed a local development database with a demo user and the sample exports.

Usage (after `alembic upgrade head`): python scripts/seed_dev.py
Never run against production — refuses when ENVIRONMENT=production.
"""

from __future__ import annotations

import io
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.core.config import get_settings  # noqa: E402


def _mark_verified(email: str) -> None:
    from datetime import UTC, datetime

    from sqlalchemy import func, select

    from app.core.db import session_factory
    from app.models.user import User

    with session_factory()() as db:
        user = db.scalar(select(User).where(func.lower(User.email) == email))
        if user is not None and user.email_verified_at is None:
            user.email_verified_at = datetime.now(UTC)
            db.commit()


def main() -> None:
    if get_settings().is_production:
        raise SystemExit("Refusing to seed a production database")
    from fastapi.testclient import TestClient

    from app.main import app

    email, password = "demo@example.com", "demo-password-123"
    with TestClient(app) as c:
        c.post("/api/v1/auth/register", json={"email": email, "password": password, "display_name": "Demo User",
                                              "timezone": "Africa/Lagos"})
        _mark_verified(email)
        r = c.post("/api/v1/auth/login", json={"email": email, "password": password, "client": "mobile"})
        if r.status_code != 200:
            raise SystemExit(f"login failed: {r.text}")
        h = {"Authorization": f"Bearer {r.json()['access_token']}"}
        for name in ("chatgpt_conversations.json", "claude_conversations.json"):
            buf = io.BytesIO()
            with zipfile.ZipFile(buf, "w") as zf:
                zf.writestr("conversations.json", (ROOT / "tests" / "fixtures" / name).read_bytes())
            c.post("/api/v1/imports", headers=h, files={"file": ("export.zip", buf.getvalue())})
    print(f"Seeded. Sign in as {email} / {password}")


if __name__ == "__main__":
    main()
