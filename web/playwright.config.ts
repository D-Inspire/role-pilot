import { defineConfig, devices } from "@playwright/test";

// E2E runs against a live stack (API + web). In CI: start the API with INTEGRATIONS_MODE=sandbox and
// seed data (backend/scripts/seed_dev.py), then `npm run build && npm start`.
export default defineConfig({
  testDir: "./e2e",
  timeout: 60_000,
  workers: 1,
  use: { baseURL: process.env.E2E_BASE_URL ?? "http://localhost:3000", trace: "retain-on-failure" },
  projects: [
    { name: "desktop", use: { ...devices["Desktop Chrome"] } },
    { name: "mobile", use: { ...devices["Pixel 7"] } },
  ],
});
