import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { ImportList } from "@/components/knowledge/ImportList";
import type { ImportRecord } from "@/lib/api/types";

const del = vi.fn();
const refresh = vi.fn();
vi.mock("@/lib/api/client", () => ({
  api: { delete: (...args: unknown[]) => del(...args) },
  errorMessage: (e: { message?: string }) => e.message ?? "error",
}));
vi.mock("swr", () => ({ mutate: (...args: unknown[]) => refresh(...args) }));

const failed = { id: "i1", source_filename: "claude.json", provider: "claude", import_status: "failed", progress_percent: 100,
  conversation_count: 0, message_count: 0, new_message_count: 0, duplicate_count: 0, excluded_count: 0, rejected_count: 0,
  failed_count: 0, validation_report: {}, error_message: "Unrecognised export format", created_at: "2026-11-12T14:31:25Z",
  completed_at: null } as ImportRecord;

describe("ImportList delete (mobile parity in parity_test.dart)", () => {
  beforeEach(() => { del.mockReset().mockResolvedValue({ data: {} }); refresh.mockReset(); });

  it("deletes only after confirmation, then refreshes imports, conversations and profile", async () => {
    render(<ImportList imports={[failed]} />);
    await userEvent.click(screen.getByRole("button", { name: "Delete import claude.json" }));
    expect(screen.getByText(/didn't add any conversations/)).toBeInTheDocument();
    expect(del).not.toHaveBeenCalled();
    await userEvent.click(screen.getByRole("button", { name: "Delete import" }));
    expect(del).toHaveBeenCalledWith("/imports/i1", { params: { confirm: true } });
    const filter = refresh.mock.calls[0]![0] as (k: unknown) => boolean;
    expect(["/imports", "/conversations?limit=200", "/profile"].every(filter)).toBe(true);
    expect(filter("/dashboard")).toBe(false);
  });
});
