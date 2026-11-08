"use client";

import { useState } from "react";

import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { ConfirmDialog } from "@/components/ui/ConfirmDialog";
import { Notice, Skeleton } from "@/components/ui/Feedback";
import { Input } from "@/components/ui/Field";
import { api, errorMessage } from "@/lib/api/client";
import type { DraftImage, PhotoOption } from "@/lib/api/types";

type Options = { query: string; providers: string[]; options: PhotoOption[]; note: string | null };

/**
 * The post's photo: a real, openly licensed photo (never AI-generated) or the reason the post is text-only.
 * The server picks and validates photos; this only shows them and sends the user's choice.
 */
export function PostPhoto({ draftId, image, editable, onChanged }: {
  draftId: string;
  image: DraftImage | null | undefined;
  editable: boolean;
  onChanged: (message: string) => Promise<void>;
}) {
  const [picking, setPicking] = useState(false);
  const [query, setQuery] = useState("");
  const [options, setOptions] = useState<Options | null>(null);
  const [loading, setLoading] = useState(false);
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [confirmRemove, setConfirmRemove] = useState(false);
  const attached = image?.status === "attached" ? image : null;

  const search = async (q: string) => {
    setLoading(true);
    setError(null);
    try {
      setOptions((await api.get<Options>(`/drafts/${draftId}/image/options`, { params: q ? { q } : {} })).data);
    } catch (e) {
      setError(errorMessage(e, "Photo search failed. Please try again."));
    } finally {
      setLoading(false);
    }
  };

  const open = () => { setPicking(true); void search(query); };

  const act = async (label: string, fn: () => Promise<unknown>, message: string) => {
    setBusy(label);
    setError(null);
    try {
      await fn();
      setPicking(false);
      await onChanged(message);
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusy(null);
    }
  };

  return (
    <Card title="Photo" actions={editable && (
      <>
        <Button size="sm" variant="secondary" onClick={open}>{attached ? "Change photo" : "Find a photo"}</Button>
        {attached && <Button size="sm" variant="quiet" onClick={() => setConfirmRemove(true)}>Remove</Button>}
      </>)}>
      {attached ? (
        <figure>
          {/* eslint-disable-next-line @next/next/no-img-element -- remote, licence-tracked photo thumbnail */}
          <img src={attached.thumbnail_url ?? attached.image_url ?? ""} alt={attached.alt ?? attached.title ?? "Post photo"}
            className="max-h-72 w-full rounded-md border border-border bg-surface-muted object-contain" />
          <figcaption className="mt-2 space-y-1 text-sm">
            <div className="flex flex-wrap items-center gap-2">
              <Badge tone="success" icon="check">Real photo</Badge>
              <Badge tone="neutral" icon="dot">{attached.selected === "user" ? "Chosen by you" : "Picked automatically"}</Badge>
              {attached.requires_attribution && <Badge tone="info" icon="dot">Credit added to post</Badge>}
            </div>
            <p className="text-text-muted">{attached.credit}</p>
            <p className="text-xs">
              {attached.page_url && <a href={attached.page_url} target="_blank" rel="noopener noreferrer">Photo page</a>}
              {attached.license_url && <> · <a href={attached.license_url} target="_blank" rel="noopener noreferrer">Licence</a></>}
            </p>
          </figcaption>
        </figure>
      ) : (
        <p className="text-sm text-text-muted">{image?.reason ?? "This post has no photo."}</p>
      )}
      <p className="mt-3 text-xs text-text-muted">Only real, openly licensed photos are used — never AI-generated images.
        Changing the photo creates a new revision that needs your approval again.</p>
      {error && <div className="mt-3"><Notice tone="danger">{error}</Notice></div>}

      {picking && (
        <div className="mt-4 border-t border-border pt-4">
          <form className="flex flex-wrap items-end gap-2" onSubmit={(e) => { e.preventDefault(); void search(query); }}>
            <div className="min-w-0 flex-1">
              <Input label="Search real photos" value={query} onChange={(e) => setQuery(e.target.value)}
                placeholder={options?.query ?? "e.g. developer laptop"} />
            </div>
            <Button type="submit" variant="secondary" loading={loading}>Search</Button>
            <Button type="button" variant="quiet" onClick={() => setPicking(false)}>Close</Button>
          </form>
          {options?.note && <p className="mt-2 text-xs text-text-muted">{options.note}</p>}
          {loading && !options ? <div className="mt-3"><Skeleton lines={3} /></div> : options && (
            options.options.length === 0 ? (
              <p className="mt-3 text-sm text-text-muted">No real photos found for “{options.query}”. Try other words.</p>
            ) : (
              <ul className="mt-3 grid grid-cols-2 gap-3 sm:grid-cols-3" aria-label="Photo options">
                {options.options.map((o) => (
                  <li key={`${o.provider}:${o.id}`}>
                    <button type="button" disabled={!o.usable || busy !== null}
                      onClick={() => void act("pick", () => api.put(`/drafts/${draftId}/image`, { provider: o.provider, id: o.id }),
                        "Photo updated. Approve the new revision before publishing.")}
                      className="w-full rounded-md border border-border p-1 text-left hover:border-primary disabled:cursor-not-allowed disabled:opacity-50"
                      aria-label={`Use photo: ${o.title ?? "untitled"}${o.usable ? "" : " (not allowed on this platform)"}`}>
                      {/* eslint-disable-next-line @next/next/no-img-element -- remote search thumbnail */}
                      <img src={o.thumbnail_url ?? ""} alt="" className="aspect-video w-full rounded object-cover" loading="lazy" />
                      <span className="mt-1 block truncate text-xs">{o.title || "Untitled"}</span>
                      <span className="block truncate text-xs text-text-muted">{o.source}{o.requires_attribution ? " · credit required" : ""}</span>
                    </button>
                  </li>
                ))}
              </ul>
            )
          )}
        </div>
      )}

      <ConfirmDialog open={confirmRemove} title="Remove the photo?" confirmLabel="Remove photo" busy={busy === "remove"}
        onCancel={() => setConfirmRemove(false)}
        onConfirm={() => { setConfirmRemove(false);
          void act("remove", () => api.delete(`/drafts/${draftId}/image`), "Photo removed. Approve the new revision before publishing."); }}>
        <p>The post will be text-only. This creates a new revision, so any approval must be given again.</p>
      </ConfirmDialog>
    </Card>
  );
}
