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
  Pill,
  TextField,
  RecentList,
  StatusPill,
  NotesList,
} from "@/components/ui";
import { useAsyncReport } from "@/lib/hooks";
import { useDefaultSettings } from "@/lib/settings";
import type { CategoryReport, CategoryReportSummary } from "@/lib/types";

function fmt(n: number | null | undefined, digits = 2): string {
  if (n === null || n === undefined) return "—";
  return n.toFixed(digits);
}

export default function CategoryFinderPage() {
  const { items, active, activeId, setActiveId, create, creating, formError, loadError, running } =
    useAsyncReport<CategoryReport, CategoryReportSummary>("category-reports");

  const [title, setTitle] = useState("");
  const [subtitle, setSubtitle] = useState("");
  const [marketplace, setMarketplace] = useState("US");
  const [depth, setDepth] = useState<"quick" | "deep">("quick");
  const defaultSettings = useDefaultSettings();
  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setMarketplace(defaultSettings.marketplace);
    setDepth(defaultSettings.depth);
  }, [defaultSettings]);

  async function handleCreate() {
    if (title.trim().length < 3) return;
    await create({ title: title.trim(), subtitle: subtitle.trim(), marketplace, depth });
  }

  const result = active?.result ?? null;
  const best = result?.categories?.[0];

  return (
    <>
      <div>
        <div className="font-display font-extrabold text-[28px]">Category Finder</div>
        <div className="text-sub text-sm mt-0.5">
          Find the Amazon category with the best mix of real fit and real opportunity.
        </div>
      </div>

      <Panel title="Run a new scan">
        <div className="flex gap-4 flex-wrap items-end">
          <TextField label="Book title" value={title} onChange={setTitle} placeholder="e.g. Habit Tracker for Building Better Routines" required />
          <TextField label="Subtitle (optional)" value={subtitle} onChange={setSubtitle} />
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
            {creating ? "Starting…" : "Run deep scan"}
          </PrimaryButton>
        </div>
        <div className="text-xs text-sub mt-2">
          Quick depth tends to undersell real opportunity here — deep is slower but more reliable for a
          final category decision.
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
            <span className="font-medium">{r.title}</span>
            <span className="flex items-center gap-3 text-[12.5px] text-sub">
              <span className="font-mono">{r.marketplace}</span>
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
              <div className="text-[13px] text-sub font-medium">{active.marketplace} · {active.depth} depth</div>
              <div className="font-display font-extrabold text-[22px] mt-0.5">{active.title}</div>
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
                <Tile label="Competing books checked" value={result.competing_books_checked} />
                <Tile label="Categories found" value={result.categories.length} />
                <Tile
                  label="Best opportunity"
                  value={best ? fmt(best.opportunity) : "—"}
                  color={best ? "good" : undefined}
                />
                <Tile label="Best fit" value={best ? `${best.fit}` : "—"} />
              </TilesRow>

              <div className="bg-panel border border-line rounded-xl overflow-x-auto">
                <div className="min-w-[640px]">
                <div className="grid grid-cols-[2fr_0.8fr_0.8fr_0.7fr_0.9fr] px-[18px] py-3 text-xs font-semibold text-sub border-b border-line">
                  <div>CATEGORY</div>
                  <div>OPPORTUNITY</div>
                  <div>COMPETITIVENESS</div>
                  <div>FIT</div>
                  <div>AVG REVIEWS</div>
                </div>
                {result.categories.map((c, i) => (
                  <div
                    key={c.node_id}
                    className="grid grid-cols-[2fr_0.8fr_0.8fr_0.7fr_0.9fr] px-[18px] py-3.5 text-sm items-center border-b border-line last:border-b-0"
                  >
                    <div className="font-semibold">
                      {c.category} {i === 0 && <Pill color="good">★ BEST FIT</Pill>}
                    </div>
                    <div className="font-mono">{fmt(c.opportunity)}</div>
                    <div className="font-mono">{fmt(c.competitiveness)}</div>
                    <div className="font-mono" title={c.fit_note}>
                      {c.fit}
                    </div>
                    <div className="font-mono">{c.avg_reviews ?? "—"}</div>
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
        <div className="text-sub text-sm">Run your first scan above — deep depth usually takes 10–12 minutes.</div>
      )}
    </>
  );
}
