import AxeBuilder from "@axe-core/playwright";
import { expect as playwrightExpect, test, type Page } from "@playwright/test";

const expect = playwrightExpect.configure({ timeout: 55_000 });

async function begin(page: Page, fixture: string, title: string) {
  await page.goto("/scenarios/new");
  await page.getByRole("button", { name: "Fill demo credentials" }).click();
  await page.getByRole("button", { name: "Sign in", exact: true }).click();
  await page.getByLabel("Scenario title").fill(title);
  await page
    .getByLabel("Business scenario description")
    .fill(
      "Evaluate whether a small, reversible pilot can confirm demand before a larger commitment.",
    );
  await page.getByRole("button", { name: "Add assumption" }).click();
  await page.getByLabel("assumption 1 type").selectOption("expected-demand");
  await page.getByLabel("assumption 1 value").fill("145");
  await page.getByRole("button", { name: "Add constraint" }).click();
  await page.getByLabel("constraint 1 type").selectOption("maximum-risk");
  await page.getByLabel("constraint 1 value").selectOption("Low");
  await page.getByRole("button", { name: "Save scenario", exact: true }).click();
  await expect(page).toHaveURL(/\/scenarios\/[a-f0-9-]{36}$/, { timeout: 60000 });
  await page.getByText("Demo run settings").click();
  await page.getByLabel("Development fixture").selectOption(fixture);
  const missing = "00000000-0000-4000-8000-000000000099";
  await page.request.get(`/runs/${missing}/live`);
  await page.request.get(`/runs/${missing}/results`);
  for (const section of ["agents", "market-intel", "details", "confidence"])
    await page.request.get(`/runs/${missing}/results/${section}`);
  await page.request.get(`/api/analyses/${missing}/events`);
  await page.getByRole("button", { name: "Run analysis", exact: true }).click();
  await expect(page).toHaveURL(/\/runs\/[a-f0-9-]{36}\/live$/, { timeout: 60000 });
  const result = page.url().replace(/\/live$/, "/results");
  await expect(page).toHaveURL(result, { timeout: 65000 });
  await expect(page.getByRole("heading", { name: "Results overview" })).toBeVisible();
  return result;
}

test("opens all four analytics screens, follows a citation and plots supplied observations and bins", async ({
  page,
}, info) => {
  test.setTimeout(360_000);
  await page.emulateMedia({ reducedMotion: "reduce" });
  const url = await begin(page, "result-high-risk", "Campus pilot analysis");
  const nav = page.getByRole("navigation", { name: "Sections for this analysis" });
  const action = (label: string) => nav.getByRole("link", { name: label, exact: true }).click();
  const capture = (name: string, fullPage = false) =>
    page.screenshot({ path: info.outputPath(`p7-${name}.png`), fullPage });
  await action("Agents");
  await expect(page).toHaveURL(url + "/agents");
  for (const name of ["CEO Agent", "Finance Agent", "Marketing Agent", "Product Agent"])
    await expect(page.getByRole("heading", { name, exact: true })).toBeVisible();
  await expect(page.getByText("Round 3 of up to 3")).toBeVisible();
  await expect(page.getByText("62% agent agreement")).toBeVisible();
  await expect(page.getByText("35%", { exact: true })).toBeVisible();
  await page.getByText("Pilot spending ceiling · Unresolved").click();
  await capture("agents-light", true);
  await page.getByRole("button", { name: "Change color theme" }).click();
  await page.getByRole("menuitemradio", { name: "Dark", exact: true }).click();
  await capture("agents-dark", true);
  await page.getByRole("link", { name: "Sample operating-cost worksheet" }).first().click();
  await expect(page).toHaveURL(url + "/market-intel#evidence-sample-costs");
  await expect(page.locator("#evidence-sample-costs")).toBeFocused();
  await expect(page.getByText("Published date unavailable", { exact: false })).toBeVisible();
  await capture("source-detail");
  await page.getByLabel("Search evidence").fill("second cluster");
  await expect(page.getByText("1 of 3 sources shown", { exact: false })).toBeVisible();
  await page.getByLabel("Associated agent").selectOption("finance");
  await expect(page.getByText("No evidence matches these filters.")).toBeVisible();
  await page.getByRole("button", { name: "Clear filters" }).click();
  await expect(page.getByText("3 of 3 sources shown", { exact: false })).toBeVisible();
  await page.getByText("Compare source relevance").click();
  await capture("evidence-explorer", true);
  await action("Results");
  await expect(page).toHaveURL(url + "/details");
  await expect(page.getByText("Sample demand index · index points")).toBeVisible();
  await expect(page.getByText("Risk scores by category")).toBeVisible();
  await page.getByText(/Financial risk · High/).click();
  await expect(
    page.getByText("Set a hard spend ceiling before running the pilot.").last(),
  ).toBeVisible();
  await capture("analytics-and-risk", true);
  await page.getByText("Open interactive distribution").click();
  await expect(page.locator(".analytic-plot .main-svg").first()).toBeVisible({ timeout: 45000 });
  await expect(page.getByText("322 samples", { exact: false })).toBeVisible();
  await capture("distribution", true);
  await action("Confidence and Explanation");
  await expect(page).toHaveURL(url + "/confidence");
  await expect(page.getByText("64%", { exact: true })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Structured reasoning trace" })).toBeVisible();
  await expect(page.getByRole("columnheader", { name: "Applied weight" })).toBeVisible();
  await capture("reasoning", true);
  for (const viewport of [
    { width: 1366, height: 768 },
    { width: 1024, height: 768 },
    { width: 390, height: 844 },
  ]) {
    await page.setViewportSize(viewport);
    expect(await page.locator("body").evaluate((body) => body.scrollWidth)).toBeLessThanOrEqual(
      viewport.width,
    );
  }
  const axe = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21aa"]).analyze();
  expect(axe.violations).toEqual([]);
  await capture("mobile-confidence", true);
  await page.reload();
  await expect(page.getByText("Campus pilot analysis", { exact: true })).toBeVisible();
  await action("Overview");
  await expect(page).toHaveURL(url);
  await page.goBack();
  await expect(page).toHaveURL(url + "/confidence");
  await page.goForward();
  await expect(page).toHaveURL(url);
});

test("handles absent analytical data and protects every direct detail route", async ({
  page,
  browser,
}, info) => {
  test.setTimeout(300_000);
  const url = await begin(page, "limited", "Limited evidence study");
  await page.goto(url + "/details");
  await expect(
    page.getByText("Dated observations were not supplied.", { exact: false }),
  ).toBeVisible();
  await expect(
    page.getByText("Distribution samples or frequency bins were not supplied.", { exact: false }),
  ).toBeVisible();
  await expect(page.locator(".analytic-plot")).toHaveCount(0);
  await page.screenshot({
    path: info.outputPath("p7-limited-and-missing-data.png"),
    fullPage: true,
  });
  const other = await browser.newPage();
  try {
    await other.goto(new URL("/register", url).href);
    await other.getByLabel("Full name").fill("Analytics guest account");
    await other.getByLabel("Email address").fill(`analytics-${Date.now()}@example.test`);
    await other.getByLabel("Password", { exact: true }).fill("DemoAccount8");
    await other.getByLabel("Confirm password", { exact: true }).fill("DemoAccount8");
    await other.getByRole("button", { name: "Create account", exact: true }).click();
    await other.getByRole("link", { name: "Open demo email link" }).click();
    await other.getByRole("button", { name: "Verify email", exact: true }).click();
    await expect(other).toHaveURL(/\/dashboard$/, { timeout: 60000 });
    for (const section of [
      "agents",
      "market-intel#evidence-sample-demand",
      "details",
      "confidence",
    ]) {
      await other.goto(`${url}/${section}`);
      await expect(other.getByRole("heading", { name: "Page unavailable" })).toBeVisible();
    }
  } finally {
    await other.close();
  }
  await page.getByRole("button", { name: "Sign out" }).click();
  await expect(page).toHaveURL(/\/$/);
  await page.goto(url + "/confidence");
  await expect(page).toHaveURL(/\/sign-in\?next=.*%2Fresults%2Fconfidence/);
});
