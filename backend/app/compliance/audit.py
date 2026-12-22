"""Aggregates every KDP compliance check for a book into one audit. Doesn't re-implement any
check -- it collects what Title Builder/Listing Builder already computed (title, description,
backend keywords, categories) and runs the broader content-policy checks
(app.compliance.content_policy) across the combined text, or runs just the content-policy
check against raw pasted text for an ad-hoc check with no report required.
"""
from app.compliance import content_policy
from app.titles import compliance as title_compliance


def _dedupe(items: list[str]) -> list[str]:
    return list(dict.fromkeys(items))


def build_from_listing_build(listing_result: dict) -> dict:
    """listing_result is a ListingBuild.result dict (see app.listings.pipeline.generate)."""
    sections = []

    title = listing_result.get("title", "")
    subtitle = listing_result.get("subtitle", "")
    title_check = title_compliance.check(title, subtitle)
    sections.append({
        "section": "Title & subtitle", "passed": title_check["passed"],
        "violations": title_check["violations"], "warnings": title_check["warnings"],
    })

    desc_check = listing_result.get("description_compliance") or {}
    sections.append({
        "section": "Description", "passed": bool(desc_check.get("passed")),
        "violations": desc_check.get("violations", []), "warnings": desc_check.get("warnings", []),
    })

    backend_keywords = listing_result.get("backend_keywords") or []
    bk_violations, bk_warnings, bk_passed = [], [], True
    for k in backend_keywords:
        comp = k.get("compliance") or {}
        if not comp.get("passed"):
            bk_passed = False
        bk_violations.extend(comp.get("violations", []))
        bk_warnings.extend(comp.get("warnings", []))
    sections.append({
        "section": f"Backend search keywords ({len(backend_keywords)}/7)", "passed": bk_passed,
        "violations": bk_violations, "warnings": _dedupe(bk_warnings),
    })

    categories = listing_result.get("categories") or []
    sections.append({
        "section": f"Categories ({len(categories)})", "passed": True, "violations": [],
        "warnings": [] if categories else
        ["No categories linked -- run Category Finder and link its report here for a full check."],
    })

    combined_text = " ".join(p for p in (
        [title, subtitle, listing_result.get("description_html", "")]
        + list(listing_result.get("bullet_points") or [])
        + [k.get("keyword", "") for k in backend_keywords]
    ) if p)
    policy = content_policy.check(combined_text, copy_mode=listing_result.get("copy_mode"))
    sections.append({
        "section": "Content policy", "passed": len(policy["flags"]) == 0,
        "violations": policy["flags"], "warnings": policy["notices"],
    })

    return {"sections": sections, "passed": all(s["passed"] for s in sections)}


def build_from_text(raw_text: str) -> dict:
    policy = content_policy.check(raw_text)
    section = {
        "section": "Content policy", "passed": len(policy["flags"]) == 0,
        "violations": policy["flags"], "warnings": policy["notices"],
    }
    return {"sections": [section], "passed": section["passed"]}


def generate(listing_result: dict | None = None, raw_text: str | None = None) -> dict:
    if listing_result is not None:
        return build_from_listing_build(listing_result)
    if raw_text is not None:
        text = (raw_text or "").strip()
        if not text:
            raise ValueError("Paste some text to check, or pick a finished Listing Builder result instead.")
        return build_from_text(text)
    raise ValueError("Pick a finished Listing Builder result, or paste text to check.")
