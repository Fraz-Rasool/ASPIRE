import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";

async function signInDemo(page: Page) {
  await page.getByRole("button", { name: "Fill demo credentials" }).click();
  await page.getByRole("button", { name: "Sign in", exact: true }).click();
}

test("scenario lifecycle preserves drafts and enforces readiness and ownership", async ({
  page,
  browser,
}, info) => {
  test.setTimeout(300000);
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.goto("/scenarios/new");
  await expect(page).toHaveURL(/\/sign-in\?next=/);
  await signInDemo(page);
  await expect(page.getByRole("heading", { name: "New scenario", exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Save scenario", exact: true }).click();
  await expect(page.getByText("Enter a scenario title.")).toBeVisible();
  const stamp = Date.now();
  const title = "Café expansion pilot";
  const description = "Compare a weekend pop-up with opening a permanent café near the university.";
  await page.getByLabel("Scenario title").fill(title);
  await page.getByLabel("Business scenario description").fill("Small trial");
  await page.getByRole("button", { name: "Save draft" }).click();
  await expect(page).toHaveURL(/\/scenarios\/[a-f0-9-]{36}$/, { timeout: 60_000 });
  await expect(page.getByRole("heading", { name: title })).toBeVisible();
  const firstUrl = page.url();
  // Compile the list route before timing a successful delete and its return navigation.
  await page.request.get("/scenarios");
  await page.getByRole("button", { name: "Run analysis" }).click();
  await expect(page.getByRole("main").getByRole("alert")).toContainText("Save a ready scenario");
  await page.getByRole("link", { name: "Edit", exact: true }).click();
  await expect(page.getByLabel("Business scenario description")).toHaveValue("Small trial");
  await page.getByRole("button", { name: "Save scenario", exact: true }).click();
  await expect(page.getByText("Enter at least 50 characters.")).toBeVisible();
  await page.getByLabel("Business scenario description").fill(description);
  await page.getByRole("button", { name: "Add assumption" }).click();
  await page.getByLabel("assumption 1 type").selectOption("Market");
  await page.getByLabel("assumption 1 value").fill("Demand increases during term.");
  await page.getByRole("button", { name: "Add assumption" }).click();
  await page.getByLabel("assumption 2 value").fill("Remove this example");
  await page.getByRole("button", { name: "Remove assumption 2" }).click();
  await page.getByRole("button", { name: "Add constraint" }).click();
  await page.getByLabel("constraint 1 type").selectOption("Budget");
  await page.getByLabel("constraint 1 value").fill("Maximum PKR 250,000");
  await page.getByRole("button", { name: "Add constraint" }).click();
  await page.getByLabel("constraint 2 value").fill("Remove this example");
  await page.getByRole("button", { name: "Remove constraint 2" }).click();
  await page.getByRole("button", { name: "Add assumption" }).click();
  await page.getByLabel("assumption 2 type").selectOption("market-growth");
  await page.getByLabel("assumption 2 value").fill("-12");
  await page.getByRole("button", { name: "Add constraint" }).click();
  await page.getByLabel("constraint 2 type").selectOption("maximum-risk");
  await page.getByLabel("constraint 2 value").selectOption("Medium");

  const leavePrompt = page.waitForEvent("dialog", { timeout: 10_000 });
  const leave = page.getByRole("link", { name: "Back to scenarios" }).click();
  const prompt = await leavePrompt;
  expect(prompt.message()).toContain("discard unsaved changes");
  await prompt.dismiss();
  await leave;
  await expect(page.getByLabel("Business scenario description")).toHaveValue(description);

  const report = await new AxeBuilder({ page })
    .withTags(["wcag2a", "wcag2aa", "wcag21aa"])
    .analyze();
  expect(report.violations).toEqual([]);
  await page.evaluate(() => window.scrollTo(0, 0));
  await page.screenshot({ path: info.outputPath("scenario-editor-desktop.png"), fullPage: true });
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
  await page.getByRole("button", { name: "Change color theme" }).click();
  await page.getByRole("menuitemradio", { name: "Dark", exact: true }).click();
  await expect(page.locator("html")).toHaveClass(/dark/);
  await page.screenshot({
    path: info.outputPath("scenario-editor-mobile-dark.png"),
    fullPage: true,
  });

  const actionRoute = "**/scenarios/*/edit";
  await page.route(actionRoute, (route) =>
    route.request().method() === "POST" ? route.abort() : route.continue(),
  );
  await page.getByRole("button", { name: "Save scenario", exact: true }).click();
  await expect(page.getByRole("main").getByRole("alert")).toContainText(
    "Your entries are still here",
  );
  await expect(page.getByLabel("Business scenario description")).toHaveValue(description);
  await page.unroute(actionRoute);
  await page.getByRole("button", { name: "Save scenario", exact: true }).click();
  await expect(page).toHaveURL(firstUrl);
  await page.reload();
  await expect(page.getByText("Demand increases during term.", { exact: false })).toBeVisible();
  await expect(page.getByText("Maximum PKR 250,000", { exact: false })).toBeVisible();
  await expect(page.getByText("Market Growth Rate -12%")).toBeVisible();
  await expect(page.getByText("Maximum Acceptable Risk Medium")).toBeVisible();
  await expect(page.getByRole("button", { name: "Run analysis" })).toBeEnabled();
  await page.getByRole("button", { name: "Duplicate" }).click();
  await expect(page.getByRole("heading", { name: title + " (copy)" })).toBeVisible();
  await expect(page.getByText("Market Growth Rate -12%")).toBeVisible();
  await expect(page.getByText("Maximum Acceptable Risk Medium")).toBeVisible();
  await page.getByRole("button", { name: "Delete", exact: true }).click();
  const confirm = page.getByRole("dialog", { name: "Delete " + title + " (copy)" });
  await expect(confirm.getByRole("button", { name: "Cancel" })).toBeFocused();
  await page.keyboard.press("Escape");
  await expect(confirm).not.toBeVisible();
  await expect(page.getByRole("button", { name: "Delete", exact: true })).toBeFocused();
  await page.getByRole("button", { name: "Delete", exact: true }).click();
  await confirm.getByRole("button", { name: "Delete scenario" }).click();
  await expect(page).toHaveURL(/\/scenarios$/, { timeout: 60_000 });
  await page.getByLabel("Search scenario titles").fill(title);
  await page.getByLabel("Status", { exact: true }).selectOption("Draft");
  await expect(page.getByText("No scenarios match your search.")).toBeVisible();
  await page.getByLabel("Status", { exact: true }).selectOption("Saved");
  await expect(page.getByRole("link", { name: title, exact: true })).toBeVisible();
  await expect(page.getByRole("link", { name: title + " (copy)", exact: true })).toHaveCount(0);

  const secondContext = await browser.newContext();
  try {
    const other = await secondContext.newPage();
    await other.goto(new URL("/register", firstUrl).href);
    await other.getByLabel("Full name").fill("Second Tester");
    await other.getByLabel("Email address").fill(`scenarios-${stamp}@example.test`);
    await other.getByLabel("Password", { exact: true }).fill("DemoAccount9");
    await other.getByLabel("Confirm password", { exact: true }).fill("DemoAccount9");
    await other.getByRole("button", { name: "Create account", exact: true }).click();
    await other.getByRole("link", { name: "Open demo email link" }).click();
    await other.getByRole("button", { name: "Verify email", exact: true }).click();
    await expect(other).toHaveURL(/\/dashboard$/);
    await other.goto(new URL("/scenarios", firstUrl).href);
    await expect(other.getByRole("heading", { name: "No scenarios yet" })).toBeVisible();
    for (const path of [firstUrl, firstUrl + "/edit"]) {
      await other.goto(path);
      await expect(other.getByRole("heading", { name: "Page unavailable" })).toBeVisible();
    }
  } finally {
    await secondContext.close();
  }

  await page.getByRole("button", { name: "Sign out" }).click();
  await expect(page).toHaveURL(/\/$/);
  await page.goto(firstUrl);
  await signInDemo(page);
  await expect(page.getByRole("heading", { name: title })).toBeVisible();
  await page.goto("/");
  await page.goto(firstUrl);
  await page.goBack();
  await expect(page.getByRole("link", { name: "Open dashboard" }).first()).toBeVisible();
  await page.goForward();
  await expect(page.getByRole("heading", { name: title })).toBeVisible();
});
