import pytest

from app import reports
from app.compliance import audit, content_policy
from app.db import session_scope
from app.models import KeywordReport, ListingBuild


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


def _make_done_report(report_id="kr-1", title="Vegetable Gardening", subtitle=""):
    with session_scope() as s:
        kr = KeywordReport(
            id=report_id, title=title, subtitle=subtitle, marketplace="US", depth="quick",
            status="done", progress=100, stage="Done", result={"keywords": _keywords()},
        )
        s.add(kr)
    return report_id


def _make_listing_build(build_id="lb-1", result=None):
    with session_scope() as s:
        lb = ListingBuild(id=build_id, keyword_report_id="kr-x", copy_mode="rule_based", result=result or {})
        s.add(lb)
    return build_id


# ---------- content_policy.check ----------

def test_content_policy_passes_clean_text():
    res = content_policy.check("A Simple Guide to Growing Vegetables at Home for busy beginners.")
    assert res["flags"] == []
    assert res["notices"]  # standing notices are always present


def test_content_policy_flags_third_party_brand():
    res = content_policy.check("The Unofficial Disney Coloring Adventure")
    assert any("Disney" in f or "disney" in f for f in res["flags"])


def test_content_policy_flags_sales_rank_and_promotional_language():
    res = content_policy.check("The #1 Bestselling Guide -- buy now at this limited time price")
    joined = " ".join(res["flags"])
    assert "bestselling" in joined.lower() or "#1" in joined
    assert "buy now" in joined.lower() or "limited time" in joined.lower()


def test_content_policy_flags_placeholder_value():
    res = content_policy.check("TBD: a book about untitled things")
    assert any("placeholder value" in f for f in res["flags"])


def test_content_policy_low_content_notice_fires_for_notebook():
    res = content_policy.check("A Gratitude Journal and Daily Planner Notebook")
    assert any("Low content book" in n for n in res["notices"])


def test_content_policy_low_content_notice_suppressed_for_coloring_book():
    res = content_policy.check("A Coloring Notebook for Kids")
    assert not any("Low content book" in n for n in res["notices"])


def test_content_policy_flags_offensive_signal_term():
    res = content_policy.check("This book contains a terrorist manifesto for young readers")
    assert any("content-policy red flag" in f for f in res["flags"])


def test_content_policy_ai_assisted_copy_mode_adds_flag():
    res = content_policy.check("A clean description with no issues.", copy_mode="ai_assisted")
    assert any("AI-assisted" in f for f in res["flags"])


def test_content_policy_rule_based_copy_mode_adds_no_ai_flag():
    res = content_policy.check("A clean description with no issues.", copy_mode="rule_based")
    assert not any("AI-assisted mode" in f for f in res["flags"])


# ---------- audit.generate ----------

def test_audit_from_text_only_runs_content_policy():
    result = audit.generate(raw_text="The Official Disney Guide")
    assert len(result["sections"]) == 1
    assert result["sections"][0]["section"] == "Content policy"
    assert result["passed"] is False


def test_audit_rejects_empty_text():
    with pytest.raises(ValueError, match="Paste some text"):
        audit.generate(raw_text="   ")


def test_audit_rejects_no_source():
    with pytest.raises(ValueError, match="Pick a finished Listing Builder result"):
        audit.generate()


def test_audit_from_listing_build_combines_all_sections():
    listing_result = {
        "title": "Vegetable Gardening for Beginners",
        "subtitle": "A Simple Guide to Growing Vegetables at Home",
        "bullet_points": ["Clear, practical guidance on vegetable gardening"],
        "description_html": "<p>A clear guide to vegetable gardening.</p>",
        "description_compliance": {"passed": True, "violations": [], "warnings": [], "char_count": 40},
        "backend_keywords": [
            {"keyword": "raised bed gardening", "kos": 64.0,
             "compliance": {"passed": True, "violations": [], "warnings": []}},
        ],
        "categories": [{"category": "Gardening & Horticulture", "fit": 4, "opportunity": 0.8}],
        "copy_mode": "rule_based",
    }
    result = audit.build_from_listing_build(listing_result)
    section_names = [s["section"] for s in result["sections"]]
    assert "Title & subtitle" in section_names
    assert "Description" in section_names
    assert any(s.startswith("Backend search keywords") for s in section_names)
    assert any(s.startswith("Categories") for s in section_names)
    assert "Content policy" in section_names
    assert result["passed"] is True


def test_audit_from_listing_build_fails_when_backend_keyword_fails():
    listing_result = {
        "title": "My Book", "subtitle": "", "bullet_points": [],
        "description_html": "<p>Fine.</p>",
        "description_compliance": {"passed": True, "violations": [], "warnings": [], "char_count": 10},
        "backend_keywords": [
            {"keyword": "my book", "kos": 10.0,
             "compliance": {"passed": False, "violations": ["repeats title"], "warnings": []}},
        ],
        "categories": [], "copy_mode": "rule_based",
    }
    result = audit.build_from_listing_build(listing_result)
    assert result["passed"] is False
    bk_section = next(s for s in result["sections"] if s["section"].startswith("Backend search keywords"))
    assert bk_section["passed"] is False


def test_audit_notices_no_categories_when_none_linked():
    listing_result = {
        "title": "My Book", "subtitle": "", "bullet_points": [],
        "description_html": "<p>Fine.</p>",
        "description_compliance": {"passed": True, "violations": [], "warnings": [], "char_count": 10},
        "backend_keywords": [], "categories": [], "copy_mode": "rule_based",
    }
    result = audit.build_from_listing_build(listing_result)
    cat_section = next(s for s in result["sections"] if s["section"].startswith("Categories"))
    assert cat_section["warnings"]


# ---------- reports.create_compliance_check ----------

def test_create_compliance_check_from_listing_build():
    listing_result = {
        "title": "Vegetable Gardening for Beginners", "subtitle": "A Simple Guide",
        "bullet_points": [], "description_html": "<p>Fine.</p>",
        "description_compliance": {"passed": True, "violations": [], "warnings": [], "char_count": 10},
        "backend_keywords": [], "categories": [], "copy_mode": "rule_based",
    }
    build_id = _make_listing_build(result=listing_result)
    row = reports.create_compliance_check(listing_build_id=build_id)
    assert row.listing_build_id == build_id
    assert row.raw_text is None
    d = reports.compliance_check_dict(row)
    assert d["status"] == "done"


def test_create_compliance_check_from_raw_text():
    row = reports.create_compliance_check(raw_text="The Official Disney Guide")
    assert row.listing_build_id is None
    assert row.raw_text == "The Official Disney Guide"
    assert row.result["passed"] is False


def test_create_compliance_check_rejects_missing_listing_build():
    with pytest.raises(ValueError, match="Listing Builder result not found"):
        reports.create_compliance_check(listing_build_id="does-not-exist")


def test_create_compliance_check_rejects_empty_text():
    with pytest.raises(ValueError, match="Paste some text"):
        reports.create_compliance_check(raw_text="   ")


def test_create_compliance_check_rejects_no_source():
    with pytest.raises(ValueError, match="Pick a finished Listing Builder result"):
        reports.create_compliance_check()
