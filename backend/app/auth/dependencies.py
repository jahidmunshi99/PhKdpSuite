"""FastAPI dependencies that resolve the logged-in user from a request.

The frontend's server-side proxy (frontend/app/api/backend/[...path]/route.ts) reads the
session token from its own httpOnly cookie and forwards it as a normal `Authorization: Bearer
<token>` header -- the token itself never reaches client-side JS. A `kdp_session` cookie is
also accepted directly, for anything that talks to the backend without going through that proxy
(the CLI, tests, manual curl).
"""
from fastapi import Cookie, Header, HTTPException

from app.auth.security import InvalidTokenError, decode_access_token
from app.models import User


def _extract_token(authorization: str, kdp_session: str | None) -> str | None:
    if authorization.lower().startswith("bearer "):
        return authorization[7:].strip()
    return kdp_session


def require_user(
    authorization: str = Header(default=""),
    kdp_session: str | None = Cookie(default=None),
) -> User:
    """The authenticated user for this request, or a 401 if there isn't one. Loaded fresh from
    the DB on every call (not just decoded from the token) so a role/plan change, or the account
    being deactivated, takes effect on the user's very next request."""
    from app.auth.service import get_user  # local import -- avoids a import-time cycle with app.main

    token = _extract_token(authorization, kdp_session)
    if not token:
        raise HTTPException(status_code=401, detail="Sign in to continue.")
    try:
        user_id = decode_access_token(token)
    except InvalidTokenError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc

    user = get_user(user_id)
    if user is None or not user.is_active:
        raise HTTPException(status_code=401, detail="Sign in to continue.")
    return user


def require_admin(
    authorization: str = Header(default=""),
    kdp_session: str | None = Cookie(default=None),
) -> User:
    user = require_user(authorization=authorization, kdp_session=kdp_session)
    if user.role not in ("owner", "admin"):
        raise HTTPException(status_code=403, detail="This area is restricted to administrators.")
    return user
