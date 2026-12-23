"""Registration, login and Google sign-in for Stage 6 user accounts. Mirrors app.reports'
style: this module does the DB reads/writes and raises ValueError for anything the API layer
should turn into a 400 (bad email, wrong password, email already registered); app.main's routes
call these and wrap the result in a response model."""
import re
import uuid

from sqlalchemy import func, select

from app.ai import settings_store as ai_settings_store
from app.auth.google import GoogleAuthError, verify_google_id_token
from app.auth.security import create_access_token, hash_password, verify_password
from app.db import session_scope
from app.models import (
    AdsExport,
    CategoryReport,
    ComplianceCheck,
    CompetitorReport,
    KeywordReport,
    LaunchPlan,
    ListingBuild,
    NicheReport,
    PlanReport,
    PricingCalculation,
    TitleBuild,
    TrackedBook,
    User,
)

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_MAX_PASSWORD_BYTES = 72  # bcrypt's own hard limit


def _normalize_email(email: str) -> str:
    email = (email or "").strip().lower()
    if not _EMAIL_RE.match(email):
        raise ValueError("That doesn't look like a valid email address.")
    return email


def _validate_password(password: str) -> None:
    if not password or len(password) < 8:
        raise ValueError("Password must be at least 8 characters.")
    if len(password.encode("utf-8")) > _MAX_PASSWORD_BYTES:
        raise ValueError("Password is too long (max 72 characters).")


def public_user(user: User) -> dict:
    return {
        "id": user.id, "email": user.email, "role": user.role, "plan": user.plan,
        "has_password": bool(user.password_hash), "has_google": bool(user.google_sub),
    }


def admin_user_dict(user: User) -> dict:
    """Everything the minimal admin panel shows for one account -- public_user() plus the
    fields only an admin needs to see (is_active, when the account was created)."""
    return {**public_user(user), "is_active": user.is_active, "created_at": user.created_at.isoformat()}


_VALID_ROLES = {"owner", "admin", "user"}
_VALID_PLANS = {"free", "pro"}


def list_users() -> list[dict]:
    with session_scope() as s:
        rows = s.scalars(select(User).order_by(User.created_at)).all()
        return [admin_user_dict(u) for u in rows]


def update_user(
    user_id: int, role: str | None = None, plan: str | None = None, is_active: bool | None = None,
) -> dict:
    """Admin-panel edit of another account's role/plan/active status. Any of the three may be
    omitted to leave it unchanged. Raises ValueError (-> 400) for an unknown id or value."""
    if role is not None and role not in _VALID_ROLES:
        raise ValueError(f"role must be one of {sorted(_VALID_ROLES)}.")
    if plan is not None and plan not in _VALID_PLANS:
        raise ValueError(f"plan must be one of {sorted(_VALID_PLANS)}.")
    with session_scope() as s:
        user = s.get(User, user_id)
        if user is None:
            raise ValueError("That account was not found.")

        demoting_owner = user.role == "owner" and role is not None and role != "owner"
        deactivating_owner = user.role == "owner" and is_active is False
        if demoting_owner or deactivating_owner:
            other_active_owners = s.scalar(
                select(func.count(User.id)).where(
                    User.role == "owner", User.is_active.is_(True), User.id != user_id,
                )
            )
            if not other_active_owners:
                raise ValueError(
                    "Can't remove the last active owner account -- promote another account to "
                    "owner first."
                )

        if role is not None:
            user.role = role
        if plan is not None:
            user.plan = plan
        if is_active is not None:
            user.is_active = is_active
        s.flush()
        return admin_user_dict(user)


def register(email: str, password: str) -> dict:
    email = _normalize_email(email)
    _validate_password(password)
    with session_scope() as s:
        existing = s.scalar(select(User).where(User.email == email))
        if existing is not None:
            raise ValueError("An account with this email already exists -- try signing in instead.")
        user = User(email=email, password_hash=hash_password(password), role="user", plan="free")
        s.add(user)
        s.flush()
        user_id = user.id
    token = create_access_token(user_id)
    with session_scope() as s:
        user = s.get(User, user_id)
        return {"access_token": token, "user": public_user(user)}


def login(email: str, password: str) -> dict:
    email = _normalize_email(email)
    with session_scope() as s:
        user = s.scalar(select(User).where(User.email == email))
        if user is None or not user.password_hash or not verify_password(password, user.password_hash):
            raise ValueError("Incorrect email or password.")
        if not user.is_active:
            raise ValueError("This account has been deactivated.")
        token = create_access_token(user.id)
        return {"access_token": token, "user": public_user(user)}


def login_with_google(id_token: str) -> dict:
    try:
        claims = verify_google_id_token(id_token)
    except GoogleAuthError as exc:
        raise ValueError(str(exc)) from exc

    with session_scope() as s:
        user = s.scalar(select(User).where(User.google_sub == claims["sub"]))
        if user is None:
            # No account linked to this Google id yet -- if an email/password account already
            # exists with the same (verified) email, link this Google id to it instead of
            # creating a second account for the same person.
            user = s.scalar(select(User).where(User.email == claims["email"]))
            if user is not None:
                user.google_sub = claims["sub"]
            else:
                # is_active is set explicitly (not left to the column default) because the
                # is_active check right below reads it off this same in-memory object before
                # any flush -- the ORM-level default only applies at INSERT time, so an unset
                # attribute would read back as None/falsy and this brand-new account would be
                # (wrongly) treated as deactivated.
                user = User(
                    email=claims["email"], google_sub=claims["sub"], role="user", plan="free",
                    is_active=True,
                )
                s.add(user)
        if not user.is_active:
            raise ValueError("This account has been deactivated.")
        s.flush()
        user_id = user.id

    token = create_access_token(user_id)
    with session_scope() as s:
        user = s.get(User, user_id)
        return {"access_token": token, "user": public_user(user)}


def get_user(user_id: int) -> User | None:
    with session_scope() as s:
        user = s.get(User, user_id)
        if user is not None:
            s.expunge(user)
        return user


# Every table that gained a user_id column in Stage 6 -- used by create_owner_account() below
# to back-fill pre-existing (pre-accounts) rows onto the new owner account, and nowhere else.
_USER_SCOPED_MODELS = [
    KeywordReport, CompetitorReport, CategoryReport, NicheReport, PlanReport,
    PricingCalculation, TitleBuild, ListingBuild, ComplianceCheck, TrackedBook,
    LaunchPlan, AdsExport,
]


def create_owner_account(email: str, password: str) -> dict:
    """One-off setup step (run via `python -m app.cli create-owner-account`, never from the
    API): creates the first account as "owner" and attaches every pre-Stage-6 row (every report/
    build/watchlist entry that predates user accounts) to it, so nothing that already exists in
    the database becomes orphaned or invisible once accounts are enforced."""
    email = _normalize_email(email)
    _validate_password(password)
    with session_scope() as s:
        existing = s.scalar(select(User).where(User.email == email))
        if existing is not None:
            raise ValueError("An account with this email already exists.")
        user = User(email=email, password_hash=hash_password(password), role="owner", plan="pro")
        s.add(user)
        s.flush()
        user_id = user.id

        backfilled = {}
        for model in _USER_SCOPED_MODELS:
            rows = s.scalars(select(model).where(model.user_id.is_(None))).all()
            for row in rows:
                row.user_id = user_id
            if rows:
                backfilled[model.__tablename__] = len(rows)

    return {"user_id": user_id, "email": email, "backfilled": backfilled}
