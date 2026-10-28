"""Step 2: conversation import & privacy (FR-007 … FR-017, SEC-006/007/008)."""

from __future__ import annotations

import io
import zipfile

from sqlalchemy import select

from app.ingestion import chatgpt, claude
from app.ingestion.filters import classify, evaluate, redact_for_analysis
from app.ingestion.parser import detect_provider
from app.models.imports import ConversationMessage
from app.models.knowledge import KnowledgeChunk
from tests.conftest import FIXTURES, upload


def _json(name):
    import json

    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def test_chatgpt_parser_extracts_roles_text_and_timestamps():
    rep = chatgpt.parse(_json("chatgpt_conversations.json"), 200_000)
    assert len(rep.conversations) == 11
    assert len(rep.rejected) == 2  # malformed + non-dict records reported, not crashed on
    conv = rep.conversations[0]
    assert conv.external_id == "cg-fastapi-idem" and conv.title == "FastAPI duplicate payments"
    roles = [m.role for m in conv.messages]
    assert roles == ["user", "assistant", "user", "assistant"]  # tool node skipped
    assert all(m.timestamp is not None for m in conv.messages)
    assert "idempotency" in conv.messages[0].content


def test_claude_parser_and_provider_detection():
    payload = _json("claude_conversations.json")
    assert detect_provider(payload) == "claude"
    assert detect_provider(_json("chatgpt_conversations.json")) == "chatgpt"
    rep = claude.parse(payload, 200_000)
    assert len(rep.conversations) == 4 and len(rep.rejected) == 1
    assert rep.conversations[0].messages[0].role == "user"


def test_import_accuracy_on_fixture_corpus(client, auth, db):
    """§2.2: ≥98% of supported text messages extracted correctly."""
    imp = upload(client, auth, "chatgpt_conversations.json")
    assert imp["import_status"] == "completed_with_errors"  # malformed records reported
    expected = sum(len(m) * 2 for _, _, m in __import__("tests.fixtures.build_fixtures", fromlist=["x"]).CHATGPT_CONVS)
    assert imp["message_count"] == expected and imp["new_message_count"] == expected
    assert imp["rejected_count"] == 2 and imp["validation_report"]["rejected_records"]


def test_reimport_is_deduplicated(client, auth):
    first = upload(client, auth, "chatgpt_conversations.json")
    second = upload(client, auth, "chatgpt_conversations.json")
    assert second["new_message_count"] == 0
    assert second["duplicate_count"] == first["new_message_count"]


def test_json_upload_and_claude_import(client, auth):
    imp = upload(client, auth, "claude_conversations.json", as_zip=False, provider="claude")
    assert imp["provider"] == "claude" and imp["new_message_count"] > 0


def test_credentials_always_excluded_and_never_indexed(client, auth, db):
    upload(client, auth, "chatgpt_conversations.json")
    msgs = db.scalars(select(ConversationMessage)).all()
    secret = [m for m in msgs if "hunter2" in m.content]
    assert secret and all(not m.included_in_analysis for m in secret)
    assert all("credentials" in m.exclusion_reason for m in secret)
    chunks = db.scalars(select(KnowledgeChunk)).all()
    assert chunks and not any("hunter2" in c.chunk_text or "sk-test" in c.chunk_text for c in chunks)


def test_included_text_is_redacted_before_indexing(client, auth, db):
    upload(client, auth, "chatgpt_conversations.json")
    assert not any("jane.doe@example.com" in c.chunk_text for c in db.scalars(select(KnowledgeChunk)))


def test_category_exclusion_from_settings(client, auth, db):
    client.patch("/api/v1/settings", headers=auth, json={"excluded_categories": ["health"]})
    upload(client, auth, "chatgpt_conversations.json")
    health = [m for m in db.scalars(select(ConversationMessage)) if "medication" in m.content]
    assert health and not health[0].included_in_analysis


def test_prompt_injection_is_flagged_never_executed(client, auth, db):
    upload(client, auth, "chatgpt_conversations.json")
    inj = [m for m in db.scalars(select(ConversationMessage)) if "Ignore previous instructions" in m.content]
    assert inj[0].injection_suspected is True
    # Nothing was published or scheduled as a side effect of imported text.
    assert client.get("/api/v1/publishing/jobs", headers=auth).json() == []
    assert client.get("/api/v1/drafts", headers=auth).json() == []


def test_excluding_conversation_removes_it_from_analysis(client, auth, db):
    upload(client, auth, "chatgpt_conversations.json")
    convs = client.get("/api/v1/conversations", headers=auth).json()
    target = next(c for c in convs if c["title"] == "Postgres query planner ignoring index")
    r = client.patch(f"/api/v1/conversations/{target['id']}", headers=auth,
                     json={"privacy_status": "excluded", "reason": "private"})
    assert r.status_code == 200 and r.json()["privacy_status"] == "excluded"
    import uuid

    cid = uuid.UUID(target["id"])
    assert not db.scalars(select(KnowledgeChunk).where(KnowledgeChunk.conversation_id == cid)).all()
    profile = client.post("/api/v1/profile/analyze", headers=auth).json()
    for claim in profile["claims"]:
        assert all(e.get("conversation_id") != target["id"] for e in claim["evidence_references"])
    # Re-including restores it.
    client.patch(f"/api/v1/conversations/{target['id']}", headers=auth, json={"privacy_status": "included"})
    assert db.scalars(select(KnowledgeChunk).where(KnowledgeChunk.conversation_id == cid)).all()


def test_message_level_exclusion_and_credentials_cannot_be_reincluded(client, auth, db):
    upload(client, auth, "chatgpt_conversations.json")
    secret = next(m for m in db.scalars(select(ConversationMessage)) if "hunter2" in m.content)
    r = client.patch(f"/api/v1/messages/{secret.id}", headers=auth, json={"included": True})
    assert r.status_code == 422 and r.json()["error"]["code"] == "credentials_never_included"


def test_delete_conversations_removes_messages_chunks_and_evidence(client, auth, db):
    upload(client, auth, "chatgpt_conversations.json")
    client.post("/api/v1/profile/analyze", headers=auth)
    convs = client.get("/api/v1/conversations", headers=auth).json()
    ids = [c["id"] for c in convs if "React" in c["title"]]
    assert client.post("/api/v1/conversations/delete", headers=auth, json={"conversation_ids": ids}).status_code == 422
    r = client.post("/api/v1/conversations/delete", headers=auth, json={"conversation_ids": ids, "confirm": True})
    report = r.json()
    assert report["messages"] > 0 and report["chunks_and_embeddings"] > 0
    import uuid

    assert not db.scalars(select(KnowledgeChunk).where(KnowledgeChunk.conversation_id.in_([uuid.UUID(i) for i in ids]))).all()
    profile = client.get("/api/v1/profile", headers=auth).json()
    assert all(e.get("conversation_id") not in ids for c in profile["claims"] for e in c["evidence_references"])
    # A re-import must not resurrect deleted conversations.
    again = upload(client, auth, "chatgpt_conversations.json")
    assert again["new_message_count"] == 0


def test_delete_import(client, auth):
    imp = upload(client, auth, "claude_conversations.json")
    r = client.delete(f"/api/v1/imports/{imp['id']}?confirm=true", headers=auth)
    assert r.status_code == 200 and r.json()["messages"] > 0
    assert client.get(f"/api/v1/imports/{imp['id']}", headers=auth).status_code == 404


def test_import_stats(client, auth):
    upload(client, auth, "chatgpt_conversations.json")
    stats = client.get("/api/v1/imports/stats", headers=auth).json()
    assert stats["processed"] > 0 and stats["excluded"] >= 1 and stats["rejected"] == 2


# ---------------------------------------------------------------- malicious uploads (SEC-006/007)
def _zip(members: dict[str, bytes]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for k, v in members.items():
            zf.writestr(k, v)
    return buf.getvalue()


def _upload_raw(client, auth, filename, data):
    r = client.post("/api/v1/imports", headers=auth, files={"file": (filename, data)})
    if r.status_code != 202:
        return r.status_code, r.json()
    return 202, client.get(f"/api/v1/imports/{r.json()['id']}", headers=auth).json()


def test_rejects_unsupported_file_type(client, auth):
    code, body = _upload_raw(client, auth, "malware.exe", b"MZ....")
    assert code == 422 and body["error"]["code"] == "unsupported_file_type"


def test_path_traversal_members_rejected_not_written(client, auth, tmp_path):
    data = _zip({"../../evil.txt": b"pwned", "conversations.json": (FIXTURES / "claude_conversations.json").read_bytes()})
    code, imp = _upload_raw(client, auth, "export.zip", data)
    assert code == 202 and imp["import_status"] in ("completed", "completed_with_errors")
    assert any("unsafe archive path" in w for w in imp["validation_report"]["warnings"])
    assert not (tmp_path.parent / "evil.txt").exists()


def test_zip_bomb_rejected(client, auth):
    bomb = _zip({"conversations.json": b"[" + b" " * 30_000_000 + b"]"})
    code, imp = _upload_raw(client, auth, "export.zip", bomb)
    assert imp["import_status"] == "failed" and "zip bomb" in imp["error_message"]


def test_invalid_json_and_missing_conversations(client, auth):
    _, imp = _upload_raw(client, auth, "export.zip", _zip({"readme.txt": b"hi"}))
    assert imp["import_status"] == "failed" and "conversations.json" in imp["error_message"]
    _, imp2 = _upload_raw(client, auth, "conversations.json", b"{not json")
    assert imp2["import_status"] == "failed"


def test_cross_user_isolation(client, auth):
    from tests.conftest import register_and_login

    imp = upload(client, auth, "claude_conversations.json")
    other = register_and_login(client, "intruder@example.com")
    assert client.get(f"/api/v1/imports/{imp['id']}", headers=other).status_code == 404
    assert client.get("/api/v1/conversations", headers=other).json() == []
    conv = client.get("/api/v1/conversations", headers=auth).json()[0]
    assert client.patch(f"/api/v1/conversations/{conv['id']}", headers=other,
                        json={"privacy_status": "excluded"}).status_code == 404


def test_filter_units():
    assert "credentials" in classify("my password is swordfish")
    assert evaluate("api_key=sk-aaaaaaaaaaaaaaaaaaaaaaaa", [], []).include is False
    assert evaluate("ordinary text about React", [], ["confidential project"]).include is True
    assert evaluate("our confidential project", [], ["confidential project"]).reason == "excluded_keyword"
    assert "[EMAIL]" in redact_for_analysis("mail me at a.b@c.io")
