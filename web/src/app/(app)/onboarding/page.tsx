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
import { api, errorMessage } from "@/lib/api/client";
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
          <ImportUploader onDone={() => refreshImports()} />
          <div className="mt-4"><ImportList imports={imports ?? []} /></div>
          <div className="mt-4"><Button onClick={() => setStep(1)} disabled={!imports?.length}>Continue</Button></div>
        </Card>
      )}
      {step === 1 && (
        <Card title="2. Choose which conversations RolePilot may learn from">
          <ConversationList />
          <div className="mt-4"><Button onClick={() => setStep(2)}>Continue</Button></div>
        </Card>
      )}
      {step === 2 && (
        <Card title="3. Generate your preliminary profile">
          <p className="text-sm text-text-muted">RolePilot reads only the conversations you included. Skills are only
            “demonstrated” when your own messages show hands-on work; questions count as interests.</p>
          <div className="mt-4"><Button loading={busy}
            onClick={() => run(async () => mutate((await api.post<Profile>("/profile/analyze")).data, false), 3)}>
            Generate profile</Button></div>
        </Card>
      )}
      {step === 3 && (
        <Card title="4. Correct or reject anything that isn't right">
          <ClaimList claims={(profile?.claims ?? []).filter((c) => c.is_active)} onChange={() => mutate()} />
          <div className="mt-4"><Button onClick={() => setStep(4)}>Continue</Button></div>
        </Card>
      )}
      {step === 4 && (
        <Card title="5. Approve your content pillars">
          <PillarList pillars={profile?.pillars ?? []} onChange={() => mutate()} />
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
              await api.post("/topics/discover");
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
