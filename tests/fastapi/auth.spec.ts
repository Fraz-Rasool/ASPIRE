import { randomUUID } from "node:crypto";
import { expect, test } from "@playwright/test";

test("registers, restores and recovers a PostgreSQL account through the browser", async ({
  page,
  request,
  browser,
  baseURL,
}) => {
  const address = `phase91a-${randomUUID()}@example.com`;
  const pass = "Browser-rehearsal-91";
  const replacement = "Browser-recovery-29";
  async function mail(purpose: string) {
    let link = "";
    await expect
      .poll(async () => {
        const response = await request.get("http://127.0.0.1:55992/latest", {
          params: { email: address },
        });
        if (!response.ok()) return null;
        const result = (await response.json()) as { link: string };
        link = result.link;
        return new URL(link).searchParams.get("type");
      })
      .toBe(purpose);
    return link;
  }
  async function login(password: string) {
    await page.goto("/sign-in");
    await page.getByLabel("Email address").fill(address);
    await page.getByLabel("Password", { exact: true }).fill(password);
    await page.getByRole("button", { name: "Sign in", exact: true }).click();
    await expect(page).toHaveURL(/\/dashboard$/);
  }

  await page.goto("/settings");
  await expect(page).toHaveURL(/\/sign-in\?next=%2Fsettings/);
  await page.goto("/register");
  await expect(page.getByRole("link", { name: "Open local development inbox" })).toBeVisible();
  const origin = baseURL!;
  const gmailWithoutRelay = await request.post("/api/auth/register", {
    headers: { Origin: origin },
    data: {
      email: `aspire-${randomUUID()}@gmail.com`,
      fullName: "Phase Nine Analyst",
      password: pass,
      confirmPassword: pass,
    },
  });
  expect(gmailWithoutRelay.status()).toBe(503);
  expect(await gmailWithoutRelay.json()).toEqual({ ok: false, code: "mail_unconfigured" });
  const unsupported = await request.post("/api/auth/register", {
    headers: { Origin: origin },
    data: {
      email: "unsupported@outlook.com",
      fullName: "Phase Nine Analyst",
      password: pass,
      confirmPassword: pass,
    },
  });
  expect(unsupported.status()).toBe(400);
  await page.getByLabel("Full name").fill("Phase Nine Analyst");
  await page.getByLabel("Email address").fill(address);
  await page.getByLabel("Password", { exact: true }).fill(pass);
  await page.getByLabel("Confirm password", { exact: true }).fill(pass);
  await page.getByRole("button", { name: "Create account", exact: true }).click();
  await expect(page.getByRole("link", { name: "Resend verification" })).toBeVisible();
  const unverified = await request.post("/api/auth/sign-in", {
    headers: { Origin: origin },
    data: { email: address, password: pass },
  });
  expect(unverified.status()).toBe(401);
  expect(await unverified.json()).toEqual({ ok: false, code: "credentials" });
  await page.getByRole("link", { name: "Open local development inbox" }).click();
  await page.getByLabel("Email address").fill(address);
  await page.getByRole("button", { name: "Find latest message" }).click();
  await page.getByRole("link", { name: "Open latest ASPIRE email link" }).click();
  await page.getByRole("button", { name: "Verify email", exact: true }).click();
  await expect(page).toHaveURL(/\/dashboard$/);
  await page.goto("/settings");
  await page.getByLabel("Full name").fill("Phase Nine Updated");
  await page.getByRole("button", { name: "Save profile" }).click();
  await expect(page.getByText("Profile saved.")).toBeVisible();
  await page.reload();
  await expect(page.getByLabel("Full name")).toHaveValue("Phase Nine Updated");

  const storage = await page.context().storageState();
  const restored = await browser.newContext({
    storageState: storage,
    baseURL,
  });
  try {
    const session = storage.cookies.find(({ name }) => name === "aspire_fast_session");
    expect(session?.httpOnly).toBe(true);
    expect(session?.sameSite).toBe("Lax");
    const reopened = await restored.newPage();
    await reopened.goto("/settings");
    await expect(reopened.getByLabel("Full name")).toHaveValue("Phase Nine Updated");
    await page.getByRole("button", { name: "Sign out" }).click();
    await expect(page).toHaveURL(origin + "/");
    await reopened.goto("/settings");
    await expect(reopened).toHaveURL(/\/sign-in\?next=%2Fsettings/);
  } finally {
    await restored.close();
  }

  await login(pass);
  await page.getByRole("button", { name: "Sign out" }).click();
  await expect(page).toHaveURL(origin + "/");
  await page.goto("/forgot-password");
  await page.getByLabel("Email address").fill(address);
  await page.getByRole("button", { name: "Send reset link", exact: true }).click();
  const recovery = await mail("recovery");
  await page.goto(recovery);
  await page.getByRole("button", { name: "Continue to reset", exact: true }).click();
  await expect(page).toHaveURL(/\/reset-password$/);
  await page.getByLabel("New password", { exact: true }).fill(replacement);
  await page.getByLabel("Confirm password", { exact: true }).fill(replacement);
  await page.getByRole("button", { name: "Update password", exact: true }).click();
  await expect(page).toHaveURL(/\/sign-in$/);
  await login(replacement);
});
