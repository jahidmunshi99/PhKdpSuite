from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "sqlite:///./kdptools.db"
    redis_url: str = "redis://localhost:6379/0"
    admin_api_key: str = "change-me-to-a-long-random-string"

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
