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


def main() -> None:
    if get_settings().is_production:
        raise SystemExit("Refusing to seed a production database")
    from fastapi.testclient import TestClient

    from app.main import app

    email, password = "demo@example.com", "demo-password-123"
    with TestClient(app) as c:
        c.post("/api/v1/auth/register", json={"email": email, "password": password, "display_name": "Demo User",
                                              "timezone": "Africa/Lagos"})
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
