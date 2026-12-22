from celery import Celery
from celery.schedules import crontab

from app import services
from app.config import get_settings
from app.db import session_scope
from app.rank_tracker import pipeline as rank_tracker_pipeline

settings = get_settings()
celery_app = Celery("kdptools", broker=settings.redis_url, backend=settings.redis_url)
celery_app.conf.update(
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    timezone="UTC",
    beat_schedule={
        "daily-bsr-snapshot": {"task": "app.tasks.daily_snapshot", "schedule": crontab(hour=20, minute=17)},
        "daily-rank-tracking": {"task": "app.tasks.daily_rank_tracking", "schedule": crontab(hour=21, minute=0)},
    },
)
app = celery_app


@celery_app.task(name="app.tasks.fetch_autocomplete")
def fetch_autocomplete(prefix: str, marketplace: str) -> dict:
    with session_scope() as s:
        return services.autocomplete(s, prefix, marketplace)


@celery_app.task(name="app.tasks.fetch_search")
def fetch_search(term: str, marketplace: str) -> dict:
    with session_scope() as s:
        return services.search(s, term, marketplace)


@celery_app.task(name="app.tasks.fetch_product", autoretry_for=(Exception,), retry_backoff=60, max_retries=2)
def fetch_product(asin: str, marketplace: str, force: bool = False) -> dict:
    with session_scope() as s:
        return services.product(s, asin, marketplace, force=force)


@celery_app.task(name="app.tasks.daily_snapshot")
def daily_snapshot() -> dict:
    with session_scope() as s:
        due = services.books_due_for_snapshot(s, settings.snapshot_daily_limit)
    for asin, mp in due:
        fetch_product.delay(asin, mp, True)
    return {"queued": len(due)}


@celery_app.task(name="app.tasks.run_keyword_report")
def run_keyword_report(report_id: str) -> str:
    from app.reports import execute_report

    execute_report(report_id)
    return report_id


@celery_app.task(name="app.tasks.run_competitor_report")
def run_competitor_report(report_id: str) -> str:
    from app.reports import execute_competitor_report

    execute_competitor_report(report_id)
    return report_id


@celery_app.task(name="app.tasks.run_category_report")
def run_category_report(report_id: str) -> str:
    from app.reports import execute_category_report

    execute_category_report(report_id)
    return report_id


@celery_app.task(name="app.tasks.run_niche_report")
def run_niche_report(report_id: str) -> str:
    from app.reports import execute_niche_report

    execute_niche_report(report_id)
    return report_id


@celery_app.task(name="app.tasks.run_plan_report")
def run_plan_report(report_id: str) -> str:
    from app.reports import execute_plan_report

    execute_plan_report(report_id)
    return report_id


@celery_app.task(name="app.tasks.daily_rank_tracking")
def daily_rank_tracking() -> dict:
    """Runs daily (just after the regular BSR snapshot job): refreshes BSR/price/reviews and
    every tracked keyword's search-results position for each book on the Rank Tracker
    watchlist, bounded by rank_tracker_keyword_daily_limit total keyword checks."""
    with session_scope() as s:
        return rank_tracker_pipeline.run_daily_tracking(s)
