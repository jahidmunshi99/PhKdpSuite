# UI/UX design

Last updated: 2026-12-23. This file records the design decisions for the frontend — read it before
building or changing the real frontend (`backend/app/static/` or wherever the SPA ends up living),
so the implementation matches what was chosen and approved, not a guess.

## Where the design lives

A Claude "Design" (canvas) artifact, not part of this repo (it's a design tool, not code):

- URL: https://claude.ai/artifact/AiiWyMAWBCKYL4Un9yNBRM
- 15 artboards: 4 style-direction options (A–D) + all 12 app screens built out in the chosen style.
- Each interactive artboard has a working dark/light toggle — click "Play" on the canvas to try it.

This doc is the durable record of what's in it and why, so the canvas itself can change or be lost
without losing the decisions.

## Process

1. Four genuinely distinct style directions were designed, each showing the same real screen
   (Keyword Research, book 2 / Habit Tracker data) so they could be compared like-for-like:
   - **A — Studio Grid**: light, structured, data-dense. Archivo (display) / IBM Plex Sans (body) /
     IBM Plex Mono (numbers). Indigo accent (`#3730A3`) on cool light grey (`#F5F6FA`).
   - **B — Night Shift**: dark-first. Spectral / Work Sans. Charcoal-blue (`#11141C`) with amber/gold
     accent (`#D9A441`).
   - **C — Manuscript**: warm, editorial. Lora / Source Sans 3. Warm off-white (`#FAF7F2`) with deep
     plum accent (`#6B2D5C`).
   - **D — Ledger**: accounting-ledger feel. Zilla Slab / IBM Plex Sans+Mono. Pale ledger-paper
     (`#F2F0E4`) with forest green (`#1F4D3A`) + brass (`#B08642`).
2. **Jahid chose Style A — Studio Grid.**
3. Requested additions to A, all implemented and verified:
   - A dark/light mode toggle at the bottom of the left sidebar (sliding pill switch), with a
     `Proghive KDP Suite · v1.0.0` version line underneath it.
   - A **Settings** nav item (placeholder screen for now) — reserved for future AI-integration
     config and other app settings.
4. Once A was approved, all 12 app screens were built out in that same style (same sidebar, same
   toggle, same Settings entry on every screen) and published to the canvas.

## The 12 screens

Every screen shares the same shell: a 236px left sidebar (12 nav items + Settings + the dark/light
toggle + version label) and a main content area. Where the project already has real output from a
book, the mockup uses that real data (so what's on screen is literally this project's own
numbers, not placeholder copy); otherwise it uses plausible illustrative data clearly in the same
shape the real feature will produce.

| Screen | Data shown | Source |
|---|---|---|
| Keyword Research | Book 2 (Habit Tracker): 64 candidates, 1 scored keyword, 2 Amazon-blocked rows | Real |
| Competitor Analyzer | Top-5 competitor table for "habit tracker planner journal" | Illustrative |
| Category Finder | Book 2: Personal Time Management 0.13 opp / fit 3-10, best fit | Real |
| Niche Finder | Book 2: all 5 candidate ideas, 2 shortlisted / 3 blocked | Real |
| Book Planner | Habit Tracker structure plan (pages, trim, interior style) | Illustrative |
| Pricing Calculator | Book 1: ebook $5.99/70%, paperback $12.99/60%, VAT-not-modeled note | Real |
| Title Builder | Book 1: real selected title + 2 alternates, byte-length check | Real |
| Listing Builder | Book 1: 3/7 compliant backend keywords, 4/7 flagged | Real |
| Compliance Checker | Book 1: 4/5 checks pass, 1 blocking issue (repeated root words) | Real |
| Rank Tracker | 7-week BSR trend + keyword rank table | Illustrative |
| Launch Planner | Day -7 to Day 14 launch checklist, ad budget | Illustrative |
| Ads Export | Sponsored Products bulksheet built from the 3 compliant keywords only | Illustrative (keyword set real) |

## Implementation notes for whoever builds the real frontend

- **Theme must be state-driven, not static CSS.** The mockup computes all theme colors (`bg`,
  `panel`, `line`, `ink`, `sub`, `accent`, status colors, sidebar colors) from a single
  `dark: boolean` flag and applies them as inline values, because the toggle needs to flip instantly
  without a page reload. In a real SPA this maps naturally to a CSS-variable swap on `<html data-theme>`
  or a theme context — the exact light/dark color values used are in the canvas source
  (`Main.dc.html`) and worth copying directly rather than re-deriving.
- **Fonts**: Archivo (display/headings), IBM Plex Sans (body/UI), IBM Plex Mono (numbers, metrics,
  scores) — all on Google Fonts.
- **Settings screen** (mockup-phase note, superseded): at the time this canvas was built, Settings
  was a placeholder nav target with no real functionality. The real frontend's Settings screen
  (see `docs/status.md`) now has working default-marketplace/depth, backend-connection status,
  and AI-integration (provider/key/model config + test-connection) sections, plus About.
- **Nav order** (top to bottom): Keyword Research, Competitor Analyzer, Category Finder, Niche
  Finder, Book Planner, Pricing Calculator, Title Builder, Listing Builder, Compliance Checker,
  Rank Tracker, Launch Planner, Ads Export, — divider —, Settings.

## Real frontend — done (all 12 screens)

**2026-12-23: started and completed.** Stack chosen: Next.js (App Router), to sit in one codebase
with the future Proghive.com. Lives in `frontend/` (its own README has run instructions).
**Keyword Research** was built first to validate the pattern/stack, then reviewed; after approval
to proceed, the remaining 11 screens were built in two further batches:

- Competitor Analyzer, Category Finder, Niche Finder, Book Planner (async create→poll pattern,
  `useAsyncReport` hook).
- Pricing Calculator, Title Builder, Listing Builder, Compliance Checker (sync create→render
  pattern, `useSyncResource` hook).
- Launch Planner, Ads Export (also `useSyncResource`), and Rank Tracker (its own watchlist CRUD UI,
  since it's add/remove/run rather than create-and-view).

All 12 nav items are now real, backend-wired pages (`lib/nav.ts` → `built: true` across the board),
not placeholders. A generic server-side proxy (`app/api/backend/[...path]/route.ts`) replaced
writing one route handler per resource, keeping the backend's `X-API-Key` server-side only.
See `frontend/README.md` → "Adding the next screen" for the pattern, if a 13th screen is ever added.

One deliberate divergence from the original design mockup: Book Planner's real backend API returns
a success-score/recommendation verdict (reusing Keyword Research + Competitor Analyzer + a fresh
Category Finder pass), not the mockup's illustrative "production plan" fields (page count, trim
size, interior style) — those fields don't exist in the real API response, so the built page was
wired to the real shape instead of the mockup's guess.

## Settings — done (2026-12-23)

Scoped and built the same day: default marketplace + scan-depth pickers (saved to
`localStorage`, read by every other screen's own marketplace/depth picker on mount —
still overridable per report), a live backend-connection status check, an honest
"not configured yet" AI-integration card (real scope still open, intentionally deferred),
and an About card (version + GitHub link). `lib/settings.ts` holds the shared store/hook.

## Mobile layout — done (2026-12-23)

Below the `md` (768px) breakpoint the sidebar collapses into a fixed top bar (logo + hamburger)
that opens a slide-in drawer with the same nav list, a backdrop, and a close button; the drawer
auto-closes on navigation. Fixed-width grid tables (Keyword Research, Competitor Analyzer,
Category Finder, Niche Finder, Rank Tracker) scroll horizontally on narrow viewports rather than
squeezing unreadably, and the stat-tile rows go 2-across instead of 4-across. Verified with a
390×844 screenshot pass and a Playwright click-through of the drawer.

## Not yet done

- (All previously-listed open items, including the AI integration, are now done — see
  `docs/status.md`'s "AI integration" section for what shipped 2026-12-23.)
