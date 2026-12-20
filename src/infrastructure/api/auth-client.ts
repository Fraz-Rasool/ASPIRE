import { z } from "zod";
import { failure, type AuthReceipt, type Failure, type Result } from "@/domain/contracts/auth";
import { isWorkspaceDestination } from "@/domain/rules/session";

export type AuthOperation =
  | "profile"
  | "sign-in"
  | "register"
  | "forgot-password"
  | "reset-password"
  | "confirm-link"
  | "resend"
  | "activity"
  | "sign-out";

const responseSchema = z.discriminatedUnion("ok", [
  z.object({
    ok: z.literal(true),
    data: z.object({
      preview: z
        .string()
        .regex(/^\/auth\/callback\?/)
        .optional(),
      retryAfter: z.number().int().positive().optional(),
      destination: z
        .union([
          z.enum(["/", "/reset-password", "/sign-in"]),
          z.string().refine(isWorkspaceDestination),
        ])
        .optional(),
      expiresAt: z.number().optional(),
    }),
  }),
  z.object({
    ok: z.literal(false),
    code: z.enum([
      "invalid",
      "email_domain",
      "mail_unconfigured",
      "verification_browser",
      "credentials",
      "throttled",
      "expired",
      "unavailable",
      "unauthorized",
      "offline",
      "timeout",
      "server",
    ]),
    retryAfter: z.number().int().positive().optional(),
  }),
]);

export async function authRequest(
  operation: AuthOperation,
  input: object = {},
): Promise<Result<AuthReceipt>> {
  try {
    const response = await fetch(`/api/auth/${operation}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(input),
      signal: AbortSignal.timeout(15_000),
      cache: "no-store",
      redirect: "error",
    });
    const parsed = responseSchema.safeParse(await response.json());
    return parsed.success ? parsed.data : failure("server");
  } catch (error) {
    if (error instanceof DOMException && error.name === "TimeoutError") return failure("timeout");
    return failure(navigator.onLine ? "unavailable" : "offline");
  }
}

export function failureMessage(result: Failure) {
  switch (result.code) {
    case "credentials":
      return "The email or password is incorrect. Check your details and try again.";
    case "throttled":
      return "Too many attempts. Wait a little before trying again.";
    case "expired":
      return "This link is invalid or has expired. Request a new email to continue.";
    case "invalid":
      return "We couldn’t accept those details. Check the form and try again.";
    case "email_domain":
      return "Use the email domain listed on the registration page.";
    case "mail_unconfigured":
      return "Gmail signup is unavailable until ASPIRE’s email delivery is configured.";
    case "verification_browser":
      return "Open the email link in the browser where you registered. If you no longer have that browser, register again to request a new link.";
    case "offline":
      return "You appear to be offline. Reconnect, then try again.";
    case "timeout":
      return "The request timed out. Try again in a moment.";
    case "unauthorized":
      return "Your session has ended. Sign in again to continue.";
    case "unavailable":
      return "ASPIRE account services are temporarily unavailable. Try again in a moment.";
    default:
      return "ASPIRE couldn’t complete that request. Try again in a moment.";
  }
}
