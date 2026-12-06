#!/usr/bin/env node
// Generates platform theme files from tokens.json (PRD §D.3.5).
//   node build.mjs          → write web + Flutter outputs
//   node build.mjs --check  → fail if outputs drift from tokens.json, or any contrast pair fails (CI)
import { readFileSync, writeFileSync, mkdirSync, existsSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const root = resolve(here, "../../..");
const tokens = JSON.parse(readFileSync(resolve(here, "../tokens.json"), "utf8"));
const check = process.argv.includes("--check");

const BANNER = "GENERATED FROM packages/design-tokens/tokens.json — DO NOT EDIT. Run `npm run tokens` in /web.";

// ---------------------------------------------------------------- contrast (WCAG 2.x)
function luminance(hex) {
  const n = hex.replace("#", "");
  const c = [0, 2, 4].map((i) => parseInt(n.slice(i, i + 2), 16) / 255)
    .map((v) => (v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4));
  return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2];
}
export function contrast(a, b) {
  const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x);
  return (hi + 0.05) / (lo + 0.05);
}
const failures = [];
const report = [];
// Web uses light/dark; the Flutter app uses the warm mobile.light/mobile.dark palettes. All must pass.
const palettes = { light: tokens.light, dark: tokens.dark, "mobile.light": tokens.mobile.light, "mobile.dark": tokens.mobile.dark };
for (const [mode, palette] of Object.entries(palettes)) {
  for (const [fg, bg, min] of tokens.contrastPairs) {
    const ratio = contrast(palette[fg], palette[bg]);
    report.push(`${mode.padEnd(12)} ${fg.padEnd(13)} on ${bg.padEnd(13)} ${ratio.toFixed(2)} (min ${min})`);
    if (ratio < min) failures.push(`${mode}: ${fg} on ${bg} = ${ratio.toFixed(2)} < ${min}`);
  }
  for (const [k, v] of Object.entries(palette)) {
    if (/^#(000000|FFFFFF)$/i.test(v) && ["bg"].includes(k)) failures.push(`${mode}.${k} uses pure black/white`);
  }
}

// Text on the mobile hero gradient (brand.on) must stay readable as large text at every gradient stop.
for (const stop of ["start", "mid", "end"]) {
  const ratio = contrast(tokens.mobile.brand.on, tokens.mobile.brand[stop]);
  report.push(`mobile.brand on ${stop.padEnd(13)} ${ratio.toFixed(2)} (min 3)`);
  if (ratio < 3) failures.push(`mobile.brand: on over ${stop} = ${ratio.toFixed(2)} < 3`);
}

// ---------------------------------------------------------------- outputs
const kebab = (s) => s.replace(/[A-Z]/g, (m) => "-" + m.toLowerCase());
const rgb = (hex) => [0, 2, 4].map((i) => parseInt(hex.replace("#", "").slice(i, i + 2), 16)).join(" ");
const cssVars = (mode) => Object.entries(tokens[mode]).map(([k, v]) => `  --color-${kebab(k)}: ${rgb(v)};`).join("\n");

const css = `/* ${BANNER} */
:root {
${cssVars("light")}
  --radius-sm: ${tokens.radius.sm}px;
  --radius-md: ${tokens.radius.md}px;
  --radius-lg: ${tokens.radius.lg}px;
  --shadow-soft: ${tokens.shadow.soft};
  --motion-fast: ${tokens.motion.fastMs}ms;
  --motion-base: ${tokens.motion.baseMs}ms;
  --motion-easing: ${tokens.motion.easing};
  color-scheme: light;
}
@media (prefers-color-scheme: dark) {
  :root:not([data-theme="light"]) {
${cssVars("dark").replace(/^ {2}/gm, "    ")}
    color-scheme: dark;
  }
}
:root[data-theme="dark"] {
${cssVars("dark")}
  color-scheme: dark;
}
@media (prefers-reduced-motion: reduce) {
  :root { --motion-fast: 0ms; --motion-base: 0ms; }
}
`;

const colorKeys = Object.keys(tokens.light);
const ts = `// ${BANNER}
export const tokens = ${JSON.stringify({ light: tokens.light, dark: tokens.dark, radius: tokens.radius,
  spacing: tokens.spacing, font: tokens.font, shadow: tokens.shadow, motion: tokens.motion }, null, 2)} as const;

export type ColorToken = ${colorKeys.map((k) => `"${k}"`).join(" | ")};

/** Tailwind color map backed by CSS variables so light/dark switch without rebuilding. */
export const tailwindColors: Record<string, string> = {
${colorKeys.map((k) => `  "${kebab(k)}": "rgb(var(--color-${kebab(k)}) / <alpha-value>)",`).join("\n")}
};
`;

const dartColor = (hex) => `Color(0xFF${hex.replace("#", "").toUpperCase()})`;
const dartClass = (mode) => colorKeys.map((k) => `    ${k}: ${dartColor(tokens.mobile[mode][k])},`).join("\n");
const dart = `// ${BANNER}
// ignore_for_file: public_member_api_docs
import 'package:flutter/painting.dart';

class AppColors {
  const AppColors({
${colorKeys.map((k) => `    required this.${k},`).join("\n")}
  });

${colorKeys.map((k) => `  final Color ${k};`).join("\n")}

  static const light = AppColors(
${dartClass("light")}
  );

  static const dark = AppColors(
${dartClass("dark")}
  );
}

/// Brand gradient (logo, hero headers, primary call-to-action backgrounds).
class AppBrand {
  static const Color start = ${dartColor(tokens.mobile.brand.start)};
  static const Color mid = ${dartColor(tokens.mobile.brand.mid)};
  static const Color end = ${dartColor(tokens.mobile.brand.end)};
  /// Text and icons drawn on the brand gradient (same in light and dark mode).
  static const Color on = ${dartColor(tokens.mobile.brand.on)};
}

class AppRadius {
  static const double sm = ${tokens.mobile.radius.sm};
  static const double md = ${tokens.mobile.radius.md};
  static const double lg = ${tokens.mobile.radius.lg};
  static const double pill = ${tokens.mobile.radius.pill};
}

class AppSpacing {
${Object.entries(tokens.spacing).map(([k, v]) => `  static const double s${k} = ${v};`).join("\n")}
}

class AppFontSize {
${Object.entries(tokens.font.size).map(([k, v]) => `  static const double ${k} = ${v};`).join("\n")}
}

class AppMotion {
  static const Duration fast = Duration(milliseconds: ${tokens.motion.fastMs});
  static const Duration base = Duration(milliseconds: ${tokens.motion.baseMs});
}

const String appFontFamily = '${tokens.mobile.font?.family ?? tokens.font.family}';
`;

const outputs = {
  "web/src/styles/tokens.css": css,
  "web/src/styles/tokens.ts": ts,
  "mobile/lib/core/theme/app_tokens.dart": dart,
};

let drift = [];
for (const [rel, content] of Object.entries(outputs)) {
  const path = resolve(root, rel);
  if (check) {
    const current = existsSync(path) ? readFileSync(path, "utf8").replace(/\r\n/g, "\n") : "";
    if (current !== content) drift.push(rel);
  } else {
    mkdirSync(dirname(path), { recursive: true });
    writeFileSync(path, content);
    console.log(`wrote ${rel}`);
  }
}
console.log(report.join("\n"));
if (failures.length) {
  console.error("\nContrast failures:\n" + failures.join("\n"));
  process.exit(1);
}
if (drift.length) {
  console.error(`\nToken outputs drifted from tokens.json: ${drift.join(", ")}. Run the generator.`);
  process.exit(1);
}
console.log(`\nAll ${tokens.contrastPairs.length * Object.keys(palettes).length} contrast pairs pass.`);
