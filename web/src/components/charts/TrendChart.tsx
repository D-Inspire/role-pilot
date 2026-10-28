"use client";

import { BarElement, CategoryScale, Chart as ChartJS, Legend, LinearScale, LineElement, PointElement, Tooltip } from "chart.js";
import { useEffect, useState } from "react";
import { Bar } from "react-chartjs-2";

ChartJS.register(CategoryScale, LinearScale, BarElement, LineElement, PointElement, Tooltip, Legend);

/** Reads token colors from CSS variables so charts follow light/dark (§D.3.7: primary, accent, info only). */
function cssColor(name: string, alpha = 1) {
  if (typeof window === "undefined") return "rgba(0,0,0,0)";
  const v = getComputedStyle(document.documentElement).getPropertyValue(`--color-${name}`).trim().split(" ").join(",");
  return `rgba(${v},${alpha})`;
}

export function TrendChart({ labels, published, engagement }: { labels: string[]; published: number[]; engagement: number[] }) {
  const [, force] = useState(0);
  useEffect(() => {
    const m = window.matchMedia("(prefers-color-scheme: dark)");
    const fn = () => force((n) => n + 1);
    m.addEventListener("change", fn);
    return () => m.removeEventListener("change", fn);
  }, []);
  const reduce = typeof window !== "undefined" && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  return (
    <Bar aria-label="Published posts and engagement per week" role="img"
      data={{ labels, datasets: [
        { label: "Published", data: published, backgroundColor: cssColor("primary", 0.7), borderRadius: 4 },
        { label: "Engagement", data: engagement, backgroundColor: cssColor("accent", 0.6), borderRadius: 4 },
      ] }}
      options={{ animation: reduce ? false : undefined, responsive: true,
        plugins: { legend: { labels: { color: cssColor("text-muted") } } },
        scales: { x: { grid: { color: cssColor("border") }, ticks: { color: cssColor("text-muted") } },
          y: { grid: { color: cssColor("border") }, ticks: { color: cssColor("text-muted") }, beginAtZero: true } } }} />
  );
}
