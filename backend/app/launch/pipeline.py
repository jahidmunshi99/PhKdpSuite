"""Launch Planner: a day-by-day pre-launch/launch/post-launch checklist plus a pricing/promo
schedule for one book. Works from just a title/subtitle/category/format/price -- no niche
confirmation or Keyword Research report required -- so it's usable at any stage, including
before a niche has been fully researched. Rule-based templates only, same token-efficient
approach as Title/Listing Builder; the pricing schedule reuses app.pricing.pipeline.calculate()
for real royalty math rather than guessing numbers.
"""
from datetime import date, timedelta

from app.pricing import pipeline as pricing_pipeline

DEFAULT_LAUNCH_LEAD_DAYS = 14  # how far out "today" defaults the launch date to, if none is given
EBOOK_LAUNCH_DISCOUNT = 0.20  # 20% off list price for the first 14 days, ebook only -- a common
                              # indie-launch pattern to build early sales velocity and reviews,
                              # not a KDP requirement


def _fmt(d: date) -> str:
    return d.isoformat()


def _checklist(launch_date: date) -> list[dict]:
    """A fixed template timeline from 14 days before launch to 30 days after. Tasks reference
    this project's own other tools (Keyword Research/Title/Listing/Category/Compliance,
    Rank Tracker, Ads Export) at the points where you'd actually use them."""
    items = [
        ("pre-launch", -14, "Finalize the manuscript/formatting and lock the final title and subtitle."),
        ("pre-launch", -12, "Run Keyword Research on the final title/subtitle (if not already done), "
                             "then Title Builder and Listing Builder off it."),
        ("pre-launch", -10, "Run Category Finder and pick up to 3 categories; run Compliance Checker on "
                             "the finished listing before uploading anything to KDP."),
        ("pre-launch", -7, "Upload the book to KDP in draft: set pricing (see schedule below) and "
                            "categories; order/check a proof copy if this is a print format."),
        ("pre-launch", -5, "Line up launch-day reviewers (ARC readers, email list, beta readers) -- ask "
                            "them to post a review within the first 48 hours of launch."),
        ("pre-launch", -2, "Add the book's ASIN to Rank Tracker's watchlist with your target keywords, "
                            "so day-1 ranking data isn't missed."),
        ("pre-launch", -1, "Publish the listing -- KDP review can take up to 72 hours, so don't leave "
                            "this for launch morning."),
        ("launch", 0, "Launch day: confirm the listing is live, set the launch price (see schedule "
                       "below), and send the launch announcement to your list/socials."),
        ("launch", 1, "Check Rank Tracker for BSR and keyword position; follow up with any reviewers "
                       "who haven't posted yet."),
        ("launch", 3, "Review the early sales/BSR trend in Rank Tracker; if ranking is weak on a target "
                       "keyword, this is a reasonable point to set up Sponsored Products ads (see Ads "
                       "Export)."),
        ("launch", 7, "End of launch week: tally reviews collected so far; this is the usual point to "
                       "set up or review Sponsored Products ads if they aren't already running."),
        ("post-launch", 14, "Raise the ebook price from the launch price to the standard list price "
                             "(see schedule below)."),
        ("post-launch", 21, "Review Rank Tracker's keyword-position trend over the last 3 weeks; adjust "
                             "ad bids or reconsider category choice if ranking hasn't moved."),
        ("post-launch", 30, "First full-month review: compare BSR/price/review history in Rank Tracker "
                             "against this plan and decide whether to keep, adjust, or pause ad spend."),
    ]
    out = []
    for phase, offset, task in items:
        d = launch_date + timedelta(days=offset)
        day_label = "Launch day" if offset == 0 else (f"D{offset}" if offset < 0 else f"Day {offset}")
        out.append({"date": _fmt(d), "day": day_label, "phase": phase, "task": task})
    return out


def _pricing_schedule(format: str, marketplace: str, list_price: float, launch_date: date,
                       **pricing_kwargs) -> dict:
    standard = pricing_pipeline.calculate(format, marketplace, list_price, **pricing_kwargs)
    schedule = []
    if format == "ebook":
        min_price = standard.get("min_list_price") or 0
        raw_launch_price = round(list_price * (1 - EBOOK_LAUNCH_DISCOUNT), 2)
        launch_price = max(raw_launch_price, min_price)
        launch_end = _fmt(launch_date + timedelta(days=13))
        if launch_price < list_price:
            launch_calc = pricing_pipeline.calculate(format, marketplace, launch_price, **pricing_kwargs)
            schedule.append({
                "from_date": _fmt(launch_date), "to_date": launch_end,
                "label": f"Launch price ({int(EBOOK_LAUNCH_DISCOUNT * 100)}% intro discount, first 14 days)",
                "list_price": launch_price, "royalty_per_sale": launch_calc.get("royalty_per_sale"),
            })
        else:
            schedule.append({
                "from_date": _fmt(launch_date), "to_date": launch_end,
                "label": "Launch price (no discount applied -- list price is already at/near the minimum "
                         "viable price for this format/marketplace)",
                "list_price": list_price, "royalty_per_sale": standard.get("royalty_per_sale"),
            })
        schedule.append({
            "from_date": _fmt(launch_date + timedelta(days=14)), "to_date": None,
            "label": "Standard price (from day 14 onward)",
            "list_price": list_price, "royalty_per_sale": standard.get("royalty_per_sale"),
        })
    else:
        schedule.append({
            "from_date": _fmt(launch_date), "to_date": None,
            "label": "Standard price (no intro discount for print -- see note)",
            "list_price": list_price, "royalty_per_sale": standard.get("royalty_per_sale"),
        })
    return {"format": format, "marketplace": marketplace, "standard_calculation": standard, "schedule": schedule}


def generate(
    title: str,
    subtitle: str,
    category: str | None,
    marketplace: str,
    format: str,
    list_price: float,
    *,
    launch_date: date | None = None,
    royalty_option: str = "70",
    file_size_mb: float = 1.0,
    page_count: int | None = None,
    ink_type: str = "black",
    color_tier: str | None = None,
    trim_size: str = "regular",
    expanded_distribution: bool = False,
) -> dict:
    title = (title or "").strip()
    if not title:
        raise ValueError("The book needs a title to build a launch plan around.")
    marketplace = (marketplace or "US").upper()
    launch_date = launch_date or (date.today() + timedelta(days=DEFAULT_LAUNCH_LEAD_DAYS))

    checklist = _checklist(launch_date)
    # Lets a bad price/format/marketplace combo raise ValueError here, same upfront-validation
    # pattern as the other create_* functions, rather than silently producing a plan with no
    # pricing schedule.
    pricing_schedule = _pricing_schedule(
        format, marketplace, list_price, launch_date, royalty_option=royalty_option,
        file_size_mb=file_size_mb, page_count=page_count, ink_type=ink_type,
        color_tier=color_tier, trim_size=trim_size, expanded_distribution=expanded_distribution,
    )

    return {
        "title": title,
        "subtitle": (subtitle or "").strip(),
        "category": (category or "").strip() or None,
        "marketplace": marketplace,
        "launch_date": _fmt(launch_date),
        "checklist": checklist,
        "pricing_schedule": pricing_schedule,
        "notes": [
            "This checklist is a fixed template, not AI-generated or tailored to your specific genre -- "
            "adjust the timing to fit your own production schedule.",
            "The pricing schedule assumes a 20% launch discount on ebooks for the first 14 days, then "
            "the standard list price -- a common indie-launch pattern, not a KDP requirement. Print "
            "formats aren't discounted here since discounting print usually erodes royalty faster than "
            "it's worth.",
            "This plan references Rank Tracker and Ads Export at the points where you'd actually use "
            "them -- it doesn't create tracked books or ad campaigns itself.",
        ],
    }
