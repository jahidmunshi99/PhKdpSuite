import httpx
import pytest

from app import services
from app.config import Settings
from app.scraper.http import AmazonClient


@pytest.fixture
def fake_amazon(fixture_text):
    def handler(request: httpx.Request):
        if request.url.path == "/s":
            return httpx.Response(200, text=fixture_text("search.html"))
        if request.url.path.startswith("/dp/"):
            return httpx.Response(200, text=fixture_text("product.html"))
        if request.url.path.startswith("/gp/bestsellers/"):
            return httpx.Response(200, text=fixture_text("bestsellers.html"))
        return httpx.Response(404)

    services.set_client(AmazonClient(Settings(min_request_interval=0, max_request_jitter=0, block_backoff=0,
                                              error_backoff=0, circuit_initial_cooldown=0,
                                              circuit_max_cooldown=0), transport=httpx.MockTransport(handler)))


def test_category_report_lifecycle(fake_amazon):
    from app import reports
    from app.models import CategoryReport
    from app.db import session_scope

    r = reports.create_category_report("Vegetable Gardening for Beginners",
                                       "A Simple Guide to Growing Vegetables at Home", "US", "quick")
    reports.execute_category_report(r.id)
    with session_scope() as s:
        row = s.get(CategoryReport, r.id)
        assert row.status == "done"
        res = row.result
    # product.html's category_ranks have node ids 2971 and 2973 (see test_parsers.py)
    assert res["competing_books_checked"] >= 1
    assert res["categories"], "expected at least one candidate category"
    found_nodes = {c["node_id"] for c in res["categories"]}
    assert found_nodes & {"2971", "2973"}
    for c in res["categories"]:
        assert 0.0 <= c["opportunity"] <= 1.0
        assert 0.0 <= c["competitiveness"] <= 1.0


def test_category_report_validation():
    from app import reports

    with pytest.raises(ValueError):
        reports.create_category_report("", "", "US", "quick")
    with pytest.raises(ValueError):
        reports.create_category_report("A Real Title", "", "US", "slow")
