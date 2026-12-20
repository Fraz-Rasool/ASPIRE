import "server-only";
import { z } from "zod";
import { failure, success } from "@/domain/contracts/auth";
import { getConfig } from "@/lib/config/env";
import { readJson } from "./read-json";

const codes = z.enum([
  "invalid",
  "email_domain",
  "mail_unconfigured",
  "verification_browser",
  "missing",
  "conflict",
  "active_run",
  "retention",
  "credentials",
  "throttled",
  "expired",
  "unauthorized",
  "unavailable",
]);

type RequestOptions = {
  body?: unknown;
  bearer?: string;
  client?: string;
  method?: string;
  accept?: string;
  expectedStatus?: number;
};

export async function fastapiFetch(path: string, options: RequestOptions = {}) {
  const { ASPIRE_API_BASE_URL: base, ASPIRE_BFF_KEY: key } = getConfig();
  if (!base || !key) return null;
  const endpoint = new URL(path.startsWith("/") ? path : `/api/auth/${path}`, base);
  if (endpoint.origin !== new URL(base).origin || !endpoint.pathname.startsWith("/api/"))
    return null;
  const headers = new Headers({
    "X-ASPIRE-BFF-Key": key,
    Accept: options.accept ?? "application/json",
  });
  if (options.body !== undefined) headers.set("Content-Type", "application/json");
  if (options.bearer) headers.set("Authorization", `Bearer ${options.bearer}`);
  if (options.client) headers.set("X-ASPIRE-Client", options.client);
  try {
    return await fetch(endpoint, {
      method: options.method ?? (options.body === undefined ? "GET" : "POST"),
      headers,
      body: options.body === undefined ? undefined : JSON.stringify(options.body),
      cache: "no-store",
      redirect: "error",
      signal: AbortSignal.timeout(12_000),
    });
  } catch {
    return null;
  }
}

export async function fastapiRequest<T>(
  path: string,
  schema: z.ZodType<T>,
  options?: RequestOptions,
) {
  const response = await fastapiFetch(path, options);
  if (!response) return failure("unavailable");
  try {
    const body = await readJson(response, 2_097_152);
    if (!response.ok) {
      const code = codes.safeParse((body as { code?: unknown } | null)?.code);
      const retryAfter = Number(response.headers.get("retry-after"));
      return failure(
        code.success ? code.data : "unavailable",
        retryAfter > 0 ? retryAfter : undefined,
      );
    }
    if (options?.expectedStatus !== undefined && response.status !== options.expectedStatus)
      return failure("unavailable");
    const data = schema.safeParse(body);
    return data.success ? success(data.data) : failure("unavailable");
  } catch {
    return failure("unavailable");
  }
}
