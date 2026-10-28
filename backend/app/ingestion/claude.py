"""Parser for the official Claude data export (Settings → Privacy → Export data).

``conversations.json`` is a list of ``{uuid, name, created_at, updated_at, chat_messages:[
{uuid, sender: human|assistant, text, content:[{type:text,text}], created_at}]}``.
"""

from __future__ import annotations

from typing import Any

from app.ingestion.parser import ParsedConversation, ParsedMessage, ParseReport, to_datetime

ROLE_MAP = {"human": "user", "user": "user", "assistant": "assistant"}


def _text(msg: dict[str, Any]) -> str:
    blocks = msg.get("content")
    if isinstance(blocks, list):
        texts = [b.get("text", "") for b in blocks if isinstance(b, dict) and b.get("type") == "text"]
        joined = "\n".join(t for t in texts if isinstance(t, str) and t)
        if joined:
            return joined
    text = msg.get("text")
    return text if isinstance(text, str) else ""


def parse(payload: Any, max_chars: int) -> ParseReport:
    report = ParseReport(provider="claude")
    if isinstance(payload, dict) and "conversations" in payload:
        payload = payload["conversations"]
    if not isinstance(payload, list):
        report.rejected.append({"index": None, "reason": "top-level JSON is not a list"})
        return report
    for idx, conv in enumerate(payload):
        try:
            if not isinstance(conv, dict):
                raise ValueError("conversation is not an object")
            ext_id = str(conv.get("uuid") or "")
            if not ext_id:
                raise ValueError("missing uuid")
            raw_messages = conv.get("chat_messages")
            if not isinstance(raw_messages, list):
                raise ValueError("missing chat_messages")
            messages: list[ParsedMessage] = []
            for i, m in enumerate(raw_messages):
                if not isinstance(m, dict):
                    continue
                role = ROLE_MAP.get(str(m.get("sender", "")).lower())
                if not role:
                    continue
                text = _text(m)
                if not text.strip():
                    continue
                if len(text) > max_chars:
                    report.warnings.append(f"Truncated oversized message in conversation {ext_id[:40]}")
                    text = text[:max_chars]
                messages.append(
                    ParsedMessage(
                        external_id=str(m.get("uuid") or f"{ext_id}:{i}"),
                        role=role,
                        content=text,
                        timestamp=to_datetime(m.get("created_at")),
                    )
                )
            report.conversations.append(
                ParsedConversation(
                    external_id=ext_id,
                    title=str(conv.get("name") or "Untitled")[:500],
                    created_at=to_datetime(conv.get("created_at")),
                    updated_at=to_datetime(conv.get("updated_at")),
                    messages=messages,
                )
            )
        except (ValueError, TypeError, AttributeError) as exc:
            report.rejected.append({"index": idx, "reason": str(exc)[:200]})
    return report
