"""Create and execute keyword/competitor/category reports, updating progress as they run."""
import uuid
from datetime import date

from app.ads import pipeline as ads_pipeline
from app.ai import settings_store as ai_settings_store
from app.categories import pipeline as category_pipeline
from app.compliance import audit as compliance_audit
from app.competitors import pipeline as competitor_pipeline
from app.db import SessionLocal, session_scope
from app.keywords import pipeline
from app.launch import pipeline as launch_pipeline
from app.listings import pipeline as listings_pipeline
from app.marketplaces import get_marketplace
from app.models import (
    AdsExport, CategoryReport, ComplianceCheck, CompetitorReport, KeywordReport, LaunchPlan,
    ListingBuild, NicheReport, PlanReport, PricingCalculation, TitleBuild, utcnow,
)
from app.pricing import pipeline as pricing_pipeline
from app.niches import pipeline as niche_pipeline
from app.plans import pipeline as plan_pipeline
from app.titles import pipeline as titles_pipeline


def create_report(title: str, subtitle: str, marketplace: str, depth: str,
                   user_id: int | None = None) -> KeywordReport:
    title = " ".join(title.split())
    subtitle = " ".join((subtitle or "").split())
    if len(title) < 3:
        raise ValueError("Please enter the book title.")
    if depth not in pipeline.DEPTHS:
        raise ValueError("Depth must be 'quick' or 'deep'.")
    mp = get_marketplace(marketplace).code
    report = KeywordReport(id=str(uuid.uuid4()), user_id=user_id, title=title, subtitle=subtitle or None,
                           marketplace=mp, depth=depth, status="queued", progress=0, stage="Waiting to start")
    with session_scope() as s:
        s.add(report)
    return report


def _update(report_id: str, **fields) -> None:
    with session_scope() as s:
        r = s.get(KeywordReport, report_id)
        for k, v in fields.items():
            setattr(r, k, v)


def execute_report(report_id: str) -> None:
    with session_scope() as s:
        r = s.get(KeywordReport, report_id)
        title, subtitle, mp, depth = r.title, r.subtitle or "", r.marketplace, r.depth
    _update(report_id, status="running", stage="Starting", progress=1)
    session = SessionLocal()
    try:
        result = pipeline.run(session, title, subtitle, mp, depth,
                              progress=lambda pct, msg: _update(report_id, progress=pct, stage=msg))
        session.commit()
        _update(report_id, status="done", progress=100, stage="Done", result=result, finished_at=utcnow())
    except Exception as exc:
        session.rollback()
        _update(report_id, status="failed", stage="Failed", error=str(exc) or exc.__class__.__name__,
                finished_at=utcnow())
    finally:
        session.close()


def report_dict(r: KeywordReport) -> dict:
    return {
        "id": r.id, "title": r.title, "subtitle": r.subtitle, "marketplace": r.marketplace, "depth": r.depth,
        "status": r.status, "progress": r.progress, "stage": r.stage, "error": r.error, "result": r.result,
        "created_at": r.created_at.isoformat() if r.created_at else None,
        "estimated_minutes": pipeline.estimate_minutes(r.depth),
    }


# ---------- Competitor Analyzer ----------

def create_competitor_report(keyword: str, marketplace: str, depth: str,
                              user_id: int | None = None) -> CompetitorReport:
    keyword = " ".join((keyword or "").split())
    if len(keyword) < 2:
        raise ValueError("Please enter a keyword or niche to analyse.")
    if depth not in competitor_pipeline.DEPTHS:
        raise ValueError("Depth must be 'quick' or 'deep'.")
    mp = get_marketplace(marketplace).code
    report = CompetitorReport(id=str(uuid.uuid4()), user_id=user_id, keyword=keyword, marketplace=mp,
                              depth=depth, status="queued", progress=0, stage="Waiting to start")
    with session_scope() as s:
        s.add(report)
    return report


def _update_competitor(report_id: str, **fields) -> None:
    with session_scope() as s:
        r = s.get(CompetitorReport, report_id)
        for k, v in fields.items():
            setattr(r, k, v)


def execute_competitor_report(report_id: str) -> None:
    with session_scope() as s:
        r = s.get(CompetitorReport, report_id)
        keyword, mp, depth = r.keyword, r.marketplace, r.depth
    _update_competitor(report_id, status="running", stage="Starting", progress=1)
    session = SessionLocal()
    try:
        result = competitor_pipeline.run(
            session, keyword, mp, depth,
            progress=lambda pct, msg: _update_competitor(report_id, progress=pct, stage=msg),
        )
        session.commit()
        _update_competitor(report_id, status="done", progress=100, stage="Done", result=result,
                           finished_at=utcnow())
    except Exception as exc:
        session.rollback()
        _update_competitor(report_id, status="failed", stage="Failed", error=str(exc) or exc.__class__.__name__,
                           finished_at=utcnow())
    finally:
        session.close()


def competitor_report_dict(r: CompetitorReport) -> dict:
    return {
        "id": r.id, "keyword": r.keyword, "marketplace": r.marketplace, "depth": r.depth,
        "status": r.status, "progress": r.progress, "stage": r.stage, "error": r.error, "result": r.result,
        "created_at": r.created_at.isoformat() if r.created_at else None,
        "estimated_minutes": competitor_pipeline.estimate_minutes(r.depth),
    }


# ---------- Category Finder ----------

def create_category_report(title: str, subtitle: str, marketplace: str, depth: str,
                            user_id: int | None = None) -> CategoryReport:
    title = " ".join((title or "").split())
    subtitle = " ".join((subtitle or "").split())
    if len(title) < 3:
        raise ValueError("Please enter the book title.")
    if depth not in category_pipeline.DEPTHS:
        raise ValueError("Depth must be 'quick' or 'deep'.")
    mp = get_marketplace(marketplace).code
    report = CategoryReport(id=str(uuid.uuid4()), user_id=user_id, title=title, subtitle=subtitle or None,
                            marketplace=mp, depth=depth, status="queued", progress=0, stage="Waiting to start")
    with session_scope() as s:
        s.add(report)
    return report


def _update_category(report_id: str, **fields) -> None:
    with session_scope() as s:
        r = s.get(CategoryReport, report_id)
        for k, v in fields.items():
            setattr(r, k, v)


def execute_category_report(report_id: str) -> None:
    with session_scope() as s:
        r = s.get(CategoryReport, report_id)
        title, subtitle, mp, depth = r.title, r.subtitle or "", r.marketplace, r.depth
    _update_category(report_id, status="running", stage="Starting", progress=1)
    session = SessionLocal()
    try:
        result = category_pipeline.run(
            session, title, subtitle, mp, depth,
            progress=lambda pct, msg: _update_category(report_id, progress=pct, stage=msg),
        )
        session.commit()
        _update_category(report_id, status="done", progress=100, stage="Done", result=result,
                         finished_at=utcnow())
    except Exception as exc:
        session.rollback()
        _update_category(report_id, status="failed", stage="Failed", error=str(exc) or exc.__class__.__name__,
                         finished_at=utcnow())
    finally:
        session.close()


def category_report_dict(r: CategoryReport) -> dict:
    return {
        "id": r.id, "title": r.title, "subtitle": r.subtitle, "marketplace": r.marketplace, "depth": r.depth,
        "status": r.status, "progress": r.progress, "stage": r.stage, "error": r.error, "result": r.result,
        "created_at": r.created_at.isoformat() if r.created_at else None,
        "estimated_minutes": category_pipeline.estimate_minutes(r.depth),
    }



# ---------- Niche Finder ----------

def create_niche_report(niches: list[dict], marketplace: str, depth: str,
                         user_id: int | None = None) -> NicheReport:
    cleaned = []
    for idea in niches or []:
        title = " ".join((idea.get("title") or "").split())
        subtitle = " ".join((idea.get("subtitle") or "").split())
        cleaned.append({"title": title, "subtitle": subtitle})
    if not cleaned:
        raise ValueError("Please add at least one book idea to compare.")
    if len(cleaned) > niche_pipeline.MAX_NICHES:
        raise ValueError(f"Please compare at most {niche_pipeline.MAX_NICHES} ideas at a time.")
    for idea in cleaned:
        if len(idea["title"]) < 3:
            raise ValueError("Every idea needs at least a title.")
    if depth not in niche_pipeline.DEPTHS:
        raise ValueError("Depth must be 'quick' or 'deep'.")
    mp = get_marketplace(marketplace).code
    report = NicheReport(id=str(uuid.uuid4()), user_id=user_id, niches=cleaned, marketplace=mp, depth=depth,
                         status="queued", progress=0, stage="Waiting to start")
    with session_scope() as s:
        s.add(report)
    return report


def _update_niche(report_id: str, **fields) -> None:
    with session_scope() as s:
        r = s.get(NicheReport, report_id)
        for k, v in fields.items():
            setattr(r, k, v)


def execute_niche_report(report_id: str) -> None:
    with session_scope() as s:
        r = s.get(NicheReport, report_id)
        niches, mp, depth = r.niches, r.marketplace, r.depth
    _update_niche(report_id, status="running", stage="Starting", progress=1)
    session = SessionLocal()
    try:
        result = niche_pipeline.run(
            session, niches, mp, depth,
            progress=lambda pct, msg: _update_niche(report_id, progress=pct, stage=msg),
        )
        session.commit()
        _update_niche(report_id, status="done", progress=100, stage="Done", result=result,
                      finished_at=utcnow())
    except Exception as exc:
        session.rollback()
        _update_niche(report_id, status="failed", stage="Failed", error=str(exc) or exc.__class__.__name__,
                      finished_at=utcnow())
    finally:
        session.close()


def niche_report_dict(r: NicheReport) -> dict:
    return {
        "id": r.id, "niches": r.niches, "marketplace": r.marketplace, "depth": r.depth,
        "status": r.status, "progress": r.progress, "stage": r.stage, "error": r.error, "result": r.result,
        "created_at": r.created_at.isoformat() if r.created_at else None,
        "estimated_minutes": niche_pipeline.estimate_minutes(r.depth, len(r.niches or [])),
    }


# ---------- Book Planner ----------

def create_plan_report(niche_report_id: str, idea_index: int, depth: str,
                        user_id: int | None = None) -> PlanReport:
    niche_report_id = (niche_report_id or "").strip()
    if not niche_report_id:
        raise ValueError("Please choose a Niche Finder report to plan from.")
    with session_scope() as s:
        nr = s.get(NicheReport, niche_report_id)
        if nr is None or (user_id is not None and nr.user_id != user_id):
            raise ValueError("That niche report was not found.")
        if nr.status != "done":
            raise ValueError("That niche report hasn't finished yet.")
        niches = (nr.result or {}).get("niches") or []
        if idea_index < 0 or idea_index >= len(niches):
            raise ValueError("That idea was not found in this niche report.")
        idea = niches[idea_index]
        if idea.get("error"):
            raise ValueError(
                f"This idea's Niche Finder data failed earlier ({idea['error']}). "
                "Re-run Niche Finder for it before planning it."
            )
        title = " ".join((idea.get("title") or "").split())
        subtitle = " ".join((idea.get("subtitle") or "").split())
        marketplace = nr.marketplace
    from app.categories import pipeline as category_pipeline

    if depth not in category_pipeline.DEPTHS:
        raise ValueError("Depth must be 'quick' or 'deep'.")
    report = PlanReport(id=str(uuid.uuid4()), user_id=user_id, niche_report_id=niche_report_id,
                       idea_index=idea_index, title=title, subtitle=subtitle or None, marketplace=marketplace,
                       depth=depth, status="queued", progress=0, stage="Waiting to start")
    with session_scope() as s:
        s.add(report)
    return report


def _update_plan(report_id: str, **fields) -> None:
    with session_scope() as s:
        r = s.get(PlanReport, report_id)
        for k, v in fields.items():
            setattr(r, k, v)


def execute_plan_report(report_id: str) -> None:
    with session_scope() as s:
        r = s.get(PlanReport, report_id)
        niche_report_id, idea_index, mp, depth = r.niche_report_id, r.idea_index, r.marketplace, r.depth
        nr = s.get(NicheReport, niche_report_id)
        idea = ((nr.result or {}).get("niches") or [])[idea_index] if nr else None
    _update_plan(report_id, status="running", stage="Starting", progress=1)
    if idea is None:
        _update_plan(report_id, status="failed", stage="Failed",
                    error="The underlying niche report or idea is no longer available.", finished_at=utcnow())
        return
    session = SessionLocal()
    try:
        result = plan_pipeline.run(
            session, idea, mp, depth,
            progress=lambda pct, msg: _update_plan(report_id, progress=pct, stage=msg),
        )
        session.commit()
        _update_plan(report_id, status="done", progress=100, stage="Done", result=result, finished_at=utcnow())
    except Exception as exc:
        session.rollback()
        _update_plan(report_id, status="failed", stage="Failed", error=str(exc) or exc.__class__.__name__,
                     finished_at=utcnow())
    finally:
        session.close()


def plan_report_dict(r: PlanReport) -> dict:
    from app.categories import pipeline as category_pipeline

    return {
        "id": r.id, "niche_report_id": r.niche_report_id, "idea_index": r.idea_index,
        "title": r.title, "subtitle": r.subtitle, "marketplace": r.marketplace, "depth": r.depth,
        "status": r.status, "progress": r.progress, "stage": r.stage, "error": r.error, "result": r.result,
        "created_at": r.created_at.isoformat() if r.created_at else None,
        "estimated_minutes": category_pipeline.estimate_minutes(r.depth),
    }

# ---------- Stage 4: Pricing Calculator ----------

def _median_price_from_niche(session_scope_obj, niche_report_id: str, idea_index: int,
                              user_id: int | None = None) -> float | None:
    nr = session_scope_obj.get(NicheReport, niche_report_id)
    if nr is None or nr.status != "done":
        return None
    if user_id is not None and nr.user_id != user_id:
        return None
    niches = (nr.result or {}).get("niches") or []
    if idea_index < 0 or idea_index >= len(niches):
        return None
    summary = niches[idea_index].get("competitor_summary") or {}
    return summary.get("median_price")


def _median_price_from_competitor_report(session_scope_obj, competitor_report_id: str,
                                           user_id: int | None = None) -> float | None:
    cr = session_scope_obj.get(CompetitorReport, competitor_report_id)
    if cr is None or cr.status != "done":
        return None
    if user_id is not None and cr.user_id != user_id:
        return None
    return ((cr.result or {}).get("summary") or {}).get("median_price")


def create_pricing_calculation(
    format: str, marketplace: str, list_price: float, *, royalty_option: str = "70",
    file_size_mb: float = 1.0, page_count: int | None = None, ink_type: str = "black",
    color_tier: str | None = None, trim_size: str = "regular", expanded_distribution: bool = False,
    niche_report_id: str | None = None, idea_index: int | None = None, competitor_report_id: str | None = None,
    user_id: int | None = None,
) -> PricingCalculation:
    market_median_price = None
    with session_scope() as s:
        if niche_report_id and idea_index is not None:
            market_median_price = _median_price_from_niche(s, niche_report_id, idea_index, user_id)
        elif competitor_report_id:
            market_median_price = _median_price_from_competitor_report(s, competitor_report_id, user_id)

    inputs = {
        "format": format, "marketplace": marketplace, "list_price": list_price, "royalty_option": royalty_option,
        "file_size_mb": file_size_mb, "page_count": page_count, "ink_type": ink_type, "color_tier": color_tier,
        "trim_size": trim_size, "expanded_distribution": expanded_distribution,
        "niche_report_id": niche_report_id, "idea_index": idea_index, "competitor_report_id": competitor_report_id,
    }
    # Input/eligibility problems (bad format, unsupported marketplace for this format, price out of
    # range, etc.) raise here -- same as the other create_* functions' upfront validation -- rather than
    # being stored as a "failed" row, since nothing was actually computed.
    result = pricing_pipeline.calculate(
        format, marketplace, list_price, royalty_option=royalty_option, file_size_mb=file_size_mb,
        page_count=page_count, ink_type=ink_type, color_tier=color_tier, trim_size=trim_size,
        expanded_distribution=expanded_distribution, market_median_price=market_median_price,
    )
    row = PricingCalculation(id=str(uuid.uuid4()), user_id=user_id, format=format,
                             marketplace=marketplace.upper(), inputs=inputs, result=result)
    with session_scope() as s:
        s.add(row)
    return row


def pricing_calculation_dict(r: PricingCalculation) -> dict:
    return {
        "id": r.id, "format": r.format, "marketplace": r.marketplace, "inputs": r.inputs,
        "result": r.result, "status": "done",
        "created_at": r.created_at.isoformat() if r.created_at else None,
    }


# ---------- Title Builder ----------

def _ai_config_for_generation(user_id: int | None) -> dict | None:
    """This user's saved AI provider config (including the raw API key), for passing into
    titles_pipeline.generate()/listings_pipeline.generate()'s ai_assisted mode. Returns None if
    no user_id is given, or that user hasn't configured a provider yet -- the pipelines treat
    either case as "not configured"."""
    if user_id is None:
        return None
    secret = ai_settings_store.get_secret(user_id)
    if not secret.get("provider"):
        return None
    return secret


def create_title_build(keyword_report_id: str, max_candidates: int = 10,
                        copy_mode: str = "rule_based", user_id: int | None = None) -> TitleBuild:
    with session_scope() as s:
        kr = s.get(KeywordReport, keyword_report_id)
        if kr is None or (user_id is not None and kr.user_id != user_id):
            raise ValueError("Keyword Research report not found.")
        if kr.status != "done":
            raise ValueError("Pick a Keyword Research report that has finished running.")
        report_result = kr.result or {}
        book_title, book_subtitle = kr.title, kr.subtitle

    # Input problems (no scored keywords on the report, bad max_candidates, AI not configured)
    # raise here -- same upfront-validation pattern as the other create_* functions -- rather
    # than being stored as a "failed" row, since nothing was actually generated. AIError (a
    # configured provider failing at request time) also propagates up to the API layer, which
    # maps it to a distinct status code from a plain input-validation ValueError.
    result = titles_pipeline.generate(
        report_result, max_candidates=max_candidates, copy_mode=copy_mode,
        ai_config=_ai_config_for_generation(user_id) if copy_mode == "ai_assisted" else None,
        book_title=book_title, book_subtitle=book_subtitle,
    )
    result["source"] = {
        "keyword_report_id": keyword_report_id, "book_title": book_title, "book_subtitle": book_subtitle,
    }
    row = TitleBuild(id=str(uuid.uuid4()), user_id=user_id, keyword_report_id=keyword_report_id, result=result)
    with session_scope() as s:
        s.add(row)
    return row


def title_build_dict(r: TitleBuild) -> dict:
    return {
        "id": r.id, "keyword_report_id": r.keyword_report_id, "result": r.result, "status": "done",
        "created_at": r.created_at.isoformat() if r.created_at else None,
    }


def create_listing_build(keyword_report_id: str, title_build_id: str | None = None,
                          category_report_id: str | None = None, copy_mode: str = "rule_based",
                          max_bullets: int = 5, user_id: int | None = None) -> ListingBuild:
    with session_scope() as s:
        kr = s.get(KeywordReport, keyword_report_id)
        if kr is None or (user_id is not None and kr.user_id != user_id):
            raise ValueError("Keyword Research report not found.")
        if kr.status != "done":
            raise ValueError("Pick a Keyword Research report that has finished running.")
        report_result = kr.result or {}
        book_title, book_subtitle = kr.title, kr.subtitle

        title, subtitle = book_title, book_subtitle or ""
        if title_build_id:
            tb = s.get(TitleBuild, title_build_id)
            if tb is None or (user_id is not None and tb.user_id != user_id):
                raise ValueError("Title Builder result not found.")
            candidates = (tb.result or {}).get("candidates") or []
            if not candidates:
                raise ValueError("That Title Builder result has no candidates to use.")
            best = candidates[0]
            title, subtitle = best["title"], best.get("subtitle", "")

        category_result = None
        if category_report_id:
            cr = s.get(CategoryReport, category_report_id)
            if cr is None or (user_id is not None and cr.user_id != user_id):
                raise ValueError("Category Finder report not found.")
            if cr.status != "done":
                raise ValueError("Pick a Category Finder report that has finished running.")
            category_result = cr.result or {}

    # Input problems (no scored keywords, empty title, bad copy_mode/max_bullets, AI not
    # configured) raise here -- same upfront-validation pattern as the other create_* functions --
    # rather than being stored as a "failed" row, since nothing was actually generated. AIError
    # (a configured provider failing at request time) also propagates up to the API layer.
    result = listings_pipeline.generate(
        report_result, title, subtitle, category_result=category_result,
        copy_mode=copy_mode, max_bullets=max_bullets,
        ai_config=_ai_config_for_generation(user_id) if copy_mode == "ai_assisted" else None,
    )
    result["source"] = {
        "keyword_report_id": keyword_report_id, "title_build_id": title_build_id,
        "category_report_id": category_report_id, "book_title": book_title, "book_subtitle": book_subtitle,
    }
    row = ListingBuild(
        id=str(uuid.uuid4()), user_id=user_id, keyword_report_id=keyword_report_id,
        title_build_id=title_build_id, category_report_id=category_report_id, copy_mode=copy_mode,
        result=result,
    )
    with session_scope() as s:
        s.add(row)
    return row


def listing_build_dict(r: ListingBuild) -> dict:
    return {
        "id": r.id, "keyword_report_id": r.keyword_report_id, "title_build_id": r.title_build_id,
        "category_report_id": r.category_report_id, "copy_mode": r.copy_mode, "result": r.result,
        "status": "done", "created_at": r.created_at.isoformat() if r.created_at else None,
    }


def create_compliance_check(listing_build_id: str | None = None, raw_text: str | None = None,
                             user_id: int | None = None) -> ComplianceCheck:
    listing_result = None
    if listing_build_id:
        with session_scope() as s:
            lb = s.get(ListingBuild, listing_build_id)
            if lb is None or (user_id is not None and lb.user_id != user_id):
                raise ValueError("Listing Builder result not found.")
            listing_result = lb.result or {}

    # Input problems (neither source given, empty pasted text) raise here -- same upfront-
    # validation pattern as the other create_* functions -- rather than being stored as a
    # "failed" row, since nothing was actually generated.
    result = compliance_audit.generate(listing_result=listing_result, raw_text=raw_text)
    row = ComplianceCheck(
        id=str(uuid.uuid4()), user_id=user_id, listing_build_id=listing_build_id,
        raw_text=raw_text if listing_build_id is None else None, result=result,
    )
    with session_scope() as s:
        s.add(row)
    return row


def compliance_check_dict(r: ComplianceCheck) -> dict:
    return {
        "id": r.id, "listing_build_id": r.listing_build_id, "raw_text": r.raw_text, "result": r.result,
        "status": "done", "created_at": r.created_at.isoformat() if r.created_at else None,
    }


def create_launch_plan(
    title: str,
    subtitle: str | None = None,
    category: str | None = None,
    marketplace: str = "US",
    format: str = "ebook",
    list_price: float = 0.0,
    launch_date: str | None = None,
    royalty_option: str = "70",
    file_size_mb: float = 1.0,
    page_count: int | None = None,
    ink_type: str = "black",
    color_tier: str | None = None,
    trim_size: str = "regular",
    expanded_distribution: bool = False,
    user_id: int | None = None,
) -> LaunchPlan:
    parsed_launch_date = None
    if launch_date:
        try:
            parsed_launch_date = date.fromisoformat(launch_date)
        except ValueError:
            raise ValueError("launch_date must be in YYYY-MM-DD format.")

    # Input problems (no title, bad price/format combo) raise here -- same upfront-validation
    # pattern as the other create_* functions -- rather than being stored as a "failed" row,
    # since nothing was actually generated. No confirmed niche or Keyword Research report is
    # required here, by design -- a title/subtitle/category/format/price is enough.
    result = launch_pipeline.generate(
        title, subtitle or "", category, marketplace, format, list_price,
        launch_date=parsed_launch_date, royalty_option=royalty_option, file_size_mb=file_size_mb,
        page_count=page_count, ink_type=ink_type, color_tier=color_tier, trim_size=trim_size,
        expanded_distribution=expanded_distribution,
    )
    row = LaunchPlan(
        id=str(uuid.uuid4()), user_id=user_id, title=title, subtitle=subtitle, category=category,
        marketplace=(marketplace or "US").upper(), result=result,
    )
    with session_scope() as s:
        s.add(row)
    return row


def launch_plan_dict(r: LaunchPlan) -> dict:
    return {
        "id": r.id, "title": r.title, "subtitle": r.subtitle, "category": r.category,
        "marketplace": r.marketplace, "result": r.result,
        "status": "done", "created_at": r.created_at.isoformat() if r.created_at else None,
    }


def create_ads_export(
    keyword_report_id: str,
    campaign_name: str | None = None,
    daily_budget: float = 10.0,
    sku_or_asin: str | None = None,
    max_keywords: int = 25,
    user_id: int | None = None,
) -> AdsExport:
    with session_scope() as s:
        kr = s.get(KeywordReport, keyword_report_id)
        if kr is None or (user_id is not None and kr.user_id != user_id):
            raise ValueError("Keyword Research report not found.")
        if kr.status != "done":
            raise ValueError("Pick a Keyword Research report that has finished running.")
        report_result = kr.result or {}
        marketplace = kr.marketplace
        book_title = kr.title

    campaign_name = campaign_name or f"{book_title} - Launch"

    # Input problems (no scored keywords, bad budget) raise here -- same upfront-validation
    # pattern as the other create_* functions -- rather than being stored as a "failed" row,
    # since nothing was actually generated.
    result = ads_pipeline.generate(
        report_result, campaign_name, marketplace, daily_budget,
        sku_or_asin=sku_or_asin, max_keywords=max_keywords,
    )
    row = AdsExport(
        id=str(uuid.uuid4()), user_id=user_id, keyword_report_id=keyword_report_id,
        campaign_name=campaign_name, result=result,
    )
    with session_scope() as s:
        s.add(row)
    return row


def ads_export_dict(r: AdsExport) -> dict:
    return {
        "id": r.id, "keyword_report_id": r.keyword_report_id, "campaign_name": r.campaign_name,
        "result": r.result,
        "status": "done", "created_at": r.created_at.isoformat() if r.created_at else None,
    }

