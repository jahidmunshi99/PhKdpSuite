"""Rule-based Title Builder.

Turns a finished Keyword Research report's already-scored keywords into a set of
title/subtitle candidates using common KDP title patterns, each checked against KDP's
title/subtitle metadata policy (app.titles.compliance). No AI/LLM call is used -- this is
pure template substitution + scoring off data the Keyword Research report already fetched,
consistent with the rest of this project's token-efficient, custom-built approach.
"""
from app.titles import compliance

TITLE_TEMPLATES = [
    "{kw}",
    "{kw} for Beginners",
    "The Complete Guide to {kw}",
    "The Ultimate Guide to {kw}",
    "{kw} Made Simple",
    "{kw} 101",
    "Mastering {kw}",
    "The {kw} Handbook",
    "{kw}: A Beginner's Guide",
    "{kw} Essentials",
]

SUBTITLE_TEMPLATES = [
    "A Step-by-Step Guide to {kw2}",
    "A Simple Guide to {kw2}",
    "Everything You Need to Know About {kw2}",
    "Practical Tips and Strategies for {kw2}",
    "The Beginner's Guide to {kw2}",
]

STOPWORDS = {"a", "an", "the", "for", "to", "of", "and", "in", "on", "with", "your"}

# Amazon autocomplete/search phrases sometimes surface an actual competing author's name
# (e.g. "vegetable gardening jill mcsheehy" -- a real author who ranks for that topic).
# KDP prohibits unauthorized references to other authors in a title, and that's not something
# compliance.check() can verify on its own, so this is filtered out *before* a keyword is ever
# used to drive a title/subtitle, rather than relying on the compliance check to catch it after
# the fact. This is a heuristic (a short list of common English first names), not a name
# database -- it won't catch every case, but it stops the common pattern of a two-word
# "<first name> <last name>" keyword being turned straight into a title.
COMMON_FIRST_NAMES = {
    "james", "john", "robert", "michael", "william", "david", "richard", "joseph", "thomas",
    "charles", "christopher", "daniel", "matthew", "anthony", "mark", "donald", "steven", "paul",
    "andrew", "joshua", "kenneth", "kevin", "brian", "george", "edward", "ronald", "timothy",
    "jason", "jeffrey", "ryan", "jacob", "gary", "nicholas", "eric", "jonathan", "stephen",
    "larry", "justin", "scott", "brandon", "benjamin", "samuel", "gregory", "frank", "raymond",
    "alexander", "patrick", "jack", "dennis", "jerry", "tyler", "aaron", "henry", "peter", "adam",
    "mary", "patricia", "jennifer", "linda", "elizabeth", "barbara", "susan", "jessica", "sarah",
    "karen", "lisa", "nancy", "betty", "sandra", "margaret", "ashley", "kimberly", "emily",
    "donna", "michelle", "carol", "amanda", "melissa", "deborah", "stephanie", "rebecca", "laura",
    "sharon", "cynthia", "kathleen", "amy", "angela", "shirley", "anna", "brenda", "pamela",
    "emma", "nicole", "helen", "samantha", "katherine", "christine", "debra", "rachel", "carolyn",
    "janet", "catherine", "maria", "heather", "diane", "ruth", "julie", "olivia", "joyce", "virginia",
    "victoria", "kelly", "lauren", "christina", "joan", "evelyn", "judith", "megan", "andrea",
    "cheryl", "hannah", "jacqueline", "martha", "gloria", "teresa", "ann", "sara", "madison",
    "frances", "kathryn", "janice", "jean", "abigail", "alice", "julia", "judy", "sophia", "grace",
    "denise", "amber", "doris", "marilyn", "danielle", "beverly", "isabella", "theresa", "diana",
    "natalie", "brittany", "charlotte", "marie", "kayla", "alexis", "lori", "jill",
}


def _has_adjacent_duplicate_word(text: str) -> bool:
    """True if the same word (case-insensitive) appears twice in a row -- the giveaway that a
    template's own word ("Handbook", "Essentials", "101"...) duplicated a word already present
    in the keyword it was applied to, e.g. "...Handbook Handbook" or "...Essentials Essentials"."""
    words = text.lower().replace(":", " ").split()
    return any(a == b for a, b in zip(words, words[1:]))


def _title_case(phrase: str) -> str:
    words = phrase.split()
    if not words:
        return phrase
    out = []
    for i, w in enumerate(words):
        lw = w.lower()
        if 0 < i < len(words) - 1 and lw in STOPWORDS:
            out.append(lw)
        else:
            out.append(lw[:1].upper() + lw[1:])
    return " ".join(out)


def _looks_like_a_persons_name(kw: str) -> bool:
    """True if a keyword phrase looks like it ends in "<first name> <last name>" --
    i.e. a real author's name picked up from Amazon autocomplete/search data, rather than
    a genuine topic phrase. See COMMON_FIRST_NAMES above for why this check exists."""
    words = kw.split()
    if len(words) < 2:
        return False
    for i in range(len(words) - 1):
        first, last = words[i], words[i + 1]
        if first in COMMON_FIRST_NAMES and last.isalpha() and len(last) >= 3:
            return True
    return False


def _top_keywords(keywords: list[dict], limit: int) -> list[dict]:
    """Prefer multi-word phrases (they read better as titles than single generic words),
    skipping any that look like a competing author's name (see _looks_like_a_persons_name)."""
    seen = set()
    multi, single = [], []
    for k in keywords:
        kw = (k.get("keyword") or "").strip().lower()
        if not kw or kw in seen or _looks_like_a_persons_name(kw):
            continue
        seen.add(kw)
        (multi if len(kw.split()) >= 2 else single).append(k)
    ordered = multi + single
    return ordered[:limit]


def _keyword_strength(text: str, keywords: list[dict]) -> float:
    text_lower = text.lower()
    total = 0.0
    for k in keywords:
        kw = (k.get("keyword") or "").lower()
        if kw and kw in text_lower:
            total += k.get("kos", 0) or 0
    return round(total, 2)


def generate(report_result: dict, max_candidates: int = 10) -> dict:
    keywords = report_result.get("keywords") or []
    if not keywords:
        raise ValueError("This Keyword Research report has no scored keywords to build titles from.")
    if max_candidates < 1:
        raise ValueError("max_candidates must be at least 1.")

    primary_pool = _top_keywords(keywords, 8) or keywords[:5]
    candidates = []
    seen_titles = set()

    for i, pk in enumerate(primary_pool):
        core = _title_case(pk["keyword"])
        # Try the templates in cycling order starting at this keyword's slot; skip any that
        # would stack a duplicate word onto the keyword itself (e.g. a "handbook" keyword run
        # through "The {kw} Handbook"), falling back to the bare keyword if every one collides.
        title = None
        for offset in range(len(TITLE_TEMPLATES) + 1):
            if offset == len(TITLE_TEMPLATES):
                candidate_title = core
            else:
                t_tpl = TITLE_TEMPLATES[(i + offset) % len(TITLE_TEMPLATES)]
                candidate_title = t_tpl.format(kw=core)
            if not _has_adjacent_duplicate_word(candidate_title) and candidate_title.lower() not in seen_titles:
                title = candidate_title
                break
        if title is None:
            continue
        seen_titles.add(title.lower())

        core_words = set(core.lower().split())
        sub_kw = next(
            (k for k in keywords
             if k is not pk and not (set((k.get("keyword") or "").lower().split()) & core_words)
             and not _looks_like_a_persons_name((k.get("keyword") or "").lower())),
            None,
        )
        subtitle = ""
        if sub_kw:
            s_tpl = SUBTITLE_TEMPLATES[i % len(SUBTITLE_TEMPLATES)]
            subtitle = s_tpl.format(kw2=_title_case(sub_kw["keyword"]))

        check = compliance.check(title, subtitle)
        candidates.append({
            "title": title,
            "subtitle": subtitle,
            "compliance": check,
            "keyword_strength": _keyword_strength(f"{title} {subtitle}", keywords),
            "based_on_keyword": pk["keyword"],
        })

    # A couple of plain, subtitle-less variants of the single best keyword too -- a short,
    # literal title is often the safest real-world choice, not just the most keyword-dense one.
    if primary_pool:
        best = primary_pool[0]
        plain_title = _title_case(best["keyword"])
        if plain_title.lower() not in seen_titles:
            seen_titles.add(plain_title.lower())
            candidates.append({
                "title": plain_title,
                "subtitle": "",
                "compliance": compliance.check(plain_title, ""),
                "keyword_strength": _keyword_strength(plain_title, keywords),
                "based_on_keyword": best["keyword"],
            })

    candidates.sort(key=lambda c: (c["compliance"]["passed"], c["keyword_strength"]), reverse=True)
    candidates = candidates[:max_candidates]

    return {
        "candidates": candidates,
        "stats": {"keywords_considered": len(keywords), "candidates_generated": len(candidates)},
        "notes": [
            "Titles are generated from this report's scored keywords using common KDP title "
            "patterns -- no AI is used to write them. Pick the candidate that best reflects "
            "your actual book, and give it a final manual read against KDP's title policy "
            "before publishing (the compliance check can't verify cover-match or trademark use).",
        ],
    }
