"""KDP listing-metadata policy checks for Listing Builder's two new field types: the book
description and the 7 backend search keyword fields. (Title/subtitle already have their own
checker in app.titles.compliance, reused here where the rules overlap.)

Description rules sourced from KDP's book-description help pages
(https://kdp.amazon.com/en_US/help/topic/G201189630 and
https://kdp.amazon.com/help/topic/G201189630, fetched 2026-11-26):
  - 4,000 character limit, counting any HTML tags.
  - Only a small set of HTML tags is supported: <br>, <p>, <b>, <em>, <i>, <u>, <h4>-<h6>,
    <ol>/<ul> with <li>. Any other tag is rejected (or stripped/shown as raw text by KDP).
  - No phone numbers, mailing addresses, email addresses, or website URLs.
  - No reviews, quotes, testimonials, or requests for customer reviews.
  - No advertisements or promotional material (reuses app.titles.compliance's phrase list).
  - No time-sensitive information (tour dates, "available now", etc.).
  - No price, availability, or alternative ordering information.
  - No a separate "Keywords:"/"Tags:" list tacked onto the description.
  - No Unicode emoji.
  (Pornographic/obscene content and BMVD spoilers are also prohibited but aren't something a
  rule-based checker can meaningfully evaluate -- left as a standing manual-review note.)

Backend search keyword rules sourced from KDP's keyword help page
(https://kdp.amazon.com/help?topicId=G201298500, fetched 2026-11-26):
  - Up to 7 keyword phrases, 50 characters each.
  - Don't repeat words already in the title, subtitle, contributor names, or chosen categories.
  - No subjective quality claims ("best novel ever").
  - No time-sensitive phrases ("new", "on sale", "available now").
  - No overly generic category words ("book").
  - No misspellings (not checkable here -- standing manual-review note).
  - No near-duplicate phrases that differ only in spacing, punctuation, capitalization, or
    singular/plural form.
  - No unauthorized author names or information that misrepresents the book.
  - No brands you don't own, or Amazon program names ("Kindle Unlimited", "KDP Select", ...).
  - No quotation marks around search terms.
  - No HTML tags.
  KDP notes this list isn't exhaustive -- all entries must comply with its Terms and Conditions.
"""
import re

from app.titles.compliance import (
    HTML_TAG_RE,
    PLACEHOLDER_VALUES,
    PROMOTIONAL_PHRASES,
    SALES_RANK_PHRASES,
)

DESCRIPTION_MAX_CHARS = 4000
SUPPORTED_DESCRIPTION_TAGS = {"br", "p", "b", "em", "i", "u", "h4", "h5", "h6", "ol", "ul", "li"}

BACKEND_KEYWORD_MAX_CHARS = 50
BACKEND_KEYWORD_MAX_FIELDS = 7

REVIEW_REQUEST_PHRASES = [
    "leave a review", "write a review", "customer review", "5-star review", "5 star review",
    "testimonial", "as seen in", "as featured in",
]
AVAILABILITY_PHRASES = [
    "available now", "in stock", "order now", "buy now", "out now", "available today",
]
TIME_SENSITIVE_PHRASES = [
    "book tour", "book signing", "webinar", "live event", "this week only",
]
AMAZON_PROGRAM_NAMES = [
    "kindle unlimited", "kindle+", "kdp select", "kindle select", "amazon prime", "audible",
    "goodreads", "kindle vella",
]
GENERIC_CATEGORY_WORDS = {"book", "books", "ebook", "ebooks", "novel", "novels"}

URL_RE = re.compile(r"(https?://|www\.)\S+", re.IGNORECASE)
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
PHONE_RE = re.compile(r"(?<!\d)(\(?\d{3}\)?[\s.-]?\d{3}[\s.-]?\d{4})(?!\d)")
EMOJI_RE = re.compile(
    "[" "\U0001F300-\U0001FAFF" "\U00002600-\U000027BF" "\U0001F1E6-\U0001F1FF" "]",
    re.UNICODE,
)
KEYWORD_TAG_LIST_RE = re.compile(r"\b(keywords?|tags?)\s*:", re.IGNORECASE)
QUOTE_RE = re.compile(r'["“”]')

MANUAL_REVIEW_NOTE = (
    "KDP also prohibits pornographic/obscene content and spoilers for books, music, video or "
    "DVDs -- not something a rule-based checker can verify, so give the final description a "
    "quick manual read before publishing."
)


def _contains_phrase(text_lower: str, phrase: str) -> bool:
    return re.search(r"(?<!\w)" + re.escape(phrase) + r"(?!\w)", text_lower) is not None


def _strip_tags_for_count(html: str) -> int:
    # KDP counts HTML tags toward the 4,000-character limit, so the raw length is what matters
    # -- this just mirrors that directly rather than stripping anything.
    return len(html)


def check_description(html: str) -> dict:
    """Check a book description (as the HTML string that will be submitted to KDP) against
    KDP's description formatting and content policy.

    Returns {"passed": bool, "violations": [...], "warnings": [...], "char_count": int}.
    """
    html = html or ""
    text_lower = re.sub(HTML_TAG_RE, " ", html).lower()
    violations: list[str] = []
    warnings: list[str] = [MANUAL_REVIEW_NOTE]

    char_count = _strip_tags_for_count(html)
    if char_count > DESCRIPTION_MAX_CHARS:
        violations.append(
            f"Description is {char_count} characters (including HTML tags); KDP's limit is "
            f"{DESCRIPTION_MAX_CHARS}."
        )
    if not html.strip():
        violations.append("Description is empty.")
        return {"passed": False, "violations": violations, "warnings": warnings, "char_count": 0}

    for tag in re.findall(r"<\s*/?\s*([a-zA-Z0-9]+)", html):
        if tag.lower() not in SUPPORTED_DESCRIPTION_TAGS:
            violations.append(
                f'Uses the unsupported HTML tag "<{tag}>" -- KDP only supports '
                f"{', '.join(sorted(SUPPORTED_DESCRIPTION_TAGS))}."
            )

    if URL_RE.search(html):
        violations.append("Contains a website URL, which KDP does not allow in descriptions.")
    if EMAIL_RE.search(html):
        violations.append("Contains an email address, which KDP does not allow in descriptions.")
    if PHONE_RE.search(html):
        violations.append("Contains what looks like a phone number, which KDP does not allow.")
    if EMOJI_RE.search(html):
        violations.append("Contains a Unicode emoji, which KDP does not allow in descriptions.")
    if KEYWORD_TAG_LIST_RE.search(html):
        violations.append('Contains a "Keywords:"/"Tags:" list -- KDP does not allow keyword lists in descriptions.')

    for phrase in REVIEW_REQUEST_PHRASES:
        if _contains_phrase(text_lower, phrase):
            violations.append(f'Contains a review/testimonial reference ("{phrase}"), which KDP prohibits.')
    for phrase in PROMOTIONAL_PHRASES:
        if _contains_phrase(text_lower, phrase):
            violations.append(f'Contains promotional language ("{phrase}"), which KDP prohibits.')
    for phrase in AVAILABILITY_PHRASES:
        if _contains_phrase(text_lower, phrase):
            violations.append(f'Contains availability/ordering information ("{phrase}"), which KDP prohibits.')
    for phrase in TIME_SENSITIVE_PHRASES:
        if _contains_phrase(text_lower, phrase):
            violations.append(f'Contains time-sensitive information ("{phrase}"), which KDP prohibits.')
    for value in PLACEHOLDER_VALUES:
        if _contains_phrase(text_lower, value):
            violations.append(f'Contains a placeholder value ("{value}") -- use the real description.')

    return {"passed": len(violations) == 0, "violations": violations, "warnings": warnings, "char_count": char_count}


def check_backend_keyword(keyword: str, exclude_words: set[str] | None = None) -> dict:
    """Check a single backend search keyword phrase against KDP's keyword policy.

    exclude_words is the set of (lowercased) words already covered by the title, subtitle,
    contributor names, or chosen categories -- repeating one of those words is against policy.
    Returns {"passed": bool, "violations": [...], "warnings": [...], "char_count": int}.
    """
    keyword = (keyword or "").strip()
    exclude_words = exclude_words or set()
    violations: list[str] = []
    warnings: list[str] = []

    if not keyword:
        return {"passed": False, "violations": ["Keyword is empty."], "warnings": warnings, "char_count": 0}

    char_count = len(keyword)
    if char_count > BACKEND_KEYWORD_MAX_CHARS:
        violations.append(f'"{keyword}" is {char_count} characters; KDP\'s limit per field is {BACKEND_KEYWORD_MAX_CHARS}.')

    keyword_lower = keyword.lower()
    if HTML_TAG_RE.search(keyword):
        violations.append(f'"{keyword}" contains HTML tags, which KDP does not allow.')
    if QUOTE_RE.search(keyword):
        violations.append(f'"{keyword}" has quotation marks -- KDP asks for plain terms, not quoted exact phrases.')

    words = set(keyword_lower.split())
    overlap = words & exclude_words
    if overlap:
        violations.append(
            f'"{keyword}" repeats {", ".join(sorted(overlap))} already covered by the title, subtitle, '
            "or chosen categories -- KDP asks backend keywords to add new ground instead."
        )

    if words <= GENERIC_CATEGORY_WORDS:
        violations.append(f'"{keyword}" is just a generic category word, which KDP prohibits as a keyword.')

    for phrase in SALES_RANK_PHRASES:
        if _contains_phrase(keyword_lower, phrase):
            violations.append(f'"{keyword}" makes a subjective/sales-rank claim ("{phrase}"), which KDP prohibits.')
    for phrase in PROMOTIONAL_PHRASES + ["new"]:
        if _contains_phrase(keyword_lower, phrase):
            violations.append(f'"{keyword}" contains time-sensitive/promotional language ("{phrase}"), which KDP prohibits.')
    for phrase in AMAZON_PROGRAM_NAMES:
        if _contains_phrase(keyword_lower, phrase):
            violations.append(f'"{keyword}" references an Amazon program name ("{phrase}"), which KDP prohibits.')

    if not violations:
        warnings.append(
            "KDP also disallows misspellings and brand names you don't own -- this checker can't verify "
            "either automatically, so give each keyword a quick manual read."
        )

    return {"passed": len(violations) == 0, "violations": violations, "warnings": warnings, "char_count": char_count}
