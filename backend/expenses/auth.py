"""Password hashing and JWTs.

Two kinds of token share one signing key and differ by scope:
- session tokens (web login) can chat and read expenses
- MCP tokens (pasted into an external LLM client) can only read expenses
"""

import hashlib
import hmac
import secrets
from datetime import UTC, datetime, timedelta

import jwt

from .config import Settings

ALGORITHM = "HS256"
SCOPE_READ = "expenses:read"
SCOPE_CHAT = "chat"


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    return f"{salt.hex()}${_scrypt(password, salt).hex()}"


def verify_password(password: str, stored: str) -> bool:
    salt, digest = stored.split("$")
    return hmac.compare_digest(_scrypt(password, bytes.fromhex(salt)), bytes.fromhex(digest))


def _scrypt(password: str, salt: bytes) -> bytes:
    return hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1)


def create_token(settings: Settings, user_id: int, scopes: list[str], ttl: timedelta) -> str:
    now = datetime.now(UTC)
    claims = {
        "sub": str(user_id),
        "iss": settings.jwt_issuer,
        "aud": settings.jwt_audience,
        "iat": now,
        "exp": now + ttl,
        "scope": " ".join(scopes),
    }
    return jwt.encode(claims, settings.jwt_secret, algorithm=ALGORITHM)


def create_session_token(settings: Settings, user_id: int) -> str:
    return create_token(
        settings, user_id, [SCOPE_READ, SCOPE_CHAT], timedelta(hours=settings.session_ttl_hours)
    )


def create_mcp_token(settings: Settings, user_id: int) -> str:
    return create_token(settings, user_id, [SCOPE_READ], timedelta(days=settings.mcp_token_ttl_days))


def decode_token(settings: Settings, token: str) -> dict:
    """Return the claims, or raise jwt.InvalidTokenError."""
    return jwt.decode(
        token,
        settings.jwt_secret,
        algorithms=[ALGORITHM],
        issuer=settings.jwt_issuer,
        audience=settings.jwt_audience,
        options={"require": ["exp", "sub"]},
    )
