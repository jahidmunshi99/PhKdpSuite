"""Pure parsing functions for Amazon responses. No network here, so they are fully testable.

Selectors live at the top of this file: when Amazon changes its HTML, update them here.
"""
import json
import re
from datetime import date, datetime

from selectolax.lexbor import LexborHTMLParser as HTMLParser

SEARCH_RESULT = 'div[data-component-type="s-search-result"]'
SEARCH_TITLE = "h2"
SEARCH_PRICE = "span.a-price span.a-offscreen"
SEARCH_RATING = "span.a-icon-alt"
SEARCH_REVIEWS = 'a[href*="customerReviews"] span, span.s-underline-text'
SEARCH_SPONSORED = 'span.puis-label-popover-default, span[data-component-type="s-sponsored-label-info-icon"]'
SEARCH_TOTAL = 'span[data-component-type="s-result-info-bar"] h1 span, div.s-breadcrumb span'

PRODUCT_TITLE = "#productTitle"
PRODUCT_FORMAT_SWATCH = '[id^="tmm-grid-swatch-"].selected'
PRODUCT_SUBTITLE = "#productSubtitle"
PRODUCT_AUTHORS = "#bylineInfo span.author a"
PRODUCT_PRICE = "#kindle-price, #price, span.a-price span.a-offscreen"
PRODUCT_RATING = "#acrPopover"
PRODUCT_REVIEWS = "#acrCustomerReviewText"
PRODUCT_DETAILS = "#detailBullets_feature_div li, #productDetailsTable li, #detailBulletsWrapper_feature_div li"
PRODUCT_BSR_BLOCK = "#detailBulletsWrapper_feature_div, #productDetails_detailBullets_sections1, #SalesRank"

# Amazon's category Best Sellers ("zg") listing page. Its grid markup has
# changed template more than once over the years and is less stable than the
# search-results page, so this tries the modern data-asin grid first and
# falls back to the older zg-grid class names. If Amazon changes it again,
# update these selectors (a raw copy of the page can be saved via
# DEBUG_DUMP_DIR for inspection) — nothing else needs to change.
BESTSELLER_ROW_MODERN = "div[data-asin]"
BESTSELLER_ROW_LEGACY = "li.zg-item-immersion, div.zg-grid-general-faceout, #gridItemRoot"
BESTSELLER_RANK = "span.zg-bestsellers-rank, span.zg-badge-text"
BESTSELLER_TITLE = "div[class*='line-clamp'], a img[alt]"
BESTSELLER_PRICE = "span.a-price span.a-offscreen, span._cDEzb_p13n-sc-price_3mJ9Z"
BESTSELLER_RATING = "span.a-icon-alt"
BESTSELLER_REVIEWS = 'a[href*="customerReviews"] span, span.a-size-small'

_NUM = re.compile(r"[\d,]+(?:\.\d+)?")
# Sub-category rank links look like /gp/bestsellers/books/2971/ref=pd_zg_hrsr_books —
# the numeric node ID is what lets the Category Finder fetch that category's own
# Best Sellers page later. The top-level "Books" rank link has no node ID
# (/gp/bestsellers/books/ref=pd_zg_ts_books), which is expected: it's the root.
_NODE_ID = re.compile(r"/bestsellers/[a-zA-Z0-9_-]+/(\d+)")


def to_int(text: str | None) -> int | None:
    if not text:
        return None
    m = _NUM.search(text)
    return int(m.group().split(".")[0].replace(",", "")) if m else None


def to_float(text: str | None) -> float | None:
    if not text:
        return None
    m = re.search(r"\d+(?:\.\d+)?", text.replace(",", ""))
    return float(m.group()) if m else None


def parse_price(text: str | None) -> float | None:
    if not text:
        return None
    cleaned = re.sub(r"[^\d.,]", "", text)
    if not cleaned:
        return None
    if "," in cleaned and "." in cleaned:
        cleaned = cleaned.replace(",", "")
    elif "," in cleaned:
        cleaned = cleaned.replace(",", ".") if len(cleaned.split(",")[-1]) == 2 else cleaned.replace(",", "")
    try:
        return float(cleaned)
    except ValueError:
        return None


def _text(node) -> str | None:
    return node.text(strip=True) if node is not None else None


# ---------- Autocomplete ----------

def parse_autocomplete(payload: str | dict) -> list[str]:
    data = json.loads(payload) if isinstance(payload, str) else payload
    out: list[str] = []
    for item in data.get("suggestions", []):
        value = (item.get("value") or "").strip()
        if value and value.lower() not in {v.lower() for v in out}:
            out.append(value)
    return out


# ---------- Search results ----------

def parse_total_results(tree: HTMLParser) -> int | None:
    for node in tree.css(SEARCH_TOTAL):
        txt = node.text(strip=True)
        m = re.search(r"(?:of\s+(?:over\s+)?)([\d,]+)\s+results", txt)
        if m:
            return int(m.group(1).replace(",", ""))
        m = re.search(r"^([\d,]+)\s+results", txt)
        if m:
            return int(m.group(1).replace(",", ""))
    return None


def parse_search(html: str) -> dict:
    tree = HTMLParser(html)
    results = []
    position = 0
    for node in tree.css(SEARCH_RESULT):
        asin = (node.attributes.get("data-asin") or "").strip()
        if not asin:
            continue
        position += 1
        title = _text(node.css_first(SEARCH_TITLE))
        rating_text = _text(node.css_first(SEARCH_RATING))
        reviews = None
        for rnode in node.css(SEARCH_REVIEWS):
            t = rnode.text(strip=True)
            if re.fullmatch(r"\(?[\d,.]+K?\)?", t):
                t = t.strip("()")
                reviews = int(float(t[:-1]) * 1000) if t.endswith("K") else to_int(t)
                break
        results.append(
            {
                "position": position,
                "asin": asin,
                "title": title,
                "price": parse_price(_text(node.css_first(SEARCH_PRICE))),
                "rating": to_float(rating_text.split(" out of")[0]) if rating_text else None,
                "review_count": reviews,
                "sponsored": node.css_first(SEARCH_SPONSORED) is not None or "AdHolder" in (node.attributes.get("class") or ""),
            }
        )
    return {"total_results": parse_total_results(tree), "results": results}


# ---------- Product page ----------

_BSR_MAIN = re.compile(r"#\s?([\d,]+)\s+in\s+([^(#\n]+?)\s*(?:\(|$|#)", re.S)


def parse_bsr(text: str) -> tuple[int | None, str | None, list[dict]]:
    """Return (main BSR, main category, [{rank, category}, ...]) from a Best Sellers Rank block."""
    if "Best Sellers Rank" not in text and "Amazon Bestsellers Rank" not in text:
        return None, None, []
    segment = re.split(r"Best ?[Ss]ellers Rank:?", text, maxsplit=1)[-1]
    segment = segment.split("Customer Reviews")[0]
    ranks = [
        {"rank": int(m.group(1).replace(",", "")), "category": " ".join(m.group(2).split()).strip(" :")}
        for m in _BSR_MAIN.finditer(segment)
    ]
    if not ranks:
        return None, None, []
    return ranks[0]["rank"], ranks[0]["category"], ranks[1:]


def _parse_date(text: str) -> date | None:
    for fmt in ("%B %d, %Y", "%d %B %Y", "%b %d, %Y", "%d %b %Y", "%B %Y"):
        try:
            return datetime.strptime(text.strip(), fmt).date()
        except ValueError:
            continue
    return None


def parse_product(html: str, asin: str) -> dict:
    tree = HTMLParser(html)
    details: dict[str, str] = {}
    for li in tree.css(PRODUCT_DETAILS):
        raw = " ".join(li.text(separator=" ", strip=True).split())
        raw = raw.replace("‏", "").replace("‎", "")
        if ":" in raw:
            k, v = raw.split(":", 1)
            details[k.strip().lower()] = v.strip()

    subtitle_raw = _text(tree.css_first(PRODUCT_SUBTITLE))
    book_format, pub_from_sub = None, None
    if subtitle_raw:
        parts = [p.strip() for p in subtitle_raw.split("–" if "–" in subtitle_raw else "-")]
        book_format = parts[0] or None
        if len(parts) > 1:
            pub_from_sub = _parse_date(parts[-1])

    swatch = tree.css_first(PRODUCT_FORMAT_SWATCH)
    if swatch is not None:
        fmt = (swatch.attributes.get("id") or "").replace("tmm-grid-swatch-", "")
        if fmt:
            book_format = fmt.replace("_", " ").title()

    publisher_raw = details.get("publisher")
    publisher, pub_date = None, None
    if publisher_raw:
        publisher = re.sub(r"\s*\(.*\)$", "", publisher_raw).split(";")[0].strip() or None
        m = re.search(r"\(([^)]+)\)", publisher_raw)
        if m:
            pub_date = _parse_date(m.group(1))
    pub_date = pub_date or (_parse_date(details["publication date"]) if "publication date" in details else None) or pub_from_sub

    pages = None
    for key in ("print length", "paperback", "hardcover"):
        if key in details and "page" in details[key]:
            pages = to_int(details[key])
            break

    bsr_text = ""
    bsr_li = None
    for block in tree.css(PRODUCT_BSR_BLOCK):
        for li in block.css("li"):
            t = li.text(strip=True)
            if "Best Sellers Rank" in t or "Amazon Bestsellers Rank" in t:
                bsr_li = li
                break
        if bsr_li is not None:
            break
    if bsr_li is not None:
        bsr_text = bsr_li.text(separator=" ", strip=True)
    else:
        # Older page templates don't wrap the rank in its own <li>; fall back
        # to the whole block's text (node IDs won't be available then).
        for block in tree.css(PRODUCT_BSR_BLOCK):
            bsr_text += " " + block.text(separator=" ", strip=True)
    bsr, bsr_category, category_ranks = parse_bsr(" ".join(bsr_text.split()))
    if bsr_li is not None and category_ranks:
        # The sub-category links appear in the same order as the sub-category
        # ranks parsed from text above, so pair them up positionally.
        node_ids = []
        for a in bsr_li.css("ul.zg_hrsr a[href]"):
            href = a.attributes.get("href") or ""
            m = _NODE_ID.search(href)
            if m:
                node_ids.append(m.group(1))
        for entry, node_id in zip(category_ranks, node_ids):
            entry["node_id"] = node_id
    for entry in category_ranks:
        entry.setdefault("node_id", None)

    rating_node = tree.css_first(PRODUCT_RATING)
    rating = to_float((rating_node.attributes.get("title") or "").split(" out of")[0]) if rating_node else None

    return {
        "asin": asin,
        "title": _text(tree.css_first(PRODUCT_TITLE)),
        "subtitle": details.get("subtitle"),
        "authors": [a.text(strip=True) for a in tree.css(PRODUCT_AUTHORS)] or None,
        "publisher": publisher,
        "book_format": book_format,
        "price": parse_price(_text(tree.css_first(PRODUCT_PRICE))),
        "page_count": pages,
        "publication_date": pub_date,
        "rating": rating,
        "review_count": to_int(_text(tree.css_first(PRODUCT_REVIEWS))),
        "bsr": bsr,
        "bsr_category": bsr_category,
        "category_ranks": category_ranks,
    }


# ---------- Category Best Sellers page ----------

_DP_ASIN = re.compile(r"/dp/([A-Z0-9]{10})")


def _bestseller_asin(row) -> str | None:
    asin = (row.attributes.get("data-asin") or "").strip()
    if asin:
        return asin
    a = row.css_first('a[href*="/dp/"]')
    if a is None:
        return None
    m = _DP_ASIN.search(a.attributes.get("href") or "")
    return m.group(1) if m else None


def _bestseller_reviews(row) -> int | None:
    for rnode in row.css(BESTSELLER_REVIEWS):
        t = rnode.text(strip=True)
        if re.fullmatch(r"\(?[\d,.]+K?\)?", t):
            t = t.strip("()")
            return int(float(t[:-1]) * 1000) if t.endswith("K") else to_int(t)
    return None


def parse_bestsellers(html: str) -> dict:
    """Parse an Amazon category Best Sellers listing page (/gp/bestsellers/books/{node})."""
    tree = HTMLParser(html)
    rows = tree.css(BESTSELLER_ROW_MODERN) or tree.css(BESTSELLER_ROW_LEGACY)
    results = []
    seen: set[str] = set()
    rank_fallback = 0
    for row in rows:
        asin = _bestseller_asin(row)
        if not asin or asin in seen:
            continue
        seen.add(asin)
        rank_fallback += 1
        rank_node = row.css_first(BESTSELLER_RANK)
        rank = to_int(_text(rank_node)) if rank_node else None
        title_node = row.css_first(BESTSELLER_TITLE)
        title = title_node.attributes.get("alt") if (title_node is not None and title_node.tag == "img") else _text(title_node)
        rating_text = _text(row.css_first(BESTSELLER_RATING))
        results.append(
            {
                "rank": rank if rank is not None else rank_fallback,
                "asin": asin,
                "title": title,
                "price": parse_price(_text(row.css_first(BESTSELLER_PRICE))),
                "rating": to_float(rating_text.split(" out of")[0]) if rating_text else None,
                "review_count": _bestseller_reviews(row),
            }
        )
    results.sort(key=lambda r: r["rank"])
    return {"results": results}
