import { dirname } from "node:path";
import { fileURLToPath } from "node:url";
import { FlatCompat } from "@eslint/eslintrc";

const compat = new FlatCompat({ baseDirectory: dirname(fileURLToPath(import.meta.url)) });

const config = [
  { ignores: [".next/**", "node_modules/**", "src/lib/api/schema.d.ts", ".api-check.d.ts", "playwright-report/**", "next-env.d.ts", "test-results/**"] },
  ...compat.extends("next/core-web-vitals", "next/typescript"),
  {
    rules: {
      // Design system rule (PRD §D.3.5): colors only via tokens — no literal hex in components.
      "no-restricted-syntax": [
        "error",
        { selector: "Literal[value=/#[0-9a-fA-F]{6}$/]", message: "Use design tokens instead of hex colors." },
      ],
    },
  },
  { files: ["src/styles/tokens.ts"], rules: { "no-restricted-syntax": "off" } },
  // Test fixtures carry user data such as CV colours (rendered into PDFs, not the UI), so hex values are allowed there.
  { files: ["src/**/__tests__/**", "e2e/**"], rules: { "no-restricted-syntax": "off" } },
];

export default config;
