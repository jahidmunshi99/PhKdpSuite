"""Reads/writes the AISettings table -- one row per account, holding that account's chosen AI
provider, model, API key, and (for Ollama) base URL, set from the Settings screen and reused by
Title Builder / Listing Builder's "ai_assisted" copy mode. Stage 6: each user brings their own
provider/key (per Jahid's choice), so every function here takes the acting user's id and only
ever touches that one row.

Two read functions exist on purpose:
  - get_public(user_id): safe to return from an API endpoint -- never includes the raw API key,
    only whether one is set.
  - get_secret(user_id): internal use only (app.reports, when actually calling the AI provider)
    -- includes the raw API key. Never pass this dict back out through a FastAPI response model.
"""
from app.ai.client import DEFAULT_MODELS, PROVIDERS
from app.db import session_scope
from app.models import AISettings

DEFAULT_OLLAMA_BASE_URL = "http://localhost:11434"


def get_public(user_id: int) -> dict:
    with session_scope() as s:
        row = s.get(AISettings, user_id)
        if row is None:
            return {
                "provider": None, "model": None,
                "ollama_base_url": DEFAULT_OLLAMA_BASE_URL, "api_key_set": False,
            }
        return {
            "provider": row.provider,
            "model": row.model,
            "ollama_base_url": row.ollama_base_url or DEFAULT_OLLAMA_BASE_URL,
            "api_key_set": bool(row.api_key),
        }


def get_secret(user_id: int) -> dict:
    with session_scope() as s:
        row = s.get(AISettings, user_id)
        if row is None:
            return {
                "provider": None, "model": None, "api_key": None,
                "ollama_base_url": DEFAULT_OLLAMA_BASE_URL,
            }
        return {
            "provider": row.provider,
            "model": row.model,
            "api_key": row.api_key,
            "ollama_base_url": row.ollama_base_url or DEFAULT_OLLAMA_BASE_URL,
        }


def get_saved_api_key_for(user_id: int, provider: str) -> str | None:
    """The saved API key for this user, but only if it actually belongs to `provider` -- the
    settings row is a single provider slot per account, so a saved OpenAI key must never be
    handed back for a Claude/Ollama request just because the caller didn't supply one. Used by
    the "Test connection" endpoint, which lets the caller try a provider/key combination before
    saving it."""
    secret = get_secret(user_id)
    if secret.get("provider") != provider:
        return None
    return secret.get("api_key")


def save(user_id: int, provider: str, api_key: str | None = None, model: str | None = None,
         ollama_base_url: str | None = None, clear_api_key: bool = False) -> dict:
    if provider not in PROVIDERS:
        raise ValueError(f"provider must be one of {sorted(PROVIDERS)}.")
    with session_scope() as s:
        row = s.get(AISettings, user_id)
        if row is None:
            row = AISettings(user_id=user_id)
            s.add(row)
        row.provider = provider
        if clear_api_key:
            row.api_key = None
        elif api_key:
            row.api_key = api_key
        if model:
            row.model = model
        elif not row.model:
            row.model = DEFAULT_MODELS.get(provider)
        if ollama_base_url is not None:
            row.ollama_base_url = ollama_base_url.strip() or DEFAULT_OLLAMA_BASE_URL
        elif not row.ollama_base_url:
            row.ollama_base_url = DEFAULT_OLLAMA_BASE_URL
    return get_public(user_id)
