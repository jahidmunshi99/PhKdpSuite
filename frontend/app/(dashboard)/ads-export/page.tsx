"use client";

import { useEffect, useState } from "react";
import { Tile, TilesRow, Panel, PrimaryButton, ErrorBanner, TextField, SelectField, NumberField, RecentList, NotesList } from "@/components/ui";
import { useSyncResource } from "@/lib/hooks";
import type { AdsExport, AdsExportSummary, KeywordReportSummary } from "@/lib/types";

export default function AdsExportPage() {
  const { items, active, activeId, select, create, creating, formError } = useSyncResource<
    AdsExport,
    AdsExportSummary
  >("ads-exports");

  const [keywordReports, setKeywordReports] = useState<KeywordReportSummary[]>([]);
  const [keywordReportId, setKeywordReportId] = useState("");
  const [campaignName, setCampaignName] = useState("");
  const [dailyBudget, setDailyBudget] = useState(3);
  const [skuOrAsin, setSkuOrAsin] = useState("");

  useEffect(() => {
    fetch("/api/keyword-reports")
      .then((r) => r.json())
      .then((data) => Array.isArray(data) && setKeywordReports(data.filter((r: KeywordReportSummary) => r.status === "done")));
  }, []);

  async function handleCreate() {
    if (!keywordReportId) return;
    await create({
      keyword_report_id: keywordReportId,
      campaign_name: campaignName.trim() || null,
      daily_budget: dailyBudget,
      sku_or_asin: skuOrAsin.trim() || null,
      max_keywords: 25,
    });
  }

  const result = active?.result;

  return (
    <>
      <div>
        <div className="font-display font-extrabold text-[28px]">Ads Export</div>
        <div className="text-sub text-sm mt-0.5">
          Export a Sponsored Products bulksheet (.csv) straight from your scored keywords.
        </div>
      </div>

      <Panel title="Build a bulksheet">
        {keywordReports.length === 0 ? (
          <div className="text-sm text-sub">Run a finished Keyword Research report first.</div>
        ) : (
          <div className="flex gap-4 flex-wrap items-end">
            <SelectField
              label="Keyword Research report"
              value={keywordReportId}
              onChange={setKeywordReportId}
              options={[{ value: "", label: "Choose a report…" }, ...keywordReports.map((r) => ({ value: r.id, label: r.title }))]}
            />
            <TextField label="Campaign name (optional)" value={campaignName} onChange={setCampaignName} placeholder="defaults to '<title> - Launch'" />
            <NumberField label="Daily budget ($)" value={dailyBudget} onChange={setDailyBudget} min={1} step={0.5} />
            <TextField label="SKU/ASIN (optional)" value={skuOrAsin} onChange={setSkuOrAsin} />
            <PrimaryButton onClick={handleCreate} disabled={creating || !keywordReportId}>
              {creating ? "Building…" : "Build export"}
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
        onSelect={select}
        render={(r) => (
          <>
            <span className="font-medium">{r.campaign_name}</span>
            <span className="text-[12.5px] text-sub font-mono">{r.keyword_count ?? "—"} keywords</span>
          </>
        )}
      />

      {result && (
        <>
          <div className="flex justify-between items-start">
            <div>
              <div className="font-display font-extrabold text-[22px]">{result.campaign_name}</div>
              <div className="text-sub text-sm mt-0.5">
                Built from {result.keyword_count} compliant backend keyword{result.keyword_count === 1 ? "" : "s"}
              </div>
            </div>
            {activeId && (
              <a
                href={`/api/backend/ads-exports/${activeId}/csv`}
                className="border-none bg-ink text-bg px-[18px] py-2.5 rounded-lg font-semibold text-sm no-underline"
              >
                Download bulksheet (.csv)
              </a>
            )}
          </div>

          <TilesRow>
            <Tile label="Ad groups" value={new Set(result.preview_rows.map((r) => r["Ad Group Name"]).filter(Boolean)).size} />
            <Tile label="Daily budget" value={`$${result.daily_budget.toFixed(2)}`} />
            <Tile label="Keywords exported" value={result.keyword_count} />
            <Tile label="Total rows" value={result.row_count} />
          </TilesRow>

          <div className="bg-panel border border-line rounded-xl overflow-x-auto">
            <table className="text-xs w-full">
              <thead>
                <tr className="border-b border-line text-sub text-left">
                  <th className="px-3 py-2 font-semibold">Entity</th>
                  <th className="px-3 py-2 font-semibold">Ad Group</th>
                  <th className="px-3 py-2 font-semibold">Keyword</th>
                  <th className="px-3 py-2 font-semibold">Match Type</th>
                  <th className="px-3 py-2 font-semibold">Bid</th>
                  <th className="px-3 py-2 font-semibold">State</th>
                </tr>
              </thead>
              <tbody className="font-mono">
                {result.preview_rows.map((row, i) => (
                  <tr key={i} className="border-b border-line last:border-b-0">
                    <td className="px-3 py-2">{row["Entity"]}</td>
                    <td className="px-3 py-2">{row["Ad Group Name"]}</td>
                    <td className="px-3 py-2">{row["Keyword Text"]}</td>
                    <td className="px-3 py-2">{row["Match Type"]}</td>
                    <td className="px-3 py-2">{row["Bid"]}</td>
                    <td className="px-3 py-2">{row["State"]}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <Panel title="Notes">
            <NotesList notes={result.notes} />
          </Panel>
        </>
      )}

      {!active && items.length === 0 && keywordReports.length === 0 && (
        <div className="text-sub text-sm">No finished Keyword Research reports yet.</div>
      )}
    </>
  );
}
