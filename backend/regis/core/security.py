"""Security utilities: JWT tokens, password hashing, API keys."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

import jwt
from passlib.context import CryptContext

from regis.core.config import get_settings

settings = get_settings()

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto", bcrypt__rounds=settings.security.bcrypt_rounds)


def hash_password(password: str) -> str:
    """Hash a password."""
    return pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a password against its hash."""
    return pwd_context.verify(plain_password, hashed_password)


def create_access_token(subject: str, expires_delta: timedelta | None = None) -> str:
    """Create a JWT access token."""
    if expires_delta:
        expire = datetime.now(UTC) + expires_delta
    else:
        expire = datetime.now(UTC) + timedelta(minutes=settings.security.access_token_ttl_minutes)

    to_encode = {
        "sub": subject,
        "type": "access",
        "exp": expire,
        "iat": datetime.now(UTC),
    }

    return jwt.encode(
        to_encode,
        settings.security.secret_key,
        algorithm=settings.security.jwt_algorithm,
    )


def create_refresh_token(subject: str) -> str:
    """Create a JWT refresh token."""
    expire = datetime.now(UTC) + timedelta(days=settings.security.refresh_token_ttl_days)

    to_encode = {
        "sub": subject,
        "type": "refresh",
        "exp": expire,
        "iat": datetime.now(UTC),
    }

    return jwt.encode(
        to_encode,
        settings.security.secret_key,
        algorithm=settings.security.jwt_algorithm,
    )


def decode_token(token: str) -> dict[str, Any] | None:
    """Decode and validate a JWT token. Returns payload or None if invalid."""
    try:
        return jwt.decode(
            token,
            settings.security.secret_key,
            algorithms=[settings.security.jwt_algorithm],
        )
    except jwt.PyJWTError:
        return None


def generate_api_key() -> tuple[str, str]:
    """Generate a new API key and its hash. Returns (raw_key, key_hash)."""
    import secrets

    # Generate random part
    random_part = secrets.token_urlsafe(32)
    raw_key = f"{settings.security.api_key_prefix}{random_part}"
    key_hash = hash_api_key(raw_key)
    return raw_key, key_hash


def hash_api_key(api_key: str) -> str:
    """Hash an API key for storage."""
    import hashlib

    return hashlib.sha256(api_key.encode()).hexdigest()


def verify_api_key(api_key: str, key_hash: str) -> bool:
    """Verify an API key against its hash."""
    return hash_api_key(api_key) == key_hash


def hash_token(token: str) -> bytes:
    """Hash a session token for storage."""
    import hashlib
    return hashlib.sha256(token.encode()).digest()


def generate_session_token() -> str:
    """Generate a secure session token."""
    import secrets
    return secrets.token_urlsafe(32)


# TOTP/MFA helpers
def generate_totp_secret() -> bytes:
    """Generate a random TOTP secret (20 bytes = 160 bits)."""
    import secrets
    return secrets.token_bytes(20)


def totp_secret_to_base32(secret: bytes) -> str:
    """Convert TOTP secret to base32 for QR codes."""
    import base64
    return base64.b32encode(secret).decode().rstrip("=")


def generate_qr_code_uri(email: str, secret_base32: str, issuer: str = "REGIS") -> str:
    """Generate QR code URI for TOTP setup."""
    from urllib.parse import quote
    label = quote(f"{issuer}:{email}")
    return f"otpauth://totp/{label}?secret={secret_base32}&issuer={quote(issuer)}&algorithm=SHA1&digits=6&period=30"


def verify_totp_code(secret: bytes, code: str, window: int = 1) -> bool:
    """Verify a TOTP code with a time window."""
    import time
    import hmac
    import hashlib
    import struct

    try:
        code_int = int(code)
    except ValueError:
        return False

    if not (100000 <= code_int <= 999999):
        return False

    time_step = 30
    current_counter = int(time.time()) // time_step

    for offset in range(-window, window + 1):
        counter = current_counter + offset
        counter_bytes = struct.pack(">Q", counter)
        hmac_digest = hmac.new(secret, counter_bytes, hashlib.sha1).digest()
        offset_val = hmac_digest[-1] & 0x0F
        truncated = struct.unpack(">I", hmac_digest[offset_val : offset_val + 4])[0] & 0x7FFFFFFF
        totp_code = truncated % 1000000
        if totp_code == code_int:
            return True

    return False


def generate_backup_codes(count: int = 10, length: int = 8) -> list[str]:
    """Generate backup codes for MFA recovery."""
    import secrets
    import string
    alphabet = string.ascii_uppercase + string.digits
    codes = []
    for _ in range(count):
        code = "".join(secrets.choice(alphabet) for _ in range(length))
        codes.append(f"{code[:4]}-{code[4:]}")
    return codes


def hash_backup_code(code: str) -> str:
    """Hash a backup code for storage."""
    import hashlib
    normalized = code.replace("-", "").upper()
    return hashlib.sha256(normalized.encode()).hexdigest()


def verify_backup_code(code: str, code_hash: str) -> bool:
    """Verify a backup code against its hash."""
    return hash_backup_code(code) == code_hash