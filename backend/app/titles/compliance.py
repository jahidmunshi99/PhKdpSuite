"""KDP title/subtitle metadata-policy compliance checks.

Rules sourced from KDP's official title & subtitle metadata guidelines
(https://kdp.amazon.com/en_US/help/topic/G201953870, fetched 2026-11-25):
  - Title + subtitle combined must be fewer than 200 characters.
  - Title must match the book cover exactly -- no extra descriptive text (this checker
    can't verify the cover itself, so it only flags the length/content rules below).
  - No generic, repeated keyword stuffing (e.g. "notebook", "journal", "gift", "planner").
  - No unauthorized references to other titles, authors, or trademarks (not automatically
    detectable -- flagged as a standing warning for manual review).
  - No false claims of contribution/authorship (same -- manual-review warning).
  - No sales-rank claims ("bestselling", "#1", "award-winning", etc.).
  - No promotional language ("free", "on sale", "new release", "limited time", etc.).
  - No titles made only of punctuation.
  - No placeholder values ("unknown", "n/a", "none", "null", "blank", "tbd", "untitled").
  - No HTML tags.
Subtitles must follow the identical rules as titles.
"""
import re

MAX_COMBINED_CHARS = 200

SALES_RANK_PHRASES = [
    "bestselling", "best selling", "best-selling", "#1", "number 1", "number one",
    "award winning", "award-winning", "top rated", "top-rated", "highest rated",
]
PROMOTIONAL_PHRASES = [
    "free", "on sale", "sale price", "new release", "limited time", "limited time offer",
    "discount", "% off", "percent off", "coupon code",
]
PLACEHOLDER_VALUES = [
    "unknown", "n/a", "na", "none", "null", "blank", "tbd", "untitled",
    "lorem ipsum", "test title", "sample title", "placeholder",
]
GENERIC_STUFFING_WORDS = [
    "notebook", "journal", "diary", "gift", "gifts", "planner", "logbook", "composition book",
]
HTML_TAG_RE = re.compile(r"<[^>]+>")
PUNCTUATION_ONLY_RE = re.compile(r"^[\W_]+$", re.UNICODE)

MANUAL_REVIEW_NOTE = (
    "KDP also disallows unauthorized references to other authors/titles, unauthorized "
    "trademark references, and false authorship/contribution claims -- this checker can't "
    "verify those automatically, so give each candidate a quick manual read before publishing."
)


def _contains_phrase(text_lower: str, phrase: str) -> bool:
    return re.search(r"(?<!\w)" + re.escape(phrase) + r"(?!\w)", text_lower) is not None


def check(title: str, subtitle: str = "") -> dict:
    """Check a title/subtitle pair against KDP's title & subtitle metadata policy.

    Returns {"passed": bool, "violations": [...], "warnings": [...], "char_count": int}.
    Violations are things KDP is documented to reject outright; warnings are judgement-call
    items worth a human glance rather than hard failures.
    """
    title = (title or "").strip()
    subtitle = (subtitle or "").strip()
    combined = f"{title} {subtitle}".strip() if subtitle else title
    combined_lower = combined.lower()
    violations: list[str] = []
    warnings: list[str] = [MANUAL_REVIEW_NOTE]

    if not title:
        return {"passed": False, "violations": ["Title is empty."], "warnings": warnings, "char_count": 0}

    char_count = len(combined)
    if char_count >= MAX_COMBINED_CHARS:
        violations.append(
            f"Title + subtitle is {char_count} characters; KDP requires fewer than {MAX_COMBINED_CHARS}."
        )

    for part_name, part in (("Title", title), ("Subtitle", subtitle)):
        if not part:
            continue
        if HTML_TAG_RE.search(part):
            violations.append(f"{part_name} contains HTML tags, which KDP does not allow.")
        if PUNCTUATION_ONLY_RE.match(part):
            violations.append(f"{part_name} is made only of punctuation, which KDP does not allow.")

    for phrase in SALES_RANK_PHRASES:
        if _contains_phrase(combined_lower, phrase):
            violations.append(f'Contains a sales-rank claim ("{phrase}"), which KDP prohibits in titles.')
    for phrase in PROMOTIONAL_PHRASES:
        if _contains_phrase(combined_lower, phrase):
            violations.append(f'Contains promotional language ("{phrase}"), which KDP prohibits in titles.')
    for value in PLACEHOLDER_VALUES:
        if _contains_phrase(combined_lower, value):
            violations.append(f'Contains a placeholder value ("{value}") -- use the real title.')

    stuffed = [w for w in GENERIC_STUFFING_WORDS if combined_lower.count(w) >= 2]
    for w in stuffed:
        violations.append(
            f'The generic term "{w}" appears more than once -- KDP treats repeated generic '
            "keywords as keyword stuffing."
        )
    single_generic = [w for w in GENERIC_STUFFING_WORDS if combined_lower.count(w) == 1 and w not in stuffed]
    if single_generic and len(title.split()) <= 3:
        warnings.append(
            "Title leans on a generic word (" + ", ".join(single_generic) + ") with little else -- "
            "make sure it still matches your real book cover and isn't just a keyword stuffed in."
        )

    return {"passed": len(violations) == 0, "violations": violations, "warnings": warnings, "char_count": char_count}
