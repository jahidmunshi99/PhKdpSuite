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
- **Settings screen has no real functionality yet** — it's a placeholder nav target. Scope for it
  (AI integration config, other app settings) is still open and not yet designed in detail.
- **Nav order** (top to bottom): Keyword Research, Competitor Analyzer, Category Finder, Niche
  Finder, Book Planner, Pricing Calculator, Title Builder, Listing Builder, Compliance Checker,
  Rank Tracker, Launch Planner, Ads Export, — divider —, Settings.

## Real frontend — in progress

**2026-12-23: started.** Stack chosen: Next.js (App Router), to sit in one codebase with the future
Proghive.com. Lives in `frontend/` (its own README has run instructions). Decision: build one
screen first to validate the pattern/stack before repeating it across all 12 — **Keyword Research**
is that first screen, fully wired to the real backend (create report, poll status, render scored
keywords + backend keyword boxes from real API responses, matching the Studio Grid design
token-for-token). The other 11 nav items exist and are visible but are explicit "not built yet"
placeholders (`lib/nav.ts` → `built: false`), not fake/broken pages — same visual shell, honestly
labeled. See `frontend/README.md` → "Adding the next screen" for the pattern to repeat.

## Not yet done

- The other 11 screens as real wired-up pages (Competitor Analyzer, Category Finder, Niche Finder,
  Book Planner, Pricing Calculator, Title Builder, Listing Builder, Compliance Checker, Rank
  Tracker, Launch Planner, Ads Export) — pending review of the Keyword Research screen first.
- The Settings screen's actual contents (AI integration config, etc.) — still just a placeholder.
- No designs yet for empty/loading/error states beyond what Keyword Research itself needed, or for
  mobile layout.
