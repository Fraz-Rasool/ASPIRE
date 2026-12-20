import "server-only";
import { failure, success, type AuthReceipt, type Result } from "@/domain/contracts/auth";
import { safeDestination } from "@/domain/rules/session";
import {
  emailSchema,
  fastapiEmailLinkSchema,
  fastapiRegisterSchema,
  fastapiResetSchema,
  profileSchema,
  signInSchema,
} from "@/domain/schemas/auth";
import { fastapiAuth as auth } from "@/infrastructure/repositories/fastapi-auth";
import { showAuthNotice } from "./auth-notice";

export async function handleFastapiAuth(
  operation: string,
  input: unknown,
  client: string,
): Promise<Result<AuthReceipt>> {
  switch (operation) {
    case "sign-in": {
      const parsed = signInSchema.safeParse(input);
      if (!parsed.success) return failure("invalid");
      const { email, password, next } = parsed.data;
      const result = await auth.login({ email, password }, client);
      if (!result.ok) return result;
      await auth.clear();
      await auth.set("active", result.data);
      return success({ expiresAt: result.data.expiresAt, destination: safeDestination(next) });
    }
    case "register": {
      const parsed = fastapiRegisterSchema.safeParse(input);
      if (!parsed.success) return failure("invalid");
      const { email, fullName, password } = parsed.data;
      return auth.register({ email, fullName, password }, client);
    }
    case "resend":
    case "forgot-password": {
      const parsed = emailSchema.safeParse(input);
      if (!parsed.success) return failure("invalid");
      return auth.requestLink(operation, parsed.data, client);
    }
    case "confirm-link": {
      const parsed = fastapiEmailLinkSchema.safeParse(input);
      if (!parsed.success) return failure("expired");
      const { token, purpose } = parsed.data;
      const result = await auth.confirm({ token, purpose });
      if (!result.ok) return result;
      await auth.clear();
      if (result.data.purpose === "recovery") {
        await auth.set("recovery", result.data);
        return success({ destination: "/reset-password" });
      }
      await auth.set("active", result.data);
      await showAuthNotice("verified");
      return success({ destination: "/dashboard", expiresAt: result.data.expiresAt });
    }
    case "reset-password": {
      const parsed = fastapiResetSchema.safeParse(input);
      if (!parsed.success) return failure("invalid");
      const result = await auth.reset(parsed.data.password);
      if (!result.ok) return result;
      await auth.clear();
      await showAuthNotice("reset");
      return success({ destination: "/sign-in" });
    }
    case "profile": {
      const parsed = profileSchema.safeParse(input);
      if (!parsed.success) return failure("invalid");
      const result = await auth.update("profile", parsed.data);
      return result.ok ? success({ expiresAt: result.data.expiresAt }) : result;
    }
    case "activity": {
      const result = await auth.update("activity", {});
      return result.ok ? success({ expiresAt: result.data.expiresAt }) : result;
    }
    case "sign-out": {
      const result = await auth.logout();
      await auth.clear();
      await showAuthNotice(result.ok ? "signedOut" : "revocationUnconfirmed");
      return success({ destination: "/" });
    }
    default:
      return failure("invalid");
  }
}
