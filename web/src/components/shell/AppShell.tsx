"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import {
  FiActivity,
  FiBarChart2,
  FiBell,
  FiBook,
  FiBriefcase,
  FiCalendar,
  FiCheckSquare,
  FiChevronsLeft,
  FiChevronsRight,
  FiCompass,
  FiEdit,
  FiHome,
  FiLayout,
  FiLink,
  FiLogOut,
  FiMail,
  FiMenu,
  FiSend,
  FiSettings,
  FiUser,
  FiX,
} from "react-icons/fi";

import { EmergencyPause } from "@/components/shell/EmergencyPause";
import { ThemeToggle } from "@/components/shell/ThemeToggle";
import { BrandMark } from "@/components/ui/BrandMark";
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
  { href: "/applicant", label: "Applicant Details", icon: FiUser },
  { href: "/settings/mailboxes", label: "Mailboxes", icon: FiMail },
  { href: "/settings/cv-design", label: "CV Design", icon: FiLayout },
  { href: "/accounts", label: "Connected Accounts", icon: FiLink },
  { href: "/services", label: "API & Services", icon: FiActivity },
  { href: "/settings", label: "Settings and Privacy", icon: FiSettings },
];

const COLLAPSE_KEY = "rp-sidebar-collapsed";

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const [open, setOpen] = useState(false);
  const [collapsed, setCollapsed] = useState(false);
  // Read after mount so the server render and first client render match.
  useEffect(() => {
    try { setCollapsed(localStorage.getItem(COLLAPSE_KEY) === "1"); } catch { /* storage unavailable */ }
  }, []);
  const { data: unread } = useApi<Notification[]>("/notifications?unread_only=true", { refreshInterval: 60_000 });

  const signOut = async () => {
    try { await api.post("/auth/logout"); } finally {
      useAuth.getState().setToken(null);
      router.replace("/login");
    }
  };

  const toggleCollapsed = () => {
    setCollapsed((c) => {
      try { localStorage.setItem(COLLAPSE_KEY, c ? "0" : "1"); } catch { /* storage unavailable */ }
      return !c;
    });
  };

  // The most specific match wins, so /settings/mailboxes highlights Mailboxes rather than Settings too.
  const activeHref = NAV.map((n) => n.href).filter((h) => pathname === h || pathname.startsWith(`${h}/`))
    .sort((a, b) => b.length - a.length)[0];

  const renderNav = (compact: boolean) => (
    <nav aria-label="Main">
      <ul className="space-y-1">
        {NAV.map(({ href, label, icon: Icon }) => {
          const active = href === activeHref;
          return (
            <li key={href}>
              <Link href={href} onClick={() => setOpen(false)} aria-current={active ? "page" : undefined}
                title={compact ? label : undefined}
                className={`flex min-h-11 items-center gap-3 rounded-md text-sm no-underline transition-colors
                  duration-fast ${compact ? "justify-center px-0" : "px-3"}
                  ${active ? "bg-primary-soft font-semibold text-text" : "text-text-muted hover:bg-surface-muted"}`}>
                <Icon aria-hidden="true" className={`shrink-0 ${active ? "text-primary" : ""}`} />
                <span className={compact ? "sr-only" : "truncate"}>{label}</span>
              </Link>
            </li>
          );
        })}
      </ul>
    </nav>
  );

  // Fixed frame: the sidebar and top bar stay put; the nav list and the page body each scroll on their own.
  return (
    <div className="flex h-dvh overflow-hidden">
      <aside id="sidebar" aria-label="Sidebar"
        className={`hidden shrink-0 flex-col border-r border-border bg-surface transition-[width] duration-base
          lg:flex ${collapsed ? "w-[72px]" : "w-[260px]"}`}>
        <div className={`flex shrink-0 items-center gap-2 p-4 ${collapsed ? "justify-center" : "justify-between"}`}>
          {!collapsed && (
            <Link href="/dashboard" className="flex items-center gap-2 truncate px-3 text-lg font-semibold text-text no-underline"><BrandMark />RolePilot</Link>
          )}
          <button onClick={toggleCollapsed} aria-expanded={!collapsed} aria-controls="sidebar"
            aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
            title={collapsed ? "Expand sidebar" : "Collapse sidebar"}
            className="inline-flex min-h-11 min-w-11 items-center justify-center rounded-md text-text-muted
              hover:bg-surface-muted">
            {collapsed ? <FiChevronsRight aria-hidden="true" /> : <FiChevronsLeft aria-hidden="true" />}
          </button>
        </div>
        <div className="min-h-0 flex-1 overflow-y-auto px-4 pb-4">{renderNav(collapsed)}</div>
      </aside>
      {open && (
        <div className="fixed inset-0 z-40 bg-text/30 lg:hidden" onClick={() => setOpen(false)}>
          <aside className="flex h-full w-72 flex-col bg-surface p-4" onClick={(e) => e.stopPropagation()}
            aria-label="Menu">
            <button onClick={() => setOpen(false)} className="mb-4 min-h-11 shrink-0 self-start px-3"
              aria-label="Close menu"><FiX /></button>
            <div className="min-h-0 flex-1 overflow-y-auto">{renderNav(false)}</div>
          </aside>
        </div>
      )}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="z-30 flex shrink-0 flex-wrap items-center justify-between gap-2 border-b border-border
          bg-bg px-4 py-2">
          <div className="flex items-center gap-2">
            <button className="min-h-11 px-2 lg:hidden" onClick={() => setOpen(true)} aria-label="Open menu">
              <FiMenu />
            </button>
            <span className="flex items-center gap-2 font-semibold lg:hidden"><BrandMark size={24} />RolePilot</span>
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
        {/* Focusable so keyboard users can scroll it with the arrow keys (it is its own scroll region). */}
        <main id="main" tabIndex={0} className="min-h-0 flex-1 overflow-y-auto focus:outline-none
          focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-primary">
          <div className="mx-auto w-full max-w-6xl p-4 sm:p-6">{children}</div>
        </main>
      </div>
    </div>
  );
}
