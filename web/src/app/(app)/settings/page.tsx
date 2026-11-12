"use client";

import { useEffect, useState } from "react";

import { Button } from "@/components/ui/Button";
import { Card, PageHeader } from "@/components/ui/Card";
import { ConfirmDialog } from "@/components/ui/ConfirmDialog";
import { Notice, Skeleton } from "@/components/ui/Feedback";
import { Checkbox, Input, PasswordInput, Select, Textarea } from "@/components/ui/Field";
import { api, errorMessage } from "@/lib/api/client";
import { useApi } from "@/lib/api/hooks";
import type { Fact, PolicySummary, User } from "@/lib/api/types";

const DAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"];
const CATEGORIES = ["contact_info", "financial", "government_id", "health", "relationships"];
const FACT_KEYS = ["full_name", "email", "phone", "location", "portfolio_url", "github_url", "linkedin_url", "current_title",
  "years_experience", "work_authorization", "sponsorship_needed", "salary_expectation", "notice_period"];
const csv = (s: string) => s.split(",").map((x) => x.trim()).filter(Boolean);

function useStatus() {
  const [msg, setMsg] = useState<{ tone: "success" | "danger"; text: string } | null>(null);
  const run = async (fn: () => Promise<unknown>, ok = "Saved.") => {
    setMsg(null);
    try { await fn(); setMsg({ tone: "success", text: ok }); } catch (e) { setMsg({ tone: "danger", text: errorMessage(e) }); }
  };
  return { msg, run, node: msg && <Notice tone={msg.tone}>{msg.text}</Notice> };
}

function ProfileSettings({ user, refresh }: { user: User; refresh: () => void }) {
  const [form, setForm] = useState({
    display_name: user.display_name, professional_description: user.professional_description ?? "",
    target_audience: user.target_audience ?? "", preferred_tone: user.preferred_tone, timezone: user.timezone,
    reading_level: user.reading_level, default_length: user.default_length,
    posting_frequency_per_week: user.posting_frequency_per_week,
    window_start: (user.publishing_windows[0] as { start?: string } | undefined)?.start ?? "",
    window_end: (user.publishing_windows[0] as { end?: string } | undefined)?.end ?? "",
    excluded_days: user.excluded_days as string[],
  });
  const s = useStatus();
  const save = () => s.run(async () => {
    const { window_start, window_end, ...rest } = form;
    await api.patch("/settings", { ...rest, posting_frequency_per_week: Number(rest.posting_frequency_per_week),
      publishing_windows: window_start && window_end ? [{ start: window_start, end: window_end }] : [] });
    refresh();
  });
  return (
    <Card title="Profile and writing">
      <div className="grid gap-4 sm:grid-cols-2">
        <Input label="Display name" value={form.display_name} onChange={(e) => setForm({ ...form, display_name: e.target.value })} />
        <Input label="Timezone" value={form.timezone} onChange={(e) => setForm({ ...form, timezone: e.target.value })} hint="IANA name, e.g. Africa/Lagos" />
        <div className="sm:col-span-2"><Textarea label="Professional description" rows={2} value={form.professional_description}
          onChange={(e) => setForm({ ...form, professional_description: e.target.value })} /></div>
        <Input label="Target audience" value={form.target_audience} onChange={(e) => setForm({ ...form, target_audience: e.target.value })} />
        <Select label="Tone" value={form.preferred_tone} onChange={(e) => setForm({ ...form, preferred_tone: e.target.value })}
          options={["thoughtful", "practical", "conversational", "authoritative"].map((v) => ({ value: v, label: v }))} />
        <Select label="Reading level" value={form.reading_level} onChange={(e) => setForm({ ...form, reading_level: e.target.value })}
          options={["general", "professional", "expert"].map((v) => ({ value: v, label: v }))} />
        <Select label="Default length" value={form.default_length} onChange={(e) => setForm({ ...form, default_length: e.target.value })}
          options={["short", "medium", "long"].map((v) => ({ value: v, label: v }))} />
        <Input label="Posts per week" type="number" min={0} max={50} value={form.posting_frequency_per_week}
          onChange={(e) => setForm({ ...form, posting_frequency_per_week: Number(e.target.value) })} />
        <div className="grid grid-cols-2 gap-2">
          <Input label="Window start" type="time" value={form.window_start} onChange={(e) => setForm({ ...form, window_start: e.target.value })} />
          <Input label="Window end" type="time" value={form.window_end} onChange={(e) => setForm({ ...form, window_end: e.target.value })} />
        </div>
        <fieldset className="sm:col-span-2">
          <legend className="text-sm font-medium">Excluded days</legend>
          <div className="mt-1 flex flex-wrap gap-3">{DAYS.map((d) => (
            <Checkbox key={d} label={d} checked={form.excluded_days.includes(d)} onChange={(e) => setForm({ ...form,
              excluded_days: e.target.checked ? [...form.excluded_days, d] : form.excluded_days.filter((x) => x !== d) })} />))}</div>
        </fieldset>
      </div>
      <div className="mt-4 space-y-2"><Button onClick={save}>Save</Button>{s.node}</div>
    </Card>
  );
}

function ChangePassword() {
  const empty = { current_password: "", new_password: "", confirm: "" };
  const [form, setForm] = useState(empty);
  const [busy, setBusy] = useState(false);
  const s = useStatus();
  const mismatch = !!form.confirm && form.confirm !== form.new_password;
  const ready = !!form.current_password && form.new_password.length >= 12 && form.confirm === form.new_password;
  const save = async () => {
    setBusy(true);
    await s.run(async () => {
      await api.post("/auth/password/change", { current_password: form.current_password, new_password: form.new_password });
      setForm(empty);
    }, "Password changed. You've been signed out on your other devices.");
    setBusy(false);
  };
  return (
    <Card title="Password">
      <div className="grid gap-4 sm:grid-cols-3">
        <PasswordInput label="Current password" autoComplete="current-password" value={form.current_password}
          onChange={(e) => setForm({ ...form, current_password: e.target.value })} />
        <PasswordInput label="New password" autoComplete="new-password" hint="At least 12 characters"
          value={form.new_password} onChange={(e) => setForm({ ...form, new_password: e.target.value })} />
        <PasswordInput label="Repeat new password" autoComplete="new-password" value={form.confirm}
          error={mismatch ? "Passwords don't match" : undefined} onChange={(e) => setForm({ ...form, confirm: e.target.value })} />
      </div>
      <div className="mt-4 space-y-2">
        <Button onClick={save} disabled={!ready} loading={busy}>Change password</Button>
        {s.node}
      </div>
    </Card>
  );
}

function PolicySettings({ user }: { user: User }) {
  const { data, mutate } = useApi<PolicySummary>("/publishing/policy");
  const [p, setP] = useState<PolicySummary | null>(null);
  const s = useStatus();
  useEffect(() => { if (data) setP(data); }, [data]);
  if (!p) return <Skeleton />;
  const toggle = (key: "auto_platforms" | "auto_categories", v: string, on: boolean) =>
    setP({ ...p, [key]: on ? [...p[key], v] : p[key].filter((x) => x !== v) });
  return (
    <Card title="Publishing policy">
      <Notice>Automatic publishing is <strong>{data?.auto_publish_enabled ? "on" : "off"}</strong>. When on, only drafts that pass
        every check, in the categories and platforms you choose, inside your windows, publish without you. High-risk,
        personal-experience and sensitive posts always need your approval.</Notice>
      {!user.onboarding_state.completed && <p className="mt-2 text-sm text-warning-text">Finish onboarding before enabling automatic publishing.</p>}
      <div className="mt-4 grid gap-4 sm:grid-cols-2">
        <Select label="Mode" value={p.mode} onChange={(e) => setP({ ...p, mode: e.target.value as PolicySummary["mode"] })} options={[
          { value: "manual", label: "Manual — every post needs approval" },
          { value: "conditional", label: "Conditional — chosen low-risk categories" },
          { value: "hybrid", label: "Hybrid — routine posts automatic" }]} />
        <Select label="Highest risk allowed for automatic posts" value={p.max_auto_risk}
          onChange={(e) => setP({ ...p, max_auto_risk: e.target.value })} options={[{ value: "low", label: "Low only" }, { value: "medium", label: "Low and medium" }]} />
        <fieldset><legend className="text-sm font-medium">Platforms for automatic posts</legend>
          <div className="mt-1 flex gap-3">{["linkedin", "facebook", "x"].map((v) => (
            <Checkbox key={v} label={v} checked={p.auto_platforms.includes(v)} onChange={(e) => toggle("auto_platforms", v, e.target.checked)} />))}</div></fieldset>
        <fieldset><legend className="text-sm font-medium">Categories for automatic posts</legend>
          <div className="mt-1 flex flex-wrap gap-3">{["tutorial", "explainer", "analysis", "discussion"].map((v) => (
            <Checkbox key={v} label={v} checked={p.auto_categories.includes(v)} onChange={(e) => toggle("auto_categories", v, e.target.checked)} />))}</div></fieldset>
        <Checkbox label="Enable automatic publishing" checked={p.auto_publish_enabled}
          onChange={(e) => setP({ ...p, auto_publish_enabled: e.target.checked })} />
      </div>
      <div className="mt-4 space-y-2">
        <Button onClick={() => s.run(async () => {
          await api.put("/publishing/policy", { mode: p.mode, auto_publish_enabled: p.auto_publish_enabled, auto_platforms: p.auto_platforms,
            auto_categories: p.auto_categories, max_auto_risk: p.max_auto_risk });
          await mutate();
        }, "Policy saved. Earlier automatic approvals were re-evaluated.")}>Save policy</Button>
        {s.node}
      </div>
    </Card>
  );
}

function IntegrationAndNotifications({ user, refresh }: { user: User; refresh: () => void }) {
  const s = useStatus();
  const integ = user.integration_settings as Record<string, { enabled?: boolean; paused?: boolean }>;
  const prefs = user.notification_preferences as { push_enabled?: boolean; email_enabled?: boolean };
  return (
    <Card title="Integrations and notifications">
      <div className="space-y-2">{["linkedin", "facebook", "x"].map((pl) => (
        <div key={pl} className="flex flex-wrap items-center gap-4">
          <span className="w-24 font-medium">{pl}</span>
          <Checkbox label="Enabled" checked={integ[pl]?.enabled !== false} onChange={(e) => s.run(async () => {
            await api.patch("/settings", { integration_settings: { [pl]: { enabled: e.target.checked } } }); refresh(); })} />
          <Checkbox label="Paused" checked={!!integ[pl]?.paused} onChange={(e) => s.run(async () => {
            await api.patch("/settings", { integration_settings: { [pl]: { paused: e.target.checked } } }); refresh(); })} />
        </div>))}</div>
      <div className="mt-4 flex flex-wrap gap-4">
        <Checkbox label="Push notifications (mobile)" checked={prefs.push_enabled !== false} onChange={(e) => s.run(async () => {
          await api.patch("/settings", { notification_preferences: { ...prefs, push_enabled: e.target.checked } }); refresh(); })} />
        <Checkbox label="Email for warnings" checked={!!prefs.email_enabled} onChange={(e) => s.run(async () => {
          await api.patch("/settings", { notification_preferences: { ...prefs, email_enabled: e.target.checked } }); refresh(); })} />
      </div>
      <div className="mt-2">{s.node}</div>
    </Card>
  );
}

function Facts() {
  const { data, mutate } = useApi<Fact[]>("/profile/facts");
  const [key, setKey] = useState(FACT_KEYS[0]!);
  const [value, setValue] = useState("");
  const s = useStatus();
  return (
    <Card title="Verified application facts">
      <p className="text-sm text-text-muted">Facts you provide are the only personal details RolePilot puts in applications. Stored encrypted.
        Sensitive answers (work authorization, sponsorship, salary) are still shown for review before any submission.</p>
      <ul className="mt-3 divide-y divide-border text-sm">{(data ?? []).map((f) => (
        <li key={f.fact_key} className="flex items-center justify-between gap-2 py-2"><span><strong>{f.label}:</strong> {f.value}</span>
          <Button size="sm" variant="quiet" onClick={() => s.run(async () => { await api.delete(`/profile/facts/${f.fact_key}`); await mutate(); }, "Removed.")}>Remove</Button></li>))}</ul>
      <div className="mt-3 grid gap-2 sm:grid-cols-[200px_1fr_auto] sm:items-end">
        <Select label="Fact" value={key} onChange={(e) => setKey(e.target.value)} options={FACT_KEYS.map((k) => ({ value: k, label: k.replace(/_/g, " ") }))} />
        <Input label="Value" value={value} onChange={(e) => setValue(e.target.value)} />
        <Button onClick={() => s.run(async () => { await api.put("/profile/facts", { fact_key: key, value }); setValue(""); await mutate(); })}
          disabled={!value.trim()}>Save fact</Button>
      </div>
      <div className="mt-2">{s.node}</div>
    </Card>
  );
}

function Privacy({ user, refresh }: { user: User; refresh: () => void }) {
  const { data } = useApi<{ stored: Record<string, number>; providers_receiving_data: Record<string, unknown>; retention: string }>("/privacy/summary");
  const [cats, setCats] = useState<string[]>(user.excluded_categories as string[]);
  const [keywords, setKeywords] = useState((user.excluded_keywords as string[]).join(", "));
  const [exclusions, setExclusions] = useState((user.research_exclusions as string[]).join(", "));
  const [confirm, setConfirm] = useState(false);
  const s = useStatus();
  return (
    <Card title="Privacy">
      {data && (
        <div className="text-sm">
          <p>Stored: {Object.entries(data.stored).map(([k, v]) => `${v} ${k.replace("_", " ")}`).join(" · ")}</p>
          <p className="mt-1 text-text-muted">AI: {String(data.providers_receiving_data.ai)} · Embeddings: {String(data.providers_receiving_data.embeddings)}</p>
          <p className="mt-1 text-text-muted">{String(data.providers_receiving_data.what_is_sent)}</p>
          <p className="mt-1 text-text-muted">{data.retention}</p>
        </div>
      )}
      <fieldset className="mt-4"><legend className="text-sm font-medium">Exclude these categories from analysis (credentials are always excluded)</legend>
        <div className="mt-1 flex flex-wrap gap-3">{CATEGORIES.map((c) => (
          <Checkbox key={c} label={c.replace("_", " ")} checked={cats.includes(c)}
            onChange={(e) => setCats(e.target.checked ? [...cats, c] : cats.filter((x) => x !== c))} />))}</div></fieldset>
      <div className="mt-3 grid gap-3 sm:grid-cols-2">
        <Input label="Exclude messages containing" value={keywords} onChange={(e) => setKeywords(e.target.value)} hint="Comma-separated" />
        <Input label="Never research topics about" value={exclusions} onChange={(e) => setExclusions(e.target.value)} hint="Comma-separated" />
      </div>
      <div className="mt-4 flex flex-wrap gap-2">
        <Button onClick={() => s.run(async () => { await api.patch("/settings", { excluded_categories: cats, excluded_keywords: csv(keywords),
          research_exclusions: csv(exclusions) }); refresh(); }, "Saved. New rules apply to future imports and research.")}>Save privacy settings</Button>
        <Button variant="danger" onClick={() => setConfirm(true)}>Delete generated profile & knowledge base</Button>
      </div>
      <div className="mt-2">{s.node}</div>
      <ConfirmDialog open={confirm} title="Delete your generated profile?" confirmLabel="Delete" destructive onCancel={() => setConfirm(false)}
        onConfirm={() => { setConfirm(false); void s.run(() => api.post("/privacy/delete-derived", undefined, { params: { confirm: true } }),
          "Profile claims, pillars, versions and embeddings were deleted. Imported conversations remain until you delete them in My Knowledge."); }}>
        <p>Claims, pillars, profile history and the searchable index (including embeddings) are deleted. Your imported conversations stay
          until you delete them separately. This can’t be undone.</p>
      </ConfirmDialog>
    </Card>
  );
}

export default function SettingsPage() {
  const { data: user, mutate } = useApi<User>("/settings");
  if (!user) return <Skeleton lines={10} />;
  return (
    <>
      <PageHeader title="Settings and Privacy" />
      <div className="space-y-6">
        <ProfileSettings user={user} refresh={() => mutate()} />
        <ChangePassword />
        <PolicySettings user={user} />
        <IntegrationAndNotifications user={user} refresh={() => mutate()} />
        <Facts />
        <Privacy user={user} refresh={() => mutate()} />
      </div>
    </>
  );
}
