"use client";

import { useEffect, useState } from "react";

export type AppSettings = {
  marketplace: string;
  depth: "quick" | "deep";
};

export const DEFAULT_SETTINGS: AppSettings = { marketplace: "US", depth: "quick" };

const STORAGE_KEY = "proghive-kdp-settings";

/** Reads saved defaults from localStorage. Safe to call on the server (returns the defaults). */
export function loadSettings(): AppSettings {
  if (typeof window === "undefined") return DEFAULT_SETTINGS;
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (!raw) return DEFAULT_SETTINGS;
    const parsed = JSON.parse(raw);
    return {
      marketplace: typeof parsed.marketplace === "string" ? parsed.marketplace : DEFAULT_SETTINGS.marketplace,
      depth: parsed.depth === "deep" ? "deep" : "quick",
    };
  } catch {
    return DEFAULT_SETTINGS;
  }
}

export function saveSettings(settings: AppSettings) {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(settings));
  } catch {
    // Ignore — settings just won't persist across reloads (private mode, etc.)
  }
}

/**
 * The app's saved default marketplace/depth, read once on mount. Every screen that has its own
 * marketplace or depth picker seeds its local state from this on first render, so changing the
 * default on the Settings screen changes where every other screen starts from — without forcing
 * a shared, synchronized value the user can't override per-report.
 */
export function useDefaultSettings(): AppSettings {
  const [settings, setSettings] = useState<AppSettings>(DEFAULT_SETTINGS);
  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setSettings(loadSettings());
  }, []);
  return settings;
}
