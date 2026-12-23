import pytest

from app import reports
from app.db import session_scope
from app.models import KeywordReport
from app.titles import compliance
from app.titles import pipeline as titles_pipeline


def _keywords():
    return [
        {"keyword": "vegetable gardening for beginners", "kos": 82.0, "demand": 70, "relevance": 90,
         "competition": 10},
        {"keyword": "raised bed gardening", "kos": 64.0, "demand": 55, "relevance": 75, "competition": 20},
        {"keyword": "organic vegetable garden", "kos": 58.0, "demand": 50, "relevance": 70, "competition": 25},
        {"keyword": "small space gardening", "kos": 40.0, "demand": 35, "relevance": 60, "competition": 15},
    ]


def _make_done_report(report_id="kr-1", keywords=None):
    with session_scope() as s:
        kr = KeywordReport(
            id=report_id, title="Vegetable Gardening", subtitle="", marketplace="US", depth="quick",
            status="done", progress=100, stage="Done",
            result={"keywords": keywords if keywords is not None else _keywords()},
        )
        s.add(kr)
    return report_id


# ---------- compliance.check ----------

def test_compliance_passes_a_clean_title():
    res = compliance.check("Vegetable Gardening for Beginners", "A Simple Guide to Raised Bed Gardening")
    assert res["passed"] is True
    assert res["violations"] == []


def test_compliance_flags_sales_rank_claim():
    res = compliance.check("Bestselling Guide to Gardening")
    assert res["passed"] is False
    assert any("sales-rank" in v for v in res["violations"])


def test_compliance_flags_promotional_language():
    res = compliance.check("Gardening Guide", "Free Bonus Tips Included")
    assert res["passed"] is False
    assert any("promotional" in v for v in res["violations"])


def test_compliance_flags_placeholder_value():
    res = compliance.check("Untitled", "")
    assert res["passed"] is False
    assert any("placeholder" in v for v in res["violations"])


def test_compliance_flags_html_tags():
    res = compliance.check("<b>Gardening</b> Guide")
    assert res["passed"] is False
    assert any("HTML tags" in v for v in res["violations"])


def test_compliance_flags_punctuation_only_title():
    res = compliance.check("---")
    assert res["passed"] is False
    assert any("punctuation" in v for v in res["violations"])


def test_compliance_flags_combined_length_over_200_chars():
    long_subtitle = "x" * 199
    res = compliance.check("Gardening", long_subtitle)
    assert res["passed"] is False
    assert any("200" in v for v in res["violations"])


def test_compliance_flags_repeated_generic_stuffing():
    res = compliance.check("Gardening Journal Notebook Journal")
    assert res["passed"] is False
    assert any("journal" in v for v in res["violations"])


def test_compliance_rejects_empty_title():
    res = compliance.check("", "A Subtitle")
    assert res["passed"] is False
    assert res["char_count"] == 0


# ---------- titles_pipeline.generate ----------

def test_pipeline_generates_candidates_from_keywords():
    result = titles_pipeline.generate({"keywords": _keywords()})
    assert result["candidates"]
    assert result["stats"]["keywords_considered"] == 4
    for c in result["candidates"]:
        assert c["title"]
        assert "compliance" in c
        assert "keyword_strength" in c


def test_pipeline_rejects_report_with_no_keywords():
    with pytest.raises(ValueError, match="no scored keywords"):
        titles_pipeline.generate({"keywords": []})


def test_pipeline_filters_out_keywords_that_look_like_author_names():
    # Amazon autocomplete data can include a real competing author's name tacked onto a
    # keyword phrase (e.g. "<topic> jill mcsheehy") -- Title Builder must never use that
    # keyword to drive a generated title/subtitle, since KDP prohibits unauthorized
    # references to other authors and the compliance checker can't catch this on its own.
    keywords = _keywords() + [
        {"keyword": "vegetable gardening for beginners jill mcsheehy", "kos": 95.0,
         "demand": 90, "relevance": 95, "competition": 5},
    ]
    result = titles_pipeline.generate({"keywords": keywords})
    for c in result["candidates"]:
        assert "jill" not in c["title"].lower()
        assert "mcsheehy" not in c["title"].lower()
        assert "jill" not in c["subtitle"].lower()
        assert "mcsheehy" not in c["subtitle"].lower()


def test_pipeline_avoids_stacking_a_duplicate_word_from_the_template():
    # A keyword that already contains a word a template would add (e.g. "...handbook" run
    # through "The {kw} Handbook") must not produce "...Handbook Handbook".
    keywords = [
        {"keyword": "vegetable gardening handbook", "kos": 70.0, "demand": 60, "relevance": 80,
         "competition": 10},
        {"keyword": "vegetable gardening essentials", "kos": 50.0, "demand": 45, "relevance": 70,
         "competition": 15},
    ]
    result = titles_pipeline.generate({"keywords": keywords})
    for c in result["candidates"]:
        assert titles_pipeline._has_adjacent_duplicate_word(c["title"]) is False


def test_has_adjacent_duplicate_word_helper():
    assert titles_pipeline._has_adjacent_duplicate_word("The Vegetable Gardening Handbook Handbook") is True
    assert titles_pipeline._has_adjacent_duplicate_word("Vegetable Gardening for Beginners") is False


def test_looks_like_a_persons_name_heuristic():
    assert titles_pipeline._looks_like_a_persons_name("vegetable gardening jill mcsheehy") is True
    assert titles_pipeline._looks_like_a_persons_name("vegetable gardening for beginners") is False
    assert titles_pipeline._looks_like_a_persons_name("gardening") is False


def test_pipeline_candidates_are_sorted_compliant_first():
    result = titles_pipeline.generate({"keywords": _keywords()})
    passed_flags = [c["compliance"]["passed"] for c in result["candidates"]]
    # once a False appears, no True should follow
    if False in passed_flags:
        first_false = passed_flags.index(False)
        assert all(p is False for p in passed_flags[first_false:])


# ---------- reports.create_title_build ----------

def test_create_title_build_end_to_end():
    _make_done_report()
    row = reports.create_title_build("kr-1")
    assert row.keyword_report_id == "kr-1"
    assert row.result["candidates"]
    assert row.result["source"]["book_title"] == "Vegetable Gardening"
    d = reports.title_build_dict(row)
    assert d["status"] == "done"


def test_create_title_build_rejects_missing_report():
    with pytest.raises(ValueError, match="not found"):
        reports.create_title_build("does-not-exist")


def test_create_title_build_rejects_unfinished_report():
    with session_scope() as s:
        kr = KeywordReport(id="kr-running", title="X", subtitle="", marketplace="US", depth="quick",
                           status="running", progress=40, stage="Scoring")
        s.add(kr)
    with pytest.raises(ValueError, match="finished running"):
        reports.create_title_build("kr-running")


def test_create_title_build_respects_max_candidates():
    _make_done_report(report_id="kr-2")
    row = reports.create_title_build("kr-2", max_candidates=2)
    assert len(row.result["candidates"]) <= 2


# ---------- ai_assisted copy mode ----------

def test_pipeline_rejects_ai_assisted_mode_without_config():
    with pytest.raises(ValueError, match="needs a provider configured"):
        titles_pipeline.generate({"keywords": _keywords()}, copy_mode="ai_assisted")


def test_pipeline_ai_assisted_mode_uses_the_configured_provider(monkeypatch):
    def fake_generate_text(system, prompt, *, provider, api_key, model, ollama_base_url, timeout=45.0):
        assert provider == "anthropic"
        assert api_key == "test-key"
        return (
            '[{"title": "Vegetable Gardening for Beginners", "subtitle": "A Simple Guide"}, '
            '{"title": "Raised Bed Gardening", "subtitle": ""}]'
        )

    monkeypatch.setattr(titles_pipeline, "generate_text", fake_generate_text)
    result = titles_pipeline.generate(
        {"keywords": _keywords()}, copy_mode="ai_assisted",
        ai_config={"provider": "anthropic", "api_key": "test-key", "model": None},
    )
    titles = {c["title"] for c in result["candidates"]}
    assert "Vegetable Gardening for Beginners" in titles
    assert "Raised Bed Gardening" in titles
    for c in result["candidates"]:
        assert "compliance" in c


def test_pipeline_ai_assisted_mode_raises_on_bad_json(monkeypatch):
    def fake_generate_text(system, prompt, *, provider, api_key, model, ollama_base_url, timeout=45.0):
        return "not json at all"

    monkeypatch.setattr(titles_pipeline, "generate_text", fake_generate_text)
    with pytest.raises(titles_pipeline.AIError):
        titles_pipeline.generate(
            {"keywords": _keywords()}, copy_mode="ai_assisted",
            ai_config={"provider": "anthropic", "api_key": "test-key", "model": None},
        )


def test_create_title_build_rejects_ai_assisted_mode_without_config():
    _make_done_report(report_id="kr-3")
    with pytest.raises(ValueError, match="needs a provider configured"):
        reports.create_title_build("kr-3", copy_mode="ai_assisted")
