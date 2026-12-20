import "server-only";
import { cookies } from "next/headers";
import { z } from "zod";
import { failure, success } from "@/domain/contracts/auth";
import { fastapiRequest } from "@/infrastructure/api/fastapi-client";
import { getConfig } from "@/lib/config/env";

const empty = z.object({}).strict();
const proof = z.string().regex(/^[A-Za-z0-9_-]{43}$/);
const signupBinding = z.string().regex(/^[a-f0-9]{64}$/);
const registered = z.union([
  empty,
  z.object({ binding: signupBinding, maxAge: z.number().int().positive() }).strict(),
]);
const receipt = z.object({
  user: z.object({
    id: z.string().uuid(),
    email: z.string().email(),
    name: z.string(),
    emailVerified: z.literal(true),
    sessionId: z.string().uuid(),
  }),
  expiresAt: z.number().int().positive(),
});
const exchanged = receipt.extend({ accessToken: z.string().min(32).max(2048) });
const issued = exchanged.extend({
  credential: proof,
  maxAge: z.number().int().positive().max(604800),
});
const confirmed = z.discriminatedUnion("purpose", [
  issued.extend({ purpose: z.literal("email") }),
  z.object({
    purpose: z.literal("recovery"),
    credential: proof,
    maxAge: z.number().int().positive().max(3600),
  }),
]);
const fastCookies = { active: "aspire_fast_session", recovery: "aspire_fast_recovery" } as const;
const signupCookie = "aspire_fast_signup";

async function readSignupBinding() {
  const parsed = signupBinding.safeParse((await cookies()).get(signupCookie)?.value);
  return parsed.success ? parsed.data : undefined;
}

async function setPrivateCookie(name: string, value: string, maxAge: number) {
  (await cookies()).set(name, value, {
    secure: getConfig().secure,
    httpOnly: true,
    sameSite: "lax",
    path: "/",
    maxAge,
  });
}

async function getCookie(purpose: keyof typeof fastCookies) {
  const parsed = proof.safeParse((await cookies()).get(fastCookies[purpose])?.value);
  return parsed.success ? parsed.data : undefined;
}

async function exchange() {
  const credential = await getCookie("active");
  if (!credential) return failure("unauthorized");
  return fastapiRequest("exchange", exchanged, { body: { credential } });
}

export const fastapiAuth = {
  exchange,
  async clear() {
    for (const name of Object.values(fastCookies)) (await cookies()).delete(name);
  },
  async set(purpose: keyof typeof fastCookies, value: { credential: string; maxAge: number }) {
    await setPrivateCookie(fastCookies[purpose], value.credential, value.maxAge);
  },
  async register(body: { email: string; fullName: string; password: string }, client: string) {
    const result = await fastapiRequest("register", registered, {
      body: { ...body, binding: await readSignupBinding() },
      client,
    });
    if (!result.ok) return result;
    if ("binding" in result.data) {
      await setPrivateCookie(signupCookie, result.data.binding, result.data.maxAge);
    }
    return success({});
  },
  login(body: { email: string; password: string }, client: string) {
    return fastapiRequest("login", issued, { body, client });
  },
  async requestLink(path: "resend" | "forgot-password", body: { email: string }, client: string) {
    return fastapiRequest(path, empty, {
      body: path === "resend" ? { ...body, binding: await readSignupBinding() } : body,
      client,
    });
  },
  async confirm(body: { token: string; purpose: "email" | "recovery" }) {
    const result = await fastapiRequest("confirm-link", confirmed, {
      body: body.purpose === "email" ? { ...body, binding: await readSignupBinding() } : body,
    });
    if (result.ok && result.data.purpose === "email") (await cookies()).delete(signupCookie);
    return result;
  },
  async read() {
    const token = await exchange();
    if (!token.ok) return null;
    const { user, expiresAt } = token.data;
    return { user, expiresAt };
  },
  async recoverable() {
    const credential = await getCookie("recovery");
    if (!credential) return false;
    return (
      await fastapiRequest("recovery", z.object({ valid: z.literal(true) }), {
        body: { credential },
      })
    ).ok;
  },
  async reset(password: string) {
    const credential = await getCookie("recovery");
    if (!credential) return Promise.resolve(failure("expired"));
    return fastapiRequest("reset-password", empty, { body: { password, credential } });
  },
  async update(path: "activity" | "profile", body: object) {
    const token = await exchange();
    if (!token.ok) return token;
    return fastapiRequest(path, receipt, { body, bearer: token.data.accessToken });
  },
  async logout() {
    const credential = await getCookie("active");
    if (!credential) return Promise.resolve(success({}));
    return fastapiRequest("logout", empty, { body: { credential } });
  },
};
