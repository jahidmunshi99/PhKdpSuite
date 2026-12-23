from pathlib import Path

from fastapi import Cookie, Depends, FastAPI, Header, HTTPException, Query, Response
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel, Field
from typing import List
from sqlalchemy import select, text

from app import services
from app.ai.client import AIError
from app.auth.dependencies import require_admin, require_user
from app.config import get_settings
from app.db import SessionLocal
from app.marketplaces import MARKETPLACES
from app.models import User
from app.rank_tracker import pipeline as rank_tracker_pipeline
from app.scraper.http import BlockedError

app = FastAPI(title="Proghive KDP Tools — Data Engine", version="0.1.0")


def get_session():
    session = SessionLocal()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def require_key(x_api_key: str = Header(default="")):
    if x_api_key != get_settings().admin_api_key:
        raise HTTPException(status_code=401, detail="Invalid or missing X-API-Key header")


def _run(fn, *args, **kwargs):
    try:
        return fn(*args, **kwargs)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except BlockedError as exc:
        raise HTTPException(status_code=429, detail="Amazon is rate-limiting this connection. Try again later.") from exc
    except AIError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


# ---------- Stage 6: accounts / auth ----------

_SESSION_COOKIE = "kdp_session"


def _set_session_cookie(response: Response, access_token: str) -> None:
    settings = get_settings()
    response.set_cookie(
        key=_SESSION_COOKIE, value=access_token, httponly=True, samesite="lax",
        secure=settings.cookie_secure, max_age=settings.jwt_expires_minutes * 60, path="/",
    )


class RegisterRequest(BaseModel):
    email: str
    password: str = Field(min_length=8, max_length=72)


class LoginRequest(BaseModel):
    email: str
    password: str


class GoogleLoginRequest(BaseModel):
    id_token: str = Field(min_length=1)


@app.post("/api/auth/register")
def register(body: RegisterRequest, response: Response):
    from app.auth import service

    result = _run(service.register, body.email, body.password)
    _set_session_cookie(response, result["access_token"])
    return result


@app.post("/api/auth/login")
def login(body: LoginRequest, response: Response):
    from app.auth import service

    result = _run(service.login, body.email, body.password)
    _set_session_cookie(response, result["access_token"])
    return result


@app.post("/api/auth/google")
def google_login(body: GoogleLoginRequest, response: Response):
    from app.auth import service
    from app.auth.google import GoogleAuthError

    try:
        result = service.login_with_google(body.id_token)
    except GoogleAuthError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    _set_session_cookie(response, result["access_token"])
    return result


@app.get("/api/auth/me")
def get_me(user: User = Depends(require_user)):
    from app.auth.service import public_user

    return public_user(user)


@app.post("/api/auth/logout")
def logout(response: Response):
    response.delete_cookie(_SESSION_COOKIE, path="/")
    return {"ok": True}


# ---------- Stage 6: minimal admin panel ----------

class AdminUpdateUserRequest(BaseModel):
    role: str | None = None
    plan: str | None = None
    is_active: bool | None = None


@app.get("/api/admin/users")
def admin_list_users(_admin: User = Depends(require_admin)):
    from app.auth import service

    return service.list_users()


@app.put("/api/admin/users/{user_id}")
def admin_update_user(user_id: int, body: AdminUpdateUserRequest, _admin: User = Depends(require_admin)):
    from app.auth import service

    return _run(service.update_user, user_id, role=body.role, plan=body.plan, is_active=body.is_active)


@app.get("/health")
def health(session=Depends(get_session)):
    session.execute(text("SELECT 1"))
    from app.cache import get_redis

    get_redis().ping()
    return {"status": "ok"}


@app.get("/api/marketplaces")
def marketplaces():
    return [{"code": m.code, "name": m.name, "domain": m.domain, "currency": m.currency} for m in MARKETPLACES.values()]


@app.get("/api/autocomplete", dependencies=[Depends(require_key)])
def autocomplete(q: str = Query(min_length=1, max_length=120), mp: str = "US", session=Depends(get_session)):
    return _run(services.autocomplete, session, q, mp)


@app.get("/api/search", dependencies=[Depends(require_key)])
def search(q: str = Query(min_length=1, max_length=120), mp: str = "US", session=Depends(get_session)):
    return _run(services.search, session, q, mp)


@app.get("/api/product/{asin}", dependencies=[Depends(require_key)])
def product(asin: str, mp: str = "US", refresh: bool = False, session=Depends(get_session)):
    return _run(services.product, session, asin, mp, force=refresh)


@app.get("/api/product/{asin}/history", dependencies=[Depends(require_key)])
def history(asin: str, mp: str = "US", days: int = Query(90, ge=1, le=730), session=Depends(get_session)):
    return _run(services.history, session, asin, mp, days)


@app.get("/api/monitor/block-rate", dependencies=[Depends(require_key)])
def block_rate(hours: int = Query(24, ge=1, le=168), session=Depends(get_session)):
    return services.block_rate(session, hours)


# ---------- Stage 1: Keyword Research ----------

class ReportRequest(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    subtitle: str = Field(default="", max_length=200)
    marketplace: str = "US"
    depth: str = "quick"


@app.post("/api/keyword-reports")
def create_keyword_report(body: ReportRequest, user: User = Depends(require_user)):
    from app import reports, tasks

    report = _run(reports.create_report, body.title, body.subtitle, body.marketplace, body.depth,
                   user_id=user.id)
    tasks.run_keyword_report.delay(report.id)
    return reports.report_dict(report)


@app.get("/api/keyword-reports")
def list_keyword_reports(session=Depends(get_session), user: User = Depends(require_user)):
    from app.models import KeywordReport

    rows = session.scalars(
        select(KeywordReport).where(KeywordReport.user_id == user.id)
        .order_by(KeywordReport.created_at.desc()).limit(20)
    ).all()
    return [{"id": r.id, "title": r.title, "marketplace": r.marketplace, "depth": r.depth, "status": r.status,
             "created_at": r.created_at.isoformat()} for r in rows]


@app.get("/api/keyword-reports/{report_id}")
def get_keyword_report(report_id: str, session=Depends(get_session), user: User = Depends(require_user)):
    from app import reports
    from app.models import KeywordReport

    r = session.get(KeywordReport, report_id)
    if r is None or r.user_id != user.id:
        raise HTTPException(status_code=404, detail="Report not found")
    return reports.report_dict(r)


# ---------- Stage 2: Competitor Analyzer ----------

class CompetitorReportRequest(BaseModel):
    keyword: str = Field(min_length=2, max_length=200)
    marketplace: str = "US"
    depth: str = "quick"


@app.post("/api/competitor-reports")
def create_competitor_report(body: CompetitorReportRequest, user: User = Depends(require_user)):
    from app import reports, tasks

    report = _run(reports.create_competitor_report, body.keyword, body.marketplace, body.depth,
                   user_id=user.id)
    tasks.run_competitor_report.delay(report.id)
    return reports.competitor_report_dict(report)


@app.get("/api/competitor-reports")
def list_competitor_reports(session=Depends(get_session), user: User = Depends(require_user)):
    from app.models import CompetitorReport

    rows = session.scalars(
        select(CompetitorReport).where(CompetitorReport.user_id == user.id)
        .order_by(CompetitorReport.created_at.desc()).limit(20)
    ).all()
    return [{"id": r.id, "keyword": r.keyword, "marketplace": r.marketplace, "depth": r.depth, "status": r.status,
             "created_at": r.created_at.isoformat()} for r in rows]


@app.get("/api/competitor-reports/{report_id}")
def get_competitor_report(report_id: str, session=Depends(get_session), user: User = Depends(require_user)):
    from app import reports
    from app.models import CompetitorReport

    r = session.get(CompetitorReport, report_id)
    if r is None or r.user_id != user.id:
        raise HTTPException(status_code=404, detail="Report not found")
    return reports.competitor_report_dict(r)


# ---------- Stage 2: Category Finder ----------

class CategoryReportRequest(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    subtitle: str = Field(default="", max_length=200)
    marketplace: str = "US"
    depth: str = "quick"


@app.post("/api/category-reports")
def create_category_report(body: CategoryReportRequest, user: User = Depends(require_user)):
    from app import reports, tasks

    report = _run(reports.create_category_report, body.title, body.subtitle, body.marketplace, body.depth,
                   user_id=user.id)
    tasks.run_category_report.delay(report.id)
    return reports.category_report_dict(report)


@app.get("/api/category-reports")
def list_category_reports(session=Depends(get_session), user: User = Depends(require_user)):
    from app.models import CategoryReport

    rows = session.scalars(
        select(CategoryReport).where(CategoryReport.user_id == user.id)
        .order_by(CategoryReport.created_at.desc()).limit(20)
    ).all()
    return [{"id": r.id, "title": r.title, "marketplace": r.marketplace, "status": r.status,
             "created_at": r.created_at.isoformat()} for r in rows]


@app.get("/api/category-reports/{report_id}")
def get_category_report(report_id: str, session=Depends(get_session), user: User = Depends(require_user)):
    from app import reports
    from app.models import CategoryReport

    r = session.get(CategoryReport, report_id)
    if r is None or r.user_id != user.id:
        raise HTTPException(status_code=404, detail="Report not found")
    return reports.category_report_dict(r)


# ---------- Stage 3: Niche Finder ----------

class NicheIdea(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    subtitle: str = Field(default="", max_length=200)


class NicheReportRequest(BaseModel):
    niches: List[NicheIdea] = Field(min_length=1, max_length=5)
    marketplace: str = "US"
    depth: str = "quick"


@app.post("/api/niche-reports")
def create_niche_report(body: NicheReportRequest, user: User = Depends(require_user)):
    from app import reports, tasks

    niches = [idea.model_dump() for idea in body.niches]
    report = _run(reports.create_niche_report, niches, body.marketplace, body.depth, user_id=user.id)
    tasks.run_niche_report.delay(report.id)
    return reports.niche_report_dict(report)


@app.get("/api/niche-reports")
def list_niche_reports(session=Depends(get_session), user: User = Depends(require_user)):
    from app.models import NicheReport

    rows = session.scalars(
        select(NicheReport).where(NicheReport.user_id == user.id)
        .order_by(NicheReport.created_at.desc()).limit(20)
    ).all()
    return [{"id": r.id, "niches": r.niches, "marketplace": r.marketplace, "depth": r.depth, "status": r.status,
             "created_at": r.created_at.isoformat()} for r in rows]


@app.get("/api/niche-reports/{report_id}")
def get_niche_report(report_id: str, session=Depends(get_session), user: User = Depends(require_user)):
    from app import reports
    from app.models import NicheReport

    r = session.get(NicheReport, report_id)
    if r is None or r.user_id != user.id:
        raise HTTPException(status_code=404, detail="Report not found")
    return reports.niche_report_dict(r)


# ---------- Stage 3: Book Planner ----------

class PlanReportRequest(BaseModel):
    niche_report_id: str = Field(min_length=1)
    idea_index: int = Field(ge=0)
    depth: str = "quick"


@app.post("/api/plan-reports")
def create_plan_report(body: PlanReportRequest, user: User = Depends(require_user)):
    from app import reports, tasks

    report = _run(reports.create_plan_report, body.niche_report_id, body.idea_index, body.depth,
                   user_id=user.id)
    tasks.run_plan_report.delay(report.id)
    return reports.plan_report_dict(report)


@app.get("/api/plan-reports")
def list_plan_reports(session=Depends(get_session), user: User = Depends(require_user)):
    from app.models import PlanReport

    rows = session.scalars(
        select(PlanReport).where(PlanReport.user_id == user.id)
        .order_by(PlanReport.created_at.desc()).limit(20)
    ).all()
    return [{"id": r.id, "title": r.title, "marketplace": r.marketplace, "depth": r.depth, "status": r.status,
             "created_at": r.created_at.isoformat()} for r in rows]


@app.get("/api/plan-reports/{report_id}")
def get_plan_report(report_id: str, session=Depends(get_session), user: User = Depends(require_user)):
    from app import reports
    from app.models import PlanReport

    r = session.get(PlanReport, report_id)
    if r is None or r.user_id != user.id:
        raise HTTPException(status_code=404, detail="Report not found")
    return reports.plan_report_dict(r)


# ---------- Stage 4: Pricing Calculator ----------

class PricingRequest(BaseModel):
    format: str = Field(pattern="^(ebook|paperback|hardcover)$")
    marketplace: str = "US"
    list_price: float = Field(gt=0, le=10000)
    royalty_option: str = Field(default="70", pattern="^(70|35)$")
    file_size_mb: float = Field(default=1.0, ge=0, le=650)
    page_count: int | None = Field(default=None, ge=1, le=828)
    ink_type: str = Field(default="black", pattern="^(black|color)$")
    color_tier: str | None = Field(default=None, pattern="^(premium|standard)$")
    trim_size: str = Field(default="regular", pattern="^(regular|large)$")
    expanded_distribution: bool = False
    niche_report_id: str | None = None
    idea_index: int | None = Field(default=None, ge=0)
    competitor_report_id: str | None = None


@app.post("/api/pricing")
def create_pricing_calculation(body: PricingRequest, user: User = Depends(require_user)):
    from app import reports

    row = _run(
        reports.create_pricing_calculation,
        body.format, body.marketplace, body.list_price, royalty_option=body.royalty_option,
        file_size_mb=body.file_size_mb, page_count=body.page_count, ink_type=body.ink_type,
        color_tier=body.color_tier, trim_size=body.trim_size, expanded_distribution=body.expanded_distribution,
        niche_report_id=body.niche_report_id, idea_index=body.idea_index,
        competitor_report_id=body.competitor_report_id, user_id=user.id,
    )
    return reports.pricing_calculation_dict(row)


@app.get("/api/pricing")
def list_pricing_calculations(session=Depends(get_session), user: User = Depends(require_user)):
    from app.models import PricingCalculation

    rows = session.scalars(
        select(PricingCalculation).where(PricingCalculation.user_id == user.id)
        .order_by(PricingCalculation.created_at.desc()).limit(20)
    ).all()
    return [{"id": r.id, "format": r.format, "marketplace": r.marketplace,
             "list_price": (r.inputs or {}).get("list_price"), "status": "failed" if r.error else "done",
             "created_at": r.created_at.isoformat()} for r in rows]


@app.get("/api/pricing/{calc_id}")
def get_pricing_calculation(calc_id: str, session=Depends(get_session), user: User = Depends(require_user)):
    from app import reports
    from app.models import PricingCalculation

    r = session.get(PricingCalculation, calc_id)
    if r is None or r.user_id != user.id:
        raise HTTPException(status_code=404, detail="Calculation not found")
    return reports.pricing_calculation_dict(r)


# ---------- Title Builder ----------

class TitleBuildRequest(BaseModel):
    keyword_report_id: str
    max_candidates: int = Field(default=10, ge=1, le=20)
    copy_mode: str = Field(default="rule_based")


@app.post("/api/titles")
def create_title_build(body: TitleBuildRequest, user: User = Depends(require_user)):
    from app import reports

    row = _run(
        reports.create_title_build, body.keyword_report_id,
        max_candidates=body.max_candidates, copy_mode=body.copy_mode, user_id=user.id,
    )
    return reports.title_build_dict(row)


@app.get("/api/titles")
def list_title_builds(session=Depends(get_session), user: User = Depends(require_user)):
    from app.models import TitleBuild

    rows = session.scalars(
        select(TitleBuild).where(TitleBuild.user_id == user.id)
        .order_by(TitleBuild.created_at.desc()).limit(20)
    ).all()
    return [{"id": r.id, "keyword_report_id": r.keyword_report_id,
             "candidates": len((r.result or {}).get("candidates") or []),
             "created_at": r.created_at.isoformat()} for r in rows]


@app.get("/api/titles/{build_id}")
def get_title_build(build_id: str, session=Depends(get_session), user: User = Depends(require_user)):
    from app import reports
    from app.models import TitleBuild

    r = session.get(TitleBuild, build_id)
    if r is None or r.user_id != user.id:
        raise HTTPException(status_code=404, detail="Title build not found")
    return reports.title_build_dict(r)


# ---------- Listing Builder ----------

class ListingBuildRequest(BaseModel):
    keyword_report_id: str
    title_build_id: str | None = None
    category_report_id: str | None = None
    copy_mode: str = Field(default="rule_based")
    max_bullets: int = Field(default=5, ge=3, le=8)


@app.post("/api/listings")
def create_listing_build(body: ListingBuildRequest, user: User = Depends(require_user)):
    from app import reports

    row = _run(
        reports.create_listing_build, body.keyword_report_id, title_build_id=body.title_build_id,
        category_report_id=body.category_report_id, copy_mode=body.copy_mode, max_bullets=body.max_bullets,
        user_id=user.id,
    )
    return reports.listing_build_dict(row)


@app.get("/api/listings")
def list_listing_builds(session=Depends(get_session), user: User = Depends(require_user)):
    from app.models import ListingBuild

    rows = session.scalars(
        select(ListingBuild).where(ListingBuild.user_id == user.id)
        .order_by(ListingBuild.created_at.desc()).limit(20)
    ).all()
    return [{"id": r.id, "keyword_report_id": r.keyword_report_id, "copy_mode": r.copy_mode,
             "backend_keywords": len((r.result or {}).get("backend_keywords") or []),
             "created_at": r.created_at.isoformat()} for r in rows]


@app.get("/api/listings/{build_id}")
def get_listing_build(build_id: str, session=Depends(get_session), user: User = Depends(require_user)):
    from app import reports
    from app.models import ListingBuild

    r = session.get(ListingBuild, build_id)
    if r is None or r.user_id != user.id:
        raise HTTPException(status_code=404, detail="Listing build not found")
    return reports.listing_build_dict(r)


# ---------- AI Settings ----------

class AISettingsRequest(BaseModel):
    provider: str
    api_key: str | None = Field(default=None, description="Leave unset to keep the currently saved key.")
    clear_api_key: bool = Field(default=False, description="Remove the saved key instead of keeping/updating it.")
    model: str | None = None
    ollama_base_url: str | None = None


class AITestRequest(BaseModel):
    provider: str
    api_key: str | None = Field(default=None, description="Leave unset to test with the currently saved key.")
    model: str | None = None
    ollama_base_url: str | None = None


@app.get("/api/ai-settings")
def get_ai_settings(user: User = Depends(require_user)):
    from app.ai import settings_store

    return settings_store.get_public(user.id)


@app.put("/api/ai-settings")
def save_ai_settings(body: AISettingsRequest, user: User = Depends(require_user)):
    from app.ai import settings_store

    return _run(
        settings_store.save, user.id, body.provider, api_key=body.api_key, model=body.model,
        ollama_base_url=body.ollama_base_url, clear_api_key=body.clear_api_key,
    )


@app.post("/api/ai-settings/test")
def test_ai_settings(body: AITestRequest, user: User = Depends(require_user)):
    from app.ai import client as ai_client
    from app.ai import settings_store

    api_key = body.api_key or settings_store.get_saved_api_key_for(user.id, body.provider)
    reply = _run(
        ai_client.test_connection, provider=body.provider, api_key=api_key,
        model=body.model, ollama_base_url=body.ollama_base_url,
    )
    return {"ok": True, "reply": reply}


# ---------- Compliance Checker ----------

class ComplianceCheckRequest(BaseModel):
    listing_build_id: str | None = None
    raw_text: str | None = None


@app.post("/api/compliance")
def create_compliance_check(body: ComplianceCheckRequest, user: User = Depends(require_user)):
    from app import reports

    row = _run(reports.create_compliance_check, listing_build_id=body.listing_build_id,
               raw_text=body.raw_text, user_id=user.id)
    return reports.compliance_check_dict(row)


@app.get("/api/compliance")
def list_compliance_checks(session=Depends(get_session), user: User = Depends(require_user)):
    from app.models import ComplianceCheck

    rows = session.scalars(
        select(ComplianceCheck).where(ComplianceCheck.user_id == user.id)
        .order_by(ComplianceCheck.created_at.desc()).limit(20)
    ).all()
    return [{"id": r.id, "listing_build_id": r.listing_build_id,
             "source": "listing" if r.listing_build_id else "pasted text",
             "passed": bool((r.result or {}).get("passed")),
             "created_at": r.created_at.isoformat()} for r in rows]


@app.get("/api/compliance/{check_id}")
def get_compliance_check(check_id: str, session=Depends(get_session), user: User = Depends(require_user)):
    from app import reports
    from app.models import ComplianceCheck

    r = session.get(ComplianceCheck, check_id)
    if r is None or r.user_id != user.id:
        raise HTTPException(status_code=404, detail="Compliance check not found")
    return reports.compliance_check_dict(r)


# ---------- Launch Planner ----------

class LaunchPlanRequest(BaseModel):
    title: str
    subtitle: str = ""
    category: str | None = None
    marketplace: str = "US"
    format: str = Field(pattern="^(ebook|paperback|hardcover)$")
    list_price: float = Field(gt=0)
    launch_date: str | None = None
    royalty_option: str = Field(default="70", pattern="^(70|35)$")
    file_size_mb: float = 1.0
    page_count: int | None = None
    ink_type: str = Field(default="black", pattern="^(black|color)$")
    color_tier: str | None = None
    trim_size: str = Field(default="regular", pattern="^(regular|large)$")
    expanded_distribution: bool = False


@app.post("/api/launch-plans")
def create_launch_plan(body: LaunchPlanRequest, user: User = Depends(require_user)):
    from app import reports

    row = _run(
        reports.create_launch_plan, body.title, subtitle=body.subtitle, category=body.category,
        marketplace=body.marketplace, format=body.format, list_price=body.list_price,
        launch_date=body.launch_date, royalty_option=body.royalty_option, file_size_mb=body.file_size_mb,
        page_count=body.page_count, ink_type=body.ink_type, color_tier=body.color_tier,
        trim_size=body.trim_size, expanded_distribution=body.expanded_distribution, user_id=user.id,
    )
    return reports.launch_plan_dict(row)


@app.get("/api/launch-plans")
def list_launch_plans(session=Depends(get_session), user: User = Depends(require_user)):
    from app.models import LaunchPlan

    rows = session.scalars(
        select(LaunchPlan).where(LaunchPlan.user_id == user.id)
        .order_by(LaunchPlan.created_at.desc()).limit(20)
    ).all()
    return [{"id": r.id, "title": r.title, "marketplace": r.marketplace,
             "launch_date": (r.result or {}).get("launch_date"),
             "created_at": r.created_at.isoformat()} for r in rows]


@app.get("/api/launch-plans/{plan_id}")
def get_launch_plan(plan_id: str, session=Depends(get_session), user: User = Depends(require_user)):
    from app import reports
    from app.models import LaunchPlan

    r = session.get(LaunchPlan, plan_id)
    if r is None or r.user_id != user.id:
        raise HTTPException(status_code=404, detail="Launch plan not found")
    return reports.launch_plan_dict(r)


# ---------- Ads Export ----------

class AdsExportRequest(BaseModel):
    keyword_report_id: str
    campaign_name: str | None = None
    daily_budget: float = Field(gt=0)
    sku_or_asin: str | None = None
    max_keywords: int = Field(default=25, ge=1, le=100)


@app.post("/api/ads-exports")
def create_ads_export(body: AdsExportRequest, user: User = Depends(require_user)):
    from app import reports

    row = _run(
        reports.create_ads_export, body.keyword_report_id, campaign_name=body.campaign_name,
        daily_budget=body.daily_budget, sku_or_asin=body.sku_or_asin, max_keywords=body.max_keywords,
        user_id=user.id,
    )
    return reports.ads_export_dict(row)


@app.get("/api/ads-exports")
def list_ads_exports(session=Depends(get_session), user: User = Depends(require_user)):
    from app.models import AdsExport

    rows = session.scalars(
        select(AdsExport).where(AdsExport.user_id == user.id)
        .order_by(AdsExport.created_at.desc()).limit(20)
    ).all()
    return [{"id": r.id, "keyword_report_id": r.keyword_report_id, "campaign_name": r.campaign_name,
             "keyword_count": (r.result or {}).get("keyword_count"),
             "created_at": r.created_at.isoformat()} for r in rows]


@app.get("/api/ads-exports/{export_id}")
def get_ads_export(export_id: str, session=Depends(get_session), user: User = Depends(require_user)):
    from app import reports
    from app.models import AdsExport

    r = session.get(AdsExport, export_id)
    if r is None or r.user_id != user.id:
        raise HTTPException(status_code=404, detail="Ads export not found")
    return reports.ads_export_dict(r)


@app.get("/api/ads-exports/{export_id}/csv")
def download_ads_export_csv(export_id: str, session=Depends(get_session), user: User = Depends(require_user)):
    from app.models import AdsExport

    r = session.get(AdsExport, export_id)
    if r is None or r.user_id != user.id:
        raise HTTPException(status_code=404, detail="Ads export not found")
    csv_text = (r.result or {}).get("csv") or ""
    filename = f"ads-export-{r.id}.csv"
    return PlainTextResponse(
        csv_text, media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


# ---------- Rank Tracker ----------

class TrackedBookRequest(BaseModel):
    asin: str
    mp: str = "US"
    label: str | None = None
    keywords: List[str] = Field(default_factory=list)


class TrackedBookKeywordsRequest(BaseModel):
    keywords: List[str]


@app.post("/api/tracked-books")
def add_tracked_book(body: TrackedBookRequest, session=Depends(get_session), user: User = Depends(require_user)):
    t = _run(rank_tracker_pipeline.add_book, session, body.asin, body.mp, label=body.label,
              keywords=body.keywords, user_id=user.id)
    session.flush()
    return {"asin": t.asin, "marketplace": t.marketplace, "label": t.label, "keywords": t.keywords,
            "active": t.active}


@app.get("/api/tracked-books")
def list_tracked_books(mp: str | None = None, session=Depends(get_session), user: User = Depends(require_user)):
    return _run(rank_tracker_pipeline.list_books, session, mp, user_id=user.id)


@app.delete("/api/tracked-books/{asin}")
def remove_tracked_book(asin: str, mp: str = "US", session=Depends(get_session),
                         user: User = Depends(require_user)):
    removed = _run(rank_tracker_pipeline.remove_book, session, asin, mp, user_id=user.id)
    if not removed:
        raise HTTPException(status_code=404, detail="That book is not on the Rank Tracker watchlist")
    return {"removed": True}


@app.put("/api/tracked-books/{asin}/keywords")
def set_tracked_book_keywords(asin: str, body: TrackedBookKeywordsRequest, mp: str = "US",
                               session=Depends(get_session), user: User = Depends(require_user)):
    t = _run(rank_tracker_pipeline.set_keywords, session, asin, mp, body.keywords, user_id=user.id)
    if t is None:
        raise HTTPException(status_code=404, detail="That book is not on the Rank Tracker watchlist")
    return {"asin": t.asin, "marketplace": t.marketplace, "keywords": t.keywords}


@app.post("/api/tracked-books/{asin}/run")
def run_tracked_book(asin: str, mp: str = "US", session=Depends(get_session), user: User = Depends(require_user)):
    return _run(rank_tracker_pipeline.run_tracking_pass, session, asin, mp, user_id=user.id)


@app.get("/api/tracked-books/{asin}/history")
def tracked_book_history(asin: str, mp: str = "US", keyword: str | None = None,
                          days: int = Query(90, ge=1, le=730), session=Depends(get_session),
                          user: User = Depends(require_user)):
    # Rank-check results are a fact about Amazon's search results, not user-owned data, but we
    # still require the caller to have this book on their own watchlist before showing its history.
    owns = _run(rank_tracker_pipeline.list_books, session, mp, active_only=False, user_id=user.id)
    if not any(b["asin"] == asin.strip().upper() for b in owns):
        raise HTTPException(status_code=404, detail="That book is not on the Rank Tracker watchlist")
    return _run(rank_tracker_pipeline.rank_history, session, asin, mp, keyword=keyword, days=days)


@app.get("/", include_in_schema=False)
def keyword_tool_page():
    return FileResponse(Path(__file__).parent / "static" / "index.html")
