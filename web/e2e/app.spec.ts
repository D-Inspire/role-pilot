import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Browser, type Page } from "@playwright/test";

// Requires a running stack with the sandbox integrations and seeded demo user:
//   backend: INTEGRATIONS_MODE=sandbox alembic upgrade head && python scripts/seed_dev.py && uvicorn app.main:app
//   web:     npm run build && npm start -p 3001
//   nginx:   route /api/v1 to the backend and other requests to the web server on port 3000
//
// Refresh tokens rotate on every use and replaying an old one revokes all sessions (theft detection),
// so the signed-in specs share ONE browser context and run serially instead of re-using stored cookies.

const EMAIL = process.env.E2E_EMAIL ?? "demo@example.com";
const PASSWORD = process.env.E2E_PASSWORD ?? "demo-password-123";

async function expectAccessible(page: Page) {
  const results = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21aa"]).analyze();
  expect(results.violations.map((v) => `${v.id}: ${v.nodes.map((n) => n.html.slice(0, 160)).join(" | ")}`)).toEqual([]);
}

/** Full navigation within the single context: the rotated refresh cookie is always the current one. */
async function open(page: Page, path: string, heading: string) {
  await page.goto(path);
  await expect(page.getByRole("heading", { name: heading, level: 1 })).toBeVisible({ timeout: 45_000 });
  await page.waitForLoadState("networkidle");
}

test.describe("anonymous", () => {
  test("sign-in page is accessible and validates input", async ({ page }) => {
    await page.goto("/login");
    await page.getByRole("button", { name: "Sign in" }).click();
    await expect(page.getByText("Email is required")).toBeVisible();
    await expectAccessible(page);
  });

  test("protected pages redirect to sign-in", async ({ page }) => {
    await page.goto("/jobs");
    await expect(page).toHaveURL(/\/login\?next=%2Fjobs/);
  });
});

test.describe.serial("signed in", () => {
  let page: Page;

  test.beforeAll(async ({ browser }: { browser: Browser }) => {
    page = await (await browser.newContext()).newPage();
    await page.goto("/login");
    await page.getByLabel("Email").fill(EMAIL);
    // exact: the show/hide toggle next to the field is labelled "Show password".
    await page.getByLabel("Password", { exact: true }).fill(PASSWORD);
    await page.getByRole("button", { name: "Sign in" }).click();
    // Password hashing is deliberately slow; on a loaded machine sign-in can take tens of seconds.
    await expect(page.getByRole("heading", { name: "Dashboard" })).toBeVisible({ timeout: 60_000 });
  });

  test("dashboard emergency pause reflects confirmed backend state", async () => {
    await expectAccessible(page);
    const paused = page.getByRole("button", { name: /Automation is paused/ }).first();
    if (await paused.isVisible()) {  // pause state persists server-side across runs — start from "running"
      await paused.click();
      await page.getByRole("dialog").getByRole("button", { name: "Resume", exact: true }).click();
    }
    await page.getByRole("button", { name: "Pause all automation" }).first().click();
    await page.getByRole("button", { name: "Pause everything", exact: true }).click();
    await expect(page.getByRole("button", { name: /Automation is paused/ }).first()).toBeVisible();
    await page.getByRole("button", { name: /Automation is paused/ }).first().click();
    await page.getByRole("dialog").getByRole("button", { name: "Resume", exact: true }).click();
    await expect(page.getByRole("button", { name: "Pause all automation" }).first()).toBeVisible();
  });

  test("keyboard users reach the skip link first", async () => {
    await page.reload();
    await expect(page.getByRole("heading", { name: "Dashboard" })).toBeVisible();
    await page.keyboard.press("Tab");
    await expect(page.getByRole("link", { name: "Skip to content" })).toBeFocused();
  });

  for (const [path, heading] of [["/knowledge", "My Knowledge"], ["/topics", "Discover Topics"], ["/studio", "Content Studio"],
    ["/approvals", "Approval Queue"], ["/calendar", "Content Calendar"], ["/published", "Published Posts"],
    ["/analytics", "Analytics"], ["/jobs", "Remote Jobs"], ["/jobs/sources", "Job sources"], ["/jobs/preferences", "Job preferences"],
    ["/applications", "Applications"], ["/accounts", "Connected Accounts"], ["/services", "API & Services"], ["/settings", "Settings and Privacy"],
    ["/notifications", "Notifications"], ["/onboarding", "Set up RolePilot"]] as const) {
    test(`${heading} passes axe`, async () => {
      await open(page, path, heading);
      await expectAccessible(page);
    });
  }

  test("command box shows the parsed action and never submits", async () => {
    await open(page, "/jobs", "Remote Jobs");
    await page.getByLabel("Tell RolePilot what to do").fill("Confirm and submit job J-101");
    await page.getByRole("button", { name: "Interpret" }).click();
    await expect(page.getByText("confirm submit")).toBeVisible();
    await expect(page.getByText(/Not run: use_bound_confirmation/)).toBeVisible();
    await expect(page.getByRole("button", { name: "Run this action" })).toHaveCount(0);
  });

  test("analyze → approve pillars → draft lands in review", async () => {
    test.setTimeout(300_000);  // real AI analysis and drafting when an AI provider is configured
    await open(page, "/knowledge", "My Knowledge");
    await page.getByRole("button", { name: "Analyze approved data" }).click();
    await expect(page.getByText(/Evidence suggests hands-on work/)).toBeVisible();
    // Approve one pillar at a time and wait for the list to confirm it (networkidle doesn't track SPA fetches).
    const approve = page.getByRole("button", { name: "Approve pillar" });
    for (let left = await approve.count(); left > 0; left--) {
      await approve.first().click();
      await expect(approve).toHaveCount(left - 1, { timeout: 15_000 });
    }
    await open(page, "/topics", "Discover Topics");
    await page.getByRole("button", { name: "Discover topics" }).click();
    await page.getByRole("button", { name: "Draft posts" }).first().click();
    // Drafting runs research checks and photo selection server-side, so allow more than the 5s default.
    await expect(page.getByRole("heading", { name: "Draft", level: 1 })).toBeVisible({ timeout: 120_000 });
    await expect(page.getByText("Needs review").first()).toBeVisible();
    await expectAccessible(page);
  });

  test("layout works at phone width without horizontal scroll", async () => {
    await page.setViewportSize({ width: 360, height: 780 });
    await open(page, "/dashboard", "Dashboard");
    expect(await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth + 1)).toBe(false);
  });
});
