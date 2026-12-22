import pytest

from app import reports
from app.db import session_scope
from app.models import CompetitorReport, NicheReport
from app.pricing import pipeline as pricing_pipeline


def test_ebook_royalty_70_percent():
    row = reports.create_pricing_calculation("ebook", "US", 4.99, royalty_option="70", file_size_mb=2.0)
    assert row.error is None
    res = row.result
    assert res["royalty_rate"] == 0.70
    assert res["delivery_cost"] == pytest.approx(0.30)
    assert res["royalty_per_sale"] == pytest.approx(4.99 * 0.70 - 0.30, abs=0.01)


def test_ebook_royalty_35_percent_has_no_delivery_cost():
    row = reports.create_pricing_calculation("ebook", "US", 1.99, royalty_option="35")
    res = row.result
    assert res["royalty_rate"] == 0.35
    assert res["delivery_cost"] == 0.0


def test_paperback_royalty_tier_crosses_threshold():
    above = reports.create_pricing_calculation(
        "paperback", "US", 9.99, page_count=240, ink_type="black", trim_size="regular",
    ).result
    below = reports.create_pricing_calculation(
        "paperback", "US", 7.99, page_count=240, ink_type="black", trim_size="regular",
    ).result
    assert above["royalty_rate"] == 0.60
    assert below["royalty_rate"] == 0.50
    assert above["printing_cost"] == below["printing_cost"]  # same book, same cost
    assert above["royalty_per_sale"] > below["royalty_per_sale"]


def test_hardcover_disabled_for_canada_and_australia_with_clear_reason():
    with pytest.raises(ValueError, match="Amazon.com"):
        reports.create_pricing_calculation("hardcover", "CA", 24.99, page_count=300, ink_type="black",
                                           trim_size="regular")
    with pytest.raises(ValueError, match="printing-cost table isn't published"):
        reports.create_pricing_calculation("hardcover", "AU", 24.99, page_count=300, ink_type="black",
                                           trim_size="regular")


def test_paperback_and_hardcover_disabled_for_india():
    with pytest.raises(ValueError, match="does not support paperback or hardcover"):
        reports.create_pricing_calculation("paperback", "IN", 9.99, page_count=240, ink_type="black",
                                           trim_size="regular")


def test_invalid_format_rejected():
    with pytest.raises(ValueError):
        reports.create_pricing_calculation("audiobook", "US", 9.99)


def test_price_at_or_below_minimum_is_flagged():
    row = reports.create_pricing_calculation("paperback", "US", 3.99, page_count=240, ink_type="black",
                                              trim_size="regular")
    assert row.result["royalty_per_sale"] < 0
    assert row.result["warnings"]


def test_competitor_median_price_pulled_from_niche_report():
    with session_scope() as s:
        nr = NicheReport(
            id="niche-1", niches=[{"title": "Test Idea", "subtitle": ""}], marketplace="US", depth="quick",
            status="done",
            result={
                "niches": [
                    {"title": "Test Idea", "success_score": 70.0, "entry_barrier": "low",
                     "competitor_summary": {"median_price": 14.99}},
                ],
            },
        )
        s.add(nr)

    row = reports.create_pricing_calculation(
        "paperback", "US", 9.99, page_count=240, ink_type="black", trim_size="regular",
        niche_report_id="niche-1", idea_index=0,
    )
    res = row.result
    assert res["market_median_price"] == 14.99
    assert "royalty_at_market_median" in res
    assert res["suggested_price_range"]["high"] == 14.99


def test_competitor_median_price_pulled_from_competitor_report():
    with session_scope() as s:
        cr = CompetitorReport(
            id="comp-1", keyword="gardening", marketplace="US", depth="quick", status="done",
            result={"summary": {"median_price": 12.50}},
        )
        s.add(cr)

    row = reports.create_pricing_calculation(
        "ebook", "US", 6.99, royalty_option="70", competitor_report_id="comp-1",
    )
    res = row.result
    assert res["market_median_price"] == 12.50


def test_recent_calculations_are_listed(client=None):
    reports.create_pricing_calculation("ebook", "US", 4.99, royalty_option="70")
    from app.db import session_scope as _ss
    from app.models import PricingCalculation
    with _ss() as s:
        count = s.query(PricingCalculation).count()
    assert count >= 1


def test_dispatcher_rejects_unknown_marketplace_cleanly():
    with pytest.raises(ValueError):
        pricing_pipeline.calculate("ebook", "ZZ", 4.99)
