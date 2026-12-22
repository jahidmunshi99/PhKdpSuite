# CLI reference

Run every command inside the `api` container:

```powershell
docker compose exec api python -m app.cli <command> [flags]
```

(Or from the Docker Desktop "Debug" console attached to the `api` container, without the
`docker compose exec api` prefix.)

What each command maps to, feature-wise, is in `docs/features.md`. `--mp` is the marketplace
(`US`/`UK`/`CA`/`AU`/`IN`, default `US`). `--depth` is `quick` or `deep` (default `quick`).

## Setup / diagnostics

| Command | Flags | What it does |
| --- | --- | --- |
| `init-db` | — | Creates/updates the DB schema. Runs automatically on container start. |
| `smoke` | `--mp`, `--q` | One live Amazon fetch (autocomplete → search → one product), prints `RESULT: PASS` or which selector broke. |

## Keyword Research, Competitor Analyzer, Category Finder

| Command | Flags |
| --- | --- |
| `report` | `--title` (required), `--subtitle`, `--mp`, `--depth` |
| `competitors` | `--keyword` (required), `--mp`, `--depth` |
| `categories` | `--title` (required), `--subtitle`, `--mp`, `--depth` |

## Niche Finder & Book Planner

```
niches --idea "Title::Subtitle" [--idea "Title2::Subtitle2" ...] --mp US --depth quick
```
`--idea` is repeatable (up to 5), format `Title::Subtitle` (subtitle optional after `::`).

| Command | Flags |
| --- | --- |
| `plan` | `--niche-report-id` (required), `--idea-index` (default 0), `--depth` |
| `plan-demo` | `--title` (required), `--subtitle`, `--mp`, `--depth` — runs Book Planner's own logic from scratch, without a Niche Finder report (for quick demos/tests) |

## Pricing Calculator

```
price --format {ebook,paperback,hardcover} --list-price PRICE --mp US --royalty-option {70,35}
      [--page-count N] [--ink {black,color}] [--color-tier {premium,standard}]
      [--trim {regular,large}] [--expanded-distribution]
      [--niche-report-id ID] [--idea-index N]
```

## Title Builder & Listing Builder

| Command | Flags |
| --- | --- |
| `titles` | `--keyword-report-id` (required), `--max-candidates` (default 10) |
| `titles-demo` | `--title` (required), `--subtitle`, `--mp`, `--depth`, `--max-candidates` — runs Keyword Research + Title Builder in one shot |
| `listings` | `--keyword-report-id` (required), `--title-build-id`, `--category-report-id`, `--copy-mode {rule_based,ai_assisted}` (default `rule_based` — `ai_assisted` returns a clear error, not wired up), `--max-bullets` (default 5) |
| `listings-demo` | `--title` (required), `--subtitle`, `--mp`, `--depth`, `--copy-mode`, `--max-bullets` — Keyword Research + Listing Builder in one shot |

## Compliance Checker

| Command | Flags |
| --- | --- |
| `compliance` | `--listing-build-id` or `--text` (one of the two) |
| `compliance-demo` | `--title` (required), `--subtitle`, `--mp`, `--depth` — full demo pipeline through to a compliance check |

## Rank Tracker

| Command | Flags |
| --- | --- |
| `track-add` | `--asin` (required), `--mp`, `--label`, `--keyword` (repeatable) |
| `track-remove` | `--asin` (required), `--mp` |
| `track-keywords` | `--asin` (required), `--mp`, `--keyword` (repeatable, required) — **replaces** the tracked keyword list |
| `track-list` | `--mp` (optional filter) |
| `track-run` | `--asin` (required), `--mp` — forces an immediate manual tracking pass |
| `track-history` | `--asin` (required), `--mp`, `--keyword` (optional filter), `--days` (default 90) |

## Launch Planner

```
launch-plan --title TITLE --format {ebook,paperback,hardcover} --list-price PRICE --mp US
            [--subtitle SUB] [--category CAT] [--launch-date YYYY-MM-DD]
            [--page-count N] [--ink {black,color}] [--color-tier {premium,standard}]
            [--trim {regular,large}] [--royalty-option {70,35}] [--expanded-distribution]
```

## Ads export

```
ads-export --keyword-report-id ID --daily-budget AMOUNT
           [--campaign-name NAME] [--sku SKU_OR_ASIN] [--max-keywords N] [--out PATH]
```
Writes the bulksheet CSV to `--out` (default `ads-export.csv`) inside the container — copy it out
with `docker compose cp api:/app/ads-export.csv .` or use the `/api/ads-exports/{id}/csv` endpoint
instead, which downloads it directly.

## Tests

```powershell
docker compose exec api python -m pytest -q
```
