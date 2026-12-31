import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { MailboxesPanel } from "@/components/mail/MailboxesPanel";
import type { MailAccounts, MailSetupGuide } from "@/lib/api/types";

const post = vi.fn();
const put = vi.fn();
vi.mock("@/lib/api/client", () => ({
  api: { post: (...a: unknown[]) => post(...a), put: (...a: unknown[]) => put(...a), delete: vi.fn() },
  errorMessage: (e: { message?: string }) => e.message ?? "error",
}));
let accounts: MailAccounts;
const guide: MailSetupGuide = {
  recommended: "smtp",
  smtp: { summary: "Works for Gmail, Yahoo…", steps: [{ text: "Create an app password.", url: null }], presets: [
    { key: "gmail", label: "Gmail / Google Workspace", host: "smtp.gmail.com", port: 587, security: "starttls",
      two_step_url: "https://myaccount.google.com/signinoptions/twosv", app_password_url: "https://myaccount.google.com/apppasswords", note: "" },
    { key: "yahoo", label: "Yahoo Mail", host: "smtp.mail.yahoo.com", port: 465, security: "ssl", two_step_url: null,
      app_password_url: null, note: "" }] },
  gmail: { title: "Gmail", summary: "Own Google app", redirect_uri: "https://api.example/api/v1/mail-accounts/oauth/gmail/callback",
    scopes: ["https://www.googleapis.com/auth/gmail.send"], steps: [{ text: "Create an OAuth client.", url: "https://console.cloud.google.com/auth/clients" }] },
  microsoft: { title: "Outlook", summary: "Own Entra app", redirect_uri: "https://api.example/api/v1/mail-accounts/oauth/microsoft/callback",
    scopes: ["Mail.Send"], steps: [] },
};
vi.mock("@/lib/api/hooks", () => ({
  useApi: (path: string) => ({ data: path === "/mail-accounts" ? accounts : guide, mutate: vi.fn() }),
}));

describe("MailboxesPanel", () => {
  beforeEach(() => {
    post.mockReset(); put.mockReset();
    accounts = { accounts: [], applicant_email: null, apps: { gmail: { configured: false, client_id_hint: null, tenant: null },
      microsoft: { configured: false, client_id_hint: null, tenant: null } } };
  });

  it("connects an app-password mailbox with the preset's server settings", async () => {
    post.mockResolvedValue({ data: {} });
    render(<MailboxesPanel />);
    expect(screen.getByRole("link", { name: "Create an app password" })).toHaveAttribute("href", "https://myaccount.google.com/apppasswords");
    await userEvent.type(screen.getByLabelText("Email address"), "ada@gmail.com");
    await userEvent.type(screen.getByLabelText("App password"), "abcd efgh ijkl mnop");
    await userEvent.click(screen.getByRole("button", { name: "Test and save" }));
    expect(post).toHaveBeenCalledWith("/mail-accounts/smtp", expect.objectContaining({ email_address: "ada@gmail.com",
      host: "smtp.gmail.com", port: 587, security: "starttls", password: "abcd efgh ijkl mnop", username: null }));
    expect(await screen.findByText(/nothing was sent/)).toBeInTheDocument();
  });

  it("switching to a preset with port 465 uses SSL", async () => {
    render(<MailboxesPanel />);
    await userEvent.selectOptions(screen.getByLabelText("Email provider"), "yahoo");
    expect(screen.getByLabelText("SMTP server")).toHaveValue("smtp.mail.yahoo.com");
    expect(screen.getByLabelText("Encryption")).toHaveValue("SSL");
  });

  it("guides Gmail OAuth with console links, the redirect URI and the user's own app", async () => {
    put.mockResolvedValue({ data: {} });
    render(<MailboxesPanel />);
    await userEvent.click(screen.getByRole("tab", { name: "Gmail (own Google app)" }));
    expect(screen.getByRole("link", { name: "Open" })).toHaveAttribute("href", "https://console.cloud.google.com/auth/clients");
    expect(screen.getByText("https://api.example/api/v1/mail-accounts/oauth/gmail/callback")).toBeInTheDocument();
    await userEvent.type(screen.getByLabelText("Client ID"), "123.apps.googleusercontent.com");
    await userEvent.type(screen.getByLabelText("Client secret"), "GOCSPX-x");
    await userEvent.click(screen.getByRole("button", { name: "Save app settings" }));
    expect(put).toHaveBeenCalledWith("/mail-accounts/apps/gmail", { client_id: "123.apps.googleusercontent.com",
      client_secret: "GOCSPX-x", tenant: null });
  });

  it("shows connected mailboxes and offers to put the sending address on the CV", async () => {
    put.mockResolvedValue({ data: {} });
    accounts = { ...accounts, applicant_email: "ada@personal.example", accounts: [{ id: "m1", provider: "gmail",
      email_address: "ada@gmail.com", display_name: "Ada", smtp_host: null, smtp_port: null, smtp_security: null,
      status: "expired", is_default: true, last_verified_at: null, last_error: "The mailbox sign-in expired.",
      created_at: "2026-12-30T00:00:00Z" }] };
    render(<MailboxesPanel />);
    expect(screen.getByText("Needs reconnecting")).toBeInTheDocument();
    expect(screen.getByText("The mailbox sign-in expired.")).toBeInTheDocument();
    expect(screen.getByText(/Your CV shows ada@personal.example/)).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Use ada@gmail.com on my CV" }));
    expect(put).toHaveBeenCalledWith("/profile/applicant", { values: { email: "ada@gmail.com" } });
  });
});
