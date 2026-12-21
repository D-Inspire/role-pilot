import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { ExportPanel } from "@/components/applications/ExportPanel";

const post = vi.fn();
vi.mock("@/lib/api/client", () => ({
  api: { post: (...args: unknown[]) => post(...args) },
  errorMessage: (e: { message?: string }) => e.message ?? "error",
}));

describe("ExportPanel (mobile parity in parity_test.dart)", () => {
  beforeEach(() => { post.mockReset().mockResolvedValue({ data: { url: "/api/v1/application-documents/download?token=t" } }); });

  it("downloads the PDF through a short-lived link and copies text", async () => {
    const assign = vi.fn();
    vi.stubGlobal("location", { ...window.location, assign });
    const user = userEvent.setup();
    const writeText = vi.spyOn(navigator.clipboard, "writeText");
    render(<ExportPanel appId="a1" coverLetter="Dear team," resume={"# Ada\n**Engineer**"} dirty={false}
      answers={[{ question: "Why us?", answer: "Because." }]} />);
    await user.click(screen.getByRole("button", { name: "Download CV (PDF)" }));
    expect(post).toHaveBeenCalledWith("/applications/a1/documents/cv/download-link");
    expect(assign).toHaveBeenCalledWith("/api/v1/application-documents/download?token=t");
    await user.click(screen.getByRole("button", { name: "Copy cover letter" }));
    expect(writeText).toHaveBeenLastCalledWith("Dear team,");
    await user.click(screen.getByRole("button", { name: "Copy CV text" }));
    expect(writeText).toHaveBeenLastCalledWith("Ada\nEngineer");
    await user.click(screen.getByRole("button", { name: "Copy answer: Why us?" }));
    expect(writeText).toHaveBeenLastCalledWith("Because.");
    vi.unstubAllGlobals();
  });

  it("blocks downloads of unsaved edits", () => {
    render(<ExportPanel appId="a1" coverLetter="x" resume="y" dirty answers={[]} />);
    expect(screen.getByRole("button", { name: "Download CV (PDF)" })).toBeDisabled();
  });
});
