# Setup

## Requirements

- Docker Desktop (Windows, macOS, or Linux)
- That's it — Python, Postgres, and Redis all run inside containers; nothing else to install.

## First-time setup

1. Open **Docker Desktop** and wait until it says *Engine running*.
2. Open a terminal (PowerShell on Windows) in the project folder.
3. Create your settings file:
   ```powershell
   Copy-Item .env.example .env        # Windows / PowerShell
   # cp .env.example .env             # macOS / Linux
   ```
   Open `.env` and set `ADMIN_API_KEY` to a long random string — every `/api` call needs it.
4. Start everything:
   ```powershell
   docker compose up -d --build
   ```
5. Confirm it's healthy: open <http://localhost:8000/health> — should show `{"status":"ok"}`.
6. Open <http://localhost:8000>, paste your `ADMIN_API_KEY` into the page once, and start using the
   tabs.

## Everyday use

```powershell
docker compose up -d          # start (no rebuild needed unless code changed)
docker compose down           # stop (keeps all data — DB, cache, downloaded model)
docker compose up -d --build  # rebuild after pulling code changes (see below)
```

## Updating to a newer version

```powershell
git pull
docker compose up -d --build
```
`--build` matters — without it, the containers keep running the old image even after `git pull`
brings in new code.

## Verify the scraper still works

Amazon's HTML changes occasionally, which can break the CSS selectors in
`backend/app/scraper/parsers.py`:

```powershell
docker compose exec api python -m app.cli smoke --mp US --q "gardening for beginners"
```
Prints `RESULT: PASS`, or which fields came back empty so the matching selector can be fixed.

## Run the test suite

```powershell
docker compose exec api python -m pytest -q
```

## Using the API directly

See `docs/api-reference.md`. Interactive docs at <http://localhost:8000/docs>.

## Troubleshooting

- **Containers won't start / port already in use** — something else on the machine is using
  8000, 5432, or 6379. Stop it, or edit the `ports:` lines in `docker-compose.yml`.
- **A Docker Debug / Exec console command seems stuck** — scraping jobs (Niche Finder especially)
  can legitimately take tens of minutes under Amazon's circuit-breaker cooldown (see
  `docs/architecture.md`). Check whether the process is actually still alive before assuming it
  hung:
  ```sh
  for p in /proc/[0-9]*; do grep -qa <keyword> $p/cmdline 2>/dev/null && echo $p; done
  ```
- **A report comes back with 0 keywords/books and a "Amazon slowed us down" warning** — this is a
  real anti-bot block, not a bug. Wait and retry (minutes to days, depending on how persistent the
  block is — see `docs/status.md` for the real pattern observed on this project). It is not
  something a code change can reliably fix.
