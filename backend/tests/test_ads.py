import csv
import io

import pytest

from app import reports
from app.ads import pipeline as ads_pipeline
from app.db import session_scope
from app.models import KeywordReport


def _keywords():
    return [
        {"keyword": "vegetable gardening for beginners", "kos": 82.0, "demand": 0.70, "relevance": 0.90,
         "competition": 0.10},
        {"keyword": "raised bed gardening", "kos": 64.0, "demand": 0.55, "relevance": 0.75, "competition": 0.20},
        {"keyword": "organic vegetable garden", "kos": 58.0, "demand": 0.50, "relevance": 0.70, "competition": 0.25},
        {"keyword": "small space gardening", "kos": 40.0, "demand": 0.35, "relevance": 0.60, "competition": 0.15},
        {"keyword": "zero kos keyword", "kos": 0.0, "demand": 0.0, "relevance": 0.0, "competition": 0.0},
    ]


def _make_done_report(report_id="kr-1", keywords=None, title="Vegetable Gardening"):
    with session_scope() as s:
        kr = KeywordReport(
            id=report_id, title=title, subtitle="", marketplace="US", depth="quick",
            status="done", progress=100, stage="Done",
            result={"keywords": keywords if keywords is not None else _keywords()},
        )
        s.add(kr)
    return report_id


# ---------- ads_pipeline.generate ----------

def test_pipeline_rejects_no_keywords():
    with pytest.raises(ValueError, match="no scored keywords"):
        ads_pipeline.generate({"keywords": []}, "My Campaign", "US", 10.0)


def test_pipeline_rejects_bad_budget():
    with pytest.raises(ValueError, match="budget"):
        ads_pipeline.generate({"keywords": _keywords()}, "My Campaign", "US", 0)


def test_pipeline_rejects_empty_campaign_name():
    with pytest.raises(ValueError, match="campaign"):
        ads_pipeline.generate({"keywords": _keywords()}, "  ", "US", 10.0)


def test_pipeline_excludes_zero_kos_keywords():
    result = ads_pipeline.generate({"keywords": _keywords()}, "My Campaign", "US", 10.0)
    keyword_texts = {r["Keyword Text"] for r in result["preview_rows"] if r["Entity"] == "Keyword"}
    assert "zero kos keyword" not in keyword_texts


def test_pipeline_generates_campaign_and_ad_group_and_keyword_rows():
    result = ads_pipeline.generate({"keywords": _keywords()}, "My Campaign", "US", 10.0, max_keywords=2)
    rows = result["preview_rows"]
    entities = [r["Entity"] for r in rows]
    assert entities[0] == "Campaign"
    assert entities[1] == "Ad Group"
    assert entities.count("Keyword") == 2 * 3  # 2 keywords x 3 match types (Exact/Phrase/Broad)
    assert result["keyword_count"] == 2
    campaign_row = rows[0]
    assert campaign_row["Campaign Name"] == "My Campaign"
    assert campaign_row["Daily Budget"] == "10.00"


def test_pipeline_includes_product_ad_row_only_with_sku():
    without_sku = ads_pipeline.generate({"keywords": _keywords()}, "My Campaign", "US", 10.0)
    with_sku = ads_pipeline.generate({"keywords": _keywords()}, "My Campaign", "US", 10.0, sku_or_asin="B0EXAMPLE")
    assert "Product Ad" not in [r["Entity"] for r in without_sku["preview_rows"]]
    assert "Product Ad" in [r["Entity"] for r in with_sku["preview_rows"]]


def test_pipeline_bid_scales_with_competition_and_kos():
    high = ads_pipeline._suggest_bid({"kos": 50.0, "competition": 1.0})
    low = ads_pipeline._suggest_bid({"kos": 0.0, "competition": 0.0})
    assert high > low
    assert ads_pipeline.MIN_BID <= low <= ads_pipeline.MAX_BID
    assert ads_pipeline.MIN_BID <= high <= ads_pipeline.MAX_BID


def test_pipeline_match_type_bids_are_ordered_exact_phrase_broad():
    result = ads_pipeline.generate({"keywords": _keywords()}, "My Campaign", "US", 10.0, max_keywords=1)
    kw_rows = [r for r in result["preview_rows"] if r["Entity"] == "Keyword"]
    by_match = {r["Match Type"]: float(r["Bid"]) for r in kw_rows}
    assert by_match["Exact"] >= by_match["Phrase"] >= by_match["Broad"]


def test_csv_output_is_valid_and_has_expected_columns():
    result = ads_pipeline.generate({"keywords": _keywords()}, "My Campaign", "US", 10.0)
    reader = csv.DictReader(io.StringIO(result["csv"]))
    rows = list(reader)
    assert reader.fieldnames == ads_pipeline.CSV_COLUMNS
    assert len(rows) == result["row_count"]


# ---------- reports.create_ads_export ----------

def test_create_ads_export_end_to_end():
    _make_done_report()
    row = reports.create_ads_export("kr-1", daily_budget=15.0)
    assert row.keyword_report_id == "kr-1"
    assert row.campaign_name == "Vegetable Gardening - Launch"
    assert row.result["row_count"] > 0
    d = reports.ads_export_dict(row)
    assert d["status"] == "done"


def test_create_ads_export_uses_given_campaign_name():
    _make_done_report(report_id="kr-2")
    row = reports.create_ads_export("kr-2", campaign_name="Custom Campaign", daily_budget=5.0)
    assert row.campaign_name == "Custom Campaign"


def test_create_ads_export_rejects_missing_report():
    with pytest.raises(ValueError, match="not found"):
        reports.create_ads_export("does-not-exist", daily_budget=10.0)


def test_create_ads_export_rejects_unfinished_report():
    with session_scope() as s:
        kr = KeywordReport(id="kr-running", title="X", subtitle="", marketplace="US", depth="quick",
                           status="running", progress=40, stage="Scoring")
        s.add(kr)
    with pytest.raises(ValueError, match="finished running"):
        reports.create_ads_export("kr-running", daily_budget=10.0)
