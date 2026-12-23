"use client";

import { useEffect, useState } from "react";
import { Panel, PrimaryButton, SegmentedToggle, SelectField, TextField, Pill, ErrorBanner } from "@/components/ui";
import { loadSettings, saveSettings, DEFAULT_SETTINGS, type AppSettings } from "@/lib/settings";
import { APP_VERSION } from "@/lib/nav";
import type { Marketplace, AIProvider, AISettingsPublic } from "@/lib/types";

type BackendStatus = "checking" | "connected" | "unreachable";

const PROVIDER_LABELS: Record<AIProvider, string> = {
  openai: "OpenAI",
  anthropic: "Claude (Anthropic)",
  ollama: "Ollama (local)",
};

const DEFAULT_MODELS: Record<AIProvider, string> = {
  openai: "gpt-4o-mini",
  anthropic: "claude-3-5-haiku-20241022",
  ollama: "llama3.1",
};

export default function SettingsPage() {
  const [settings, setSettings] = useState<AppSettings>(DEFAULT_SETTINGS);
  const [savedAt, setSavedAt] = useState<number | null>(null);
  const [marketplaces, setMarketplaces] = useState<Marketplace[]>([]);
  const [status, setStatus] = useState<BackendStatus>("checking");

  const [aiProvider, setAiProvider] = useState<AIProvider>("openai");
  const [aiApiKey, setAiApiKey] = useState("");
  const [aiApiKeySet, setAiApiKeySet] = useState(false);
  const [aiModel, setAiModel] = useState("");
  const [aiOllamaBaseUrl, setAiOllamaBaseUrl] = useState("");
  const [aiSaving, setAiSaving] = useState(false);
  const [aiSavedAt, setAiSavedAt] = useState<number | null>(null);
  const [aiError, setAiError] = useState<string | null>(null);
  const [aiTesting, setAiTesting] = useState(false);
  const [aiTestResult, setAiTestResult] = useState<{ ok: boolean; message: string } | null>(null);

  function loadAiSettings() {
    fetch("/api/backend/ai-settings")
      .then((r) => r.json())
      .then((data: AISettingsPublic) => {
        if (data.provider) setAiProvider(data.provider);
        setAiApiKeySet(Boolean(data.api_key_set));
        setAiModel(data.model ?? "");
        setAiOllamaBaseUrl(data.ollama_base_url ?? "");
      })
      .catch(() => {});
  }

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

    loadAiSettings();
  }, []);

  function handleSave() {
    saveSettings(settings);
    setSavedAt(Date.now());
  }

  async function handleAiSave() {
    setAiSaving(true);
    setAiError(null);
    setAiTestResult(null);
    try {
      const res = await fetch("/api/backend/ai-settings", {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          provider: aiProvider,
          ...(aiApiKey ? { api_key: aiApiKey } : {}),
          model: aiModel || undefined,
          ollama_base_url: aiProvider === "ollama" ? aiOllamaBaseUrl || undefined : undefined,
        }),
      });
      const data = await res.json();
      if (!res.ok) {
        setAiError(data.detail ?? "Could not save AI settings.");
        return;
      }
      setAiApiKeySet(Boolean(data.api_key_set));
      setAiModel(data.model ?? "");
      setAiOllamaBaseUrl(data.ollama_base_url ?? "");
      setAiApiKey("");
      setAiSavedAt(Date.now());
    } catch {
      setAiError("Could not reach the server. Is the backend running?");
    } finally {
      setAiSaving(false);
    }
  }

  async function handleAiClearKey() {
    setAiSaving(true);
    setAiError(null);
    setAiTestResult(null);
    try {
      const res = await fetch("/api/backend/ai-settings", {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ provider: aiProvider, clear_api_key: true }),
      });
      const data = await res.json();
      if (!res.ok) {
        setAiError(data.detail ?? "Could not clear the saved key.");
        return;
      }
      setAiApiKeySet(Boolean(data.api_key_set));
      setAiApiKey("");
    } catch {
      setAiError("Could not reach the server. Is the backend running?");
    } finally {
      setAiSaving(false);
    }
  }

  async function handleAiTest() {
    setAiTesting(true);
    setAiError(null);
    setAiTestResult(null);
    try {
      const res = await fetch("/api/backend/ai-settings/test", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          provider: aiProvider,
          ...(aiApiKey ? { api_key: aiApiKey } : {}),
          model: aiModel || undefined,
          ollama_base_url: aiProvider === "ollama" ? aiOllamaBaseUrl || undefined : undefined,
        }),
      });
      const data = await res.json();
      if (!res.ok) {
        setAiTestResult({ ok: false, message: data.detail ?? "Connection test failed." });
        return;
      }
      setAiTestResult({ ok: true, message: `Connected — provider replied: "${data.reply}"` });
    } catch {
      setAiTestResult({ ok: false, message: "Could not reach the server. Is the backend running?" });
    } finally {
      setAiTesting(false);
    }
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
        <div className="text-sub text-sm mb-3">
          Optional. Title Builder and Listing Builder can use an AI provider to write copy
          instead of the built-in rule-based templates — every AI-written title, bullet point or
          description is still run through the same KDP compliance checks either way. Leave this
          unconfigured to keep using rule-based copy only.
        </div>

        <div className="flex gap-4 flex-wrap items-end">
          <SelectField
            label="Provider"
            value={aiProvider}
            onChange={(v) => {
              setAiProvider(v);
              setAiTestResult(null);
            }}
            options={[
              { value: "openai", label: PROVIDER_LABELS.openai },
              { value: "anthropic", label: PROVIDER_LABELS.anthropic },
              { value: "ollama", label: PROVIDER_LABELS.ollama },
            ]}
          />

          {aiProvider !== "ollama" && (
            <TextField
              label={aiApiKeySet ? "API key (saved — enter to replace)" : "API key"}
              type="password"
              value={aiApiKey}
              onChange={setAiApiKey}
              placeholder={aiApiKeySet ? "••••••••••••" : "sk-…"}
            />
          )}

          <TextField
            label="Model (optional)"
            value={aiModel}
            onChange={setAiModel}
            placeholder={DEFAULT_MODELS[aiProvider]}
          />

          {aiProvider === "ollama" && (
            <TextField
              label="Ollama base URL"
              value={aiOllamaBaseUrl}
              onChange={setAiOllamaBaseUrl}
              placeholder="http://localhost:11434"
            />
          )}
        </div>

        <div className="flex gap-3 items-center mt-3 flex-wrap">
          <PrimaryButton onClick={handleAiSave} disabled={aiSaving}>
            {aiSaving ? "Saving…" : "Save AI settings"}
          </PrimaryButton>
          <PrimaryButton onClick={handleAiTest} disabled={aiTesting}>
            {aiTesting ? "Testing…" : "Test connection"}
          </PrimaryButton>
          {aiProvider !== "ollama" && aiApiKeySet && (
            <button
              type="button"
              onClick={handleAiClearKey}
              className="text-sub text-[13px] underline bg-transparent border-none cursor-pointer p-0"
            >
              Remove saved key
            </button>
          )}
          {aiSavedAt && !aiError && (
            <span className="text-sm" style={{ color: "var(--good)" }}>
              Saved.
            </span>
          )}
        </div>

        <div className="mt-2 text-xs text-sub font-mono">
          {aiProvider === "ollama"
            ? "Ollama runs locally — no API key needed, just a reachable server."
            : aiApiKeySet
              ? "A key is currently saved for this provider."
              : "No key saved yet for this provider."}
        </div>

        {aiTestResult && (
          <div className="mt-3">
            {aiTestResult.ok ? (
              <div className="text-sm" style={{ color: "var(--good)" }}>
                {aiTestResult.message}
              </div>
            ) : (
              <ErrorBanner>{aiTestResult.message}</ErrorBanner>
            )}
          </div>
        )}
        {aiError && (
          <div className="mt-3">
            <ErrorBanner>{aiError}</ErrorBanner>
          </div>
        )}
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
