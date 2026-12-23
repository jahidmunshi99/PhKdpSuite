"use client";

import { useCallback, useEffect, useRef, useState } from "react";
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
  SelectField,
} from "@/components/ui";
import { useDefaultSettings } from "@/lib/settings";
import type { KeywordReport, KeywordReportSummary, Marketplace } from "@/lib/types";

const POLL_MS = 2500;
const RUNNING_STATES = new Set(["queued", "running"]);

function fmt(n: number | null | undefined, digits = 2): string {
  if (n === null || n === undefined) return "—";
  return n.toFixed(digits);
}

export default function KeywordResearchPage() {
  const [marketplaces, setMarketplaces] = useState<Marketplace[]>([]);
  const [reports, setReports] = useState<KeywordReportSummary[]>([]);
  const [active, setActive] = useState<KeywordReport | null>(null);
  const [activeId, setActiveId] = useState<string | null>(null);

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

  const [creating, setCreating] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);

  const pollTimer = useRef<ReturnType<typeof setTimeout> | null>(null);

  const loadReports = useCallback(async () => {
    try {
      const res = await fetch("/api/keyword-reports");
      const data = await res.json();
      if (res.ok) setReports(data);
    } catch {
      // Recent-reports list is a convenience, not critical — fail silently here.
    }
  }, []);

  useEffect(() => {
    // One-time fetch of reference data on mount, synced into state as it arrives — not a
    // render-time derivation, so this belongs in an effect despite the lint rule's default guess.
    fetch("/api/marketplaces")
      .then((r) => r.json())
      .then((data) => Array.isArray(data) && setMarketplaces(data))
      .catch(() => setMarketplaces([{ code: "US", name: "United States", domain: "amazon.com", currency: "USD" }]));
    // eslint-disable-next-line react-hooks/set-state-in-effect
    loadReports();
  }, [loadReports]);

  // Poll the active report while it's queued/running.
  useEffect(() => {
    if (!activeId) return;

    let cancelled = false;

    async function tick() {
      try {
        const res = await fetch(`/api/keyword-reports/${activeId}`);
        const data = await res.json();
        if (cancelled) return;
        if (!res.ok) {
          setLoadError(data.detail ?? "Could not load this report.");
          return;
        }
        setLoadError(null);
        setActive(data);
        if (RUNNING_STATES.has(data.status)) {
          pollTimer.current = setTimeout(tick, POLL_MS);
        } else {
          loadReports();
        }
      } catch {
        if (!cancelled) pollTimer.current = setTimeout(tick, POLL_MS);
      }
    }

    tick();
    return () => {
      cancelled = true;
      if (pollTimer.current) clearTimeout(pollTimer.current);
    };
  }, [activeId, loadReports]);

  async function handleCreate() {
    setFormError(null);
    if (title.trim().length < 3) {
      setFormError("Title needs to be at least 3 characters.");
      return;
    }
    setCreating(true);
    try {
      const res = await fetch("/api/keyword-reports", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ title: title.trim(), subtitle: subtitle.trim(), marketplace, depth }),
      });
      const data = await res.json();
      if (!res.ok) {
        setFormError(data.detail ?? "Could not start the report.");
        return;
      }
      setActive(data);
      setActiveId(data.id);
      loadReports();
    } catch {
      setFormError("Could not reach the server. Is the backend running?");
    } finally {
      setCreating(false);
    }
  }

  const result = active?.result ?? null;
  const running = active ? RUNNING_STATES.has(active.status) : false;

  return (
    <>
      <div className="flex justify-between items-start gap-6 flex-wrap">
        <div>
          <div className="font-display font-extrabold text-[28px]">Keyword Research</div>
          <div className="text-sub text-sm mt-0.5">
            Score keyword demand, competition and relevance for a book title — real Amazon data, no AI.
          </div>
        </div>
      </div>

      <Panel title="Run a new report">
        <div className="flex gap-4 flex-wrap items-end">
          <TextField label="Book title" value={title} onChange={setTitle} placeholder="e.g. Habit Tracker for Building Better Routines" required />
          <TextField label="Subtitle (optional)" value={subtitle} onChange={setSubtitle} placeholder="e.g. A 90-Day Guided Planner" />
          <SelectField
            label="Marketplace"
            value={marketplace}
            onChange={setMarketplace}
            options={
              marketplaces.length
                ? marketplaces.map((m) => ({ value: m.code, label: `${m.name} (${m.code})` }))
                : [{ value: "US", label: "United States (US)" }]
            }
          />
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
            {creating ? "Starting…" : "Run new report"}
          </PrimaryButton>
        </div>
        {formError && <div className="mt-3">
          <ErrorBanner>{formError}</ErrorBanner>
        </div>}
      </Panel>

      {reports.length > 0 && (
        <Panel title="Recent reports">
          <div className="flex flex-col gap-1">
            {reports.map((r) => (
              <button
                key={r.id}
                onClick={() => setActiveId(r.id)}
                className="text-left px-3 py-2 rounded-lg text-sm flex justify-between items-center hover:bg-accent-soft/50"
                style={{ background: activeId === r.id ? "var(--accent-soft)" : "transparent" }}
              >
                <span className="font-medium">{r.title}</span>
                <span className="flex items-center gap-3 text-[12.5px] text-sub">
                  <span className="font-mono">{r.marketplace}</span>
                  <span>{r.depth}</span>
                  <StatusPill status={r.status} />
                </span>
              </button>
            ))}
          </div>
        </Panel>
      )}

      {loadError && <ErrorBanner>{loadError}</ErrorBanner>}

      {active && (
        <>
          <div className="flex justify-between items-start">
            <div>
              <div className="text-[13px] text-sub font-medium">
                {active.marketplace} · {active.depth} depth
              </div>
              <div className="font-display font-extrabold text-[22px] mt-0.5">{active.title}</div>
              {active.subtitle && <div className="text-sub text-sm mt-0.5">{active.subtitle}</div>}
            </div>
            {running && (
              <div className="text-sm text-sub text-right">
                <div>{active.stage ?? "Working…"}</div>
                <div className="font-mono text-xs mt-0.5">{active.progress}%</div>
              </div>
            )}
          </div>

          {active.status === "failed" && <ErrorBanner>{active.error ?? "This report failed."}</ErrorBanner>}

          {result?.warnings?.map((w, i) => <WarnBanner key={i}>{w}</WarnBanner>)}

          {result && (
            <>
              <TilesRow>
                <Tile label="Candidates found" value={result.stats.candidates_found} />
                <Tile
                  label="Keywords scored"
                  value={result.stats.keywords_scored}
                  color={result.stats.keywords_scored === 0 ? "crit" : result.stats.keywords_scored < result.stats.candidates_found / 2 ? "warn" : undefined}
                />
                <Tile label="Books analysed" value={result.stats.books_analysed} />
                <Tile
                  label="Top KOS"
                  value={result.keywords[0] ? fmt(result.keywords[0].kos, 1) : "—"}
                  color={result.keywords[0] ? "good" : undefined}
                />
              </TilesRow>

              <div className="bg-panel border border-line rounded-xl overflow-x-auto">
                <div className="min-w-[760px]">
                <div className="grid grid-cols-[2.2fr_0.8fr_0.8fr_0.9fr_0.9fr_0.9fr_0.9fr] px-[18px] py-3 text-xs font-semibold text-sub border-b border-line">
                  <div>KEYWORD</div>
                  <div>KOS</div>
                  <div>DEMAND</div>
                  <div>RELEVANCE</div>
                  <div>COMPETITION</div>
                  <div>SALES/DAY</div>
                  <div>AVG REVIEWS</div>
                </div>
                {result.keywords.length === 0 && (
                  <div className="px-[18px] py-4 text-sm text-sub">
                    No keywords could be scored this run — see the warning above.
                  </div>
                )}
                {result.keywords.map((k) => (
                  <div
                    key={k.keyword}
                    className="grid grid-cols-[2.2fr_0.8fr_0.8fr_0.9fr_0.9fr_0.9fr_0.9fr] px-[18px] py-3.5 text-sm items-center border-b border-line last:border-b-0"
                  >
                    <div className="font-semibold">{k.keyword}</div>
                    <div>
                      <Pill color={k.kos >= 25 ? "good" : k.kos >= 10 ? "warn" : "crit"}>{fmt(k.kos, 1)}</Pill>
                    </div>
                    <div className="font-mono">{fmt(k.demand)}</div>
                    <div className="font-mono">{fmt(k.relevance)}</div>
                    <div className="font-mono">{fmt(k.competition)}</div>
                    <div className="font-mono">{k.est_daily_sales_top ?? "—"}</div>
                    <div className="font-mono">{k.median_reviews ?? "—"}</div>
                  </div>
                ))}
                </div>
              </div>

              <Panel title={`Backend keyword boxes (7 × 50 bytes)`}>
                <div className="flex flex-wrap gap-2">
                  {result.seven_boxes.boxes.filter((b) => b.text).map((b) => (
                    <span
                      key={b.box}
                      className="rounded-md px-2.5 py-1.5 text-xs font-mono"
                      style={{
                        background: b.chars > 50 ? "var(--crit-bg)" : "var(--good-bg)",
                        color: b.chars > 50 ? "var(--crit)" : "var(--good)",
                      }}
                    >
                      {b.text}
                    </span>
                  ))}
                  {result.seven_boxes.boxes.every((b) => !b.text) && (
                    <span className="text-sm text-sub">No backend keyword phrases yet — needs scored keywords.</span>
                  )}
                </div>
                <div className="text-sub text-xs mt-2.5">
                  Generated from scored + related keywords, minus words already in your title/subtitle.
                </div>
              </Panel>
            </>
          )}
        </>
      )}

      {!active && reports.length === 0 && (
        <div className="text-sub text-sm">Run your first report above — it usually finishes in under a minute.</div>
      )}
    </>
  );
}

function StatusPill({ status }: { status: string }) {
  const color = status === "done" ? "good" : status === "failed" ? "crit" : "warn";
  return <Pill color={color}>{status}</Pill>;
}
