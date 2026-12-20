import { spawn, spawnSync } from "node:child_process";
import { readFileSync } from "node:fs";
import { createServer } from "node:net";
import { resolve } from "node:path";
import { createInterface } from "node:readline";
import { fileURLToPath } from "node:url";
import { setTimeout } from "node:timers/promises";
import { parseEnv } from "node:util";

const root = fileURLToPath(new URL("../", import.meta.url));
const backend = resolve(root, "backend");
const origin = "http://127.0.0.1:3000";
const api = "http://127.0.0.1:8091";
const inbox = "http://127.0.0.1:55992";
const children = [];
let stopping = false;

function stop(code) {
  if (stopping) return;
  stopping = true;
  for (const child of children.reverse()) {
    if (child.pid && child.exitCode === null && child.signalCode === null) {
      spawnSync("taskkill.exe", ["/PID", String(child.pid), "/T", "/F"], { stdio: "ignore" });
    }
  }
  process.exitCode = code;
}

function start(name, program, args, cwd, env) {
  const child = spawn(program, args, {
    cwd,
    env,
    stdio: ["ignore", "pipe", "pipe"],
    windowsHide: true,
  });
  children.push(child);
  for (const stream of [child.stdout, child.stderr]) {
    createInterface({ input: stream }).on("line", (line) => {
      const redacted = line.replace(/\/auth\/callback\?[^\s"'<>]+/g, "/auth/callback?[redacted]");
      console.log(`[${name}] ${redacted}`);
    });
  }
  child.once("error", () => {
    console.error(`Could not start ${name}. Check the local dependencies.`);
    stop(1);
  });
  child.once("exit", (code) => {
    if (stopping) return;
    console.error(`${name} exited unexpectedly (${code ?? "signal"}).`);
    stop(1);
  });
}

function verifyFree(port) {
  return new Promise((done, reject) => {
    const probe = createServer();
    probe.once("error", () =>
      reject(
        new Error(`Port ${port} is occupied. Use the running stack or stop its launcher window.`),
      ),
    );
    probe.listen(port, "127.0.0.1", () => probe.close(done));
  });
}

async function waitFor(url, marker, name) {
  const deadline = Date.now() + 120_000;
  while (!stopping && Date.now() < deadline) {
    try {
      const response = await fetch(url, { signal: AbortSignal.timeout(20_000) });
      if (response.ok && (await response.text()).includes(marker)) return;
    } catch {
      // The process is starting.
    }
    await setTimeout(500);
  }
  if (!stopping) throw new Error(`${name} was unavailable at ${url}.`);
}

async function main() {
  if (process.platform !== "win32")
    throw new Error("Use the Windows workstation development configuration.");
  let config;
  try {
    config = parseEnv(readFileSync(resolve(backend, ".env"), "utf8"));
  } catch {
    throw new Error("Missing or invalid backend/.env. See the setup instructions.");
  }
  const runtimeKeys = [
    "DB_CONNECTION",
    "ASPIRE_DB_ROLE",
    "JWT_SIGNING_KEY",
    "ASPIRE_BFF_KEY",
    "JWT_ISSUER",
    "JWT_AUDIENCE",
    "ASPIRE_PUBLIC_ORIGIN",
    "ASPIRE_ENVIRONMENT",
    "ASPIRE_DATA_KEY",
    "ASPIRE_DEV_RUNNER",
    "ASPIRE_ORCHESTRATOR_URL",
    "ASPIRE_ORCHESTRATOR_KEY",
    "SESSION_HOURS",
    "VERIFICATION_MINUTES",
    "RECOVERY_MINUTES",
    "RESET_MINUTES",
    "SMTP_HOST",
    "SMTP_PORT",
    "SMTP_SENDER",
    "SMTP_SECURITY",
    "SMTP_USERNAME",
    "SMTP_PASSWORD",
  ];
  const inherited = Object.fromEntries(
    Object.entries(process.env).filter(
      ([name]) =>
        !/^(?:ASPIRE_|DB_CONNECTION$|DATABASE_URL$|MIGRATION_DATABASE_URL$|RESTORE_|SMTP_|JWT_)/i.test(
          name,
        ) && !runtimeKeys.includes(name.toUpperCase()),
    ),
  );
  const runtime = { ...inherited };
  for (const name of runtimeKeys) {
    if (config[name] !== undefined) runtime[name] = String(config[name]);
  }
  const python = resolve(backend, ".venv", "Scripts", "python.exe");
  const mailMode = runtime.SMTP_SECURITY || "local";
  const localInbox =
    mailMode === "local" && runtime.SMTP_HOST === "127.0.0.1" && runtime.SMTP_PORT === "55991";
  await Promise.all([3000, 8091, ...(localInbox ? [55991, 55992] : [])].map(verifyFree));
  const checked = spawnSync(python, ["-m", "app.check_development"], {
    cwd: backend,
    env: runtime,
    stdio: "inherit",
  });
  if (checked.status !== 0) throw new Error("Database preflight failed. See backend/README.md.");
  if (localInbox) {
    start("mail", python, ["-m", "app.dev_inbox"], backend, {
      ...inherited,
      ASPIRE_PUBLIC_ORIGIN: origin,
    });
    await waitFor(inbox, "ASPIRE local inbox", "Local inbox");
  }
  if (stopping) return;
  start(
    "api",
    python,
    [
      "-m",
      "uvicorn",
      "app.main:app",
      "--host",
      "127.0.0.1",
      "--port",
      "8091",
      "--loop",
      "app.db.session:selector_loop",
      "--no-access-log",
    ],
    backend,
    runtime,
  );
  await waitFor(`${api}/health/ready`, '"ready"', "FastAPI");
  if (stopping) return;
  start("worker", python, ["-m", "app.worker"], backend, runtime);
  start(
    "web",
    process.execPath,
    [
      resolve(root, "node_modules/next/dist/bin/next"),
      "dev",
      "--hostname",
      "127.0.0.1",
      "--port",
      "3000",
    ],
    root,
    {
      ...inherited,
      NODE_ENV: "development",
      ASPIRE_AUTH_MODE: "fastapi",
      ASPIRE_APP_ORIGIN: origin,
      ASPIRE_API_BASE_URL: api,
      ASPIRE_WS_ORIGIN: "ws://127.0.0.1:8091",
      ASPIRE_BFF_KEY: runtime.ASPIRE_BFF_KEY,
      ASPIRE_LOCAL_INBOX: localInbox ? "1" : "",
      ASPIRE_TEST_BUILD_DIR: ".next-postgres",
    },
  );
  await waitFor(
    `${origin}/register`,
    localInbox ? "Open local development inbox" : "Create your account",
    "FastAPI-mode frontend",
  );
  if (!stopping)
    console.log(
      `ASPIRE PostgreSQL development is ready. Register at ${origin}/register.${localInbox ? ` Inbox: ${inbox}/` : ""}`,
    );
}

process.on("SIGINT", () => stop(0));
process.on("SIGTERM", () => stop(0));
main().catch((error) => {
  console.error(error.message);
  stop(1);
});
