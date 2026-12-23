"use client";

import { useEffect, useState } from "react";
import {
  Tile,
  TilesRow,
  Panel,
  PrimaryButton,
  SegmentedToggle,
  ErrorBanner,
  Pill,
  TextField,
  RecentList,
  StatusPill,
  NotesList,
} from "@/components/ui";
import { useAsyncReport } from "@/lib/hooks";
import { useDefaultSettings } from "@/lib/settings";
import type { NicheReport, NicheReportSummary } from "@/lib/types";

const MAX_IDEAS = 5;

function fmt(n: number | null | undefined, digits = 1): string {
  if (n === null || n === undefined) return "—";
  return n.toFixed(digits);
}

export default function NicheFinderPage() {
  const { items, active, activeId, setActiveId, create, creating, formError, loadError, running } =
    useAsyncReport<NicheReport, NicheReportSummary>("niche-reports");

  const [ideas, setIdeas] = useState([{ title: "", subtitle: "" }]);
  const [marketplace, setMarketplace] = useState("US");
  const [depth, setDepth] = useState<"quick" | "deep">("quick");
  const defaultSettings = useDefaultSettings();
  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setMarketplace(defaultSettings.marketplace);
    setDepth(defaultSettings.depth);
  }, [defaultSettings]);

  function updateIdea(i: number, field: "title" | "subtitle", value: string) {
    setIdeas((prev) => prev.map((idea, idx) => (idx === i ? { ...idea, [field]: value } : idea)));
  }

  async function handleCreate() {
    const cleaned = ideas.filter((i) => i.title.trim().length >= 3);
    if (cleaned.length === 0) return;
    await create({ niches: cleaned, marketplace, depth });
  }

  const result = active?.result ?? null;
  const usable = result?.niches.filter((n) => !n.error).length ?? 0;
  const top = result?.niches.reduce<number>((max, n) => Math.max(max, n.success_score ?? 0), 0);

  return (
    <>
      <div>
        <div className="font-display font-extrabold text-[28px]">Niche Finder</div>
        <div className="text-sub text-sm mt-0.5">
          Score up to {MAX_IDEAS} book ideas side by side to find the strongest one.
        </div>
      </div>

      <Panel title="Compare book ideas">
        <div className="flex flex-col gap-3">
          {ideas.map((idea, i) => (
            <div key={i} className="flex gap-3 items-end">
              <TextField
                label={`Idea ${i + 1} title`}
                value={idea.title}
                onChange={(v) => updateIdea(i, "title", v)}
                placeholder="e.g. Gratitude Journal for Daily Reflection"
              />
              <TextField label="Subtitle (optional)" value={idea.subtitle} onChange={(v) => updateIdea(i, "subtitle", v)} />
              {ideas.length > 1 && (
                <button
                  onClick={() => setIdeas((prev) => prev.filter((_, idx) => idx !== i))}
                  className="text-sub text-xs px-2 py-2.5"
                  style={{ color: "var(--crit)" }}
                >
                  Remove
                </button>
              )}
            </div>
          ))}
          <div className="flex gap-3 items-end flex-wrap">
            {ideas.length < MAX_IDEAS && (
              <button
                onClick={() => setIdeas((prev) => [...prev, { title: "", subtitle: "" }])}
                className="text-accent text-sm font-semibold px-3 py-2.5"
              >
                + Add another idea
              </button>
            )}
            <div className="flex-1" />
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
            <span className="font-medium">{r.niches.map((n) => n.title).join(" vs. ")}</span>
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
          {running && (
            <div className="text-sm text-sub text-right">
              <div>{active.stage ?? "Working…"}</div>
              <div className="font-mono text-xs mt-0.5">{active.progress}%</div>
            </div>
          )}
          {active.status === "failed" && <ErrorBanner>{active.error ?? "This scan failed."}</ErrorBanner>}

          {result && (
            <>
              <TilesRow>
                <Tile label="Ideas scanned" value={result.niches.length} />
                <Tile label="Usable results" value={`${usable} / ${result.niches.length}`} color={usable === 0 ? "crit" : usable < result.niches.length ? "warn" : "good"} />
                <Tile label="Top score" value={top ? fmt(top) : "—"} color={top ? "good" : undefined} />
                <Tile label="Marketplace" value={active.marketplace} />
              </TilesRow>

              <div className="bg-panel border border-line rounded-xl overflow-x-auto">
                <div className="min-w-[560px]">
                <div className="grid grid-cols-[2fr_0.8fr_0.9fr_1fr] px-[18px] py-3 text-xs font-semibold text-sub border-b border-line">
                  <div>IDEA</div>
                  <div>SCORE</div>
                  <div>ENTRY BARRIER</div>
                  <div>STATUS</div>
                </div>
                {result.niches.map((n, i) => (
                  <div
                    key={i}
                    className="grid grid-cols-[2fr_0.8fr_0.9fr_1fr] px-[18px] py-3.5 text-sm items-center border-b border-line last:border-b-0"
                  >
                    <div className="font-semibold">{n.title}</div>
                    <div>
                      {n.success_score !== undefined ? (
                        <Pill color={n.success_score >= 50 ? "good" : n.success_score >= 30 ? "warn" : "crit"}>
                          {fmt(n.success_score)}
                        </Pill>
                      ) : (
                        <span className="text-sub">—</span>
                      )}
                    </div>
                    <div className="capitalize">{n.entry_barrier ?? "—"}</div>
                    <div>
                      {n.error ? (
                        <span className="text-xs italic" style={{ color: "var(--crit)" }}>
                          Blocked — no data
                        </span>
                      ) : (
                        <Pill color="good">Shortlisted</Pill>
                      )}
                    </div>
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
        <div className="text-sub text-sm">Add at least one idea above and run your first scan.</div>
      )}
    </>
  );
}
