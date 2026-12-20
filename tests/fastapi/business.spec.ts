import { randomUUID } from "node:crypto";
import { expect, test } from "@playwright/test";

if (process.env.ASPIRE_BUSINESS_TEST_ORIGIN) {
  const origin = new URL(process.env.ASPIRE_BUSINESS_TEST_ORIGIN);
  if (origin.hostname !== "127.0.0.1" || origin.protocol !== "http:") {
    throw new Error("The disposable business browser test requires an HTTP loopback origin.");
  }
  test.use({ baseURL: origin.origin });
}

test("exports an owned run and permanently removes its scenario and history", async ({
  page,
  request,
  browser,
  baseURL,
}, info) => {
  test.setTimeout(420_000);
  const description =
    "A confidential synthetic business scenario. Evaluate a staged campus pilot with limited fixed costs.";
  const title = `Durable campus pilot ${randomUUID().slice(0, 8)}`;
  async function account(tab: typeof page) {
    const email = `workflow-${randomUUID()}@example.com`;
    await tab.goto("/register", { waitUntil: "domcontentloaded" });
    await tab.getByLabel("Full name").fill("Workflow Analyst");
    await tab.getByLabel("Email address").fill(email);
    await tab.getByLabel("Password", { exact: true }).fill("Synthetic-Workflow-82");
    await tab.getByLabel("Confirm password", { exact: true }).fill("Synthetic-Workflow-82");
    await tab.getByRole("button", { name: "Create account", exact: true }).click();
    let link = "";
    await expect
      .poll(async () => {
        const res = await request.get("http://127.0.0.1:55992/latest", { params: { email } });
        if (!res.ok()) return false;
        link = (await res.json()).link;
        return Boolean(link);
      })
      .toBe(true);
    await tab.goto(link, { waitUntil: "domcontentloaded" });
    await tab.getByRole("button", { name: "Verify email", exact: true }).click();
    await expect(tab).toHaveURL(/\/dashboard$/);
  }

  // Compile the live page and ticket route before the short development run starts.
  // The unauthenticated probes must never expose a run or a ticket.
  const probeId = randomUUID();
  await page.goto(`/runs/${probeId}/live`);
  await expect(page).toHaveURL(/\/sign-in\?next=/);
  const denied = await request.post(`/api/analyses/${probeId}/ticket`, {
    headers: { Origin: new URL(baseURL!).origin },
    timeout: 90000,
  });
  expect(denied.status()).toBe(401);
  await account(page);
  await page.goto("/scenarios/new", { waitUntil: "domcontentloaded" });
  await page.getByLabel("Scenario title").fill(title);
  await page.getByLabel("Business scenario description").fill(description);
  await page.getByRole("button", { name: "Add assumption" }).click();
  await page.getByLabel("assumption 1 type").selectOption("expected-demand");
  await page.getByLabel("assumption 1 value").fill("145");
  await page.getByRole("button", { name: "Add constraint" }).click();
  await page.getByLabel("constraint 1 type").selectOption("maximum-loss");
  await page.getByLabel("constraint 1 value").fill("450 PKR");
  await page.getByRole("button", { name: "Save scenario", exact: true }).click();
  await expect(page).toHaveURL(/\/scenarios\/[a-f0-9-]{36}$/);
  const scenario = page.url();
  await expect(page.getByText(description, { exact: true })).toBeVisible();
  await page.goto("/dashboard");
  await expect(page.getByRole("link", { name: title })).toBeVisible();
  await page.goto(scenario);
  const websocket = page.waitForEvent("websocket", {
    predicate: (socket) => socket.url().includes("/ws/runs/"),
    timeout: 60_000,
  });
  await page.getByRole("button", { name: "Run analysis", exact: true }).click();
  await expect(page).toHaveURL(/\/live$/);
  const live = page.url();
  const result = live.replace(/\/live$/, "/results");
  await websocket;
  await expect(page).toHaveURL(result, { timeout: 75_000 });
  await expect(page.getByText(/Synthetic analysis results/)).toBeVisible();
  for (const part of ["agents", "market-intel", "details", "confidence"]) {
    await page.goto(result + "/" + part);
    await expect(page.getByText(/Synthetic analysis results/)).toBeVisible();
  }
  await page.goto(scenario + "/edit");
  await expect(page.getByLabel("constraint 1 value")).toHaveValue("450 PKR");
  await page.getByLabel("assumption 1 value").fill("716");
  await page.getByRole("button", { name: "Save scenario", exact: true }).click();
  await expect(page).toHaveURL(scenario);

  await page.goto("/scenarios");
  const row = page.getByRole("listitem").filter({ has: page.getByRole("link", { name: title }) });
  await row.getByRole("button", { name: "Review deletion", exact: true }).click();
  const listWarning = page.getByRole("dialog", { name: `Delete ${title}` });
  await expect(listWarning.getByText(/Export any PDF reports/)).toBeVisible();
  await listWarning.getByRole("button", { name: "Cancel", exact: true }).click();
  await expect(listWarning).toBeHidden();
  await expect(row.getByRole("link", { name: title })).toBeVisible();

  await page.goto(scenario);
  await page.getByRole("button", { name: "Review deletion", exact: true }).click();
  const confirmation = page.getByRole("dialog", { name: `Delete ${title}` });
  await expect(
    confirmation.getByText(/analysis history and its reports from ASPIRE/),
  ).toBeVisible();
  await expect(confirmation.getByText(/already downloaded to your device/)).toBeVisible();
  await confirmation.getByRole("link", { name: "Open Memory to export reports" }).click();
  await expect(page).toHaveURL(/\/memory$/);
  await page.getByLabel("Search history").fill(title);
  await expect(page.getByRole("link", { name: "View results" })).toHaveAttribute(
    "href",
    new URL(result).pathname,
  );
  await page.getByRole("button", { name: "Export Report", exact: true }).click();
  const pending = page.waitForEvent("download");
  await page.getByRole("button", { name: "Download PDF" }).click();
  const pdf = await pending;
  await pdf.saveAs(info.outputPath("phase-91b-report.pdf"));
  await page.getByRole("link", { name: "View results" }).click();
  await page.getByText("Scenario at the time of analysis", { exact: true }).click();
  await expect(page.getByText("145", { exact: true })).toBeVisible();

  const other = await browser.newPage({ baseURL });
  const endpoint = new URL(live).pathname
    .replace("/runs/", "/api/analyses/")
    .replace(/\/live$/, "");
  try {
    await account(other);
    await other.goto(scenario);
    await expect(other.getByRole("heading", { name: "Page unavailable" })).toBeVisible();
    await other.goto("/memory");
    await expect(other.getByRole("heading", { name: "No analyses yet" })).toBeVisible();
    expect((await other.request.get(endpoint + "/report?format=pdf")).status()).toBe(404);
    expect(
      (
        await other.request.post(endpoint + "/ticket", {
          headers: { Origin: new URL(scenario).origin },
        })
      ).status(),
    ).toBe(404);
  } finally {
    await other.close();
  }

  await page.goto("/scenarios");
  await row.getByRole("button", { name: "Review deletion", exact: true }).click();
  await listWarning.getByRole("button", { name: "Permanently delete scenario" }).click();
  await expect(page).toHaveURL(/\/scenarios$/);
  await expect(
    page.getByRole("status").filter({ hasText: /Scenario permanently deleted/ }),
  ).toBeVisible();
  await expect(page.getByRole("link", { name: title })).toHaveCount(0);
  await page.goto("/memory");
  await expect(page.getByRole("heading", { name: "No analyses yet" })).toBeVisible();
  await page.goto(result);
  await expect(page.getByRole("heading", { name: "Page unavailable" })).toBeVisible();
  expect((await page.request.get(endpoint + "/report?format=pdf")).status()).toBe(404);
});
