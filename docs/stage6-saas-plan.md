# Stage 6 — SaaS layer: scope & design plan (not yet built)

Status: **planning only, 2026-12-23 — no code written yet, per Jahid's explicit choice** ("আগে
শুধু লিখিত প্ল্যান/ডিজাইন রিভিউ করি, কোড না"). This document is the thing to review/approve
before any of it gets built. See `docs/status.md` for where the rest of the project stands.

## Goal

Turn Proghive KDP Suite from "a tool Jahid runs for himself" into a real multi-user SaaS
product: accounts, plans/limits, billing (eventually), an admin panel, and an integration path
with proghive.com — without breaking anything that already works today.

## Decisions already made (2026-12-23)

- **Auth method**: both email/password *and* Google OAuth (Jahid's choice — "দুটোই").
- **Existing data**: Jahid becomes the first account (owner role), and every report/build/plan
  already in the database (book 1's full pipeline, book 2's partial niche/category work) gets
  attached to that account during migration — nothing is thrown away or treated as "legacy."
- **This phase**: scope and design only. Nothing below is built yet.

## What has to change, and why

### 1. Data model: every table needs a `user_id`

Right now every table (`KeywordReport`, `CompetitorReport`, `CategoryReport`, `NicheReport`,
`PlanReport`, `PricingCalculation`, `TitleBuild`, `ListingBuild`, `ComplianceCheck`,
`LaunchPlan`, `AdsExport`, the rank-tracker tables, `AISettings`) is implicitly "Jahid's" --
there's no owner column at all. Multi-user means every one of them needs a `user_id` foreign
key, and every route that reads/writes them needs to filter by the logged-in user instead of
returning everything in the table.

New `User` table (first draft):
- `id`, `email` (unique), `password_hash` (nullable -- a Google-only user has none),
  `google_sub` (nullable -- Google's unique subject id, for Google-only or linked accounts),
  `role` ("owner" | "admin" | "user" -- Jahid is "owner"), `plan` ("free" | "pro", simple enum
  to start), `stripe_customer_id` / `stripe_subscription_id` (nullable now, cheap to add today,
  expensive to retrofit later -- see Billing below), `created_at`.

**Migration mechanics**: this project has no schema-migration tool today -- `init_db()` just
calls `Base.metadata.create_all()`, which only *adds new tables*, it can't add a column to an
existing table that already has rows (book 1/book 2's real data). This is the first change that
actually requires one, so adopting **Alembic** is part of this phase's foundation work, not an
optional extra. Plan: add `user_id` as nullable on every table, backfill every existing row with
Jahid's new owner-account id in the same migration, then (a follow-up migration once that's
confirmed clean) make it non-nullable.

### 2. Auth mechanism

The backend's only access control today is a single shared static `X-API-Key` checked by the
`require_key` dependency -- fine for "one trusted user," not for multi-tenant. Plan:
- Add real login: email/password (hashed with something like `bcrypt`/`argon2`) and "Sign in
  with Google" (OAuth2 code flow).
- Issue a JWT per session (fits the existing split architecture -- Next.js frontend talking to a
  separate FastAPI backend -- better than server-side cookie sessions tied to one process).
  Frontend stores it (httpOnly cookie via the existing Next.js proxy route, so the token never
  sits in `localStorage`/JS-reachable storage), backend validates it per request and resolves
  `user_id` from it.
- Keep `X-API-Key` alive as a separate "service" credential for Jahid's own CLI/background
  tooling (`app.cli`, the Celery worker, scheduled jobs) that isn't a logged-in browser session --
  add a new `require_user` dependency for the regular authenticated API surface, used alongside
  (not instead of) `require_key`.
- Every existing route handler's list/detail/create logic needs to add a `user_id` filter.

### 3. Plans & limits

Minimal model to start: a `plan` field on `User` ("free" | "pro"), and a small
per-plan-limits config (e.g. reports/month, which scan depths are allowed, AI-assisted copy mode
on/off) that routes check before letting an action through. Per the earlier decision ("all plans
free in beta, paid later"), **no limits need enforcing on day one** -- the data model just needs
to be ready for it. **Open question for Jahid**: once limits do start applying, what should
actually be restricted per tier? (report volume, scan depth, AI usage, marketplaces, something
else?)

### 4. Billing

Explicitly deferred, consistent with "all plans free in beta, paid later." Plan: add the
nullable Stripe columns on `User` now (so the schema doesn't need another disruptive migration
later) but write no Stripe integration code in this phase.

### 5. Admin panel

Scope minimal for a first pass, since there's only one real user (Jahid) right now: a
protected `/admin` section (role="owner"/"admin" only) listing users with their plan and
basic usage, and a way to manually edit a user's plan field. Defer anything fancier
(impersonation, detailed analytics, support tooling) until there are actual other users to
support.

### 6. Proghive.com integration

**Open question for Jahid, needed before implementation starts**: will proghive.com and KDP
Suite share one login (single sign-on -- same account works on both), or stay separate products
with separate accounts for now? This changes the auth design materially -- a shared-login answer
points toward centralizing auth (e.g. a dedicated auth service, or an off-the-shelf provider like
Auth0/Clerk/Supabase Auth shared by both apps) rather than building bespoke auth into just this
one FastAPI backend.

## Open questions to settle before coding starts

1. **Per-user AI settings vs. one shared config?** `AISettings` is currently a single global row
   (id=1). Multi-user means each account should probably bring its own OpenAI/Claude/Ollama
   config -- confirm that's the intent (vs. one org-wide shared key for now, since it's just
   Jahid today).
2. **What should Free vs. Pro actually restrict**, if anything, during beta?
3. **Shared login with proghive.com, or separate accounts for now?**
4. **Admin panel**: a protected section inside this same Next.js app, or a fully separate
   internal tool?

## Suggested build order, once the above is answered

1. Introduce Alembic migrations (foundation for this and every future schema change).
2. `User` model + email/password + Google OAuth; create Jahid's owner account; backfill
   `user_id` on every existing table/row.
3. Scope every existing API route (and the frontend's data-fetching) to the logged-in user.
4. Login/signup screens in the frontend; every dashboard route behind auth.
5. Plan/limit data model (schema only, no enforcement yet) + the minimal admin panel.
6. *(Separate, later phase)* Stripe billing, once there's real demand to charge for it.
7. *(Separate, later phase)* proghive.com SSO/account-sharing, once question 3 is answered.

Nothing above is built yet -- this is the plan to review and adjust before any of it starts.
