import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";

async function signIn(page: Page) {
  await page.goto("/scenarios/new");
  await page.getByRole("button", { name: "Fill demo credentials" }).click();
  await page.getByRole("button", { name: "Sign in", exact: true }).click();
  await expect(page).toHaveURL(/\/scenarios\/new$/, { timeout: 60_000 });
}

async function saveScenario(page: Page, title: string, withContext = false) {
  await page.goto("/scenarios/new");
  await page.getByLabel("Scenario title").fill(title);
  await page
    .getByLabel("Business scenario description")
    .fill(
      "Compare a limited local pilot with a full launch after measuring conversion and delivery costs.",
    );
  if (withContext) {
    await page.getByRole("button", { name: "Add assumption" }).click();
    await page.getByLabel("assumption 1 type").selectOption("expected-demand");
    await page.getByLabel("assumption 1 value").fill("145");
    await page.getByRole("button", { name: "Add constraint" }).click();
    await page.getByLabel("constraint 1 type").selectOption("maximum-risk");
    await page.getByLabel("constraint 1 value").selectOption("Medium");
  }
  await page.getByRole("button", { name: "Save scenario", exact: true }).click();
  await expect(page).toHaveURL(/\/scenarios\/[a-f0-9-]{36}$/, { timeout: 60_000 });
  return page.url();
}

async function start(page: Page, fixture?: string, button = "Run analysis") {
  if (fixture) {
    await page.getByText("Demo run settings", { exact: true }).click();
    await page.getByLabel("Development fixture").selectOption(fixture);
  }
  await page.getByRole("button", { name: button, exact: true }).click();
  await expect(page).toHaveURL(/\/runs\/[a-f0-9-]{36}\/live$/, { timeout: 60_000 });
  return page.url().replace(/\/live$/, "/results");
}

test("shows the four headline outputs and preserves the original run after edits and reanalysis", async ({
  page,
}, info) => {
  test.setTimeout(270_000);
  await page.emulateMedia({ reducedMotion: "reduce" });
  await signIn(page);
  const scenario = await saveScenario(page, "Campus launch study", true);
  await expect(page.getByText("Expected Customer Demand 145")).toBeVisible();
  await expect(page.getByText("Maximum Acceptable Risk Medium")).toBeVisible();
  await page.request.get("/runs/00000000-0000-4000-8000-000000000099/results");
  const result = await start(page);
  await page.goto(result);
  await expect(page).toHaveURL(result.replace(/\/results$/, "/live"));
  await expect(page).toHaveURL(result, { timeout: 60_000 });
  await expect(page.getByRole("heading", { name: "Results overview" })).toBeVisible();
  await expect(page.getByText("Campus launch study", { exact: true })).toBeVisible();
  for (const [label, value] of [
    ["Final recommendation", "Start with a focused pilot"],
    ["Decision confidence", "78%"],
    ["Market trend", "Growing"],
    ["Overall risk", "Medium"],
  ]) {
    const heading = page.getByRole("heading", { name: label, exact: true });
    const output = heading.locator("..").getByText(value, { exact: true });
    await expect(output).toBeInViewport({ ratio: 1 });
    const box = await output.boundingBox();
    expect(box && box.y + box.height).toBeLessThanOrEqual(768);
  }
  await page.screenshot({ path: info.outputPath("p6-results-desktop-light.png") });
  await expect(page.getByText("140 orders")).toBeVisible();
  await expect(page.getByRole("heading", { name: "Finance Agent" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Market evidence" })).toBeVisible();
  await page.getByText("Read the full recommendation and reasoning").click();
  await expect(page.getByRole("heading", { name: "Scenario", exact: true })).toBeVisible();
  await page.screenshot({
    path: info.outputPath("p6-results-expanded-reasoning.png"),
    fullPage: true,
  });
  const exportReport = page.getByRole("button", { name: "Export Report", exact: true });
  await exportReport.focus();
  await page.keyboard.press("Enter");
  await expect(page.getByRole("dialog", { name: "Export analysis report" })).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(exportReport).toBeFocused();
  await page.getByText("Scenario at the time of analysis", { exact: true }).click();
  await expect(page.getByText("145", { exact: true })).toBeVisible();
  await page.getByRole("link", { name: "Edit scenario for reanalysis" }).click();
  await page.getByLabel("assumption 1 value").fill("214");
  await page.getByRole("button", { name: "Save scenario", exact: true }).click();
  await expect(page).toHaveURL(scenario);
  await page.getByRole("link", { name: "View results" }).first().click();
  await expect(page).toHaveURL(result);
  await page.reload();
  await page.getByText("Scenario at the time of analysis", { exact: true }).click();
  await expect(page.getByText("145", { exact: true })).toBeVisible();
  await expect(page.getByText("214", { exact: true })).toHaveCount(0);
  await page.getByRole("link", { name: "Back to scenario", exact: true }).click();
  const next = await start(page, "result-stable", "Run analysis");
  expect(next).not.toBe(result);
  await expect(page).toHaveURL(next, { timeout: 60_000 });
  const headline = page.getByRole("region", { name: "Decision at a glance" });
  await expect(headline.getByText("Stable", { exact: true })).toBeVisible();
  await page.goto(result);
  await expect(headline.getByText("Growing", { exact: true })).toBeVisible();
  const axe = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21aa"]).analyze();
  expect(axe.violations).toEqual([]);
});

test("shows risk mitigations, unresolved disagreement and limited evidence in both themes", async ({
  page,
}, info) => {
  test.setTimeout(180_000);
  await page.emulateMedia({ reducedMotion: "reduce" });
  await signIn(page);
  const scenario = await saveScenario(page, "Regional demand check");
  const high = await start(page, "result-high-risk");
  await expect(page).toHaveURL(high, { timeout: 60_000 });
  await expect(page.getByText("Uncertain", { exact: true }).first()).toBeVisible();
  await expect(page.getByText("High", { exact: true })).toBeVisible();
  await page.getByText("Financial risk", { exact: true }).click();
  await expect(
    page.getByText("Set a hard spend ceiling before running the pilot.").last(),
  ).toBeVisible();
  await expect(page.getByText("Unresolved disagreements")).toBeVisible();
  await page.getByRole("button", { name: "Change color theme" }).click();
  await page.getByRole("menuitemradio", { name: "Dark", exact: true }).click();
  await page.evaluate(() => window.scrollTo(0, 0));
  await page.screenshot({ path: info.outputPath("p6-high-risk-desktop-dark.png"), fullPage: true });
  for (const [width, height] of [
    [1920, 1080],
    [1440, 900],
    [1366, 768],
    [1024, 768],
    [768, 1024],
    [390, 844],
  ]) {
    await page.setViewportSize({ width, height });
    expect(await page.locator("body").evaluate((body) => body.scrollWidth)).toBeLessThanOrEqual(
      width,
    );
  }
  const axe = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21aa"]).analyze();
  expect(axe.violations).toEqual([]);
  await page.screenshot({ path: info.outputPath("p6-results-mobile-dark.png"), fullPage: true });
  await page.goto(scenario);
  const limited = await start(page, "limited", "Run analysis");
  await expect(page).toHaveURL(limited, { timeout: 60_000 });
  await expect(page.getByText("58%", { exact: true })).toBeVisible();
  await expect(page.getByText("Confidence is capped at 60%", { exact: false })).toBeVisible();
  await page.screenshot({ path: info.outputPath("p6-limited-evidence.png"), fullPage: true });
});

test("recovers a delayed result, hides invalid recommendations and enforces account boundaries", async ({
  page,
  browser,
}, info) => {
  test.setTimeout(230_000);
  await signIn(page);
  const scenario = await saveScenario(page, "Result integrity check");
  const pending = await start(page, "result-delayed");
  await expect(page).toHaveURL(pending, { timeout: 60_000 });
  await expect(
    page.getByText("Its results are still being saved.", { exact: false }),
  ).toBeVisible();
  await expect(async () => {
    const heading = page.getByRole("heading", { name: "Results overview", exact: true });
    if (await heading.isVisible()) return;
    const retry = page.getByRole("button", { name: "Retry result" });
    if (await retry.isEnabled({ timeout: 1500 }).catch(() => false)) {
      await retry.click({ timeout: 1500 }).catch(async (error: unknown) => {
        if (!(await heading.isVisible())) throw error;
      });
    }
    await expect(heading).toBeVisible({
      timeout: 2000,
    });
  }).toPass({ timeout: 25_000 });
  await page.goto(scenario);
  const invalid = await start(page, "result-explanation", "Run analysis");
  await expect(page).toHaveURL(invalid, { timeout: 60_000 });
  await expect(page.getByRole("heading", { name: "Result could not be validated" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Final recommendation" })).toHaveCount(0);
  await page.screenshot({ path: info.outputPath("p6-invalid-result.png") });
  const outsider = await browser.newPage();
  try {
    await outsider.goto(new URL("/register", scenario).href);
    await outsider.getByLabel("Full name").fill("Another Analyst");
    await outsider.getByLabel("Email address").fill(`phase6-${Date.now()}@example.test`);
    await outsider.getByLabel("Password", { exact: true }).fill("DemoAccount8");
    await outsider.getByLabel("Confirm password", { exact: true }).fill("DemoAccount8");
    await outsider.getByRole("button", { name: "Create account", exact: true }).click();
    await outsider.getByRole("link", { name: "Open demo email link" }).click();
    await outsider.getByRole("button", { name: "Verify email", exact: true }).click();
    await expect(outsider).toHaveURL(/\/dashboard$/, { timeout: 60_000 });
    for (const url of [
      pending,
      invalid,
      new URL("/runs/00000000-0000-4000-8000-000000000021/results", scenario).href,
    ]) {
      await outsider.goto(url);
      await expect(outsider.getByRole("heading", { name: "Page unavailable" })).toBeVisible();
    }
  } finally {
    await outsider.close();
  }
  await page.getByRole("button", { name: "Sign out" }).click();
  await expect(page).toHaveURL(/\/$/);
  await page.goto(pending);
  await expect(page).toHaveURL(/\/sign-in\?next=/);
});

test("preserves long stored text on mobile and exposes unavailable results without a fake decision", async ({
  page,
}, info) => {
  test.setTimeout(180_000);
  await signIn(page);
  const scenario = await saveScenario(page, "Length and service availability");
  const long = await start(page, "result-long");
  await expect(page).toHaveURL(long, { timeout: 60_000 });
  await page.setViewportSize({ width: 390, height: 844 });
  const decision = page
    .getByRole("region", { name: "Decision at a glance" })
    .locator(".result-decision-text");
  expect((await decision.innerText()).length).toBeGreaterThan(700);
  expect(await page.locator("body").evaluate((body) => body.scrollWidth)).toBeLessThanOrEqual(390);
  await page.getByText("Read the full recommendation and reasoning").click();
  await expect(
    page.getByText("Run a measured pilot. ".repeat(35).trim(), { exact: true }).last(),
  ).toBeVisible();
  await page.screenshot({ path: info.outputPath("p6-long-text-mobile.png"), fullPage: true });
  await page.goto(scenario);
  const missing = await start(page, "result-missing");
  await expect(page).toHaveURL(missing, { timeout: 60_000 });
  await expect(
    page.getByText("The saved result could not be found", { exact: false }),
  ).toBeVisible();
  await expect(page.getByRole("heading", { name: "Final recommendation" })).toHaveCount(0);
});
