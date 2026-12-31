import { defineConfig, devices } from "@playwright/test";

// E2E runs against a live stack (API + web). In CI: start the API with INTEGRATIONS_MODE=sandbox and
// seed data (backend/scripts/seed_dev.py), then `npm run build && npm start`.
export default defineConfig({
  testDir: "./e2e",
  timeout: 120_000,
  // Dev servers and loaded CI machines compile/render slowly; 5s (the default) made assertions flaky.
  expect: { timeout: 15_000 },
  workers: 1,
  use: { baseURL: process.env.E2E_BASE_URL ?? "http://localhost:3000", trace: "retain-on-failure" },
  projects: [
    { name: "desktop", use: { ...devices["Desktop Chrome"] } },
    { name: "mobile", use: { ...devices["Pixel 7"] } },
  ],
});
