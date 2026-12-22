import httpx
import pytest
from sqlalchemy import select

from app import services
from app.config import Settings
from app.db import session_scope
from app.models import PlanReport
from app.plans.pipeline import recommendation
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


def test_recommendation_reflects_score_and_barrier():
    strong = recommendation(75.0, "low")
    weak = recommendation(10.0, "high")
    assert "Strong" in strong
    assert "Weak" in weak
    assert "low" in strong
    assert "high" in weak


def test_plan_report_lifecycle(fake_amazon):
    from app import reports

    ideas = [
        {"title": "Vegetable Gardening for Beginners", "subtitle": "A Simple Guide to Growing Vegetables at Home"},
    ]
    nr = reports.create_niche_report(ideas, "US", "quick")
    reports.execute_niche_report(nr.id)
    with session_scope() as s:
        from app.models import NicheReport

        row = s.get(NicheReport, nr.id)
        assert row.status == "done"

    pr = reports.create_plan_report(nr.id, 0, "quick")
    reports.execute_plan_report(pr.id)
    with session_scope() as s:
        row = s.scalar(select(PlanReport).where(PlanReport.id == pr.id))
        assert row.status == "done" and row.progress == 100
        res = row.result

    assert res["title"] == "Vegetable Gardening for Beginners"
    assert res["success_score"] is not None
    assert res["entry_barrier"] in ("low", "medium", "high")
    assert res["categories"]
    assert res["top_keywords"]
    assert res["competitor_summary"]
    assert "recommendation" in res and res["recommendation"]


def test_plan_report_validation():
    from app import reports

    with pytest.raises(ValueError):
        reports.create_plan_report("", 0, "quick")
    with pytest.raises(ValueError):
        reports.create_plan_report("does-not-exist", 0, "quick")


def test_plan_report_rejects_idea_index_out_of_range(fake_amazon):
    from app import reports

    ideas = [{"title": "Vegetable Gardening for Beginners", "subtitle": ""}]
    nr = reports.create_niche_report(ideas, "US", "quick")
    reports.execute_niche_report(nr.id)
    with pytest.raises(ValueError):
        reports.create_plan_report(nr.id, 5, "quick")


def test_plan_report_rejects_failed_idea(fake_amazon, monkeypatch):
    from app import reports
    from app.niches import pipeline as niche_pipeline

    # Force the single idea to fail inside Niche Finder, so Book Planner must refuse to plan it.
    def boom(*args, **kwargs):
        raise ValueError("Amazon blocked the search before any data could be collected. Try again shortly.")

    monkeypatch.setattr(niche_pipeline.keyword_pipeline, "run", boom)

    ideas = [{"title": "Vegetable Gardening for Beginners", "subtitle": ""}]
    nr = reports.create_niche_report(ideas, "US", "quick")
    reports.execute_niche_report(nr.id)
    with pytest.raises(ValueError):
        reports.create_plan_report(nr.id, 0, "quick")
