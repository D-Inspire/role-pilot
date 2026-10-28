"""Parser for the official ChatGPT data export (Settings → Data controls → Export).

``conversations.json`` is a list of conversations; each has a ``mapping`` of node-id →
``{message, parent, children}``. The active branch is reconstructed by walking parents
from ``current_node``; when absent, nodes are ordered by ``create_time``.
"""

from __future__ import annotations

from typing import Any

from app.ingestion.parser import ParsedConversation, ParsedMessage, ParseReport, to_datetime

SUPPORTED_ROLES = {"user", "assistant"}


def _extract_text(content: Any) -> str | None:
    if not isinstance(content, dict):
        return None
    ctype = content.get("content_type")
    if ctype in ("text", "multimodal_text"):
        parts = content.get("parts") or []
        texts = [p for p in parts if isinstance(p, str)]
        texts += [p.get("text", "") for p in parts if isinstance(p, dict) and isinstance(p.get("text"), str)]
        joined = "\n".join(t for t in texts if t)
        return joined or None
    if ctype == "code" and isinstance(content.get("text"), str):
        return content["text"]
    return None  # tool outputs, images, browsing results etc. are not imported


def parse(payload: Any, max_chars: int) -> ParseReport:
    report = ParseReport(provider="chatgpt")
    if isinstance(payload, dict) and "conversations" in payload:
        payload = payload["conversations"]
    if not isinstance(payload, list):
        report.rejected.append({"index": None, "reason": "top-level JSON is not a list"})
        return report
    for idx, conv in enumerate(payload):
        try:
            if not isinstance(conv, dict) or not isinstance(conv.get("mapping"), dict):
                raise ValueError("missing mapping")
            ext_id = str(conv.get("conversation_id") or conv.get("id") or "")
            if not ext_id:
                raise ValueError("missing conversation id")
            mapping: dict[str, Any] = conv["mapping"]
            node_ids = _ordered_nodes(mapping, conv.get("current_node"))
            messages: list[ParsedMessage] = []
            for nid in node_ids:
                node = mapping.get(nid) or {}
                msg = node.get("message")
                if not isinstance(msg, dict):
                    continue
                role = ((msg.get("author") or {}).get("role")) or ""
                if role not in SUPPORTED_ROLES:
                    continue
                text = _extract_text(msg.get("content"))
                if not text or not text.strip():
                    continue
                if len(text) > max_chars:
                    report.warnings.append(f"Truncated oversized message in conversation {ext_id[:40]}")
                    text = text[:max_chars]
                messages.append(
                    ParsedMessage(
                        external_id=str(msg.get("id") or nid),
                        role=role,
                        content=text,
                        timestamp=to_datetime(msg.get("create_time")),
                    )
                )
            report.conversations.append(
                ParsedConversation(
                    external_id=ext_id,
                    title=str(conv.get("title") or "Untitled")[:500],
                    created_at=to_datetime(conv.get("create_time")),
                    updated_at=to_datetime(conv.get("update_time")),
                    messages=messages,
                )
            )
        except (ValueError, TypeError, AttributeError) as exc:
            report.rejected.append({"index": idx, "reason": str(exc)[:200]})
    return report


def _ordered_nodes(mapping: dict[str, Any], current: Any) -> list[str]:
    if isinstance(current, str) and current in mapping:
        chain: list[str] = []
        seen: set[str] = set()
        node_id: str | None = current
        while node_id and node_id in mapping and node_id not in seen:
            seen.add(node_id)
            chain.append(node_id)
            parent = mapping[node_id].get("parent")
            node_id = parent if isinstance(parent, str) else None
        return list(reversed(chain))

    def key(nid: str) -> float:
        msg = (mapping.get(nid) or {}).get("message") or {}
        ct = msg.get("create_time") if isinstance(msg, dict) else None
        return float(ct) if isinstance(ct, int | float) else 0.0

    return sorted(mapping.keys(), key=key)
