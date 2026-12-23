"use client";

import { useEffect, useState } from "react";
import { Panel, PrimaryButton, ErrorBanner, SelectField, RecentList, ComplianceBlock, NotesList, Pill } from "@/components/ui";
import { useSyncResource } from "@/lib/hooks";
import type { TitleBuild, TitleBuildSummary, KeywordReportSummary } from "@/lib/types";

export default function TitleBuilderPage() {
  const { items, active, activeId, select, create, creating, formError } = useSyncResource<
    TitleBuild,
    TitleBuildSummary
  >("titles");

  const [keywordReports, setKeywordReports] = useState<KeywordReportSummary[]>([]);
  const [keywordReportId, setKeywordReportId] = useState("");

  useEffect(() => {
    fetch("/api/keyword-reports")
      .then((r) => r.json())
      .then((data) => Array.isArray(data) && setKeywordReports(data.filter((r: KeywordReportSummary) => r.status === "done")));
  }, []);

  async function handleCreate() {
    if (!keywordReportId) return;
    await create({ keyword_report_id: keywordReportId, max_candidates: 10 });
  }

  const result = active?.result;

  return (
    <>
      <div>
        <div className="font-display font-extrabold text-[28px]">Title Builder</div>
        <div className="text-sub text-sm mt-0.5">
          Generate KDP-safe title and subtitle candidates from a finished Keyword Research report.
        </div>
      </div>

      <Panel title="Generate candidates">
        {keywordReports.length === 0 ? (
          <div className="text-sm text-sub">Run a finished Keyword Research report first.</div>
        ) : (
          <div className="flex gap-4 flex-wrap items-end">
            <SelectField
              label="Keyword Research report"
              value={keywordReportId}
              onChange={setKeywordReportId}
              options={[
                { value: "", label: "Choose a report…" },
                ...keywordReports.map((r) => ({ value: r.id, label: r.title })),
              ]}
            />
            <PrimaryButton onClick={handleCreate} disabled={creating || !keywordReportId}>
              {creating ? "Generating…" : "Generate titles"}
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
            <span className="font-medium">{r.candidates} candidates</span>
            <span className="text-[12.5px] text-sub">{new Date(r.created_at).toLocaleString()}</span>
          </>
        )}
      />

      {result && (
        <>
          <div className="bg-panel border border-line rounded-xl overflow-hidden">
            {result.candidates.map((c, i) => (
              <div key={i} className="px-[18px] py-3.5 border-b border-line last:border-b-0 flex justify-between items-start gap-4">
                <div>
                  <div className="font-semibold text-sm flex items-center gap-2">
                    {c.title}
                    {c.compliance.passed && i === 0 && <Pill color="good">✓ SELECTED</Pill>}
                  </div>
                  {c.subtitle && <div className="text-sub text-sm mt-0.5">{c.subtitle}</div>}
                  <div className="text-xs text-sub mt-1 font-mono">
                    {c.compliance.char_count} / 200 bytes · keyword strength {c.keyword_strength}
                  </div>
                </div>
                <ComplianceBlock passed={c.compliance.passed} violations={c.compliance.violations} warnings={[]} />
              </div>
            ))}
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
