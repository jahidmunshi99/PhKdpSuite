"use client";

import { useCallback, useEffect, useState } from "react";
import { Tile, TilesRow, Panel, PrimaryButton, ErrorBanner, TextField } from "@/components/ui";
import { useDefaultSettings } from "@/lib/settings";
import type { TrackedBook, RankHistory } from "@/lib/types";

export default function RankTrackerPage() {
  const [books, setBooks] = useState<TrackedBook[]>([]);
  const [asin, setAsin] = useState("");
  const [marketplace, setMarketplace] = useState("US");
  const defaultSettings = useDefaultSettings();
  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setMarketplace(defaultSettings.marketplace);
  }, [defaultSettings]);
  const [label, setLabel] = useState("");
  const [keywordsInput, setKeywordsInput] = useState("");
  const [adding, setAdding] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);

  const [selected, setSelected] = useState<string | null>(null);
  const [history, setHistory] = useState<RankHistory | null>(null);
  const [running, setRunning] = useState(false);
  const [runError, setRunError] = useState<string | null>(null);

  const loadBooks = useCallback(async () => {
    const res = await fetch(`/api/backend/tracked-books?mp=${marketplace}`);
    const data = await res.json();
    if (res.ok && Array.isArray(data)) setBooks(data);
  }, [marketplace]);

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    loadBooks();
  }, [loadBooks]);

  async function handleAdd() {
    setFormError(null);
    if (asin.trim().length === 0) return;
    setAdding(true);
    try {
      const keywords = keywordsInput.split(",").map((k) => k.trim()).filter(Boolean);
      const res = await fetch("/api/backend/tracked-books", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ asin: asin.trim(), mp: marketplace, label: label.trim() || null, keywords }),
      });
      const data = await res.json();
      if (!res.ok) {
        setFormError(data.detail ?? "Could not add this book.");
        return;
      }
      setAsin("");
      setLabel("");
      setKeywordsInput("");
      loadBooks();
    } catch {
      setFormError("Could not reach the server.");
    } finally {
      setAdding(false);
    }
  }

  async function handleRemove(bookAsin: string) {
    await fetch(`/api/backend/tracked-books/${bookAsin}?mp=${marketplace}`, { method: "DELETE" });
    if (selected === bookAsin) {
      setSelected(null);
      setHistory(null);
    }
    loadBooks();
  }

  async function handleRunPass(bookAsin: string) {
    setRunning(true);
    setRunError(null);
    try {
      const res = await fetch(`/api/backend/tracked-books/${bookAsin}/run?mp=${marketplace}`, { method: "POST" });
      const data = await res.json();
      if (!res.ok) {
        setRunError(data.detail ?? "Tracking pass failed.");
        return;
      }
      loadBooks();
      if (selected === bookAsin) loadHistory(bookAsin);
    } catch {
      setRunError("Could not reach the server.");
    } finally {
      setRunning(false);
    }
  }

  async function loadHistory(bookAsin: string) {
    setSelected(bookAsin);
    const res = await fetch(`/api/backend/tracked-books/${bookAsin}/history?mp=${marketplace}&days=90`);
    const data = await res.json();
    if (res.ok) setHistory(data);
  }

  const selectedBook = books.find((b) => b.asin === selected);
  const latestBsr = history?.bsr_history[history.bsr_history.length - 1];

  return (
    <>
      <div>
        <div className="font-display font-extrabold text-[28px]">Rank Tracker</div>
        <div className="text-sub text-sm mt-0.5">Track BSR and keyword rank for a live book over time.</div>
      </div>

      <Panel title="Add a book to track">
        <div className="flex gap-4 flex-wrap items-end">
          <TextField label="ASIN" value={asin} onChange={setAsin} placeholder="e.g. B0ABCDEFGH" required />
          <TextField label="Marketplace" value={marketplace} onChange={setMarketplace} placeholder="US" />
          <TextField label="Label (optional)" value={label} onChange={setLabel} placeholder="e.g. Journaling for Mental Clarity" />
          <TextField label="Keywords to track (comma-separated)" value={keywordsInput} onChange={setKeywordsInput} placeholder="mental clarity journal gift, self reflection workbook" />
          <PrimaryButton onClick={handleAdd} disabled={adding}>
            {adding ? "Adding…" : "Add to watchlist"}
          </PrimaryButton>
        </div>
        {formError && (
          <div className="mt-3">
            <ErrorBanner>{formError}</ErrorBanner>
          </div>
        )}
      </Panel>

      {books.length === 0 ? (
        <div className="text-sub text-sm">No books on the watchlist yet — add one above.</div>
      ) : (
        <div className="bg-panel border border-line rounded-xl overflow-x-auto">
          <div className="min-w-[700px]">
          <div className="grid grid-cols-[1.6fr_0.8fr_0.8fr_0.8fr_1fr_auto] px-[18px] py-3 text-xs font-semibold text-sub border-b border-line">
            <div>BOOK</div>
            <div>BSR</div>
            <div>PRICE</div>
            <div>REVIEWS</div>
            <div>LAST TRACKED</div>
            <div></div>
          </div>
          {books.map((b) => (
            <div
              key={b.asin}
              className="grid grid-cols-[1.6fr_0.8fr_0.8fr_0.8fr_1fr_auto] px-[18px] py-3 text-sm items-center border-b border-line last:border-b-0"
            >
              <button className="text-left font-semibold hover:underline" onClick={() => loadHistory(b.asin)}>
                {b.label ?? b.title ?? b.asin}
              </button>
              <div className="font-mono">{b.bsr ? `#${b.bsr.toLocaleString()}` : "—"}</div>
              <div className="font-mono">{b.price ? `$${b.price.toFixed(2)}` : "—"}</div>
              <div className="font-mono">{b.review_count ?? "—"}</div>
              <div className="text-xs text-sub">{b.last_tracked_at ? new Date(b.last_tracked_at).toLocaleString() : "never"}</div>
              <div className="flex gap-2">
                <button onClick={() => handleRunPass(b.asin)} disabled={running} className="text-accent text-xs font-semibold">
                  Run now
                </button>
                <button onClick={() => handleRemove(b.asin)} className="text-xs font-semibold" style={{ color: "var(--crit)" }}>
                  Remove
                </button>
              </div>
            </div>
          ))}
          </div>
        </div>
      )}

      {runError && <ErrorBanner>{runError}</ErrorBanner>}

      {selectedBook && history && (
        <>
          <div className="font-display font-extrabold text-[22px]">
            {selectedBook.label ?? selectedBook.title ?? selectedBook.asin}
          </div>

          <TilesRow>
            <Tile label="Current BSR" value={latestBsr?.bsr ? `#${latestBsr.bsr.toLocaleString()}` : "—"} />
            <Tile label="Current price" value={latestBsr?.price ? `$${latestBsr.price.toFixed(2)}` : "—"} />
            <Tile label="Current reviews" value={latestBsr?.review_count ?? "—"} />
            <Tile label="Snapshots (90d)" value={history.bsr_history.length} />
          </TilesRow>

          {Object.keys(history.keyword_history).length > 0 && (
            <div className="bg-panel border border-line rounded-xl overflow-x-auto">
              <div className="min-w-[480px]">
              <div className="grid grid-cols-[2fr_1fr_1fr] px-[18px] py-3 text-xs font-semibold text-sub border-b border-line">
                <div>KEYWORD</div>
                <div>LATEST POSITION</div>
                <div>CHECKS</div>
              </div>
              {Object.entries(history.keyword_history).map(([kw, snapshots]) => {
                const latest = snapshots[snapshots.length - 1];
                return (
                  <div key={kw} className="grid grid-cols-[2fr_1fr_1fr] px-[18px] py-3 text-sm items-center border-b border-line last:border-b-0">
                    <div className="font-semibold">{kw}</div>
                    <div className="font-mono">{latest?.position ? `#${latest.position}` : "not found"}</div>
                    <div className="font-mono">{snapshots.length}</div>
                  </div>
                );
              })}
              </div>
            </div>
          )}

          {history.bsr_history.length === 0 && (
            <div className="text-sub text-sm">No BSR snapshots yet — click &quot;Run now&quot; above to capture the first one.</div>
          )}
        </>
      )}
    </>
  );
}
