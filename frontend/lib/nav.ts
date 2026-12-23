// Single source of truth for the sidebar nav. Keep in sync with docs/ui-ux-design.md
// in the repo root (nav order) if either changes.
export type NavItem = {
  label: string;
  href: string;
  /** true once the screen has a real, working implementation (not a placeholder). */
  built: boolean;
};

export const NAV_ITEMS: NavItem[] = [
  { label: "Keyword Research", href: "/keyword-research", built: true },
  { label: "Competitor Analyzer", href: "/competitor-analyzer", built: false },
  { label: "Category Finder", href: "/category-finder", built: false },
  { label: "Niche Finder", href: "/niche-finder", built: false },
  { label: "Book Planner", href: "/book-planner", built: false },
  { label: "Pricing Calculator", href: "/pricing-calculator", built: false },
  { label: "Title Builder", href: "/title-builder", built: false },
  { label: "Listing Builder", href: "/listing-builder", built: false },
  { label: "Compliance Checker", href: "/compliance-checker", built: false },
  { label: "Rank Tracker", href: "/rank-tracker", built: false },
  { label: "Launch Planner", href: "/launch-planner", built: false },
  { label: "Ads Export", href: "/ads-export", built: false },
];

export const APP_VERSION = "v1.0.0";
