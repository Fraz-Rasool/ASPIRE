import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";

const check = expect.configure({ timeout: 45_000 });
async function register(page: Page, prefix: string) {
  const email = `${prefix}-${Date.now()}@example.test`;
  await page.goto("/register");
  await page.getByLabel("Full name").fill("Sample Analyst");
  await page.getByLabel("Email address").fill(email);
  await page.getByLabel("Password", { exact: true }).fill("DemoAccount8");
  await page.getByLabel("Confirm password", { exact: true }).fill("DemoAccount8");
  await page.getByRole("button", { name: "Create account", exact: true }).click();
  await page.getByRole("link", { name: "Open demo email link" }).click();
  await page.getByRole("button", { name: "Verify email", exact: true }).click();
  await check(page).toHaveURL(/\/dashboard$/);
  return email;
}

test("reopens owner history, downloads the selected PDF and persists settings across sign-in", async ({
  page,
  browser,
}, info) => {
  test.setTimeout(420_000);
  const email = await register(page, "phase8-owner");
  await page.goto("/memory");
  await check(page.getByRole("heading", { name: "No analyses yet" })).toBeVisible();
  await page.goto("/scenarios/new");
  await page.getByLabel("Scenario title").fill("Campus café pilot");
  await page
    .getByLabel("Business scenario description")
    .fill("Compare a campus café launch with a weekend pilot before spending the full budget.");
  await page.getByRole("button", { name: "Add assumption" }).click();
  await page.getByLabel("assumption 1 type").selectOption("expected-demand");
  await page.getByLabel("assumption 1 value").fill("145");
  await page.getByRole("button", { name: "Save scenario", exact: true }).click();
  await check(page).toHaveURL(/\/scenarios\/[a-f0-9-]{36}$/);
  const scenario = page.url();
  const absent = "/runs/00000000-0000-4000-8000-000000000099";
  await page.request.get(absent + "/live");
  await page.request.get(absent + "/results");
  await page.request.get("/api/analyses/00000000-0000-4000-8000-000000000099/report?format=pdf");
  await page.getByText("Demo run settings").click();
  await page.getByLabel("Development fixture").selectOption("limited");
  await page.getByRole("button", { name: "Run analysis", exact: true }).click();
  await check(page).toHaveURL(/\/live$/);
  const live = page.url();
  const result = live.replace(/\/live$/, "/results");
  const endpoint = new URL(live).pathname
    .replace("/runs/", "/api/analyses/")
    .replace(/\/live$/, "/report?format=pdf");
  const active = await page.request.get(endpoint);
  expect(active.status()).toBe(409);
  await page.goto("/memory");
  await check(page.getByRole("link", { name: "Resume analysis" })).toHaveAttribute(
    "href",
    new URL(live).pathname,
  );
  await page.getByRole("link", { name: "Resume analysis" }).click();
  await check(page).toHaveURL(result, { timeout: 65_000 });
  await check(page.getByText("58%", { exact: true })).toBeVisible();
  await page
    .getByRole("navigation", { name: "Sections for this analysis" })
    .getByRole("link", { name: "Memory" })
    .click();
  await check(page).toHaveURL(/\/memory$/);
  await page.getByLabel("Search history").fill("unknown");
  await check(page.getByText("No runs match these filters.")).toBeVisible();
  await page.getByRole("button", { name: "Clear filters" }).click();
  await page.getByRole("combobox", { name: "Status", exact: true }).selectOption("completed");
  await check(page.getByText("58%", { exact: true })).toBeVisible();
  await page.screenshot({ path: info.outputPath("p8-memory-light.png") });

  const trigger = page.getByRole("button", { name: "Export Report", exact: true });
  await trigger.click();
  const dialog = page.getByRole("dialog", { name: "Export analysis report" });
  await check(dialog).toBeVisible();
  await page.screenshot({ path: info.outputPath("p8-export-dialog.png") });
  await page.keyboard.press("Escape");
  await check(trigger).toBeFocused();
  await trigger.click();
  await page.route(`**${endpoint}`, (route) =>
    route.fulfill({ status: 200, contentType: "application/pdf", body: "Invalid document" }),
  );
  await dialog.getByRole("button", { name: "Download PDF" }).click();
  await check(dialog.getByRole("alert")).toContainText("invalid PDF");
  await page.unroute(`**${endpoint}`);
  const downloading = page.waitForEvent("download", { timeout: 60_000 });
  await dialog.getByRole("button", { name: "Download PDF" }).click();
  const download = await downloading;
  expect(download.suggestedFilename()).toMatch(/^aspire-example-.*\.pdf$/);
  await download.saveAs(info.outputPath("p8-example-report.pdf"));
  await check(dialog).not.toBeVisible();

  await page.goto(scenario + "/edit");
  await page.getByLabel("assumption 1 value").fill("716");
  await page.getByRole("button", { name: "Save scenario", exact: true }).click();
  await check(page).toHaveURL(scenario);
  await page.goto(result);
  await page.getByText("Scenario at the time of analysis", { exact: true }).click();
  await check(page.getByText("145", { exact: true })).toBeVisible();
  const other = await browser.newPage();
  try {
    await register(other, "phase8-other");
    await other.goto("/memory");
    await check(other.getByRole("heading", { name: "No analyses yet" })).toBeVisible();
    const denied = await other.request.get(new URL(endpoint, live).href);
    expect(denied.status()).toBe(404);
    expect(denied.headers()["cache-control"]).toContain("no-store");
  } finally {
    await other.close();
  }

  await page.goto("/settings");
  await page.getByLabel("Full name").fill("Updated Analyst");
  await page.getByRole("button", { name: "Save profile" }).click();
  await check(page.getByText("Profile saved.")).toBeVisible();
  await page.getByRole("radio", { name: "Dark" }).check();
  await check(page.locator("html")).toHaveClass(/dark/);
  await page.reload();
  await check(page.getByLabel("Full name")).toHaveValue("Updated Analyst");
  await check(page.getByRole("radio", { name: "Dark" })).toBeChecked();
  await page.setViewportSize({ width: 390, height: 844 });
  expect(await page.locator("body").evaluate((body) => body.scrollWidth)).toBeLessThanOrEqual(390);
  expect(
    (await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21aa"]).analyze())
      .violations,
  ).toEqual([]);
  await page.screenshot({ path: info.outputPath("p8-settings-mobile-dark.png"), fullPage: true });
  await page.getByRole("button", { name: "Sign out" }).click();
  await check(page).toHaveURL(/\/$/);
  await page.goto("/memory");
  await check(page).toHaveURL(/\/sign-in\?next=%2Fmemory/);
  expect((await page.request.get(new URL(endpoint, live).href)).status()).toBe(401);
  await page.getByLabel("Email address").fill(email);
  await page.getByLabel("Password", { exact: true }).fill("DemoAccount8");
  await page.getByRole("button", { name: "Sign in", exact: true }).click();
  await check(page).toHaveURL(/\/memory$/);
  await check(page.getByRole("link", { name: "View results" })).toHaveAttribute(
    "href",
    new URL(result).pathname,
  );
});
