"""Relevance of a keyword to the book: local embedding model, word overlap as fallback.

The embedding model (bge-small, ~130 MB) runs on your own machine. No API calls, no token cost.
"""
import logging
import math

from app.config import get_settings
from app.keywords.text import content_tokens

log = logging.getLogger(__name__)
_model = None
_model_failed = False


def _get_model():
    global _model, _model_failed
    if _model is None and not _model_failed:
        if get_settings().embedding_model.lower() in ("", "none"):
            _model_failed = True
            return None
        try:
            from fastembed import TextEmbedding

            _model = TextEmbedding(get_settings().embedding_model, cache_dir=get_settings().model_cache_dir)
        except Exception as exc:  # no network, model missing, etc.
            log.warning("Embedding model unavailable, using word overlap: %s", exc)
            _model_failed = True
    return _model


def _cos(a, b) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    # a/b come from the embedding model as numpy float32 arrays, so every
    # intermediate value above is a numpy scalar. Cast to a native Python
    # float here so nothing numpy ever leaves this function — numpy.float32
    # is not JSON-serializable, and that type would otherwise silently ride
    # along into the report dict that gets stored as JSON.
    return float(dot / (na * nb)) if na and nb else 0.0


def overlap_relevance(book_text: str, keyword: str) -> float:
    book = set(content_tokens(book_text))
    kw = content_tokens(keyword)
    if not kw:
        return 0.0
    hits = sum(1 for t in kw if t in book or any(t[:5] == b[:5] for b in book if len(t) > 4 and len(b) > 4))
    return hits / len(kw)


def relevance_scores(book_text: str, keywords: list[str]) -> tuple[dict[str, float], str]:
    """Return ({keyword: 0..1}, method). Cosine is mapped so 0.55 → 0 and 0.85 → 1.

    Pure embedding similarity is not trustworthy on its own here: short generic
    phrases (book-marketing words like "guide", "handbook", "for beginners")
    cluster close together in embedding space regardless of actual subject, so
    an unrelated Amazon autocomplete suggestion (holiday items, grocery terms,
    unrelated gift ideas — the kind of filler Amazon's autocomplete sometimes
    returns for a weak prefix) can still score a deceptively high cosine. KDP
    search is a literal-text match anyway, so a keyword that shares none of the
    book's own words needs real evidence, not just vague semantic closeness.
    We gate the embedding score with word overlap, scaled by how much of the
    keyword's own words actually appear in the book (not just whether any do):
    a long Amazon-suggested phrase where only one of six words is on-topic
    ("...vegetable gardening gifts... west cascades ebt eligible las vegas")
    should not ride the embedding score of its one relevant word all the way
    to full marks. Zero overlap keeps 30% of the embedding score (room for a
    genuine synonym the overlap check can't see); full overlap keeps 100%;
    between the two it scales linearly, so a phrase that is mostly off-topic
    words still gets pulled down even though it technically isn't zero.
    """
    if not keywords:
        return {}, "none"
    overlap = {k: overlap_relevance(book_text, k) for k in keywords}
    model = _get_model()
    if model is None:
        return {k: round(overlap[k], 3) for k in keywords}, "word-overlap"
    vectors = list(model.embed([book_text] + keywords))
    book_vec = vectors[0]
    out = {}
    for kw, vec in zip(keywords, vectors[1:]):
        cos = _cos(book_vec, vec)
        emb = min(1.0, max(0.0, (cos - 0.55) / 0.30))
        blended = emb * (0.3 + 0.7 * overlap[kw])
        out[kw] = round(float(blended), 3)
    return out, "embedding"
