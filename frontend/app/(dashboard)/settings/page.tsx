"use client";

import { useEffect, useState } from "react";
import { Panel, PrimaryButton, SegmentedToggle, SelectField, Pill } from "@/components/ui";
import { loadSettings, saveSettings, DEFAULT_SETTINGS, type AppSettings } from "@/lib/settings";
import { APP_VERSION } from "@/lib/nav";
import type { Marketplace } from "@/lib/types";

type BackendStatus = "checking" | "connected" | "unreachable";

export default function SettingsPage() {
  const [settings, setSettings] = useState<AppSettings>(DEFAULT_SETTINGS);
  const [savedAt, setSavedAt] = useState<number | null>(null);
  const [marketplaces, setMarketplaces] = useState<Marketplace[]>([]);
  const [status, setStatus] = useState<BackendStatus>("checking");

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setSettings(loadSettings());

    fetch("/api/marketplaces")
      .then((res) => {
        if (!res.ok) throw new Error("unreachable");
        return res.json();
      })
      .then((data: Marketplace[]) => {
        setMarketplaces(data);
        setStatus("connected");
      })
      .catch(() => setStatus("unreachable"));
  }, []);

  function handleSave() {
    saveSettings(settings);
    setSavedAt(Date.now());
  }

  return (
    <>
      <div>
        <div className="font-display font-extrabold text-[28px]">Settings</div>
        <div className="text-sub text-sm mt-0.5">App-wide defaults, connection status, and what&apos;s coming next.</div>
      </div>

      <Panel title="Default marketplace &amp; scan depth">
        <div className="text-sub text-sm mb-3">
          Every screen with its own marketplace or depth picker starts from these — you can still
          change either one per report.
        </div>
        <div className="flex gap-4 flex-wrap items-end">
          <SelectField
            label="Default marketplace"
            value={settings.marketplace}
            onChange={(v) => setSettings((s) => ({ ...s, marketplace: v }))}
            options={
              marketplaces.length > 0
                ? marketplaces.map((m) => ({ value: m.code, label: `${m.code} — ${m.name}` }))
                : [{ value: settings.marketplace, label: settings.marketplace }]
            }
          />
          <div className="flex flex-col gap-1.5">
            <span className="text-sub font-medium text-[13px]">Default scan depth</span>
            <SegmentedToggle
              value={settings.depth}
              onChange={(v) => setSettings((s) => ({ ...s, depth: v }))}
              options={[
                { value: "quick", label: "Quick" },
                { value: "deep", label: "Deep" },
              ]}
            />
          </div>
          <PrimaryButton onClick={handleSave}>Save defaults</PrimaryButton>
          {savedAt && (
            <span className="text-sm" style={{ color: "var(--good)" }}>
              Saved.
            </span>
          )}
        </div>
      </Panel>

      <Panel title="Backend connection">
        <div className="flex items-center gap-3">
          {status === "checking" && <span className="text-sub font-mono text-[13px]">checking…</span>}
          {status === "connected" && <Pill color="good">● connected</Pill>}
          {status === "unreachable" && <Pill color="crit">● unreachable</Pill>}
          <span className="text-sub text-sm">
            {status === "connected" && `${marketplaces.length} marketplace${marketplaces.length === 1 ? "" : "s"} available.`}
            {status === "unreachable" && "Could not reach the KDP Suite API — check that the backend is running."}
            {status === "checking" && "Checking the backend API…"}
          </span>
        </div>
      </Panel>

      <Panel title="AI integration">
        <div className="text-sub text-sm">
          Not configured yet. This is where an AI provider (for description writing, title
          suggestions, etc.) will be connected once that&apos;s scoped — everything in this suite
          works today without it, using rule-based scoring and real Amazon data only.
        </div>
      </Panel>

      <Panel title="About">
        <div className="text-sub text-sm">
          Proghive KDP Suite · {APP_VERSION}
          <br />
          <a
            href="https://github.com/jahidmunshi99/phkdpsuite"
            target="_blank"
            rel="noreferrer"
            className="text-accent"
          >
            Source on GitHub
          </a>
        </div>
      </Panel>
    </>
  );
}
