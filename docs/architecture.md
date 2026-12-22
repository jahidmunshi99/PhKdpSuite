# Architecture

## Stack

| Service | Image / runtime | Role |
| --- | --- | --- |
| `api` | Python 3.12, FastAPI, Uvicorn (built from `backend/Dockerfile`) | REST API + serves the single-page UI at `/` |
| `worker` | same image, Celery worker, `--concurrency=1` | Runs every Amazon-scraping job (one at a time, on purpose — see below) |
| `beat` | same image, Celery beat | Schedules the two daily jobs (BSR snapshot, Rank Tracker) |
| `db` | `timescale/timescaledb:latest-pg16` | Postgres + TimescaleDB hypertables for time-series data (BSR history, keyword-rank history) |
| `redis` | `redis:7-alpine` | Celery broker/result backend + response cache |

All four app containers build from the same `backend/` image; only the `command:` differs. `init-db`
runs automatically every time the `api` container starts (`app.cli init-db` in its `command:`), so
schema migrations are just "rebuild and restart" — there is no separate Alembic migration step yet.

The worker runs with `--concurrency=1` deliberately: everything that touches Amazon goes through one
process, one request at a time, so pacing (below) is actually enforced rather than raced across
parallel workers.

## Data engine (`app/services.py`, `app/scraper/`)

The foundation every other feature is built on. Four operations, each going through the same client
and cache:

| Operation | What it returns |
| --- | --- |
| `autocomplete(q, mp)` | Real Amazon book-search suggestions for a prefix, with position |
| `search(q, mp)` | First results page: total results, ASIN, price, rating, reviews, sponsored flag, position |
| `product(asin, mp)` | Title, author, format, publisher, pub date, pages, price, rating, reviews, BSR, category ranks |
| `history(asin, mp)` | The book's own `BookSnapshot` history (BSR/price/reviews over time) |

Supported marketplaces: US, UK, CA, AU, IN (`app/marketplaces.py`).

Cache TTLs (Redis): autocomplete 7 days, search 3 days, product 1 day — a repeated lookup within that
window never re-hits Amazon.

Parsing lives in `app/scraper/parsers.py` — CSS selectors for Amazon's search/product HTML, at the top
of the file so they're easy to find and fix when Amazon changes its markup. `python -m app.cli smoke`
is the fastest way to check whether the current selectors still work.

## Scraper pacing & `CircuitBreaker` (`app/scraper/http.py`)

Amazon periodically throttles or soft-blocks a scraping IP (a 200 response with no CAPTCHA marker but
also no parseable results). Two layers handle this:

1. **Base pacing** — every request waits `MIN_REQUEST_INTERVAL` + random jitter up to
   `MAX_REQUEST_JITTER` seconds since the last one, and honors Amazon's own `Retry-After` header when
   present. A single bounded retry (max 2 attempts) backs off by `ERROR_BACKOFF` (plain errors) or
   `BLOCK_BACKOFF` (a detected soft-block) seconds.
2. **`CircuitBreaker`** — a session-wide escalating cooldown that activates *after* a block is
   detected: every request (even to a different keyword/ASIN) then waits out a cooldown before
   trying again, instead of immediately hammering the next page. Starts at `CIRCUIT_INITIAL_COOLDOWN`
   seconds, doubles with each further block (capped at `CIRCUIT_MAX_COOLDOWN`), and resets to zero
   after one clean fetch. This exists because the original bug was: no pause after a block meant the
   very next request kept the block alive indefinitely.

All of the above are tunable via `.env` (see `.env.example`) without touching code.

**Even with this fix, Amazon's blocking is real and ongoing** — see `docs/status.md` for the current,
frequently-poor success rate on 2nd-book research as of this writing. Retrying after a wait (minutes to
days) is still the only mitigation; there is no guaranteed fix.

## Report types & the async job pattern

Most features follow the same shape: a `POST` creates a row with `status="queued"`, a Celery task
picks it up, writes `status="running"` then `status="done"` (or `"failed"`) plus a JSON `result`
column, and the UI/CLI polls `GET .../{id}` until it's done. Features that don't need a fresh Amazon
fetch (Pricing Calculator, Title/Listing Builder, Compliance Checker reusing an existing listing,
Launch Planner, Ads export) skip the queue entirely — the row is created with `status="done"`
already, since nothing needs to run in the background.

See `docs/features.md` for what each report type actually computes, and `docs/cli-reference.md` /
`docs/api-reference.md` for how to drive them.

## Scheduled jobs (`beat`)

| Job | Time (UTC) | What it does |
| --- | --- | --- |
| `daily-bsr-snapshot` | 20:17 | Refreshes BSR/price/reviews for every book seen in search in the last 30 days, up to `SNAPSHOT_DAILY_LIMIT` |
| `daily-rank-tracking` | 21:00 | Refreshes every book on the Rank Tracker watchlist (BSR/price/reviews + each tracked keyword's search position), up to `RANK_TRACKER_KEYWORD_DAILY_LIMIT` keyword checks total |

Deliberately staggered (43 minutes apart) so the two jobs don't compete for the same Amazon connection
at once.

## Frontend

A single static page, `backend/app/static/index.html`, served by FastAPI at `/`. One tab per feature
(Keyword Research, Competitor Analyzer, Category Finder, Niche Finder, Book Planner, Pricing
Calculator, Title Builder, Listing Builder, Compliance Checker, Rank Tracker, Launch Planner, Ads
Export). No build step, no framework — plain HTML/CSS/JS, calling the same `/api` endpoints the CLI
and any future client would use. Every tab is a true DOM sibling of the others (a past bug nested one
tab inside another via a missing closing `</div>` — see `docs/status.md` history if curious).

## No AI in the core pipeline, by design

Every report type above is rule-based: template substitution, scoring formulas, and policy-rule
functions — no LLM call anywhere in the request path. The one exception is Keyword Research's
relevance scoring, which uses a small local embedding model (`BAAI/bge-small-en-v1.5`, ~130 MB,
downloaded once and cached) to rank how relevant a candidate keyword is to the book's title/subtitle —
this runs locally, not as an API call, and is the only ML of any kind in the system. Listing Builder's
UI has an "AI-assisted" copy-mode option, left intentionally unwired (returns a clear error) until an
AI provider/API key is set up for this project — this was a deliberate choice to keep the core,
revenue-driving features token-efficient and deterministic.
