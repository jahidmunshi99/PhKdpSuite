"use client";

import { useEffect, useState } from "react";
import {
  Panel,
  PrimaryButton,
  ErrorBanner,
  SelectField,
  SegmentedToggle,
  RecentList,
  ComplianceBlock,
  NotesList,
  Pill,
} from "@/components/ui";
import { useSyncResource } from "@/lib/hooks";
import type { TitleBuild, TitleBuildSummary, KeywordReportSummary, AISettingsPublic } from "@/lib/types";

export default function TitleBuilderPage() {
  const { items, active, activeId, select, create, creating, formError } = useSyncResource<
    TitleBuild,
    TitleBuildSummary
  >("titles");

  const [keywordReports, setKeywordReports] = useState<KeywordReportSummary[]>([]);
  const [keywordReportId, setKeywordReportId] = useState("");
  const [copyMode, setCopyMode] = useState<"rule_based" | "ai_assisted">("rule_based");
  const [aiSettings, setAiSettings] = useState<AISettingsPublic | null>(null);

  useEffect(() => {
    fetch("/api/keyword-reports")
      .then((r) => r.json())
      .then((data) => Array.isArray(data) && setKeywordReports(data.filter((r: KeywordReportSummary) => r.status === "done")));
    fetch("/api/backend/ai-settings")
      .then((r) => r.json())
      .then((data) => setAiSettings(data))
      .catch(() => setAiSettings(null));
  }, []);

  const aiConfigured = Boolean(aiSettings?.provider && aiSettings.api_key_set) || aiSettings?.provider === "ollama";

  async function handleCreate() {
    if (!keywordReportId) return;
    await create({ keyword_report_id: keywordReportId, max_candidates: 10, copy_mode: copyMode });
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
            <div className="flex flex-col gap-1.5">
              <span className="text-sub font-medium text-[13px]">Copy mode</span>
              <SegmentedToggle
                value={copyMode}
                onChange={setCopyMode}
                options={[
                  { value: "rule_based", label: "Rule-based" },
                  { value: "ai_assisted", label: "AI-assisted" },
                ]}
              />
            </div>
            <PrimaryButton onClick={handleCreate} disabled={creating || !keywordReportId}>
              {creating ? "Generating…" : "Generate titles"}
            </PrimaryButton>
          </div>
        )}
        {copyMode === "ai_assisted" && !aiConfigured && (
          <div className="mt-3 text-sub text-[13px]">
            No AI provider is configured yet — set one up in Settings → AI integration, or
            generate with Rule-based for now.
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
          <div>
            <Pill color={result.copy_mode === "ai_assisted" ? "warn" : "good"}>
              {result.copy_mode === "ai_assisted" ? "AI-assisted" : "rule-based"}
            </Pill>
          </div>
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
