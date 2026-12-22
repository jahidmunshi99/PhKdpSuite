"""Competitor Analyzer: given a keyword or niche, profile the books currently ranking for it.

Reuses the same search + product scraping and scoring math as the keyword research
pipeline, but packaged as a standalone competitor-landscape report instead of feeding
into a keyword score.
"""
from typing import Callable

from sqlalchemy.orm import Session

from app import services
from app.keywords.scoring import est_daily_sales, is_big_publisher, search_metrics
from app.scraper.http import BlockedError

DEPTHS = {
    "quick": {"products_cap": 15},
    "deep": {"products_cap": 30},
}

Progress = Callable[[int, str], None]


def estimate_minutes(depth: str) -> int:
    cfg = DEPTHS[depth]
    return max(1, round(cfg["products_cap"] * 5.5 / 60))


def run(session: Session, keyword: str, marketplace: str, depth: str = "quick",
        progress: Progress | None = None) -> dict:
    if depth not in DEPTHS:
        raise ValueError("depth must be 'quick' or 'deep'")
    cfg = DEPTHS[depth]
    progress = progress or (lambda pct, msg: None)
    warnings: list[str] = []
    keyword = " ".join(keyword.lower().split())

    progress(5, f"Searching Amazon for '{keyword}'")
    try:
        search = services.search(session, keyword, marketplace)
    except BlockedError:
        raise ValueError("Amazon blocked the search before any data could be collected. Try again shortly.")
    session.commit()
    organic = [r for r in search["results"] if not r["sponsored"]]
    shortlist = organic[: cfg["products_cap"]]

    products: list[dict] = []
    for i, r in enumerate(shortlist, start=1):
        progress(10 + int(80 * i / max(len(shortlist), 1)), f"Reading book {i} of {len(shortlist)}")
        try:
            products.append(services.product(session, r["asin"], marketplace))
        except BlockedError:
            warnings.append(f"Amazon slowed us down after {i - 1} of {len(shortlist)} books; "
                            "the report uses what was collected.")
            break
        except Exception as exc:
            warnings.append(f"Book page {r['asin']} failed: {exc.__class__.__name__}")
            continue
        session.commit()

    metrics = search_metrics(keyword, search, products)
    rows = []
    for p in products:
        sales = est_daily_sales(p.get("bsr"))
        rows.append(
            {
                "asin": p["asin"],
                "title": p.get("title"),
                "authors": p.get("authors"),
                "publisher": p.get("publisher"),
                "big_publisher": is_big_publisher(p.get("publisher")),
                "book_format": p.get("book_format"),
                "price": p.get("price"),
                "page_count": p.get("page_count"),
                "publication_date": str(p["publication_date"]) if p.get("publication_date") else None,
                "rating": p.get("rating"),
                "review_count": p.get("review_count"),
                "bsr": p.get("bsr"),
                "bsr_category": p.get("bsr_category"),
                "est_daily_sales": round(sales, 1) if sales is not None else None,
            }
        )
    rows.sort(key=lambda r: (r["bsr"] is None, r["bsr"] or 0))

    competition = metrics["competition"]
    barrier = "high" if competition >= 0.6 else "medium" if competition >= 0.35 else "low"

    price_note = f"${metrics['median_price']:.2f}" if metrics["median_price"] else "unknown"
    reviews_note = int(metrics["median_reviews"]) if metrics["median_reviews"] is not None else "unknown"
    notes = [
        f"{len(rows)} competing books analysed out of {metrics.get('total_results') or 'an unknown number of'} "
        "total search results.",
        f"Median competitor price: {price_note}; median reviews: {reviews_note}.",
        f"{round(metrics['big_publisher_share'] * 100)}% of these books are from a large publisher.",
        f"{round(metrics['new_entrant_share'] * 100)}% were published in the last 6 months — "
        "how fast new competitors keep showing up.",
        "Sales estimates use a provisional BSR curve until Stage 2 calibrates it with real sales data.",
    ]
    progress(100, "Done")
    return {
        "input": {"keyword": keyword, "marketplace": marketplace.upper(), "depth": depth},
        "summary": metrics,
        "entry_barrier": barrier,
        "books": rows,
        "warnings": warnings,
        "notes": notes,
    }
