import { defineConfig, devices } from "@playwright/test";

const port = Number(process.env.ASPIRE_MOCK_TEST_PORT || 3100);
const origin = `http://127.0.0.1:${port}`;
const channel = process.env.ASPIRE_TEST_BROWSER;

export default defineConfig({
  testDir: "./tests/e2e",
  fullyParallel: false,
  workers: 1,
  timeout: 90_000,
  expect: { timeout: 15_000 },
  use: {
    baseURL: origin,
    navigationTimeout: 60_000,
    trace: "retain-on-failure",
    ...(channel ? { channel } : {}),
  },
  projects: [
    {
      name: "chromium",
      use: { ...devices["Desktop Chrome"], viewport: { width: 1366, height: 768 } },
    },
  ],
  webServer: {
    command: "npm run dev:mock",
    url: `${origin}/sign-in`,
    reuseExistingServer: false,
    timeout: 120_000,
    env: { PORT: String(port), ASPIRE_TEST_BUILD_DIR: ".next-e2e" },
  },
});
