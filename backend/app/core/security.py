"""Password hashing and JWT access-tokens for HTTP authentication."""

import time
from datetime import UTC, datetime, timedelta

import bcrypt
import jwt

from app.core.config import get_settings

settings = get_settings()

# --- Password hashing -------------------------------------------------------


def hash_password(plain: str) -> str:
    """Return a bcrypt hash of the plain password."""
    return bcrypt.hashpw(plain.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(plain: str, hashed: str) -> bool:
    """Check a plain password against a bcrypt hash."""
    return bcrypt.checkpw(plain.encode("utf-8"), hashed.encode("utf-8"))


# --- JWT access tokens ------------------------------------------------------

ACCESS_TOKEN_EXPIRE_SECONDS = 60 * 60 * 24  # 24h


def create_access_token(subject: str, expires_delta: timedelta | None = None) -> str:
    """Create a JWT access token for a user identifier (e.g. user email or id)."""
    expires = (
        datetime.now(UTC) + (expires_delta or timedelta(seconds=ACCESS_TOKEN_EXPIRE_SECONDS))
    ).timestamp()
    payload = {"sub": subject, "iat": int(time.time()), "exp": expires}
    token = jwt.encode(
        payload,
        settings.secret_key if hasattr(settings, "secret_key") else "knowledge-studio-dev-secret",
        algorithm="HS256",
    )
    return token


def decode_access_token(token: str) -> dict | None:
    """Verify and decode a JWT access token; return payload or None if invalid."""
    _secret = "knowledge-studio-dev-secret"
    try:
        payload = jwt.decode(
            token,
            _secret,
            algorithms=["HS256"],
        )
        return payload
    except Exception:
        return None
