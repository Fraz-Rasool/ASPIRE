import { defineConfig, devices } from "@playwright/test";

const origin = new URL(process.env.ASPIRE_BUSINESS_TEST_ORIGIN || "http://127.0.0.1:3000");
if (origin.hostname !== "127.0.0.1" || origin.protocol !== "http:")
  throw new Error("Use an isolated loopback test server.");
export default defineConfig({
  testDir: "./tests/fastapi",
  workers: 1,
  timeout: 180_000,
  expect: { timeout: 90_000 },
  use: {
    ...devices["Desktop Chrome"],
    baseURL: origin.origin,
    channel: process.env.ASPIRE_TEST_BROWSER || "msedge",
    navigationTimeout: 120_000,
  },
});
