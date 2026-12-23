"""Verifies a Google "Sign in with Google" ID token sent up by the frontend.

The frontend only ever sends us Google's signed ID token (obtained via Google Identity
Services in the browser) -- the backend never sees the user's Google password and never talks
to Google except to validate that token's signature, which `google.oauth2.id_token` does by
checking it against Google's published public keys (fetched over HTTPS, cached by the library).
"""
from google.auth.transport import requests as google_requests
from google.oauth2 import id_token as google_id_token

from app.config import get_settings

_google_request = google_requests.Request()


class GoogleAuthError(Exception):
    """Raised for any problem verifying a Google ID token -- not configured, bad/expired token,
    or a token issued for a different app."""


def verify_google_id_token(token: str) -> dict:
    """Returns {"sub": <google's stable per-user id>, "email": ..., "email_verified": bool} for
    a valid token, or raises GoogleAuthError."""
    settings = get_settings()
    if not settings.google_client_id:
        raise GoogleAuthError(
            "Google sign-in isn't configured on this server yet (no GOOGLE_CLIENT_ID set)."
        )
    try:
        claims = google_id_token.verify_oauth2_token(
            token, _google_request, audience=settings.google_client_id,
        )
    except Exception as exc:  # noqa: BLE001 -- the library raises several unrelated exception
        # types (ValueError, GoogleAuthError, requests errors) for the various ways a token can
        # fail to verify; callers only need "this token didn't check out."
        raise GoogleAuthError("Could not verify this Google sign-in -- please try again.") from exc

    if not claims.get("email"):
        raise GoogleAuthError("This Google account has no email address to sign in with.")
    return {
        "sub": claims["sub"],
        "email": claims["email"],
        "email_verified": bool(claims.get("email_verified")),
    }
