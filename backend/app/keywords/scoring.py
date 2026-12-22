"""Keyword metrics and the Keyword Opportunity Score (KOS), as defined in the master plan."""
import math
import statistics
from datetime import date

# Provisional BSR -> daily sales curve (sales = A * BSR^-B), used until Stage 2 calibrates it
# with real sales data. Gives ~100/day at BSR 1,000 and ~1/day at BSR 100,000.
CURVE_A = 100_000.0
CURVE_B = 1.0

BIG_PUBLISHERS = (
    "penguin", "random house", "harpercollins", "harper", "simon & schuster", "simon and schuster",
    "hachette", "macmillan", "st. martin", "wiley", "dk", "scholastic", "workman", "national geographic",
    "oxford university press", "little, brown", "houghton", "clarkson potter", "ten speed", "chronicle",
)


def est_daily_sales(bsr: int | None) -> float | None:
    if not bsr or bsr <= 0:
        return None
    return CURVE_A * bsr ** -CURVE_B


def demand_score(observations: list[tuple[int, int]], term: str) -> float:
    """observations: (prefix_length, position 1..10) every time Amazon suggested this term.

    A term suggested at the top for a short prefix is searched a lot; one that appears only
    deep in the list after typing most of it is searched little.
    """
    if not observations:
        return 0.0
    length = max(len(term), 1)
    best = 0.0
    for prefix_len, pos in observations:
        position_weight = max(0.0, (11 - pos) / 10)
        shortness = 1 - min(prefix_len / length, 1.0)
        best = max(best, position_weight * (0.5 + 0.5 * shortness))
    breadth = min(1.0, len(observations) / 5)
    return round(min(1.0, 0.8 * best + 0.2 * breadth), 3)


def title_saturation(keyword: str, titles: list[str]) -> float:
    words = [w for w in keyword.lower().split() if len(w) > 2]
    if not titles or not words:
        return 0.0
    hits = sum(1 for t in titles if t and all(w in t.lower() for w in words))
    return hits / len(titles)


def competition_index(median_reviews: float | None, saturation: float, big_pub_share: float,
                      new_entrant_share: float) -> float:
    review_barrier = min(1.0, math.log10(1 + (median_reviews or 0)) / math.log10(1 + 2000))
    c = 0.30 * review_barrier + 0.25 * saturation + 0.20 * big_pub_share + 0.25 * (1 - new_entrant_share)
    return round(min(1.0, max(0.0, c)), 3)


def sales_score(daily_sales: float | None) -> float:
    if daily_sales is None:
        return 0.0
    return round(min(1.0, math.log10(1 + daily_sales) / math.log10(1 + 50)), 3)


def kos(d: float, s: float, r: float, c: float) -> float:
    if d <= 0 or s <= 0 or r <= 0:
        return 0.0
    return round(100 * (d ** 0.35) * (s ** 0.35) * (r ** 0.30) / (1 + c), 1)


def is_big_publisher(publisher: str | None) -> bool:
    p = (publisher or "").lower()
    return any(b in p for b in BIG_PUBLISHERS)


def search_metrics(keyword: str, search: dict, products: list[dict], today: date | None = None) -> dict:
    """Combine one search page with the product pages of its top organic results."""
    today = today or date.today()
    organic = [r for r in search.get("results", []) if not r.get("sponsored")][:16]
    reviews = [r["review_count"] for r in organic if r.get("review_count") is not None]
    prices = [r["price"] for r in organic if r.get("price") is not None]
    sat = title_saturation(keyword, [r.get("title") or "" for r in organic])

    sales = [est_daily_sales(p.get("bsr")) for p in products]
    sales = [s for s in sales if s is not None]
    pubs = [p for p in products if p.get("publisher")]
    big_share = sum(1 for p in pubs if is_big_publisher(p["publisher"])) / len(pubs) if pubs else 0.0
    dated = [p for p in products if p.get("publication_date")]
    new_share = (
        sum(1 for p in dated if (today - _as_date(p["publication_date"])).days <= 180) / len(dated) if dated else 0.0
    )
    median_reviews = statistics.median(reviews) if reviews else None
    median_sales = statistics.median(sales) if sales else None
    c = competition_index(median_reviews, sat, big_share, new_share)
    return {
        "total_results": search.get("total_results"),
        "median_reviews": median_reviews,
        "median_price": round(statistics.median(prices), 2) if prices else None,
        "title_saturation": round(sat, 3),
        "big_publisher_share": round(big_share, 3),
        "new_entrant_share": round(new_share, 3),
        "est_daily_sales_top": round(median_sales, 1) if median_sales is not None else None,
        "sales_score": sales_score(median_sales),
        "competition": c,
        "top_asins": [p["asin"] for p in products],
    }


def _as_date(value) -> date:
    return value if isinstance(value, date) else date.fromisoformat(str(value)[:10])
