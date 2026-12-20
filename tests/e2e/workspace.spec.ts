import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";

test("workspace searches scenarios and opens active and completed runs", async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.goto("/dashboard?view=live-runs&run=lahore-demo-review");
  await expect(page).toHaveURL(/\/sign-in\?next=/);
  await page.getByRole("button", { name: "Fill demo credentials" }).click();
  await page.getByRole("button", { name: "Sign in", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Live Runs" })).toBeVisible();
  await expect(page.locator("#run-summary")).toContainText("Market research is the current stage");

  const navigation = page.getByRole("navigation", { name: "Workspace" });
  await navigation.getByRole("link", { name: "Overview" }).click();
  await expect(navigation.getByRole("link", { name: "Overview" })).toHaveAttribute(
    "aria-current",
    "page",
  );
  await expect(page.getByText("Local demo · Sample data")).toBeVisible();
  const guide = page.getByText("Getting started", { exact: true });
  await guide.click();
  await page.getByRole("button", { name: "Dismiss guide" }).click();
  await page.reload();
  await guide.click();
  await expect(page.getByRole("link", { name: "View an example" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Dismiss guide" })).toHaveCount(0);
  await guide.click();
  expect(
    await page
      .getByRole("heading", { name: "Welcome, Demo." })
      .evaluate((heading) => getComputedStyle(heading).fontFamily),
  ).toContain("Geist Variable");

  const scenarios = page.getByRole("region", { name: "Scenarios", exact: true });
  const search = scenarios.getByRole("textbox", { name: "Search scenarios" });
  await search.fill("pricing analyzed");
  await expect(scenarios.getByRole("heading", { name: "Subscription pricing" })).toBeVisible();
  await expect(scenarios.getByRole("heading", { name: "Retail partnership" })).toHaveCount(0);
  await search.fill("nothing matches this");
  await expect(page.getByRole("status")).toHaveText("No matching scenarios.");
  await page.getByRole("button", { name: "Clear search" }).click();
  await expect(search).toBeFocused();
  await expect(scenarios.getByRole("heading", { name: "Retail partnership" })).toBeVisible();

  await page.getByRole("link", { name: "Open run for Subscription pricing" }).click();
  await expect(page.getByRole("heading", { name: "Results", exact: true })).toBeVisible();
  await expect(page.locator("#run-summary")).toContainText("Test a two-tier offer");
  await page.reload();
  await expect(page.locator("#run-summary")).toBeVisible();
  await navigation.getByRole("link", { name: "Memory" }).click();
  await expect(page.getByRole("heading", { name: "Memory" })).toBeVisible();

  await page.goto("/dashboard?view=results&run=lahore-demo-review");
  await expect(page.getByRole("heading", { name: "Run unavailable" })).toBeVisible();
  await navigation.getByRole("link", { name: "Overview" }).click();
  await expect(page.getByRole("heading", { name: "Welcome, Demo." })).toBeVisible();
  const a11y = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21aa"]).analyze();
  expect(a11y.violations).toEqual([]);

  await page.setViewportSize({ width: 390, height: 844 });
  await page.getByRole("link", { name: "Browse scenarios" }).click();
  await expect(navigation.getByRole("link", { name: "Scenarios" })).toHaveAttribute(
    "aria-current",
    "page",
  );
  await expect(search).toBeVisible();
  expect(await page.locator("body").evaluate((element) => element.scrollWidth)).toBeLessThanOrEqual(
    390,
  );
});
