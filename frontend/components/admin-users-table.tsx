"use client";

import { useEffect, useState } from "react";
import { Panel, ErrorBanner, Pill } from "@/components/ui";
import type { AdminUser, UserPlan, UserRole } from "@/lib/types";

const ROLE_OPTIONS: UserRole[] = ["user", "admin", "owner"];
const PLAN_OPTIONS: UserPlan[] = ["free", "pro"];

function fieldClass() {
  return "bg-panel border border-line rounded-lg px-2 py-1.5 text-[13px] text-ink outline-none focus:border-accent";
}

export function AdminUsersTable({ currentUserId }: { currentUserId: number }) {
  const [users, setUsers] = useState<AdminUser[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [savingId, setSavingId] = useState<number | null>(null);
  const [rowErrors, setRowErrors] = useState<Record<number, string>>({});

  function load() {
    fetch("/api/backend/admin/users")
      .then(async (res) => {
        const data = await res.json();
        if (!res.ok) throw new Error(data.detail ?? "Could not load accounts.");
        return data as AdminUser[];
      })
      .then(setUsers)
      .catch((err) => setError(err instanceof Error ? err.message : "Could not load accounts."));
  }

  useEffect(() => {
    load();
  }, []);

  async function patchUser(id: number, body: Partial<{ role: UserRole; plan: UserPlan; is_active: boolean }>) {
    setSavingId(id);
    setRowErrors((prev) => ({ ...prev, [id]: "" }));
    try {
      const res = await fetch(`/api/backend/admin/users/${id}`, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });
      const data = await res.json();
      if (!res.ok) {
        setRowErrors((prev) => ({ ...prev, [id]: data.detail ?? "Could not save that change." }));
        return;
      }
      setUsers((prev) => prev?.map((u) => (u.id === id ? (data as AdminUser) : u)) ?? prev);
    } catch {
      setRowErrors((prev) => ({ ...prev, [id]: "Could not reach the server." }));
    } finally {
      setSavingId(null);
    }
  }

  if (error) {
    return (
      <Panel>
        <ErrorBanner>{error}</ErrorBanner>
      </Panel>
    );
  }

  if (!users) {
    return (
      <Panel>
        <div className="text-sub text-sm font-mono">Loading accounts…</div>
      </Panel>
    );
  }

  return (
    <Panel>
      <div className="overflow-x-auto">
        <table className="w-full text-sm border-collapse">
          <thead>
            <tr className="text-left text-sub text-[12px] uppercase tracking-wide">
              <th className="py-2 pr-4 font-medium">Email</th>
              <th className="py-2 pr-4 font-medium">Role</th>
              <th className="py-2 pr-4 font-medium">Plan</th>
              <th className="py-2 pr-4 font-medium">Status</th>
              <th className="py-2 pr-4 font-medium">Joined</th>
              <th className="py-2 font-medium">Active</th>
            </tr>
          </thead>
          <tbody>
            {users.map((u) => {
              const saving = savingId === u.id;
              const rowError = rowErrors[u.id];
              return (
                <tr key={u.id} className="border-t border-line align-top">
                  <td className="py-2.5 pr-4">
                    <div className="font-medium">{u.email}</div>
                    {u.id === currentUserId && <div className="text-[11px] text-sub">That&apos;s you</div>}
                    {rowError && <div className="text-[11px] mt-1" style={{ color: "var(--crit)" }}>{rowError}</div>}
                  </td>
                  <td className="py-2.5 pr-4">
                    <select
                      value={u.role}
                      disabled={saving}
                      onChange={(e) => patchUser(u.id, { role: e.target.value as UserRole })}
                      className={fieldClass()}
                    >
                      {ROLE_OPTIONS.map((r) => (
                        <option key={r} value={r}>
                          {r}
                        </option>
                      ))}
                    </select>
                  </td>
                  <td className="py-2.5 pr-4">
                    <select
                      value={u.plan}
                      disabled={saving}
                      onChange={(e) => patchUser(u.id, { plan: e.target.value as UserPlan })}
                      className={fieldClass()}
                    >
                      {PLAN_OPTIONS.map((p) => (
                        <option key={p} value={p}>
                          {p}
                        </option>
                      ))}
                    </select>
                  </td>
                  <td className="py-2.5 pr-4">
                    <Pill color={u.is_active ? "good" : "crit"}>{u.is_active ? "active" : "deactivated"}</Pill>
                  </td>
                  <td className="py-2.5 pr-4 text-sub font-mono text-[12.5px]">
                    {new Date(u.created_at).toLocaleDateString()}
                  </td>
                  <td className="py-2.5">
                    <button
                      type="button"
                      disabled={saving}
                      onClick={() => patchUser(u.id, { is_active: !u.is_active })}
                      className="text-[13px] underline bg-transparent border-none cursor-pointer p-0 text-sub hover:text-ink"
                    >
                      {u.is_active ? "Deactivate" : "Reactivate"}
                    </button>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </Panel>
  );
}
