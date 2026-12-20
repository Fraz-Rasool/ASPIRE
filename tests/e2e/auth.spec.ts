import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";

test("uses light by default and keeps the keyboard-selected preference after reload", async ({
  page,
}) => {
  await page.emulateMedia({ colorScheme: "dark" });
  await page.goto("/sign-in");
  await expect(page).toHaveURL(/\/sign-in$/);
  await expect(page.locator("html")).toHaveClass(/light/);
  await page.keyboard.press("Tab");
  await expect(page.getByRole("link", { name: "Skip to main content" })).toBeFocused();
  await page.getByRole("button", { name: "Change color theme" }).focus();
  await page.keyboard.press("Enter");
  await page.getByRole("menuitemradio", { name: "Dark" }).focus();
  await page.keyboard.press("Enter");
  await expect(page.locator("html")).toHaveClass(/dark/);
  await page.reload();
  await expect(page.locator("html")).toHaveClass(/dark/);
  await page.getByRole("button", { name: "Change color theme" }).click();
  await page.getByRole("menuitemradio", { name: "System" }).click();
  await page.emulateMedia({ colorScheme: "light" });
  await expect(page.locator("html")).toHaveClass(/light/);
  await page.reload();
  await expect.poll(() => page.evaluate(() => localStorage.getItem("aspire-theme"))).toBe("system");
});

test("sign-in validates input, shows pending state and returns a generic credential failure", async ({
  page,
}) => {
  await page.goto("/sign-in");
  await page.getByRole("button", { name: "Sign in", exact: true }).click();
  await expect(page.getByText("Enter your email address.")).toBeVisible();
  await expect(page.getByText("Enter your password.")).toBeVisible();
  await page.getByLabel("Email address").fill("invalid-email");
  await page.getByLabel("Password", { exact: true }).fill("wrong-password");
  await page.getByRole("button", { name: "Sign in", exact: true }).click();
  await expect(page.getByText("Enter a valid email address.")).toBeVisible();
  await page.getByLabel("Email address").fill("missing@example.test");
  await page.getByRole("button", { name: "Show password", exact: true }).click();
  await expect(page.locator("input[autocomplete=current-password]")).toHaveAttribute(
    "type",
    "text",
  );
  await page.getByRole("button", { name: "Hide password", exact: true }).click();
  let release!: () => void;
  const pending = new Promise<void>((resolve) => {
    release = resolve;
  });
  await page.route("**/api/auth/sign-in", async (route) => {
    await pending;
    await route.continue();
  });
  await page.getByRole("button", { name: "Sign in", exact: true }).click();
  await expect(page.getByRole("button", { name: "Signing in…" })).toBeDisabled();
  try {
    await expect(page.getByLabel("Email address")).toBeDisabled();
  } finally {
    release();
  }
  await expect(page.getByRole("main").getByRole("alert")).toContainText(
    "The email or password is incorrect.",
  );
});

test("protects the dashboard, restores sessions, validates next and signs out", async ({
  page,
}) => {
  await page.goto("/dashboard");
  await expect(page).toHaveURL(/\/sign-in\?next=/);
  await page.goto("/sign-in?next=https%3A%2F%2Fexternal.test");
  await page.getByRole("button", { name: "Fill demo credentials" }).click();
  await page.getByRole("button", { name: "Sign in", exact: true }).click();
  await expect(page).toHaveURL(/\/dashboard$/);
  await expect(page.getByRole("heading", { name: "Welcome, Demo." })).toBeVisible();
  await page.reload();
  await expect(page.getByText("Signed in as demo@aspire.test.")).toBeVisible();
  await page.goto("/register");
  await expect(page).toHaveURL(/\/dashboard$/);
  await page.getByRole("button", { name: "Sign out" }).click();
  await expect(page.getByText("You’re signed out.")).toBeVisible();
  await page.goto("/dashboard");
  await expect(page).toHaveURL(/\/sign-in\?next=/);
});

test("registration requires verification and reset requires a single-use recovery link", async ({
  page,
}) => {
  const address = `analyst-${Date.now()}@example.test`;
  await page.goto("/register");
  await page.getByLabel("Full name").fill("Case Analyst");
  await page.getByLabel("Email address").fill(address);
  await page.getByLabel("Password", { exact: true }).fill("abc");
  await page.getByLabel("Confirm password", { exact: true }).fill("abc");
  await page.getByRole("button", { name: "Create account", exact: true }).click();
  await expect(
    page.getByText("Use at least eight characters, including a letter and a number."),
  ).toBeVisible();
  await page.getByLabel("Password", { exact: true }).fill("orchard8");
  await page.getByLabel("Confirm password", { exact: true }).fill("different7");
  await page.getByRole("button", { name: "Create account", exact: true }).click();
  await expect(page.getByText("The passwords do not match.")).toBeVisible();
  await page.getByLabel("Confirm password", { exact: true }).fill("orchard8");
  await page.getByRole("button", { name: "Create account", exact: true }).click();
  const verification = await page
    .getByRole("link", { name: "Open demo email link" })
    .getAttribute("href");
  expect(verification).toBeTruthy();
  await page.goto("/sign-in");
  await page.getByLabel("Email address").fill(address);
  await page.getByLabel("Password", { exact: true }).fill("orchard8");
  await page.getByRole("button", { name: "Sign in", exact: true }).click();
  await expect(page.getByRole("main").getByRole("alert")).toContainText(
    "The email or password is incorrect.",
  );
  await page.goto(verification!);
  await page.getByRole("button", { name: "Verify email", exact: true }).click();
  await expect(page).toHaveURL(/\/dashboard$/);
  await expect(page.getByText("Email verified.", { exact: true })).toBeVisible();
  await page.getByRole("link", { name: "View website" }).click();
  await expect(page.getByRole("link", { name: "Open dashboard" }).first()).toBeVisible();
  await expect(page.getByRole("link", { name: "Sign in", exact: true })).toHaveCount(0);
  await page.getByRole("link", { name: "Open dashboard" }).first().click();
  await expect(page.getByRole("heading", { name: "Welcome, Case." })).toBeVisible();
  await page.getByRole("button", { name: "Sign out" }).click();
  await expect(page.getByRole("link", { name: "Sign in", exact: true }).first()).toBeVisible();
  await page.goto("/reset-password");
  await expect(page.getByRole("main").getByRole("alert")).toContainText("Open a valid link");
  await page.goto("/forgot-password");
  await page.getByLabel("Email address").fill(address);
  await page.getByRole("button", { name: "Send reset link" }).click();
  const receipt = page.getByRole("link", { name: "Open demo email link" });
  await expect(receipt).toBeVisible();
  const recoveryPath = await receipt.getAttribute("href");
  await receipt.click();
  await page.getByRole("button", { name: "Continue to reset" }).click();
  await expect(page).toHaveURL(/\/reset-password$/);
  await page.goto("/dashboard");
  await expect(page).toHaveURL(/\/sign-in\?next=/);
  await page.goto("/reset-password");
  await page.getByLabel("New password", { exact: true }).fill("neworchard7");
  await page.getByLabel("Confirm password", { exact: true }).fill("mismatched8");
  await page.getByRole("button", { name: "Update password" }).click();
  await expect(page.getByText("The passwords do not match.")).toBeVisible();
  await page.getByLabel("Confirm password", { exact: true }).fill("neworchard7");
  await page.getByRole("button", { name: "Update password" }).click();
  await expect(page.getByText("Password updated. Sign in with your new password.")).toBeVisible();
  await page.goto(recoveryPath!);
  await page.getByRole("button", { name: "Continue to reset" }).click();
  await expect(page.getByRole("main").getByRole("alert")).toContainText(
    "This link is invalid or has expired.",
  );
  await page.goto("/sign-in");
  await page.getByLabel("Email address").fill(address);
  await page.getByLabel("Password", { exact: true }).fill("neworchard7");
  await page.getByRole("button", { name: "Sign in", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Welcome, Case." })).toBeVisible();
});

test("auth endpoint rate-limits repeated attempts and forbids foreign origins", async ({
  request,
  baseURL,
}) => {
  for (let attempt = 0; attempt < 5; attempt++) {
    const response = await request.post("/api/auth/sign-in", {
      headers: { origin: baseURL! },
      data: { email: "limited@example.test", password: "incorrect" },
    });
    expect(response.status()).toBe(401);
  }
  const limited = await request.post("/api/auth/sign-in", {
    headers: { origin: baseURL! },
    data: { email: "limited@example.test", password: "incorrect" },
  });
  expect(limited.status()).toBe(429);
  const retrySeconds = Number(limited.headers()["retry-after"]);
  expect(retrySeconds).toBeGreaterThan(0);
  expect(retrySeconds).toBeLessThanOrEqual(300);
  const foreign = await request.post("/api/auth/sign-out", {
    headers: { origin: "https://external.test" },
    data: {},
  });
  expect(foreign.status()).toBe(401);
  const oversized = await request.post("/api/auth/register", {
    headers: { origin: baseURL! },
    data: { fullName: "a".repeat(5000) },
  });
  expect(oversized.status()).toBe(400);
});

test("verification resend uses neutral feedback and enforces its cooldown", async ({
  page,
  request,
  baseURL,
}) => {
  await page.goto("/verify-email");
  await page.getByLabel("Email address").fill("no-mailbox@example.test");
  await page.getByRole("button", { name: "Resend verification link" }).click();
  await expect(page.getByText(/If this address can be verified/)).toBeVisible();
  await expect(page.getByRole("button", { name: "Try again shortly" })).toBeDisabled();
  const response = await request.post("/api/auth/resend", {
    headers: { origin: baseURL! },
    data: { email: "no-mailbox@example.test" },
  });
  expect(response.status()).toBe(429);
  await page.goto("/sign-in?verified=1");
  await expect(page.getByText("Email verified.", { exact: true })).toHaveCount(0);
});

test("a missing or altered idle cookie invalidates the workspace session", async ({
  page,
  context,
}) => {
  await page.goto("/sign-in");
  await page.getByRole("button", { name: "Fill demo credentials" }).click();
  await page.getByRole("button", { name: "Sign in", exact: true }).click();
  await expect(page).toHaveURL(/\/dashboard$/);
  const cookie = (await context.cookies()).find((value) => value.name === "aspire_activity");
  expect(cookie?.httpOnly).toBe(true);
  expect(cookie?.expires).toBeGreaterThan(Date.now() / 1000 + 3500);
  expect(cookie?.expires).toBeLessThanOrEqual(Date.now() / 1000 + 3600);
  await context.addCookies([{ ...cookie!, value: `${cookie!.value}tampered` }]);
  await page.reload();
  await expect(page).toHaveURL(/\/sign-in\?next=/);
});

for (const theme of ["light", "dark"] as const) {
  test(`sign-in fits desktop and mobile in ${theme} theme and passes targeted accessibility checks`, async ({
    page,
  }) => {
    await page.goto("/sign-in");
    if (theme === "dark") {
      await page.getByRole("button", { name: "Change color theme" }).click();
      await page.getByRole("menuitemradio", { name: "Dark" }).click();
    }
    await expect(page.locator("html")).toHaveClass(new RegExp(theme));
    await expect(page.getByRole("heading", { name: "Welcome back." })).toBeVisible();
    const desktop = await new AxeBuilder({ page })
      .withTags(["wcag2a", "wcag2aa", "wcag21aa"])
      .analyze();
    expect(desktop.violations).toEqual([]);
    await page.setViewportSize({ width: 390, height: 844 });
    await expect(page.getByRole("button", { name: "Sign in", exact: true })).toBeInViewport();
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(390);
    const mobile = await new AxeBuilder({ page })
      .withTags(["wcag2a", "wcag2aa", "wcag21aa"])
      .analyze();
    expect(mobile.violations).toEqual([]);
  });
}
