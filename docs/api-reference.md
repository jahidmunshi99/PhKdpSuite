# API reference

Interactive docs (Swagger UI): `http://localhost:8000/docs`.

Every `/api/*` route requires the header `X-API-Key: <your ADMIN_API_KEY>` (set in `.env`).
`/health` and `/` do not.

```powershell
$h = @{ "X-API-Key" = "your-key" }
Invoke-RestMethod "http://localhost:8000/api/autocomplete?q=keto&mp=US" -Headers $h
```

## Data engine

| Method | Path | Notes |
| --- | --- | --- |
| GET | `/health` | No key needed. `{"status": "ok"}` |
| GET | `/api/marketplaces` | List of supported marketplaces |
| GET | `/api/autocomplete` | `?q=&mp=` |
| GET | `/api/search` | `?q=&mp=` |
| GET | `/api/product/{asin}` | `?mp=` |
| GET | `/api/product/{asin}/history` | `?mp=` |
| GET | `/api/monitor/block-rate` | Recent request/block stats |

## Report types

Every report type below follows the same three-route pattern: `POST` to create (returns
`status: "queued"` or `"done"` immediately for synchronous ones — see `docs/architecture.md`),
`GET` (list) to browse recent ones, `GET /{id}` to poll/read one.

| Feature | Create | List | Read one |
| --- | --- | --- | --- |
| Keyword Research | `POST /api/keyword-reports` | `GET /api/keyword-reports` | `GET /api/keyword-reports/{report_id}` |
| Competitor Analyzer | `POST /api/competitor-reports` | `GET /api/competitor-reports` | `GET /api/competitor-reports/{report_id}` |
| Category Finder | `POST /api/category-reports` | `GET /api/category-reports` | `GET /api/category-reports/{report_id}` |
| Niche Finder | `POST /api/niche-reports` | `GET /api/niche-reports` | `GET /api/niche-reports/{report_id}` |
| Book Planner | `POST /api/plan-reports` | `GET /api/plan-reports` | `GET /api/plan-reports/{report_id}` |
| Pricing Calculator | `POST /api/pricing` (synchronous) | `GET /api/pricing` | `GET /api/pricing/{calc_id}` |
| Title Builder | `POST /api/titles` (synchronous) | `GET /api/titles` | `GET /api/titles/{build_id}` |
| Listing Builder | `POST /api/listings` (synchronous) | `GET /api/listings` | `GET /api/listings/{build_id}` |
| Compliance Checker | `POST /api/compliance` (synchronous) | `GET /api/compliance` | `GET /api/compliance/{check_id}` |
| Launch Planner | `POST /api/launch-plans` (synchronous) | `GET /api/launch-plans` | `GET /api/launch-plans/{plan_id}` |
| Ads export | `POST /api/ads-exports` (synchronous) | `GET /api/ads-exports` | `GET /api/ads-exports/{export_id}` — also `GET /api/ads-exports/{export_id}/csv` for a direct CSV download (`Content-Disposition: attachment`) |

Request bodies mirror the CLI flags in `docs/cli-reference.md` (e.g. `POST /api/keyword-reports`
takes `{"title": ..., "subtitle": ..., "mp": ..., "depth": ...}`) — see `/docs` for the exact
schema of each, generated live from the FastAPI models.

## Rank Tracker (the one stateful/ongoing feature)

| Method | Path | Notes |
| --- | --- | --- |
| POST | `/api/tracked-books` | Add a book to the watchlist |
| GET | `/api/tracked-books` | List the watchlist |
| DELETE | `/api/tracked-books/{asin}` | Soft-remove (history kept) |
| PUT | `/api/tracked-books/{asin}/keywords` | Replace the tracked keyword list |
| POST | `/api/tracked-books/{asin}/run` | Force an immediate manual tracking pass |
| GET | `/api/tracked-books/{asin}/history` | BSR/price/review + per-keyword rank history |
