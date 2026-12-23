"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";
import { NAV_ITEMS, APP_VERSION } from "@/lib/nav";
import { useTheme } from "@/components/theme-provider";

function SettingsIcon() {
  return (
    <svg
      width="15"
      height="15"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="2"
      aria-hidden="true"
    >
      <circle cx="12" cy="12" r="3"></circle>
      <path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z"></path>
    </svg>
  );
}

function MenuIcon() {
  return (
    <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
      <line x1="3" y1="6" x2="21" y2="6" />
      <line x1="3" y1="12" x2="21" y2="12" />
      <line x1="3" y1="18" x2="21" y2="18" />
    </svg>
  );
}

function CloseIcon() {
  return (
    <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
      <line x1="18" y1="6" x2="6" y2="18" />
      <line x1="6" y1="6" x2="18" y2="18" />
    </svg>
  );
}

/** The top bar shown only below the `md` breakpoint — logo + hamburger to open the nav drawer. */
export function MobileTopBar({ onOpen }: { onOpen: () => void }) {
  return (
    <div className="md:hidden fixed top-0 inset-x-0 z-30 h-14 bg-sidebar-bg border-b border-sidebar-border px-4 flex items-center justify-between">
      <div className="font-display font-extrabold text-[17px] tracking-tight">
        Proghive <span className="text-accent">KDP</span>
      </div>
      <button
        onClick={onOpen}
        aria-label="Open navigation"
        className="w-9 h-9 flex items-center justify-center rounded-lg text-ink"
      >
        <MenuIcon />
      </button>
    </div>
  );
}

export function Sidebar() {
  const pathname = usePathname();
  const { dark, toggle } = useTheme();
  const [open, setOpen] = useState(false);

  // Close the mobile drawer whenever the route changes (tapping a nav link should dismiss it).
  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setOpen(false);
  }, [pathname]);

  return (
    <>
      <MobileTopBar onOpen={() => setOpen(true)} />

      {open && (
        <div
          className="md:hidden fixed inset-0 bg-black/40 z-40"
          onClick={() => setOpen(false)}
          aria-hidden="true"
        />
      )}

      <div
        className={
          "w-[236px] flex-none bg-sidebar-bg border-r border-sidebar-border px-5 py-7 flex flex-col gap-6 " +
          "fixed inset-y-0 left-0 z-50 transition-transform duration-200 ease-out " +
          "md:static md:translate-x-0 md:z-auto " +
          (open ? "translate-x-0" : "-translate-x-full")
        }
      >
        <div className="flex items-center justify-between">
          <div className="font-display font-extrabold text-[19px] tracking-tight">
            Proghive <span className="text-accent">KDP</span>
          </div>
          <button
            onClick={() => setOpen(false)}
            aria-label="Close navigation"
            className="md:hidden w-8 h-8 flex items-center justify-center rounded-lg text-sub"
          >
            <CloseIcon />
          </button>
        </div>

        <div className="flex flex-col gap-0.5 flex-1 overflow-y-auto">
          {NAV_ITEMS.map((item) => {
            const active = pathname === item.href;
            return (
              <Link
                key={item.href}
                href={item.href}
                className={
                  "px-3 py-2.5 rounded-lg text-sm flex items-center justify-between " +
                  (active
                    ? "bg-accent-soft text-accent font-semibold"
                    : "text-sub hover:text-ink")
                }
              >
                <span>{item.label}</span>
                {!item.built && (
                  <span className="text-[10px] font-semibold tracking-wide uppercase text-sub/70">
                    soon
                  </span>
                )}
              </Link>
            );
          })}

          <div className="h-px bg-line my-2" />

          <Link
            href="/settings"
            className={
              "px-3 py-2.5 rounded-lg text-sm flex items-center gap-2 " +
              (pathname === "/settings" ? "bg-accent-soft text-accent font-semibold" : "text-sub hover:text-ink")
            }
          >
            <SettingsIcon />
            Settings
          </Link>
        </div>

        <div className="border-t border-line pt-3.5 flex flex-col gap-2">
          <div className="flex items-center justify-between">
            <span className="text-[13px] text-sub font-medium">{dark ? "Dark" : "Light"} mode</span>
            <button
              onClick={toggle}
              aria-label="Toggle dark mode"
              className="w-11 h-6 rounded-full border-none relative cursor-pointer p-0 flex-none"
              style={{ background: dark ? "var(--accent)" : "var(--track-bg)" }}
            >
              <span
                className="absolute top-0.5 w-5 h-5 rounded-full bg-white shadow-[0_1px_2px_rgba(0,0,0,0.3)] transition-[left]"
                style={{ left: dark ? "22px" : "2px" }}
              />
            </button>
          </div>
          <div className="text-[11px] text-sub/80">Proghive KDP Suite · {APP_VERSION}</div>
        </div>
      </div>
    </>
  );
}
