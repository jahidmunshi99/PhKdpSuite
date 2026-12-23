"use client";

import { useEffect, useState } from "react";
import {
  Tile,
  TilesRow,
  Panel,
  PrimaryButton,
  SegmentedToggle,
  WarnBanner,
  ErrorBanner,
  TextField,
  RecentList,
  StatusPill,
  NotesList,
} from "@/components/ui";
import { useAsyncReport } from "@/lib/hooks";
import { formatPubAge } from "@/lib/format";
import { useDefaultSettings } from "@/lib/settings";
import type { CompetitorReport, CompetitorReportSummary } from "@/lib/types";

function fmt(n: number | null | undefined, digits = 2): string {
  if (n === null || n === undefined) return "—";
  return n.toFixed(digits);
}

export default function CompetitorAnalyzerPage() {
  const { items, active, activeId, setActiveId, create, creating, formError, loadError, running } =
    useAsyncReport<CompetitorReport, CompetitorReportSummary>("competitor-reports");

  const [keyword, setKeyword] = useState("");
  const [marketplace, setMarketplace] = useState("US");
  const [depth, setDepth] = useState<"quick" | "deep">("quick");
  const defaultSettings = useDefaultSettings();
  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setMarketplace(defaultSettings.marketplace);
    setDepth(defaultSettings.depth);
  }, [defaultSettings]);

  async function handleCreate() {
    if (keyword.trim().length < 2) return;
    await create({ keyword: keyword.trim(), marketplace, depth });
  }

  const result = active?.result ?? null;

  return (
    <>
      <div>
        <div className="font-display font-extrabold text-[28px]">Competitor Analyzer</div>
        <div className="text-sub text-sm mt-0.5">
          See who you&apos;d actually be ranking against for a keyword before you commit to it.
        </div>
      </div>

      <Panel title="Run a new analysis">
        <div className="flex gap-4 flex-wrap items-end">
          <TextField label="Keyword" value={keyword} onChange={setKeyword} placeholder="e.g. habit tracker planner journal" required />
          <TextField label="Marketplace" value={marketplace} onChange={setMarketplace} placeholder="US" />
          <div className="flex flex-col gap-1.5">
            <span className="text-sub font-medium text-[13px]">Depth</span>
            <SegmentedToggle
              value={depth}
              onChange={setDepth}
              options={[
                { value: "quick", label: "Quick" },
                { value: "deep", label: "Deep" },
              ]}
            />
          </div>
          <PrimaryButton onClick={handleCreate} disabled={creating}>
            {creating ? "Starting…" : "Run new scan"}
          </PrimaryButton>
        </div>
        {formError && (
          <div className="mt-3">
            <ErrorBanner>{formError}</ErrorBanner>
          </div>
        )}
      </Panel>

      <RecentList
        items={items}
        activeId={activeId}
        onSelect={setActiveId}
        render={(r) => (
          <>
            <span className="font-medium">{r.keyword}</span>
            <span className="flex items-center gap-3 text-[12.5px] text-sub">
              <span className="font-mono">{r.marketplace}</span>
              <span>{r.depth}</span>
              <StatusPill status={r.status} />
            </span>
          </>
        )}
      />

      {loadError && <ErrorBanner>{loadError}</ErrorBanner>}

      {active && (
        <>
          <div className="flex justify-between items-start">
            <div>
              <div className="text-[13px] text-sub font-medium">
                {active.marketplace} · {active.depth} depth
              </div>
              <div className="font-display font-extrabold text-[22px] mt-0.5">
                Top rankings for &quot;{active.keyword}&quot;
              </div>
            </div>
            {running && (
              <div className="text-sm text-sub text-right">
                <div>{active.stage ?? "Working…"}</div>
                <div className="font-mono text-xs mt-0.5">{active.progress}%</div>
              </div>
            )}
          </div>

          {active.status === "failed" && <ErrorBanner>{active.error ?? "This scan failed."}</ErrorBanner>}
          {result?.warnings?.map((w, i) => <WarnBanner key={i}>{w}</WarnBanner>)}

          {result && (
            <>
              <TilesRow>
                <Tile label="Est. daily sales (top)" value={result.summary.est_daily_sales_top ?? "—"} />
                <Tile label="Median reviews" value={result.summary.median_reviews ?? "—"} />
                <Tile label="Median price" value={result.summary.median_price ? `$${fmt(result.summary.median_price)}` : "—"} />
                <Tile
                  label="Entry barrier"
                  value={result.entry_barrier}
                  color={result.entry_barrier === "low" ? "good" : result.entry_barrier === "high" ? "crit" : "warn"}
                />
              </TilesRow>

              <div className="bg-panel border border-line rounded-xl overflow-x-auto">
                <div className="min-w-[640px]">
                <div className="grid grid-cols-[2fr_0.8fr_0.8fr_0.8fr_0.9fr] px-[18px] py-3 text-xs font-semibold text-sub border-b border-line">
                  <div>TITLE</div>
                  <div>BSR</div>
                  <div>PRICE</div>
                  <div>REVIEWS</div>
                  <div>PUB AGE</div>
                </div>
                {result.books.length === 0 && (
                  <div className="px-[18px] py-4 text-sm text-sub">No competing books could be read this run.</div>
                )}
                {result.books.map((b) => (
                  <div
                    key={b.asin}
                    className="grid grid-cols-[2fr_0.8fr_0.8fr_0.8fr_0.9fr] px-[18px] py-3.5 text-sm items-center border-b border-line last:border-b-0"
                  >
                    <div className="font-semibold truncate pr-2">{b.title ?? b.asin}</div>
                    <div className="font-mono">{b.bsr ? `#${b.bsr.toLocaleString()}` : "—"}</div>
                    <div className="font-mono">{b.price ? `$${fmt(b.price)}` : "—"}</div>
                    <div className="font-mono">{b.review_count ?? "—"}</div>
                    <div className="font-mono">{formatPubAge(b.publication_date)}</div>
                  </div>
                ))}
                </div>
              </div>

              <Panel title="Notes">
                <NotesList notes={result.notes} />
              </Panel>
            </>
          )}
        </>
      )}

      {!active && items.length === 0 && (
        <div className="text-sub text-sm">Run your first scan above to see who you&apos;d be competing against.</div>
      )}
    </>
  );
}
