"""Encrypted object storage for CVs and generated documents (§B.8 storage, JOB-025).

Blobs are encrypted with authenticated encryption before touching disk. Download access uses
short-lived signed tokens; deleting an asset destroys the blobs and revokes access immediately.
"""

from __future__ import annotations

import io
import re
import uuid
import zipfile
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import audit
from app.core.config import get_settings
from app.core.errors import NotFoundError, PayloadTooLarge, ValidationFailed
from app.core.security import create_signed_token, decode_token, sha256_hex, storage_encryptor
from app.core.text import detect_injection, strip_html
from app.models.applications import ApplicationAsset
from app.models.user import User

MAX_ASSET_BYTES = 5 * 1024 * 1024
ALLOWED = {".pdf": "application/pdf", ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
           ".txt": "text/plain", ".md": "text/markdown"}


class EncryptedStorage:
    def __init__(self, root: str | None = None) -> None:
        self.root = Path(root or get_settings().storage_dir) / "assets"
        self.root.mkdir(parents=True, exist_ok=True)

    def put(self, data: bytes) -> str:
        key = uuid.uuid4().hex
        (self.root / key).write_bytes(storage_encryptor().encrypt(data))
        return key

    def get(self, key: str) -> bytes:
        if not re.fullmatch(r"[0-9a-f]{32}", key):
            raise NotFoundError("Invalid storage key")
        path = self.root / key
        if not path.exists():
            raise NotFoundError("Stored object not found")
        return storage_encryptor().decrypt(path.read_bytes())

    def delete(self, key: str | None) -> None:
        if key and re.fullmatch(r"[0-9a-f]{32}", key):
            (self.root / key).unlink(missing_ok=True)


def extract_text(filename: str, data: bytes) -> str:
    ext = Path(filename).suffix.lower()
    if ext in (".txt", ".md"):
        return data.decode("utf-8", errors="replace")
    if ext == ".pdf":
        from pypdf import PdfReader

        try:
            reader = PdfReader(io.BytesIO(data))
            return "\n".join((page.extract_text() or "") for page in reader.pages[:30])
        except Exception as exc:
            raise ValidationFailed("Could not read the PDF", code="invalid_pdf") from exc
    if ext == ".docx":
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as zf:
                info = zf.getinfo("word/document.xml")
                if info.file_size > 20 * 1024 * 1024:
                    raise ValidationFailed("Document is too large", code="invalid_docx")
                xml = zf.read(info).decode("utf-8", errors="replace")
        except (zipfile.BadZipFile, KeyError) as exc:
            raise ValidationFailed("Could not read the DOCX file", code="invalid_docx") from exc
        xml = re.sub(r"</w:p>", "\n", xml)
        return strip_html(xml)
    raise ValidationFailed("Unsupported file type", code="unsupported_file_type")


def upload_asset(db: Session, user: User, filename: str, data: bytes, asset_type: str = "resume",
                 make_default: bool = True) -> ApplicationAsset:
    name = Path(filename or "upload").name[:255]
    ext = Path(name).suffix.lower()
    if ext not in ALLOWED:
        raise ValidationFailed("Upload a .pdf, .docx, .txt or .md file", code="unsupported_file_type")
    if len(data) > MAX_ASSET_BYTES:
        raise PayloadTooLarge("Files must be 5 MB or smaller")
    if not data:
        raise ValidationFailed("File is empty")
    text = extract_text(name, data)
    storage = EncryptedStorage()
    ref = storage.put(data)
    text_ref = storage.put(text.encode())
    if asset_type == "resume" and make_default:
        for a in db.scalars(select(ApplicationAsset).where(ApplicationAsset.user_id == user.id,
                                                           ApplicationAsset.asset_type == "resume")):
            a.is_default_resume = False
    asset = ApplicationAsset(user_id=user.id, asset_type=asset_type, filename=name, mime_type=ALLOWED[ext],
                             size_bytes=len(data), storage_reference=ref, text_storage_reference=text_ref,
                             content_hash=sha256_hex(data), generated_or_uploaded="uploaded",
                             is_default_resume=asset_type == "resume" and make_default,
                             source_evidence_json={"chars": len(text),
                                                   "injection_suspected": bool(detect_injection(text))})
    db.add(asset)
    db.flush()
    audit.record(db, user_id=user.id, event_type="asset.uploaded", resource_type="application_asset",
                 resource_id=asset.id, metadata={"type": asset_type, "size": len(data)})
    db.commit()
    return asset


def read_asset_text(asset: ApplicationAsset) -> str:
    if asset.deleted_at or not asset.text_storage_reference:
        return ""
    try:
        return EncryptedStorage().get(asset.text_storage_reference).decode("utf-8", errors="replace")
    except NotFoundError:
        return ""


def delete_asset(db: Session, user: User, asset: ApplicationAsset) -> dict[str, object]:
    storage = EncryptedStorage()
    storage.delete(asset.storage_reference)
    storage.delete(asset.text_storage_reference)
    asset.deleted_at = datetime.now(UTC)
    asset.is_default_resume = False
    asset.text_storage_reference = None
    from app.applications.policy import invalidate_for_asset

    affected = invalidate_for_asset(db, user, asset)
    audit.record(db, user_id=user.id, event_type="asset.deleted", resource_type="application_asset",
                 resource_id=asset.id, metadata={"packages_affected": affected})
    db.commit()
    return {"deleted": True, "blobs_destroyed": 2, "packages_needing_review": affected,
            "note": "Download links stop working immediately. Encrypted backups expire per the retention policy."}


def download_token(asset: ApplicationAsset) -> str:
    return create_signed_token("asset_download", str(asset.id), 300, {"uid": str(asset.user_id)})


def resolve_download(db: Session, token: str) -> tuple[ApplicationAsset, bytes]:
    import jwt

    try:
        payload = decode_token(token, "asset_download")
    except jwt.PyJWTError as exc:
        raise NotFoundError("Download link expired or invalid") from exc
    asset = db.get(ApplicationAsset, uuid.UUID(payload["sub"]))
    if asset is None or asset.deleted_at or str(asset.user_id) != payload.get("uid"):
        raise NotFoundError("File not found")
    return asset, EncryptedStorage().get(asset.storage_reference)
