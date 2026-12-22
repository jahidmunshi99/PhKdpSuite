# Features

Reference for what each tool computes. CLI flags: `docs/cli-reference.md`. API routes:
`docs/api-reference.md`. "Depth" (quick/deep) applies to every Amazon-scraping feature below;
quick is faster and far more reliable against Amazon's anti-bot blocking, deep gets more data when
it succeeds (see `docs/status.md` for the real-world reliability difference).

## Keyword Research

Input: title + subtitle, marketplace, depth. Output:

- **7 KDP backend-keyword boxes**, ready to paste (≤50 chars each, no repeated words, no title
  words, no store names/sales claims, no competitor author names)
- **Scored keywords**: KOS (Keyword Opportunity Score, 0–100), demand, relevance, competition,
  estimated daily sales of the top-ranking books, median reviews, median price, total results
- **More relevant searches** Amazon suggested but that didn't get fully scored

Relevance scoring uses the local embedding model (see `docs/architecture.md`). Sales estimates use
a provisional `sales = 100000 * BSR^-1.0` curve (`app/keywords/scoring.py`) — not yet calibrated
against real sales data; see `docs/status.md` backlog.

| Depth | Seeds | Suggestion lookups | Keywords scored (target) | Typical time |
| --- | --- | --- | --- | --- |
| Quick | 5 | 135 | 15 | ~7 min |
| Deep | 8 | 312 | 30 | ~15 min |

## Competitor Analyzer

Input: a keyword or niche phrase. Output: the books currently ranking for it (title, authors,
publisher — flagged if large, format, price, pages, pub date, rating, reviews, BSR, estimated daily
sales), a summary (median price/reviews, big-publisher share, how many are new in the last 6
months), and an overall **entry barrier** (low/medium/high).

## Category Finder

Input: title + subtitle, depth. Output: candidate Amazon sub-categories ranked by **opportunity**
— how many real competitors already rank there (**fit**) and how many of that category's
top-ranked books still have few reviews (room to break in). KDP lets an author pick 3 categories
per format directly in the dashboard (no BISAC codes needed) — pick at least one that honestly fits
the book, plus one with real opportunity.

**Known, repeatedly-confirmed pattern: "quick" depth badly undersells real category opportunity.**
Every quick-depth scan run on this project so far (book 1 and book 2) has come back with
competitiveness pegged near 1.00 and opportunity near 0.00–0.15 across the board. A "deep" rerun on
the same book 1 idea found a genuinely low-competition subcategory (0.30–0.35 opportunity) that
"quick" had completely missed. Treat a "quick" Category Finder result as a lower bound, not the
final answer, before ruling an idea out — see `docs/status.md` for the real numbers from both
books.

## Niche Finder

Input: up to 5 book ideas (title + subtitle each), marketplace, depth. Runs a Keyword Research pass
and a Competitor Analyzer pass per idea, then computes one 0–100 **Success Score** per idea so they
can be ranked against each other:

- 45% — average KOS of the idea's top 5 keywords
- 35% — inverse of the Competitor Analyzer's competition score
- 20% — the Competitor Analyzer's sales score
- nudged by entry barrier: low +5, medium +0, high −10

Category Finder is deliberately *not* run inside Niche Finder (it adds ~10–12 min/idea on its own)
— run it separately afterward on whichever idea(s) get shortlisted. A failure on one idea (Amazon
blocking) does not stop the others; that idea is shown with its own error.

| Depth | Per idea | 3 ideas | 5 ideas |
| --- | --- | --- | --- |
| Quick | ~9 min | ~27 min | ~45 min |
| Deep | ~18 min | ~54 min | ~90 min |

**Reality check:** across every real run of this feature so far, 0–2 of 5 ideas typically come back
fully usable; the rest fail outright or return thin/partial data under Amazon's blocking. See
`docs/status.md` for the exact history.

## Book Planner

Input: a finished Niche Finder report + which idea (by index). Reuses that idea's already-computed
Keyword Research/Competitor Analyzer numbers (no extra Amazon calls for those), runs a fresh
Category Finder pass just for that idea, and combines everything into:

- A plain-language recommendation (Strong/Moderate/Weak, adjusted for entry barrier)
- The idea's Success Score, seed keyword, top keywords
- The competitive landscape summary
- Up to 3 recommended categories
- A "copy as text" rendering for pasting into a doc or into KDP

Takes about as long as Category Finder alone (2–4 min), since the rest is reused, not refetched.

## Pricing Calculator

Pure KDP royalty math — no Amazon lookup, so it's instant. All three formats:

- **eBook** (US/UK/CA/AU/IN): 70%/35% royalty option, correct per-marketplace price bands and
  delivery-cost-per-MB for the 70% option.
- **Paperback** (US/UK/CA/AU — not IN, Amazon.in has no print distribution): black ink / premium
  color / standard color (standard not on AU), 50%/60% tiers with each marketplace's exact
  threshold, optional Expanded Distribution (flat 40%, US/UK only).
- **Hardcover** (US/UK only — Amazon doesn't publish hardcover printing-cost tables for CA/AU;
  CA hardcover actually sells through the .com listing, not .ca). Re-check KDP's pages periodically
  in case this changes.

Reports minimum list price (where royalty first covers printing cost), KDP's maximum, and flags a
price outside either. Optional: link a finished Niche Finder report (+ idea index) or a standalone
Competitor Analyzer report to compare against that niche's median competitor price.

All royalty/printing-cost tables live in `app/pricing/rules.py` as plain data, with KDP help-page
source topics in the docstring — Amazon does change these (most recently: paperback/hardcover
50/60% tiers on 10 June 2025, eBook 70% band widened to $12.99 on 7 July 2026). Re-check against
KDP's own pages if a number ever looks wrong. **Not modeled:** VAT (list price is treated as
VAT-exclusive, matching how KDP itself quotes royalty — a UK/EU payout can differ slightly); the
35% option's minimum-price-by-file-size tiers (simplified to one minimum per marketplace, flagged
in a warning).

## Title Builder

Input: a finished Keyword Research report (reused, no fresh fetch). Rule-based, no AI/LLM — fixed
KDP title patterns ("{kw} for Beginners", "The Complete Guide to {kw}", etc.) combined with the
report's strongest multi-word keyword phrases, each checked against a KDP title/subtitle policy
pass (200-char combined limit, no HTML, no sales-rank/promotional claims, no placeholder text,
flags keyword-stuffing).

Two safeguards built from real scraped-data bugs:
- **Author-name filter** — a heuristic (~150 common first names + "is the next word a plausible
  surname" check) strips any scraped "keyword" that's actually a competing author's name before it
  can drive a generated title.
- **Duplicate-word guard** — skips a template if its own wording would stack a word already in the
  keyword itself (e.g. keyword "...handbook" + template "The {kw} Handbook").

**Known limitation, stated in every result:** can't catch unauthorized references to other
authors/titles, trademark references, or false authorship claims (no way to verify those
automatically) — always do a quick manual read before publishing.

## Listing Builder

Input: a finished Keyword Research report (required), optionally a Title Builder result and/or a
Category Finder report. Produces a full listing draft: bullet points + description (rule-based
templates against the scored keywords; an "AI-assisted" copy mode exists in the UI but is
intentionally unwired — no AI provider configured, picking it returns a clear error rather than
faking a result), up to 7 backend search keywords (ranked by *least* overlap with
title/subtitle/category words — zero-overlap keywords win when they exist, but the picker doesn't
refuse all overlap outright, since a narrow/tightly-themed book may have none), and up to 3
categories pulled straight from the linked Category Finder report.

Every generated field is checked against KDP's listing-metadata policy
(`app/listings/compliance.py`): description (4,000-char limit, only KDP's supported HTML tags, no
URLs/emails/phones, no review/promotional/time-sensitive language, no emoji); backend keywords
(50 chars/field, no overlap with title/subtitle/category, no sales-rank claims, no Amazon program
names, no quotes). **Known limitation:** can't catch misspellings or unauthorized trademark use —
always a quick manual read before publishing.

## Compliance Checker

Standalone content-policy pass. Two entry points: an already-finished Listing Builder result
(checks title/subtitle, description, backend keywords, categories all together), or raw pasted text
(quick one-off check as a description/title-style field). Reuses Listing Builder's own rule
functions (`app/listings/compliance.py` via `app/compliance/aggregator.py`) rather than duplicating
them, so a rule fixed once is fixed everywhere. Same known limitation as the other two: misspellings
and trademark use aren't machine-checkable.

## Rank Tracker

The one *ongoing* feature — not a one-shot report. Add a book (ASIN + marketplace, optional label,
up to 20 tracked keywords) to a watchlist; it then collects, once a day (and on demand via
`track-run`), that book's BSR/price/reviews plus its search-results position for each tracked
keyword. This is how a listing rewrite, a new category, or an ad campaign's actual effect gets
measured instead of guessed at.

- Soft-delete (`active` flag) — removing a book keeps its history.
- `RANK_TRACKER_KEYWORD_DAILY_LIMIT` (default 150) caps total keyword checks/day across the whole
  watchlist; a book whose keywords don't all fit today rolls the rest to tomorrow (recorded in that
  run's result, not silently dropped).
- Daily job runs at 21:00 UTC (see `docs/architecture.md`); `track-run` / `POST
  /api/tracked-books/{asin}/run` forces an immediate manual pass.

## Launch Planner

Input: just title/subtitle/category/format/price (+ launch date, royalty option, print-only
fields) — **no confirmed niche or finished Keyword Research report needed**, so it's usable at any
stage. Produces, together:

- A day-by-day checklist, D-14 through Day 30, referencing this project's own other tools
  (Keyword/Title/Listing/Category/Compliance, Rank Tracker, Ads Export) at the point you'd actually
  use each one.
- A pricing/promo schedule, reusing the real Pricing Calculator math: ebooks get a 20% launch-week
  discount for the first 14 days (floored at the format's minimum viable price, never below it),
  then standard price; print formats get no discount window (discounting print usually erodes
  royalty faster than it's worth).

## Ads export

Input: a finished Keyword Research report, campaign name (optional), daily budget, optional
SKU/ASIN, max keywords (default 25). Builds a ready-to-upload Amazon Ads Sponsored Products
"Create" bulksheet CSV — no AI, no live Ads API call (none set up for this project). Selects
top-scoring keywords (by KOS, excludes zero-score), suggests a starting bid per keyword from KOS +
competition, applies a match-type multiplier (Exact 1.0 / Phrase 0.85 / Broad 0.7), writes
Campaign + Ad Group + (optional) Product Ad + Keyword rows.

**Before uploading: download your account's current bulksheet template and compare headers.**
Amazon periodically adds optional columns (a mid-2026 "Off-Amazon ad serving" column was seen in
research); no single authoritative current column list exists in public docs, so this was
synthesized from multiple third-party guides.
