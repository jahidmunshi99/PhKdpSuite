"""Password hashing and JWT session tokens for Stage 6's user accounts.

Password hashing uses bcrypt directly (not a wrapper library) -- it's the one well-reviewed,
dependency-light option with no abandoned-library risk. JWTs are signed with a single shared
HS256 secret (app.config.Settings.jwt_secret); that's enough for this project's size (one
backend process validating its own tokens) and avoids the extra operational weight of an
asymmetric keypair. Tokens carry only {"sub": <user id>, "exp": ...} -- no email or role, so a
change to a user's role/plan takes effect on their very next request rather than waiting for
their token to expire and be reissued.
"""
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt

from app.config import get_settings


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("ascii")


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("ascii"))
    except (ValueError, TypeError):
        # Malformed/legacy hash -- never raise out of a login attempt, just treat as no match.
        return False


def create_access_token(user_id: int) -> str:
    settings = get_settings()
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user_id),
        "iat": now,
        "exp": now + timedelta(minutes=settings.jwt_expires_minutes),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


class InvalidTokenError(Exception):
    """Raised for any token problem (expired, bad signature, malformed) -- callers map this to
    an HTTP 401 without needing to know which specific PyJWT exception it was."""


def decode_access_token(token: str) -> int:
    """Returns the user id encoded in a valid, unexpired access token, or raises
    InvalidTokenError."""
    settings = get_settings()
    try:
        payload = jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
        return int(payload["sub"])
    except (jwt.PyJWTError, KeyError, ValueError, TypeError) as exc:
        raise InvalidTokenError("Session expired or invalid -- please sign in again.") from exc
