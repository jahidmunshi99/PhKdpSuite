from datetime import date, timedelta

import pytest

from app import reports
from app.launch import pipeline as launch_pipeline


# ---------- launch_pipeline.generate ----------

def test_pipeline_rejects_empty_title():
    with pytest.raises(ValueError, match="title"):
        launch_pipeline.generate("", "", None, "US", "ebook", 9.99)


def test_pipeline_builds_checklist_and_schedule_for_ebook():
    result = launch_pipeline.generate(
        "Journaling for Mental Clarity", "A 30-Day Guide", "Self-Help", "US", "ebook", 9.99,
    )
    assert result["title"] == "Journaling for Mental Clarity"
    assert result["checklist"]
    assert all({"date", "day", "phase", "task"} <= set(item) for item in result["checklist"])
    phases = {item["phase"] for item in result["checklist"]}
    assert phases == {"pre-launch", "launch", "post-launch"}
    sched = result["pricing_schedule"]["schedule"]
    assert len(sched) == 2  # launch-discount window, then standard price
    assert sched[0]["list_price"] < sched[1]["list_price"]
    assert sched[1]["list_price"] == 9.99
    assert result["notes"]


def test_pipeline_defaults_launch_date_14_days_out():
    result = launch_pipeline.generate("My Book", "", None, "US", "ebook", 4.99)
    expected = date.today() + timedelta(days=14)
    assert result["launch_date"] == expected.isoformat()


def test_pipeline_uses_given_launch_date():
    launch_date = date.today() + timedelta(days=30)
    result = launch_pipeline.generate("My Book", "", None, "US", "ebook", 4.99, launch_date=launch_date)
    assert result["launch_date"] == launch_date.isoformat()
    assert result["checklist"][0]["date"] == (launch_date - timedelta(days=14)).isoformat()


def test_pipeline_print_format_has_no_discount_window():
    result = launch_pipeline.generate(
        "My Book", "", None, "US", "paperback", 14.99, page_count=240, ink_type="black",
    )
    sched = result["pricing_schedule"]["schedule"]
    assert len(sched) == 1
    assert sched[0]["list_price"] == 14.99


def test_pipeline_does_not_discount_below_minimum_viable_price():
    # A very low ebook list price can leave no room for a 20% discount without going below
    # KDP's minimum viable price for the format/marketplace -- the launch price must not go
    # below that floor, even if that means skipping the discount.
    result = launch_pipeline.generate("My Book", "", None, "US", "ebook", 0.99, royalty_option="35")
    min_price = result["pricing_schedule"]["standard_calculation"].get("min_list_price") or 0
    launch_entry = result["pricing_schedule"]["schedule"][0]
    assert launch_entry["list_price"] >= min_price


def test_pipeline_rejects_bad_price_via_pricing_calculator():
    with pytest.raises(ValueError):
        launch_pipeline.generate("My Book", "", None, "US", "ebook", -5.0)


# ---------- reports.create_launch_plan ----------

def test_create_launch_plan_end_to_end():
    row = reports.create_launch_plan(
        "Journaling for Mental Clarity", subtitle="A 30-Day Guide", category="Self-Help",
        marketplace="US", format="ebook", list_price=9.99,
    )
    assert row.title == "Journaling for Mental Clarity"
    assert row.result["checklist"]
    d = reports.launch_plan_dict(row)
    assert d["status"] == "done"
    assert d["result"]["launch_date"]


def test_create_launch_plan_rejects_bad_launch_date_format():
    with pytest.raises(ValueError, match="YYYY-MM-DD"):
        reports.create_launch_plan("My Book", marketplace="US", format="ebook", list_price=9.99,
                                    launch_date="not-a-date")


def test_create_launch_plan_rejects_empty_title():
    with pytest.raises(ValueError, match="title"):
        reports.create_launch_plan("", marketplace="US", format="ebook", list_price=9.99)


def test_create_launch_plan_works_without_category_or_subtitle():
    row = reports.create_launch_plan("My Book", marketplace="US", format="ebook", list_price=9.99)
    assert row.category is None
    assert row.subtitle is None
    assert row.result["checklist"]
