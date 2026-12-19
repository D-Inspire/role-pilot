"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, PageHeader } from "@/components/ui/Card";
import { Notice, Skeleton } from "@/components/ui/Feedback";
import { Input, Textarea } from "@/components/ui/Field";
import { api, errorMessage } from "@/lib/api/client";
import { useApi } from "@/lib/api/hooks";
import type { Applicant, ApplicantField } from "@/lib/api/types";

/** Applicant details: saved once, used to fill every application package (CV, cover letter, answers). */
export default function ApplicantPage() {
  const { data, mutate } = useApi<Applicant>("/profile/applicant");
  const [values, setValues] = useState<Record<string, string>>({});
  const [msg, setMsg] = useState<{ tone: "success" | "danger"; text: string } | null>(null);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (data) setValues(Object.fromEntries(data.fields.map((f) => [f.key, f.value])));
  }, [data]);
  if (!data) return <Skeleton lines={12} />;

  const saved = Object.fromEntries(data.fields.map((f) => [f.key, f.value]));
  const changed = Object.keys(values).filter((k) => (values[k] ?? "").trim() !== (saved[k] ?? ""));
  const suggestions = data.fields.filter((f) => f.suggestion && !values[f.key]);

  const useSuggestions = () =>
    setValues({ ...values, ...Object.fromEntries(suggestions.map((f) => [f.key, f.suggestion ?? ""])) });
  const save = async () => {
    setSaving(true); setMsg(null);
    try {
      await mutate((await api.put<Applicant>("/profile/applicant",
        { values: Object.fromEntries(changed.map((k) => [k, (values[k] ?? "").trim()])) })).data, { revalidate: false });
      setMsg({ tone: "success", text: "Saved. New application packages use these details — open an existing application and choose “Regenerate” to refresh it." });
    } catch (e) { setMsg({ tone: "danger", text: errorMessage(e) }); } finally { setSaving(false); }
  };

  const field = (f: ApplicantField) => {
    const props = { label: f.label, value: values[f.key] ?? "", hint: f.hint || undefined,
      onChange: (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) => setValues({ ...values, [f.key]: e.target.value }) };
    return (
      <div key={f.key} className={f.multiline ? "sm:col-span-2" : ""}>
        {f.multiline ? <Textarea rows={3} {...props} /> : <Input type={f.key === "email" ? "email" : f.key.endsWith("_url") ? "url" : "text"} {...props} />}
        {f.suggestion && !values[f.key] && (
          <button type="button" className="mt-1 text-xs text-accent-text underline"
            onClick={() => setValues({ ...values, [f.key]: f.suggestion ?? "" })}>Use “{f.suggestion}” from your CV</button>)}
      </div>
    );
  };

  return (
    <>
      <PageHeader title="Applicant details"
        description="Fill these in once. RolePilot uses them to complete your tailored CV, cover letter and application answers — you still review everything before anything is sent."
        actions={<Badge tone={data.completed >= 8 ? "success" : "neutral"}>{data.completed} of {data.total} filled</Badge>} />
      {msg && <div className="mb-4"><Notice tone={msg.tone}>{msg.text}</Notice></div>}
      {suggestions.length > 0 && (
        <div className="mb-4"><Notice tone="info" title="Found in your CV">
          <p>{suggestions.map((f) => f.label).join(", ")} — fill {suggestions.length === 1 ? "it" : "them"} in from your uploaded CV?</p>
          <Button size="sm" variant="secondary" className="mt-2" onClick={useSuggestions}>Use details from my CV</Button>
        </Notice></div>)}
      <div className="space-y-6">
        {data.groups.map((g) => (
          <Card key={g.key} title={g.label}>
            {g.key === "application" && <p className="mb-3 text-sm text-text-muted">These answer common declaration questions. They’re always shown to you for confirmation before submission.</p>}
            <div className="grid gap-4 sm:grid-cols-2">{data.fields.filter((f) => f.group === g.key).map(field)}</div>
          </Card>))}
        <div className="flex flex-wrap items-center gap-3">
          <Button onClick={save} loading={saving} disabled={changed.length === 0}>Save details</Button>
          {changed.length > 0 && <span className="text-sm text-text-muted">{changed.length} unsaved change{changed.length === 1 ? "" : "s"}</span>}
          <Link href="/jobs/preferences" className="text-sm">Upload or replace your CV</Link>
        </div>
        <p className="text-xs text-text-muted">Stored encrypted. Only results and credentials you enter here or in your CV ever appear in an application.</p>
      </div>
    </>
  );
}
