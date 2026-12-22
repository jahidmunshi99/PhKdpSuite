"""Full keyword research run for one book: seeds -> autocomplete -> filter -> search -> score -> 7 boxes."""
import string
import time
from collections import defaultdict
from typing import Callable

from sqlalchemy.orm import Session

from app import services
from app.keywords.optimizer import build_boxes
from app.keywords.relevance import relevance_scores
from app.keywords.scoring import demand_score, kos, search_metrics
from app.keywords.text import FORBIDDEN_TOKENS, make_seeds, normalize, tokens
from app.scraper.http import BlockedError

DEEP_MODIFIERS = ["for", "with", "and", "for beginners", "for kids", "for women", "for men",
                  "workbook", "journal", "how to", "best", "guide"]

DEPTHS = {
    "quick": {"seeds": 5, "letters": True, "modifiers": False, "search_top": 15, "products_cap": 20, "per_kw": 2},
    "deep": {"seeds": 8, "letters": True, "modifiers": True, "search_top": 30, "products_cap": 45, "per_kw": 3},
}
MIN_RELEVANCE = 0.4

Progress = Callable[[int, str], None]


def plan_prefixes(seeds: list[str], depth: str) -> list[str]:
    cfg = DEPTHS[depth]
    prefixes: list[str] = []
    for seed in seeds:
        prefixes.append(seed)
        if cfg["letters"]:
            prefixes += [f"{seed} {c}" for c in string.ascii_lowercase]
        if cfg["modifiers"]:
            prefixes += [f"{seed} {m}" for m in DEEP_MODIFIERS]
    return list(dict.fromkeys(prefixes))


def estimate_minutes(depth: str) -> int:
    cfg = DEPTHS[depth]
    n_prefix = cfg["seeds"] * (1 + 26 + (len(DEEP_MODIFIERS) if cfg["modifiers"] else 0))
    seconds = n_prefix * 1.6 + (cfg["search_top"] + cfg["products_cap"]) * 5.5
    return max(1, round(seconds / 60))


def run(session: Session, title: str, subtitle: str, marketplace: str, depth: str = "quick",
        progress: Progress | None = None) -> dict:
    if depth not in DEPTHS:
        raise ValueError("depth must be 'quick' or 'deep'")
    cfg = DEPTHS[depth]
    progress = progress or (lambda pct, msg: None)
    started = time.monotonic()
    warnings: list[str] = []
    book_text = f"{title}. {subtitle}".strip(". ")

    # 1. Seeds
    seeds = make_seeds(title, subtitle, cfg["seeds"])
    if not seeds:
        raise ValueError("Could not find usable words in the title and subtitle.")

    # 2. Autocomplete expansion
    prefixes = plan_prefixes(seeds, depth)
    observations: dict[str, list[tuple[int, int]]] = defaultdict(list)
    for i, prefix in enumerate(prefixes, start=1):
        try:
            res = services.autocomplete(session, prefix, marketplace)
        except BlockedError:
            warnings.append(f"Amazon slowed us down after {i - 1} of {len(prefixes)} suggestion lookups; "
                            "the report uses what was collected.")
            break
        except Exception as exc:  # one failed lookup should not stop the report
            warnings.append(f"Lookup '{prefix}' failed: {exc.__class__.__name__}")
            continue
        for pos, term in enumerate(res["suggestions"], start=1):
            observations[normalize(term)].append((len(prefix), pos))
        session.commit()
        progress(int(5 + 45 * i / len(prefixes)), f"Collecting Amazon suggestions ({i}/{len(prefixes)})")

    for seed in seeds:  # seeds stay candidates even if Amazon never suggested them
        observations.setdefault(seed, [])

    # 3. Relevance filter
    candidates = [t for t in observations if t and not (set(tokens(t)) & FORBIDDEN_TOKENS)]
    progress(52, "Scoring relevance to your book")
    relevance, method = relevance_scores(book_text, candidates)
    demand = {t: demand_score(observations[t], t) for t in candidates}
    relevant = [t for t in candidates if relevance.get(t, 0) >= MIN_RELEVANCE]
    rejected = len(candidates) - len(relevant)

    # 4. Search the strongest candidates and read their top books
    shortlist = sorted(relevant, key=lambda t: demand[t] * relevance[t], reverse=True)[: cfg["search_top"]]
    product_cache: dict[str, dict] = {}
    competitor_authors: set[str] = set()
    scored = []
    for i, term in enumerate(shortlist, start=1):
        progress(55 + int(40 * (i - 1) / max(len(shortlist), 1)), f"Analysing '{term}' ({i}/{len(shortlist)})")
        try:
            search = services.search(session, term, marketplace)
        except BlockedError:
            warnings.append(f"Amazon slowed us down while analysing results; {i - 1} keywords fully scored.")
            break
        except Exception as exc:
            warnings.append(f"Search '{term}' failed: {exc.__class__.__name__}")
            continue
        organic = [r for r in search["results"] if not r["sponsored"]]
        products = []
        for r in organic[: cfg["per_kw"]]:
            asin = r["asin"]
            if asin not in product_cache and len(product_cache) < cfg["products_cap"]:
                try:
                    product_cache[asin] = services.product(session, asin, marketplace)
                except BlockedError:
                    warnings.append("Amazon slowed us down on product pages; some sales estimates are missing.")
                    break
                except Exception as exc:
                    warnings.append(f"Book page {asin} failed: {exc.__class__.__name__}")
                    continue
            if asin in product_cache:
                products.append(product_cache[asin])
        for p in products:
            for a in p.get("authors") or []:
                competitor_authors.update(tokens(a))
        session.commit()
        m = search_metrics(term, search, products)
        score = kos(demand[term], m["sales_score"], relevance[term], m["competition"])
        scored.append({"keyword": term, "kos": score, "demand": demand[term], "relevance": relevance[term], **m})

    scored.sort(key=lambda k: k["kos"], reverse=True)

    # 5. Seven boxes: scored keywords first, then other relevant suggestions by demand x relevance
    ranked = [k["keyword"] for k in scored if k["kos"] > 0]
    ranked += [t for t in sorted(relevant, key=lambda t: demand[t] * relevance[t], reverse=True) if t not in ranked]
    title_words = set(tokens(title)) | set(tokens(subtitle))
    boxes = build_boxes(ranked, title, subtitle, blocked_words=competitor_authors - title_words)
    progress(100, "Done")

    other = [
        {"keyword": t, "demand": demand[t], "relevance": relevance[t]}
        for t in sorted(relevant, key=lambda t: demand[t] * relevance[t], reverse=True)
        if t not in {k["keyword"] for k in scored}
    ][:60]
    return {
        "input": {"title": title, "subtitle": subtitle, "marketplace": marketplace.upper(), "depth": depth},
        "seeds": seeds,
        "keywords": scored,
        "more_keywords": other,
        "seven_boxes": boxes,
        "stats": {
            "suggestion_lookups": len(prefixes),
            "candidates_found": len(candidates),
            "rejected_as_irrelevant": rejected,
            "keywords_scored": len(scored),
            "books_analysed": len(product_cache),
            "relevance_method": method,
            "seconds": int(time.monotonic() - started),
        },
        "warnings": warnings,
        "notes": [
            "Sales estimates use a provisional BSR curve until Stage 2 calibrates it with real sales data.",
            "KOS = 100 x D^0.35 x S^0.35 x R^0.30 / (1 + C).",
        ],
    }
