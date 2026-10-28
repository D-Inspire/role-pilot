"use client";

import { useEffect, useState } from "react";

import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, PageHeader } from "@/components/ui/Card";
import { Notice, Skeleton } from "@/components/ui/Feedback";
import { Checkbox, Input } from "@/components/ui/Field";
import { api, errorMessage } from "@/lib/api/client";
import { useApi } from "@/lib/api/hooks";
import type { Asset, JobPreferences } from "@/lib/api/types";
import { formatDate } from "@/lib/format";

const csv = (s: string) => s.split(",").map((x) => x.trim()).filter(Boolean);
const FAMILIES = ["frontend", "backend", "full_stack", "python", "javascript", "ai", "data", "qa", "devops", "security", "support", "mobile", "software"];
const WORK = ["full_time", "part_time", "contract", "internship"];
const LEVELS = ["intern", "junior", "mid", "senior", "lead"];

export default function JobPreferencesPage() {
  const { data, mutate } = useApi<JobPreferences>("/jobs/preferences");
  const { data: assets, mutate: refreshAssets } = useApi<Asset[]>("/assets");
  const [f, setF] = useState<Record<string, string | boolean | string[]>>({});
  const [msg, setMsg] = useState<{ tone: "success" | "danger"; text: string } | null>(null);

  useEffect(() => {
    if (!data) return;
    setF({ include_terms: data.include_terms.join(", "), exclude_terms: data.exclude_terms.join(", "),
      blocked_employers: data.blocked_employers.join(", "), user_country: data.user_country ?? "", timezone: data.timezone,
      salary_floor: data.salary_floor?.toString() ?? "", salary_currency: data.salary_currency ?? "", run_times: data.run_times.join(", "),
      schedule_enabled: data.schedule_enabled, role_families: data.role_families as string[], work_types: data.work_types as string[],
      seniority: data.seniority as string[] });
  }, [data]);
  if (!data || !("timezone" in f)) return <Skeleton lines={10} />;

  const toggle = (key: string, v: string, on: boolean) => {
    const cur = f[key] as string[];
    setF({ ...f, [key]: on ? [...cur, v] : cur.filter((x) => x !== v) });
  };
  const run = async (fn: () => Promise<unknown>, ok: string) => {
    setMsg(null);
    try { await fn(); await mutate(); setMsg({ tone: "success", text: ok }); } catch (e) { setMsg({ tone: "danger", text: errorMessage(e) }); }
  };
  const save = () => run(() => api.put("/jobs/preferences", {
    include_terms: csv(f.include_terms as string), exclude_terms: csv(f.exclude_terms as string),
    blocked_employers: csv(f.blocked_employers as string), user_country: (f.user_country as string) || null, timezone: f.timezone,
    salary_floor: f.salary_floor ? Number(f.salary_floor) : null, salary_currency: (f.salary_currency as string).toUpperCase() || null,
    run_times: csv(f.run_times as string), schedule_enabled: f.schedule_enabled, role_families: f.role_families,
    work_types: f.work_types, seniority: f.seniority }), "Preferences saved and jobs re-scored.");
  const upload = async (file: File) => {
    const form = new FormData();
    form.append("file", file);
    await run(async () => { await api.post("/assets", form); await refreshAssets(); await api.post("/jobs/preferences/refresh-skills"); },
      "CV uploaded (encrypted). Skills refreshed.");
  };

  const set = (k: string) => (e: React.ChangeEvent<HTMLInputElement>) => setF({ ...f, [k]: e.target.value });
  return (
    <>
      <PageHeader title="Job preferences" description="Hard filters always win over scores. Feedback never changes these rules silently." />
      {msg && <div className="mb-4"><Notice tone={msg.tone}>{msg.text}</Notice></div>}
      <div className="space-y-6">
        <Card title="What you're looking for">
          <div className="grid gap-4 sm:grid-cols-2">
            <Input label="Include terms" value={f.include_terms as string} onChange={set("include_terms")} hint="Comma-separated, e.g. React, Python" />
            <Input label="Exclude terms (hard filter)" value={f.exclude_terms as string} onChange={set("exclude_terms")} hint="e.g. unpaid, commission only" />
            <Input label="Blocked employers" value={f.blocked_employers as string} onChange={set("blocked_employers")} />
            <Input label="Your country" value={f.user_country as string} onChange={set("user_country")} hint="Used to check location eligibility, e.g. Nigeria" />
            <Input label="Salary floor" type="number" value={f.salary_floor as string} onChange={set("salary_floor")} />
            <Input label="Currency" value={f.salary_currency as string} onChange={set("salary_currency")} maxLength={3} hint="ISO code, e.g. USD" />
          </div>
          {[["Role families", "role_families", FAMILIES], ["Work types", "work_types", WORK], ["Seniority", "seniority", LEVELS]].map(([label, key, opts]) => (
            <fieldset key={key as string} className="mt-4"><legend className="text-sm font-medium">{label as string}</legend>
              <div className="mt-1 flex flex-wrap gap-3">{(opts as string[]).map((o) => (
                <Checkbox key={o} label={o.replace("_", " ")} checked={(f[key as string] as string[]).includes(o)}
                  onChange={(e) => toggle(key as string, o, e.target.checked)} />))}</div></fieldset>))}
        </Card>
        <Card title="Schedule">
          <div className="grid gap-4 sm:grid-cols-2">
            <Input label="Timezone" value={f.timezone as string} onChange={set("timezone")} />
            <Input label="Run times (local)" value={f.run_times as string} onChange={set("run_times")} hint="Twice daily by default, e.g. 08:00, 18:00" />
            <Checkbox label="Run scheduled searches" checked={f.schedule_enabled as boolean} onChange={(e) => setF({ ...f, schedule_enabled: e.target.checked })} />
          </div>
          <p className="mt-2 text-sm text-text-muted">Next runs: {(data.next_runs ?? []).map((t) => formatDate(t)).join(" · ") || "paused"}</p>
          <div className="mt-3 flex flex-wrap gap-2">
            <Button size="sm" variant="secondary" onClick={() => run(() => api.post("/jobs/pause", { scope: "discovery", paused: !data.discovery_paused }), "Updated.")}>
              {data.discovery_paused ? "Resume discovery" : "Pause discovery"}</Button>
            <Button size="sm" variant="secondary" onClick={() => run(() => api.post("/jobs/pause", { scope: "submissions", paused: !data.submissions_paused }), "Updated.")}>
              {data.submissions_paused ? "Resume submissions" : "Pause submissions"}</Button>
          </div>
        </Card>
        <Button onClick={save}>Save preferences</Button>
        <Card title="Skills used for matching" actions={<Button size="sm" variant="secondary"
          onClick={() => run(() => api.post("/jobs/preferences/refresh-skills"), "Skills refreshed from your approved profile and CV.")}>Refresh from profile</Button>}>
          <div className="flex flex-wrap gap-1.5">{(data.job_skills as { skill: string; source: string }[]).map((s) => (
            <Badge key={s.skill} tone={s.source === "interest" ? "neutral" : "info"} icon={s.source === "interest" ? "dot" : "check"}>
              {s.skill} · {s.source === "interest" ? "interest (not matched)" : s.source}</Badge>))}</div>
        </Card>
        <Card title="Your CVs">
          <label className="text-sm font-medium" htmlFor="cv">Upload CV (.pdf, .docx, .txt, .md — max 5 MB)</label>
          <input id="cv" type="file" accept=".pdf,.docx,.txt,.md" className="mt-1 block text-sm"
            onChange={(e) => e.target.files?.[0] && upload(e.target.files[0])} />
          <ul className="mt-3 divide-y divide-border text-sm">{(assets ?? []).map((a) => (
            <li key={a.id} className="flex items-center justify-between py-2">{a.filename}{a.is_default_resume && " (default)"}
              <Button size="sm" variant="danger" onClick={() => run(async () => {
                await api.delete(`/assets/${a.id}`, { params: { confirm: true } }); await refreshAssets(); }, "Deleted. Download links stopped working.")}>Delete</Button></li>))}</ul>
        </Card>
      </div>
    </>
  );
}
