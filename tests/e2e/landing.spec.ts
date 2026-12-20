import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";

test("the public landing page explains ASPIRE and links to both account routes", async ({
  page,
}) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.goto("/");
  await expect(page.getByRole("heading", { level: 1 })).toHaveAccessibleName(
    "Simulate before you decide.",
  );
  await expect(page.getByRole("heading", { name: "Marketing Agent" })).toBeVisible();
  const stream = page.getByRole("button", { name: "Finance Agent", exact: true });
  await stream.click();
  await expect(stream).toHaveAttribute("aria-pressed", "true");
  await expect(page.locator(".ai-core p")).toHaveText("Financial feasibility");
  await stream.click();
  await expect(stream).toHaveAttribute("aria-pressed", "false");
  await page.getByRole("button", { name: "Market research" }).click();
  await expect(
    page.getByText("Find relevant evidence in the market knowledge base."),
  ).toBeVisible();
  await page.getByRole("link", { name: "Explore Platform" }).click();
  await expect(page).toHaveURL(/#example$/);
  await page.getByRole("button", { name: "Evidence", exact: true }).click();
  await expect(
    page.getByRole("heading", { name: "Current sales support testing demand." }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Confidence", exact: true }).focus();
  await page.keyboard.press("Enter");
  await expect(
    page.getByRole("heading", { name: "Moderate confidence in the pilot." }),
  ).toBeVisible();
  await page.getByText("Who is ASPIRE for?", { exact: true }).click();
  await expect(page.getByText(/students, founders and business teams/)).toBeVisible();
  expect(
    (await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21aa"]).analyze())
      .violations,
  ).toEqual([]);
  await page.setViewportSize({ width: 390, height: 844 });
  await page.getByRole("button", { name: "Navigation menu" }).click();
  await expect(page.getByRole("navigation", { name: "Main navigation" })).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(page.getByRole("navigation", { name: "Main navigation" })).toBeHidden();
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(390);
  await page.getByRole("link", { name: "Create an account", exact: true }).first().click();
  await expect(page).toHaveURL(/\/register$/);
  await page.getByRole("link", { name: "Sign in", exact: true }).click();
  await expect(page).toHaveURL(/\/sign-in$/);
});
