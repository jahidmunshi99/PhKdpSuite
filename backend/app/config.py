from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "sqlite:///./kdptools.db"
    redis_url: str = "redis://localhost:6379/0"
    admin_api_key: str = "change-me-to-a-long-random-string"

    # ---------- Stage 6: user accounts / auth ----------
    # Signs/verifies the JWTs issued at login (email/password or Google). Change this (and every
    # issued token becomes invalid at once) if it's ever suspected to have leaked.
    jwt_secret: str = "change-me-to-a-long-random-string-too"
    jwt_algorithm: str = "HS256"
    jwt_expires_minutes: int = 60 * 24 * 14  # 14 days
    # Google OAuth "Sign in with Google" client ID (from Google Cloud Console -- an OAuth 2.0
    # Client ID of type "Web application"). Required only to accept Google sign-in; email/
    # password accounts work without it. Leave blank to disable the Google sign-in path.
    google_client_id: str = ""
    # The `kdp_session` cookie the backend sets on login is marked Secure by default, so
    # browsers only ever send it over HTTPS. Set to false only for local http:// development.
    cookie_secure: bool = True

    min_request_interval: float = 6.0
    max_request_jitter: float = 4.0
    request_timeout: float = 20.0
    proxies: str = ""
    # The autocomplete endpoint returns tiny JSON, so it gets a shorter interval
    autocomplete_interval: float = 1.2
    autocomplete_jitter: float = 0.8
    embedding_model: str = "BAAI/bge-small-en-v1.5"
    model_cache_dir: str = "/app/models_cache"
    block_backoff: float = 45.0
    error_backoff: float = 2.0
    # Session-wide "circuit breaker": once Amazon blocks us, every subsequent request (even for a
    # different keyword/ASIN) waits out a cooldown before trying again, instead of hammering the
    # next page right away. The cooldown doubles with each consecutive block (capped) and resets
    # back to zero after one clean fetch.
    circuit_initial_cooldown: float = 90.0
    circuit_max_cooldown: float = 1800.0

    snapshot_daily_limit: int = 300
    rank_tracker_keyword_daily_limit: int = 150
    debug_dump_dir: str = ""

    # Cache lifetimes in seconds
    ttl_autocomplete: int = 7 * 24 * 3600
    ttl_search: int = 3 * 24 * 3600
    ttl_product: int = 24 * 3600

    @property
    def proxy_list(self) -> list[str]:
        return [p.strip() for p in self.proxies.split(",") if p.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
