"use client";

import { useEffect, useState } from "react";
import {
  Tile,
  TilesRow,
  Panel,
  PrimaryButton,
  SegmentedToggle,
  ErrorBanner,
  SelectField,
  TextArea,
  RecentList,
  Pill,
} from "@/components/ui";
import { useSyncResource } from "@/lib/hooks";
import type { ComplianceCheck, ComplianceCheckSummary, ListingBuildSummary } from "@/lib/types";

export default function ComplianceCheckerPage() {
  const { items, active, activeId, select, create, creating, formError } = useSyncResource<
    ComplianceCheck,
    ComplianceCheckSummary
  >("compliance");

  const [mode, setMode] = useState<"listing" | "text">("listing");
  const [listingBuilds, setListingBuilds] = useState<ListingBuildSummary[]>([]);
  const [listingBuildId, setListingBuildId] = useState("");
  const [rawText, setRawText] = useState("");

  useEffect(() => {
    fetch("/api/backend/listings")
      .then((r) => r.json())
      .then((data) => Array.isArray(data) && setListingBuilds(data));
  }, []);

  async function handleCreate() {
    if (mode === "listing") {
      if (!listingBuildId) return;
      await create({ listing_build_id: listingBuildId });
    } else {
      if (rawText.trim().length === 0) return;
      await create({ raw_text: rawText });
    }
  }

  const result = active?.result;
  const passedCount = result?.sections.filter((s) => s.passed).length ?? 0;

  return (
    <>
      <div>
        <div className="font-display font-extrabold text-[28px]">Compliance Checker</div>
        <div className="text-sub text-sm mt-0.5">Full KDP content-policy audit of a listing — before you publish.</div>
      </div>

      <Panel title="Run an audit">
        <div className="flex flex-col gap-3">
          <div className="flex flex-col gap-1.5 w-fit">
            <span className="text-sub font-medium text-[13px]">Source</span>
            <SegmentedToggle
              value={mode}
              onChange={setMode}
              options={[
                { value: "listing", label: "Listing Builder result" },
                { value: "text", label: "Paste text" },
              ]}
            />
          </div>
          {mode === "listing" ? (
            listingBuilds.length === 0 ? (
              <div className="text-sm text-sub">No Listing Builder results yet — build one first, or paste text to check instead.</div>
            ) : (
              <SelectField
                label="Listing Builder result"
                value={listingBuildId}
                onChange={setListingBuildId}
                options={[
                  { value: "", label: "Choose a listing…" },
                  ...listingBuilds.map((l) => ({ value: l.id, label: `${l.backend_keywords} backend keywords — ${new Date(l.created_at).toLocaleDateString()}` })),
                ]}
              />
            )
          ) : (
            <TextArea label="Text to check" value={rawText} onChange={setRawText} rows={5} placeholder="Paste a title, description or any listing text to run just the content-policy check…" />
          )}
          <div>
            <PrimaryButton onClick={handleCreate} disabled={creating}>
              {creating ? "Checking…" : "Re-run audit"}
            </PrimaryButton>
          </div>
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
        onSelect={select}
        render={(r) => (
          <>
            <span className="font-medium capitalize">{r.source}</span>
            <Pill color={r.passed ? "good" : "crit"}>{r.passed ? "pass" : "fail"}</Pill>
          </>
        )}
      />

      {result && (
        <>
          <TilesRow>
            <Tile label="Checks passed" value={`${passedCount}/${result.sections.length}`} color={result.passed ? "good" : "warn"} />
            <Tile
              label="Blocking issues"
              value={result.sections.reduce((n, s) => n + s.violations.length, 0)}
              color={result.passed ? "good" : "crit"}
            />
          </TilesRow>

          <div className="bg-panel border border-line rounded-xl overflow-hidden">
            {result.sections.map((s, i) => (
              <div key={i} className="px-[18px] py-3.5 border-b border-line last:border-b-0 flex items-start gap-3">
                <span style={{ color: s.passed ? "var(--good)" : "var(--crit)" }}>{s.passed ? "✓" : "✕"}</span>
                <div className="flex-1">
                  <div className="font-semibold text-sm">{s.section}</div>
                  {s.violations.map((v, j) => (
                    <div key={j} className="text-xs mt-1" style={{ color: "var(--crit)" }}>
                      {v}
                    </div>
                  ))}
                  {s.warnings.map((w, j) => (
                    <div key={j} className="text-xs text-sub mt-1">
                      {w}
                    </div>
                  ))}
                </div>
              </div>
            ))}
          </div>
        </>
      )}

      {!active && items.length === 0 && listingBuilds.length === 0 && mode === "listing" && (
        <div className="text-sub text-sm">No Listing Builder results yet — build one, or switch to &quot;Paste text&quot;.</div>
      )}
    </>
  );
}
