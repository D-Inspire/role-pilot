# OpenAPI contract

`openapi.json` is exported from the FastAPI app and committed. Both clients are generated from it:

| Client | Command | Output |
|---|---|---|
| Web (TypeScript) | `cd web && npm run api:types` | `web/src/lib/api/schema.d.ts` |
| Mobile (Dart) | `python packages/openapi/generate_dart.py` | `mobile/lib/core/network/api_models.g.dart` |

Re-export after any API change: `python backend/scripts/export_openapi.py`. CI checks all three for drift.
