"""Rule-based Listing Builder.

Takes an already-finished Keyword Research report's scored keywords (the same data source
Title Builder uses), plus a book's title/subtitle and, optionally, a finished Category Finder
report, and assembles a full KDP listing draft: bullet points, a book description, up to 7
backend search keywords, and up to 3 recommended categories -- each checked against KDP's
listing-metadata policy (app.listings.compliance).

Two copy modes exist for the bullet points and description:
  - "rule_based": template substitution over the report's scored keywords, no AI/LLM call --
    the same approach as Title Builder, consistent with this project's token-efficient,
    custom-built style. This is the only mode actually wired up right now.
  - "ai_assisted": intended for a future LLM-backed pass that writes more natural marketing
    copy. Deliberately NOT implemented yet -- no AI provider/API key has been set up for this
    project -- so generate() raises a clear error if it's requested, rather than silently
    falling back to rule-based or faking a result.
"""
from app.listings import compliance
from app.titles.pipeline import STOPWORDS, _has_adjacent_duplicate_word, _looks_like_a_persons_name, _title_case

COPY_MODES = {"rule_based", "ai_assisted"}

BULLET_TEMPLATES = [
    "Clear, practical guidance on {kw}",
    "Step-by-step coverage of {kw}",
    "Real-world examples for {kw}",
    "Easy-to-follow explanations of {kw}",
    "Proven strategies for {kw}",
    "Everything you need to know about {kw}",
    "A beginner-friendly breakdown of {kw}",
    "Actionable tips for {kw}",
]

OPENING_HOOKS = [
    "Looking for clear, practical help with {kw}? This book delivers exactly that.",
    "If {kw} has felt overwhelming, this book breaks it down into simple, usable steps.",
    "This book is a practical, no-fluff guide built around {kw}.",
]

CLOSING_LINES = [
    "Whether you're just starting out or looking to go further, this book gives you the tools to do it.",
    "Written to be practical and easy to follow, this book is built for readers who want real results.",
    "No fluff, no filler -- just clear, practical guidance you can put to use right away.",
]

BRAND_PROGRAM_NAMES = {
    "kindle", "unlimited", "kdp", "select", "audible", "goodreads", "amazon", "prime", "vella",
}


def _normalize_words(text: str) -> set[str]:
    words = {w.strip(".,:;!?\"'()").lower() for w in (text or "").split()}
    return {w for w in words if w and w not in STOPWORDS}


def _normalize_for_dedupe(phrase: str) -> str:
    """Collapses punctuation/spacing/case and a trailing plural 's' so near-duplicate phrases
    ("eco friendly tips" vs "eco-friendly tip") are recognized as the same keyword -- KDP
    prohibits backend-keyword variants that differ only this way."""
    words = []
    for w in (phrase or "").lower().split():
        w = "".join(ch for ch in w if ch.isalnum())
        if len(w) > 3 and w.endswith("s"):
            w = w[:-1]
        if w:
            words.append(w)
    return " ".join(words)


def _select_backend_keywords(keywords: list[dict], exclude_words: set[str], limit: int = 7) -> list[dict]:
    """Picks up to `limit` backend search-keyword candidates: no keyword that looks like a
    competing author's name, no Amazon program name, no near-duplicates of each other, within
    the 50-char field limit -- and, among what's left, prefers keywords that don't repeat any
    word already in the title/subtitle/categories (KDP's actual rule -- app.listings.compliance
    flags *any* shared word, not just a fully-duplicate phrase) before falling back to the
    least-overlapping ones, rather than silently returning keywords that are guaranteed to fail
    that check. On a tightly-themed book almost every scored keyword shares some word with the
    title, so refusing all overlap outright would often leave nothing to offer -- this picks the
    cleanest available candidates instead of the fewest possible."""
    seen_norm = set()
    candidates = []
    for k in keywords:
        kw = (k.get("keyword") or "").strip().lower()
        if not kw or len(kw) > compliance.BACKEND_KEYWORD_MAX_CHARS:
            continue
        if _looks_like_a_persons_name(kw):
            continue
        norm = _normalize_for_dedupe(kw)
        if not norm or norm in seen_norm:
            continue
        kw_words = set(kw.split())
        if kw_words & BRAND_PROGRAM_NAMES:
            continue
        seen_norm.add(norm)
        overlap = len(kw_words & exclude_words)
        is_multi = len(kw.split()) >= 2
        candidates.append((overlap, 0 if is_multi else 1, -(k.get("kos", 0) or 0), k))
    candidates.sort(key=lambda c: c[:3])
    return [c[3] for c in candidates[:limit]]


def _generate_bullets(keywords: list[dict], exclude_words: set[str], limit: int) -> list[str]:
    seen_norm = set()
    pool = []
    for k in keywords:
        kw = (k.get("keyword") or "").strip().lower()
        if not kw or _looks_like_a_persons_name(kw):
            continue
        norm = _normalize_for_dedupe(kw)
        if not norm or norm in seen_norm:
            continue
        if set(kw.split()) <= exclude_words:
            continue
        seen_norm.add(norm)
        pool.append(k)

    bullets = []
    seen_bullets = set()
    for i, pk in enumerate(pool):
        if len(bullets) >= limit:
            break
        core = _title_case(pk["keyword"])
        bullet = None
        for offset in range(len(BULLET_TEMPLATES)):
            candidate = BULLET_TEMPLATES[(i + offset) % len(BULLET_TEMPLATES)].format(kw=core)
            if not _has_adjacent_duplicate_word(candidate) and candidate.lower() not in seen_bullets:
                bullet = candidate
                break
        if bullet:
            seen_bullets.add(bullet.lower())
            bullets.append(bullet)
    return bullets


def _generate_description_html(title: str, subtitle: str, bullets: list[str], keywords: list[dict],
                                exclude_words: set[str]) -> str:
    topic = None
    for k in keywords:
        kw = (k.get("keyword") or "").strip()
        if kw and not _looks_like_a_persons_name(kw.lower()) and not (set(kw.lower().split()) <= exclude_words):
            topic = _title_case(kw)
            break
    topic = topic or _title_case(title)

    hook = OPENING_HOOKS[0].format(kw=topic)
    closing = CLOSING_LINES[0]

    parts = [f"<b>{title}</b>"]
    if subtitle:
        parts.append(f"<i>{subtitle}</i>")
    parts.append(hook)
    if bullets:
        items = "".join(f"<li>{b}</li>" for b in bullets)
        parts.append(f"<ul>{items}</ul>")
    parts.append(closing)
    return "<br><br>".join(parts)


def _select_categories(category_result: dict | None, limit: int = 3) -> list[dict]:
    if not category_result:
        return []
    categories = category_result.get("categories") or []
    out = []
    for c in categories[:limit]:
        out.append({
            "category": c.get("category"), "node_id": c.get("node_id"),
            "fit": c.get("fit"), "opportunity": c.get("opportunity"),
        })
    return out


def generate(report_result: dict, title: str, subtitle: str, category_result: dict | None = None,
             copy_mode: str = "rule_based", max_bullets: int = 5) -> dict:
    if copy_mode not in COPY_MODES:
        raise ValueError(f"copy_mode must be one of {sorted(COPY_MODES)}.")
    if copy_mode == "ai_assisted":
        raise ValueError(
            "AI-assisted copywriting isn't connected yet -- no AI provider/API key has been set up for "
            "this project. Pick Rule-based for now."
        )
    if max_bullets < 3:
        raise ValueError("max_bullets must be at least 3.")

    keywords = report_result.get("keywords") or []
    if not keywords:
        raise ValueError("This Keyword Research report has no scored keywords to build a listing from.")

    title = (title or "").strip()
    subtitle = (subtitle or "").strip()
    if not title:
        raise ValueError("The book needs a title to build a listing around.")

    exclude_words = _normalize_words(title) | _normalize_words(subtitle)
    categories = _select_categories(category_result)
    for c in categories:
        exclude_words |= _normalize_words(c.get("category") or "")

    bullets = _generate_bullets(keywords, exclude_words, max_bullets)
    description_html = _generate_description_html(title, subtitle, bullets, keywords, exclude_words)
    description_compliance = compliance.check_description(description_html)

    backend_candidates = _select_backend_keywords(keywords, exclude_words, limit=compliance.BACKEND_KEYWORD_MAX_FIELDS)
    backend_keywords = []
    for k in backend_candidates:
        kw = k["keyword"]
        backend_keywords.append({
            "keyword": kw, "kos": k.get("kos", 0),
            "compliance": compliance.check_backend_keyword(kw, exclude_words),
        })

    return {
        "title": title,
        "subtitle": subtitle,
        "bullet_points": bullets,
        "description_html": description_html,
        "description_compliance": description_compliance,
        "backend_keywords": backend_keywords,
        "categories": categories,
        "copy_mode": copy_mode,
        "notes": [
            "Bullet points and the description are generated from this report's scored keywords "
            "using fixed templates -- no AI is used to write them, so the copy is functional but "
            "plain; rewrite it in your own voice before publishing.",
            "Backend search keywords are picked from this report's remaining keyword pool, "
            "avoiding anything already used in the title/subtitle/categories or that looks like "
            "a competing author's name -- give them a final manual read against KDP's keyword "
            "policy before publishing (misspellings and brand ownership aren't checkable here).",
            "Pick a finished Category Finder report when building this listing to get a "
            "category recommendation too -- without one, categories will be empty.",
        ],
    }
