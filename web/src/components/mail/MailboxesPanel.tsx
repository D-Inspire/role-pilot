"use client";

import { useState } from "react";

import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { ConfirmDialog } from "@/components/ui/ConfirmDialog";
import { Notice, Skeleton } from "@/components/ui/Feedback";
import { Input, PasswordInput, Select } from "@/components/ui/Field";
import { api, errorMessage } from "@/lib/api/client";
import { useApi } from "@/lib/api/hooks";
import type { MailAccount, MailAccounts, MailSetupGuide } from "@/lib/api/types";
import { formatDate } from "@/lib/format";

type Method = "smtp" | "gmail" | "microsoft";
type Step = { text: string; url: string | null };
type Preset = { key: string; label: string; host: string; port: number; security: string; two_step_url: string | null;
  app_password_url: string | null; note: string };
type OAuthGuide = { title: string; summary: string; redirect_uri: string; scopes: string[]; steps: Step[] };

const PROVIDER_LABEL: Record<string, string> = { gmail: "Gmail", microsoft: "Outlook / Microsoft 365", smtp: "SMTP" };
const STATUS_TONE: Record<string, "success" | "warning" | "danger"> = { connected: "success", expired: "warning",
  revoked: "danger", error: "danger" };

function Steps({ steps }: { steps: Step[] }) {
  return (
    <ol className="list-decimal space-y-1 pl-5 text-sm">
      {steps.map((s) => <li key={s.text}>{s.text}{s.url && <> <a href={s.url} target="_blank" rel="noopener noreferrer">Open</a></>}</li>)}
    </ol>
  );
}

function Copyable({ label, value }: { label: string; value: string }) {
  const [copied, setCopied] = useState(false);
  return (
    <div className="text-sm">
      <p className="font-medium">{label}</p>
      <div className="mt-1 flex flex-wrap items-center gap-2">
        <code className="break-all rounded bg-surface-muted px-2 py-1 text-xs">{value}</code>
        <Button size="sm" variant="quiet" onClick={async () => {
          try { await navigator.clipboard.writeText(value); setCopied(true); } catch { setCopied(false); }
        }}>{copied ? "Copied" : "Copy"}</Button>
      </div>
    </div>
  );
}

function AccountRow({ a, applicantEmail, onChange }: { a: MailAccount; applicantEmail: string | null;
  onChange: (note?: string) => Promise<void> }) {
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [confirm, setConfirm] = useState(false);
  const [keepBoth, setKeepBoth] = useState(false);
  const act = async (label: string, fn: () => Promise<unknown>, note?: string) => {
    setBusy(label); setError(null);
    try { const r = await fn(); await onChange(note ?? (r as { data?: { message?: string } })?.data?.message); }
    catch (e) { setError(errorMessage(e)); } finally { setBusy(null); }
  };
  const mismatch = !!applicantEmail && applicantEmail.toLowerCase() !== a.email_address.toLowerCase() && !keepBoth;
  return (
    <li className="py-3">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="min-w-0">
          <p className="break-all font-medium">{a.email_address}</p>
          <p className="text-xs text-text-muted">{PROVIDER_LABEL[a.provider]}{a.smtp_host ? ` · ${a.smtp_host}:${a.smtp_port}` : ""}
            {a.last_verified_at && ` · checked ${formatDate(a.last_verified_at)}`}</p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {a.is_default && <Badge tone="info">Default</Badge>}
          <Badge tone={STATUS_TONE[a.status] ?? "neutral"}>{a.status === "connected" ? "Connected" : a.status === "expired"
            ? "Needs reconnecting" : a.status}</Badge>
        </div>
      </div>
      {a.last_error && <div className="mt-2"><Notice tone="warning">{a.last_error}</Notice></div>}
      {mismatch && (
        <div className="mt-2"><Notice tone="info" title="Different from the email on your CV">
          Your CV shows {applicantEmail}; applications would be sent from {a.email_address}.
          <div className="mt-2 flex flex-wrap gap-2">
            <Button size="sm" variant="secondary" loading={busy === "cv"} onClick={() => act("cv",
              () => api.put("/profile/applicant", { values: { email: a.email_address } }), `Your CV now shows ${a.email_address}.`)}>
              Use {a.email_address} on my CV</Button>
            <Button size="sm" variant="quiet" onClick={() => setKeepBoth(true)}>Keep both</Button>
          </div>
        </Notice></div>
      )}
      <div className="mt-2 flex flex-wrap gap-2">
        <Button size="sm" variant="secondary" loading={busy === "test"} onClick={() => act("test",
          () => api.post(`/mail-accounts/${a.id}/test`), "Checked — see the status above. Nothing was sent.")}>Test</Button>
        {!a.is_default && <Button size="sm" variant="quiet" loading={busy === "default"}
          onClick={() => act("default", () => api.post(`/mail-accounts/${a.id}/default`), "Default mailbox changed.")}>Make default</Button>}
        <Button size="sm" variant="danger" onClick={() => setConfirm(true)}>Disconnect</Button>
      </div>
      {error && <div className="mt-2"><Notice tone="danger">{error}</Notice></div>}
      <ConfirmDialog open={confirm} title={`Disconnect ${a.email_address}?`} confirmLabel="Disconnect" destructive
        busy={busy === "remove"} onCancel={() => setConfirm(false)}
        onConfirm={() => { setConfirm(false); void act("remove", () => api.delete(`/mail-accounts/${a.id}?confirm=true`)); }}>
        <p>RolePilot deletes the stored sign-in for this mailbox. Applications can&apos;t be emailed from it until you connect it again.</p>
      </ConfirmDialog>
    </li>
  );
}

function SmtpForm({ presets, onAdded }: { presets: Preset[]; onAdded: (note: string) => Promise<void> }) {
  const [presetKey, setPresetKey] = useState(presets[0]?.key ?? "custom");
  const preset = presets.find((p) => p.key === presetKey) ?? presets[0];
  const [form, setForm] = useState({ email_address: "", display_name: "", username: "", password: "", host: preset?.host ?? "",
    port: String(preset?.port ?? 587), security: preset?.security ?? "starttls" });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const choose = (key: string) => {
    const p = presets.find((x) => x.key === key);
    setPresetKey(key);
    if (p) setForm({ ...form, host: p.host, port: String(p.port), security: p.security });
  };
  const submit = async (e: React.FormEvent) => {
    e.preventDefault(); setBusy(true); setError(null);
    try {
      await api.post("/mail-accounts/smtp", { ...form, port: Number(form.port), username: form.username || null,
        display_name: form.display_name || null });
      setForm({ ...form, password: "" });
      await onAdded("Connected. RolePilot signed in to check it — nothing was sent.");
    } catch (err) { setError(errorMessage(err)); } finally { setBusy(false); }
  };
  return (
    <form className="space-y-3" onSubmit={submit}>
      <Select label="Email provider" value={presetKey} onChange={(e) => choose(e.target.value)}
        options={presets.map((p) => ({ value: p.key, label: p.label }))} />
      {preset && (preset.two_step_url || preset.app_password_url || preset.note) && (
        <p className="text-sm text-text-muted">
          {preset.two_step_url && <><a href={preset.two_step_url} target="_blank" rel="noopener noreferrer">Turn on 2-step verification</a> · </>}
          {preset.app_password_url && <><a href={preset.app_password_url} target="_blank" rel="noopener noreferrer">Create an app password</a>{preset.note && " · "}</>}
          {preset.note}</p>)}
      <div className="grid gap-3 sm:grid-cols-2">
        <Input label="Email address" type="email" autoComplete="email" required value={form.email_address}
          onChange={(e) => setForm({ ...form, email_address: e.target.value })} />
        <Input label="Your name (shown to employers)" value={form.display_name}
          onChange={(e) => setForm({ ...form, display_name: e.target.value })} />
        <PasswordInput label="App password" autoComplete="off" required value={form.password}
          hint="Not your normal password — an app password you created for RolePilot."
          onChange={(e) => setForm({ ...form, password: e.target.value })} />
        <Input label="Username (if different from the email)" value={form.username}
          onChange={(e) => setForm({ ...form, username: e.target.value })} />
        <Input label="SMTP server" required value={form.host} onChange={(e) => setForm({ ...form, host: e.target.value })} />
        <div className="grid grid-cols-2 gap-3">
          <Select label="Port" value={form.port} onChange={(e) => setForm({ ...form, port: e.target.value,
            security: e.target.value === "465" ? "ssl" : "starttls" })}
          options={[{ value: "587", label: "587" }, { value: "465", label: "465" }, { value: "2525", label: "2525" }]} />
          <Input label="Encryption" value={form.security === "ssl" ? "SSL" : "STARTTLS"} readOnly />
        </div>
      </div>
      {error && <Notice tone="danger">{error}</Notice>}
      <Button type="submit" loading={busy} disabled={!form.email_address || !form.password || !form.host}>Test and save</Button>
    </form>
  );
}

function OAuthSetup({ provider, guide, app, onChange }: { provider: "gmail" | "microsoft"; guide: OAuthGuide;
  app: MailAccounts["apps"][string] | undefined; onChange: (note: string) => Promise<void> }) {
  const [form, setForm] = useState({ client_id: "", client_secret: "", tenant: "" });
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const run = async (label: string, fn: () => Promise<void>) => {
    setBusy(label); setError(null);
    try { await fn(); } catch (e) { setError(errorMessage(e)); } finally { setBusy(null); }
  };
  return (
    <div className="space-y-4">
      <p className="text-sm text-text-muted">{guide.summary}</p>
      <Steps steps={guide.steps} />
      <Copyable label="Redirect URI to paste" value={guide.redirect_uri} />
      <p className="text-xs text-text-muted">Permissions to add: {guide.scopes.join(", ")}. RolePilot only sends — it never reads your mail.</p>
      {app?.configured ? (
        <div className="space-y-2">
          <p className="text-sm">Your app is saved (Client ID {app.client_id_hint}{app.tenant ? `, tenant ${app.tenant}` : ""}).</p>
          <div className="flex flex-wrap gap-2">
            <Button loading={busy === "connect"} onClick={() => run("connect", async () => {
              const r = (await api.post<{ authorization_url: string }>(`/mail-accounts/oauth/${provider}/start?client=web`)).data;
              window.location.assign(r.authorization_url);
            })}>Connect {provider === "gmail" ? "Gmail" : "Outlook"}</Button>
            <Button variant="quiet" loading={busy === "remove"} onClick={() => run("remove", async () => {
              await api.delete(`/mail-accounts/apps/${provider}`); await onChange("App settings removed.");
            })}>Remove app settings</Button>
          </div>
        </div>
      ) : (
        <form className="grid gap-3 sm:grid-cols-2" onSubmit={(e) => { e.preventDefault(); void run("save", async () => {
          await api.put(`/mail-accounts/apps/${provider}`, { ...form, tenant: form.tenant || null });
          setForm({ client_id: "", client_secret: "", tenant: "" });
          await onChange("Saved. Now choose Connect.");
        }); }}>
          <Input label={provider === "gmail" ? "Client ID" : "Application (client) ID"} required value={form.client_id}
            onChange={(e) => setForm({ ...form, client_id: e.target.value })} />
          <PasswordInput label={provider === "gmail" ? "Client secret" : "Client secret value"} required autoComplete="off"
            value={form.client_secret} onChange={(e) => setForm({ ...form, client_secret: e.target.value })} />
          {provider === "microsoft" && <Input label="Tenant (optional)" placeholder="common" value={form.tenant}
            hint="Leave blank for “common”. Use “consumers” for personal accounts only, or your tenant ID."
            onChange={(e) => setForm({ ...form, tenant: e.target.value })} />}
          <div className="sm:col-span-2"><Button type="submit" loading={busy === "save"}
            disabled={!form.client_id || !form.client_secret}>Save app settings</Button></div>
        </form>
      )}
      {error && <Notice tone="danger">{error}</Notice>}
    </div>
  );
}

/** Connected mailboxes (PRD v1.2 Phase 3): each user connects their own; nothing is sent from this page. */
export function MailboxesPanel({ banner }: { banner?: { tone: "success" | "danger"; text: string } | null }) {
  const { data, mutate } = useApi<MailAccounts>("/mail-accounts");
  const { data: guide } = useApi<MailSetupGuide>("/mail-accounts/setup");
  const [method, setMethod] = useState<Method>("smtp");
  const [note, setNote] = useState<string | null>(null);
  const refresh = async (text?: string) => { await mutate(); setNote(text ?? null); };
  if (!data || !guide) return <Skeleton lines={8} />;
  const methods: { key: Method; label: string }[] = [{ key: "smtp", label: "App password (easiest)" },
    { key: "gmail", label: "Gmail (own Google app)" }, { key: "microsoft", label: "Outlook / Microsoft 365" }];
  return (
    <div className="space-y-4">
      {banner && <Notice tone={banner.tone}>{banner.text}</Notice>}
      {note && <Notice tone="success">{note}</Notice>}
      <Card title="Your mailboxes">
        {data.accounts.length === 0 ? (
          <p className="text-sm text-text-muted">No mailbox connected yet. Add one below — your applications will be sent
            from it, so they appear in your own Sent folder and replies come straight to you.</p>
        ) : (
          <ul className="divide-y divide-border">{data.accounts.map((a) => (
            <AccountRow key={a.id} a={a} applicantEmail={data.applicant_email} onChange={refresh} />))}</ul>
        )}
      </Card>
      <Card title="Add a mailbox">
        <div role="tablist" aria-label="How to connect" className="mb-4 flex flex-wrap gap-1">
          {methods.map((m) => (
            <Button key={m.key} role="tab" aria-selected={method === m.key} size="sm"
              variant={method === m.key ? "primary" : "quiet"} onClick={() => setMethod(m.key)}>{m.label}</Button>))}
        </div>
        {method === "smtp" ? (
          <div className="space-y-4">
            <p className="text-sm text-text-muted">{guide.smtp.summary as string}</p>
            <Steps steps={guide.smtp.steps as Step[]} />
            <SmtpForm presets={guide.smtp.presets as Preset[]} onAdded={refresh} />
          </div>
        ) : (
          <OAuthSetup key={method} provider={method} guide={guide[method] as OAuthGuide} app={data.apps[method]} onChange={refresh} />
        )}
      </Card>
      <p className="text-xs text-text-muted">Your app passwords, client secrets and sign-in tokens are encrypted and only used
        for your account. RolePilot never shows them again and never reads your inbox.</p>
    </div>
  );
}
