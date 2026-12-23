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
  SelectField,
  RecentList,
  StatusPill,
  NotesList,
} from "@/components/ui";
import { useAsyncReport } from "@/lib/hooks";
import type { PlanReport, PlanReportSummary, NicheReportSummary } from "@/lib/types";

function fmt(n: number | null | undefined, digits = 1): string {
  if (n === null || n === undefined) return "—";
  return n.toFixed(digits);
}

export default function BookPlannerPage() {
  const { items, active, activeId, setActiveId, create, creating, formError, loadError, running } =
    useAsyncReport<PlanReport, PlanReportSummary>("plan-reports");

  const [nicheReports, setNicheReports] = useState<NicheReportSummary[]>([]);
  const [nicheReportId, setNicheReportId] = useState("");
  const [ideaIndex, setIdeaIndex] = useState("0");
  const [depth, setDepth] = useState<"quick" | "deep">("quick");

  useEffect(() => {
    fetch("/api/backend/niche-reports")
      .then((r) => r.json())
      .then((data) => Array.isArray(data) && setNicheReports(data.filter((r: NicheReportSummary) => r.status === "done")));
  }, []);

  const selectedNiche = nicheReports.find((r) => r.id === nicheReportId);

  async function handleCreate() {
    if (!nicheReportId) return;
    await create({ niche_report_id: nicheReportId, idea_index: Number(ideaIndex), depth });
  }

  const result = active?.result ?? null;

  return (
    <>
      <div>
        <div className="font-display font-extrabold text-[28px]">Book Planner</div>
        <div className="text-sub text-sm mt-0.5">
          Turn a shortlisted Niche Finder idea into a go/no-go recommendation with a fresh category scan.
        </div>
      </div>

      <Panel title="Plan a shortlisted idea">
        {nicheReports.length === 0 ? (
          <div className="text-sm text-sub">
            Run a finished Niche Finder scan first — Book Planner builds on top of its results.
          </div>
        ) : (
          <div className="flex gap-4 flex-wrap items-end">
            <SelectField
              label="Niche Finder report"
              value={nicheReportId}
              onChange={(v) => {
                setNicheReportId(v);
                setIdeaIndex("0");
              }}
              options={[
                { value: "", label: "Choose a report…" },
                ...nicheReports.map((r) => ({
                  value: r.id,
                  label: `${r.niches.map((n) => n.title).join(" / ")} (${new Date(r.created_at).toLocaleDateString()})`,
                })),
              ]}
            />
            {selectedNiche && (
              <SelectField
                label="Idea"
                value={ideaIndex}
                onChange={setIdeaIndex}
                options={selectedNiche.niches.map((n, i) => ({ value: String(i), label: n.title }))}
              />
            )}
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
            <PrimaryButton onClick={handleCreate} disabled={creating || !nicheReportId}>
              {creating ? "Starting…" : "Build plan"}
            </PrimaryButton>
          </div>
        )}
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

          {active.status === "failed" && <ErrorBanner>{active.error ?? "This plan failed to build."}</ErrorBanner>}
          {result?.warnings?.map((w, i) => <WarnBanner key={i}>{w}</WarnBanner>)}

          {result && (
            <>
              <Panel title="Recommendation">
                <div className="text-sm">{result.recommendation}</div>
              </Panel>

              <TilesRow>
                <Tile
                  label="Success score"
                  value={result.success_score !== null ? fmt(result.success_score) : "—"}
                  color={result.success_score && result.success_score >= 50 ? "good" : result.success_score && result.success_score >= 30 ? "warn" : "crit"}
                />
                <Tile label="Entry barrier" value={result.entry_barrier ?? "—"} />
                <Tile label="Categories found" value={result.categories.length} />
                <Tile label="Competing books checked" value={result.competing_books_checked ?? "—"} />
              </TilesRow>

              {result.categories.length > 0 && (
                <Panel title="Top categories">
                  <div className="flex flex-col gap-2">
                    {result.categories.slice(0, 3).map((c) => (
                      <div key={c.node_id} className="flex justify-between text-sm">
                        <span className="font-medium">{c.category}</span>
                        <span className="font-mono text-sub">opportunity {fmt(c.opportunity, 2)}</span>
                      </div>
                    ))}
                  </div>
                </Panel>
              )}

              {result.top_keywords?.length > 0 && (
                <Panel title="Top keywords (from Keyword Research)">
                  <div className="flex flex-wrap gap-2">
                    {result.top_keywords.map((k) => (
                      <Pill key={k.keyword} color={k.kos >= 25 ? "good" : "warn"}>
                        {k.keyword} · {fmt(k.kos)}
                      </Pill>
                    ))}
                  </div>
                </Panel>
              )}

              <Panel title="Notes">
                <NotesList notes={result.notes} />
              </Panel>
            </>
          )}
        </>
      )}

      {!active && items.length === 0 && nicheReports.length > 0 && (
        <div className="text-sub text-sm">Pick a report and idea above to build its plan.</div>
      )}
    </>
  );
}
