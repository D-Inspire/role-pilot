"""Common parsed-conversation types and safe archive/JSON loading (SEC-006/007).

Safety properties:
* Only ``.zip`` and ``.json`` uploads are accepted; zip members are *read in memory*,
  never extracted to disk, so path traversal (``../``) cannot write files. Members with
  absolute or traversal paths are rejected anyway and reported.
* Member count, total uncompressed size and per-member compression ratio are bounded
  (zip-bomb protection).
* JSON is parsed with ``json.loads`` only — no pickle/yaml/eval (no unsafe deserialization).
"""

from __future__ import annotations

import io
import json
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


def load_export_json(filename: str, data: bytes) -> tuple[Any, list[str]]:
    """Return (conversations_json, warnings) from a .zip or .json upload."""
    s = get_settings()
    if len(data) > s.max_upload_mb * 1024 * 1024:
        raise PayloadTooLarge(f"Upload exceeds {s.max_upload_mb} MB limit")
    lower = filename.lower()
    warnings: list[str] = []
    if lower.endswith(".json"):
        return _parse_json(data), warnings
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
        target: zipfile.ZipInfo | None = None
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
            base = PurePosixPath(info.filename.replace("\\", "/")).name
            if base == "conversations.json":
                target = info
        if target is None:
            raise ValidationFailed("No conversations.json found in archive", code="missing_conversations_json")
        with zf.open(target) as fh:
            raw = fh.read(target.file_size + 1)
        if len(raw) > target.file_size:
            raise ValidationFailed("Archive member size mismatch", code="archive_corrupt")
        return _parse_json(raw), warnings


def _parse_json(raw: bytes) -> Any:
    try:
        return json.loads(raw.decode("utf-8-sig"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValidationFailed("conversations.json is not valid UTF-8 JSON", code="invalid_json") from exc


def detect_provider(payload: Any) -> str | None:
    if isinstance(payload, dict) and "conversations" in payload:
        payload = payload["conversations"]
    if not isinstance(payload, list) or not payload:
        return None
    sample = next((x for x in payload if isinstance(x, dict)), None)
    if sample is None:
        return None
    if "mapping" in sample:
        return "chatgpt"
    if "chat_messages" in sample or ("uuid" in sample and "name" in sample):
        return "claude"
    return None
