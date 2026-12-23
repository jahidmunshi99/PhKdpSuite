from datetime import date, datetime, timezone

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    """A Proghive KDP Suite account (Stage 6: SaaS layer). Every resource below -- keyword
    reports, every builder/report table, the rank-tracker watchlist, AI settings -- belongs to
    exactly one user via its user_id, so each account only ever sees its own data. A user can
    sign in with a password, Google, or both (password_hash and google_sub are each nullable so
    either path alone is enough). role gates the admin section ("owner" | "admin" | "user");
    plan is a placeholder for future plan/usage limits -- nothing is enforced on it yet, every
    plan is free during beta, per standing product decision. stripe_customer_id/
    stripe_subscription_id are reserved for when billing is actually wired up."""

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    password_hash: Mapped[str | None] = mapped_column(Text)
    google_sub: Mapped[str | None] = mapped_column(String(255), unique=True, index=True)
    role: Mapped[str] = mapped_column(String(16), default="user")  # "owner" | "admin" | "user"
    plan: Mapped[str] = mapped_column(String(16), default="free")  # "free" | "pro" -- not enforced yet
    stripe_customer_id: Mapped[str | None] = mapped_column(String(255))
    stripe_subscription_id: Mapped[str | None] = mapped_column(String(255))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Book(Base):
    __tablename__ = "books"
    __table_args__ = (UniqueConstraint("asin", "marketplace", name="uq_book_asin_mp"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    asin: Mapped[str] = mapped_column(String(16), index=True)
    marketplace: Mapped[str] = mapped_column(String(4), index=True)
    title: Mapped[str | None] = mapped_column(Text)
    subtitle: Mapped[str | None] = mapped_column(Text)
    authors: Mapped[list | None] = mapped_column(JSON)
    publisher: Mapped[str | None] = mapped_column(String(255))
    book_format: Mapped[str | None] = mapped_column(String(64))
    price: Mapped[float | None] = mapped_column(Float)
    currency: Mapped[str | None] = mapped_column(String(4))
    page_count: Mapped[int | None] = mapped_column(Integer)
    publication_date: Mapped[date | None] = mapped_column(Date)
    rating: Mapped[float | None] = mapped_column(Float)
    review_count: Mapped[int | None] = mapped_column(Integer)
    bsr: Mapped[int | None] = mapped_column(Integer)
    bsr_category: Mapped[str | None] = mapped_column(String(255))
    category_ranks: Mapped[list | None] = mapped_column(JSON)
    first_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    last_scraped_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_seen_in_search_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class BookSnapshot(Base):
    """Daily time series of a book's BSR, price and reviews (TimescaleDB hypertable)."""

    __tablename__ = "book_snapshots"

    captured_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), primary_key=True, default=utcnow)
    asin: Mapped[str] = mapped_column(String(16), primary_key=True)
    marketplace: Mapped[str] = mapped_column(String(4), primary_key=True)
    bsr: Mapped[int | None] = mapped_column(Integer)
    price: Mapped[float | None] = mapped_column(Float)
    review_count: Mapped[int | None] = mapped_column(Integer)
    rating: Mapped[float | None] = mapped_column(Float)


class Keyword(Base):
    __tablename__ = "keywords"
    __table_args__ = (UniqueConstraint("term", "marketplace", name="uq_keyword_term_mp"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    term: Mapped[str] = mapped_column(String(255), index=True)
    marketplace: Mapped[str] = mapped_column(String(4), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    suggestions: Mapped[list["AutocompleteSuggestion"]] = relationship(back_populates="keyword")


class AutocompleteSuggestion(Base):
    """One suggestion Amazon returned for a typed prefix, with its position."""

    __tablename__ = "autocomplete_suggestions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    keyword_id: Mapped[int] = mapped_column(ForeignKey("keywords.id"), index=True)
    prefix: Mapped[str] = mapped_column(String(255), index=True)
    position: Mapped[int] = mapped_column(Integer)
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    keyword: Mapped[Keyword] = relationship(back_populates="suggestions")


class SearchSnapshot(Base):
    """The first results page of an Amazon books search at a point in time."""

    __tablename__ = "search_snapshots"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    term: Mapped[str] = mapped_column(String(255), index=True)
    marketplace: Mapped[str] = mapped_column(String(4), index=True)
    total_results: Mapped[int | None] = mapped_column(Integer)
    results: Mapped[list] = mapped_column(JSON)
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)


class FetchLog(Base):
    """Every outbound request, for monitoring block rates and failures."""

    __tablename__ = "fetch_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    kind: Mapped[str] = mapped_column(String(32))
    marketplace: Mapped[str] = mapped_column(String(4))
    target: Mapped[str] = mapped_column(String(512))
    status_code: Mapped[int | None] = mapped_column(Integer)
    blocked: Mapped[bool] = mapped_column(Boolean, default=False)
    error: Mapped[str | None] = mapped_column(Text)
    duration_ms: Mapped[int | None] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)


class KeywordReport(Base):
    """One keyword research run for a book, with live progress and the final result."""

    __tablename__ = "keyword_reports"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), index=True)
    title: Mapped[str] = mapped_column(Text)
    subtitle: Mapped[str | None] = mapped_column(Text)
    marketplace: Mapped[str] = mapped_column(String(4))
    depth: Mapped[str] = mapped_column(String(8))
    status: Mapped[str] = mapped_column(String(16), default="queued")  # queued, running, done, failed
    progress: Mapped[int] = mapped_column(Integer, default=0)
    stage: Mapped[str | None] = mapped_column(String(255))
    result: Mapped[dict | None] = mapped_column(JSON)
    error: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class CompetitorReport(Base):
    """One competitor-landscape run for a keyword/niche, with live progress and the final result."""

    __tablename__ = "competitor_reports"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), index=True)
    keyword: Mapped[str] = mapped_column(Text)
    marketplace: Mapped[str] = mapped_column(String(4))
    depth: Mapped[str] = mapped_column(String(8))
    status: Mapped[str] = mapped_column(String(16), default="queued")  # queued, running, done, failed
    progress: Mapped[int] = mapped_column(Integer, default=0)
    stage: Mapped[str | None] = mapped_column(String(255))
    result: Mapped[dict | None] = mapped_column(JSON)
    error: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class CategoryReport(Base):
    """One category-finder run for a book, with live progress and the final result."""

    __tablename__ = "category_reports"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), index=True)
    title: Mapped[str] = mapped_column(Text)
    subtitle: Mapped[str | None] = mapped_column(Text)
    marketplace: Mapped[str] = mapped_column(String(4))
    depth: Mapped[str] = mapped_column(String(8), default="quick")
    status: Mapped[str] = mapped_column(String(16), default="queued")  # queued, running, done, failed
    progress: Mapped[int] = mapped_column(Integer, default=0)
    stage: Mapped[str | None] = mapped_column(String(255))
    result: Mapped[dict | None] = mapped_column(JSON)
    error: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class NicheReport(Base):
    """One niche-comparison run across several book ideas, with live progress and the final result."""

    __tablename__ = "niche_reports"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), index=True)
    niches: Mapped[list] = mapped_column(JSON)  # [{"title": ..., "subtitle": ...}, ...] as submitted
    marketplace: Mapped[str] = mapped_column(String(4))
    depth: Mapped[str] = mapped_column(String(8), default="quick")
    status: Mapped[str] = mapped_column(String(16), default="queued")  # queued, running, done, failed
    progress: Mapped[int] = mapped_column(Integer, default=0)
    stage: Mapped[str | None] = mapped_column(String(255))
    result: Mapped[dict | None] = mapped_column(JSON)
    error: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class PlanReport(Base):
    """One Book Planner run: takes an already-ranked idea from a Niche Finder report, runs a fresh
    Category Finder pass for it, and combines everything into one book plan."""

    __tablename__ = "plan_reports"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), index=True)
    niche_report_id: Mapped[str] = mapped_column(String(36), index=True)
    idea_index: Mapped[int] = mapped_column(Integer)
    title: Mapped[str] = mapped_column(Text)
    subtitle: Mapped[str | None] = mapped_column(Text)
    marketplace: Mapped[str] = mapped_column(String(4))
    depth: Mapped[str] = mapped_column(String(8), default="quick")
    status: Mapped[str] = mapped_column(String(16), default="queued")  # queued, running, done, failed
    progress: Mapped[int] = mapped_column(Integer, default=0)
    stage: Mapped[str | None] = mapped_column(String(255))
    result: Mapped[dict | None] = mapped_column(JSON)
    error: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class PricingCalculation(Base):
    """One Pricing Calculator run. Unlike the other report types this is computed
    synchronously (pure arithmetic, nothing to fetch from Amazon) -- status is always
    "done" by the time the row is written, kept only for a consistent shape with the
    other report tables and so the UI can list recent calculations."""

    __tablename__ = "pricing_calculations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), index=True)
    format: Mapped[str] = mapped_column(String(16))  # ebook, paperback, hardcover
    marketplace: Mapped[str] = mapped_column(String(4))
    inputs: Mapped[dict] = mapped_column(JSON)
    result: Mapped[dict | None] = mapped_column(JSON)
    error: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)


class TitleBuild(Base):
    """One Title Builder run. Like Pricing Calculator this is computed synchronously --
    rule-based template generation plus a compliance check over an already-finished Keyword
    Research report's scored keywords, with no new Amazon fetch needed -- so status is
    always "done" once the row exists."""

    __tablename__ = "title_builds"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), index=True)
    keyword_report_id: Mapped[str] = mapped_column(String(36))
    result: Mapped[dict | None] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)


class ListingBuild(Base):
    """One Listing Builder run: bullet points + description (rule-based; AI-assisted isn't
    wired up yet), up to 7 backend search keywords, and up to 3 recommended categories, all
    checked against KDP's listing-metadata policy. Title/subtitle come from the linked Keyword
    Research report by default, or from a chosen Title Builder candidate if title_build_id is
    set. Synchronous like Pricing Calculator/Title Builder -- status is always "done" once the
    row exists."""

    __tablename__ = "listing_builds"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), index=True)
    keyword_report_id: Mapped[str] = mapped_column(String(36))
    title_build_id: Mapped[str | None] = mapped_column(String(36))
    category_report_id: Mapped[str | None] = mapped_column(String(36))
    copy_mode: Mapped[str] = mapped_column(String(16), default="rule_based")
    result: Mapped[dict | None] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)


class ComplianceCheck(Base):
    """One Compliance Checker run: aggregates the field-level checks already computed by
    Title Builder/Listing Builder (title, description, backend keywords, categories) plus
    KDP's broader content-policy checks (app.compliance.content_policy -- illegal/infringing
    content, offensive content, AI-disclosure reminders, public-domain and low-content-book
    signals) into one audit. Runs either against a finished Listing Builder result, or against
    raw pasted text for an ad-hoc check with no report required. Synchronous, same reasoning as
    the other builders -- status is always "done" once the row exists."""

    __tablename__ = "compliance_checks"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), index=True)
    listing_build_id: Mapped[str | None] = mapped_column(String(36))
    raw_text: Mapped[str | None] = mapped_column(Text)
    result: Mapped[dict | None] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)


class TrackedBook(Base):
    """One book on the user's Rank Tracker watchlist: tracked indefinitely (not subject to the
    30-day 'seen in search' window that drives the regular BSR snapshot job), with its own list
    of keywords whose search-results position gets checked daily alongside the BSR refresh."""

    __tablename__ = "tracked_books"
    # Stage 6: uniqueness is per account now, not global -- two different users can each track
    # the same real-world book independently (their own label/keywords/history for it).
    __table_args__ = (
        UniqueConstraint("user_id", "asin", "marketplace", name="uq_tracked_book_user_asin_mp"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), index=True)
    asin: Mapped[str] = mapped_column(String(16), index=True)
    marketplace: Mapped[str] = mapped_column(String(4), index=True)
    label: Mapped[str | None] = mapped_column(String(255))
    keywords: Mapped[list] = mapped_column(JSON, default=list)  # ["keyword term", ...]
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    last_tracked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class KeywordRankSnapshot(Base):
    """Daily time series of a tracked book's search-results position for one of its tracked
    keywords (TimescaleDB hypertable, same pattern as BookSnapshot). position is null when the
    book did not appear on the first results page for that keyword on that day."""

    __tablename__ = "keyword_rank_snapshots"

    captured_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), primary_key=True, default=utcnow)
    asin: Mapped[str] = mapped_column(String(16), primary_key=True)
    marketplace: Mapped[str] = mapped_column(String(4), primary_key=True)
    keyword: Mapped[str] = mapped_column(String(255), primary_key=True)
    position: Mapped[int | None] = mapped_column(Integer)
    sponsored: Mapped[bool] = mapped_column(Boolean, default=False)
    total_results: Mapped[int | None] = mapped_column(Integer)


class LaunchPlan(Base):
    """One Launch Planner run: a day-by-day pre-launch/launch/post-launch checklist plus a
    pricing/promo schedule for one book, built from just a title/subtitle/category/format/price --
    no confirmed niche or Keyword Research report required, so it's usable before a niche is even
    picked. Synchronous like Pricing Calculator/Title Builder -- status is always "done" once the
    row exists."""

    __tablename__ = "launch_plans"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), index=True)
    title: Mapped[str] = mapped_column(Text)
    subtitle: Mapped[str | None] = mapped_column(Text)
    category: Mapped[str | None] = mapped_column(String(255))
    marketplace: Mapped[str] = mapped_column(String(4))
    result: Mapped[dict | None] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)


class AdsExport(Base):
    """One Ads Export run: an Amazon Ads Sponsored Products "Create" bulksheet CSV built from an
    already-finished Keyword Research report's scored keywords, with rule-based bid suggestions --
    no AI, no live Amazon Advertising API call (this project doesn't have Advertising API access
    set up). Synchronous, same reasoning as the other builders -- status is always "done" once the
    row exists."""

    __tablename__ = "ads_exports"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), index=True)
    keyword_report_id: Mapped[str] = mapped_column(String(36))
    campaign_name: Mapped[str] = mapped_column(String(255))
    result: Mapped[dict | None] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)


class AISettings(Base):
    """One account's AI-provider configuration for Title Builder / Listing Builder's
    "ai_assisted" copy mode -- set from the Settings screen. Stage 6: each user brings their
    own provider/key (per Jahid's choice), so this is one row per account, keyed directly by
    user_id -- not the single global row it was pre-Stage-6. The API key is stored as plain
    text in this local database (this project has no other secrets store) and is sent only to
    the chosen provider's own API; app.ai.settings_store's get_public() never returns it to the
    browser, only whether one is set."""

    __tablename__ = "ai_settings"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True)
    provider: Mapped[str | None] = mapped_column(String(16))  # "openai" | "anthropic" | "ollama"
    api_key: Mapped[str | None] = mapped_column(Text)
    model: Mapped[str | None] = mapped_column(String(128))
    ollama_base_url: Mapped[str | None] = mapped_column(String(255))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)
