# Proghive KDP Suite

A premium Amazon KDP keyword-research and author-success toolkit, built for
[Proghive Publishing](https://proghive.com). Give it a book's title and subtitle and it researches
keywords, competitors, categories, and whole niches directly from live Amazon data — then builds a
compliant listing, a pricing plan, a launch checklist, and an Ads bulksheet from the result. No AI
calls in the core pipeline — see [`docs/architecture.md`](docs/architecture.md) for why and what
the one exception is.

## What it does

- **Keyword Research** — scored keywords (KOS, demand, relevance, competition, estimated sales),
  7 ready-to-paste KDP backend-keyword boxes
- **Competitor Analyzer** — who's currently ranking for a keyword/niche, and how hard it'd be to
  compete
- **Category Finder** — which Amazon sub-categories have real room for a new book
- **Niche Finder** — rank up to 5 book ideas against each other by a single Success Score
- **Book Planner** — turn one shortlisted idea into a full plan
- **Pricing Calculator** — exact KDP royalty math for ebook/paperback/hardcover
- **Title Builder / Listing Builder** — generate a compliant title, description, bullets, backend
  keywords, and categories from already-researched data
- **Compliance Checker** — check any listing (or raw text) against KDP's actual content policy
- **Rank Tracker** — ongoing BSR/price/review and keyword-position history for your own books
- **Launch Planner** — a day-by-day launch checklist + pricing schedule
- **Ads export** — a ready-to-upload Amazon Ads Sponsored Products bulksheet

Full detail on each: [`docs/features.md`](docs/features.md).

## Quick start

```powershell
Copy-Item .env.example .env     # then set ADMIN_API_KEY inside it
docker compose up -d --build
```
Open <http://localhost:8000>, paste your API key once, start researching. Full setup, update, and
troubleshooting instructions: [`docs/setup.md`](docs/setup.md).

## Documentation

| File | What's in it |
| --- | --- |
| [`docs/setup.md`](docs/setup.md) | Install, run, update, test, troubleshoot |
| [`docs/features.md`](docs/features.md) | What every tool computes, and its known limitations |
| [`docs/architecture.md`](docs/architecture.md) | Stack, services, scraper pacing, data model |
| [`docs/cli-reference.md`](docs/cli-reference.md) | Every CLI command and flag |
| [`docs/api-reference.md`](docs/api-reference.md) | Every API route |
| [`docs/status.md`](docs/status.md) | **Read this first when resuming work** — current build status, open items, and exactly where each in-progress book stands |

## Stack

FastAPI + Celery + Postgres/TimescaleDB + Redis, fully Dockerized. See
[`docs/architecture.md`](docs/architecture.md) for the full picture.

## License

MIT — see [`LICENSE`](LICENSE). (Currently public for development convenience; will move to a
private repository once the toolkit is production-ready for Proghive's own use.)
