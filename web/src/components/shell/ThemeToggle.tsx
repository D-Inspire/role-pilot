"use client";

import { useEffect, useState } from "react";
import { FiMonitor, FiMoon, FiSun } from "react-icons/fi";

type Theme = "system" | "light" | "dark";
const ORDER: Theme[] = ["system", "light", "dark"];

export function ThemeToggle() {
  const [theme, setTheme] = useState<Theme>("system");
  useEffect(() => {
    try {
      const t = localStorage.getItem("rp-theme");
      if (t === "light" || t === "dark") setTheme(t);
    } catch { /* storage unavailable */ }
  }, []);
  const next = () => {
    const t = ORDER[(ORDER.indexOf(theme) + 1) % ORDER.length]!;
    setTheme(t);
    try {
      if (t === "system") { localStorage.removeItem("rp-theme"); delete document.documentElement.dataset.theme; }
      else { localStorage.setItem("rp-theme", t); document.documentElement.dataset.theme = t; }
    } catch { document.documentElement.dataset.theme = t === "system" ? "" : t; }
  };
  const Icon = theme === "dark" ? FiMoon : theme === "light" ? FiSun : FiMonitor;
  return (
    <button onClick={next} className="inline-flex min-h-11 items-center gap-2 rounded-md px-3 text-sm text-text-muted
      hover:bg-surface-muted" aria-label={`Theme: ${theme}. Switch theme`}>
      <Icon aria-hidden="true" /> <span className="capitalize">{theme}</span>
    </button>
  );
}
