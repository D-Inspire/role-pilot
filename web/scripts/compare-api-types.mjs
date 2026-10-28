// CI drift check: generated TS API types must match the committed ones (PRD §D.1.1).
import { readFileSync, rmSync } from "node:fs";

const norm = (s) => s.replace(/\r\n/g, "\n").trim();
const fresh = norm(readFileSync(".api-check.d.ts", "utf8"));
const committed = norm(readFileSync("src/lib/api/schema.d.ts", "utf8"));
rmSync(".api-check.d.ts");
if (fresh !== committed) {
  console.error("TypeScript API types drifted from packages/openapi/openapi.json — run `npm run api:types`.");
  process.exit(1);
}
console.log("TypeScript API types up to date");
