import httpx
import pytest
from sqlalchemy import select

from app import services
from app.config import Settings
from app.db import session_scope
from app.models import NicheReport
from app.niches.pipeline import success_score
from app.scraper.http import AmazonClient


@pytest.fixture
def fake_amazon(fixture_text):
    def handler(request: httpx.Request):
        if "suggestions" in request.url.path:
            prefix = request.url.params["prefix"]
            base = ["vegetable gardening for beginners", "vegetable garden planner",
                    "growing vegetables at home", "dog training book"]
            return httpx.Response(200, json={"suggestions": [{"value": v} for v in base if v[:3] == prefix[:3]]})
        if request.url.path == "/s":
            return httpx.Response(200, text=fixture_text("search.html"))
        if request.url.path.startswith("/dp/"):
            return httpx.Response(200, text=fixture_text("product.html"))
        return httpx.Response(404)

    services.set_client(AmazonClient(Settings(min_request_interval=0, max_request_jitter=0, block_backoff=0,
                                              error_backoff=0, circuit_initial_cooldown=0,
                                              circuit_max_cooldown=0), transport=httpx.MockTransport(handler)))


def test_success_score_rewards_demand_and_punishes_competition():
    strong_keywords = [{"kos": 80.0}, {"kos": 75.0}]
    weak_keywords = [{"kos": 10.0}, {"kos": 5.0}]
    low_competition = {"competition": 0.1, "sales_score": 0.8}
    high_competition = {"competition": 0.9, "sales_score": 0.1}

    best = success_score(strong_keywords, low_competition, "low")
    worst = success_score(weak_keywords, high_competition, "high")
    assert best > worst
    assert 0.0 <= best <= 100.0
    assert 0.0 <= worst <= 100.0


def test_success_score_handles_missing_data():
    # No keywords scored and no competition data at all -- must not crash, and stays in bounds.
    score = success_score([], {}, None)
    assert 0.0 <= score <= 100.0


def test_niche_report_lifecycle(fake_amazon):
    from app import reports

    ideas = [
        {"title": "Vegetable Gardening for Beginners", "subtitle": "A Simple Guide to Growing Vegetables at Home"},
        {"title": "Dog Training Book", "subtitle": ""},
    ]
    r = reports.create_niche_report(ideas, "US", "quick")
    reports.execute_niche_report(r.id)
    with session_scope() as s:
        row = s.scalar(select(NicheReport).where(NicheReport.id == r.id))
        assert row.status == "done" and row.progress == 100
        res = row.result

    assert len(res["niches"]) == 2
    scores = [n["success_score"] for n in res["niches"] if "error" not in n]
    assert scores == sorted(scores, reverse=True), "niches must be ranked highest score first"
    for n in res["niches"]:
        if "error" not in n:
            assert n["entry_barrier"] in ("low", "medium", "high")
            assert n["top_keywords"]
            assert "competitor_summary" in n


def test_niche_report_validation():
    from app import reports

    with pytest.raises(ValueError):
        reports.create_niche_report([], "US", "quick")
    with pytest.raises(ValueError):
        reports.create_niche_report([{"title": "ab"}], "US", "quick")
    with pytest.raises(ValueError):
        reports.create_niche_report([{"title": "A valid title"}], "US", "extreme")
    too_many = [{"title": f"Book idea number {i}"} for i in range(6)]
    with pytest.raises(ValueError):
        reports.create_niche_report(too_many, "US", "quick")
