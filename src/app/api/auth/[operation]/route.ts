import { NextRequest, NextResponse } from "next/server";
import { failure, success, type AuthReceipt, type Result } from "@/domain/contracts/auth";
import {
  emailLinkSchema,
  emailSchema,
  profileSchema,
  registerSchema,
  resetSchema,
  signInSchema,
} from "@/domain/schemas/auth";
import { safeDestination } from "@/domain/rules/session";
import { showAuthNotice } from "@/application/use-cases/auth-notice";
import {
  clearSessions,
  getAuthRepository,
  issueSession,
  readSession,
} from "@/application/use-cases/session";
import { readJson } from "@/infrastructure/api/read-json";
import { handleFastapiAuth } from "@/application/use-cases/fastapi-auth";
import { getConfig } from "@/lib/config/env";

const status = {
  invalid: 400,
  email_domain: 400,
  mail_unconfigured: 503,
  verification_browser: 409,
  missing: 404,
  conflict: 409,
  active_run: 409,
  retention: 409,
  credentials: 401,
  throttled: 429,
  expired: 410,
  unavailable: 503,
  unauthorized: 401,
  offline: 503,
  timeout: 504,
  server: 500,
};

function respond(result: Result<AuthReceipt>) {
  const headers: Record<string, string> = { "Cache-Control": "private, no-store" };
  if (!result.ok && result.retryAfter) headers["Retry-After"] = String(result.retryAfter);
  return NextResponse.json(result, { headers, status: result.ok ? 200 : status[result.code] });
}

export async function POST(
  request: NextRequest,
  { params }: { params: Promise<{ operation: string }> },
) {
  const { operation } = await params;
  try {
    if (
      request.headers.get("origin") !== getConfig().origin ||
      !request.headers.get("content-type")?.startsWith("application/json")
    ) {
      return respond(failure("unauthorized"));
    }
    const input = await readJson(request, 4_096);
    if (input === null) return respond(failure("invalid"));
    if (getConfig().mode === "fastapi") {
      // The local BFF has one source. Only an explicitly trusted, header-replacing
      // ingress may identify remote clients. Never trust arbitrary forwarding chains.
      const client = getConfig().secure
        ? process.env.ASPIRE_TRUSTED_INGRESS === "1"
          ? (request.headers.get("x-aspire-client-ip") ?? "")
          : ""
        : "127.0.0.1";
      return respond(await handleFastapiAuth(operation, input, client));
    }
    const repo = await getAuthRepository();
    if (!repo) return respond(failure("unavailable"));
    switch (operation) {
      case "profile": {
        if (!(await readSession("active", repo))) return respond(failure("unauthorized"));
        const parsed = profileSchema.safeParse(input);
        if (!parsed.success) return respond(failure("invalid"));
        const result = await repo.updateProfile(parsed.data.fullName);
        return respond(result.ok ? success({}) : result);
      }
      case "sign-in": {
        const parsed = signInSchema.safeParse(input);
        if (!parsed.success) return respond(failure("invalid"));
        const result = await repo.signIn(parsed.data);
        if (!result.ok) return respond(result);
        await clearSessions();
        return respond(
          success({
            expiresAt: await issueSession("active", result.data),
            destination: safeDestination(parsed.data.next),
          }),
        );
      }
      case "register": {
        const parsed = registerSchema.safeParse(input);
        if (!parsed.success) return respond(failure("invalid"));
        return respond(await repo.register(parsed.data));
      }
      case "forgot-password":
      case "resend": {
        const parsed = emailSchema.safeParse(input);
        if (!parsed.success) return respond(failure("invalid"));
        return respond(
          await repo.sendLink(parsed.data.email, operation === "resend" ? "email" : "recovery"),
        );
      }
      case "confirm-link": {
        const parsed = emailLinkSchema.safeParse(input);
        if (!parsed.success) return respond(failure("expired"));
        const result = await repo.consumeLink(parsed.data);
        if (!result.ok) return respond(result);
        const { user, purpose } = result.data;
        await clearSessions();
        if (purpose === "email") {
          await issueSession("active", user);
          await showAuthNotice("verified");
          return respond(success({ destination: "/dashboard" }));
        }
        await issueSession("recovery", user);
        return respond(success({ destination: "/reset-password" }));
      }
      case "reset-password": {
        const parsed = resetSchema.safeParse(input);
        if (!parsed.success) return respond(failure("invalid"));
        if (!(await readSession("recovery", repo))) return respond(failure("expired"));
        const result = await repo.updatePassword(parsed.data.password);
        if (!result.ok) return respond(result);
        await clearSessions();
        await repo.signOut().catch(() => undefined);
        await showAuthNotice("reset");
        return respond(success({ destination: "/sign-in" }));
      }
      case "activity": {
        const session = await readSession("active", repo);
        return respond(
          session
            ? success({ expiresAt: await issueSession("active", session.user) })
            : failure("unauthorized"),
        );
      }
      case "sign-out": {
        await clearSessions();
        // Leaving the workspace must still work during an identity-provider outage.
        await repo.signOut().catch(() => undefined);
        await showAuthNotice("signedOut");
        return respond(success({ destination: "/" }));
      }
      default:
        return NextResponse.json(failure("invalid"), {
          status: 404,
          headers: { "Cache-Control": "no-store" },
        });
    }
  } catch {
    return respond(failure("unavailable"));
  }
}
