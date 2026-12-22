import httpx
import pytest
from sqlalchemy import select

from app import services
from app.config import Settings
from app.db import session_scope
from app.models import KeywordRankSnapshot, TrackedBook
from app.rank_tracker import pipeline as rank_tracker_pipeline
from app.scraper.http import AmazonClient, BlockedError

TRACKED_ASIN = "1641526270"  # present in search.html at position 2, not sponsored
MISSING_ASIN = "B0NOTFOUND0"  # never appears in search.html


@pytest.fixture
def fake_amazon(fixture_text):
    def handler(request: httpx.Request):
        if request.url.path == "/s":
            return httpx.Response(200, text=fixture_text("search.html"))
        if request.url.path.startswith("/dp/"):
            return httpx.Response(200, text=fixture_text("product.html"))
        return httpx.Response(404)

    services.set_client(AmazonClient(Settings(min_request_interval=0, max_request_jitter=0, block_backoff=0,
                                              error_backoff=0, circuit_initial_cooldown=0,
                                              circuit_max_cooldown=0), transport=httpx.MockTransport(handler)))


@pytest.fixture
def blocked_amazon():
    def handler(request: httpx.Request):
        return httpx.Response(200, text="Enter the characters you see below")

    services.set_client(AmazonClient(Settings(min_request_interval=0, max_request_jitter=0, block_backoff=0,
                                              error_backoff=0, circuit_initial_cooldown=0,
                                              circuit_max_cooldown=0), transport=httpx.MockTransport(handler)))


def test_add_list_remove_roundtrip():
    with session_scope() as s:
        rank_tracker_pipeline.add_book(s, TRACKED_ASIN, "us", label="My Book",
                                       keywords=["Gardening For Beginners", "gardening for beginners"])
    with session_scope() as s:
        books = rank_tracker_pipeline.list_books(s)
    assert len(books) == 1
    assert books[0]["asin"] == TRACKED_ASIN
    assert books[0]["marketplace"] == "US"
    assert books[0]["label"] == "My Book"
    assert books[0]["keywords"] == ["gardening for beginners"]  # cleaned + de-duplicated
    assert books[0]["active"] is True

    with session_scope() as s:
        removed = rank_tracker_pipeline.remove_book(s, TRACKED_ASIN, "US")
    assert removed is True
    with session_scope() as s:
        assert rank_tracker_pipeline.list_books(s) == []
        # removing again (already inactive) reports nothing to remove
        assert rank_tracker_pipeline.remove_book(s, TRACKED_ASIN, "US") is False


def test_add_twice_merges_keywords_and_reactivates():
    with session_scope() as s:
        rank_tracker_pipeline.add_book(s, TRACKED_ASIN, "US", keywords=["gardening for beginners"])
        rank_tracker_pipeline.remove_book(s, TRACKED_ASIN, "US")
    with session_scope() as s:
        rank_tracker_pipeline.add_book(s, TRACKED_ASIN, "US", label="Relisted", keywords=["vegetable gardening"])
    with session_scope() as s:
        books = rank_tracker_pipeline.list_books(s)
    assert len(books) == 1
    assert books[0]["active"] is True
    assert books[0]["label"] == "Relisted"
    assert set(books[0]["keywords"]) == {"gardening for beginners", "vegetable gardening"}


def test_set_keywords_replaces_list():
    with session_scope() as s:
        rank_tracker_pipeline.add_book(s, TRACKED_ASIN, "US", keywords=["old keyword"])
    with session_scope() as s:
        t = rank_tracker_pipeline.set_keywords(s, TRACKED_ASIN, "US", ["new keyword one", "new keyword two"])
        assert t.keywords == ["new keyword one", "new keyword two"]
    with session_scope() as s:
        assert rank_tracker_pipeline.set_keywords(s, "B0MISSING00", "US", ["x"]) is None


def test_capture_keyword_rank_found_and_missing(fake_amazon):
    with session_scope() as s:
        rank_tracker_pipeline.add_book(s, TRACKED_ASIN, "US")
        found = rank_tracker_pipeline.capture_keyword_rank(s, TRACKED_ASIN, "US", "gardening for beginners")
    assert found["position"] == 2
    assert found["sponsored"] is False
    assert found["total_results"] == 3000

    with session_scope() as s:
        rank_tracker_pipeline.add_book(s, MISSING_ASIN, "US")
        missing = rank_tracker_pipeline.capture_keyword_rank(s, MISSING_ASIN, "US", "gardening for beginners")
    assert missing["position"] is None
    assert missing["sponsored"] is False

    with session_scope() as s:
        assert s.scalar(select(KeywordRankSnapshot).where(KeywordRankSnapshot.asin == TRACKED_ASIN)) is not None


def test_run_tracking_pass_requires_watchlist_entry(fake_amazon):
    with session_scope() as s:
        with pytest.raises(ValueError):
            rank_tracker_pipeline.run_tracking_pass(s, TRACKED_ASIN, "US")


def test_run_tracking_pass_refreshes_bsr_and_keywords(fake_amazon):
    with session_scope() as s:
        rank_tracker_pipeline.add_book(s, TRACKED_ASIN, "US", label="My Book",
                                       keywords=["gardening for beginners"])
    with session_scope() as s:
        result = rank_tracker_pipeline.run_tracking_pass(s, TRACKED_ASIN, "US")
    assert result["bsr"] == 1234  # from product.html fixture
    assert len(result["keywords"]) == 1
    assert result["keywords"][0]["position"] == 2
    assert result["errors"] == []
    with session_scope() as s:
        t = s.scalar(select(TrackedBook).where(TrackedBook.asin == TRACKED_ASIN))
        assert t.last_tracked_at is not None


def test_run_tracking_pass_propagates_block_from_bsr_refresh(blocked_amazon):
    with session_scope() as s:
        rank_tracker_pipeline.add_book(s, TRACKED_ASIN, "US", keywords=["gardening for beginners"])
    with session_scope() as s:
        with pytest.raises(BlockedError):
            # the BSR refresh itself hits the block first -- product() raises, same as the
            # regular daily_snapshot path; run_tracking_pass does not swallow that one since a
            # manual "track-run" should surface it immediately rather than silently continuing.
            rank_tracker_pipeline.run_tracking_pass(s, TRACKED_ASIN, "US")


def test_run_daily_tracking_respects_keyword_budget(fake_amazon):
    with session_scope() as s:
        rank_tracker_pipeline.add_book(s, TRACKED_ASIN, "US",
                                       keywords=["gardening for beginners", "vegetable gardening"])
    with session_scope() as s:
        result = rank_tracker_pipeline.run_daily_tracking(s, keyword_limit=1)
    assert result["books_tracked"] == 1
    assert result["keyword_checks_used"] == 1
    book_result = result["results"][0]
    assert book_result["keywords_checked"] == 1
    assert len(book_result["errors"]) == 1
    assert "budget" in book_result["errors"][0]["error"].lower()


def test_run_daily_tracking_skips_inactive_books(fake_amazon):
    with session_scope() as s:
        rank_tracker_pipeline.add_book(s, TRACKED_ASIN, "US", keywords=["gardening for beginners"])
        rank_tracker_pipeline.remove_book(s, TRACKED_ASIN, "US")
    with session_scope() as s:
        result = rank_tracker_pipeline.run_daily_tracking(s)
    assert result["books_tracked"] == 0


def test_rank_history_groups_by_keyword(fake_amazon):
    with session_scope() as s:
        rank_tracker_pipeline.add_book(s, TRACKED_ASIN, "US", keywords=["gardening for beginners"])
        rank_tracker_pipeline.run_tracking_pass(s, TRACKED_ASIN, "US")
    with session_scope() as s:
        hist = rank_tracker_pipeline.rank_history(s, TRACKED_ASIN, "US")
    assert hist["asin"] == TRACKED_ASIN
    assert len(hist["bsr_history"]) == 1
    assert hist["bsr_history"][0]["bsr"] == 1234
    assert "gardening for beginners" in hist["keyword_history"]
    assert hist["keyword_history"]["gardening for beginners"][0]["position"] == 2

    with session_scope() as s:
        filtered = rank_tracker_pipeline.rank_history(s, TRACKED_ASIN, "US", keyword="gardening for beginners")
    assert set(filtered["keyword_history"].keys()) == {"gardening for beginners"}
