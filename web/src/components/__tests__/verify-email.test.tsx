import { act, fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import LoginPage from "@/app/login/page";
import RegisterPage from "@/app/register/page";
import VerifyEmailPage from "@/app/verify-email/page";

const post = vi.fn();
const replace = vi.fn();
const setToken = vi.fn();
let search: Record<string, string> = {};
vi.mock("next/navigation", () => ({
  useRouter: () => ({ replace }),
  useSearchParams: () => new URLSearchParams(search),
}));
vi.mock("@/lib/auth/store", () => ({ useAuth: { getState: () => ({ setToken }) } }));
vi.mock("@/lib/api/client", () => ({
  api: { post: (...args: unknown[]) => post(...args) },
  errorMessage: (e: { message?: string }) => e.message ?? "error",
  errorCode: (e: { code?: string }) => e.code,
  errorDetails: (e: { details?: Record<string, unknown> }) => e.details,
}));

describe("email verification (web; mobile parity in verify_email_test.dart)", () => {
  beforeEach(() => {
    post.mockReset(); replace.mockReset(); setToken.mockReset(); search = {};
  });

  it("sign-up sends the user to verify their email instead of signing in", async () => {
    post.mockResolvedValue({ data: { email: "ada@example.com", email_verified: false, dev_verification_code: "123456" } });
    render(<RegisterPage />);
    await userEvent.type(screen.getByLabelText("Your name"), "Ada");
    await userEvent.type(screen.getByLabelText("Email"), "ada@example.com");
    await userEvent.type(screen.getByLabelText("Password", { exact: true }), "a-long-passphrase");
    await userEvent.click(screen.getByRole("button", { name: "Create account" }));
    expect(post).toHaveBeenCalledTimes(1);
    expect(replace).toHaveBeenCalledWith("/verify-email?email=ada%40example.com&dev=123456");
    expect(setToken).not.toHaveBeenCalled();
  });

  it("signing in unverified reroutes to verification with the fresh code", async () => {
    post.mockRejectedValue({ code: "email_not_verified", details: { email: "ada@example.com" } });
    render(<LoginPage />);
    await userEvent.type(screen.getByLabelText("Email"), "ada@example.com");
    await userEvent.type(screen.getByLabelText("Password", { exact: true }), "a-long-passphrase");
    await userEvent.click(screen.getByRole("button", { name: "Sign in" }));
    expect(replace).toHaveBeenCalledWith("/verify-email?email=ada%40example.com");
    expect(setToken).not.toHaveBeenCalled();
  });

  it("a correct code signs in and continues to onboarding", async () => {
    search = { email: "ada@example.com", dev: "654321" };
    post.mockResolvedValue({ data: { access_token: "tok" } });
    render(<VerifyEmailPage />);
    expect(screen.getByText("654321")).toBeInTheDocument();
    await userEvent.type(screen.getByLabelText("Verification code"), "65a4321");
    expect(screen.getByLabelText("Verification code")).toHaveValue("654321");
    await userEvent.click(screen.getByRole("button", { name: "Verify email" }));
    expect(post).toHaveBeenCalledWith("/auth/email/verify", { email: "ada@example.com", code: "654321", client: "web" });
    expect(setToken).toHaveBeenCalledWith("tok");
    expect(replace).toHaveBeenCalledWith("/onboarding");
  });

  it("shows server errors and allows a resend after the cooldown", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    search = { email: "ada@example.com" };
    post.mockRejectedValueOnce({ message: "That code isn't right." });
    render(<VerifyEmailPage />);
    fireEvent.change(screen.getByLabelText("Verification code"), { target: { value: "111111" } });
    fireEvent.click(screen.getByRole("button", { name: "Verify email" }));
    expect(await screen.findByText("That code isn't right.")).toBeInTheDocument();
    expect(screen.getByText(/resend in/)).toBeInTheDocument();
    for (let i = 0; i < 61; i++) await act(async () => { vi.advanceTimersByTime(1000); });
    post.mockResolvedValueOnce({ data: { message: "A new code is on its way.", retry_after_seconds: 60 } });
    fireEvent.click(await screen.findByRole("button", { name: "send a new code" }));
    expect(await screen.findByText("A new code is on its way.")).toBeInTheDocument();
    expect(post).toHaveBeenLastCalledWith("/auth/email/resend", { email: "ada@example.com" });
    vi.useRealTimers();
  });

  it("explains a missing email", () => {
    render(<VerifyEmailPage />);
    expect(screen.getByText(/don.t know which email/)).toBeInTheDocument();
  });
});
