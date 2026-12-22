"""Polite HTTP client: per-domain rate limit, jitter, retries, block detection."""
import itertools
import random
import threading
import time
from dataclasses import dataclass
from urllib.parse import urlparse

import httpx

from app.config import get_settings

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:133.0) Gecko/20100101 Firefox/133.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_7_1) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.1 Safari/605.1.15",
]

BLOCK_MARKERS = (
    "api-services-support@amazon.com",
    "To discuss automated access to Amazon data",
    "Enter the characters you see below",
    "/errors/validateCaptcha",
)


class BlockedError(Exception):
    """Amazon served a CAPTCHA or robot check."""


@dataclass
class FetchResult:
    url: str
    status_code: int
    text: str
    duration_ms: int


class RateLimiter:
    """Ensures a minimum interval (plus random jitter) between hits to the same host."""

    def __init__(self, min_interval: float, max_jitter: float):
        self.min_interval = min_interval
        self.max_jitter = max_jitter
        self._last: dict[str, float] = {}
        self._lock = threading.Lock()

    def wait(self, host: str, min_interval: float | None = None, max_jitter: float | None = None) -> float:
        base = self.min_interval if min_interval is None else min_interval
        jitter = self.max_jitter if max_jitter is None else max_jitter
        with self._lock:
            now = time.monotonic()
            gap = base + random.uniform(0, jitter)
            ready_at = self._last.get(host, 0.0) + gap
            delay = max(0.0, ready_at - now)
            self._last[host] = now + delay
        if delay:
            time.sleep(delay)
        return delay


def is_blocked(html: str) -> bool:
    return any(marker in html for marker in BLOCK_MARKERS)


class CircuitBreaker:
    """Session-wide block tracker, shared by every request the client makes (not just retries of
    one URL). Once Amazon blocks us, it almost never clears in the 30-90 seconds a single request's
    own retry loop waits -- and hitting the next keyword/ASIN right away just keeps the block alive.
    So instead: one block trips a cooldown that EVERY subsequent request (any URL) must wait out
    first, and the cooldown doubles with each further block hit while tripped, up to a cap. One
    clean (non-blocked) fetch resets it back to zero."""

    def __init__(self, initial_cooldown: float, max_cooldown: float):
        self.initial_cooldown = initial_cooldown
        self.max_cooldown = max_cooldown
        self._consecutive_blocks = 0
        self._blocked_until = 0.0
        self._lock = threading.Lock()

    def wait_if_tripped(self) -> float:
        with self._lock:
            remaining = self._blocked_until - time.monotonic()
        if remaining > 0:
            time.sleep(remaining)
            return remaining
        return 0.0

    def record_block(self, retry_after: float | None = None) -> float:
        """Call when a request comes back blocked. Escalates the shared cooldown and returns how
        long the CURRENT attempt should additionally sleep before its own retry."""
        with self._lock:
            self._consecutive_blocks += 1
            cooldown = min(self.initial_cooldown * (2 ** (self._consecutive_blocks - 1)), self.max_cooldown)
            if retry_after is not None:
                cooldown = max(cooldown, retry_after)
            self._blocked_until = time.monotonic() + cooldown
        return cooldown

    def record_success(self) -> None:
        with self._lock:
            self._consecutive_blocks = 0
            self._blocked_until = 0.0


class AmazonClient:
    def __init__(self, settings=None, transport: httpx.BaseTransport | None = None):
        self.settings = settings or get_settings()
        self.limiter = RateLimiter(self.settings.min_request_interval, self.settings.max_request_jitter)
        self.circuit = CircuitBreaker(self.settings.circuit_initial_cooldown, self.settings.circuit_max_cooldown)
        proxies = self.settings.proxy_list
        self._proxy_cycle = itertools.cycle(proxies) if proxies else None
        self._transport = transport
        # One User-Agent for this client's whole lifetime (a scan run), not a fresh random one per
        # request -- a "browser" that changes identity on every hit, including mid-retry, is itself
        # a signal that stands out to anti-bot detection.
        self._user_agent = random.choice(USER_AGENTS)

    def _client(self) -> httpx.Client:
        proxy = next(self._proxy_cycle) if self._proxy_cycle else None
        return httpx.Client(
            timeout=self.settings.request_timeout,
            follow_redirects=True,
            proxy=proxy,
            transport=self._transport,
            http2=False,
        )

    def _headers(self, accept_json: bool) -> dict[str, str]:
        return {
            "User-Agent": self._user_agent,
            "Accept": "application/json" if accept_json else "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9",
            "Cache-Control": "no-cache",
        }

    def get(self, url: str, params: dict | None = None, accept_json: bool = False, retries: int = 2,
            min_interval: float | None = None, max_jitter: float | None = None) -> FetchResult:
        host = urlparse(url).netloc
        last_exc: Exception | None = None
        for attempt in range(retries + 1):
            self.circuit.wait_if_tripped()
            self.limiter.wait(host, min_interval, max_jitter)
            started = time.monotonic()
            try:
                with self._client() as client:
                    resp = client.get(url, params=params, headers=self._headers(accept_json))
            except httpx.HTTPError as exc:
                last_exc = exc
                time.sleep(self.settings.error_backoff * 2 ** attempt)
                continue
            duration = int((time.monotonic() - started) * 1000)
            if resp.status_code == 503 or is_blocked(resp.text):
                last_exc = BlockedError(f"Blocked by Amazon at {url}")
                retry_after = None
                header_val = resp.headers.get("Retry-After")
                if header_val is not None:
                    try:
                        retry_after = float(header_val)
                    except ValueError:
                        retry_after = None
                # Escalates the shared cooldown; the next loop iteration's wait_if_tripped() (or the
                # next call to get() entirely, for a different URL) is what actually sleeps it out.
                self.circuit.record_block(retry_after)
                continue
            if resp.status_code >= 500:
                last_exc = httpx.HTTPStatusError(f"HTTP {resp.status_code}", request=resp.request, response=resp)
                time.sleep(self.settings.error_backoff * 2 ** attempt)
                continue
            self.circuit.record_success()
            return FetchResult(str(resp.url), resp.status_code, resp.text, duration)
        assert last_exc is not None
        raise last_exc
