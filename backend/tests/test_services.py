import json

import httpx
import pytest
from sqlalchemy import func, select

from app import services
from app.config import Settings
from app.db import session_scope
from app.models import AutocompleteSuggestion, Book, BookSnapshot, FetchLog, SearchSnapshot
from app.scraper.http import AmazonClient, BlockedError, RateLimiter


def make_client(handler):
    settings = Settings(min_request_interval=0, max_request_jitter=0, block_backoff=0, error_backoff=0,
                        circuit_initial_cooldown=0, circuit_max_cooldown=0)
    return AmazonClient(settings=settings, transport=httpx.MockTransport(handler))


@pytest.fixture
def amazon(fixture_text):
    calls = []

    def handler(request: httpx.Request):
        calls.append(str(request.url))
        if "suggestions" in request.url.path:
            return httpx.Response(200, json={"suggestions": [{"value": "gardening for beginners"},
                                                             {"value": "gardening books"}]})
        if request.url.path == "/s":
            return httpx.Response(200, text=fixture_text("search.html"))
        if request.url.path.startswith("/dp/"):
            return httpx.Response(200, text=fixture_text("product.html"))
        return httpx.Response(404)

    services.set_client(make_client(handler))
    return calls


def test_autocomplete_persists_and_caches(amazon):
    with session_scope() as s:
        first = services.autocomplete(s, "Gardening", "us")
        second = services.autocomplete(s, "gardening", "US")
    assert first["suggestions"] == ["gardening for beginners", "gardening books"]
    assert first["cached"] is False and second["cached"] is True
    assert len(amazon) == 1
    with session_scope() as s:
        assert s.scalar(select(func.count(AutocompleteSuggestion.id))) == 2
        assert s.scalar(select(func.count(FetchLog.id))) == 1


def test_search_then_product_builds_history(amazon):
    with session_scope() as s:
        sr = services.search(s, "gardening for beginners", "US")
    assert sr["total_results"] == 3000
    with session_scope() as s:
        assert s.scalar(select(func.count(Book.id))) == 3
        assert s.scalar(select(func.count(SearchSnapshot.id))) == 1
        due = services.books_due_for_snapshot(s, 10)
    assert len(due) == 3
    with session_scope() as s:
        p = services.product(s, "1641526270", "US", force=True)
    assert p["bsr"] == 1234
    with session_scope() as s:
        book = s.scalar(select(Book).where(Book.asin == "1641526270"))
        assert book.page_count == 176 and book.bsr == 1234
        assert s.scalar(select(func.count()).select_from(BookSnapshot)) == 1
        assert len(services.books_due_for_snapshot(s, 10)) == 2
        hist = services.history(s, "1641526270", "US")
    assert hist[0]["bsr"] == 1234


def test_blocked_is_logged(fixture_text):
    services.set_client(make_client(lambda r: httpx.Response(200, text="Enter the characters you see below")))
    with session_scope() as s:
        with pytest.raises(BlockedError):
            services.product(s, "B000000001", "UK")
    with session_scope() as s:
        stats = services.block_rate(s)
    assert stats["blocked"] == 1 and stats["block_rate"] == 1.0


def test_search_with_no_results_and_no_total_is_treated_as_blocked():
    # Amazon sometimes serves a 200 with none of the known CAPTCHA markers, but also no
    # parseable results and no result count -- a soft-throttled/degraded page. This must be
    # treated the same as a hard block, not silently returned as a real empty search.
    services.set_client(make_client(lambda r: httpx.Response(200, text="<html><body>nothing here</body></html>")))
    with session_scope() as s:
        with pytest.raises(BlockedError):
            services.search(s, "vegetable gardening", "US")


def test_unknown_marketplace():
    with pytest.raises(ValueError):
        with session_scope() as s:
            services.search(s, "x", "DE")


def test_rate_limiter_spacing():
    rl = RateLimiter(min_interval=0.2, max_jitter=0)
    rl.wait("amazon.com")
    assert rl.wait("amazon.com") > 0.1
    assert rl.wait("amazon.co.uk") == 0
