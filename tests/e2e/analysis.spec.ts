import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";

async function prepare(page: Page, title: string) {
  await page.goto("/scenarios/new");
  await page.getByRole("button", { name: "Fill demo credentials" }).click();
  await page.getByRole("button", { name: "Sign in", exact: true }).click();
  await page.getByLabel("Scenario title").fill(title);
  await page
    .getByLabel("Business scenario description")
    .fill(
      "Compare the operating costs and local demand before committing to a second café location.",
    );
  await page.getByRole("button", { name: "Save scenario", exact: true }).click();
  await expect(page).toHaveURL(/\/scenarios\/[a-f0-9-]{36}$/, { timeout: 60_000 });
  // Compile the protected dynamic routes before starting the timed development fixture.
  const missing = "00000000-0000-4000-8000-000000000099";
  await page.request.get(`/runs/${missing}/live`);
  await page.request.get(`/api/analyses/${missing}`);
  await page.request.get(`/api/analyses/${missing}/events`);
  return page.url();
}

async function begin(page: Page, fixture: string, label = "Run analysis") {
  await page.getByText("Demo run settings", { exact: true }).click();
  await page.getByRole("combobox").selectOption(fixture);
  await page.getByRole("button", { name: label, exact: true }).click();
  await expect(page).toHaveURL(/\/runs\/[a-f0-9-]{36}\/live$/, { timeout: 60_000 });
  await expect(page.getByRole("heading", { name: "Live analysis", exact: true })).toBeVisible();
  return page.url();
}

test("restores the run, falls back to polling, reconnects and opens the results handoff", async ({
  page,
}, info) => {
  test.setTimeout(240_000);
  await page.emulateMedia({ reducedMotion: "reduce" });
  const scenario = await prepare(page, "Café expansion review");
  const statusRequests: string[] = [];
  page.on("request", (request) => {
    if (/\/api\/analyses\/[a-f0-9-]{36}$/.test(request.url()) && request.method() === "GET")
      statusRequests.push(request.url());
  });
  const runtimeErrors: string[] = [];
  page.on("pageerror", (error) => runtimeErrors.push(error.message));
  const live = await begin(page, "reconnect");
  await page.screenshot({ path: info.outputPath("live-initial.png") });
  await expect(page.getByRole("heading", { name: "Workflow", exact: true })).toBeVisible();
  await expect(page.getByRole("heading", { name: "CEO Agent", exact: true })).toBeVisible();
  await expect(page.getByText("Checking every 5 seconds", { exact: true })).toBeVisible({
    timeout: 18_000,
  });
  await page.screenshot({ path: info.outputPath("live-reconnecting.png") });
  // The first read reconciles the healthy stream. Polling issues another read
  // even if the browser aborts its response when the stream reconnects.
  await expect.poll(() => statusRequests.length, { timeout: 18_000 }).toBeGreaterThan(1);
  await expect(page.getByText("Demo stream connected", { exact: true })).toBeVisible({
    timeout: 25_000,
  });
  const elapsed = page.getByText(/^\d+:\d{2} elapsed$/);
  const readElapsed = async () => {
    const [minutes, seconds] = (await elapsed.innerText()).split(":");
    return Number(minutes) * 60 + Number.parseInt(seconds, 10);
  };
  const beforeReload = await readElapsed();
  await page.reload();
  await expect(page.getByRole("heading", { name: "Live analysis", exact: true })).toBeVisible();
  await expect.poll(readElapsed).toBeGreaterThanOrEqual(beforeReload);
  await expect(page).toHaveURL(/\/results$/, { timeout: 40_000 });
  await expect(page.getByRole("heading", { name: "Results overview", exact: true })).toBeVisible();
  await page.goto(live);
  await expect(page).toHaveURL(/\/results$/);
  await page.screenshot({ path: info.outputPath("analysis-handoff.png") });
  await page.getByRole("link", { name: "Back to scenario" }).click();
  await expect(page).toHaveURL(scenario);
  await expect(page.getByText(/1 complete/)).toBeVisible();
  expect(runtimeErrors).toEqual([]);
});

test("shows local fixture failure and supports cancellation, retry and protected run routes", async ({
  page,
  request,
  browser,
}, info) => {
  test.setTimeout(240_000);
  await page.emulateMedia({ reducedMotion: "reduce" });
  const scenario = await prepare(page, "Location decision");
  const failed = await begin(page, "failed");
  await expect(page.getByText("Retrying once", { exact: true })).toBeVisible({ timeout: 15_000 });
  await page.screenshot({ path: info.outputPath("live-retrying.png") });
  await expect(page.getByText(/after one retry/).first()).toBeVisible();
  await page.screenshot({ path: info.outputPath("live-failed.png") });
  await expect(page).toHaveURL(scenario, { timeout: 20_000 });
  await page.goto(failed.replace(/\/live$/, "/results"));
  await expect(page.getByRole("heading", { name: "Analysis ended" })).toBeVisible();
  await page.getByRole("link", { name: "Back to scenario", exact: true }).click();
  await expect(page.getByRole("button", { name: "Retry analysis", exact: true })).toBeVisible();
  const live = await begin(page, "three-rounds", "Retry analysis");
  await expect(page.getByText("Development demo", { exact: true })).toBeVisible();
  const label = "Cancel analysis";
  const button = page.getByRole("button", { name: label, exact: true });
  await button.click();
  const dialog = page.getByRole("dialog", { name: "Cancel this analysis?" });
  await expect(dialog.getByRole("button", { name: "Continue analysis" })).toBeFocused();
  await page.keyboard.press("Escape");
  await expect(button).toBeFocused();
  await page.evaluate(() => window.scrollTo(0, 0));
  await page.screenshot({ path: info.outputPath("live-desktop-light.png") });
  await page.setViewportSize({ width: 390, height: 844 });
  expect(await page.locator("body").evaluate((body) => body.scrollWidth)).toBeLessThanOrEqual(390);
  await page.getByRole("button", { name: "Change color theme" }).click();
  await page.getByRole("menuitemradio", { name: "Dark", exact: true }).click();
  const axe = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21aa"]).analyze();
  expect(axe.violations).toEqual([]);
  await page.evaluate(() => window.scrollTo(0, 0));
  await page.screenshot({ path: info.outputPath("live-mobile-dark.png") });
  await button.click();
  await page.screenshot({ path: info.outputPath("live-cancellation.png") });
  const endpoint = new URL(live).pathname.replace("/runs/", "/api/analyses/").replace("/live", "");
  await page.route(`**${endpoint}`, (route) =>
    route.request().method() === "POST"
      ? route.fulfill({ status: 503, body: "Unavailable" })
      : route.continue(),
  );
  await dialog.getByRole("button", { name: "Confirm cancellation" }).click();
  await expect(dialog.getByRole("alert")).toContainText("Cancellation could not be confirmed");
  await page.unroute(`**${endpoint}`);
  await dialog.getByRole("button", { name: "Confirm cancellation" }).click();
  await expect(page.getByText(/Cancellation confirmed/).first()).toBeVisible();
  await page.goto(live.replace(/\/live$/, "/results"));
  await expect(page.getByRole("heading", { name: "Analysis ended" })).toBeVisible();
  await expect(page.getByText(/This analysis was cancelled/)).toBeVisible();
  await page.getByRole("link", { name: "Back to scenario", exact: true }).click();
  await expect(page).toHaveURL(scenario);
  const publicStatus = await request.get(
    new URL(live).pathname.replace("/runs/", "/api/analyses/").replace("/live", ""),
  );
  expect(publicStatus.status()).toBe(401);
  const outsider = await browser.newPage();
  try {
    await outsider.goto(new URL("/register", live).href);
    await outsider.getByLabel("Full name").fill("Second analyst");
    await outsider.getByLabel("Email address").fill(`phase5-${Date.now()}@example.test`);
    await outsider.getByLabel("Password", { exact: true }).fill("DemoAccount8");
    await outsider.getByLabel("Confirm password", { exact: true }).fill("DemoAccount8");
    await outsider.getByRole("button", { name: "Create account", exact: true }).click();
    await outsider.getByRole("link", { name: "Open demo email link" }).click();
    await outsider.getByRole("button", { name: "Verify email", exact: true }).click();
    await expect(outsider).toHaveURL(/\/dashboard$/, { timeout: 60_000 });
    await outsider.goto(live);
    await expect(outsider.getByRole("heading", { name: "Page unavailable" })).toBeVisible();
    const snapshot = await outsider.request.get(new URL(endpoint, live).href);
    const stream = await outsider.request.get(new URL(endpoint + "/events", live).href);
    const mutation = await outsider.request.post(new URL(endpoint, live).href, {
      headers: { Origin: new URL(live).origin },
    });
    expect([snapshot.status(), stream.status(), mutation.status()]).toEqual([404, 404, 404]);
  } finally {
    await outsider.close();
  }
});

test("shows the active team, debate and limited evidence in a responsive workspace", async ({
  page,
}, info) => {
  test.setTimeout(180_000);
  await page.emulateMedia({ reducedMotion: "reduce" });
  await prepare(page, "Market entry comparison");
  await begin(page, "limited");
  const stage = page.locator("#progress-heading");
  await expect(stage).toHaveText("Market research", { timeout: 10_000 });
  await page.screenshot({ path: info.outputPath("live-market-research.png") });
  await expect(stage).toHaveText("Specialist analysis");
  await expect(page.getByText(/Limited evidence. The run can continue/)).toBeVisible();
  await page.screenshot({ path: info.outputPath("live-limited-evidence.png"), fullPage: true });
  for (const [width, height] of [
    [1920, 1080],
    [1440, 900],
    [1366, 768],
    [1024, 768],
    [768, 1024],
    [390, 844],
  ] as const) {
    await page.setViewportSize({ width, height });
    expect(await page.locator("body").evaluate((body) => body.scrollWidth)).toBeLessThanOrEqual(
      width,
    );
  }
  await page.setViewportSize({ width: 1366, height: 768 });
  await expect(stage).toHaveText("Debate and consensus");
  await expect(page.getByText("Round 1 of up to 3.", { exact: true })).toBeVisible();
  await page.screenshot({ path: info.outputPath("live-debate.png"), fullPage: true });
  await expect(stage).toHaveText("Market outlook and risk");
  await page.screenshot({ path: info.outputPath("live-market-outlook.png") });
  await expect(stage).toHaveText("Outcome simulation");
  await page.screenshot({ path: info.outputPath("live-simulation.png") });
  await page.waitForURL(/\/results$/);
  await expect(page.getByText("Confidence is capped at 60%", { exact: false })).toBeVisible();
});
