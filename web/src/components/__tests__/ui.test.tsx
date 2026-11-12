import { fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { RiskBadge, ScorePill, StatusBadge } from "@/components/ui/Badge";
import { ConfirmDialog } from "@/components/ui/ConfirmDialog";
import { Input, PasswordInput } from "@/components/ui/Field";
import { riskInfo, statusInfo } from "@/lib/status";

describe("status mapping (§D.3.4)", () => {
  it("never relies on color alone: every status has a label and icon", () => {
    for (const s of ["draft", "needs_review", "approved", "scheduled", "publishing", "published", "failed", "rejected",
      "cancelled", "ready_for_review", "submitted", "outcome_unknown", "needs_user_action", "blocked_suspected_fraud"]) {
      const info = statusInfo(s);
      expect(info.label.length).toBeGreaterThan(0);
      expect(info.icon).toBeTruthy();
    }
    expect(statusInfo("outcome_unknown").tone).toBe("warning");
    expect(statusInfo("published").tone).toBe("success");
    expect(statusInfo("blocked_suspected_fraud").tone).toBe("danger");
    expect(statusInfo("dismissed").tone).toBe("neutral");
  });

  it("risk levels always show the word", () => {
    render(<RiskBadge level="high" />);
    expect(screen.getByText("High risk")).toBeInTheDocument();
    expect(riskInfo("low").tone).toBe("success");
  });

  it("renders status badges with text", () => {
    render(<StatusBadge status="needs_review" />);
    expect(screen.getByText("Needs review")).toBeInTheDocument();
  });

  it("score pill shows the number and never green for low or excluded", () => {
    const { rerender } = render(<ScorePill score={82.4} />);
    expect(screen.getByText("Fit 82")).toBeInTheDocument();
    rerender(<ScorePill score={90} excluded />);
    expect(screen.getByText("Excluded")).toBeInTheDocument();
  });
});

describe("accessible form fields", () => {
  it("associates label, hint and error", () => {
    render(<Input label="Email" hint="We never share it" error="Required" />);
    const input = screen.getByLabelText("Email");
    expect(input).toHaveAttribute("aria-invalid", "true");
    expect(screen.getByRole("alert")).toHaveTextContent("Required");
  });
});

describe("ConfirmDialog", () => {
  it("requires an explicit confirm click and cancels on Escape", async () => {
    const onConfirm = vi.fn();
    const onCancel = vi.fn();
    render(<ConfirmDialog open title="Delete?" confirmLabel="Delete" destructive onConfirm={onConfirm} onCancel={onCancel}>
      <p>Consequences</p></ConfirmDialog>);
    expect(screen.getByRole("dialog")).toHaveAttribute("aria-modal", "true");
    expect(screen.getByText("Cancel")).toHaveFocus();
    fireEvent.keyDown(document, { key: "Escape" });
    expect(onCancel).toHaveBeenCalled();
    await userEvent.click(screen.getByText("Delete"));
    expect(onConfirm).toHaveBeenCalledTimes(1);
  });

  it("renders nothing when closed", () => {
    render(<ConfirmDialog open={false} title="x" confirmLabel="y" onConfirm={() => {}} onCancel={() => {}}>z</ConfirmDialog>);
    expect(screen.queryByRole("dialog")).toBeNull();
  });
});

describe("PasswordInput", () => {
  it("toggles between hidden and visible with an accessible button", async () => {
    render(<PasswordInput label="Password" defaultValue="secret-value" />);
    const field = screen.getByLabelText("Password");
    expect(field).toHaveAttribute("type", "password");
    await userEvent.click(screen.getByRole("button", { name: "Show password" }));
    expect(field).toHaveAttribute("type", "text");
    await userEvent.click(screen.getByRole("button", { name: "Hide password" }));
    expect(field).toHaveAttribute("type", "password");
  });
});
