"""Ads Export: builds an Amazon Ads Sponsored Products "Create" bulksheet CSV for a new manual-
targeting campaign, from an already-finished Keyword Research report's scored keywords. Bid
suggestions are a rule-based formula over each keyword's Keyword Opportunity Score (KOS) and
competition index -- no AI, no live Amazon Advertising API call (this project doesn't have
Advertising API access set up).

The column set here follows Amazon's long-documented required fields for creating a new
Sponsored Products campaign via Bulksheets (Product/Entity/Operation, plus the Campaign/Ad
Group/Keyword fields; new entities are linked by matching Campaign Name/Ad Group Name text
since they don't have IDs yet). Amazon periodically adds new OPTIONAL columns to its own
bulksheet template (for example an "Off-Amazon ad serving" column added mid-2026) -- cross-check
this file's headers against your account's current downloaded template before uploading, in case
a newer column has since become required.
"""
import csv
import io
from datetime import date

MATCH_TYPES = ("Exact", "Phrase", "Broad")
MATCH_TYPE_BID_MULTIPLIER = {"Exact": 1.0, "Phrase": 0.85, "Broad": 0.7}

MIN_BID = 0.02
BASE_BID = 0.30
MAX_BID = 2.50

CSV_COLUMNS = [
    "Product", "Entity", "Operation", "Campaign Name", "Start Date", "End Date",
    "Targeting Type", "State", "Daily Budget", "Bidding Strategy",
    "SKU/ASIN", "Ad Group Name", "Ad Group Default Bid", "Bid", "Keyword Text", "Match Type",
]


def _suggest_bid(kw: dict) -> float:
    """Rule-based starting bid: scales with the keyword's opportunity score (kos, roughly 0-50 in
    practice here) and how much competition there is for it (0-1) -- a keyword that's both a good
    opportunity AND contested needs a higher bid to actually win placement, not just a high KOS
    alone. This is a day-1 starting point for a brand-new campaign with no performance data yet,
    not a substitute for adjusting bids once real click/conversion data comes in."""
    kos_norm = min((kw.get("kos") or 0) / 50.0, 1.0)
    competition = kw.get("competition") or 0.0
    bid = BASE_BID + 0.9 * competition + 0.3 * kos_norm
    return round(max(MIN_BID, min(bid, MAX_BID)), 2)


def _select_keywords(keywords: list[dict], limit: int) -> list[dict]:
    scored = [k for k in keywords if (k.get("kos") or 0) > 0]
    scored.sort(key=lambda k: k["kos"], reverse=True)
    return scored[:limit]


def build_rows(campaign_name: str, keywords: list[dict], daily_budget: float,
               sku_or_asin: str | None = None, start_date: date | None = None,
               max_keywords: int = 25) -> list[dict]:
    start_date = start_date or date.today()
    start_str = start_date.strftime("%Y%m%d")
    ad_group_name = "Launch Keywords"

    selected = _select_keywords(keywords, max_keywords)
    ad_group_default_bid = round(
        sum(_suggest_bid(k) for k in selected) / len(selected), 2
    ) if selected else BASE_BID

    rows: list[dict] = [
        {
            "Product": "Sponsored Products", "Entity": "Campaign", "Operation": "Create",
            "Campaign Name": campaign_name, "Start Date": start_str, "End Date": "",
            "Targeting Type": "Manual", "State": "Enabled", "Daily Budget": f"{daily_budget:.2f}",
            "Bidding Strategy": "Dynamic bids - down only",
        },
        {
            "Product": "Sponsored Products", "Entity": "Ad Group", "Operation": "Create",
            "Campaign Name": campaign_name, "Ad Group Name": ad_group_name,
            "Ad Group Default Bid": f"{ad_group_default_bid:.2f}", "State": "Enabled",
        },
    ]
    if sku_or_asin:
        rows.append({
            "Product": "Sponsored Products", "Entity": "Product Ad", "Operation": "Create",
            "Campaign Name": campaign_name, "Ad Group Name": ad_group_name,
            "SKU/ASIN": sku_or_asin, "State": "Enabled",
        })
    for kw in selected:
        base_bid = _suggest_bid(kw)
        for match_type in MATCH_TYPES:
            rows.append({
                "Product": "Sponsored Products", "Entity": "Keyword", "Operation": "Create",
                "Campaign Name": campaign_name, "Ad Group Name": ad_group_name,
                "Keyword Text": kw["keyword"], "Match Type": match_type,
                "Bid": f"{round(base_bid * MATCH_TYPE_BID_MULTIPLIER[match_type], 2):.2f}",
                "State": "Enabled",
            })
    return rows


def rows_to_csv(rows: list[dict]) -> str:
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=CSV_COLUMNS, extrasaction="ignore")
    writer.writeheader()
    for row in rows:
        writer.writerow({col: row.get(col, "") for col in CSV_COLUMNS})
    return buf.getvalue()


def generate(report_result: dict, campaign_name: str, marketplace: str, daily_budget: float,
             sku_or_asin: str | None = None, max_keywords: int = 25) -> dict:
    if daily_budget <= 0:
        raise ValueError("Daily budget must be greater than 0.")
    if max_keywords < 1:
        raise ValueError("max_keywords must be at least 1.")
    campaign_name = (campaign_name or "").strip()
    if not campaign_name:
        raise ValueError("Give the campaign a name.")
    keywords = report_result.get("keywords") or []
    if not keywords:
        raise ValueError("This Keyword Research report has no scored keywords to build ads from.")

    rows = build_rows(campaign_name, keywords, daily_budget, sku_or_asin=sku_or_asin,
                       max_keywords=max_keywords)
    csv_text = rows_to_csv(rows)
    keyword_rows = [r for r in rows if r["Entity"] == "Keyword"]

    return {
        "campaign_name": campaign_name, "marketplace": marketplace, "daily_budget": daily_budget,
        "sku_or_asin": sku_or_asin, "keyword_count": len({r["Keyword Text"] for r in keyword_rows}),
        "row_count": len(rows), "csv": csv_text,
        "preview_rows": rows[: min(len(rows), 12)],
        "notes": [
            "Bids are a rule-based starting point from each keyword's Keyword Opportunity Score and "
            "competition -- not based on live Amazon Ads auction data (no Advertising API access is "
            "set up for this project). Treat these as a day-1 starting bid, not a final answer; adjust "
            "based on real impressions/clicks once the campaign has run for a week or two.",
            "This file follows Amazon's documented required fields for creating a new Sponsored "
            "Products campaign via Bulksheets. Amazon adds optional columns to its own template "
            "periodically -- download your account's current bulksheet template and compare headers "
            "before uploading, in case a newer column has since become required.",
            "SKU/ASIN is left blank unless you provide one -- no Product Ad row is generated for an "
            "unpublished book. Add your SKU/ASIN manually once the book is live, or re-run this export "
            "with it filled in.",
        ],
    }
