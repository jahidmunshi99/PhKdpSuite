"""Book Planner: turn one already-ranked Niche Finder idea into a full book plan.

Reuses the Keyword Research and Competitor Analyzer numbers Niche Finder already computed for
the idea (so this doesn't re-hit Amazon for those), runs a fresh Category Finder pass for it
(Niche Finder deliberately skips that step for speed), and combines everything -- keywords,
competitive landscape, categories, Success Score -- into one plan with a plain-language
recommendation.
"""
from typing import Callable

from sqlalchemy.orm import Session

from app.categories import pipeline as category_pipeline

Progress = Callable[[int, str], None]


def estimate_minutes(depth: str) -> int:
    # Keyword Research + Competitor Analyzer are already done (reused from the niche report);
    # only Category Finder actually runs here.
    return category_pipeline.estimate_minutes(depth)


def recommendation(success_score: float | None, entry_barrier: str | None) -> str:
    """A short, plain-language verdict to put at the top of the plan."""
    score = success_score if success_score is not None else 0.0
    if score >= 60:
        verdict = "Strong opportunity -- the numbers support moving forward with this book."
    elif score >= 40:
        verdict = "Moderate opportunity -- workable, but consider sharpening the title, subtitle, or angle first."
    else:
        verdict = "Weak opportunity as framed -- demand looks thin or competition looks steep for this exact idea."
    if entry_barrier == "high":
        verdict += " Entry barrier is high, so expect to need real quality and patience to break in."
    elif entry_barrier == "low":
        verdict += " Entry barrier is low, which works in a new book's favour here."
    return verdict


def build_plan(idea: dict, category_result: dict, marketplace: str) -> dict:
    return {
        "title": idea.get("title"),
        "subtitle": idea.get("subtitle"),
        "marketplace": marketplace.upper(),
        "success_score": idea.get("success_score"),
        "entry_barrier": idea.get("entry_barrier"),
        "recommendation": recommendation(idea.get("success_score"), idea.get("entry_barrier")),
        "seed_keyword": idea.get("seed_used"),
        "top_keywords": idea.get("top_keywords", []),
        "keyword_stats": idea.get("keyword_stats"),
        "competitor_summary": idea.get("competitor_summary"),
        "categories": category_result.get("categories", []),
        "competing_books_checked": category_result.get("competing_books_checked"),
        "warnings": (idea.get("warnings") or []) + (category_result.get("warnings") or []),
        "notes": [
            "This plan reuses the Keyword Research and Competitor Analyzer numbers Niche Finder already "
            "computed for this idea, and runs a fresh Category Finder pass for it.",
        ] + (category_result.get("notes") or []),
    }


def run(session: Session, idea: dict, marketplace: str, depth: str = "quick",
        progress: Progress | None = None) -> dict:
    if depth not in category_pipeline.DEPTHS:
        raise ValueError("depth must be 'quick' or 'deep'")
    if idea.get("error"):
        raise ValueError(
            f"This idea's Niche Finder data failed earlier ({idea['error']}). "
            "Re-run Niche Finder for it before planning it."
        )
    title = " ".join((idea.get("title") or "").split())
    subtitle = " ".join((idea.get("subtitle") or "").split())
    if len(title) < 3:
        raise ValueError("This idea has no usable title to plan with.")

    progress = progress or (lambda pct, msg: None)
    progress(2, "Starting")
    category_result = category_pipeline.run(
        session, title, subtitle, marketplace, depth,
        progress=lambda pct, msg: progress(2 + int(0.95 * pct), msg),
    )
    plan = build_plan(idea, category_result, marketplace)
    progress(100, "Done")
    return plan
