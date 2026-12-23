"""Rank Tracker: an ongoing watchlist of the user's own books, refreshed daily with each
book's BSR/price/review snapshot (reusing services.product) plus, for every keyword the
user is tracking against that book, its position on the first Amazon search-results page
for that keyword (reusing services.search).

Unlike the one-shot report types (Keyword Research, Competitor Analyzer, Niche Finder...) a
tracked book is a standing resource, not a single run -- so there is no TrackedBook
"status"/"progress": add/remove/list are plain CRUD, and a tracking pass (run manually or by
the daily Celery beat job) just appends new BookSnapshot/KeywordRankSnapshot rows onto it.
"""
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import services
from app.config import get_settings
from app.marketplaces import get_marketplace
from app.models import Book, KeywordRankSnapshot, TrackedBook
from app.scraper.http import BlockedError


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _clean_keywords(keywords: list[str]) -> list[str]:
    seen: list[str] = []
    for k in keywords:
        term = " ".join((k or "").lower().split())
        if term and term not in seen:
            seen.append(term)
    return seen[:20]  # a book doesn't need more than 20 tracked keywords


def _tracked_dict(session: Session, t: TrackedBook) -> dict:
    book = session.scalar(select(Book).where(Book.asin == t.asin, Book.marketplace == t.marketplace))
    return {
        "asin": t.asin, "marketplace": t.marketplace, "label": t.label, "keywords": t.keywords,
        "active": t.active, "created_at": t.created_at.isoformat(),
        "last_tracked_at": t.last_tracked_at.isoformat() if t.last_tracked_at else None,
        "title": book.title if book else None, "bsr": book.bsr if book else None,
        "price": book.price if book else None, "rating": book.rating if book else None,
        "review_count": book.review_count if book else None,
    }


# ---------- Watchlist management ----------

def add_book(session: Session, asin: str, mp_code: str, label: str | None = None,
             keywords: list[str] | None = None, user_id: int | None = None) -> TrackedBook:
    mp = get_marketplace(mp_code)
    asin = asin.strip().upper()
    keywords = _clean_keywords(keywords or [])
    existing = session.scalar(
        select(TrackedBook).where(
            TrackedBook.asin == asin, TrackedBook.marketplace == mp.code, TrackedBook.user_id == user_id,
        )
    )
    if existing is not None:
        existing.active = True
        if label is not None:
            existing.label = label
        if keywords:
            existing.keywords = _clean_keywords(list(dict.fromkeys(existing.keywords + keywords)))
        return existing
    tracked = TrackedBook(id=str(uuid.uuid4()), asin=asin, marketplace=mp.code, label=label or None,
                          keywords=keywords, active=True, user_id=user_id)
    session.add(tracked)
    return tracked


def remove_book(session: Session, asin: str, mp_code: str, user_id: int | None = None) -> bool:
    """Returns True only if this call actually deactivated a currently-active book -- removing
    an already-inactive (or never-tracked) book reports nothing-to-do rather than success."""
    mp = get_marketplace(mp_code)
    asin = asin.strip().upper()
    tracked = session.scalar(
        select(TrackedBook).where(
            TrackedBook.asin == asin, TrackedBook.marketplace == mp.code, TrackedBook.user_id == user_id,
        )
    )
    if tracked is None or not tracked.active:
        return False
    tracked.active = False
    return True


def set_keywords(session: Session, asin: str, mp_code: str, keywords: list[str],
                  user_id: int | None = None) -> TrackedBook | None:
    mp = get_marketplace(mp_code)
    asin = asin.strip().upper()
    tracked = session.scalar(
        select(TrackedBook).where(
            TrackedBook.asin == asin, TrackedBook.marketplace == mp.code, TrackedBook.user_id == user_id,
        )
    )
    if tracked is None:
        return None
    tracked.keywords = _clean_keywords(keywords)
    return tracked


def list_books(session: Session, mp_code: str | None = None, active_only: bool = True,
                user_id: int | None = None) -> list[dict]:
    stmt = select(TrackedBook).where(TrackedBook.user_id == user_id)
    if mp_code:
        mp = get_marketplace(mp_code)
        stmt = stmt.where(TrackedBook.marketplace == mp.code)
    if active_only:
        stmt = stmt.where(TrackedBook.active.is_(True))
    rows = session.scalars(stmt.order_by(TrackedBook.created_at)).all()
    return [_tracked_dict(session, r) for r in rows]


# ---------- Capturing a tracking pass ----------

def capture_keyword_rank(session: Session, asin: str, mp_code: str, keyword: str) -> dict:
    """Search `keyword` and record where `asin` lands on the first results page (None = not found)."""
    mp = get_marketplace(mp_code)
    asin = asin.strip().upper()
    result = services.search(session, keyword, mp.code)
    match = next((r for r in result["results"] if r["asin"] == asin), None)
    now = _now()
    snapshot = KeywordRankSnapshot(
        captured_at=now, asin=asin, marketplace=mp.code, keyword=result["term"],
        position=match["position"] if match else None,
        sponsored=bool(match["sponsored"]) if match else False,
        total_results=result["total_results"],
    )
    session.add(snapshot)
    return {
        "keyword": result["term"], "position": snapshot.position, "sponsored": snapshot.sponsored,
        "total_results": snapshot.total_results, "captured_at": now.isoformat(),
    }


def run_tracking_pass(session: Session, asin: str, mp_code: str, user_id: int | None = None) -> dict:
    """Refresh one tracked book now: a fresh BSR/price/review fetch plus a rank check for every
    keyword on its watchlist. Used both by the 'track-run' CLI/API for an immediate manual
    check, and by the daily Celery beat job looping over the whole watchlist."""
    mp = get_marketplace(mp_code)
    asin = asin.strip().upper()
    tracked = session.scalar(
        select(TrackedBook).where(
            TrackedBook.asin == asin, TrackedBook.marketplace == mp.code, TrackedBook.user_id == user_id,
        )
    )
    if tracked is None:
        raise ValueError(f"{asin} ({mp.code}) is not on the Rank Tracker watchlist.")
    book_result = services.product(session, asin, mp.code, force=True)
    keyword_results = []
    errors = []
    for kw in tracked.keywords:
        try:
            keyword_results.append(capture_keyword_rank(session, asin, mp.code, kw))
        except BlockedError as exc:
            errors.append({"keyword": kw, "error": str(exc)})
    tracked.last_tracked_at = _now()
    return {
        "asin": asin, "marketplace": mp.code, "label": tracked.label,
        "bsr": book_result.get("bsr"), "price": book_result.get("price"),
        "rating": book_result.get("rating"), "review_count": book_result.get("review_count"),
        "keywords": keyword_results, "errors": errors,
        "tracked_at": tracked.last_tracked_at.isoformat(),
    }


def run_daily_tracking(session: Session, keyword_limit: int | None = None) -> dict:
    """The daily job: run a tracking pass for every active watchlist book. Bounded by
    rank_tracker_keyword_daily_limit total keyword checks across all books (BSR refreshes are
    unlimited -- one per book, same as the regular snapshot job) so one bad day of Amazon
    throttling can't make the job spiral; a book whose keywords don't all fit in today's budget
    gets the rest picked up on the next run."""
    settings = get_settings()
    limit = keyword_limit if keyword_limit is not None else settings.rank_tracker_keyword_daily_limit
    rows = session.scalars(select(TrackedBook).where(TrackedBook.active.is_(True))).all()
    budget = limit
    results = []
    for t in rows:
        mp = get_marketplace(t.marketplace)
        try:
            book_result = services.product(session, t.asin, mp.code, force=True)
            book_error = None
        except BlockedError as exc:
            book_result = {}
            book_error = str(exc)
        keyword_results = []
        errors = []
        for kw in t.keywords:
            if budget <= 0:
                errors.append({"keyword": kw, "error": "Daily keyword-check budget reached; picked up next run."})
                continue
            try:
                keyword_results.append(capture_keyword_rank(session, t.asin, mp.code, kw))
                budget -= 1
            except BlockedError as exc:
                errors.append({"keyword": kw, "error": str(exc)})
        if book_error:
            errors.insert(0, {"keyword": None, "error": book_error})
        t.last_tracked_at = _now()
        results.append({
            "asin": t.asin, "marketplace": t.marketplace, "label": t.label,
            "bsr": book_result.get("bsr"), "keywords_checked": len(keyword_results), "errors": errors,
        })
    return {"books_tracked": len(results), "keyword_checks_used": limit - budget, "results": results}


# ---------- History ----------

def rank_history(session: Session, asin: str, mp_code: str, keyword: str | None = None,
                  days: int = 90) -> dict:
    mp = get_marketplace(mp_code)
    asin = asin.strip().upper()
    since = _now() - timedelta(days=days)
    bsr_history = services.history(session, asin, mp.code, days=days)
    stmt = select(KeywordRankSnapshot).where(
        KeywordRankSnapshot.asin == asin, KeywordRankSnapshot.marketplace == mp.code,
        KeywordRankSnapshot.captured_at >= since,
    )
    if keyword:
        stmt = stmt.where(KeywordRankSnapshot.keyword == " ".join(keyword.lower().split()))
    rows = session.scalars(stmt.order_by(KeywordRankSnapshot.captured_at)).all()
    by_keyword: dict[str, list[dict]] = {}
    for r in rows:
        by_keyword.setdefault(r.keyword, []).append(
            {"captured_at": r.captured_at.isoformat(), "position": r.position,
             "sponsored": r.sponsored, "total_results": r.total_results}
        )
    return {"asin": asin, "marketplace": mp.code, "days": days, "bsr_history": bsr_history,
            "keyword_history": by_keyword}
