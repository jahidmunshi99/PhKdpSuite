"""Title Builder: rule-based by default, with an optional AI-assisted copy mode.

Two copy modes:
  - "rule_based" (default): template substitution + scoring off a finished Keyword Research
    report's already-scored keywords, checked against KDP's title/subtitle metadata policy
    (app.titles.compliance). No AI/LLM call is used -- consistent with this project's
    token-efficient, custom-built approach.
  - "ai_assisted": sends the report's top keywords (and the book's working title/subtitle, if
    any) to the AI provider configured in Settings (app.ai.client / app.ai.settings_store),
    asking it to write title/subtitle candidates. Every AI-written candidate is run through the
    exact same compliance.check() as rule-based candidates -- the AI is never trusted to know
    KDP's policy itself, only to write the copy.
"""
import json

from app.ai.client import AIError, generate_text
from app.titles import compliance

COPY_MODES = {"rule_based", "ai_assisted"}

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


def _parse_json_array(text: str) -> list:
    """Extracts a JSON array from an AI response, tolerating a ```json ... ``` fence or
    leading/trailing prose around the array -- models don't always return bare JSON even when
    asked to."""
    text = text.strip()
    if text.startswith("```"):
        text = text.split("```")[1]
        if text.startswith("json"):
            text = text[4:]
    text = text.strip()
    start, end = text.find("["), text.rfind("]")
    if start == -1 or end == -1 or end < start:
        raise AIError("The AI response didn't contain a recognizable list of candidates.")
    try:
        data = json.loads(text[start : end + 1])
    except json.JSONDecodeError as exc:
        raise AIError("The AI response wasn't valid JSON.") from exc
    if not isinstance(data, list):
        raise AIError("The AI response wasn't a JSON list.")
    return data


def _generate_ai_candidates(
    keywords: list[dict], max_candidates: int, ai_config: dict,
    book_title: str | None, book_subtitle: str | None,
) -> list[dict]:
    top = _top_keywords(keywords, 10) or keywords[:6]
    keyword_lines = "\n".join(f"- {k['keyword']} (demand score {k.get('kos', 0):.0f}/100)" for k in top)
    working_title = f'Working title: "{book_title}"' + (f' / "{book_subtitle}"' if book_subtitle else "")

    system = (
        "You write Amazon KDP book titles and subtitles. Follow KDP's title/subtitle metadata "
        "policy strictly: no claims about sales rank or bestseller status, no promotional language "
        "(\"free\", \"bonus\", \"included\"), no placeholder text, no HTML, combined title+subtitle "
        "under 200 characters, and do not repeat the same generic word more than twice. "
        "Respond with ONLY a JSON array, no other text, no markdown fence."
    )
    prompt = (
        f"{working_title}\n\nTop keywords for this book, by demand:\n{keyword_lines}\n\n"
        f"Write {max_candidates} distinct title/subtitle candidate pairs that would rank well for "
        f"these keywords. Each should read as a real, appealing book title -- not just a keyword "
        f"stuffed in. A subtitle is optional (use \"\" if none).\n\n"
        f'Respond as a JSON array like: [{{"title": "...", "subtitle": "..."}}, ...]'
    )

    try:
        raw = generate_text(
            system, prompt, provider=ai_config["provider"], api_key=ai_config.get("api_key"),
            model=ai_config.get("model"), ollama_base_url=ai_config.get("ollama_base_url"),
        )
        items = _parse_json_array(raw)
    except AIError:
        raise
    except Exception as exc:  # defensive: never let a malformed AI response crash the request
        raise AIError(f"Could not parse the AI response: {exc}") from exc

    candidates = []
    seen_titles = set()
    for item in items:
        if not isinstance(item, dict):
            continue
        title = str(item.get("title") or "").strip()
        subtitle = str(item.get("subtitle") or "").strip()
        if not title or title.lower() in seen_titles:
            continue
        seen_titles.add(title.lower())
        candidates.append({
            "title": title,
            "subtitle": subtitle,
            "compliance": compliance.check(title, subtitle),
            "keyword_strength": _keyword_strength(f"{title} {subtitle}", keywords),
            "based_on_keyword": top[0]["keyword"] if top else None,
        })
    if not candidates:
        raise AIError("The AI provider didn't return any usable title candidates.")
    return candidates


def _generate_rule_based_candidates(keywords: list[dict], max_candidates: int) -> list[dict]:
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

    return candidates


def generate(
    report_result: dict, max_candidates: int = 10, copy_mode: str = "rule_based",
    ai_config: dict | None = None, book_title: str | None = None, book_subtitle: str | None = None,
) -> dict:
    if copy_mode not in COPY_MODES:
        raise ValueError(f"copy_mode must be one of {sorted(COPY_MODES)}.")
    keywords = report_result.get("keywords") or []
    if not keywords:
        raise ValueError("This Keyword Research report has no scored keywords to build titles from.")
    if max_candidates < 1:
        raise ValueError("max_candidates must be at least 1.")

    if copy_mode == "ai_assisted":
        if not ai_config or not ai_config.get("provider"):
            raise ValueError(
                "AI-assisted mode needs a provider configured first -- set one up in "
                "Settings → AI integration, or pick Rule-based for now."
            )
        candidates = _generate_ai_candidates(keywords, max_candidates, ai_config, book_title, book_subtitle)
        note = (
            f"Titles were written by {ai_config['provider']} from this report's top scored keywords, "
            "then checked against KDP's title/subtitle metadata policy the same way as rule-based "
            "candidates. Read them over for accuracy and voice before publishing -- an AI can still "
            "write something that doesn't match your actual book."
        )
    else:
        candidates = _generate_rule_based_candidates(keywords, max_candidates)
        note = (
            "Titles are generated from this report's scored keywords using common KDP title "
            "patterns -- no AI is used to write them. Pick the candidate that best reflects "
            "your actual book, and give it a final manual read against KDP's title policy "
            "before publishing (the compliance check can't verify cover-match or trademark use)."
        )

    candidates.sort(key=lambda c: (c["compliance"]["passed"], c["keyword_strength"]), reverse=True)
    candidates = candidates[:max_candidates]

    return {
        "candidates": candidates,
        "copy_mode": copy_mode,
        "stats": {"keywords_considered": len(keywords), "candidates_generated": len(candidates)},
        "notes": [note],
    }
