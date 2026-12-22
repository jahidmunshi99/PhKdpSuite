"""Niche Finder: compare several book ideas side by side and rank them by opportunity.

For each idea (title + subtitle) this runs the same Keyword Research and Competitor
Analyzer pipelines already used by their own tabs, then combines each idea's results into
one 0-100 Success Score so several ideas can be ranked against each other at a glance.

A failure on one idea (e.g. Amazon slows us down) does not stop the whole comparison --
that idea is recorded with its error and the rest still run.
"""
from typing import Callable

from sqlalchemy.orm import Session

from app.competitors import pipeline as competitor_pipeline
from app.keywords import pipeline as keyword_pipeline
from app.scraper.http import BlockedError

MAX_NICHES = 5

# Maps a Niche Finder depth onto the depth used for each underlying report. Category
# Finder is deliberately left out here -- it adds ~10-12 minutes per idea on its own,
# which does not scale well once you are comparing several ideas at once.
DEPTHS = {
    "quick": {"keyword_depth": "quick", "competitor_depth": "quick"},
    "deep": {"keyword_depth": "deep", "competitor_depth": "deep"},
}

# How much an idea's entry barrier (from its Competitor Analyzer result) nudges its
# Success Score once the raw weighted average is computed.
ENTRY_BARRIER_BONUS = {"low": 5.0, "medium": 0.0, "high": -10.0}

Progress = Callable[[int, str], None]


def estimate_minutes(depth: str, n_niches: int) -> int:
    cfg = DEPTHS[depth]
    per_idea = keyword_pipeline.estimate_minutes(cfg["keyword_depth"]) + \
        competitor_pipeline.estimate_minutes(cfg["competitor_depth"])
    return max(1, per_idea * max(1, n_niches))


def success_score(top_keywords: list[dict], competitor_summary: dict, entry_barrier: str | None) -> float:
    """Combine keyword opportunity, competitor-level competition and real sales signal.

    - 45% the average KOS of the idea's top 5 keywords (demand x relevance x sales, already
      discounted by competition at the keyword level).
    - 35% the inverse of the competitor-level competition score (how hard the current top
      books for this idea's own topic are to outrank).
    - 20% the competitor-level sales score (how much real daily-sales signal the top
      competing books actually show).
    Then nudged by the idea's entry barrier (low/medium/high), and clamped to [0, 100].
    """
    if top_keywords:
        top5 = top_keywords[:5]
        avg_kos = sum(k.get("kos", 0.0) for k in top5) / len(top5)
    else:
        avg_kos = 0.0
    competition = competitor_summary.get("competition")
    competition = 0.5 if competition is None else competition  # unknown -> assume middling
    sales = competitor_summary.get("sales_score") or 0.0
    base = 0.45 * avg_kos + 0.35 * (100 * (1 - competition)) + 0.20 * (100 * sales)
    base += ENTRY_BARRIER_BONUS.get(entry_barrier or "", 0.0)
    return round(max(0.0, min(100.0, base)), 1)


def _run_one(session: Session, idea: dict, marketplace: str, cfg: dict, progress: Progress,
            pct_start: int, pct_end: int) -> dict:
    title = " ".join((idea.get("title") or "").split())
    subtitle = " ".join((idea.get("subtitle") or "").split())
    span = max(1, pct_end - pct_start)

    def sub_progress(frac: float, msg: str) -> None:
        progress(pct_start + int(span * frac), f"'{title}': {msg}")

    out: dict = {"title": title, "subtitle": subtitle or None}
    try:
        kw_result = keyword_pipeline.run(
            session, title, subtitle, marketplace, cfg["keyword_depth"],
            progress=lambda pct, msg: sub_progress(0.6 * pct / 100, msg),
        )
    except (BlockedError, ValueError) as exc:
        out["error"] = str(exc) or "Amazon blocked the keyword search for this idea. Try again shortly."
        return out

    seeds = kw_result.get("seeds") or []
    seed = seeds[0] if seeds else title
    try:
        comp_result = competitor_pipeline.run(
            session, seed, marketplace, cfg["competitor_depth"],
            progress=lambda pct, msg: sub_progress(0.6 + 0.4 * pct / 100, msg),
        )
    except (BlockedError, ValueError) as exc:
        out["error"] = str(exc) or "Amazon blocked the competitor search for this idea. Try again shortly."
        out["keyword_stats"] = kw_result["stats"]
        out["top_keywords"] = kw_result["keywords"][:5]
        return out

    top_keywords = kw_result["keywords"][:5]
    entry_barrier = comp_result["entry_barrier"]
    out.update(
        {
            "seed_used": seed,
            "success_score": success_score(top_keywords, comp_result["summary"], entry_barrier),
            "entry_barrier": entry_barrier,
            "top_keywords": top_keywords,
            "keyword_stats": kw_result["stats"],
            "competitor_summary": comp_result["summary"],
            "warnings": kw_result.get("warnings", []) + comp_result.get("warnings", []),
        }
    )
    return out


def run(session: Session, niches: list[dict], marketplace: str, depth: str = "quick",
        progress: Progress | None = None) -> dict:
    if depth not in DEPTHS:
        raise ValueError("depth must be 'quick' or 'deep'")
    if not niches:
        raise ValueError("Please add at least one book idea to compare.")
    if len(niches) > MAX_NICHES:
        raise ValueError(f"Please compare at most {MAX_NICHES} ideas at a time.")
    for idea in niches:
        if len(" ".join((idea.get("title") or "").split())) < 3:
            raise ValueError("Every idea needs at least a title.")

    cfg = DEPTHS[depth]
    progress = progress or (lambda pct, msg: None)

    results = []
    n = len(niches)
    for i, idea in enumerate(niches):
        pct_start = int(100 * i / n)
        pct_end = int(100 * (i + 1) / n)
        results.append(_run_one(session, idea, marketplace, cfg, progress, pct_start, pct_end))

    ranked = sorted(results, key=lambda r: r.get("success_score", -1), reverse=True)
    progress(100, "Done")
    return {
        "input": {"niches": niches, "marketplace": marketplace.upper(), "depth": depth},
        "niches": ranked,
        "notes": [
            "Success Score blends each idea's own Keyword Research (demand, relevance, sales) with its "
            "Competitor Analyzer result (how hard the current top books are to outrank, and their real "
            "sales signal) into one 0-100 number, then nudges it by the idea's entry barrier.",
            "Category Finder is not run here (it takes ~10-12 minutes per idea on its own) -- run it "
            "separately on the Category Finder tab for whichever idea you shortlist.",
            "Sales estimates use a provisional BSR curve until Stage 2 calibrates it with real sales data.",
        ],
    }
