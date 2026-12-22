"""Text helpers: normalisation, stopwords, seed generation from a title and subtitle."""
import re

STOPWORDS = {
    "a", "an", "the", "and", "or", "of", "to", "in", "on", "at", "for", "with", "by", "from", "your", "you",
    "my", "our", "is", "are", "be", "it", "its", "into", "how", "what", "that", "this", "these", "those",
    "as", "up", "out", "over", "more", "than", "all", "any", "every", "will", "can", "get", "make",
    "simple", "complete", "ultimate", "essential", "easy", "guide", "book", "books", "edition", "volume",
    "vol", "step", "steps", "ways", "way", "tips", "plus", "including", "using", "about",
}

# Words KDP keywords must not carry: claims, store names, and filler Amazon ignores.
FORBIDDEN_TOKENS = {
    "bestseller", "bestselling", "best-seller", "free", "new", "sale", "discount", "cheap", "amazon",
    "kindle", "unlimited", "kdp", "ebook", "paperback", "hardcover", "audible", "prime",
}

_SPLIT = re.compile(r"[:;,–—|()\[\]!?/]+|\s-\s")


def normalize(text: str) -> str:
    text = text.lower().replace("’", "'").replace("&", " and ")
    text = re.sub(r"[^a-z0-9' ]+", " ", text)
    return " ".join(text.split())


def tokens(text: str) -> list[str]:
    return [t.strip("'") for t in normalize(text).split() if t.strip("'")]


def content_tokens(text: str) -> list[str]:
    return [t for t in tokens(text) if t not in STOPWORDS and len(t) > 1 and not t.isdigit()]


def make_seeds(title: str, subtitle: str = "", limit: int = 5) -> list[str]:
    """Searchable phrases from the title, then the subtitle.

    A seed starts and ends on a content word, may keep small words inside ("gardening for
    beginners"), holds 2-3 content words, and never crosses punctuation.
    """
    found: list[tuple[int, int, int, str]] = []  # (content_count != 2, source, position, phrase)
    for source_rank, source in enumerate((title, subtitle)):
        for segment in _SPLIT.split(source or ""):
            words = tokens(segment)
            content = [w not in STOPWORDS and len(w) > 1 and not w.isdigit() for w in words]
            for i in range(len(words)):
                if not content[i]:
                    continue
                for j in range(i + 1, min(i + 5, len(words))):
                    if not content[j]:
                        continue
                    n_content = sum(content[i:j + 1])
                    if n_content > 3:
                        break
                    if (j - i + 1) - n_content > 1:  # at most one small word inside
                        continue
                    found.append((n_content != 2, source_rank, i, " ".join(words[i:j + 1])))
            singles = [w for w, c in zip(words, content) if c]
            if len(singles) == 1:
                found.append((True, source_rank, 0, singles[0]))
    found.sort()
    seeds: list[str] = []
    for *_, phrase in found:
        if phrase not in seeds:
            seeds.append(phrase)
    return seeds[:limit]
