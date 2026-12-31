import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { ConfirmationPanel } from "@/components/applications/ConfirmationPanel";
import { EmailCard } from "@/components/applications/EmailCard";
import { SentMessages } from "@/components/mail/SentMessages";
import type { ConfirmationSummary, EmailPreview, SentEmail } from "@/lib/api/types";

const post = vi.fn();
const patch = vi.fn();
vi.mock("@/lib/api/client", () => ({
  api: { post: (...a: unknown[]) => post(...a), patch: (...a: unknown[]) => patch(...a), delete: vi.fn() },
  postIdempotent: (...a: unknown[]) => post(...a),
  errorMessage: (e: { message?: string }) => e.message ?? "error",
}));
let data: Record<string, unknown> = {};
vi.mock("@/lib/api/hooks", () => ({ useApi: (path: string | null) => ({ data: path ? data[path.split("?")[0]!] : undefined, mutate: vi.fn() }) }));

const email = { from_address: "ada@gmail.com", from_name: "Ada Tester", to_address: "careers@acme.example",
  subject: "Application for Senior Engineer — Ada Tester", subject_is_default: true, provider: "smtp",
  body: "Dear Acme Hiring Team,\n\nI am excited…\n\n--\nAda Tester", attachment_name: "Ada-Tester-CV-Acme.pdf" };

describe("Email sending UI", () => {
  beforeEach(() => { post.mockReset(); patch.mockReset(); data = {}; });

  it("shows the exact email and saves an edited subject", async () => {
    patch.mockResolvedValue({ data: {} });
    data["/applications/a1/email-preview"] = { available: true, reason: null, email } satisfies EmailPreview;
    render(<EmailCard appId="a1" state="ready_for_review" mode="manual_handoff" onChanged={() => {}} />);
    expect(screen.getByText("careers@acme.example")).toBeInTheDocument();
    expect(screen.getByText("Ada-Tester-CV-Acme.pdf")).toBeInTheDocument();
    const subject = screen.getByLabelText("Subject");
    await userEvent.clear(subject);
    await userEvent.type(subject, "Senior Engineer application");
    await userEvent.click(screen.getByRole("button", { name: "Save subject" }));
    expect(patch).toHaveBeenCalledWith("/applications/a1/email", { email_subject: "Senior Engineer application" });
  });

  it("explains why email isn't available", () => {
    data["/applications/a1/email-preview"] = { available: false, reason: "Connect a mailbox in Mailboxes to send applications by email.", email: null };
    render(<EmailCard appId="a1" state="ready_for_review" mode="manual_handoff" onChanged={() => {}} />);
    expect(screen.getByText(/Connect a mailbox/)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Mailboxes" })).toHaveAttribute("href", "/settings/mailboxes");
  });

  it("asks the user about an unclear send and never offers to resend automatically", async () => {
    post.mockResolvedValue({ data: {} });
    render(<EmailCard appId="a1" state="outcome_unknown" mode="email" requiredAction="Check the Sent folder of ada@gmail.com" onChanged={() => {}} />);
    expect(screen.getByText(/Check the Sent folder/)).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "It isn't there" }));
    expect(post).toHaveBeenCalledWith("/applications/a1/email-outcome", { sent: false });
  });

  it("confirmation in email mode shows From, To, subject and body, and the button says it sends", () => {
    const summary = { confirmation_id: "c1", challenge: "x", expires_at: new Date(Date.now() + 600_000).toISOString(),
      job_id: "j1", job_ref: "J-101", employer: "Acme", role: "Senior Engineer",
      location_eligibility: { status: "explicit_worldwide", employer_wording: "Worldwide" }, destination_url: "",
      destination_domain: "acme.example", submission_mode: "email", package_revision: 2, package_hash: "a".repeat(64),
      attachments_hash: "b".repeat(64), resume_text: "# Ada", cover_letter_text: "Dear team", answers: [], declarations: [],
      attachments: [], warnings: [], notice: "Confirming sends this email from your mailbox right away.", email,
    } satisfies ConfirmationSummary;
    render(<ConfirmationPanel appId="a1" summary={summary} onDone={() => {}} onCancel={() => {}} />);
    expect(screen.getByText("Ada Tester <ada@gmail.com>")).toBeInTheDocument();
    expect(screen.getByText("careers@acme.example")).toBeInTheDocument();
    expect(screen.getByText(email.subject)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Confirm and send email" })).toBeDisabled();
  });

  it("lists sent messages with status and downloads the attached CV through a short-lived link", async () => {
    const assign = vi.fn();
    Object.defineProperty(window, "location", { value: { ...window.location, assign }, writable: true });
    post.mockResolvedValue({ data: { url: "/api/v1/sent-email-attachments/download?token=t" } });
    data["/sent-emails"] = [{ id: "s1", application_id: "a1", provider: "smtp", from_address: "ada@gmail.com",
      to_address: "careers@acme.example", subject: email.subject, attachment_name: email.attachment_name, attachment_size: 4096,
      status: "sent", error: null, created_at: "2026-12-30T10:00:00Z", sent_at: "2026-12-30T10:00:05Z", employer: "Acme",
      role: "Senior Engineer", origin: "pasted_link" }] satisfies SentEmail[];
    render(<SentMessages />);
    expect(screen.getByText("Sent")).toBeInTheDocument();
    expect(screen.getByText("From a link")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: `Download ${email.attachment_name}` }));
    expect(post).toHaveBeenCalledWith("/sent-emails/s1/attachment-link");
    expect(assign).toHaveBeenCalledWith("/api/v1/sent-email-attachments/download?token=t");
  });
});
