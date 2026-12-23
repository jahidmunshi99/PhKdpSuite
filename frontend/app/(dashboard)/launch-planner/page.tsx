"use client";

import { useEffect, useState } from "react";
import {
  Tile,
  TilesRow,
  Panel,
  PrimaryButton,
  SegmentedToggle,
  ErrorBanner,
  TextField,
  NumberField,
  RecentList,
} from "@/components/ui";
import { useSyncResource } from "@/lib/hooks";
import { useDefaultSettings } from "@/lib/settings";
import type { LaunchPlan, LaunchPlanSummary } from "@/lib/types";

export default function LaunchPlannerPage() {
  const { items, active, activeId, select, create, creating, formError } = useSyncResource<
    LaunchPlan,
    LaunchPlanSummary
  >("launch-plans");

  const [title, setTitle] = useState("");
  const [subtitle, setSubtitle] = useState("");
  const [category, setCategory] = useState("");
  const [marketplace, setMarketplace] = useState("US");
  const [format, setFormat] = useState<"ebook" | "paperback" | "hardcover">("ebook");
  const [listPrice, setListPrice] = useState(5.99);
  const [launchDate, setLaunchDate] = useState("");
  const [pageCount, setPageCount] = useState(130);
  const defaultSettings = useDefaultSettings();
  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setMarketplace(defaultSettings.marketplace);
  }, [defaultSettings]);

  async function handleCreate() {
    if (title.trim().length === 0) return;
    const body: Record<string, unknown> = {
      title: title.trim(),
      subtitle: subtitle.trim(),
      category: category.trim() || null,
      marketplace,
      format,
      list_price: listPrice,
      launch_date: launchDate || null,
    };
    if (format !== "ebook") body.page_count = pageCount;
    await create(body);
  }

  const result = active?.result;

  return (
    <>
      <div>
        <div className="font-display font-extrabold text-[28px]">Launch Planner</div>
        <div className="text-sub text-sm mt-0.5">A week-by-week checklist and pricing schedule for a book launch.</div>
      </div>

      <Panel title="Build a launch plan">
        <div className="flex gap-4 flex-wrap items-end">
          <TextField label="Book title" value={title} onChange={setTitle} required />
          <TextField label="Subtitle (optional)" value={subtitle} onChange={setSubtitle} />
          <TextField label="Category (optional)" value={category} onChange={setCategory} />
          <TextField label="Marketplace" value={marketplace} onChange={setMarketplace} placeholder="US" />
          <div className="flex flex-col gap-1.5">
            <span className="text-sub font-medium text-[13px]">Format</span>
            <SegmentedToggle
              value={format}
              onChange={setFormat}
              options={[
                { value: "ebook", label: "Ebook" },
                { value: "paperback", label: "Paperback" },
                { value: "hardcover", label: "Hardcover" },
              ]}
            />
          </div>
          <NumberField label="List price" value={listPrice} onChange={setListPrice} min={0.01} step={0.01} />
          {format !== "ebook" && <NumberField label="Page count" value={pageCount} onChange={setPageCount} min={24} max={828} />}
          <label className="flex flex-col gap-1.5 text-sm">
            <span className="text-sub font-medium text-[13px]">Launch date (optional)</span>
            <input
              type="date"
              value={launchDate}
              onChange={(e) => setLaunchDate(e.target.value)}
              className="bg-panel border border-line rounded-lg px-3 py-2.5 text-sm text-ink outline-none focus:border-accent"
            />
          </label>
          <PrimaryButton onClick={handleCreate} disabled={creating}>
            {creating ? "Building…" : "Build plan"}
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
        onSelect={select}
        render={(r) => (
          <>
            <span className="font-medium">{r.title}</span>
            <span className="text-[12.5px] text-sub font-mono">{r.launch_date ?? "—"}</span>
          </>
        )}
      />

      {result && (
        <>
          <TilesRow>
            <Tile label="Launch date" value={result.launch_date} />
            <Tile
              label="Launch price (14 days)"
              value={`$${result.pricing_schedule.schedule[0]?.list_price.toFixed(2) ?? "—"}`}
            />
            <Tile
              label="Steady-state price"
              value={`$${result.pricing_schedule.schedule[result.pricing_schedule.schedule.length - 1]?.list_price.toFixed(2) ?? "—"}`}
            />
            <Tile label="Marketplace" value={result.marketplace} />
          </TilesRow>

          <div className="bg-panel border border-line rounded-xl overflow-hidden">
            {result.checklist.map((item, i) => (
              <div
                key={i}
                className="grid grid-cols-[90px_1fr] px-[18px] py-3 text-sm items-start border-b border-line last:border-b-0"
              >
                <div className="font-mono font-semibold" style={{ color: item.phase === "launch" ? "var(--accent)" : "var(--sub)" }}>
                  {item.day}
                </div>
                <div>{item.task}</div>
              </div>
            ))}
          </div>

          <Panel title="Pricing schedule">
            <div className="flex flex-col gap-2">
              {result.pricing_schedule.schedule.map((s, i) => (
                <div key={i} className="flex justify-between text-sm">
                  <span>{s.label}</span>
                  <span className="font-mono">
                    ${s.list_price.toFixed(2)} {s.royalty_per_sale !== null && `(royalty $${s.royalty_per_sale.toFixed(2)})`}
                  </span>
                </div>
              ))}
            </div>
          </Panel>
        </>
      )}

      {!active && items.length === 0 && (
        <div className="text-sub text-sm">Fill in the form above to build your first launch plan.</div>
      )}
    </>
  );
}
