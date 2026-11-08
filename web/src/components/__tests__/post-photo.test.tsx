import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { PostPhoto } from "@/components/studio/PostPhoto";
import type { DraftImage } from "@/lib/api/types";

const get = vi.fn();
const put = vi.fn();
vi.mock("@/lib/api/client", () => ({
  api: { get: (...a: unknown[]) => get(...a), put: (...a: unknown[]) => put(...a), delete: vi.fn() },
  errorMessage: (e: { message?: string }, fallback?: string) => e.message ?? fallback ?? "error",
}));

const photo: DraftImage = {
  status: "attached", provider: "openverse", id: "p1", title: "Python conference stage",
  image_url: "https://upload.wikimedia.org/p.jpg", thumbnail_url: "https://api.openverse.org/v1/images/p1/thumb/",
  page_url: "https://commons.wikimedia.org/p", license: "by", license_url: "https://creativecommons.org/licenses/by/4.0/",
  credit: 'Photo: "Python conference stage" by Jane Doe, CC BY via Wikimedia', requires_attribution: true,
  selected: "auto", alt: "Python conference stage",
};

describe("PostPhoto", () => {
  beforeEach(() => { get.mockReset(); put.mockReset(); });

  it("shows the real photo with its credit and licence links", () => {
    render(<PostPhoto draftId="d1" image={photo} editable onChanged={async () => {}} />);
    expect(screen.getByRole("img", { name: "Python conference stage" })).toHaveAttribute("src", photo.thumbnail_url);
    expect(screen.getByText(photo.credit!)).toBeInTheDocument();
    expect(screen.getByText("Real photo")).toBeInTheDocument();
    expect(screen.getByText("Credit added to post")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Licence" })).toHaveAttribute("href", photo.license_url);
  });

  it("explains why a post is text-only", () => {
    render(<PostPhoto draftId="d1" image={{ status: "none", reason: "No relevant real photo was found." }} editable
      onChanged={async () => {}} />);
    expect(screen.getByText("No relevant real photo was found.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Find a photo" })).toBeInTheDocument();
  });

  it("searches, blocks photos not allowed on the platform, and sends only provider + id", async () => {
    get.mockResolvedValue({ data: { query: "python", providers: ["openverse"], note: "X posts only use photos that need no credit line.",
      options: [
        { ...photo, id: "ok", title: "Usable", usable: true },
        { ...photo, id: "nope", title: "Needs credit", usable: false },
      ] } });
    put.mockResolvedValue({ data: {} });
    const onChanged = vi.fn(async () => {});
    render(<PostPhoto draftId="d1" image={photo} editable onChanged={onChanged} />);
    await userEvent.click(screen.getByRole("button", { name: "Change photo" }));
    expect(await screen.findByText("X posts only use photos that need no credit line.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Needs credit.*not allowed/ })).toBeDisabled();
    await userEvent.click(screen.getByRole("button", { name: "Use photo: Usable" }));
    expect(put).toHaveBeenCalledWith("/drafts/d1/image", { provider: "openverse", id: "ok" });
    expect(onChanged).toHaveBeenCalledWith(expect.stringContaining("Approve the new revision"));
  });

  it("hides editing controls once the post is published", () => {
    render(<PostPhoto draftId="d1" image={photo} editable={false} onChanged={async () => {}} />);
    expect(screen.queryByRole("button", { name: "Change photo" })).not.toBeInTheDocument();
  });
});
