"""Password hashing, JWT access tokens, and authenticated encryption (SEC-002/005)."""

from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
from cryptography.fernet import Fernet, InvalidToken
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

from app.core.config import get_settings

_hasher = PasswordHasher()
JWT_ALGORITHM = "HS256"


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return _hasher.verify(password_hash, password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def create_access_token(user_id: uuid.UUID, session_id: uuid.UUID, extra: dict[str, Any] | None = None) -> str:
    settings = get_settings()
    now = datetime.now(UTC)
    payload: dict[str, Any] = {
        "sub": str(user_id),
        "sid": str(session_id),
        "type": "access",
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=settings.access_token_ttl_minutes)).timestamp()),
        "jti": uuid.uuid4().hex,
    }
    if extra:
        payload.update(extra)
    return jwt.encode(payload, settings.secret_key.get_secret_value(), algorithm=JWT_ALGORITHM)


def create_signed_token(purpose: str, subject: str, ttl_seconds: int, extra: dict[str, Any] | None = None) -> str:
    """Short-lived purpose-bound token (e.g. asset download URLs)."""
    settings = get_settings()
    now = datetime.now(UTC)
    payload: dict[str, Any] = {
        "sub": subject,
        "type": purpose,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(seconds=ttl_seconds)).timestamp()),
    }
    if extra:
        payload.update(extra)
    return jwt.encode(payload, settings.secret_key.get_secret_value(), algorithm=JWT_ALGORITHM)


def decode_token(token: str, expected_type: str) -> dict[str, Any]:
    settings = get_settings()
    payload = jwt.decode(token, settings.secret_key.get_secret_value(), algorithms=[JWT_ALGORITHM])
    if payload.get("type") != expected_type:
        raise jwt.InvalidTokenError("wrong token type")
    return payload


def new_refresh_token() -> str:
    return secrets.token_urlsafe(48)


def hash_token(token: str) -> str:
    """Refresh tokens / challenge secrets are stored only as keyed hashes."""
    key = get_settings().secret_key.get_secret_value().encode()
    return hmac.new(key, token.encode(), hashlib.sha256).hexdigest()


def sha256_hex(data: bytes | str) -> str:
    if isinstance(data, str):
        data = data.encode("utf-8")
    return hashlib.sha256(data).hexdigest()


def _derive_dev_key(label: bytes) -> bytes:
    """Development fallback only: derive a Fernet key from SECRET_KEY.

    Production startup refuses to run without dedicated keys (see Settings.validate_for_production).
    """
    secret = get_settings().secret_key.get_secret_value().encode()
    hkdf = HKDF(algorithm=hashes.SHA256(), length=32, salt=b"rolepilot-dev-salt", info=label)
    return base64.urlsafe_b64encode(hkdf.derive(secret))


class Encryptor:
    """Authenticated symmetric encryption (Fernet = AES-128-CBC + HMAC-SHA256)."""

    def __init__(self, key: bytes) -> None:
        self._fernet = Fernet(key)

    def encrypt(self, plaintext: bytes) -> bytes:
        return self._fernet.encrypt(plaintext)

    def decrypt(self, ciphertext: bytes) -> bytes:
        try:
            return self._fernet.decrypt(ciphertext)
        except InvalidToken as exc:  # tampered or wrong key
            raise ValueError("decryption failed") from exc

    def encrypt_str(self, plaintext: str) -> str:
        return self.encrypt(plaintext.encode()).decode()

    def decrypt_str(self, ciphertext: str) -> str:
        return self.decrypt(ciphertext.encode()).decode()


def token_encryptor() -> Encryptor:
    s = get_settings()
    key = s.token_encryption_key.get_secret_value().encode() if s.token_encryption_key else _derive_dev_key(b"tokens")
    return Encryptor(key)


def storage_encryptor() -> Encryptor:
    s = get_settings()
    key = (
        s.storage_encryption_key.get_secret_value().encode() if s.storage_encryption_key else _derive_dev_key(b"storage")
    )
    return Encryptor(key)
