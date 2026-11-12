"""Common parsed-conversation types and safe archive/JSON loading (SEC-006/007).

Safety properties:
* Only ``.zip``, ``.json`` and ``.jsonl`` uploads are accepted; zip members are *read in memory*,
  never extracted to disk, so path traversal (``../``) cannot write files. Members with
  absolute or traversal paths are rejected anyway and reported.
* Member count, total uncompressed size and per-member compression ratio are bounded
  (zip-bomb protection).
* JSON is parsed with ``json.loads`` only — no pickle/yaml/eval (no unsafe deserialization).
"""

from __future__ import annotations

import io
import json
import re
import zipfile
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import PurePosixPath
from typing import Any

from app.core.config import get_settings
from app.core.errors import PayloadTooLarge, ValidationFailed


@dataclass
class ParsedMessage:
    external_id: str
    role: str
    content: str
    timestamp: datetime | None


@dataclass
class ParsedConversation:
    external_id: str
    title: str
    created_at: datetime | None
    updated_at: datetime | None
    messages: list[ParsedMessage] = field(default_factory=list)


@dataclass
class ParseReport:
    provider: str
    conversations: list[ParsedConversation] = field(default_factory=list)
    rejected: list[dict[str, Any]] = field(default_factory=list)  # malformed records
    warnings: list[str] = field(default_factory=list)
    unsupported_members: list[str] = field(default_factory=list)


def to_datetime(value: Any) -> datetime | None:
    if value is None or value == "":
        return None
    try:
        if isinstance(value, int | float):
            return datetime.fromtimestamp(float(value), tz=UTC)
        if isinstance(value, str):
            v = value.strip().replace("Z", "+00:00")
            dt = datetime.fromisoformat(v)
            return dt if dt.tzinfo else dt.replace(tzinfo=UTC)
    except (ValueError, OverflowError, OSError):
        return None
    return None


def _is_unsafe_member(name: str) -> bool:
    p = PurePosixPath(name.replace("\\", "/"))
    return name.startswith(("/", "\\")) or ".." in p.parts or (len(name) > 1 and name[1] == ":")


EXPORT_EXTENSIONS = (".zip", ".json", ".jsonl")
# conversations.json (classic exports), conversations1.json / conversations-000.json / conversations_1.jsonl (split).
_CONVERSATION_MEMBER = re.compile(r"^conversations[\w.-]*\.jsonl?$", re.IGNORECASE)
MANIFEST_MESSAGE = (
    "This is Claude's export index (manifest), not your conversations. Open it, download the file listed as "
    "“conversations” (e.g. conversations-000.zip) from its export_url — links expire after 24 hours — and upload that zip.")


UPLOAD_CONVERSATIONS_HINT = ("Upload conversations.json (and, if you like, memories.json) from the same export folder, "
                             "or the zip that contains it, instead.")
# Other files in a Claude export, recognised by their field names so the user is told which file to pick.
_COMPANION_FILES: list[tuple[str, tuple[str, ...]]] = [
    ("your Claude account details (users.json)", ("email_address", "verified_phone_number")),
    ("a Claude project (projects*.json)", ("prompt_template", "is_starter_project")),
    ("your Claude sign-in history (login_history.json)", ("login_events",)),
]


def companion_file_kind(payload: Any) -> str | None:
    """Name the Claude export file this is, when it's one of the files that hold no conversations."""
    sample = payload[0] if isinstance(payload, list) and payload else payload
    if not isinstance(sample, dict):
        return None
    for label, fields in _COMPANION_FILES:
        if any(f in sample for f in fields):
            return label
    return None


def is_export_manifest(payload: Any) -> bool:
    """Claude's newer exports email a small JSON index whose ``data_files`` point at separate zips."""
    files = payload.get("data_files") if isinstance(payload, dict) else None
    return isinstance(files, list) and any(isinstance(f, dict) and "export_url" in f for f in files)


def load_export_json(filename: str, data: bytes) -> tuple[Any, list[str]]:
    """Return (conversations_json, warnings) from a .zip, .json or .jsonl upload.

    Zips may hold one ``conversations.json`` or a split export (``conversations-000.json``…, JSON or JSON Lines);
    split parts are merged into one list.
    """
    s = get_settings()
    if len(data) > s.max_upload_mb * 1024 * 1024:
        raise PayloadTooLarge(f"Upload exceeds {s.max_upload_mb} MB limit")
    lower = filename.lower()
    warnings: list[str] = []
    if lower.endswith((".json", ".jsonl")):
        payload = _parse_json(data)
        if is_export_manifest(payload):
            raise ValidationFailed(MANIFEST_MESSAGE, code="export_manifest")
        return payload, warnings
    if not lower.endswith(".zip"):
        raise ValidationFailed("Unsupported file type. Upload the .zip export or its conversations.json",
                               code="unsupported_file_type")
    try:
        zf = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile as exc:
        raise ValidationFailed("File is not a valid zip archive", code="invalid_archive") from exc
    with zf:
        infos = zf.infolist()
        if len(infos) > s.max_archive_members:
            raise ValidationFailed(f"Archive has too many files (>{s.max_archive_members})", code="archive_too_many")
        total = 0
        targets: list[zipfile.ZipInfo] = []
        names: list[str] = []
        for info in infos:
            if _is_unsafe_member(info.filename):
                warnings.append(f"Rejected unsafe archive path: {info.filename[:120]}")
                continue
            if info.is_dir():
                continue
            total += info.file_size
            if total > s.max_uncompressed_mb * 1024 * 1024:
                raise ValidationFailed("Archive uncompressed size exceeds limit", code="archive_too_large")
            if info.compress_size and info.file_size / max(info.compress_size, 1) > s.max_compression_ratio:
                raise ValidationFailed("Archive compression ratio is suspicious (possible zip bomb)",
                                       code="archive_bomb")
            path = PurePosixPath(info.filename.replace("\\", "/"))
            names.append(path.name)
            in_conv_dir = any(p.lower() == "conversations" for p in path.parts[:-1])
            if _CONVERSATION_MEMBER.match(path.name) or (in_conv_dir and path.suffix.lower() in (".json", ".jsonl")):
                targets.append(info)
        if not targets:
            found = ", ".join(sorted(set(names))[:10]) or "nothing"
            raise ValidationFailed(f"No conversations file found in the archive (it contains: {found}). Upload ChatGPT's "
                                   "export zip, or Claude's conversations zip (e.g. conversations-000.zip).",
                                   code="missing_conversations_json")
        merged: list[Any] = []
        for target in sorted(targets, key=lambda i: i.filename):
            with zf.open(target) as fh:
                raw = fh.read(target.file_size + 1)
            if len(raw) > target.file_size:
                raise ValidationFailed("Archive member size mismatch", code="archive_corrupt")
            part = _parse_json(raw)
            if is_export_manifest(part):
                continue
            if isinstance(part, dict) and isinstance(part.get("conversations"), list):
                part = part["conversations"]
            merged.extend(part if isinstance(part, list) else [part])
        return merged, warnings


def _parse_json(raw: bytes) -> Any:
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ValidationFailed("The export is not valid UTF-8 text", code="invalid_json") from exc
    try:
        return json.loads(text)
    except json.JSONDecodeError as exc:
        # JSON Lines: one conversation object per line.
        lines = [ln for ln in text.splitlines() if ln.strip()]
        try:
            items = [json.loads(ln) for ln in lines]
        except json.JSONDecodeError:
            raise ValidationFailed("The conversations file is not valid JSON", code="invalid_json") from exc
        if len(items) > 1 and all(isinstance(i, dict) for i in items):
            return items
        raise ValidationFailed("The conversations file is not valid JSON", code="invalid_json") from exc


def _unwrap(payload: Any) -> Any:
    if isinstance(payload, dict) and isinstance(payload.get("conversations"), list):
        return payload["conversations"]
    if isinstance(payload, dict) and any(k in payload for k in ("chat_messages", "mapping", "messages")):
        return [payload]  # a single conversation
    return payload


def detect_provider(payload: Any) -> str | None:
    payload = _unwrap(payload)
    if not isinstance(payload, list) or not payload:
        return None
    sample = next((x for x in payload if isinstance(x, dict)), None)
    if sample is None:
        return None
    if "mapping" in sample:
        return "chatgpt"
    if "chat_messages" in sample or ("uuid" in sample and "name" in sample):
        return "claude"
    msgs = sample.get("messages")
    if isinstance(msgs, list) and any(isinstance(m, dict) and ("sender" in m or "role" in m) for m in msgs):
        return "claude"
    return None


def describe_shape(payload: Any) -> str:
    """Field names only (never values) — lets an unrecognised export be diagnosed without exposing its content."""
    if isinstance(payload, dict):
        return "an object with fields: " + ", ".join(list(payload)[:12])
    if isinstance(payload, list):
        sample = next((x for x in payload if isinstance(x, dict)), None)
        if sample is None:
            return f"a list of {len(payload)} non-object items"
        return f"a list of {len(payload)} items with fields: " + ", ".join(list(sample)[:12])
    return f"a JSON {type(payload).__name__}"
