import pytest

from app import reports
from app.db import session_scope
from app.listings import compliance
from app.listings import pipeline as listings_pipeline
from app.models import CategoryReport, KeywordReport, TitleBuild


def _keywords():
    return [
        {"keyword": "vegetable gardening for beginners", "kos": 82.0, "demand": 70, "relevance": 90,
         "competition": 10},
        {"keyword": "raised bed gardening", "kos": 64.0, "demand": 55, "relevance": 75, "competition": 20},
        {"keyword": "organic vegetable garden", "kos": 58.0, "demand": 50, "relevance": 70, "competition": 25},
        {"keyword": "small space gardening", "kos": 40.0, "demand": 35, "relevance": 60, "competition": 15},
        {"keyword": "companion planting tips", "kos": 36.0, "demand": 30, "relevance": 55, "competition": 20},
        {"keyword": "soil preparation guide", "kos": 30.0, "demand": 25, "relevance": 50, "competition": 25},
    ]


def _make_done_report(report_id="kr-1", keywords=None, title="Vegetable Gardening", subtitle=""):
    with session_scope() as s:
        kr = KeywordReport(
            id=report_id, title=title, subtitle=subtitle, marketplace="US", depth="quick",
            status="done", progress=100, stage="Done",
            result={"keywords": keywords if keywords is not None else _keywords()},
        )
        s.add(kr)
    return report_id


def _make_done_category_report(report_id="cat-1"):
    with session_scope() as s:
        cr = CategoryReport(
            id=report_id, title="Vegetable Gardening", subtitle="", marketplace="US", depth="quick",
            status="done", progress=100, stage="Done",
            result={"categories": [
                {"category": "Gardening & Horticulture", "node_id": "n1", "fit": 4, "opportunity": 0.8},
                {"category": "Vegetables", "node_id": "n2", "fit": 3, "opportunity": 0.6},
                {"category": "Organic Gardening", "node_id": "n3", "fit": 2, "opportunity": 0.5},
            ]},
        )
        s.add(cr)
    return report_id


# ---------- compliance.check_description ----------

def test_description_passes_a_clean_description():
    html = "<b>My Book</b><br><br>A clear guide.<br><br><ul><li>Tip one</li><li>Tip two</li></ul>"
    res = compliance.check_description(html)
    assert res["passed"] is True
    assert res["violations"] == []


def test_description_flags_unsupported_html_tag():
    res = compliance.check_description("<div>Hello</div>")
    assert res["passed"] is False
    assert any("unsupported HTML tag" in v for v in res["violations"])


def test_description_flags_url():
    res = compliance.check_description("Visit www.example.com for more.")
    assert res["passed"] is False
    assert any("URL" in v for v in res["violations"])


def test_description_flags_email():
    res = compliance.check_description("Contact me at author@example.com.")
    assert res["passed"] is False
    assert any("email" in v for v in res["violations"])


def test_description_flags_review_request():
    res = compliance.check_description("Please leave a review if you enjoyed this book.")
    assert res["passed"] is False
    assert any("review" in v for v in res["violations"])


def test_description_flags_promotional_language():
    res = compliance.check_description("Get this book for free today.")
    assert res["passed"] is False
    assert any("promotional" in v for v in res["violations"])


def test_description_flags_over_length():
    long_text = "x" * 4001
    res = compliance.check_description(long_text)
    assert res["passed"] is False
    assert any("4000" in v for v in res["violations"])


def test_description_rejects_empty():
    res = compliance.check_description("")
    assert res["passed"] is False
    assert res["char_count"] == 0


# ---------- compliance.check_backend_keyword ----------

def test_backend_keyword_passes_a_clean_keyword():
    res = compliance.check_backend_keyword("companion planting tips", exclude_words={"vegetable", "gardening"})
    assert res["passed"] is True


def test_backend_keyword_flags_overlap_with_title():
    res = compliance.check_backend_keyword("vegetable gardening tips", exclude_words={"vegetable", "gardening"})
    assert res["passed"] is False
    assert any("already covered" in v for v in res["violations"])


def test_backend_keyword_flags_over_length():
    res = compliance.check_backend_keyword("x" * 51, exclude_words=set())
    assert res["passed"] is False
    assert any("50" in v for v in res["violations"])


def test_backend_keyword_flags_quotation_marks():
    res = compliance.check_backend_keyword('"exact phrase"', exclude_words=set())
    assert res["passed"] is False
    assert any("quotation" in v for v in res["violations"])


def test_backend_keyword_flags_amazon_program_name():
    res = compliance.check_backend_keyword("kindle unlimited reads", exclude_words=set())
    assert res["passed"] is False
    assert any("Amazon program name" in v for v in res["violations"])


def test_backend_keyword_flags_generic_category_word():
    res = compliance.check_backend_keyword("book", exclude_words=set())
    assert res["passed"] is False
    assert any("generic category word" in v for v in res["violations"])


# ---------- listings_pipeline.generate ----------

def test_pipeline_generates_a_full_listing():
    result = listings_pipeline.generate({"keywords": _keywords()}, "Vegetable Gardening", "")
    assert result["title"] == "Vegetable Gardening"
    assert result["bullet_points"]
    assert result["description_html"]
    assert result["backend_keywords"]
    assert len(result["backend_keywords"]) <= 7
    assert result["categories"] == []


def test_pipeline_rejects_report_with_no_keywords():
    with pytest.raises(ValueError, match="no scored keywords"):
        listings_pipeline.generate({"keywords": []}, "Vegetable Gardening", "")


def test_pipeline_rejects_empty_title():
    with pytest.raises(ValueError, match="needs a title"):
        listings_pipeline.generate({"keywords": _keywords()}, "", "")


def test_pipeline_rejects_ai_assisted_mode_without_config():
    with pytest.raises(ValueError, match="needs a provider configured"):
        listings_pipeline.generate({"keywords": _keywords()}, "Vegetable Gardening", "", copy_mode="ai_assisted")


def test_pipeline_ai_assisted_mode_uses_the_configured_provider(monkeypatch):
    def fake_generate_text(system, prompt, *, provider, api_key, model, ollama_base_url, timeout=45.0):
        assert provider == "openai"
        assert api_key == "test-key"
        return '{"bullets": ["Bullet one", "Bullet two", "Bullet three"], "description": "<b>Hi</b><br><br>Body text."}'

    monkeypatch.setattr(listings_pipeline, "generate_text", fake_generate_text)
    result = listings_pipeline.generate(
        {"keywords": _keywords()}, "Vegetable Gardening", "",
        copy_mode="ai_assisted", ai_config={"provider": "openai", "api_key": "test-key", "model": None},
    )
    assert result["bullet_points"] == ["Bullet one", "Bullet two", "Bullet three"]
    assert result["description_html"] == "<b>Hi</b><br><br>Body text."
    assert result["description_compliance"]["passed"] is True


def test_pipeline_ai_assisted_mode_raises_on_bad_json(monkeypatch):
    def fake_generate_text(system, prompt, *, provider, api_key, model, ollama_base_url, timeout=45.0):
        return "not json at all"

    monkeypatch.setattr(listings_pipeline, "generate_text", fake_generate_text)
    with pytest.raises(listings_pipeline.AIError):
        listings_pipeline.generate(
            {"keywords": _keywords()}, "Vegetable Gardening", "",
            copy_mode="ai_assisted", ai_config={"provider": "openai", "api_key": "test-key", "model": None},
        )


def test_pipeline_rejects_unknown_copy_mode():
    with pytest.raises(ValueError, match="copy_mode"):
        listings_pipeline.generate({"keywords": _keywords()}, "Vegetable Gardening", "", copy_mode="bogus")


def test_pipeline_backend_keywords_do_not_overlap_title_words():
    result = listings_pipeline.generate({"keywords": _keywords()}, "Vegetable Gardening", "")
    title_words = {"vegetable", "gardening"}
    for kw in result["backend_keywords"]:
        assert not (set(kw["keyword"].lower().split()) <= title_words)


def test_select_backend_keywords_prefers_zero_overlap_over_partial_overlap():
    # Real bug (caught live): when nearly every keyword in the pool shares a word with the
    # title/subtitle, the selector must pick the keywords with the LEAST overlap first, rather
    # than just excluding keywords that are a full subset of the excluded words -- otherwise
    # every backend keyword can end up failing compliance (as it did in a live run: 7/7 FAIL,
    # each one repeating a title/subtitle word) even though cleaner keywords existed in the pool.
    keywords = [
        {"keyword": "vegetable gardening essentials", "kos": 90.0},  # overlaps "vegetable", "gardening"
        {"keyword": "companion planting tips", "kos": 10.0},         # zero overlap
        {"keyword": "soil preparation guide", "kos": 5.0},           # zero overlap
    ]
    exclude_words = {"vegetable", "gardening", "beginners"}
    selected = listings_pipeline._select_backend_keywords(keywords, exclude_words, limit=2)
    selected_kws = [k["keyword"] for k in selected]
    assert "companion planting tips" in selected_kws
    assert "soil preparation guide" in selected_kws
    assert "vegetable gardening essentials" not in selected_kws


def test_pipeline_backend_keywords_pass_compliance_when_clean_keywords_exist():
    # _keywords() already includes "companion planting tips" and "soil preparation guide",
    # which share no word with "Vegetable Gardening" -- at least one backend keyword should
    # come back compliant rather than all of them failing.
    result = listings_pipeline.generate({"keywords": _keywords()}, "Vegetable Gardening", "")
    assert any(k["compliance"]["passed"] for k in result["backend_keywords"])


def test_pipeline_filters_out_keywords_that_look_like_author_names():
    keywords = _keywords() + [
        {"keyword": "vegetable gardening jill mcsheehy", "kos": 95.0, "demand": 90, "relevance": 95,
         "competition": 5},
    ]
    result = listings_pipeline.generate({"keywords": keywords}, "Vegetable Gardening", "")
    all_kw_text = " ".join(k["keyword"] for k in result["backend_keywords"]).lower()
    assert "jill" not in all_kw_text
    assert "mcsheehy" not in result["description_html"].lower()


def test_pipeline_uses_category_result_when_given():
    category_result = {"categories": [
        {"category": "Gardening & Horticulture", "node_id": "n1", "fit": 4, "opportunity": 0.8},
        {"category": "Vegetables", "node_id": "n2", "fit": 3, "opportunity": 0.6},
    ]}
    result = listings_pipeline.generate({"keywords": _keywords()}, "Vegetable Gardening", "",
                                         category_result=category_result)
    assert len(result["categories"]) == 2
    assert result["categories"][0]["category"] == "Gardening & Horticulture"


def test_pipeline_respects_max_bullets():
    result = listings_pipeline.generate({"keywords": _keywords()}, "Vegetable Gardening", "", max_bullets=3)
    assert len(result["bullet_points"]) <= 3


# ---------- reports.create_listing_build ----------

def test_create_listing_build_end_to_end():
    _make_done_report()
    row = reports.create_listing_build("kr-1")
    assert row.keyword_report_id == "kr-1"
    assert row.result["title"] == "Vegetable Gardening"
    d = reports.listing_build_dict(row)
    assert d["status"] == "done"


def test_create_listing_build_rejects_missing_report():
    with pytest.raises(ValueError, match="not found"):
        reports.create_listing_build("does-not-exist")


def test_create_listing_build_rejects_unfinished_report():
    with session_scope() as s:
        kr = KeywordReport(id="kr-running", title="X", subtitle="", marketplace="US", depth="quick",
                           status="running", progress=40, stage="Scoring")
        s.add(kr)
    with pytest.raises(ValueError, match="finished running"):
        reports.create_listing_build("kr-running")


def test_create_listing_build_uses_title_build_when_given():
    _make_done_report(report_id="kr-2")
    with session_scope() as s:
        tb = TitleBuild(
            id="tb-1", keyword_report_id="kr-2",
            result={"candidates": [{"title": "The Vegetable Gardening Handbook",
                                     "subtitle": "A Beginner's Guide", "compliance": {"passed": True},
                                     "keyword_strength": 10.0, "based_on_keyword": "vegetable gardening"}]},
        )
        s.add(tb)
    row = reports.create_listing_build("kr-2", title_build_id="tb-1")
    assert row.result["title"] == "The Vegetable Gardening Handbook"
    assert row.result["subtitle"] == "A Beginner's Guide"


def test_create_listing_build_rejects_missing_title_build():
    _make_done_report(report_id="kr-3")
    with pytest.raises(ValueError, match="Title Builder result not found"):
        reports.create_listing_build("kr-3", title_build_id="does-not-exist")


def test_create_listing_build_uses_category_report_when_given():
    _make_done_report(report_id="kr-4")
    _make_done_category_report(report_id="cat-1")
    row = reports.create_listing_build("kr-4", category_report_id="cat-1")
    assert len(row.result["categories"]) == 3
    assert row.result["categories"][0]["category"] == "Gardening & Horticulture"


def test_create_listing_build_rejects_missing_category_report():
    _make_done_report(report_id="kr-5")
    with pytest.raises(ValueError, match="Category Finder report not found"):
        reports.create_listing_build("kr-5", category_report_id="does-not-exist")


def test_create_listing_build_rejects_ai_assisted_mode_without_config():
    _make_done_report(report_id="kr-6")
    with pytest.raises(ValueError, match="needs a provider configured"):
        reports.create_listing_build("kr-6", copy_mode="ai_assisted")
