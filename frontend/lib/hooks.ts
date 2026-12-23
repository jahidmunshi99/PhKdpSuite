"use client";

import { useCallback, useEffect, useRef, useState } from "react";

const POLL_MS = 2500;
const RUNNING_STATES = new Set(["queued", "running"]);

type WithStatus = { id: string; status: string };

/**
 * Shared create → poll → render pattern for the async report types (Competitor Analyzer,
 * Category Finder, Niche Finder, Book Planner) — all follow the same lifecycle as Keyword
 * Research: POST creates a queued row, then GET /{id} is polled until status leaves
 * queued/running.
 */
export function useAsyncReport<TReport extends WithStatus, TSummary extends { id: string }>(
  resource: string
) {
  const [items, setItems] = useState<TSummary[]>([]);
  const [active, setActive] = useState<TReport | null>(null);
  const [activeId, setActiveId] = useState<string | null>(null);
  const [creating, setCreating] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const pollTimer = useRef<ReturnType<typeof setTimeout> | null>(null);

  const loadList = useCallback(async () => {
    try {
      const res = await fetch(`/api/backend/${resource}`);
      const data = await res.json();
      if (res.ok && Array.isArray(data)) setItems(data);
    } catch {
      // Recent-items list is a convenience, not critical — fail silently.
    }
  }, [resource]);

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    loadList();
  }, [loadList]);

  useEffect(() => {
    if (!activeId) return;
    let cancelled = false;

    async function tick() {
      try {
        const res = await fetch(`/api/backend/${resource}/${activeId}`);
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
          loadList();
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
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [activeId, resource]);

  const create = useCallback(
    async (body: Record<string, unknown>) => {
      setFormError(null);
      setCreating(true);
      try {
        const res = await fetch(`/api/backend/${resource}`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(body),
        });
        const data = await res.json();
        if (!res.ok) {
          setFormError(data.detail ?? "Could not start this report.");
          return null;
        }
        setActive(data);
        setActiveId(data.id);
        loadList();
        return data as TReport;
      } catch {
        setFormError("Could not reach the server. Is the backend running?");
        return null;
      } finally {
        setCreating(false);
      }
    },
    [resource, loadList]
  );

  const running = active ? RUNNING_STATES.has(active.status) : false;

  return { items, active, activeId, setActiveId, create, creating, formError, loadError, running };
}

/**
 * Shared pattern for the synchronous resources (Pricing Calculator, Title Builder, Listing
 * Builder, Compliance Checker, Launch Planner, Ads Export) — the backend computes these
 * immediately (no Celery queue), so there's no polling: create returns the finished result.
 */
export function useSyncResource<TItem extends { id: string }, TSummary extends { id: string }>(
  resource: string
) {
  const [items, setItems] = useState<TSummary[]>([]);
  const [active, setActive] = useState<TItem | null>(null);
  const [activeId, setActiveId] = useState<string | null>(null);
  const [creating, setCreating] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);

  const loadList = useCallback(async () => {
    try {
      const res = await fetch(`/api/backend/${resource}`);
      const data = await res.json();
      if (res.ok && Array.isArray(data)) setItems(data);
    } catch {
      // Convenience list only.
    }
  }, [resource]);

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    loadList();
  }, [loadList]);

  const select = useCallback(
    async (id: string) => {
      setActiveId(id);
      try {
        const res = await fetch(`/api/backend/${resource}/${id}`);
        const data = await res.json();
        if (res.ok) setActive(data);
      } catch {
        // ignore — user can retry by clicking again
      }
    },
    [resource]
  );

  const create = useCallback(
    async (body: Record<string, unknown>) => {
      setFormError(null);
      setCreating(true);
      try {
        const res = await fetch(`/api/backend/${resource}`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(body),
        });
        const data = await res.json();
        if (!res.ok) {
          setFormError(data.detail ?? "Could not run this.");
          return null;
        }
        setActive(data);
        setActiveId(data.id);
        loadList();
        return data as TItem;
      } catch {
        setFormError("Could not reach the server. Is the backend running?");
        return null;
      } finally {
        setCreating(false);
      }
    },
    [resource, loadList]
  );

  return { items, active, activeId, select, create, creating, formError };
}
