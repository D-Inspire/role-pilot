"use client";

import { useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";

import { Badge, StatusBadge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, PageHeader } from "@/components/ui/Card";
import { ConfirmDialog } from "@/components/ui/ConfirmDialog";
import { Notice, Skeleton } from "@/components/ui/Feedback";
import { api, errorMessage } from "@/lib/api/client";
import { useApi } from "@/lib/api/hooks";
import type { Account } from "@/lib/api/types";
import { formatDate } from "@/lib/format";

type Platform = { platform: string; available: boolean; mode: string; capability_flag_enabled: boolean;
  required_permissions: string[]; notes: string };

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
            actions={p.mode === "sandbox" ? <Badge tone="accent">Sandbox</Badge> : undefined}>
            <p className="text-sm text-text-muted">{p.notes}</p>
            <p className="mt-2 text-xs text-text-muted">Permissions: {p.required_permissions.join(", ")}</p>
            <Button className="mt-3 w-full" variant="secondary" disabled={!p.available} onClick={() => connect(p.platform)}>
              {p.available ? "Connect" : "Not enabled yet"}</Button>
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
