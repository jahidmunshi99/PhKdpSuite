"""Data engine services: cache first, then fetch, parse, persist and log."""
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.cache import cache_get, cache_set, make_key
from app.config import get_settings
from app.marketplaces import get_marketplace
from app.models import AutocompleteSuggestion, Book, BookSnapshot, FetchLog, Keyword, SearchSnapshot
from app.scraper.http import AmazonClient, BlockedError
from app.scraper.parsers import parse_autocomplete, parse_bestsellers, parse_product, parse_search

_client: AmazonClient | None = None


def get_client() -> AmazonClient:
    global _client
    if _client is None:
        _client = AmazonClient()
    return _client


def set_client(client: AmazonClient) -> None:
    global _client
    _client = client


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _log(session: Session, kind: str, mp: str, target: str, status=None, blocked=False, error=None, ms=None):
    entry = FetchLog(kind=kind, marketplace=mp, target=target[:512], status_code=status,
                     blocked=blocked, error=error, duration_ms=ms)
    if session.get_bind().dialect.name == "sqlite":  # SQLite allows one writer: log in the same transaction
        session.add(entry)
        return
    # Own short session so the log survives even if the caller's transaction rolls back.
    with Session(bind=session.get_bind()) as log_session:
        log_session.add(entry)
        log_session.commit()


def _fetch(session: Session, kind: str, mp: str, url: str, params=None, accept_json=False):
    st = get_settings()
    fast = {"min_interval": st.autocomplete_interval, "max_jitter": st.autocomplete_jitter} if kind == "autocomplete" else {}
    try:
        res = get_client().get(url, params=params, accept_json=accept_json, **fast)
    except BlockedError as exc:
        _log(session, kind, mp, url, blocked=True, error=str(exc))
        raise
    except Exception as exc:
        _log(session, kind, mp, url, error=repr(exc))
        raise
    _log(session, kind, mp, url, status=res.status_code, ms=res.duration_ms)
    dump_dir = get_settings().debug_dump_dir
    if dump_dir:
        from pathlib import Path

        Path(dump_dir).mkdir(parents=True, exist_ok=True)
        Path(dump_dir, f"{kind}-{mp}.html").write_text(res.text, encoding="utf-8")
    return res


def _get_or_create_keyword(session: Session, term: str, mp: str) -> Keyword:
    term = " ".join(term.lower().split())
    kw = session.scalar(select(Keyword).where(Keyword.term == term, Keyword.marketplace == mp))
    if kw is None:
        kw = Keyword(term=term, marketplace=mp)
        session.add(kw)
        session.flush()
    return kw


# ---------- Autocomplete ----------

def autocomplete(session: Session, prefix: str, mp_code: str) -> dict:
    mp = get_marketplace(mp_code)
    prefix = " ".join(prefix.lower().split())
    key = make_key("ac", mp.code, prefix)
    cached = cache_get(key)
    if cached is not None:
        return {"prefix": prefix, "marketplace": mp.code, "suggestions": cached, "cached": True}

    params = {
        "limit": 11, "prefix": prefix, "suggestion-type": "KEYWORD", "page-type": "Search",
        "alias": "stripbooks", "site-variant": "desktop", "version": 3, "event": "onkeypress",
        "wc": "", "lop": mp.language, "mid": mp.marketplace_id, "plain-mid": 1,
        "client-info": "amazon-search-ui",
    }
    suggestions: list[str] = []
    last_exc: Exception | None = None
    for url in mp.autocomplete_urls:
        try:
            res = _fetch(session, "autocomplete", mp.code, url, params=params, accept_json=True)
            suggestions = parse_autocomplete(res.text)
            last_exc = None
            break
        except Exception as exc:  # try the fallback host
            last_exc = exc
    if last_exc is not None:
        raise last_exc

    for pos, term in enumerate(suggestions, start=1):
        kw = _get_or_create_keyword(session, term, mp.code)
        session.add(AutocompleteSuggestion(keyword_id=kw.id, prefix=prefix, position=pos))
    if suggestions:
        cache_set(key, suggestions, get_settings().ttl_autocomplete)
    return {"prefix": prefix, "marketplace": mp.code, "suggestions": suggestions, "cached": False}


# ---------- Search ----------

def search(session: Session, term: str, mp_code: str) -> dict:
    mp = get_marketplace(mp_code)
    term = " ".join(term.lower().split())
    key = make_key("search", mp.code, term)
    cached = cache_get(key)
    if cached is not None:
        return {**cached, "cached": True}

    res = _fetch(session, "search", mp.code, f"{mp.base_url}/s", params={"k": term, "i": "stripbooks"})
    parsed = parse_search(res.text)
    if not parsed["results"] and parsed["total_results"] is None:
        # Amazon returned a 200 with no CAPTCHA markers, but also no parseable results and no
        # result count -- a soft-throttled/degraded page rather than a real empty search. Treat
        # it the same as a hard block so callers retry/report it instead of silently getting
        # an empty report.
        _log(session, "search", mp.code, res.url, status=res.status_code,
             blocked=True, error="empty/unparsed search page (soft block)")
        raise BlockedError(f"Amazon returned an empty, unparseable search page for '{term}'.")
    now = _now()
    _get_or_create_keyword(session, term, mp.code)
    session.add(SearchSnapshot(term=term, marketplace=mp.code, total_results=parsed["total_results"],
                               results=parsed["results"], fetched_at=now))
    for r in parsed["results"]:
        book = session.scalar(select(Book).where(Book.asin == r["asin"], Book.marketplace == mp.code))
        if book is None:
            book = Book(asin=r["asin"], marketplace=mp.code, title=r["title"], currency=mp.currency)
            session.add(book)
        book.last_seen_in_search_at = now
        if r["price"] is not None:
            book.price = r["price"]
        if r["review_count"] is not None:
            book.review_count = r["review_count"]
        if r["rating"] is not None:
            book.rating = r["rating"]
    out = {"term": term, "marketplace": mp.code, **parsed, "fetched_at": now.isoformat()}
    if parsed["results"]:  # never cache an empty or unparsed page
        cache_set(key, out, get_settings().ttl_search)
    return {**out, "cached": False}


# ---------- Product ----------

def product(session: Session, asin: str, mp_code: str, force: bool = False) -> dict:
    mp = get_marketplace(mp_code)
    asin = asin.strip().upper()
    key = make_key("product", mp.code, asin)
    if not force:
        cached = cache_get(key)
        if cached is not None:
            return {**cached, "cached": True}

    res = _fetch(session, "product", mp.code, f"{mp.base_url}/dp/{asin}")
    data = parse_product(res.text, asin)
    now = _now()
    book = session.scalar(select(Book).where(Book.asin == asin, Book.marketplace == mp.code))
    if book is None:
        book = Book(asin=asin, marketplace=mp.code)
        session.add(book)
    for field, value in data.items():
        if field != "asin" and value is not None:
            setattr(book, field, value)
    book.currency = mp.currency
    book.last_scraped_at = now
    session.add(BookSnapshot(captured_at=now, asin=asin, marketplace=mp.code, bsr=data["bsr"],
                             price=data["price"], review_count=data["review_count"], rating=data["rating"]))
    out = {**data, "marketplace": mp.code, "currency": mp.currency, "fetched_at": now.isoformat()}
    if data["title"]:
        cache_set(key, out, get_settings().ttl_product)
    return {**out, "cached": False}


# ---------- Category Best Sellers ----------

def bestsellers(session: Session, node_id: str, mp_code: str) -> dict:
    """Top books in one Amazon category (e.g. node_id='2971' for 'Vegetable Gardening (Books)')."""
    mp = get_marketplace(mp_code)
    key = make_key("bestsellers", mp.code, node_id)
    cached = cache_get(key)
    if cached is not None:
        return {**cached, "cached": True}

    res = _fetch(session, "bestsellers", mp.code, f"{mp.base_url}/gp/bestsellers/books/{node_id}")
    parsed = parse_bestsellers(res.text)
    for r in parsed["results"]:
        book = session.scalar(select(Book).where(Book.asin == r["asin"], Book.marketplace == mp.code))
        if book is None:
            book = Book(asin=r["asin"], marketplace=mp.code, title=r["title"], currency=mp.currency)
            session.add(book)
        if r["price"] is not None:
            book.price = r["price"]
        if r["review_count"] is not None:
            book.review_count = r["review_count"]
        if r["rating"] is not None:
            book.rating = r["rating"]
    out = {"node_id": node_id, "marketplace": mp.code, **parsed}
    if parsed["results"]:  # never cache an empty or unparsed page
        cache_set(key, out, get_settings().ttl_search)
    return {**out, "cached": False}


# ---------- History & snapshot selection ----------

def history(session: Session, asin: str, mp_code: str, days: int = 90) -> list[dict]:
    mp = get_marketplace(mp_code)
    since = _now() - timedelta(days=days)
    rows = session.scalars(
        select(BookSnapshot)
        .where(BookSnapshot.asin == asin.upper(), BookSnapshot.marketplace == mp.code, BookSnapshot.captured_at >= since)
        .order_by(BookSnapshot.captured_at)
    ).all()
    return [
        {"captured_at": r.captured_at.isoformat(), "bsr": r.bsr, "price": r.price,
         "review_count": r.review_count, "rating": r.rating}
        for r in rows
    ]


def books_due_for_snapshot(session: Session, limit: int) -> list[tuple[str, str]]:
    """Books seen in search within 30 days and not scraped in the last 20 hours, oldest first."""
    now = _now()
    rows = session.execute(
        select(Book.asin, Book.marketplace)
        .where(Book.last_seen_in_search_at >= now - timedelta(days=30))
        .where((Book.last_scraped_at.is_(None)) | (Book.last_scraped_at < now - timedelta(hours=20)))
        .order_by(Book.last_scraped_at.asc().nulls_first())
        .limit(limit)
    ).all()
    return [(r.asin, r.marketplace) for r in rows]


def block_rate(session: Session, hours: int = 24) -> dict:
    since = _now() - timedelta(hours=hours)
    logs = session.scalars(select(FetchLog).where(FetchLog.created_at >= since)).all()
    total = len(logs)
    blocked = sum(1 for l in logs if l.blocked)
    failed = sum(1 for l in logs if l.error and not l.blocked)
    return {"hours": hours, "requests": total, "blocked": blocked, "failed": failed,
            "block_rate": round(blocked / total, 4) if total else 0.0}
