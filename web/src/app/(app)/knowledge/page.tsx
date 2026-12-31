"use client";

import { useState } from "react";

import { ClaimList } from "@/components/knowledge/ClaimList";
import { ConversationList } from "@/components/knowledge/ConversationList";
import { ImportList } from "@/components/knowledge/ImportList";
import { ImportUploader } from "@/components/knowledge/ImportUploader";
import { PillarList } from "@/components/knowledge/PillarList";
import { Button } from "@/components/ui/Button";
import { Card, PageHeader } from "@/components/ui/Card";
import { EmptyState, Notice, Skeleton } from "@/components/ui/Feedback";
import { Input } from "@/components/ui/Field";
import { AI_TIMEOUT, api, errorMessage } from "@/lib/api/client";
import { useApi } from "@/lib/api/hooks";
import type { ImportRecord, Profile } from "@/lib/api/types";

type Hit = { chunk_id: string; text: string; score: number; source_reference: { conversation_title?: string } };

export default function KnowledgePage() {
  const { data: profile, mutate } = useApi<Profile>("/profile");
  const { data: imports, mutate: refreshImports } = useApi<ImportRecord[]>("/imports", { refreshInterval: 5000 });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [query, setQuery] = useState("");
  const [hits, setHits] = useState<Hit[] | null>(null);

  const analyze = async () => {
    setBusy(true);
    setError(null);
    try { await mutate((await api.post<Profile>("/profile/analyze", undefined, AI_TIMEOUT)).data, false); }
    catch (e) { setError(errorMessage(e)); } finally { setBusy(false); }
  };
  const search = async () => {
    if (query.trim().length < 2) return;
    setHits((await api.get<Hit[]>("/knowledge/search", { params: { q: query } })).data);
  };
  const active = (profile?.claims ?? []).filter((c) => c.is_active);

  return (
    <>
      <PageHeader title="My Knowledge" description="Your evidence-backed professional profile. Every claim links to the conversations it came from — or is clearly labelled a hypothesis."
        actions={<Button onClick={analyze} loading={busy}>Analyze approved data</Button>} />
      {error && <div className="mb-4"><Notice tone="danger">{error}</Notice></div>}
      <div className="space-y-6">
        <Card title="Import conversations">
          <ImportUploader onDone={() => refreshImports()} />
          <div className="mt-4"><ImportList imports={imports ?? []} /></div>
        </Card>
        <Card title="Profile">
          {!profile ? <Skeleton /> : (
            <>
              <p className="max-w-prose text-sm">{profile.summary || "Analyze your imported conversations to build your profile."}</p>
              <p className="mt-1 text-xs text-text-muted">Profile version {profile.version}</p>
            </>
          )}
        </Card>
        <Card title="Content pillars">
          {profile?.pillars.length ? <PillarList pillars={profile.pillars} onChange={() => mutate()} />
            : <EmptyState title="No pillars yet">Pillars are proposed from your approved, evidence-backed claims.</EmptyState>}
        </Card>
        <Card title={`Claims (${active.length})`}>
          {active.length ? <ClaimList claims={active} onChange={() => mutate()} />
            : <EmptyState title="No claims yet">Import an export and press “Analyze approved data”.</EmptyState>}
        </Card>
        <Card title="Search your knowledge">
          <div className="flex flex-wrap items-end gap-2">
            <div className="min-w-60 flex-1"><Input label="Search" value={query} onChange={(e) => setQuery(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && search()} /></div>
            <Button variant="secondary" onClick={search}>Search</Button>
          </div>
          {hits && (
            <ul className="mt-3 space-y-2 text-sm">
              {hits.length === 0 && <li className="text-text-muted">No matches.</li>}
              {hits.map((h) => (
                <li key={h.chunk_id} className="rounded border border-border p-2">
                  <p className="text-xs text-text-muted">{h.source_reference.conversation_title} · relevance {h.score}</p>
                  <p className="mt-1 line-clamp-3">{h.text}</p>
                </li>
              ))}
            </ul>
          )}
        </Card>
        <Card title="Conversations included in analysis">
          <ConversationList />
        </Card>
      </div>
    </>
  );
}
