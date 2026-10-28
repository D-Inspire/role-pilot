// GENERATED FROM packages/design-tokens/tokens.json — DO NOT EDIT. Run `npm run tokens` in /web.
export const tokens = {
  "light": {
    "bg": "#F7F8F6",
    "surface": "#FFFFFF",
    "surfaceMuted": "#EEF2F0",
    "border": "#DDE4E1",
    "borderStrong": "#7A9589",
    "text": "#2B3A42",
    "textMuted": "#5B6B73",
    "primary": "#3F7470",
    "primaryHover": "#376662",
    "primarySoft": "#DCEBE8",
    "onPrimary": "#FFFFFF",
    "accent": "#7C8FB5",
    "accentSoft": "#E4E9F3",
    "accentText": "#536994",
    "success": "#5E9B7A",
    "successSoft": "#E1F0E8",
    "successText": "#46735B",
    "warning": "#B98A3E",
    "warningSoft": "#F6EDD9",
    "warningText": "#89662E",
    "danger": "#B5645C",
    "dangerSoft": "#F4E2DF",
    "dangerText": "#9E4F48",
    "info": "#6F86A8",
    "infoSoft": "#E3E9F1",
    "infoText": "#546A8B",
    "focusRing": "#599B95"
  },
  "dark": {
    "bg": "#1C2427",
    "surface": "#243034",
    "surfaceMuted": "#2C3A3F",
    "border": "#3A4A50",
    "borderStrong": "#617B85",
    "text": "#E6ECEA",
    "textMuted": "#A9B8B8",
    "primary": "#7FB5B0",
    "primaryHover": "#92C4BF",
    "primarySoft": "#2D4644",
    "onPrimary": "#16201F",
    "accent": "#9BAAD0",
    "accentSoft": "#37444D",
    "accentText": "#A0AED2",
    "success": "#7DB896",
    "successSoft": "#324644",
    "successText": "#82BB9A",
    "warning": "#D4A95F",
    "warningSoft": "#40433B",
    "warningText": "#D4A95F",
    "danger": "#D58D85",
    "dangerSoft": "#403F41",
    "dangerText": "#DA9B94",
    "info": "#93A8C7",
    "infoSoft": "#36434C",
    "infoText": "#9BAFCB",
    "focusRing": "#92C4BF"
  },
  "radius": {
    "sm": 8,
    "md": 12,
    "lg": 16,
    "pill": 999
  },
  "spacing": {
    "1": 4,
    "2": 8,
    "3": 12,
    "4": 16,
    "5": 24,
    "6": 32,
    "7": 48
  },
  "font": {
    "family": "Inter",
    "size": {
      "xs": 12,
      "sm": 14,
      "md": 16,
      "lg": 18,
      "xl": 22,
      "xxl": 28
    }
  },
  "shadow": {
    "soft": "0 1px 3px rgba(43,58,66,0.08), 0 4px 12px rgba(43,58,66,0.05)"
  },
  "motion": {
    "fastMs": 150,
    "baseMs": 220,
    "easing": "cubic-bezier(0.2, 0, 0, 1)"
  }
} as const;

export type ColorToken = "bg" | "surface" | "surfaceMuted" | "border" | "borderStrong" | "text" | "textMuted" | "primary" | "primaryHover" | "primarySoft" | "onPrimary" | "accent" | "accentSoft" | "accentText" | "success" | "successSoft" | "successText" | "warning" | "warningSoft" | "warningText" | "danger" | "dangerSoft" | "dangerText" | "info" | "infoSoft" | "infoText" | "focusRing";

/** Tailwind color map backed by CSS variables so light/dark switch without rebuilding. */
export const tailwindColors: Record<string, string> = {
  "bg": "rgb(var(--color-bg) / <alpha-value>)",
  "surface": "rgb(var(--color-surface) / <alpha-value>)",
  "surface-muted": "rgb(var(--color-surface-muted) / <alpha-value>)",
  "border": "rgb(var(--color-border) / <alpha-value>)",
  "border-strong": "rgb(var(--color-border-strong) / <alpha-value>)",
  "text": "rgb(var(--color-text) / <alpha-value>)",
  "text-muted": "rgb(var(--color-text-muted) / <alpha-value>)",
  "primary": "rgb(var(--color-primary) / <alpha-value>)",
  "primary-hover": "rgb(var(--color-primary-hover) / <alpha-value>)",
  "primary-soft": "rgb(var(--color-primary-soft) / <alpha-value>)",
  "on-primary": "rgb(var(--color-on-primary) / <alpha-value>)",
  "accent": "rgb(var(--color-accent) / <alpha-value>)",
  "accent-soft": "rgb(var(--color-accent-soft) / <alpha-value>)",
  "accent-text": "rgb(var(--color-accent-text) / <alpha-value>)",
  "success": "rgb(var(--color-success) / <alpha-value>)",
  "success-soft": "rgb(var(--color-success-soft) / <alpha-value>)",
  "success-text": "rgb(var(--color-success-text) / <alpha-value>)",
  "warning": "rgb(var(--color-warning) / <alpha-value>)",
  "warning-soft": "rgb(var(--color-warning-soft) / <alpha-value>)",
  "warning-text": "rgb(var(--color-warning-text) / <alpha-value>)",
  "danger": "rgb(var(--color-danger) / <alpha-value>)",
  "danger-soft": "rgb(var(--color-danger-soft) / <alpha-value>)",
  "danger-text": "rgb(var(--color-danger-text) / <alpha-value>)",
  "info": "rgb(var(--color-info) / <alpha-value>)",
  "info-soft": "rgb(var(--color-info-soft) / <alpha-value>)",
  "info-text": "rgb(var(--color-info-text) / <alpha-value>)",
  "focus-ring": "rgb(var(--color-focus-ring) / <alpha-value>)",
};
