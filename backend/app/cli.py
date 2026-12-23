"""Command line helpers.

  python -m app.cli init-db
  python -m app.cli smoke --mp US --q "gardening for beginners"
  python -m app.cli create-owner-account --email jahid@proghive.com
"""
import argparse
import getpass
import json

from app import services
from app.db import init_db, session_scope
from app.rank_tracker import pipeline as rank_tracker_pipeline


def smoke(mp: str, q: str) -> None:
    """Live test against Amazon: autocomplete, search, then one product page."""
    from app.cache import get_redis, make_key

    norm = " ".join(q.lower().split())
    get_redis().delete(make_key("ac", mp, norm), make_key("search", mp, norm))
    with session_scope() as s:
        ac = services.autocomplete(s, q, mp)
        print(f"\n[1/3] Autocomplete '{q}' ({mp}): {len(ac['suggestions'])} suggestions")
        for item in ac["suggestions"]:
            print("   -", item)

        sr = services.search(s, q, mp)
        print(f"\n[2/3] Search: total results = {sr['total_results']}, parsed on page = {len(sr['results'])}")
        for r in sr["results"][:5]:
            print(f"   #{r['position']} {r['asin']} | {r['price']} | {r['review_count']} reviews | {(r['title'] or '')[:60]}")

    organic = [r for r in sr["results"] if not r["sponsored"]]
    if not organic:
        print("\n[3/3] No organic results parsed — the search selectors need checking.")
        return
    with session_scope() as s:
        p = services.product(s, organic[0]["asin"], mp, force=True)
    print("\n[3/3] Product page:")
    print(json.dumps({k: p[k] for k in ("asin", "title", "authors", "book_format", "price", "page_count",
                                        "publication_date", "review_count", "bsr", "bsr_category")},
                     indent=2, default=str))
    missing = [k for k in ("title", "bsr", "price", "review_count") if not p.get(k)]
    print("\nRESULT:", "PASS" if not missing else f"CHECK SELECTORS for: {', '.join(missing)}")


def report(title: str, subtitle: str, mp: str, depth: str) -> None:
    """Run one full keyword report synchronously and print the result summary."""
    from app import reports

    r = reports.create_report(title, subtitle, mp, depth)
    print(f"Report {r.id}: '{title}' ({mp}, {depth})")
    reports.execute_report(r.id)
    with session_scope() as s:
        from app.models import KeywordReport

        row = s.get(KeywordReport, r.id)
        if row.status != "done":
            print("FAILED:", row.error)
            return
        res = row.result
    print("Seeds:", ", ".join(res["seeds"]))
    print("Stats:", json.dumps(res["stats"]))
    for w in res["warnings"]:
        print("WARNING:", w)
    print("\nTop keywords (KOS | demand | relevance | competition | sales/day | reviews):")
    for k in res["keywords"][:15]:
        print(f"  {k['kos']:5.1f} | {k['demand']:.2f} | {k['relevance']:.2f} | {k['competition']:.2f} | "
              f"{k['est_daily_sales_top']} | {k['median_reviews']} | {k['keyword']}")
    print("\n7 boxes:")
    for b in res["seven_boxes"]["boxes"]:
        print(f"  {b['box']}. [{b['chars']:2d}] {b['text']}")


def competitors(keyword: str, mp: str, depth: str) -> None:
    """Run one full competitor-analyzer report synchronously and print the result summary."""
    from app import reports

    r = reports.create_competitor_report(keyword, mp, depth)
    print(f"Competitor report {r.id}: '{keyword}' ({mp}, {depth})")
    reports.execute_competitor_report(r.id)
    with session_scope() as s:
        from app.models import CompetitorReport

        row = s.get(CompetitorReport, r.id)
        if row.status != "done":
            print("FAILED:", row.error)
            return
        res = row.result
    print("Summary:", json.dumps(res["summary"]))
    print("Entry barrier:", res["entry_barrier"])
    for w in res["warnings"]:
        print("WARNING:", w)
    for n in res["notes"]:
        print("NOTE:", n)
    print("\nCompeting books (bsr | price | rating | reviews | big pub | title):")
    for b in res["books"][:15]:
        print(f"  {b['bsr']} | {b['price']} | {b['rating']} | {b['review_count']} | "
              f"{b['big_publisher']} | {(b['title'] or '')[:60]}")


def categories(title: str, subtitle: str, mp: str, depth: str) -> None:
    """Run one full category-finder report synchronously and print the result summary."""
    from app import reports

    r = reports.create_category_report(title, subtitle, mp, depth)
    print(f"Category report {r.id}: '{title}' ({mp}, {depth})")
    reports.execute_category_report(r.id)
    with session_scope() as s:
        from app.models import CategoryReport

        row = s.get(CategoryReport, r.id)
        if row.status != "done":
            print("FAILED:", row.error)
            return
        res = row.result
    print("Seed used:", res["seed_used"])
    print("Competing books checked:", res["competing_books_checked"])
    for w in res["warnings"]:
        print("WARNING:", w)
    for n in res["notes"]:
        print("NOTE:", n)
    print("\nCategories (opportunity | competitiveness | fit | avg reviews | category):")
    for c in res["categories"]:
        print(f"  {c['opportunity']:.2f} | {c['competitiveness']:.2f} | {c['fit']} | "
              f"{c['avg_reviews']} | {c['category']}")


def niches(ideas: list[str], mp: str, depth: str) -> None:
    """Run one full Niche Finder comparison synchronously and print the ranked result.

    Each idea is given as "Title::Subtitle" (subtitle optional); pass --idea more than once.
    """
    from app import reports

    parsed = []
    for idea in ideas:
        title, _, subtitle = idea.partition("::")
        parsed.append({"title": title.strip(), "subtitle": subtitle.strip()})

    r = reports.create_niche_report(parsed, mp, depth)
    print(f"Niche report {r.id}: {len(parsed)} idea(s) ({mp}, {depth})")
    reports.execute_niche_report(r.id)
    with session_scope() as s:
        from app.models import NicheReport

        row = s.get(NicheReport, r.id)
        if row.status != "done":
            print("FAILED:", row.error)
            return
        res = row.result
    for n in res["notes"]:
        print("NOTE:", n)
    print("\nRanked ideas (score | entry barrier | title):")
    for idea in res["niches"]:
        if idea.get("error"):
            print(f"  FAILED | {idea['title']}: {idea['error']}")
            continue
        print(f"  {idea['success_score']:5.1f} | {idea['entry_barrier']:6} | {idea['title']}")
        for w in idea.get("warnings") or []:
            print(f"      WARNING: {w}")


def plan(niche_report_id: str, idea_index: int, depth: str) -> None:
    """Build one Book Planner report from a finished Niche Finder report's idea, and print it."""
    from app import reports
    from app.models import PlanReport

    r = reports.create_plan_report(niche_report_id, idea_index, depth)
    print(f"Plan report {r.id}: '{r.title}' ({r.marketplace}, {depth})")
    reports.execute_plan_report(r.id)
    with session_scope() as s:
        row = s.get(PlanReport, r.id)
        if row.status != "done":
            print("FAILED:", row.error)
            return
        res = row.result
    print(f"\nRecommendation: {res['recommendation']}")
    print(f"Success Score: {res['success_score']} / 100 | Entry barrier: {res['entry_barrier']}")
    print(f"Seed keyword: {res['seed_keyword']}")
    print("Top keywords:", ", ".join(k["keyword"] for k in res.get("top_keywords") or []))
    print(f"\nCategories (opportunity | competitiveness | fit | avg reviews | category):")
    for c in res["categories"]:
        print(f"  {c['opportunity']:.2f} | {c['competitiveness']:.2f} | {c['fit']} | "
              f"{c['avg_reviews']} | {c['category']}")
    for n in res.get("notes") or []:
        print("NOTE:", n)
    for w in res.get("warnings") or []:
        print("WARNING:", w)


def plan_demo(title: str, subtitle: str, mp: str, depth: str) -> None:
    """Convenience: run Niche Finder for a single idea, then Book Planner for it, printing both."""
    from app import reports
    from app.models import NicheReport

    nr = reports.create_niche_report([{"title": title, "subtitle": subtitle}], mp, depth)
    print(f"Niche report {nr.id}: '{title}' ({mp}, {depth})")
    reports.execute_niche_report(nr.id)
    with session_scope() as s:
        row = s.get(NicheReport, nr.id)
        if row.status != "done":
            print("FAILED (niche finder):", row.error)
            return
        if (row.result or {}).get("niches", [{}])[0].get("error"):
            print("FAILED (niche finder):", row.result["niches"][0]["error"])
            return
    plan(nr.id, 0, depth)


def price(format: str, mp: str, list_price: float, page_count: int | None, ink_type: str, color_tier: str | None,
         trim_size: str, royalty_option: str, expanded_distribution: bool,
         niche_report_id: str | None, idea_index: int) -> None:
    """Run the Pricing Calculator and print the result. Instant -- no Amazon fetch involved."""
    from app import reports

    try:
        row = reports.create_pricing_calculation(
            format, mp, list_price, royalty_option=royalty_option, page_count=page_count, ink_type=ink_type,
            color_tier=color_tier, trim_size=trim_size, expanded_distribution=expanded_distribution,
            niche_report_id=niche_report_id, idea_index=idea_index if niche_report_id else None,
        )
    except ValueError as exc:
        print("FAILED:", exc)
        return
    res = row.result
    print(f"{format.title()} | {mp} | list price {res['list_price']}")
    if format == "ebook":
        print(f"Royalty rate: {res['royalty_rate']*100:.0f}% | delivery cost: {res['delivery_cost']}")
    else:
        print(f"Printing cost: {res['printing_cost']} | Royalty rate: {res['royalty_rate']*100:.0f}%")
    print(f"Royalty per sale: {res['royalty_per_sale']}")
    print(f"Min list price: {res.get('min_list_price')} | Max list price: {res.get('max_list_price')}")
    if res.get("market_median_price") is not None:
        print(f"Market median price: {res['market_median_price']} | royalty there: {res['royalty_at_market_median']}")
        if res.get("suggested_price_range"):
            print(f"Suggested range: {res['suggested_price_range']['low']} - {res['suggested_price_range']['high']}")
    for w in res.get("warnings") or []:
        print("WARNING:", w)


def titles_demo(title: str, subtitle: str, mp: str, depth: str, max_candidates: int) -> None:
    """Convenience: run a Keyword Research report, then Title Builder off it, printing both."""
    from app import reports
    from app.models import KeywordReport

    r = reports.create_report(title, subtitle, mp, depth)
    print(f"Keyword report {r.id}: '{title}' ({mp}, {depth})")
    reports.execute_report(r.id)
    with session_scope() as s:
        row = s.get(KeywordReport, r.id)
        if row.status != "done":
            print("FAILED (keyword report):", row.error)
            return
    titles(r.id, max_candidates)


def titles(keyword_report_id: str, max_candidates: int) -> None:
    """Run the Title Builder against a finished Keyword Research report and print the candidates."""
    from app import reports

    try:
        row = reports.create_title_build(keyword_report_id, max_candidates=max_candidates)
    except ValueError as exc:
        print("FAILED:", exc)
        return
    res = row.result
    print(f"Title Builder: {len(res['candidates'])} candidate(s) from report {keyword_report_id}")
    for i, c in enumerate(res["candidates"], 1):
        flag = "OK" if c["compliance"]["passed"] else "FAIL"
        line = c["title"] if not c["subtitle"] else f"{c['title']} -- {c['subtitle']}"
        print(f"{i}. [{flag}] {line}")
        print(f"   chars: {c['compliance']['char_count']} | keyword strength: {c['keyword_strength']}")
        for v in c["compliance"]["violations"]:
            print("   VIOLATION:", v)


def listings(keyword_report_id: str, title_build_id, category_report_id, copy_mode: str,
             max_bullets: int) -> None:
    """Run the Listing Builder against a finished Keyword Research report and print the result."""
    from app import reports

    try:
        row = reports.create_listing_build(
            keyword_report_id, title_build_id=title_build_id, category_report_id=category_report_id,
            copy_mode=copy_mode, max_bullets=max_bullets,
        )
    except ValueError as exc:
        print("FAILED:", exc)
        return
    res = row.result
    print(f"Listing Builder: '{res['title']}' -- {res['subtitle'] or '(no subtitle)'}")
    dc = res["description_compliance"]
    print(f"Description: {'OK' if dc['passed'] else 'FAIL'} ({dc['char_count']} chars)")
    for v in dc["violations"]:
        print("   VIOLATION:", v)
    print(f"Bullet points ({len(res['bullet_points'])}):")
    for b in res["bullet_points"]:
        print("  -", b)
    print(f"Backend search keywords ({len(res['backend_keywords'])}/7):")
    for i, kw in enumerate(res["backend_keywords"], 1):
        flag = "OK" if kw["compliance"]["passed"] else "FAIL"
        print(f"  {i}. [{flag}] {kw['keyword']}")
        for v in kw["compliance"]["violations"]:
            print("     VIOLATION:", v)
    print(f"Categories ({len(res['categories'])}):")
    for c in res["categories"]:
        print(f"  - {c['category']} (opportunity {c['opportunity']})")


def listings_demo(title: str, subtitle: str, mp: str, depth: str, copy_mode: str, max_bullets: int) -> None:
    """Convenience: run a Keyword Research report, then Listing Builder off it, printing both."""
    from app import reports
    from app.models import KeywordReport

    r = reports.create_report(title, subtitle, mp, depth)
    print(f"Keyword report {r.id}: '{title}' ({mp}, {depth})")
    reports.execute_report(r.id)
    with session_scope() as s:
        row = s.get(KeywordReport, r.id)
        if row.status != "done":
            print("FAILED (keyword report):", row.error)
            return
    listings(r.id, None, None, copy_mode, max_bullets)


def compliance(listing_build_id, raw_text) -> None:
    """Run the Compliance Checker against a finished Listing Builder result, or raw pasted
    text, and print the aggregated audit."""
    from app import reports

    try:
        row = reports.create_compliance_check(listing_build_id=listing_build_id, raw_text=raw_text)
    except ValueError as exc:
        print("FAILED:", exc)
        return
    res = row.result
    print(f"Compliance Checker: overall {'PASS' if res['passed'] else 'FAIL'}")
    for section in res["sections"]:
        flag = "OK" if section["passed"] else "FAIL"
        print(f"-- [{flag}] {section['section']} --")
        for v in section["violations"]:
            print("   VIOLATION:", v)
        for w in section["warnings"]:
            print("   NOTE:", w)


def compliance_demo(title: str, subtitle: str, mp: str, depth: str) -> None:
    """Convenience: run Keyword Research -> Listing Builder -> Compliance Checker, printing all three."""
    from app import reports
    from app.models import KeywordReport

    r = reports.create_report(title, subtitle, mp, depth)
    print(f"Keyword report {r.id}: '{title}' ({mp}, {depth})")
    reports.execute_report(r.id)
    with session_scope() as s:
        row = s.get(KeywordReport, r.id)
        if row.status != "done":
            print("FAILED (keyword report):", row.error)
            return
    lb_row = reports.create_listing_build(r.id, title_build_id=None, category_report_id=None,
                                           copy_mode="rule_based", max_bullets=5)
    compliance(lb_row.id, None)


def track_add(asin: str, mp: str, label: str | None, keywords: list[str] | None) -> None:
    """Add (or re-activate) a book on the Rank Tracker watchlist, optionally with keywords
    to track its search-results position for."""
    with session_scope() as s:
        t = rank_tracker_pipeline.add_book(s, asin, mp, label=label, keywords=keywords or [])
        s.flush()
        print(f"Tracking {t.asin} ({t.marketplace})" + (f" -- {t.label}" if t.label else ""))
        print("Keywords:", ", ".join(t.keywords) if t.keywords else "(none yet)")


def track_remove(asin: str, mp: str) -> None:
    with session_scope() as s:
        removed = rank_tracker_pipeline.remove_book(s, asin, mp)
    print(f"Removed {asin} ({mp}) from the watchlist." if removed else f"{asin} ({mp}) was not on the watchlist.")


def track_keywords(asin: str, mp: str, keywords: list[str]) -> None:
    with session_scope() as s:
        t = rank_tracker_pipeline.set_keywords(s, asin, mp, keywords)
        if t is None:
            print(f"{asin} ({mp}) is not on the watchlist -- use track-add first.")
            return
        print(f"Keywords for {asin} ({mp}):", ", ".join(t.keywords) if t.keywords else "(none)")


def track_list(mp: str | None) -> None:
    with session_scope() as s:
        books = rank_tracker_pipeline.list_books(s, mp)
    if not books:
        print("Nothing on the Rank Tracker watchlist yet.")
        return
    for b in books:
        print(f"- {b['asin']} ({b['marketplace']}) {b['label'] or b['title'] or ''}".rstrip())
        print(f"    BSR {b['bsr']} | price {b['price']} | rating {b['rating']} ({b['review_count']} reviews)")
        print(f"    keywords: {', '.join(b['keywords']) if b['keywords'] else '(none)'}")
        print(f"    last tracked: {b['last_tracked_at'] or 'never'}")


def track_run(asin: str, mp: str) -> None:
    """Run one tracking pass right now (BSR refresh + every tracked keyword's rank check)."""
    with session_scope() as s:
        try:
            result = rank_tracker_pipeline.run_tracking_pass(s, asin, mp)
        except ValueError as exc:
            print("FAILED:", exc)
            return
    print(f"Tracked {result['asin']} ({result['marketplace']}) at {result['tracked_at']}")
    print(f"BSR {result['bsr']} | price {result['price']} | rating {result['rating']} "
          f"({result['review_count']} reviews)")
    for kw in result["keywords"]:
        pos = kw["position"] if kw["position"] is not None else "not on page 1"
        sponsored = " (sponsored slot)" if kw["sponsored"] else ""
        print(f"  '{kw['keyword']}': position {pos}{sponsored} of {kw['total_results']} results")
    for err in result["errors"]:
        print(f"  '{err['keyword']}': ERROR -- {err['error']}")


def track_history(asin: str, mp: str, keyword: str | None, days: int) -> None:
    with session_scope() as s:
        hist = rank_tracker_pipeline.rank_history(s, asin, mp, keyword=keyword, days=days)
    print(f"BSR history for {hist['asin']} ({hist['marketplace']}), last {hist['days']} days:")
    for point in hist["bsr_history"]:
        print(f"  {point['captured_at']}: BSR {point['bsr']} | price {point['price']} | "
              f"rating {point['rating']} ({point['review_count']} reviews)")
    if not hist["keyword_history"]:
        print("No keyword-rank history yet for this book.")
    for kw, points in hist["keyword_history"].items():
        print(f"Keyword '{kw}':")
        for point in points:
            pos = point["position"] if point["position"] is not None else "not on page 1"
            print(f"  {point['captured_at']}: position {pos} of {point['total_results']} results")


def launch_plan(title: str, subtitle: str, category: str | None, mp: str, format: str, list_price: float,
                 launch_date: str | None, page_count: int | None, ink_type: str, color_tier: str | None,
                 trim_size: str, royalty_option: str, expanded_distribution: bool) -> None:
    """Build a Launch Planner checklist + pricing schedule from just a title/subtitle/category/
    format/price -- no confirmed niche or Keyword Research report required."""
    from app import reports

    try:
        row = reports.create_launch_plan(
            title, subtitle=subtitle, category=category, marketplace=mp, format=format,
            list_price=list_price, launch_date=launch_date, royalty_option=royalty_option,
            page_count=page_count, ink_type=ink_type, color_tier=color_tier, trim_size=trim_size,
            expanded_distribution=expanded_distribution,
        )
    except ValueError as exc:
        print("FAILED:", exc)
        return
    res = row.result
    print(f"Launch Planner: '{res['title']}' ({res['marketplace']}) -- launch date {res['launch_date']}")
    print(f"Checklist ({len(res['checklist'])} item(s)):")
    for item in res["checklist"]:
        print(f"  {item['date']} ({item['day']}, {item['phase']}): {item['task']}")
    print("Pricing schedule:")
    for p in res["pricing_schedule"]["schedule"]:
        to_date = p["to_date"] or "onward"
        royalty = p["royalty_per_sale"]
        line = f"  {p['from_date']} -> {to_date}: {p['label']} -- ${p['list_price']:.2f}"
        if royalty is not None:
            line += f" (royalty ~${royalty:.2f})"
        print(line)
    for n in res["notes"]:
        print("NOTE:", n)


def ads_export(keyword_report_id: str, campaign_name: str | None, daily_budget: float,
               sku_or_asin: str | None, max_keywords: int, out: str | None) -> None:
    """Build an Amazon Ads Sponsored Products bulksheet CSV from a finished Keyword Research
    report's scored keywords, and write it to disk."""
    from app import reports

    try:
        row = reports.create_ads_export(
            keyword_report_id, campaign_name=campaign_name, daily_budget=daily_budget,
            sku_or_asin=sku_or_asin, max_keywords=max_keywords,
        )
    except ValueError as exc:
        print("FAILED:", exc)
        return
    res = row.result
    out_path = out or "ads-export.csv"
    with open(out_path, "w", encoding="utf-8", newline="") as f:
        f.write(res["csv"])
    print(f"Ads Export: campaign '{res['campaign_name']}' ({res['marketplace']}), "
          f"{res['keyword_count']} keyword(s), {res['row_count']} row(s)")
    print(f"Daily budget: ${res['daily_budget']:.2f}")
    print(f"CSV written to {out_path}")
    for n in res["notes"]:
        print("NOTE:", n)


def create_owner_account(email: str, password: str | None) -> None:
    """One-off Stage 6 setup step: creates the first ("owner") account and attaches every
    pre-existing report/build/watchlist row (everything created before user accounts existed)
    to it, so nothing already in the database becomes orphaned once accounts are enforced.
    Run this once, right after deploying Stage 6, before anyone logs in."""
    from app.auth import service

    if not password:
        password = getpass.getpass("Password for the new owner account: ")
        confirm = getpass.getpass("Confirm password: ")
        if password != confirm:
            print("FAILED: passwords did not match.")
            return
    try:
        result = service.create_owner_account(email, password)
    except ValueError as exc:
        print("FAILED:", exc)
        return
    print(f"Owner account created: {result['email']} (user_id={result['user_id']})")
    if result["backfilled"]:
        print("Existing data attached to this account:")
        for table, count in result["backfilled"].items():
            print(f"  {table}: {count} row(s)")
    else:
        print("No pre-existing rows needed backfilling.")


def main() -> None:
    parser = argparse.ArgumentParser(prog="app.cli")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("init-db")
    sm = sub.add_parser("smoke")
    sm.add_argument("--mp", default="US")
    sm.add_argument("--q", default="gardening for beginners")
    rp = sub.add_parser("report")
    rp.add_argument("--title", required=True)
    rp.add_argument("--subtitle", default="")
    rp.add_argument("--mp", default="US")
    rp.add_argument("--depth", default="quick", choices=["quick", "deep"])
    cp = sub.add_parser("competitors")
    cp.add_argument("--keyword", required=True)
    cp.add_argument("--mp", default="US")
    cp.add_argument("--depth", default="quick", choices=["quick", "deep"])
    ct = sub.add_parser("categories")
    ct.add_argument("--title", required=True)
    ct.add_argument("--subtitle", default="")
    ct.add_argument("--mp", default="US")
    ct.add_argument("--depth", default="quick", choices=["quick", "deep"])
    nf = sub.add_parser("niches")
    nf.add_argument("--idea", action="append", required=True, dest="ideas",
                    help='One book idea as "Title::Subtitle"; pass more than once to compare several.')
    nf.add_argument("--mp", default="US")
    nf.add_argument("--depth", default="quick", choices=["quick", "deep"])
    pl = sub.add_parser("plan")
    pl.add_argument("--niche-report-id", required=True, dest="niche_report_id")
    pl.add_argument("--idea-index", type=int, default=0, dest="idea_index")
    pl.add_argument("--depth", default="quick", choices=["quick", "deep"])
    pd = sub.add_parser("plan-demo")
    pd.add_argument("--title", required=True)
    pd.add_argument("--subtitle", default="")
    pd.add_argument("--mp", default="US")
    pd.add_argument("--depth", default="quick", choices=["quick", "deep"])
    pr = sub.add_parser("price")
    pr.add_argument("--format", required=True, choices=["ebook", "paperback", "hardcover"])
    pr.add_argument("--mp", default="US")
    pr.add_argument("--list-price", type=float, required=True, dest="list_price")
    pr.add_argument("--page-count", type=int, default=None, dest="page_count")
    pr.add_argument("--ink", default="black", choices=["black", "color"], dest="ink_type")
    pr.add_argument("--color-tier", default=None, choices=["premium", "standard"], dest="color_tier")
    pr.add_argument("--trim", default="regular", choices=["regular", "large"], dest="trim_size")
    pr.add_argument("--royalty-option", default="70", choices=["70", "35"], dest="royalty_option")
    pr.add_argument("--expanded-distribution", action="store_true", dest="expanded_distribution")
    pr.add_argument("--niche-report-id", default=None, dest="niche_report_id")
    pr.add_argument("--idea-index", type=int, default=0, dest="idea_index")
    tb = sub.add_parser("titles")
    tb.add_argument("--keyword-report-id", required=True, dest="keyword_report_id")
    tb.add_argument("--max-candidates", type=int, default=10, dest="max_candidates")
    tbd = sub.add_parser("titles-demo")
    tbd.add_argument("--title", required=True)
    tbd.add_argument("--subtitle", default="")
    tbd.add_argument("--mp", default="US")
    tbd.add_argument("--depth", default="quick", choices=["quick", "deep"])
    tbd.add_argument("--max-candidates", type=int, default=10, dest="max_candidates")
    lb = sub.add_parser("listings")
    lb.add_argument("--keyword-report-id", required=True, dest="keyword_report_id")
    lb.add_argument("--title-build-id", default=None, dest="title_build_id")
    lb.add_argument("--category-report-id", default=None, dest="category_report_id")
    lb.add_argument("--copy-mode", default="rule_based", dest="copy_mode", choices=["rule_based", "ai_assisted"])
    lb.add_argument("--max-bullets", type=int, default=5, dest="max_bullets")
    lbd = sub.add_parser("listings-demo")
    lbd.add_argument("--title", required=True)
    lbd.add_argument("--subtitle", default="")
    lbd.add_argument("--mp", default="US")
    lbd.add_argument("--depth", default="quick", choices=["quick", "deep"])
    lbd.add_argument("--copy-mode", default="rule_based", dest="copy_mode", choices=["rule_based", "ai_assisted"])
    lbd.add_argument("--max-bullets", type=int, default=5, dest="max_bullets")
    cc = sub.add_parser("compliance")
    cc.add_argument("--listing-build-id", default=None, dest="listing_build_id")
    cc.add_argument("--text", default=None, dest="raw_text")
    ccd = sub.add_parser("compliance-demo")
    ccd.add_argument("--title", required=True)
    ccd.add_argument("--subtitle", default="")
    ccd.add_argument("--mp", default="US")
    ccd.add_argument("--depth", default="quick", choices=["quick", "deep"])
    ta = sub.add_parser("track-add")
    ta.add_argument("--asin", required=True)
    ta.add_argument("--mp", default="US")
    ta.add_argument("--label", default=None)
    ta.add_argument("--keyword", action="append", default=None, dest="keywords",
                     help="Repeatable: a keyword to track this book's search rank for.")
    tr = sub.add_parser("track-remove")
    tr.add_argument("--asin", required=True)
    tr.add_argument("--mp", default="US")
    tk = sub.add_parser("track-keywords")
    tk.add_argument("--asin", required=True)
    tk.add_argument("--mp", default="US")
    tk.add_argument("--keyword", action="append", required=True, dest="keywords",
                     help="Repeatable: replaces the book's whole tracked-keyword list.")
    tl = sub.add_parser("track-list")
    tl.add_argument("--mp", default=None)
    trn = sub.add_parser("track-run")
    trn.add_argument("--asin", required=True)
    trn.add_argument("--mp", default="US")
    th = sub.add_parser("track-history")
    th.add_argument("--asin", required=True)
    th.add_argument("--mp", default="US")
    th.add_argument("--keyword", default=None)
    th.add_argument("--days", type=int, default=90)
    lp = sub.add_parser("launch-plan")
    lp.add_argument("--title", required=True)
    lp.add_argument("--subtitle", default="")
    lp.add_argument("--category", default=None)
    lp.add_argument("--mp", default="US")
    lp.add_argument("--format", required=True, choices=["ebook", "paperback", "hardcover"])
    lp.add_argument("--list-price", type=float, required=True, dest="list_price")
    lp.add_argument("--launch-date", default=None, dest="launch_date",
                     help="YYYY-MM-DD; defaults to 14 days from today.")
    lp.add_argument("--page-count", type=int, default=None, dest="page_count")
    lp.add_argument("--ink", default="black", choices=["black", "color"], dest="ink_type")
    lp.add_argument("--color-tier", default=None, choices=["premium", "standard"], dest="color_tier")
    lp.add_argument("--trim", default="regular", choices=["regular", "large"], dest="trim_size")
    lp.add_argument("--royalty-option", default="70", choices=["70", "35"], dest="royalty_option")
    lp.add_argument("--expanded-distribution", action="store_true", dest="expanded_distribution")
    ae = sub.add_parser("ads-export")
    ae.add_argument("--keyword-report-id", required=True, dest="keyword_report_id")
    ae.add_argument("--campaign-name", default=None, dest="campaign_name")
    ae.add_argument("--daily-budget", type=float, required=True, dest="daily_budget")
    ae.add_argument("--sku", default=None, dest="sku_or_asin")
    ae.add_argument("--max-keywords", type=int, default=25, dest="max_keywords")
    ae.add_argument("--out", default=None)
    coa = sub.add_parser("create-owner-account")
    coa.add_argument("--email", required=True)
    coa.add_argument("--password", default=None,
                      help="Omit to be prompted (safer -- keeps it out of shell history).")
    args = parser.parse_args()
    if args.cmd == "init-db":
        init_db()
        print("Database ready.")
    elif args.cmd == "smoke":
        smoke(args.mp, args.q)
    elif args.cmd == "report":
        report(args.title, args.subtitle, args.mp, args.depth)
    elif args.cmd == "competitors":
        competitors(args.keyword, args.mp, args.depth)
    elif args.cmd == "categories":
        categories(args.title, args.subtitle, args.mp, args.depth)
    elif args.cmd == "niches":
        niches(args.ideas, args.mp, args.depth)
    elif args.cmd == "plan":
        plan(args.niche_report_id, args.idea_index, args.depth)
    elif args.cmd == "plan-demo":
        plan_demo(args.title, args.subtitle, args.mp, args.depth)
    elif args.cmd == "price":
        price(args.format, args.mp, args.list_price, args.page_count, args.ink_type, args.color_tier,
              args.trim_size, args.royalty_option, args.expanded_distribution, args.niche_report_id,
              args.idea_index)
    elif args.cmd == "titles":
        titles(args.keyword_report_id, args.max_candidates)
    elif args.cmd == "titles-demo":
        titles_demo(args.title, args.subtitle, args.mp, args.depth, args.max_candidates)
    elif args.cmd == "listings":
        listings(args.keyword_report_id, args.title_build_id, args.category_report_id, args.copy_mode,
                  args.max_bullets)
    elif args.cmd == "listings-demo":
        listings_demo(args.title, args.subtitle, args.mp, args.depth, args.copy_mode, args.max_bullets)
    elif args.cmd == "compliance":
        compliance(args.listing_build_id, args.raw_text)
    elif args.cmd == "compliance-demo":
        compliance_demo(args.title, args.subtitle, args.mp, args.depth)
    elif args.cmd == "track-add":
        track_add(args.asin, args.mp, args.label, args.keywords)
    elif args.cmd == "track-remove":
        track_remove(args.asin, args.mp)
    elif args.cmd == "track-keywords":
        track_keywords(args.asin, args.mp, args.keywords)
    elif args.cmd == "track-list":
        track_list(args.mp)
    elif args.cmd == "track-run":
        track_run(args.asin, args.mp)
    elif args.cmd == "track-history":
        track_history(args.asin, args.mp, args.keyword, args.days)
    elif args.cmd == "launch-plan":
        launch_plan(args.title, args.subtitle, args.category, args.mp, args.format, args.list_price,
                    args.launch_date, args.page_count, args.ink_type, args.color_tier, args.trim_size,
                    args.royalty_option, args.expanded_distribution)
    elif args.cmd == "ads-export":
        ads_export(args.keyword_report_id, args.campaign_name, args.daily_budget, args.sku_or_asin,
                   args.max_keywords, args.out)
    elif args.cmd == "create-owner-account":
        create_owner_account(args.email, args.password)


if __name__ == "__main__":
    main()
