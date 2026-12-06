"use client";

import { useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";

import { Badge, StatusBadge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, PageHeader } from "@/components/ui/Card";
import { ConfirmDialog } from "@/components/ui/ConfirmDialog";
import { Notice, Skeleton } from "@/components/ui/Feedback";
import { Input, PasswordInput } from "@/components/ui/Field";
import { api, errorMessage } from "@/lib/api/client";
import { useApi } from "@/lib/api/hooks";
import type { Account } from "@/lib/api/types";
import { formatDate } from "@/lib/format";

type Platform = { platform: string; available: boolean; mode: string; capability_flag_enabled: boolean;
  required_permissions: string[]; notes: string; redirect_uri: string; developer_portal: string;
  shared_app_configured: boolean; own_app: { configured: boolean; client_id_hint: string | null; has_secret: boolean };
  credential_labels: { client_id: string; client_secret: string } };

/** Bring-your-own developer app: credentials are write-only — the API never returns them. */
function OwnApp({ p, onChange }: { p: Platform; onChange: () => unknown }) {
  const [open, setOpen] = useState(false);
  const [form, setForm] = useState({ client_id: "", client_secret: "" });
  const [msg, setMsg] = useState<{ tone: "success" | "danger"; text: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const run = async (fn: () => Promise<{ data: { message: string } }>) => {
    setBusy(true); setMsg(null);
    try {
      const r = await fn();
      setMsg({ tone: "success", text: r.data.message });
      setForm({ client_id: "", client_secret: "" }); setOpen(false);
      await onChange();
    } catch (e) { setMsg({ tone: "danger", text: errorMessage(e) }); } finally { setBusy(false); }
  };
  return (
    <div className="mt-4 border-t border-border pt-3 text-sm">
      <p className="font-medium">Your own developer app</p>
      <p className="mt-1 text-xs text-text-muted">
        {p.own_app.configured
          ? <>Using your app ({p.own_app.client_id_hint}). Connections go live through it, tied to your RolePilot account.</>
          : p.shared_app_configured ? "Using RolePilot's shared app. Optionally use your own instead."
            : "Optional: register your own app to connect for real and post to your own accounts."}
      </p>
      {msg && <div className="mt-2"><Notice tone={msg.tone}>{msg.text}</Notice></div>}
      {open ? (
        <div className="mt-3 space-y-3">
          <p className="text-xs text-text-muted">1. Create an app in the <a href={p.developer_portal} target="_blank" rel="noopener noreferrer">developer
            portal</a>. 2. Add this redirect URL to it:</p>
          <code className="block break-all rounded bg-surface-muted p-2 text-xs">{p.redirect_uri}</code>
          <Input label={p.credential_labels.client_id} value={form.client_id} autoComplete="off"
            onChange={(e) => setForm({ ...form, client_id: e.target.value })} />
          <PasswordInput label={p.credential_labels.client_secret} value={form.client_secret} autoComplete="off"
            onChange={(e) => setForm({ ...form, client_secret: e.target.value })} />
          <div className="flex flex-wrap gap-2">
            <Button size="sm" loading={busy} disabled={!form.client_id.trim()} onClick={() => run(() =>
              api.put(`/integrations/${p.platform}/app-credentials`, { client_id: form.client_id,
                client_secret: form.client_secret || null }))}>Save credentials</Button>
            <Button size="sm" variant="quiet" onClick={() => setOpen(false)}>Cancel</Button>
          </div>
          <p className="text-xs text-text-muted">Stored encrypted and never shown again. Only your account uses them.</p>
        </div>
      ) : (
        <div className="mt-2 flex flex-wrap gap-2">
          <Button size="sm" variant="secondary" onClick={() => setOpen(true)}>
            {p.own_app.configured ? "Replace credentials" : "Use my own app"}</Button>
          {p.own_app.configured && <Button size="sm" variant="quiet" loading={busy}
            onClick={() => run(() => api.delete(`/integrations/${p.platform}/app-credentials`))}>Remove</Button>}
        </div>
      )}
    </div>
  );
}

function Accounts() {
  const params = useSearchParams();
  const { data, mutate } = useApi<{ platforms: Platform[]; accounts: Account[] }>("/integrations");
  const [msg, setMsg] = useState<string | null>(params.get("error") ? `Connection failed: ${params.get("error")}` : null);
  const [toRemove, setToRemove] = useState<Account | null>(null);
  if (!data) return <Skeleton lines={6} />;

  const connect = async (platform: string) => {
    setMsg(null);
    try {
      const r = await api.post<{ authorization_url: string }>(`/integrations/${platform}/connect`);
      window.location.assign(r.data.authorization_url);
    } catch (e) { setMsg(errorMessage(e)); }
  };
  const act = async (fn: () => Promise<unknown>) => {
    setMsg(null);
    try { await fn(); await mutate(); } catch (e) { setMsg(errorMessage(e)); }
  };

  return (
    <>
      <PageHeader title="Connected Accounts" description="Official APIs only. RolePilot never asks for or stores your social passwords." />
      {params.get("connected") && <div className="mb-4"><Notice tone="success">Connected {params.get("connected")}.</Notice></div>}
      {msg && <div className="mb-4"><Notice tone="danger">{msg}</Notice></div>}
      <div className="grid gap-4 md:grid-cols-3">
        {data.platforms.map((p) => (
          <Card key={p.platform} title={<span className="capitalize">{p.platform === "x" ? "X" : p.platform}</span>}
            actions={p.mode === "sandbox" ? <Badge tone="accent">Sandbox</Badge> : p.own_app.configured
              ? <Badge tone="success" icon="check">Your app</Badge> : undefined}>
            <p className="text-sm text-text-muted">{p.notes}</p>
            <p className="mt-2 text-xs text-text-muted">Permissions: {p.required_permissions.join(", ")}</p>
            <Button className="mt-3 w-full" variant="secondary" disabled={!p.available} onClick={() => connect(p.platform)}>
              {p.available ? "Connect" : "Add your own app to connect"}</Button>
            <OwnApp p={p} onChange={() => mutate()} />
          </Card>
        ))}
      </div>
      <Card title="Your accounts" className="mt-6">
        {data.accounts.length === 0 ? <p className="text-sm text-text-muted">None connected. Unsupported destinations can always use manual copy.</p> : (
          <ul className="divide-y divide-border">
            {data.accounts.map((a) => (
              <li key={a.id} className="flex flex-wrap items-center justify-between gap-2 py-3">
                <div>
                  <p className="font-medium">{a.platform} · {a.display_name} {a.is_sandbox && <Badge tone="accent">sandbox</Badge>}</p>
                  <p className="text-xs text-text-muted">{a.account_type} · verified {formatDate(a.last_verified_at)}
                    {a.last_error && ` · ${a.last_error}`}</p>
                </div>
                <div className="flex flex-wrap items-center gap-2">
                  <StatusBadge status={a.authorization_status} /><StatusBadge status={a.status === "enabled" ? "healthy" : a.status} />
                  <Button size="sm" variant="quiet" onClick={() => act(() => api.post(`/integrations/${a.id}/verify`))}>Verify</Button>
                  <Button size="sm" variant="secondary" onClick={() => act(() => api.patch(`/integrations/${a.id}`,
                    { status: a.status === "enabled" ? "paused" : "enabled" }))}>{a.status === "enabled" ? "Pause" : "Enable"}</Button>
                  <Button size="sm" variant="danger" onClick={() => setToRemove(a)}>Disconnect</Button>
                </div>
              </li>
            ))}
          </ul>
        )}
      </Card>
      <ConfirmDialog open={!!toRemove} title="Disconnect this account?" confirmLabel="Disconnect" destructive
        onCancel={() => setToRemove(null)} onConfirm={() => { const a = toRemove; setToRemove(null);
          if (a) void act(() => api.delete(`/integrations/${a.id}`, { params: { confirm: true } })); }}>
        <p>Access is revoked at the platform where possible, stored tokens are destroyed and scheduled posts to this
          account are cancelled. Posts already published stay online, and data stored in RolePilot isn’t deleted.</p>
      </ConfirmDialog>
    </>
  );
}

export default function AccountsPage() {
  return <Suspense><Accounts /></Suspense>;
}
