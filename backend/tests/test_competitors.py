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
        return httpx.Response(404)

    services.set_client(AmazonClient(Settings(min_request_interval=0, max_request_jitter=0, block_backoff=0,
                                              error_backoff=0, circuit_initial_cooldown=0,
                                              circuit_max_cooldown=0), transport=httpx.MockTransport(handler)))


def test_competitor_report_lifecycle(fake_amazon):
    from app import reports
    from app.models import CompetitorReport
    from app.db import session_scope

    r = reports.create_competitor_report("vegetable gardening for beginners", "US", "quick")
    reports.execute_competitor_report(r.id)
    with session_scope() as s:
        row = s.get(CompetitorReport, r.id)
        assert row.status == "done"
        res = row.result
    assert res["books"], "expected at least one competing book to be analysed"
    assert res["entry_barrier"] in ("low", "medium", "high")
    assert res["summary"]["total_results"] == 3000
    assert any("competing books analysed" in n for n in res["notes"])


def test_competitor_report_validation():
    from app import reports

    with pytest.raises(ValueError):
        reports.create_competitor_report("", "US", "quick")
    with pytest.raises(ValueError):
        reports.create_competitor_report("gardening", "US", "medium")
