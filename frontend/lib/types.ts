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
