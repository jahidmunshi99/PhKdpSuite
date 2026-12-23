"use client";

import { useEffect, useState } from "react";
import {
  Panel,
  PrimaryButton,
  ErrorBanner,
  SelectField,
  RecentList,
  ComplianceBlock,
  NotesList,
} from "@/components/ui";
import { useSyncResource } from "@/lib/hooks";
import type {
  ListingBuild,
  ListingBuildSummary,
  KeywordReportSummary,
  TitleBuildSummary,
  CategoryReportSummary,
} from "@/lib/types";

export default function ListingBuilderPage() {
  const { items, active, activeId, select, create, creating, formError } = useSyncResource<
    ListingBuild,
    ListingBuildSummary
  >("listings");

  const [keywordReports, setKeywordReports] = useState<KeywordReportSummary[]>([]);
  const [titleBuilds, setTitleBuilds] = useState<TitleBuildSummary[]>([]);
  const [categoryReports, setCategoryReports] = useState<CategoryReportSummary[]>([]);
  const [keywordReportId, setKeywordReportId] = useState("");
  const [titleBuildId, setTitleBuildId] = useState("");
  const [categoryReportId, setCategoryReportId] = useState("");

  useEffect(() => {
    fetch("/api/keyword-reports")
      .then((r) => r.json())
      .then((data) => Array.isArray(data) && setKeywordReports(data.filter((r: KeywordReportSummary) => r.status === "done")));
    fetch("/api/backend/titles")
      .then((r) => r.json())
      .then((data) => Array.isArray(data) && setTitleBuilds(data));
    fetch("/api/backend/category-reports")
      .then((r) => r.json())
      .then((data) => Array.isArray(data) && setCategoryReports(data.filter((r: CategoryReportSummary) => r.status === "done")));
  }, []);

  async function handleCreate() {
    if (!keywordReportId) return;
    await create({
      keyword_report_id: keywordReportId,
      title_build_id: titleBuildId || null,
      category_report_id: categoryReportId || null,
      copy_mode: "rule_based",
      max_bullets: 5,
    });
  }

  const result = active?.result;

  return (
    <>
      <div>
        <div className="font-display font-extrabold text-[28px]">Listing Builder</div>
        <div className="text-sub text-sm mt-0.5">
          Turn scored keywords into a description, bullet points and compliant backend keywords.
        </div>
      </div>

      <Panel title="Build a listing">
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
            <SelectField
              label="Title Builder result (optional)"
              value={titleBuildId}
              onChange={setTitleBuildId}
              options={[
                { value: "", label: "Use the book's current title" },
                ...titleBuilds.map((r) => ({ value: r.id, label: `${r.candidates} candidates — ${new Date(r.created_at).toLocaleDateString()}` })),
              ]}
            />
            <SelectField
              label="Category Finder report (optional)"
              value={categoryReportId}
              onChange={setCategoryReportId}
              options={[
                { value: "", label: "None" },
                ...categoryReports.map((r) => ({ value: r.id, label: r.title })),
              ]}
            />
            <PrimaryButton onClick={handleCreate} disabled={creating || !keywordReportId}>
              {creating ? "Building…" : "Build listing"}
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
            <span className="font-medium">{r.backend_keywords} backend keywords</span>
            <span className="text-[12.5px] text-sub">{new Date(r.created_at).toLocaleString()}</span>
          </>
        )}
      />

      {result && (
        <>
          <Panel title={`${result.title}${result.subtitle ? ` — ${result.subtitle}` : ""}`}>
            <div className="flex flex-col gap-1.5">
              {result.bullet_points.map((b, i) => (
                <div key={i} className="text-sm">
                  • {b}
                </div>
              ))}
            </div>
          </Panel>

          <Panel title="Description">
            <div
              className="text-sm prose-sm"
              dangerouslySetInnerHTML={{ __html: result.description_html }}
            />
            <div className="mt-3">
              <ComplianceBlock
                passed={result.description_compliance.passed}
                violations={result.description_compliance.violations}
                warnings={result.description_compliance.warnings}
              />
            </div>
          </Panel>

          <Panel title={`Backend keyword boxes (${result.backend_keywords.length} × 50 bytes)`}>
            <div className="flex flex-wrap gap-2">
              {result.backend_keywords.map((k) => (
                <span
                  key={k.keyword}
                  className="rounded-md px-2.5 py-1.5 text-xs font-mono"
                  style={{
                    background: k.compliance.passed ? "var(--good-bg)" : "var(--crit-bg)",
                    color: k.compliance.passed ? "var(--good)" : "var(--crit)",
                  }}
                  title={k.compliance.violations.join("; ")}
                >
                  {k.keyword}
                </span>
              ))}
            </div>
            <div className="text-sub text-xs mt-2.5">
              Red = fails KDP&apos;s backend keyword policy (see Compliance Checker for details).
            </div>
          </Panel>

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
