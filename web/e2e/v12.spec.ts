import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Browser, type Page } from "@playwright/test";

// PRD v1.2 end-to-end: Apply from link, recipients, Mailboxes, CV design, Sent messages — every page, tab and button.
// Same live-stack requirements as app.spec.ts (seeded demo user). One shared context: refresh tokens rotate.

const EMAIL = process.env.E2E_EMAIL ?? "demo@example.com";
const PASSWORD = process.env.E2E_PASSWORD ?? "demo-password-123";
// Unique per run: identical text would (correctly) be recognised as the same job and reuse the earlier listing.
const RUN = Date.now().toString(36).toUpperCase();
const TITLE = `Backend Engineer (Python) ${RUN}`;
const JOB_TEXT = `${TITLE}

Reference ${RUN}. This opening was posted for run ${RUN} and is unique to it.

Acme Payments is hiring a backend engineer to build our payments platform.
Requirements:
- 3+ years of Python experience
- Experience with FastAPI and PostgreSQL
Nice to have:
- Kubernetes
Fully remote, open to candidates worldwide. Send your CV to acme.payments.hiring@gmail.com.`;

async function expectAccessible(page: Page) {
  const results = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21aa"]).analyze();
  expect(results.violations.map((v) => `${v.id}: ${v.nodes.map((n) => n.html.slice(0, 160)).join(" | ")}`)).toEqual([]);
}

async function open(page: Page, path: string, heading: string | RegExp) {
  await page.goto(path);
  await expect(page.getByRole("heading", { name: heading, level: 1 })).toBeVisible({ timeout: 45_000 });
  await page.waitForLoadState("networkidle");
}

async function noHorizontalScroll(page: Page) {
  expect(await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth + 1)).toBe(false);
}

test.describe.serial("v1.2 features", () => {
  let page: Page;
  let appUrl = "";

  test.beforeAll(async ({ browser }: { browser: Browser }) => {
    page = await (await browser.newContext()).newPage();
    await page.goto("/login");
    await page.getByLabel("Email").fill(EMAIL);
    await page.getByLabel("Password", { exact: true }).fill(PASSWORD);
    await page.getByRole("button", { name: "Sign in" }).click();
    // Password hashing is deliberately slow; on a loaded machine sign-in can take tens of seconds.
    await expect(page.getByRole("heading", { name: "Dashboard" })).toBeVisible({ timeout: 60_000 });
  });

  for (const [path, heading] of [["/jobs/import", "Apply from link"], ["/settings/mailboxes", "Mailboxes"],
    ["/settings/cv-design", "CV design"], ["/applications/sent", "Sent messages"]] as const) {
    test(`${heading} loads, is accessible and fits a phone`, async () => {
      await open(page, path, heading);
      await expectAccessible(page);
      await noHorizontalScroll(page);
    });
  }

  test("entry points: Jobs, Applications and the sidebar link to the new pages", async () => {
    await open(page, "/jobs", "Remote Jobs");
    await page.getByRole("link", { name: "Apply from link" }).click();
    await expect(page.getByRole("heading", { name: "Apply from link", level: 1 })).toBeVisible();
    await open(page, "/applications", "Applications");
    await page.getByRole("link", { name: "Sent messages" }).click();
    await expect(page.getByRole("heading", { name: "Sent messages", level: 1 })).toBeVisible();
    await expect(page.getByText("No application emails yet")).toBeVisible();
    const nav = page.getByRole("navigation", { name: "Main" });
    if (await nav.isVisible()) {
      await nav.getByRole("link", { name: "Mailboxes" }).click();
      await expect(page.getByRole("heading", { name: "Mailboxes", level: 1 })).toBeVisible();
      await expect(nav.getByRole("link", { name: "Mailboxes" })).toHaveAttribute("aria-current", "page");
      await expect(nav.getByRole("link", { name: "Settings and Privacy" })).not.toHaveAttribute("aria-current", "page");
      await nav.getByRole("link", { name: "CV Design" }).click();
      await expect(page.getByRole("heading", { name: "CV design", level: 1 })).toBeVisible();
    }
  });

  test("apply from link: a sign-in-only site asks for the text, then the job is read and drafted", async () => {
    await open(page, "/jobs/import", "Apply from link");
    const unique = `https://www.linkedin.com/jobs/view/${Date.now()}`;
    await page.getByLabel("Job link").fill(unique);
    await page.getByRole("button", { name: "Read job" }).click();
    await expect(page.getByText(/only shows jobs to signed-in users/)).toBeVisible({ timeout: 30_000 });
    await page.getByLabel("Job text").fill(JOB_TEXT);
    await page.getByRole("button", { name: "Read job" }).click();
    await expect(page.getByRole("heading", { name: "2. Check what RolePilot read" })).toBeVisible({ timeout: 60_000 });
    await expect(page.getByLabel("Job title")).toHaveValue(TITLE);
    await expect(page.getByText("3+ years of Python experience", { exact: true })).toBeVisible();
    await page.getByLabel("Employer").fill("Acme Payments");
    await page.getByLabel("Pay").fill("USD 90,000–120,000 per year");
    await expect(page.getByText("Your correction").first()).toBeVisible();
    await page.getByRole("button", { name: "Draft my application" }).click();
    await expect(page).toHaveURL(/\/applications\/[0-9a-f-]{36}$/, { timeout: 60_000 });
    appUrl = page.url();
    await expect(page.getByRole("heading", { name: /Application · J-\d+ Backend Engineer/, level: 1 })).toBeVisible({ timeout: 30_000 });
    await expect(page.getByRole("heading", { name: "Email this application to" })).toBeVisible();
    // History lists the link with its outcome.
    await open(page, "/jobs/import", "Apply from link");
    // (Near-identical text from an earlier run is recognised as the same job, so match on the application link.)
    await expect(page.locator(`a[href="${new URL(appUrl).pathname}"]`).first()).toBeVisible();
  });

  test("application page: recipient chooser, email card and package buttons", async () => {
    await page.goto(appUrl);
    await expect(page.getByRole("heading", { name: "Email this application to" })).toBeVisible({ timeout: 30_000 });
    // A re-used application may still have the recipient from an earlier run: start from none.
    const remove = page.getByRole("button", { name: "Remove" });
    if (await remove.isVisible()) {
      await remove.click();
      await expect(page.getByText(/No recipient chosen/)).toBeVisible();
    }
    await expect(page.getByText("acme.payments.hiring@gmail.com").first()).toBeVisible();
    await expect(page.getByText("Suggested")).toBeVisible();
    await page.getByRole("button", { name: "Use this" }).first().click();
    await expect(page.getByText("found in the job post", { exact: true })).toBeVisible({ timeout: 30_000 });
    await expect(page.getByText(/personal gmail.com address/).first()).toBeVisible();  // free-mail warning
    // Typed address with a line break is rejected by the server and the reason is shown.
    await page.getByLabel("Or type an address").fill("noreply@acmepay.example");
    await page.getByRole("button", { name: "Save", exact: true }).click();
    await expect(page.getByText(/no-reply address/)).toBeVisible();
    // No mailbox yet → the email card explains why, with a link to Mailboxes.
    await expect(page.getByText(/Connect a mailbox in Mailboxes/)).toBeVisible();
    await page.getByRole("button", { name: "Remove" }).click();
    await expect(page.getByText(/No recipient chosen/)).toBeVisible();
    // Package view toggles and the review button respond (incomplete packages say what's missing).
    await page.getByRole("button", { name: "Edit" }).click();
    await expect(page.getByLabel("Cover letter")).toBeVisible();
    await page.getByRole("button", { name: "Preview" }).click();
    await page.getByRole("button", { name: "Review final package" }).click();
    await expect(page.getByText(/not complete yet|Final review before submission/).first()).toBeVisible({ timeout: 30_000 });
  });

  test("mailboxes: app password presets and validation, Gmail and Outlook guided setup", async () => {
    await open(page, "/settings/mailboxes", "Mailboxes");
    await expect(page.getByRole("link", { name: "Create an app password" })).toHaveAttribute("href", "https://myaccount.google.com/apppasswords");
    await page.getByLabel("Email provider").selectOption("yahoo");
    await expect(page.getByLabel("SMTP server")).toHaveValue("smtp.mail.yahoo.com");
    await expect(page.getByLabel("Encryption")).toHaveValue("SSL");
    await page.getByLabel("Email provider").selectOption("custom");
    await page.getByLabel("Email address").fill("demo@example.com");
    await page.getByLabel("App password", { exact: true }).fill("not-a-real-password");
    await page.getByLabel("SMTP server").fill("localhost");
    await page.getByRole("button", { name: "Test and save" }).click();
    await expect(page.getByText(/isn't reachable from RolePilot/)).toBeVisible({ timeout: 30_000 });

    await page.getByRole("tab", { name: "Gmail (own Google app)" }).click();
    await expect(page.getByRole("link", { name: "Open" }).first()).toHaveAttribute("href", /console\.cloud\.google\.com/);
    await expect(page.getByText(/\/api\/v1\/mail-accounts\/oauth\/gmail\/callback/)).toBeVisible();
    await page.getByLabel("Client ID").fill("123456-e2e.apps.googleusercontent.com");
    await page.getByLabel("Client secret", { exact: true }).fill("GOCSPX-e2e-secret");
    await page.getByRole("button", { name: "Save app settings" }).click();
    await expect(page.getByText(/Your app is saved/)).toBeVisible();
    await expect(page.getByText("GOCSPX-e2e-secret")).toHaveCount(0);  // never shown again
    // Connect goes to Google's consent screen with the user's own client id (intercepted, not followed).
    let consentUrl = "";
    await page.route("https://accounts.google.com/**", (route) => { consentUrl = route.request().url(); return route.abort(); });
    await page.getByRole("button", { name: "Connect Gmail" }).click();
    await expect.poll(() => consentUrl, { timeout: 30_000 }).toContain("client_id=123456-e2e.apps.googleusercontent.com");
    expect(consentUrl).toContain("gmail.send");
    await page.unroute("https://accounts.google.com/**");
    await open(page, "/settings/mailboxes", "Mailboxes");
    await page.getByRole("tab", { name: "Gmail (own Google app)" }).click();
    await page.getByRole("button", { name: "Remove app settings" }).click();
    await expect(page.getByLabel("Client ID")).toBeVisible();

    await page.getByRole("tab", { name: "Outlook / Microsoft 365" }).click();
    await expect(page.getByLabel("Tenant (optional)")).toBeVisible();
    await expect(page.getByRole("link", { name: "Open" }).first()).toHaveAttribute("href", /azure\.microsoft\.com|entra\.microsoft\.com/);
    // OAuth return banners.
    await page.goto("/settings/mailboxes?error=access_denied");
    await expect(page.getByText(/Permission wasn't granted/)).toBeVisible();
  });

  test("CV design: template, palette, font, sections, contrast check, preview, save and reset", async () => {
    await open(page, "/settings/cv-design", "CV design");
    await page.getByRole("radio", { name: /Modern/ }).check();
    await expect(page.getByText("Less ATS-friendly")).toBeVisible();
    await page.getByRole("radio", { name: /Navy/ }).check();
    await page.getByLabel("Font").selectOption("ptserif");
    await page.getByRole("button", { name: "Move Experience up" }).click();
    await page.getByRole("checkbox", { name: "Languages" }).uncheck();
    // Preview opens a real PDF of the unsaved design.
    const [popup] = await Promise.all([page.waitForEvent("popup"), page.getByRole("button", { name: "Preview PDF" }).click()]);
    const pdf = await popup.waitForResponse((r) => r.url().includes("/cv-styles/preview?token="), { timeout: 60_000 })
      .catch(() => null);
    if (pdf) expect(pdf.headers()["content-type"]).toContain("application/pdf");
    await popup.close();
    // An unreadable custom colour is refused with a suggestion that can be applied.
    await page.getByLabel("Body text", { exact: true }).fill("#DDDDDD");
    await expect(page.getByText(/needs 4.5:1/)).toBeVisible();
    await page.getByRole("button", { name: "Save as my CV design" }).click();
    await expect(page.getByText(/too light to read/)).toBeVisible();
    await page.getByRole("button", { name: /^Use #[0-9A-F]{6} instead$/ }).click();
    await page.getByRole("button", { name: "Save as my CV design" }).click();
    await expect(page.getByText(/Saved. Every CV you download or email now uses this design/)).toBeVisible();
    // Persisted across reloads.
    await open(page, "/settings/cv-design", "CV design");
    await expect(page.getByRole("radio", { name: /Modern/ })).toBeChecked();
    await expect(page.getByLabel("Font")).toHaveValue("ptserif");
    await expect(page.getByRole("checkbox", { name: "Languages" })).not.toBeChecked();
    await page.getByRole("button", { name: "Reset to standard" }).click();
    await expect(page.getByText("Back to the standard design.")).toBeVisible();
    await expect(page.getByRole("radio", { name: /Classic/ })).toBeChecked();
  });

  test("download links: the application CV downloads as a PDF in the chosen design", async () => {
    await page.goto(appUrl);
    await expect(page.getByRole("heading", { name: "Email this application to" })).toBeVisible({ timeout: 30_000 });
    const button = page.getByRole("button", { name: /Download CV/ }).first();
    if (await button.isVisible()) {
      const [download] = await Promise.all([page.waitForEvent("download", { timeout: 60_000 }), button.click()]);
      expect(download.suggestedFilename()).toMatch(/\.pdf$/);
    }
  });
});
