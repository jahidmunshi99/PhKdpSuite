# Proghive KDP Suite — frontend

Next.js (App Router) frontend for the KDP Suite backend (`../backend`). See
`../docs/ui-ux-design.md` for the design this implements (style, screens, data sources) and
`../docs/status.md` for overall project status.

## Status

Only **Keyword Research** is wired up to the real backend so far. The other 11 nav items are
visible (marked "soon") but not yet built — intentionally, so the pattern used here could be
reviewed before repeating it across the rest. See `lib/nav.ts` — flip `built: true` there once a
screen is implemented.

## Stack

- Next.js 16 (App Router), React 19, TypeScript, Tailwind CSS v4.
- No state-management library — plain `fetch` + React state, polling for long-running reports.
- Theme (dark/light) is a small custom context (`components/theme-provider.tsx`), not a library —
  matches the exact token set from the approved design canvas (`docs/ui-ux-design.md`).

## Running it

1. Make sure the backend stack is running (Docker Desktop → `kdptools` group → Start), reachable
   at `http://localhost:8000` by default.
2. `cp .env.local.example .env.local` and set `BACKEND_API_KEY` to match the backend's
   `admin_api_key` (see `../backend/.env` or `app/config.py`).
3. `npm install`
4. `npm run dev` → http://localhost:3000

## Why a server-side proxy (`app/api/*`)

The backend requires an `X-API-Key` header on every data endpoint. Route Handlers under `app/api/*`
hold that key server-side (`lib/backend.ts`, via the `server-only` package) and the browser only
ever talks to this Next.js app — the admin key never reaches client JavaScript. Add a new backend
endpoint by adding a matching route handler here, not by calling the backend directly from a
client component.

## Adding the next screen

1. Flip `built: true` for it in `lib/nav.ts`.
2. Replace its `app/(dashboard)/<slug>/page.tsx` (currently a `<ComingSoon />` placeholder).
3. Add whatever `app/api/*` route handlers it needs, following the `keyword-reports` ones as a
   template (list/create/get, errors forwarded as `{ detail }` + the backend's status code).
4. Reuse `components/ui.tsx` (`Tile`, `Panel`, `PrimaryButton`, etc.) rather than one-off styling —
   that's what keeps every screen visually consistent with the approved design.
