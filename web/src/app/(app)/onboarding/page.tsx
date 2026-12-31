"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";

import { ClaimList } from "@/components/knowledge/ClaimList";
import { ConversationList } from "@/components/knowledge/ConversationList";
import { ImportList } from "@/components/knowledge/ImportList";
import { ImportUploader } from "@/components/knowledge/ImportUploader";
import { PillarList } from "@/components/knowledge/PillarList";
import { Button } from "@/components/ui/Button";
import { Card, PageHeader } from "@/components/ui/Card";
import { Notice } from "@/components/ui/Feedback";
import { Select, Textarea } from "@/components/ui/Field";
import { AI_TIMEOUT, api, errorMessage } from "@/lib/api/client";
import { useApi } from "@/lib/api/hooks";
import type { ImportRecord, Profile, User } from "@/lib/api/types";

// §6.3 — automatic publishing is never enabled during onboarding (the API refuses it too).
const STEPS = ["Import exports", "Review conversations", "Generate profile", "Correct claims", "Approve pillars",
  "Writing preferences", "Sample posts"];

export default function OnboardingPage() {
  const router = useRouter();
  const [step, setStep] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const { data: imports, mutate: refreshImports } = useApi<ImportRecord[]>("/imports", { refreshInterval: 4000 });
  const { data: profile, mutate } = useApi<Profile>("/profile");
  const { data: me } = useApi<User>("/settings");
  const [prefs, setPrefs] = useState({ preferred_tone: "", target_audience: "", default_length: "" });
  const succeeded = (imports ?? []).filter((i) => i.import_status.startsWith("completed"));
  const processing = (imports ?? []).some((i) => ["pending", "queued", "processing"].includes(i.import_status));
  const activeClaims = (profile?.claims ?? []).filter((c) => c.is_active);
  const generated = !!profile && (profile.summary !== "" || activeClaims.length > 0);

  const run = async (fn: () => Promise<unknown>, next?: number) => {
    setBusy(true);
    setError(null);
    try { await fn(); if (next !== undefined) setStep(next); } catch (e) { setError(errorMessage(e)); }
    finally { setBusy(false); }
  };

  return (
    <>
      <PageHeader title="Set up RolePilot" description="A few steps to teach RolePilot about your work. You can change everything later." />
      <ol className="mb-6 flex flex-wrap gap-2" aria-label="Onboarding steps">
        {STEPS.map((s, i) => (
          <li key={s}>
            <button onClick={() => setStep(i)} aria-current={i === step ? "step" : undefined}
              className={`min-h-9 rounded-full border px-3 text-sm ${i === step ? "border-primary bg-primary-soft font-semibold"
                : "border-border text-text-muted"}`}>{i + 1}. {s}</button>
          </li>
        ))}
      </ol>
      {error && <div className="mb-4"><Notice tone="danger">{error}</Notice></div>}
      {step === 0 && (
        <Card title="1. Import your ChatGPT and Claude exports">
          <p className="mb-3 text-sm text-text-muted">Pick your export file and press <strong>Upload</strong>. When its status
            shows <strong>completed</strong>, press Continue. A <strong>failed</strong> status explains what to fix.</p>
          <ImportUploader onDone={() => refreshImports()} />
          <div className="mt-4"><ImportList imports={imports ?? []} /></div>
          {!succeeded.length && (imports ?? []).length > 0 && !processing && (
            <div className="mt-4"><Notice tone="warning">None of your uploads were imported yet. Read the error next to the
              failed upload, fix the file and upload again.</Notice></div>)}
          <div className="mt-4"><Button onClick={() => setStep(1)} disabled={!succeeded.length}>Continue</Button>
            {processing && <span className="ml-3 text-sm text-text-muted">Processing… this updates by itself.</span>}</div>
        </Card>
      )}
      {step === 1 && (
        <Card title="2. Choose which conversations RolePilot may learn from">
          <p className="mb-3 text-sm text-text-muted">Everything is <strong>included</strong> by default. Press
            <strong> Exclude</strong> on anything RolePilot shouldn&apos;t learn from, or <strong>Delete</strong> to remove it for good.</p>
          <ConversationList />
          <div className="mt-4"><Button onClick={() => setStep(2)}>Continue</Button></div>
        </Card>
      )}
      {step === 2 && (
        <Card title="3. Generate your preliminary profile">
          <p className="text-sm text-text-muted">RolePilot reads only the conversations you included. Skills are only
            “demonstrated” when your own messages show hands-on work; questions count as interests.</p>
          <div className="mt-4 flex flex-wrap gap-2">
            <Button loading={busy} variant={generated ? "secondary" : "primary"}
              onClick={() => run(async () => { await mutate((await api.post<Profile>("/profile/analyze", undefined, AI_TIMEOUT)).data, false); })}>
              {generated ? "Regenerate profile" : "Generate profile"}</Button>
            {generated && <Button onClick={() => setStep(3)}>Review claims</Button>}
          </div>
          {generated && profile && (
            <div className="mt-4 space-y-2 rounded-md border border-border bg-surface-muted p-4">
              <h3 className="font-semibold">Your preliminary profile (version {profile.version})</h3>
              <p className="text-sm">{profile.summary || "No summary yet."}</p>
              <p className="text-sm text-text-muted">{activeClaims.length} claims · {profile.pillars.length} proposed content
                pillars. Next you&apos;ll check each claim, then approve the pillars you want to write about.</p>
            </div>
          )}
        </Card>
      )}
      {step === 3 && (
        <Card title="4. Correct or reject anything that isn't right">
          <p className="mb-3 text-sm text-text-muted">Each claim shows the evidence it came from. <strong>Approve</strong> what&apos;s
            right, <strong>Correct</strong> to reword it, <strong>Reject</strong> what&apos;s wrong.</p>
          {activeClaims.length ? <ClaimList claims={activeClaims} onChange={() => mutate()} /> : (
            <Notice tone="info">No claims yet. Go to step 3 and press Generate profile — claims come from your included
              conversations. <Button size="sm" variant="secondary" className="ml-2" onClick={() => setStep(2)}>Go to step 3</Button></Notice>)}
          <div className="mt-4"><Button onClick={() => setStep(4)}>Continue</Button></div>
        </Card>
      )}
      {step === 4 && (
        <Card title="5. Approve your content pillars">
          <p className="mb-3 text-sm text-text-muted">Pillars are the themes you&apos;ll post about. Approve at least one to continue.</p>
          {profile?.pillars.length ? <PillarList pillars={profile.pillars} onChange={() => mutate()} /> : (
            <Notice tone="info">No pillars yet. They&apos;re proposed when you generate your profile (step 3).</Notice>)}
          <div className="mt-4"><Button onClick={() => setStep(5)}
            disabled={!profile?.pillars.some((p) => p.status === "approved")}>Continue</Button></div>
        </Card>
      )}
      {step === 5 && (
        <Card title="6. Writing preferences and audience">
          <div className="grid gap-4 sm:grid-cols-2">
            <Select label="Tone" defaultValue={me?.preferred_tone} onChange={(e) => setPrefs({ ...prefs, preferred_tone: e.target.value })}
              options={["thoughtful", "practical", "conversational", "authoritative"].map((v) => ({ value: v, label: v }))} />
            <Select label="Default length" defaultValue={me?.default_length} onChange={(e) => setPrefs({ ...prefs, default_length: e.target.value })}
              options={["short", "medium", "long"].map((v) => ({ value: v, label: v }))} />
            <div className="sm:col-span-2">
              <Textarea label="Who are you writing for?" defaultValue={me?.target_audience ?? ""} rows={2}
                onChange={(e) => setPrefs({ ...prefs, target_audience: e.target.value })}
                hint="e.g. backend engineers at startups, junior developers learning React" />
            </div>
          </div>
          <div className="mt-4"><Button loading={busy} onClick={() => run(() => api.patch("/settings",
            Object.fromEntries(Object.entries(prefs).filter(([, v]) => v))), 6)}>Save and continue</Button></div>
        </Card>
      )}
      {step === 6 && (
        <Card title="7. Review sample posts">
          <p className="text-sm text-text-muted">Discover topics and generate a few drafts. Every draft waits in your
            Approval Queue — nothing is published automatically.</p>
          <div className="mt-4 flex flex-wrap gap-2">
            <Button loading={busy} onClick={() => run(async () => {
              await api.post("/topics/discover", undefined, AI_TIMEOUT);
              await api.post("/onboarding/complete");
              router.push("/topics");
            })}>Discover topics and finish</Button>
            <Link href="/dashboard" className="inline-flex min-h-11 items-center px-3">Skip for now</Link>
          </div>
        </Card>
      )}
    </>
  );
}
