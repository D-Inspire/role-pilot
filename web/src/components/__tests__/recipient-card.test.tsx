import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { RecipientCard } from "@/components/applications/RecipientCard";
import type { RecipientInfo } from "@/lib/api/types";

const patch = vi.fn();
let failWith: string | null = null;
vi.mock("@/lib/api/client", () => ({
  api: { patch: (...args: unknown[]) => (failWith ? Promise.reject({ message: failWith }) : patch(...args)) },
  errorMessage: (e: { message?: string }) => e.message ?? "error",
}));
let info: RecipientInfo;
const mutate = vi.fn();
vi.mock("@/lib/api/hooks", () => ({ useApi: () => ({ data: info, mutate }) }));

const base = (over: Partial<RecipientInfo> = {}): RecipientInfo => ({
  recipient_email: null, recipient_source: null, signals: [], suggested: "careers@acme.example", editable: true,
  candidates: [
    { email: "careers@acme.example", source: "extracted", excerpt: "send your CV to careers@acme.example", obfuscated: false, signals: [] },
    { email: "acme.jobs@gmail.com", source: "extracted", excerpt: "or acme.jobs@gmail.com", obfuscated: false,
      signals: [{ code: "free_mail", severity: "warning", detail: "This is a personal gmail.com address" }] },
  ], ...over,
});

describe("RecipientCard", () => {
  beforeEach(() => { patch.mockReset(); mutate.mockReset(); failWith = null; info = base(); });

  it("lists addresses found in the job with their warnings and lets the user pick one", async () => {
    patch.mockResolvedValue({ data: base({ recipient_email: "careers@acme.example", recipient_source: "extracted" }) });
    const onChanged = vi.fn();
    render(<RecipientCard appId="a1" onChanged={onChanged} />);
    expect(screen.getByText(/No recipient chosen/)).toBeInTheDocument();
    expect(screen.getByText("Suggested")).toBeInTheDocument();
    expect(screen.getByText(/personal gmail.com address/)).toBeInTheDocument();
    await userEvent.click(screen.getAllByRole("button", { name: "Use this" })[0]!);
    expect(patch).toHaveBeenCalledWith("/applications/a1/email", { recipient_email: "careers@acme.example" });
    expect(onChanged).toHaveBeenCalled();
  });

  it("saves a typed address and shows the server's reason when it's rejected", async () => {
    failWith = "That's a no-reply address";
    render(<RecipientCard appId="a1" />);
    await userEvent.type(screen.getByLabelText("Or type an address"), "noreply@acme.example");
    await userEvent.click(screen.getByRole("button", { name: "Save" }));
    expect(screen.getByText("That's a no-reply address")).toBeInTheDocument();
  });

  it("shows the chosen recipient and hides editing once the application is locked", () => {
    info = base({ recipient_email: "careers@acme.example", recipient_source: "user", editable: false });
    render(<RecipientCard appId="a1" />);
    expect(screen.getByText("careers@acme.example")).toBeInTheDocument();
    expect(screen.getByText("entered by you")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Use this" })).not.toBeInTheDocument();
    expect(screen.queryByLabelText("Or type an address")).not.toBeInTheDocument();
  });
});
