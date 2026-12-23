"""Stage 6: user accounts, auth, and per-user data scoping.

Mirrors this project's convention of testing the service/module layer directly rather than
going through FastAPI's TestClient (see tests/test_ai.py and friends) -- app.main's routes are
thin wrappers around app.auth.service / app.reports that just translate exceptions to HTTP
status codes (see app.main._run), so the behaviour worth testing lives at this layer.
"""
import time

import pytest

from app.auth import security, service
from app.auth.google import GoogleAuthError
from app.config import get_settings
from app.db import session_scope
from app.models import AdsExport, KeywordReport, User


# ---------- app.auth.security: password hashing ----------

def test_hash_password_round_trips():
    h = security.hash_password("correct horse battery staple")
    assert h != "correct horse battery staple"
    assert security.verify_password("correct horse battery staple", h)


def test_verify_password_rejects_wrong_password():
    h = security.hash_password("the-real-password")
    assert not security.verify_password("not-the-real-password", h)


def test_verify_password_never_raises_on_malformed_hash():
    # A legacy/corrupted hash should fail the check, not blow up the login attempt.
    assert not security.verify_password("anything", "not-a-real-bcrypt-hash")
    assert not security.verify_password("anything", "")


# ---------- app.auth.security: JWTs ----------

def test_access_token_round_trips_user_id():
    token = security.create_access_token(42)
    assert security.decode_access_token(token) == 42


def test_decode_rejects_garbage_token():
    with pytest.raises(security.InvalidTokenError):
        security.decode_access_token("not.a.jwt")


def test_decode_rejects_token_signed_with_different_secret(monkeypatch):
    token = security.create_access_token(1)
    # get_settings() is lru_cache'd and returns the same Settings instance every call, so
    # patching the attribute on that instance affects every subsequent get_settings() call too.
    monkeypatch.setattr(get_settings(), "jwt_secret", "a-completely-different-secret")
    with pytest.raises(security.InvalidTokenError):
        security.decode_access_token(token)


def test_decode_rejects_expired_token(monkeypatch):
    monkeypatch.setattr(get_settings(), "jwt_expires_minutes", -1)
    token = security.create_access_token(1)
    time.sleep(1.1)  # exp has whole-second resolution; make sure we're past it
    with pytest.raises(security.InvalidTokenError, match="Session expired"):
        security.decode_access_token(token)


# ---------- app.auth.service: register ----------

def test_register_creates_a_free_user_account():
    result = service.register("new.author@example.com", "hunter22hunter")
    assert result["user"]["email"] == "new.author@example.com"
    assert result["user"]["role"] == "user"
    assert result["user"]["plan"] == "free"
    assert result["user"]["has_password"] is True
    assert result["user"]["has_google"] is False
    assert security.decode_access_token(result["access_token"]) == result["user"]["id"]


def test_register_normalizes_email_case_and_whitespace():
    result = service.register("  Jahid@Proghive.COM  ", "hunter22hunter")
    assert result["user"]["email"] == "jahid@proghive.com"


def test_register_rejects_duplicate_email():
    service.register("dupe@example.com", "hunter22hunter")
    with pytest.raises(ValueError, match="already exists"):
        service.register("dupe@example.com", "a-different-password")


def test_register_rejects_bad_email():
    with pytest.raises(ValueError, match="valid email"):
        service.register("not-an-email", "hunter22hunter")


def test_register_rejects_short_password():
    with pytest.raises(ValueError, match="at least 8"):
        service.register("short@example.com", "short1")


def test_register_rejects_password_over_72_bytes():
    with pytest.raises(ValueError, match="too long"):
        service.register("long@example.com", "x" * 73)


# ---------- app.auth.service: login ----------

def test_login_with_correct_password():
    service.register("login-test@example.com", "hunter22hunter")
    result = service.login("login-test@example.com", "hunter22hunter")
    assert result["user"]["email"] == "login-test@example.com"


def test_login_is_case_insensitive_on_email():
    service.register("Case@Example.com", "hunter22hunter")
    result = service.login("case@example.com", "hunter22hunter")
    assert result["user"]["email"] == "case@example.com"


def test_login_rejects_wrong_password():
    service.register("wrongpass@example.com", "hunter22hunter")
    with pytest.raises(ValueError, match="Incorrect email or password"):
        service.login("wrongpass@example.com", "not-the-password")


def test_login_rejects_unknown_email():
    with pytest.raises(ValueError, match="Incorrect email or password"):
        service.login("nobody@example.com", "whatever123")


def test_login_rejects_google_only_account_without_a_password():
    # An account created via Google sign-in has no password_hash at all.
    with session_scope() as s:
        s.add(User(email="google-only@example.com", google_sub="g-123", role="user", plan="free"))
    with pytest.raises(ValueError, match="Incorrect email or password"):
        service.login("google-only@example.com", "anything")


def test_login_rejects_deactivated_account():
    reg = service.register("deactivated@example.com", "hunter22hunter")
    with session_scope() as s:
        user = s.get(User, reg["user"]["id"])
        user.is_active = False
    with pytest.raises(ValueError, match="deactivated"):
        service.login("deactivated@example.com", "hunter22hunter")


# ---------- app.auth.service: Google sign-in ----------

def test_google_login_disabled_without_client_id():
    # Settings.google_client_id defaults to "" in tests -- Google sign-in should be refused
    # with a clear message rather than attempting (and failing) real token verification.
    with pytest.raises(ValueError, match="not configured|isn't configured"):
        service.login_with_google("some-id-token")


def test_google_login_creates_new_account(monkeypatch):
    monkeypatch.setattr(
        "app.auth.service.verify_google_id_token",
        lambda token: {"sub": "google-sub-1", "email": "fresh@example.com", "email_verified": True},
    )
    result = service.login_with_google("fake-token")
    assert result["user"]["email"] == "fresh@example.com"
    assert result["user"]["has_google"] is True
    assert result["user"]["has_password"] is False


def test_google_login_links_to_existing_password_account_by_email(monkeypatch):
    reg = service.register("both-methods@example.com", "hunter22hunter")
    monkeypatch.setattr(
        "app.auth.service.verify_google_id_token",
        lambda token: {"sub": "google-sub-2", "email": "both-methods@example.com", "email_verified": True},
    )
    result = service.login_with_google("fake-token")
    # Same account, not a second one -- and it now has both sign-in methods available.
    assert result["user"]["id"] == reg["user"]["id"]
    assert result["user"]["has_password"] is True
    assert result["user"]["has_google"] is True


def test_google_login_reuses_existing_google_account_on_repeat_signin(monkeypatch):
    monkeypatch.setattr(
        "app.auth.service.verify_google_id_token",
        lambda token: {"sub": "google-sub-3", "email": "repeat@example.com", "email_verified": True},
    )
    first = service.login_with_google("fake-token")
    second = service.login_with_google("fake-token")
    assert first["user"]["id"] == second["user"]["id"]


def test_google_login_propagates_verification_failure(monkeypatch):
    def boom(token):
        raise GoogleAuthError("Could not verify this Google sign-in -- please try again.")

    monkeypatch.setattr("app.auth.service.verify_google_id_token", boom)
    with pytest.raises(ValueError, match="Could not verify"):
        service.login_with_google("bad-token")


# ---------- app.auth.service: get_user ----------

def test_get_user_returns_none_for_unknown_id():
    assert service.get_user(999999) is None


def test_get_user_returns_a_detached_usable_object():
    reg = service.register("detached@example.com", "hunter22hunter")
    user = service.get_user(reg["user"]["id"])
    assert user.email == "detached@example.com"  # accessible without an active session


# ---------- app.auth.service: create_owner_account (Stage 6 production backfill step) ----------

def test_create_owner_account_backfills_preexisting_rows():
    # Simulate data that predates user accounts entirely: user_id is NULL, as it would be
    # right after the Stage 6 migration runs against an already-populated database.
    with session_scope() as s:
        s.add(KeywordReport(id="kr-1", title="Pre-existing Book", marketplace="US",
                             depth="quick", status="done", progress=100, user_id=None))
        s.add(AdsExport(id="ae-1", keyword_report_id="kr-1", campaign_name="Pre-existing Campaign",
                         user_id=None))

    result = service.create_owner_account("owner@proghive.com", "hunter22hunter")
    assert result["backfilled"] == {"keyword_reports": 1, "ads_exports": 1}

    with session_scope() as s:
        kr = s.get(KeywordReport, "kr-1")
        ae = s.get(AdsExport, "ae-1")
        assert kr.user_id == result["user_id"]
        assert ae.user_id == result["user_id"]

    with session_scope() as s:
        owner = s.get(User, result["user_id"])
        assert owner.role == "owner"
        assert owner.plan == "pro"


def test_create_owner_account_rejects_duplicate_email():
    service.register("already-here@example.com", "hunter22hunter")
    with pytest.raises(ValueError, match="already exists"):
        service.create_owner_account("already-here@example.com", "hunter22hunter")


def test_create_owner_account_with_no_preexisting_data_backfills_nothing():
    result = service.create_owner_account("clean-slate@proghive.com", "hunter22hunter")
    assert result["backfilled"] == {}


# ---------- Per-user data isolation (the actual point of Stage 6) ----------

def _make_done_report(report_id, user_id):
    with session_scope() as s:
        s.add(KeywordReport(
            id=report_id, title="A Book", subtitle="", marketplace="US", depth="quick",
            status="done", progress=100, stage="Done", user_id=user_id,
            result={"keywords": [{"keyword": "vegetable gardening", "kos": 82.0, "demand": 70,
                                   "relevance": 90, "competition": 10}]},
        ))


def test_two_users_keyword_reports_do_not_see_each_other(test_user_id):
    from app import reports

    with session_scope() as s:
        other_user = User(email="other-user@example.com", password_hash="x", role="user", plan="free")
        s.add(other_user)
        s.flush()
        other_user_id = other_user.id

    _make_done_report("kr-mine", test_user_id)
    _make_done_report("kr-theirs", other_user_id)

    # create_title_build (which looks up the keyword report by id) can't be pointed at someone
    # else's report by passing a different user_id -- same "not found" either account gets for
    # a genuinely missing id, so ownership mismatches don't leak that the report exists at all.
    with pytest.raises(ValueError, match="not found"):
        reports.create_title_build("kr-mine", user_id=other_user_id)
    with pytest.raises(ValueError, match="not found"):
        reports.create_title_build("kr-theirs", user_id=test_user_id)

    # But it works fine when the ids actually line up.
    tb = reports.create_title_build("kr-mine", user_id=test_user_id)
    assert tb.keyword_report_id == "kr-mine"
    assert tb.user_id == test_user_id


def test_unscoped_calls_still_work_for_backward_compatibility():
    """Every create_* function's user_id defaults to None, so code that doesn't pass one
    (the existing 170+ pre-Stage-6 tests, the CLI's demo commands) keeps working unscoped --
    this is what let Stage 6 ship without touching every other test in the suite."""
    from app import reports

    _make_done_report("kr-unscoped", user_id=None)
    # No ownership check at all when user_id is None -- same report, no user_id passed.
    tb = reports.create_title_build("kr-unscoped")
    assert tb.user_id is None


# ---------- app.auth.service: minimal admin panel ----------

def test_list_users_returns_every_account_in_order():
    service.register("first@example.com", "hunter22hunter")
    service.register("second@example.com", "hunter22hunter")
    users = service.list_users()
    assert [u["email"] for u in users] == ["first@example.com", "second@example.com"]
    assert "is_active" in users[0] and "created_at" in users[0]
    assert "password_hash" not in users[0]  # admin_user_dict never leaks the hash


def test_update_user_changes_role_and_plan():
    reg = service.register("promote-me@example.com", "hunter22hunter")
    result = service.update_user(reg["user"]["id"], role="admin", plan="pro")
    assert result["role"] == "admin"
    assert result["plan"] == "pro"


def test_update_user_can_deactivate_an_account():
    reg = service.register("deactivate-me@example.com", "hunter22hunter")
    result = service.update_user(reg["user"]["id"], is_active=False)
    assert result["is_active"] is False
    with pytest.raises(ValueError, match="deactivated"):
        service.login("deactivate-me@example.com", "hunter22hunter")


def test_update_user_rejects_unknown_id():
    with pytest.raises(ValueError, match="not found"):
        service.update_user(999999, role="admin")


def test_update_user_rejects_invalid_role_and_plan():
    reg = service.register("bad-values@example.com", "hunter22hunter")
    with pytest.raises(ValueError, match="role must be one of"):
        service.update_user(reg["user"]["id"], role="superuser")
    with pytest.raises(ValueError, match="plan must be one of"):
        service.update_user(reg["user"]["id"], plan="enterprise")


def test_cannot_demote_or_deactivate_the_last_owner():
    owner = service.create_owner_account("sole-owner@example.com", "hunter22hunter")
    with pytest.raises(ValueError, match="last active owner"):
        service.update_user(owner["user_id"], role="user")
    with pytest.raises(ValueError, match="last active owner"):
        service.update_user(owner["user_id"], is_active=False)
    # But plan changes on the owner are unaffected by the safeguard.
    result = service.update_user(owner["user_id"], plan="free")
    assert result["plan"] == "free"
    assert result["role"] == "owner"  # unchanged


def test_can_demote_an_owner_once_another_owner_exists():
    first = service.create_owner_account("owner-one@example.com", "hunter22hunter")
    reg = service.register("owner-two@example.com", "hunter22hunter")
    service.update_user(reg["user"]["id"], role="owner")

    # Now demoting the first owner is fine, since owner-two covers it.
    result = service.update_user(first["user_id"], role="user")
    assert result["role"] == "user"
