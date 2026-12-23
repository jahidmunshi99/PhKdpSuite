export type Marketplace = {
  code: string;
  name: string;
  domain: string;
  currency: string;
};

export type ScoredKeyword = {
  keyword: string;
  kos: number;
  demand: number;
  relevance: number;
  total_results: number | null;
  median_reviews: number | null;
  median_price: number | null;
  title_saturation: number;
  big_publisher_share: number;
  new_entrant_share: number;
  est_daily_sales_top: number | null;
  sales_score: number;
  competition: number;
  top_asins: string[];
};

export type OtherKeyword = {
  keyword: string;
  demand: number;
  relevance: number;
};

export type SevenBoxes = {
  boxes: { box: number; text: string; chars: number }[];
  unused_phrases: string[];
  excluded_title_words: string[];
};

export type KeywordReportResult = {
  input: { title: string; subtitle: string; marketplace: string; depth: string };
  seeds: string[];
  keywords: ScoredKeyword[];
  more_keywords: OtherKeyword[];
  seven_boxes: SevenBoxes;
  stats: {
    suggestion_lookups: number;
    candidates_found: number;
    rejected_as_irrelevant: number;
    keywords_scored: number;
    books_analysed: number;
    relevance_method: string;
    seconds: number;
  };
  warnings: string[];
  notes: string[];
};

export type KeywordReport = {
  id: string;
  title: string;
  subtitle: string;
  marketplace: string;
  depth: string;
  status: "queued" | "running" | "done" | "failed" | string;
  progress: number;
  stage: string | null;
  error: string | null;
  result: KeywordReportResult | null;
  created_at: string;
  estimated_minutes: number;
};

export type KeywordReportSummary = {
  id: string;
  title: string;
  marketplace: string;
  depth: string;
  status: string;
  created_at: string;
};

export type KeywordReportSummaryRow = ScoredKeyword | OtherKeyword;

// ---------- Shared "async report" shape ----------
// Competitor/Category/Niche/Plan reports all follow this same create->poll pattern as
// Keyword Research (status/progress/stage/result), just with a different `result` payload.
export type AsyncStatus = "queued" | "running" | "done" | "failed" | string;

// ---------- Competitor Analyzer ----------
export type CompetitorBook = {
  asin: string;
  title: string | null;
  authors: string[] | null;
  publisher: string | null;
  big_publisher: boolean;
  book_format: string | null;
  price: number | null;
  page_count: number | null;
  publication_date: string | null;
  rating: number | null;
  review_count: number | null;
  bsr: number | null;
  bsr_category: string | null;
  est_daily_sales: number | null;
};

export type CompetitorReportResult = {
  input: { keyword: string; marketplace: string; depth: string };
  summary: {
    total_results: number | null;
    median_reviews: number | null;
    median_price: number | null;
    title_saturation: number;
    big_publisher_share: number;
    new_entrant_share: number;
    est_daily_sales_top: number | null;
    sales_score: number;
    competition: number;
  };
  entry_barrier: "low" | "medium" | "high";
  books: CompetitorBook[];
  warnings: string[];
  notes: string[];
};

export type CompetitorReport = {
  id: string;
  keyword: string;
  marketplace: string;
  depth: string;
  status: AsyncStatus;
  progress: number;
  stage: string | null;
  error: string | null;
  result: CompetitorReportResult | null;
  created_at: string;
  estimated_minutes: number;
};

export type CompetitorReportSummary = {
  id: string;
  keyword: string;
  marketplace: string;
  depth: string;
  status: string;
  created_at: string;
};

// ---------- Category Finder ----------
export type CategoryCandidate = {
  node_id: string;
  category: string;
  fit: number;
  fit_note: string;
  books_checked: number;
  avg_reviews: number | null;
  median_price: number | null;
  low_review_books_in_top: number;
  competitiveness: number;
  opportunity: number;
};

export type CategoryReportResult = {
  input: { title: string; subtitle: string; marketplace: string; depth: string };
  seed_used: string;
  competing_books_checked: number;
  categories: CategoryCandidate[];
  warnings: string[];
  notes: string[];
};

export type CategoryReport = {
  id: string;
  title: string;
  subtitle: string | null;
  marketplace: string;
  depth: string;
  status: AsyncStatus;
  progress: number;
  stage: string | null;
  error: string | null;
  result: CategoryReportResult | null;
  created_at: string;
  estimated_minutes: number;
};

export type CategoryReportSummary = {
  id: string;
  title: string;
  marketplace: string;
  status: string;
  created_at: string;
};

// ---------- Niche Finder ----------
export type NicheIdeaResult = {
  title: string;
  subtitle: string | null;
  error?: string;
  seed_used?: string;
  success_score?: number;
  entry_barrier?: "low" | "medium" | "high";
  top_keywords?: ScoredKeyword[];
  keyword_stats?: KeywordReportResult["stats"];
  competitor_summary?: CompetitorReportResult["summary"];
  warnings?: string[];
};

export type NicheReportResult = {
  input: { niches: { title: string; subtitle: string }[]; marketplace: string; depth: string };
  niches: NicheIdeaResult[];
  notes: string[];
};

export type NicheReport = {
  id: string;
  niches: { title: string; subtitle: string }[];
  marketplace: string;
  depth: string;
  status: AsyncStatus;
  progress: number;
  stage: string | null;
  error: string | null;
  result: NicheReportResult | null;
  created_at: string;
  estimated_minutes: number;
};

export type NicheReportSummary = {
  id: string;
  niches: { title: string; subtitle: string }[];
  marketplace: string;
  depth: string;
  status: string;
  created_at: string;
};

// ---------- Book Planner ----------
export type PlanReportResult = {
  title: string;
  subtitle: string | null;
  marketplace: string;
  success_score: number | null;
  entry_barrier: "low" | "medium" | "high" | null;
  recommendation: string;
  seed_keyword: string | null;
  top_keywords: ScoredKeyword[];
  keyword_stats: KeywordReportResult["stats"] | null;
  competitor_summary: CompetitorReportResult["summary"] | null;
  categories: CategoryCandidate[];
  competing_books_checked: number | null;
  warnings: string[];
  notes: string[];
};

export type PlanReport = {
  id: string;
  niche_report_id: string;
  idea_index: number;
  title: string;
  subtitle: string | null;
  marketplace: string;
  depth: string;
  status: AsyncStatus;
  progress: number;
  stage: string | null;
  error: string | null;
  result: PlanReportResult | null;
  created_at: string;
  estimated_minutes: number;
};

export type PlanReportSummary = {
  id: string;
  title: string;
  marketplace: string;
  depth: string;
  status: string;
  created_at: string;
};

// ---------- Pricing Calculator ----------
export type PricingResult = {
  format: "ebook" | "paperback" | "hardcover";
  marketplace: string;
  list_price: number;
  currency: string | null;
  royalty_rate: number;
  royalty_per_sale: number;
  delivery_cost?: number;
  printing_cost?: number;
  min_list_price: number;
  max_list_price: number;
  band70?: [number, number];
  band35?: [number, number];
  expanded_distribution?: boolean;
  warnings: string[];
  market_median_price?: number;
  royalty_at_market_median?: number;
  suggested_price_range?: { low: number; high: number } | null;
};

export type PricingCalculation = {
  id: string;
  format: string;
  marketplace: string;
  inputs: Record<string, unknown>;
  result: PricingResult;
  status: "done";
  created_at: string;
};

export type PricingSummary = {
  id: string;
  format: string;
  marketplace: string;
  list_price: number | null;
  status: string;
  created_at: string;
};

// ---------- Title Builder ----------
export type ComplianceResult = {
  passed: boolean;
  violations: string[];
  warnings: string[];
  char_count: number;
};

export type TitleCandidate = {
  title: string;
  subtitle: string;
  compliance: ComplianceResult;
  keyword_strength: number;
  based_on_keyword: string;
};

export type TitleBuildResult = {
  candidates: TitleCandidate[];
  copy_mode: string;
  stats: { keywords_considered: number; candidates_generated: number };
  notes: string[];
  source?: { keyword_report_id: string; book_title: string; book_subtitle: string };
};

export type TitleBuild = {
  id: string;
  keyword_report_id: string;
  result: TitleBuildResult;
  status: "done";
  created_at: string;
};

export type TitleBuildSummary = {
  id: string;
  keyword_report_id: string;
  candidates: number;
  created_at: string;
};

// ---------- Listing Builder ----------
export type BackendKeywordEntry = {
  keyword: string;
  kos: number;
  compliance: ComplianceResult;
};

export type ListingBuildResult = {
  title: string;
  subtitle: string;
  bullet_points: string[];
  description_html: string;
  description_compliance: ComplianceResult;
  backend_keywords: BackendKeywordEntry[];
  categories: CategoryCandidate[];
  copy_mode: string;
  notes: string[];
};

export type ListingBuild = {
  id: string;
  keyword_report_id: string;
  title_build_id: string | null;
  category_report_id: string | null;
  copy_mode: string;
  result: ListingBuildResult;
  status: "done";
  created_at: string;
};

export type ListingBuildSummary = {
  id: string;
  keyword_report_id: string;
  copy_mode: string;
  backend_keywords: number;
  created_at: string;
};

// ---------- Compliance Checker ----------
export type ComplianceSection = {
  section: string;
  passed: boolean;
  violations: string[];
  warnings: string[];
};

export type ComplianceCheckResult = {
  sections: ComplianceSection[];
  passed: boolean;
};

export type ComplianceCheck = {
  id: string;
  listing_build_id: string | null;
  raw_text: string | null;
  result: ComplianceCheckResult;
  status: "done";
  created_at: string;
};

export type ComplianceCheckSummary = {
  id: string;
  listing_build_id: string | null;
  source: "listing" | "pasted text";
  passed: boolean;
  created_at: string;
};

// ---------- Launch Planner ----------
export type LaunchChecklistItem = {
  date: string;
  day: string;
  phase: "pre-launch" | "launch" | "post-launch";
  task: string;
};

export type PricingScheduleEntry = {
  from_date: string;
  to_date: string | null;
  label: string;
  list_price: number;
  royalty_per_sale: number | null;
};

export type LaunchPlanResult = {
  title: string;
  subtitle: string;
  category: string | null;
  marketplace: string;
  launch_date: string;
  checklist: LaunchChecklistItem[];
  pricing_schedule: { format: string; marketplace: string; standard_calculation: PricingResult; schedule: PricingScheduleEntry[] };
  notes: string[];
};

export type LaunchPlan = {
  id: string;
  title: string;
  subtitle: string | null;
  category: string | null;
  marketplace: string;
  result: LaunchPlanResult;
  status: "done";
  created_at: string;
};

export type LaunchPlanSummary = {
  id: string;
  title: string;
  marketplace: string;
  launch_date: string | null;
  created_at: string;
};

// ---------- Ads Export ----------
export type AdsExportRow = Record<string, string>;

export type AdsExportResult = {
  campaign_name: string;
  marketplace: string;
  daily_budget: number;
  sku_or_asin: string | null;
  keyword_count: number;
  row_count: number;
  csv: string;
  preview_rows: AdsExportRow[];
  notes: string[];
};

export type AdsExport = {
  id: string;
  keyword_report_id: string;
  campaign_name: string;
  result: AdsExportResult;
  status: "done";
  created_at: string;
};

export type AdsExportSummary = {
  id: string;
  keyword_report_id: string;
  campaign_name: string;
  keyword_count: number | null;
  created_at: string;
};

// ---------- Rank Tracker ----------
export type TrackedBook = {
  asin: string;
  marketplace: string;
  label: string | null;
  keywords: string[];
  active: boolean;
  created_at: string;
  last_tracked_at: string | null;
  title: string | null;
  bsr: number | null;
  price: number | null;
  rating: number | null;
  review_count: number | null;
};

export type TrackingPassResult = {
  asin: string;
  marketplace: string;
  label: string | null;
  bsr: number | null;
  price: number | null;
  rating: number | null;
  review_count: number | null;
  keywords: { keyword: string; position: number | null; sponsored: boolean; total_results: number | null; captured_at: string }[];
  errors: { keyword: string; error: string }[];
  tracked_at: string;
};

export type BsrSnapshot = {
  captured_at: string;
  bsr: number | null;
  price: number | null;
  review_count: number | null;
  rating: number | null;
};

export type RankHistory = {
  asin: string;
  marketplace: string;
  days: number;
  bsr_history: BsrSnapshot[];
  keyword_history: Record<
    string,
    { captured_at: string; position: number | null; sponsored: boolean; total_results: number | null }[]
  >;
};

// ---------- AI Settings ----------
export type AIProvider = "openai" | "anthropic" | "ollama";

export type AISettingsPublic = {
  provider: AIProvider | null;
  model: string | null;
  ollama_base_url: string | null;
  api_key_set: boolean;
};

export type AISettingsSaveRequest = {
  provider: AIProvider;
  api_key?: string;
  clear_api_key?: boolean;
  model?: string;
  ollama_base_url?: string;
};

export type AITestRequest = {
  provider: AIProvider;
  api_key?: string;
  model?: string;
  ollama_base_url?: string;
};

export type AITestResponse = {
  ok: boolean;
  reply: string;
};

// ---------- Auth / accounts (Stage 6) ----------
export type UserRole = "owner" | "admin" | "user";
export type UserPlan = "free" | "pro";

export type PublicUser = {
  id: number;
  email: string;
  role: UserRole;
  plan: UserPlan;
  has_password: boolean;
  has_google: boolean;
};

export type AdminUser = PublicUser & {
  is_active: boolean;
  created_at: string;
};
