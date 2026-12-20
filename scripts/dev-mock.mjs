import { spawn } from "node:child_process";
import { randomBytes } from "node:crypto";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const port = process.env.PORT || "3100";
if (!/^\d{1,5}$/.test(port) || Number(port) > 65535 || Number(port) < 1) {
  throw new Error("PORT must be an integer between 1 and 65535.");
}
const server = spawn(
  process.execPath,
  [require.resolve("next/dist/bin/next"), "dev", "--hostname", "127.0.0.1", "--port", port],
  {
    stdio: "inherit",
    env: {
      ...process.env,
      ASPIRE_AUTH_MODE: "mock",
      ASPIRE_APP_ORIGIN: `http://127.0.0.1:${port}`,
      ASPIRE_SESSION_SECRET: randomBytes(32).toString("base64url"),
    },
  },
);
server.on("exit", (code) => {
  process.exitCode = code ?? 1;
});
