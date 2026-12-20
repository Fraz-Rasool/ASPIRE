import "server-only";
import { z } from "zod";

const schema = z.object({
  ASPIRE_AUTH_MODE: z.enum(["disabled", "mock", "fastapi"]).default("disabled"),
  ASPIRE_APP_ORIGIN: z.string().url().default("http://127.0.0.1:3000"),
  ASPIRE_SESSION_SECRET: z.string().min(32).optional(),
  ASPIRE_API_BASE_URL: z.string().url().optional(),
  ASPIRE_WS_ORIGIN: z.string().url().optional(),
  ASPIRE_BFF_KEY: z.string().min(32).optional(),
  ASPIRE_LOCAL_INBOX: z.literal("1").optional(),
});

export function getConfig() {
  const values = Object.fromEntries(
    Object.keys(schema.shape).map((key) => [key, process.env[key] || undefined]),
  );
  const env = schema.parse(values);
  const url = new URL(env.ASPIRE_APP_ORIGIN);
  const loopback = ["localhost", "127.0.0.1", "[::1]"].includes(url.hostname);
  if (
    !["http:", "https:"].includes(url.protocol) ||
    (url.protocol !== "https:" && !loopback) ||
    url.username ||
    url.password ||
    url.pathname !== "/" ||
    url.search ||
    url.hash
  ) {
    throw new Error("ASPIRE_APP_ORIGIN must be an HTTPS origin or an HTTP loopback origin.");
  }
  const mode = env.ASPIRE_AUTH_MODE;
  if (mode === "mock" && (process.env.NODE_ENV !== "development" || !loopback)) {
    throw new Error("Mock authentication requires a local development server.");
  }
  if (mode === "mock" && !env.ASPIRE_SESSION_SECRET) {
    throw new Error("Set ASPIRE_SESSION_SECRET before enabling authentication.");
  }
  if (mode === "fastapi") {
    if (env.ASPIRE_WS_ORIGIN) {
      const ws = new URL(env.ASPIRE_WS_ORIGIN);
      if (
        ws.username ||
        ws.password ||
        ws.pathname !== "/" ||
        ws.search ||
        ws.hash ||
        (ws.protocol !== "wss:" &&
          !(
            ws.protocol === "ws:" &&
            loopback &&
            ["localhost", "127.0.0.1", "[::1]"].includes(ws.hostname)
          ))
      ) {
        throw new Error("Configure a secure WebSocket origin or an isolated loopback origin.");
      }
    }
    const api = env.ASPIRE_API_BASE_URL && new URL(env.ASPIRE_API_BASE_URL);
    if (
      !api ||
      !env.ASPIRE_BFF_KEY ||
      api.username ||
      api.password ||
      api.pathname !== "/" ||
      api.search ||
      api.hash ||
      (api.protocol !== "https:" &&
        !(
          api.protocol === "http:" &&
          ["localhost", "127.0.0.1", "[::1]"].includes(api.hostname) &&
          loopback
        ))
    ) {
      throw new Error(
        "Configure an HTTPS FastAPI origin or a local loopback origin and a server BFF key.",
      );
    }
  }
  const localInbox =
    mode === "fastapi" &&
    process.env.NODE_ENV === "development" &&
    ["http://127.0.0.1:3000", "http://127.0.0.1:3091"].includes(url.origin) &&
    env.ASPIRE_LOCAL_INBOX === "1";
  return { ...env, origin: url.origin, secure: url.protocol === "https:", mode, localInbox };
}
