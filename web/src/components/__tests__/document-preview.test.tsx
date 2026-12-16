import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { DocumentPreview } from "@/components/applications/DocumentPreview";

describe("DocumentPreview (mobile parity in parity_test.dart)", () => {
  it("renders headings, bullets and bold text without injecting HTML", () => {
    render(<DocumentPreview label="CV variant" text={"# Ada Tester\n## Core Skills\n**Aligned with this role:** React\n- Built <b>APIs</b>"} />);
    expect(screen.getByRole("heading", { name: "Ada Tester" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Core Skills" })).toBeInTheDocument();
    expect(screen.getByText("Aligned with this role:").tagName).toBe("STRONG");
    expect(screen.getByRole("listitem")).toHaveTextContent("Built <b>APIs</b>");
  });
});
