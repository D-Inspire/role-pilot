"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useState } from "react";
import {
  FiBarChart2,
  FiBell,
  FiBook,
  FiBriefcase,
  FiCalendar,
  FiCheckSquare,
  FiCompass,
  FiEdit,
  FiHome,
  FiLink,
  FiLogOut,
  FiMenu,
  FiSend,
  FiSettings,
  FiX,
} from "react-icons/fi";

import { EmergencyPause } from "@/components/shell/EmergencyPause";
import { ThemeToggle } from "@/components/shell/ThemeToggle";
import { api } from "@/lib/api/client";
import { useApi } from "@/lib/api/hooks";
import type { Notification } from "@/lib/api/types";
import { useAuth } from "@/lib/auth/store";

// Main navigation (§6.1) + Remote Jobs (§B.7.1).
const NAV = [
  { href: "/dashboard", label: "Dashboard", icon: FiHome },
  { href: "/knowledge", label: "My Knowledge", icon: FiBook },
  { href: "/topics", label: "Discover Topics", icon: FiCompass },
  { href: "/studio", label: "Content Studio", icon: FiEdit },
  { href: "/approvals", label: "Approval Queue", icon: FiCheckSquare },
  { href: "/calendar", label: "Content Calendar", icon: FiCalendar },
  { href: "/published", label: "Published Posts", icon: FiSend },
  { href: "/analytics", label: "Analytics", icon: FiBarChart2 },
  { href: "/jobs", label: "Remote Jobs", icon: FiBriefcase },
  { href: "/accounts", label: "Connected Accounts", icon: FiLink },
  { href: "/settings", label: "Settings and Privacy", icon: FiSettings },
];

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const [open, setOpen] = useState(false);
  const { data: unread } = useApi<Notification[]>("/notifications?unread_only=true", { refreshInterval: 60_000 });

  const signOut = async () => {
    try { await api.post("/auth/logout"); } finally {
      useAuth.getState().setToken(null);
      router.replace("/login");
    }
  };

  const nav = (
    <nav aria-label="Main">
      <ul className="space-y-1">
        {NAV.map(({ href, label, icon: Icon }) => {
          const active = pathname === href || pathname.startsWith(`${href}/`);
          return (
            <li key={href}>
              <Link href={href} onClick={() => setOpen(false)} aria-current={active ? "page" : undefined}
                className={`flex min-h-11 items-center gap-3 rounded-md px-3 text-sm no-underline transition-colors
                  duration-fast ${active ? "bg-primary-soft font-semibold text-text" : "text-text-muted hover:bg-surface-muted"}`}>
                <Icon aria-hidden="true" className={active ? "text-primary" : ""} /> {label}
              </Link>
            </li>
          );
        })}
      </ul>
    </nav>
  );

  return (
    <div className="min-h-screen lg:grid lg:grid-cols-[260px_1fr]">
      <aside className="hidden border-r border-border bg-surface p-4 lg:block">
        <Link href="/dashboard" className="mb-6 block px-3 text-lg font-semibold text-text no-underline">RolePilot</Link>
        {nav}
      </aside>
      {open && (
        <div className="fixed inset-0 z-40 bg-text/30 lg:hidden" onClick={() => setOpen(false)}>
          <aside className="h-full w-72 bg-surface p-4" onClick={(e) => e.stopPropagation()} aria-label="Menu">
            <button onClick={() => setOpen(false)} className="mb-4 min-h-11 px-3" aria-label="Close menu"><FiX /></button>
            {nav}
          </aside>
        </div>
      )}
      <div className="min-w-0">
        <header className="sticky top-0 z-30 flex flex-wrap items-center justify-between gap-2 border-b border-border
          bg-bg/95 px-4 py-2 backdrop-blur">
          <div className="flex items-center gap-2">
            <button className="min-h-11 px-2 lg:hidden" onClick={() => setOpen(true)} aria-label="Open menu">
              <FiMenu />
            </button>
            <span className="font-semibold lg:hidden">RolePilot</span>
          </div>
          <div className="flex items-center gap-1">
            <EmergencyPause />
            <Link href="/notifications" className="relative inline-flex min-h-11 items-center px-3 text-text-muted"
              aria-label={`Notifications${unread?.length ? `, ${unread.length} unread` : ""}`}>
              <FiBell aria-hidden="true" />
              {!!unread?.length && (
                <span className="ml-1 rounded-full bg-primary px-1.5 text-xs text-on-primary">{unread.length}</span>
              )}
            </Link>
            <ThemeToggle />
            <button onClick={signOut} className="inline-flex min-h-11 items-center gap-2 px-3 text-sm text-text-muted"
              aria-label="Sign out"><FiLogOut aria-hidden="true" /></button>
          </div>
        </header>
        <main id="main" className="mx-auto w-full max-w-6xl p-4 sm:p-6">{children}</main>
      </div>
    </div>
  );
}
