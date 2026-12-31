import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { LinkImport } from "@/components/jobs/LinkImport";
import type { LinkPreview } from "@/lib/api/types";

const previewPost = vi.fn();
const importPost = vi.fn();
vi.mock("@/lib/api/client", () => ({
  api: { post: (...args: unknown[]) => previewPost(...args) },
  postIdempotent: (...args: unknown[]) => importPost(...args),
  errorMessage: (e: { message?: string }) => e.message ?? "error",
}));

const ready = (over: Partial<LinkPreview> = {}): LinkPreview => ({
  status: "ready", reason: null, message: null, url: "https://careers.acme.example/j/1",
  canonical_url: "https://careers.acme.example/j/1", extraction_method: "jsonld",
  fields: { title: "Senior Python Engineer", employer: "Acme", location_text: "Remote · Worldwide",
    employment_type: "FULL_TIME", compensation_text: null, apply_url: "https://careers.acme.example/j/1",
    description_excerpt: "We build payments.", description_chars: 1800 },
  field_sources: { title: "jsonld", employer: "jsonld" }, requirements_required: ["3+ years of Python"],
  requirements_preferred: ["Kubernetes"], skills_required: ["Python"], remote_status: "remote",
  eligibility_status: "explicit_worldwide", eligibility_text: "Worldwide", risk_level: "low", risk_flags: [],
  injection_suspected: false, existing: null, ...over,
});

async function readLink() {
  await userEvent.type(screen.getByLabelText("Job link"), "https://careers.acme.example/j/1");
  await userEvent.click(screen.getByRole("button", { name: "Read job" }));
}

describe("LinkImport (apply from link)", () => {
  beforeEach(() => { previewPost.mockReset(); importPost.mockReset(); });

  it("shows what was read, lets the user correct it, and drafts with the corrections", async () => {
    previewPost.mockResolvedValue({ data: ready() });
    importPost.mockResolvedValue({ application_id: "app1", job_id: "j1" });
    const onImported = vi.fn();
    render(<LinkImport onImported={onImported} />);
    await readLink();
    expect(screen.getByDisplayValue("Senior Python Engineer")).toBeInTheDocument();
    expect(screen.getByText("3+ years of Python")).toBeInTheDocument();
    expect(screen.getByText("Kubernetes (preferred)")).toBeInTheDocument();
    const pay = screen.getByLabelText("Pay");
    await userEvent.type(pay, "USD 100k");
    await userEvent.click(screen.getByRole("button", { name: "Draft my application" }));
    expect(importPost).toHaveBeenCalledWith("/jobs/import-link", expect.objectContaining({
      url: "https://careers.acme.example/j/1", prepare: true, overrides: { compensation_text: "USD 100k" } }),
    expect.stringMatching(/-draft$/), 90_000);
    expect(onImported).toHaveBeenCalledWith({ application_id: "app1", job_id: "j1" });
  });

  it("asks for the job text when the page can't be read", async () => {
    previewPost.mockResolvedValue({ data: { status: "needs_text", reason: "login_required", url: "u", canonical_url: "u",
      message: "linkedin.com only shows jobs to signed-in users." } });
    render(<LinkImport onImported={() => {}} />);
    await readLink();
    expect(screen.getByText(/only shows jobs to signed-in users/)).toBeInTheDocument();
    expect(screen.getByLabelText("Job text")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Draft my application" })).not.toBeInTheDocument();
  });

  it("requires acknowledging a high-risk listing and flags hidden instructions", async () => {
    previewPost.mockResolvedValue({ data: ready({ risk_level: "high", injection_suspected: true,
      risk_flags: [{ code: "upfront_payment", detail: "Asks for an upfront fee" }] }) });
    render(<LinkImport onImported={() => {}} />);
    await readLink();
    expect(screen.getByText("Asks for an upfront fee")).toBeInTheDocument();
    expect(screen.getByText(/instructions aimed at AI tools/)).toBeInTheDocument();
    const draft = screen.getByRole("button", { name: "Draft my application" });
    expect(draft).toBeDisabled();
    await userEvent.click(screen.getByLabelText(/checked this employer independently/));
    expect(draft).toBeEnabled();
  });

  it("links to the existing application instead of drafting again", async () => {
    previewPost.mockResolvedValue({ data: ready({ existing: { job_id: "j1", ref_number: 101, application_id: "app9",
      application_state: "ready_for_review" }, message: "You've already added this job; it will be reused." }) });
    render(<LinkImport onImported={() => {}} />);
    await readLink();
    expect(screen.getByRole("link", { name: "Open my application" })).toHaveAttribute("href", "/applications/app9");
    expect(screen.queryByRole("button", { name: "Draft my application" })).not.toBeInTheDocument();
  });
});
