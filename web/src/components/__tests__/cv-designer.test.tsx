import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { contrastOnWhite, CvDesigner } from "@/components/cv/CvDesigner";
import type { CvCatalog, CvStyle } from "@/lib/api/types";

const post = vi.fn();
const put = vi.fn();
let putError: { message: string; details: unknown } | null = null;
vi.mock("@/lib/api/client", () => ({
  api: { post: (...a: unknown[]) => post(...a), put: (...a: unknown[]) => (putError ? Promise.reject(putError) : put(...a)), delete: vi.fn() },
  errorMessage: (e: { message?: string }) => e.message ?? "error",
  errorDetails: (e: { details?: Record<string, unknown> }) => e.details,
}));
const emerald = { heading: "#1F2937", accent: "#13805B", text: "#1F2937", muted: "#5A6370" };
const sections = [{ key: "summary", label: "Professional summary" }, { key: "skills", label: "Skills" },
  { key: "experience", label: "Experience" }];
const def: CvStyle = { template: "classic", palette: "emerald", colors: emerald, font: "poppins",
  section_order: ["summary", "skills", "experience"], hidden_sections: [] };
const catalog: CvCatalog = {
  templates: [{ key: "classic", label: "Classic", description: "One column", ats_friendly: true },
    { key: "modern", label: "Modern", description: "Sidebar", ats_friendly: false }],
  palettes: [{ key: "emerald", label: "Emerald", colors: emerald },
    { key: "navy", label: "Navy", colors: { heading: "#14213D", accent: "#1D4E89", text: "#1F2937", muted: "#55606E" } }],
  fonts: [{ key: "poppins", label: "Poppins", kind: "sans" }, { key: "ptserif", label: "PT Serif", kind: "serif" }],
  sections, default_style: def, min_contrast: { text: 4.5, muted: 4.5, heading: 3, accent: 3 },
};
const mutate = vi.fn();
vi.mock("@/lib/api/hooks", () => ({
  useApi: (path: string) => ({ data: path === "/cv-styles/catalog" ? catalog : { style: def, is_default: true }, mutate }),
}));

describe("CvDesigner", () => {
  beforeEach(() => { post.mockReset(); put.mockReset(); mutate.mockReset(); putError = null; });

  it("computes WCAG contrast on white", () => {
    expect(contrastOnWhite("#000000")).toBe(21);
    expect(contrastOnWhite("#FFFFFF")).toBe(1);
  });

  it("saves the chosen template, palette, font and section order", async () => {
    put.mockResolvedValue({ data: { style: def, is_default: false } });
    render(<CvDesigner />);
    expect(screen.getByRole("button", { name: "Save as my CV design" })).toBeDisabled();
    await userEvent.click(screen.getByRole("radio", { name: /Modern/ }));
    expect(screen.getByText("Less ATS-friendly")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("radio", { name: /Navy/ }));
    await userEvent.selectOptions(screen.getByLabelText("Font"), "ptserif");
    await userEvent.click(screen.getByRole("button", { name: "Move Experience up" }));
    await userEvent.click(screen.getByLabelText("Skills"));
    await userEvent.click(screen.getByRole("button", { name: "Save as my CV design" }));
    expect(put).toHaveBeenCalledWith("/me/cv-style", expect.objectContaining({
      template: "modern", palette: "navy", font: "ptserif", section_order: ["summary", "experience", "skills"],
      hidden_sections: ["skills"] }));
  });

  it("flags an unreadable custom colour and offers the server's suggestion", async () => {
    putError = { message: "Some colours are too light to read on white (body text).",
      details: { problems: [{ field: "text", label: "Body text", ratio: 1.5, required: 4.5, suggestion: "#6B6B6B" }] } };
    render(<CvDesigner />);
    const text = screen.getByLabelText("Body text");
    await userEvent.clear(text);
    await userEvent.type(text, "#DDDDDD");
    expect(screen.getByText(/needs 4.5:1/)).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Save as my CV design" }));
    expect(await screen.findByText(/too light to read/)).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Use #6B6B6B instead" }));
    expect(screen.getByLabelText("Body text")).toHaveValue("#6B6B6B");
  });

  it("previews the unsaved design as a real PDF", async () => {
    const open = vi.spyOn(window, "open").mockImplementation(() => null);
    post.mockResolvedValue({ data: { url: "/api/v1/cv-styles/preview?token=t" } });
    render(<CvDesigner />);
    await userEvent.click(screen.getByRole("radio", { name: /Modern/ }));
    await userEvent.click(screen.getByRole("button", { name: "Preview PDF" }));
    expect(post).toHaveBeenCalledWith("/cv-styles/preview-link", { style: expect.objectContaining({ template: "modern" }) });
    expect(open).toHaveBeenCalledWith("/api/v1/cv-styles/preview?token=t", "_blank", "noopener");
  });
});
