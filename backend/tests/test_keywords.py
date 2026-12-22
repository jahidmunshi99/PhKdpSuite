from datetime import date

import httpx
import pytest
from sqlalchemy import select

from app import reports, services
from app.config import Settings
from app.db import session_scope
from app.keywords import pipeline
from app.keywords.optimizer import BOX_LIMIT, build_boxes
from app.keywords.relevance import overlap_relevance, relevance_scores
from app.keywords.scoring import competition_index, demand_score, est_daily_sales, kos, search_metrics
from app.keywords.text import make_seeds
from app.models import KeywordReport
from app.scraper.http import AmazonClient


def test_seeds_keep_inner_small_words():
    seeds = make_seeds("Vegetable Gardening for Beginners", "A Simple Guide to Growing Vegetables at Home", 5)
    assert seeds[0] == "vegetable gardening"
    assert "gardening for beginners" in seeds
    assert all("simple" not in s and "guide" not in s for s in seeds)


def test_demand_rewards_short_prefix_and_top_position():
    strong = demand_score([(3, 1)], "keto diet for women")
    weak = demand_score([(17, 9)], "keto diet for women")
    assert strong > weak
    assert demand_score([], "x") == 0.0


def test_kos_formula_and_bounds():
    assert kos(1, 1, 1, 0) == 100.0
    assert kos(0, 1, 1, 0) == 0.0
    assert kos(0.5, 0.5, 1, 0.5) < kos(0.5, 0.5, 1, 0.1)
    assert est_daily_sales(1000) == pytest.approx(100)
    assert 0 <= competition_index(5000, 1, 1, 0) <= 1


def test_search_metrics():
    search = {"total_results": 3000, "results": [
        {"asin": "A1", "title": "Keto Diet for Women", "price": 10.0, "review_count": 100, "sponsored": False},
        {"asin": "A2", "title": "Low Carb Meals", "price": 14.0, "review_count": 300, "sponsored": False},
        {"asin": "AD", "title": "Keto Diet Ad", "price": 1.0, "review_count": 99999, "sponsored": True},
    ]}
    products = [{"asin": "A1", "bsr": 2000, "publisher": "Penguin Books", "publication_date": "2026-09-01"},
                {"asin": "A2", "bsr": 50000, "publisher": "Independently published", "publication_date": "2019-01-01"}]
    m = search_metrics("keto diet", search, products, today=date(2026, 11, 23))
    assert m["median_reviews"] == 200 and m["median_price"] == 12.0
    assert m["title_saturation"] == 0.5
    assert m["big_publisher_share"] == 0.5 and m["new_entrant_share"] == 0.5
    assert m["est_daily_sales_top"] == pytest.approx(26.0)


def test_boxes_respect_kdp_limits():
    ranked = ["keto diet for women over 50", "low carb recipes", "kindle unlimited keto", "intermittent fasting women",
             "meal prep cookbook", "ketogenic diet beginners", "high protein breakfast ideas", "air fryer keto recipes",
             "keto snacks", "sugar free desserts", "anti inflammatory diet", "weight loss menopause"]
    out = build_boxes(ranked, "Keto Cookbook", "Easy Recipes", blocked_words={"smith"})
    words = " ".join(b["text"] for b in out["boxes"]).split()
    assert len(out["boxes"]) == 7
    assert all(b["chars"] <= BOX_LIMIT for b in out["boxes"])
    assert len(words) == len(set(words))
    assert "keto" not in words and "recipes" not in words  # already in title/subtitle
    assert "kindle" not in words and "unlimited" not in words
    assert out["boxes"][0]["text"].startswith("diet women 50")


def test_overlap_fallback_relevance():
    assert overlap_relevance("Vegetable Gardening for Beginners", "vegetable garden beginners") > 0.6
    assert overlap_relevance("Vegetable Gardening for Beginners", "romance novels") == 0
    scores, method = relevance_scores("Vegetable Gardening", ["gardening tools", "dog training"])
    assert method == "word-overlap" and scores["gardening tools"] > scores["dog training"]


def test_embedding_relevance_discounts_zero_overlap_terms(monkeypatch):
    # Regression test for the live Stage 1 run: real Amazon autocomplete
    # occasionally returns filler suggestions with no real connection to the
    # book (holiday items, grocery terms) that the embedding model alone
    # still scored as "relevant" because short generic phrases cluster
    # together in embedding space. A term with zero shared words with the
    # book must end up well below MIN_RELEVANCE even if its raw cosine looks
    # high, while a true synonym-style rewording with some overlap should not
    # be punished.
    import app.keywords.relevance as relevance_mod

    class FakeModel:
        def embed(self, texts):
            # First text is the book; map "high-cosine" keywords to a vector
            # that cosines at 0.9 with the book vector regardless of topic.
            book_vec = [1.0, 0.0]
            high_cos_vec = [0.9, 0.436]  # cos(book_vec, this) ~ 0.9
            return [book_vec] + [high_cos_vec for _ in texts[1:]]

    monkeypatch.setattr(relevance_mod, "_get_model", lambda: FakeModel())
    scores, method = relevance_mod.relevance_scores(
        "Vegetable Gardening for Beginners",
        ["gardening vegetables beginners", "advent calendar ornament gift set"],
    )
    assert method == "embedding"
    # Same raw embedding score for both, but only the one sharing real words
    # with the book clears MIN_RELEVANCE (0.4); the zero-overlap one is cut
    # to ~30% of its raw score and falls well below the threshold.
    assert scores["gardening vegetables beginners"] >= 0.4
    assert scores["advent calendar ornament gift set"] < 0.4


def test_embedding_relevance_scales_with_overlap_ratio(monkeypatch):
    # A long, mostly off-topic suggestion that happens to share just one word
    # with the book ("...vegetable gardening gifts... west cascades ebt
    # eligible las vegas") must not keep the full embedding score just
    # because that one word overlaps. The discount scales with how much of
    # the phrase is actually on-topic, not a simple yes/no.
    import app.keywords.relevance as relevance_mod

    class FakeModel:
        def embed(self, texts):
            book_vec = [1.0, 0.0]
            high_cos_vec = [0.9, 0.436]
            return [book_vec] + [high_cos_vec for _ in texts[1:]]

    monkeypatch.setattr(relevance_mod, "_get_model", lambda: FakeModel())
    scores, _ = relevance_mod.relevance_scores(
        "Vegetable Gardening for Beginners",
        ["vegetable gifts men west cascades ebt eligible las vegas"],
    )
    # Only "vegetable" (1 of 9 content words) overlaps -> ratio ~0.11, so the
    # blend keeps roughly 30-38% of the embedding score, well under 0.4.
    assert scores["vegetable gifts men west cascades ebt eligible las vegas"] < 0.4


def test_embedding_cosine_returns_json_safe_native_float():
    # Regression test: fastembed returns numpy.float32 vectors. The real model
    # isn't available offline, so this feeds the internal _cos() helper the
    # same numpy dtype the model would, and checks the result is a plain
    # Python float (and therefore json.dumps-able), not numpy.float32 — the
    # bug that broke the live Stage 1 run ("Object of type float32 is not
    # JSON serializable").
    import json

    import numpy as np

    from app.keywords.relevance import _cos

    a = np.array([0.1, 0.2, 0.3], dtype=np.float32)
    b = np.array([0.15, 0.18, 0.33], dtype=np.float32)
    result = _cos(a, b)
    assert type(result) is float
    json.dumps({"score": result})  # must not raise


@pytest.fixture
def fake_amazon(fixture_text):
    def handler(request: httpx.Request):
        if "suggestions" in request.url.path:
            prefix = request.url.params["prefix"]
            base = ["vegetable gardening for beginners", "vegetable garden planner", "growing vegetables at home",
                    "dog training book"]
            return httpx.Response(200, json={"suggestions": [{"value": v} for v in base if v[:3] == prefix[:3]]})
        if request.url.path == "/s":
            return httpx.Response(200, text=fixture_text("search.html"))
        if request.url.path.startswith("/dp/"):
            return httpx.Response(200, text=fixture_text("product.html"))
        return httpx.Response(404)

    services.set_client(AmazonClient(Settings(min_request_interval=0, max_request_jitter=0, block_backoff=0,
                                              error_backoff=0, circuit_initial_cooldown=0,
                                              circuit_max_cooldown=0), transport=httpx.MockTransport(handler)))


def test_full_pipeline(fake_amazon):
    with session_scope() as s:
        res = pipeline.run(s, "Vegetable Gardening for Beginners", "A Simple Guide to Growing Vegetables at Home",
                           "US", "quick")
    kws = [k["keyword"] for k in res["keywords"]]
    assert "vegetable gardening for beginners" in kws
    assert "dog training book" not in kws + [k["keyword"] for k in res["more_keywords"]]
    top = res["keywords"][0]
    assert top["kos"] > 0 and top["est_daily_sales_top"] == pytest.approx(81.0, abs=0.1)
    assert len(res["seven_boxes"]["boxes"]) == 7
    assert res["stats"]["suggestion_lookups"] == 5 * 27
    assert res["warnings"] == []


def test_report_lifecycle(fake_amazon):
    r = reports.create_report("Vegetable Gardening for Beginners", "", "uk", "quick")
    reports.execute_report(r.id)
    with session_scope() as s:
        row = s.scalar(select(KeywordReport).where(KeywordReport.id == r.id))
        assert row.status == "done" and row.progress == 100 and row.marketplace == "UK"
        assert row.result["keywords"]


def test_report_validation():
    with pytest.raises(ValueError):
        reports.create_report("ab", "", "US", "quick")
    with pytest.raises(ValueError):
        reports.create_report("Valid title", "", "US", "extreme")
