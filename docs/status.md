# Current status

Last updated: 2026-12-23. Read this file first when resuming work — it's the fast, current
picture; `docs/features.md` and `docs/architecture.md` are the stable reference, this file is the
changing one. `docs/ui-ux-design.md` covers the frontend design decisions (style, screens, theme).

## AI integration (2026-12-23) — live, not a placeholder anymore

Title Builder and Listing Builder now have a genuine, working "AI-assisted" copy mode alongside
the original "Rule-based" mode (a per-request toggle in each screen, not a separate screen),
backed by OpenAI, Anthropic Claude, or a local Ollama server — the user's choice, configured once
in **Settings → AI integration**.

- **Backend** (`backend/app/ai/`): `client.py` is a provider-agnostic `httpx` wrapper
  (`generate_text()` / `test_connection()`) with UI-safe error messages for missing keys, bad
  keys, rate limits, and network/connection failures. `settings_store.py` reads/writes a
  single-row `ai_settings` DB table; `get_public()` (safe for the API) never returns the raw key,
  only whether one is set — `get_secret()` (internal only) does, and is never returned through a
  response model.
  - `titles_pipeline.generate(...)` and `listings_pipeline.generate(...)` both take a
    `copy_mode: "rule_based" | "ai_assisted"` and, for AI mode, an `ai_config` dict. **Every
    AI-written title/subtitle/bullet/description still passes through the exact same KDP
    compliance checks as rule-based output** — the AI is never trusted to know KDP's policy
    itself, only to write the prose.
  - Three new routes: `GET/PUT /api/ai-settings`, `POST /api/ai-settings/test`. `AIError` (a
    configured provider failing at request time — bad key, rate limit, network) maps to HTTP 502;
    "not configured yet" is a plain `ValueError` → 400, same as any other bad input.
  - 20 new backend tests (`tests/test_ai.py`, plus additions to `tests/test_titles.py` /
    `tests/test_listings.py`), AI calls mocked (`monkeypatch` on `generate_text`/`httpx.post`) so
    no real network call happens in CI. **176/176 tests passing.**
- **Frontend**: Settings' AI-integration card is now a real form (provider select, write-only/
  masked API-key field with a "key set" indicator instead of showing the value, optional model
  field, conditional Ollama base-URL field, Save, Test connection, Remove saved key). Title
  Builder and Listing Builder each got a Rule-based/AI-assisted `SegmentedToggle`; both results
  show a "rule-based" / "AI-assisted" pill. `tsc --noEmit` and `eslint .` both clean.
- **Not testable in this sandbox**: no outbound network to OpenAI/Anthropic, and no local Ollama
  server here — the HTTP calls and the "Test connection" button can only be verified for real on
  Jahid's own machine, where he has real API keys ready (confirmed). Everything up to that network
  call (settings storage, routing, compliance re-check, UI states) is verified here.

## UI/UX — design done, frontend done (all 12 screens + Settings, real backend)

All 12 app screens designed in the chosen style ("Studio Grid": light, Archivo/IBM Plex, indigo
accent) as a Claude Design canvas artifact — see `docs/ui-ux-design.md`.

Real frontend (`frontend/`, Next.js 16 App Router) built 2026-12-23, all 12 screens wired to the
live backend API, no mockups or placeholders remaining in `lib/nav.ts`:

- Keyword Research, Competitor Analyzer, Category Finder, Niche Finder, Book Planner — async
  report pattern (create → poll → render), via the shared `useAsyncReport` hook.
- Pricing Calculator, Title Builder, Listing Builder, Compliance Checker, Launch Planner,
  Ads Export — synchronous resource pattern (create → render immediately), via `useSyncResource`.
  Ads Export also links to the backend's raw CSV download endpoint.
- Rank Tracker — its own watchlist CRUD UI (add/remove tracked ASIN, run a tracking pass,
  view BSR + keyword rank history), since its shape doesn't fit the other two patterns.

Server-side API-key proxy: a single catch-all route (`app/api/backend/[...path]/route.ts`)
forwards every `/api/backend/*` call to the FastAPI backend with the `X-API-Key` header added
server-side, so the key never reaches the browser; this replaced writing one dedicated route
handler per resource. One divergence from the original design mockup, by design: Book Planner's
real API returns a success-score/recommendation verdict, not the mockup's illustrative
"production plan" fields (page count, trim size) — those don't exist in the real backend response.

Verified clean with `tsc --noEmit` and `eslint .` after every batch. Run instructions in
`frontend/README.md`.

**Settings screen** also built (2026-12-23): default marketplace + scan-depth (saved to
`localStorage` via `lib/settings.ts`, read by every other screen's own marketplace/depth
picker on mount, still overridable per report), a live backend-connection status check, a now
fully-working AI-integration card (see "AI integration" section above), and an About card.

**Mobile layout** also built (2026-12-23): sidebar collapses into a hamburger-triggered slide-in
drawer below 768px (fixed top bar, backdrop, auto-closes on navigation); fixed-width grid tables
scroll horizontally instead of squeezing; stat tiles go 2-across. Verified with a 390×844
screenshot pass and a Playwright click-through. The AI integration (previously the only
genuinely open item on the frontend) is now live — see the "AI integration" section above.

A full dev-server smoke test (headless Chrome against all 13 routes, no live backend
reachable from this sandbox) confirmed every screen renders cleanly without a backend —
graceful empty/error states, no crashes — before this was handed back for a real test against
the live backend.

## Build status: all planned stages are built

Stages 0–5 are fully built, tested, and live-verified against real Amazon data:

- **Stage 0** — Data engine (autocomplete/search/product/history, cache, 5 marketplaces)
- **Stage 1** — Keyword Research
- **Stage 2** — Competitor Analyzer, Category Finder
- **Stage 3** — Niche Finder, Book Planner
- **Stage 4** — Pricing Calculator, Title Builder, Listing Builder, Compliance Checker
- **Stage 5** — Rank Tracker, Launch Planner, Ads export

179/179 unit tests passing as of the last full run. Core pipeline is rule-based by default; an
optional AI-assisted copy mode for Title Builder/Listing Builder was added 2026-12-23 (see the
"AI integration" section above) — see `docs/architecture.md`.

**Stage 6 (SaaS layer) — backend and frontend both done** (2026-12-23). Scoping/plan doc:
`docs/stage6-saas-plan.md`. What's shipped on the backend:

- `users` table (email/password + Google OAuth, nullable `password_hash`/`google_sub` so either
  path alone is enough), JWT sessions (`app/auth/security.py`), Google ID-token verification
  (`app/auth/google.py`), and `app/auth/service.py` for register/login/login-with-Google.
- `/api/auth/register`, `/api/auth/login`, `/api/auth/google`, `/api/auth/me`,
  `/api/auth/logout` — login/register/google set a `kdp_session` httpOnly cookie
  (`COOKIE_SECURE=false` in `.env` for local http:// dev).
- Every report/build/watchlist table (keyword reports, competitor/category/niche reports, plan
  reports, pricing calculations, title/listing builds, compliance checks, launch plans, ads
  exports, tracked books) now has a `user_id` and every corresponding route requires sign-in and
  is scoped to the caller's own rows (`Depends(require_user)`, 404 on another account's id).
  `AISettings` moved from one global row to one row per account, per Jahid's choice that each
  user brings their own API key.
- `require_key` (the `X-API-Key` header) is kept only on the shared market-data lookups
  (autocomplete/search/product/history/block-rate) that aren't anyone's own data.
- **Alembic is now wired up** (`backend/alembic/`), with two migrations: `8328e531982a`
  (baseline — the full pre-Stage-6 schema, for fresh/CI databases) and `5d6bae075ea5` (adds
  `users` + `user_id` on every table above + the `ai_settings` per-account change). Verified
  against a simulated copy of a populated pre-Stage-6 database: `alembic stamp 8328e531982a`
  then `alembic upgrade head` applies cleanly without touching existing rows (they land with
  `user_id = NULL`).
- **One-time setup step Jahid still needs to run on the real production database**, in order:
  1. `alembic stamp 8328e531982a` (marks the existing schema as already at the baseline —
     skips trying to re-create tables that already exist).
  2. `alembic upgrade head` (adds the `users` table + every `user_id` column/constraint).
  3. `python -m app.cli create-owner-account --email <you>` (creates the first "owner" account
     and attaches every pre-existing row, which is sitting with `user_id = NULL`, to it).
  Note: step 2 drops and recreates `ai_settings` (singleton → per-account), so **whoever had an
  AI provider/key configured before this migration will need to re-enter it** once signed in —
  nothing else is lost.
- Minimal admin-panel backend: `GET/PUT /api/admin/users`, gated by `require_admin`
  (owner/admin role only). `update_user()` refuses to demote or deactivate the last active
  owner account, to avoid an accidental lockout.
- `backend/tests/test_auth.py` (38 tests): register/login/Google-login flows, per-user data
  isolation (two users never see each other's reports), backward compatibility for unscoped
  calls, and the admin list/update/lockout-guard behavior above. 217/217 tests passing overall.

What's shipped on the frontend:

- `/login` and `/signup` pages (email/password, plus a "Sign in with Google" button that only
  renders when `NEXT_PUBLIC_GOOGLE_CLIENT_ID` is set — mirrors the backend's own "blank
  `GOOGLE_CLIENT_ID` disables Google sign-in" behavior).
- `proxy.ts` at the project root (Next.js 16 renamed `middleware.ts`/`middleware()` to
  `proxy.ts`/`proxy()` — using the old name silently does nothing on this version) does an
  *optimistic* redirect: no session cookie → bounce to `/login`; already signed in → bounce
  away from `/login`/`/signup`. It only checks whether the cookie exists, no backend call.
  The real check lives in `lib/auth.ts`'s `getCurrentUser()` (calls the backend's
  `/api/auth/me`, `cache()`'d per request), which the `(dashboard)` layout calls on every
  request and redirects to `/login` if the token is invalid or the account was deactivated.
- `lib/session.ts` manages the frontend's own httpOnly `session` cookie (separate from the
  backend's own `kdp_session` cookie, which is for direct/CLI callers only — the browser never
  talks to the FastAPI backend directly). `lib/backend.ts` and the generic
  `app/api/backend/[...path]` proxy both now forward `Authorization: Bearer <token>` from that
  cookie on every call, alongside the existing `X-API-Key`.
- Sidebar shows the signed-in user's email, a sign-out control, and (for owner/admin accounts
  only) an "Admin" link to the new `/admin` section — a protected page inside this same
  Next.js app (per Jahid's choice, not a separate app) listing every account with inline
  controls to change role/plan or deactivate/reactivate.

Stage 6 is feature-complete end to end (verified with a live backend + frontend smoke test:
register → protected pages → AI settings pass-through → admin page/API access control →
logout, all working as expected).

**Not yet started:** Stage 7 (ongoing backtesting/calibration against real sales data).
Free/Pro plan restrictions are still genuinely undecided — `plan` exists on `User` and is
editable from the admin panel, but nothing is enforced on it yet (every account is effectively
free during beta, unchanged from before Stage 6).

## Known open items (code/product, not per-book)

- **BSR → daily-sales curve is provisional** (`sales = 100000 * BSR^-1.0` in
  `app/keywords/scoring.py`). Needs calibration against real sales-vs-BSR data points (Proghive's
  own client books, or a purchased dataset). Recalibrating will shift every Success Score already
  computed.
- **Amazon anti-bot blocking is real, ongoing, and sometimes severe** — not a one-time bug.
  The `CircuitBreaker` fix (see `docs/architecture.md`) stopped the *worst* failure mode (an
  unbounded stall), but reports regularly still come back with 0 keywords/books "Amazon slowed us
  down" warnings. See "Per-book history" below for how bad this has actually been in practice.
  There is no code fix that eliminates this — only waiting (minutes to multiple days) and retrying.
- **VAT not modeled in Pricing Calculator**; 35% royalty option's file-size-tiered minimum price
  simplified to one number per marketplace (both flagged in-app, low practical impact).
- **Full Docker image rebuild for the CircuitBreaker pacing fix**: the fix has been hot-patched
  into the running container's writable layer since it was written and has survived restarts so
  far, but has not yet been baked into the image via `docker compose up -d --build`. Low risk, but
  worth doing properly at some point.
- **The whole Docker Compose stack can stop silently** (e.g. after a machine/Docker Desktop
  restart) — confirmed 2026-12-23 after a 10-day gap: all 5 containers (api/worker/beat/db/redis)
  were exited. Fix is to click "Start" on the **group**, not an individual service (starting `api`
  alone fails since its `db`/`redis` dependencies aren't up).

## Book 1 — "Journaling for Mental Clarity" (niche confirmed, pipeline complete)

Full title: *Journaling for Mental Clarity: A Guided Workbook for Self-Reflection and Growth*.
Ran the entire pipeline end-to-end with real data: Niche Finder → Category Finder (**deep** depth —
quick depth had badly undersold the real opportunity here) → Keyword Research (**quick** depth —
deep depth hit heavy Amazon blocking and failed) → Title Builder → Listing Builder → Compliance
Checker → Ads Export → Pricing Calculator → Launch Planner.

Assumed (not yet confirmed by Jahid): ebook $5.99, paperback $12.99 / 130 pages / 6×9 regular trim /
black ink.

**Still open for book 1:**
- 4 of 7 backend search keywords fail KDP's no-repeat-root-word compliance rule — deferred by
  Jahid ("do it later"), not yet revisited.
- Assumed prices/page count above not yet confirmed with Jahid.
- Report IDs (for direct DB/API lookup if resuming this book):
  `keyword_report_id=8713f393-85f0-448b-a498-7b41aa5a3089`,
  `listing_build_id=ef8abcc6-29c4-423d-81d6-dcf79978f42a`,
  `ads_export_id=9648b6f2-f8b0-4020-8aef-23488f7414fd`,
  `category_report_id (deep)=11af1782-72e7-4c14-b677-b56057eeb9db`,
  `pricing_ebook_id=f201a505-8064-482a-afc1-dc79143ab6d5`,
  `pricing_paperback_id=cb05ff0b-17d3-4d4e-b86f-f0b04aa0de47`,
  `launch_plan_ebook_id=eb627921-b48b-4a01-a73f-3212201f7752`,
  `launch_plan_paperback_id=579689a0-435e-412b-b200-65068ef0834b`.

## Book 2 — niche not yet confirmed (in progress, repeatedly blocked by Amazon)

Candidate ideas (5): Gratitude Journal for Daily Reflection, Habit Tracker for Building Better
Routines, Anxiety Relief Workbook for Adults, Sleep Journal for Better Rest, Affirmations Workbook
for Self-Confidence.

**Niche Finder** — took from 2026-12-03 to 2026-12-09 (five attempts across a week) to get any
usable data at all, due to persistent Amazon blocking:
- 2026-12-03: two attempts stalled indefinitely, killed.
- 2026-12-05: finished but 0/5 ideas usable (4 fully blocked, 1 partial with no keyword data).
- 2026-12-06: finished but 0/5 usable, trend worsened from the 12-05 attempt.
- 2026-12-09 (after waiting 3 extra days per Jahid's choice): real improvement — 2/5 ideas came
  back clean with no warnings: **Affirmations Workbook for Self-Confidence (score 41.0, medium
  entry barrier)** and **Habit Tracker for Building Better Routines (score 34.6, medium entry
  barrier)**. The other 3 ideas still failed completely and were dropped by Jahid's choice —
  only these two carried forward.

**Category Finder** (2026-12-09, quick depth, both ideas, per Jahid's choice to compare rather than
pick one yet) — both heavily saturated, same quick-depth-undersells pattern as book 1:
- Affirmations: best option "Journal Writing Self-Help" — 0.13 opportunity, 1.00 competitiveness,
  fit 2/10, avg 9514.5 reviews. `category_report_id=fd727333-0928-4359-aafb-2750e829c321`
- Habit Tracker: best option "Personal Time Management" — 0.13 opportunity, 1.00 competitiveness,
  fit 3/10 (best fit of either idea), avg 20712.7 reviews.
  `category_report_id=e76fc192-55bb-4242-866b-f3e9292502b6`

Decision 2026-12-13: rather than re-run at deep depth, Jahid chose to proceed with the quick-depth
results as-is and move straight to Keyword Research on both ideas, to compare afterward.

**Keyword Research** (2026-12-13, quick depth, both ideas) — poor, Amazon blocking still active:
- Affirmations Workbook for Self-Confidence: **complete failure** — 0 keywords scored, 0 books
  analysed. `keyword_report_id=ecea7998-3bdf-4426-9e36-3b9f77a66094`
- Habit Tracker for Building Better Routines: **barely partial** — only 1 keyword scored ("habit
  tracker planner journal", KOS 39.5, demand 0.63, relevance 0.82, competition 0.49, 4.1 sales/day,
  94.5 avg reviews), 2 books analysed. `keyword_report_id=5906b16c-d587-4502-9d42-078cc46bd2bf`

Neither result meets the "no incomplete data" bar. **Decision 2026-12-13:** Jahid chose to wait a
few days before retrying, rather than retry immediately or proceed with Habit Tracker's thin data.

**2026-12-23 smoke test** (`smoke --mp US --q "gardening for beginners"`): autocomplete still
works, but the search step still fails with `BlockedError: Blocked by Amazon`. **The block has not
eased yet.** Do not retry the full Keyword Research run until Jahid gives a fresh explicit
go-ahead — a smoke test is cheap, a full retry is not.

**Next action when resuming book 2:** re-run the smoke test to check whether Amazon's blocking has
eased, then (with Jahid's go-ahead) retry Keyword Research (quick depth) on both ideas. If Habit
Tracker continues to be the stronger of the two (better category fit, has gotten at least one real
keyword each attempt so far), it is the likely pick — but per the project's own standard, don't
commit to a niche on partial data; get a full clean result first.

## Working notes carried over from local development

- Development happens through Docker Desktop's container **Debug console** (formerly "Exec"),
  not by double-clicking `.bat` files — those have repeatedly, unpredictably failed to launch via
  File Explorer for reasons never root-caused. The Debug console is the reliable method.
- A stuck-looking scraping process should be checked for liveness (`/proc/[pid]/cmdline`) before
  assuming it's hung — the `CircuitBreaker`'s cooldown can legitimately make a run go quiet for
  20–30+ minutes at a time.
