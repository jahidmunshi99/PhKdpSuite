"""Pack the best keywords into KDP's 7 keyword boxes (50 characters each).

Rules:
- Words already in the title or subtitle are dropped (Amazon indexes those already).
- Each word appears once across all boxes.
- Forbidden words (store names, sales claims, competitor author names) are removed.
- Higher-scoring phrases are placed first; phrases keep their natural word order.
"""
from app.keywords.text import FORBIDDEN_TOKENS, STOPWORDS, tokens

BOXES = 7
BOX_LIMIT = 50


def build_boxes(ranked_keywords: list[str], title: str, subtitle: str = "",
                blocked_words: set[str] | None = None) -> dict:
    used = set(tokens(title)) | set(tokens(subtitle))
    blocked = FORBIDDEN_TOKENS | {w.lower() for w in (blocked_words or set())}
    phrases: list[str] = []
    for kw in ranked_keywords:
        words = [w for w in tokens(kw) if w not in used and w not in blocked and w not in STOPWORDS]
        if not words:
            continue
        phrase = " ".join(words)
        if len(phrase) > BOX_LIMIT:
            continue
        phrases.append(phrase)
        used.update(words)

    boxes = ["" for _ in range(BOXES)]
    leftover = []
    for phrase in phrases:
        placed = False
        # first box with room, so the strongest phrases fill the earliest boxes
        for i in range(BOXES):
            candidate = f"{boxes[i]} {phrase}".strip()
            if len(candidate) <= BOX_LIMIT:
                boxes[i] = candidate
                placed = True
                break
        if not placed:
            leftover.append(phrase)
    return {
        "boxes": [{"box": i + 1, "text": b, "chars": len(b)} for i, b in enumerate(boxes)],
        "unused_phrases": leftover,
        "excluded_title_words": sorted(set(tokens(title)) | set(tokens(subtitle))),
    }
