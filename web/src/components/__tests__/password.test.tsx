import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import ForgotPasswordPage from "@/app/forgot-password/page";
import ResetPasswordPage from "@/app/reset-password/page";

const post = vi.fn();
let token: string | null = "reset-token";
vi.mock("next/navigation", () => ({ useSearchParams: () => new URLSearchParams(token ? { token } : {}) }));
vi.mock("@/lib/api/client", () => ({
  api: { post: (...args: unknown[]) => post(...args) },
  errorMessage: (e: { message?: string }) => e.message ?? "error",
}));

describe("password reset (web; mobile parity in widget_test.dart)", () => {
  beforeEach(() => { post.mockReset(); token = "reset-token"; });

  it("forgot password shows the generic reply and the development-only link", async () => {
    post.mockResolvedValue({ data: { message: "If an account exists…", dev_reset_token: "abc" } });
    render(<ForgotPasswordPage />);
    await userEvent.type(screen.getByLabelText("Email"), "ada@example.com");
    await userEvent.click(screen.getByRole("button", { name: "Send reset link" }));
    expect(post).toHaveBeenCalledWith("/auth/password/forgot", { email: "ada@example.com" });
    expect(await screen.findByText("If an account exists…")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Choose a new password" })).toHaveAttribute("href", "/reset-password?token=abc");
  });

  it("reset requires matching passwords and sends the token from the link", async () => {
    post.mockResolvedValue({ data: { message: "Password updated." } });
    render(<ResetPasswordPage />);
    await userEvent.type(screen.getByLabelText("New password"), "a-long-new-passphrase");
    await userEvent.type(screen.getByLabelText("Repeat new password"), "something-else-entirely");
    await userEvent.click(screen.getByRole("button", { name: "Set new password" }));
    expect(await screen.findByText("Passwords don't match")).toBeInTheDocument();
    expect(post).not.toHaveBeenCalled();
    await userEvent.clear(screen.getByLabelText("Repeat new password"));
    await userEvent.type(screen.getByLabelText("Repeat new password"), "a-long-new-passphrase");
    await userEvent.click(screen.getByRole("button", { name: "Set new password" }));
    expect(post).toHaveBeenCalledWith("/auth/password/reset", { token: "reset-token", new_password: "a-long-new-passphrase" });
    expect(await screen.findByText("Password updated.")).toBeInTheDocument();
  });

  it("explains a link without a token", () => {
    token = null;
    render(<ResetPasswordPage />);
    expect(screen.getByText(/reset link is incomplete/)).toBeInTheDocument();
  });
});
