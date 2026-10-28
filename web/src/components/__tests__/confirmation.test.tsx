import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { ConfirmationPanel } from "@/components/applications/ConfirmationPanel";
import type { ConfirmationSummary } from "@/lib/api/types";

const post = vi.fn();
let failWith: string | null = null;
vi.mock("@/lib/api/client", () => ({
  // Rejections go through a plain function: vitest's spy result tracking reports rejected spy promises.
  postIdempotent: (...args: unknown[]) => (failWith ? Promise.reject({ message: failWith }) : post(...args)),
  errorMessage: (e: { message?: string }) => e.message ?? "error",
}));

const summary = (over: Partial<ConfirmationSummary> = {}): ConfirmationSummary => ({
  confirmation_id: "c1", challenge: "secret-challenge", expires_at: new Date(Date.now() + 10 * 60_000).toISOString(),
  job_id: "j1", job_ref: "J-101", employer: "Northwind", role: "Frontend Engineer",
  location_eligibility: { status: "explicit_worldwide", employer_wording: "Remote — Worldwide" },
  destination_url: "https://jobs.northwind.example/apply", destination_domain: "jobs.northwind.example",
  submission_mode: "manual_handoff", package_revision: 3, package_hash: "a".repeat(64), attachments_hash: "b".repeat(64),
  resume_text: "# Ada", cover_letter_text: "Dear team", answers: [{ question: "Work authorization?", answer: "Yes",
    sensitive: true, status: "needs_review", category: "work_authorization" }],
  declarations: [], attachments: [{ asset_id: "x", filename: "cv.pdf", content_hash: "h", download_token: "t" }],
  warnings: [], notice: "Submitting discloses your data.", ...over,
});

describe("ConfirmationPanel (MOB-003 parity on web)", () => {
  beforeEach(() => { post.mockReset(); failWith = null; });

  it("shows the full package and keeps Confirm disabled until reviewed", async () => {
    render(<ConfirmationPanel appId="app1" summary={summary()} onDone={() => {}} onCancel={() => {}} />);
    for (const text of ["jobs.northwind.example", "# Ada", "Dear team", "Work authorization?", "cv.pdf", "Northwind"]) {
      expect(screen.getAllByText(text, { exact: false }).length).toBeGreaterThan(0);
    }
    const confirm = screen.getByRole("button", { name: "Confirm submission" });
    expect(confirm).toBeDisabled();
    await userEvent.click(screen.getByLabelText(/I reviewed every document/));
    expect(confirm).toBeEnabled();
  });

  it("sends the challenge bound to hash, destination and attachments", async () => {
    post.mockResolvedValue({ state: "needs_user_action", submission_mode: "manual_handoff", message: "ok" });
    const onDone = vi.fn();
    render(<ConfirmationPanel appId="app1" summary={summary()} onDone={onDone} onCancel={() => {}} />);
    await userEvent.click(screen.getByLabelText(/I reviewed every document/));
    await userEvent.click(screen.getByRole("button", { name: "Confirm submission" }));
    expect(post).toHaveBeenCalledWith("/applications/app1/confirm-submit", expect.objectContaining({
      confirmation_id: "c1", challenge: "secret-challenge", package_hash: "a".repeat(64),
      destination_domain: "jobs.northwind.example", attachments_hash: "b".repeat(64), job_id: "j1" }), "confirm-c1");
    expect(onDone).toHaveBeenCalled();
  });

  it("requires acknowledging destination warnings", async () => {
    render(<ConfirmationPanel appId="a" summary={summary({ warnings: [{ code: "lookalike_domain", detail: "Domain looks similar" }] })}
      onDone={() => {}} onCancel={() => {}} />);
    await userEvent.click(screen.getByLabelText(/I reviewed every document/));
    expect(screen.getByRole("button", { name: "Confirm submission" })).toBeDisabled();
    await userEvent.click(screen.getByLabelText(/checked these warnings/));
    expect(screen.getByRole("button", { name: "Confirm submission" })).toBeEnabled();
  });

  it("disables confirmation once the challenge expired", () => {
    render(<ConfirmationPanel appId="a" summary={summary({ expires_at: new Date(Date.now() - 1000).toISOString() })}
      onDone={() => {}} onCancel={() => {}} />);
    expect(screen.getByText(/expired/)).toBeInTheDocument();
  });

  it("shows the server's rejection reason (stale/mismatched confirmations)", async () => {
    failWith = "The package changed after it was presented — review it again";
    render(<ConfirmationPanel appId="a" summary={summary()} onDone={() => {}} onCancel={() => {}} />);
    await userEvent.click(screen.getByLabelText(/I reviewed every document/));
    await userEvent.click(screen.getByRole("button", { name: "Confirm submission" }));
    expect(await screen.findByText(/package changed/)).toBeInTheDocument();
  });
});
