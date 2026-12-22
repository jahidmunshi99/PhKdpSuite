"""Category Finder: which Amazon sub-categories fit a book, and how competitive each is.

Looks at the categories your real competitors (the top search results for your book's
own topic) already rank in — that's "fit". For the categories that come up most, it then
checks that category's own Best Sellers page to see how hard it would be to break into —
that's "opportunity": a category where several top-ranked books still have few reviews is
one a new book has a real shot at.
"""
import math
from collections import Counter
from typing import Callable

from sqlalchemy.orm import Session

from app import services
from app.keywords.text import make_seeds
from app.scraper.http import BlockedError

DEPTHS = {
    "quick": {"products_cap": 10, "categories_cap": 3, "top_n": 20},
    "deep": {"products_cap": 20, "categories_cap": 6, "top_n": 30},
}

Progress = Callable[[int, str], None]


def estimate_minutes(depth: str) -> int:
    cfg = DEPTHS[depth]
    seconds = cfg["products_cap"] * 5.5 + cfg["categories_cap"] * 5.5
    return max(1, round(seconds / 60))


def _category_metrics(top_books: list[dict]) -> dict:
    reviews = [b["review_count"] for b in top_books if b.get("review_count") is not None]
    prices = [b["price"] for b in top_books if b.get("price") is not None]
    avg_reviews = sum(reviews) / len(reviews) if reviews else None
    low_review = sum(1 for r in reviews if r < 50)
    low_review_share = low_review / len(top_books) if top_books else 0.0
    barrier = round(min(1.0, math.log10(1 + (avg_reviews or 0)) / math.log10(1 + 2000)), 3)
    opportunity = round(max(0.0, min(1.0, 0.65 * low_review_share + 0.35 * (1 - barrier))), 3)
    return {
        "books_checked": len(top_books),
        "avg_reviews": round(avg_reviews, 1) if avg_reviews is not None else None,
        "median_price": round(sorted(prices)[len(prices) // 2], 2) if prices else None,
        "low_review_books_in_top": low_review,
        "competitiveness": barrier,
        "opportunity": opportunity,
    }


def run(session: Session, title: str, subtitle: str, marketplace: str, depth: str = "quick",
        progress: Progress | None = None) -> dict:
    if depth not in DEPTHS:
        raise ValueError("depth must be 'quick' or 'deep'")
    cfg = DEPTHS[depth]
    progress = progress or (lambda pct, msg: None)
    warnings: list[str] = []

    seeds = make_seeds(title, subtitle, 3)
    seed = seeds[0] if seeds else " ".join((title or "").split()[:4])
    if not seed:
        raise ValueError("Could not find usable words in the title and subtitle.")

    progress(5, f"Searching Amazon for '{seed}'")
    try:
        search = services.search(session, seed, marketplace)
    except BlockedError:
        raise ValueError("Amazon blocked the search before any data could be collected. Try again shortly.")
    session.commit()
    organic = [r for r in search["results"] if not r["sponsored"]][: cfg["products_cap"]]

    category_hits: Counter = Counter()
    category_names: dict[str, str] = {}
    products_checked = 0
    for i, r in enumerate(organic, start=1):
        progress(10 + int(30 * i / max(len(organic), 1)), f"Reading competing book {i} of {len(organic)}")
        try:
            p = services.product(session, r["asin"], marketplace)
        except BlockedError:
            warnings.append(f"Amazon slowed us down after {products_checked} competing books; "
                            "the report uses what was collected.")
            break
        except Exception as exc:
            warnings.append(f"Book page {r['asin']} failed: {exc.__class__.__name__}")
            continue
        products_checked += 1
        session.commit()
        for entry in p.get("category_ranks") or []:
            node_id = entry.get("node_id")
            if node_id:
                category_hits[node_id] += 1
                category_names[node_id] = entry["category"]

    if not category_hits:
        warnings.append("No sub-category links were found on the competing books' pages.")

    candidates = category_hits.most_common(cfg["categories_cap"])
    categories = []
    for i, (node_id, hits) in enumerate(candidates, start=1):
        progress(45 + int(50 * i / max(len(candidates), 1)), f"Checking category '{category_names[node_id]}'")
        try:
            listing = services.bestsellers(session, node_id, marketplace)
        except BlockedError:
            warnings.append(f"Amazon slowed us down while checking categories; "
                            f"{i - 1} of {len(candidates)} checked.")
            break
        except Exception as exc:
            warnings.append(f"Category {node_id} failed: {exc.__class__.__name__}")
            continue
        session.commit()
        top_books = listing["results"][: cfg["top_n"]]
        metrics = _category_metrics(top_books)
        categories.append(
            {
                "node_id": node_id,
                "category": category_names[node_id],
                "fit": hits,
                "fit_note": f"{hits} of {products_checked} competing books rank in this category",
                **metrics,
            }
        )

    categories.sort(key=lambda c: c["opportunity"], reverse=True)
    progress(100, "Done")
    return {
        "input": {"title": title, "subtitle": subtitle, "marketplace": marketplace.upper(), "depth": depth},
        "seed_used": seed,
        "competing_books_checked": products_checked,
        "categories": categories,
        "warnings": warnings,
        "notes": [
            "\"fit\" = how many of your competitors' books already rank in that category — "
            "the more, the more it genuinely matches your book's own topic.",
            "\"opportunity\" favours categories where several top-ranked books still have few "
            "reviews, meaning a new book has a real shot at breaking into the top ranks.",
            "KDP currently lets you pick 3 categories per book format. Use this list to pick a mix: "
            "at least one category that clearly and honestly fits your book, plus one with real opportunity.",
        ],
    }
