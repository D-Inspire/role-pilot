"""Milestone check (§24): import the sample ChatGPT + Claude exports, build a traceable profile, and
produce ten drafts for human review. Writes docs/samples/TEN_DRAFTS.md.

Runs fully offline against an in-memory database with the deterministic local writer.
Usage: python scripts/generate_sample_drafts.py
"""

from __future__ import annotations

import io
import os
import sys
import tempfile
import zipfile
from pathlib import Path

os.environ.update({"DATABASE_URL": "sqlite://", "CELERY_TASK_ALWAYS_EAGER": "true", "INTEGRATIONS_MODE": "sandbox",
                   "RESEARCH_PROVIDERS": "fixture", "AI_PROVIDER": os.environ.get("AI_PROVIDER", "local"),
                   "STORAGE_DIR": tempfile.mkdtemp(), "LOG_LEVEL": "WARNING", "ENVIRONMENT": "test",
                   "REQUIRE_EMAIL_VERIFICATION": "false"})
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from fastapi.testclient import TestClient  # noqa: E402

import app.models  # noqa: E402,F401
from app.core.db import Base, make_engine, set_engine  # noqa: E402

FIX = ROOT / "tests" / "fixtures"
OUT = ROOT.parent / "docs" / "samples" / "TEN_DRAFTS.md"


def _zip(name: str) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("conversations.json", (FIX / name).read_bytes())
    return buf.getvalue()


def main() -> None:
    engine = make_engine("sqlite://")
    Base.metadata.create_all(engine)
    set_engine(engine)
    from app.main import app

    with TestClient(app) as c:
        c.post("/api/v1/auth/register", json={"email": "demo@example.com", "password": "demo-password-123",
                                              "display_name": "Demo User", "timezone": "Africa/Lagos"})
        tok = c.post("/api/v1/auth/login", json={"email": "demo@example.com", "password": "demo-password-123",
                                                 "client": "mobile"}).json()["access_token"]
        h = {"Authorization": f"Bearer {tok}"}
        for name in ("chatgpt_conversations.json", "claude_conversations.json"):
            c.post("/api/v1/imports", headers=h, files={"file": ("export.zip", _zip(name))})
        profile = c.post("/api/v1/profile/analyze", headers=h).json()
        for p in profile["pillars"]:
            c.patch(f"/api/v1/profile/pillars/{p['id']}", headers=h, json={"action": "approve"})
        c.post("/api/v1/topics/discover", headers=h)
        topics = c.get("/api/v1/topics", headers=h).json()
        platforms = ["linkedin", "x", "facebook"]
        drafts = []
        for i, t in enumerate(topics[:10]):
            drafts += c.post("/api/v1/drafts", headers=h, json={"topic_id": t["id"],
                                                               "platforms": [platforms[i % 3]]}).json()
    lines = ["# Milestone: ten drafts for human review", "",
             "Generated offline from the synthetic sample exports in `backend/tests/fixtures/` with the "
             "deterministic local writer. Research sources are **labelled sample data** (not current news), "
             "so every draft is routed to human review.", "",
             "## Profile summary", "", profile["summary"] or "(none)", "",
             "| Claim | Type | Status | Confidence | Evidence |", "|---|---|---|---|---|"]
    for cl in profile["claims"]:
        lines.append(f"| {cl['subject']} | {cl['claim_type']} | {cl['verification_status']} | {cl['confidence']} | "
                     f"{len(cl['evidence_references'])} |")
    lines += ["", "## Drafts", ""]
    for i, d in enumerate(drafts, 1):
        failing = [r["check"] for r in d["verification_results"] if r["status"] in ("warn", "fail")]
        lines += [f"### {i}. {d['platform'].title()} — {d['category']}", "",
                  f"*Risk:* **{d['risk_level']}** · *Flags:* {', '.join(d['risk_flags']) or 'none'} · "
                  f"*Checks needing attention:* {', '.join(failing) or 'none'} · *Status:* {d['status']}", "",
                  "```text", d["hook"], "", d["content"], "```", ""]
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("\n".join(lines), encoding="utf-8", newline="\n")
    print(f"{len(drafts)} drafts written to {OUT}")


if __name__ == "__main__":
    main()
