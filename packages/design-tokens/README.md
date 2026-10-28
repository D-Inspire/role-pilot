# @rolepilot/design-tokens

`tokens.json` is the single source of truth for colors, radius, spacing, type and motion (PRD §D.3).

```bash
node scripts/build.mjs          # writes web/src/styles/tokens.css, web/src/styles/tokens.ts, mobile/lib/core/theme/app_tokens.dart
node scripts/build.mjs --check  # CI: fails on any WCAG contrast failure in `contrastPairs` or on generated-file drift
```

Change colors only here; never hand-edit the generated files.
