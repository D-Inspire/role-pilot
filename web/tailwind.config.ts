import type { Config } from "tailwindcss";

import { tailwindColors, tokens } from "./src/styles/tokens";

// All colors come from packages/design-tokens/tokens.json (via generated CSS variables).
// No hard-coded hex values in components — use classes like bg-surface, text-text-muted, bg-primary-soft.
const config: Config = {
  content: ["./src/**/*.{ts,tsx}"],
  darkMode: ["class", '[data-theme="dark"]'],
  theme: {
    colors: { transparent: "transparent", current: "currentColor", ...tailwindColors },
    borderRadius: {
      none: "0",
      sm: `${tokens.radius.sm}px`,
      DEFAULT: `${tokens.radius.md}px`,
      md: `${tokens.radius.md}px`,
      lg: `${tokens.radius.lg}px`,
      full: "9999px",
    },
    fontFamily: { sans: [tokens.font.family, "ui-sans-serif", "system-ui", "-apple-system", "Segoe UI", "sans-serif"] },
    extend: {
      fontSize: Object.fromEntries(Object.entries(tokens.font.size).map(([k, v]) => [k, `${v}px`])),
      boxShadow: { soft: tokens.shadow.soft },
      maxWidth: { prose: "70ch" },
      transitionDuration: { fast: `${tokens.motion.fastMs}ms`, base: `${tokens.motion.baseMs}ms` },
    },
  },
  plugins: [],
};

export default config;
