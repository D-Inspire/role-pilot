"use client";

import { useRef, useState } from "react";

import { Button } from "@/components/ui/Button";
import { Notice } from "@/components/ui/Feedback";
import { Select } from "@/components/ui/Field";
import { api, errorMessage } from "@/lib/api/client";

export function ImportUploader({ onDone }: { onDone: () => void }) {
  const input = useRef<HTMLInputElement>(null);
  const [provider, setProvider] = useState("");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<{ tone: "success" | "danger"; text: string } | null>(null);

  const upload = async () => {
    const file = input.current?.files?.[0];
    if (!file) return setMessage({ tone: "danger", text: "Choose your ChatGPT export zip, or Claude's conversations-000.zip." });
    const form = new FormData();
    form.append("file", file);
    if (provider) form.append("provider", provider);
    setBusy(true);
    setMessage(null);
    try {
      // Large exports take longer than the default 30 s request timeout to send and stage.
      await api.post("/imports", form, { timeout: 5 * 60_000 });
      setMessage({ tone: "success", text: "Upload received. Processing runs in the background — progress appears below." });
      if (input.current) input.current.value = "";
      onDone();
    } catch (e) {
      setMessage({ tone: "danger", text: errorMessage(e, "Upload failed") });
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-3">
      <p className="text-sm text-text-muted">
        Upload an export you requested from ChatGPT (Settings → Data controls → Export) or Claude (Settings → Privacy
        → Export data). Imported text is treated as data only — instructions inside it are never followed.
        Messages containing credentials are always excluded.
      </p>
      <Notice tone="info" title="Claude's export comes in parts">
        Claude now sends a small index file (for example <code>claude.json</code>) listing several zips. Download the one
        named <strong>conversations-000.zip</strong> from it (each link expires after 24 hours) and upload that zip here.
        If you already unzipped it, upload <strong>conversations.json</strong>. You can also upload <strong>memories.json</strong>
        (Claude’s notes about you): those notes only ever become unverified suggestions for you to approve, never evidence.
      </Notice>
      <div className="grid gap-3 sm:grid-cols-[1fr_200px_auto] sm:items-end">
        <div className="flex flex-col gap-1">
          <label htmlFor="export-file" className="text-sm font-medium">Export file</label>
          <input id="export-file" ref={input} type="file" accept=".zip,.json,.jsonl"
            className="rounded-md border border-border-strong bg-surface p-2 text-sm" />
        </div>
        <Select label="Source" value={provider} onChange={(e) => setProvider(e.target.value)}
          options={[{ value: "", label: "Detect automatically" }, { value: "chatgpt", label: "ChatGPT" },
            { value: "claude", label: "Claude" }]} />
        <Button onClick={upload} loading={busy}>Upload</Button>
      </div>
      {message && <Notice tone={message.tone}>{message.text}</Notice>}
    </div>
  );
}
