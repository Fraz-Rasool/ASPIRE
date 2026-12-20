import "server-only";
import { createHmac, timingSafeEqual } from "node:crypto";
import { cookies } from "next/headers";
import { IDLE_MS, RECOVERY_MS } from "@/domain/rules/session";
import type { AuthRepository, UserIdentity } from "@/domain/contracts/auth";
import { getConfig } from "@/lib/config/env";
import { fastapiAuth } from "@/infrastructure/repositories/fastapi-auth";
import { mockAuth } from "@/infrastructure/mocks/auth";

const cookieKeys = { active: "aspire_activity", recovery: "aspire_recovery" } as const;
type Purpose = keyof typeof cookieKeys;

export function getAuthRepository() {
  const { mode } = getConfig();
  if (mode === "mock") return mockAuth();
  return null;
}

function signature(payload: string) {
  const secret = getConfig().ASPIRE_SESSION_SECRET;
  if (!secret) throw new Error("Missing session secret.");
  return createHmac("sha256", secret).update(payload).digest("base64url");
}

export async function issueSession(purpose: Purpose, user: UserIdentity) {
  const duration = purpose === "active" ? IDLE_MS : RECOVERY_MS;
  const expiresAt = Date.now() + duration;
  const payload = Buffer.from(
    JSON.stringify([purpose, user.id, user.sessionId, expiresAt]),
  ).toString("base64url");
  (await cookies()).set(cookieKeys[purpose], `${payload}.${signature(payload)}`, {
    httpOnly: true,
    sameSite: "lax",
    secure: getConfig().secure,
    path: "/",
    maxAge: duration / 1000,
  });
  return expiresAt;
}

export async function clearSessions() {
  for (const key of Object.values(cookieKeys)) (await cookies()).delete(key);
}

export async function expiryForUser(purpose: Purpose, user: UserIdentity) {
  const value = (await cookies()).get(cookieKeys[purpose])?.value;
  if (!value) return null;
  const [payload, received, extra] = value.split(".");
  if (!payload || !received || extra !== undefined) return null;
  const expected = Buffer.from(signature(payload));
  const provided = Buffer.from(received);
  if (expected.length !== provided.length || !timingSafeEqual(expected, provided)) return null;
  try {
    const decoded: unknown = JSON.parse(Buffer.from(payload, "base64url").toString());
    if (!Array.isArray(decoded) || decoded.length !== 4) return null;
    const [kind, id, session, expiresAt] = decoded;
    return kind === purpose &&
      id === user.id &&
      session === user.sessionId &&
      typeof expiresAt === "number" &&
      expiresAt > Date.now()
      ? expiresAt
      : null;
  } catch {
    return null;
  }
}

export async function readSession(purpose: Purpose, repository?: AuthRepository | null) {
  if (getConfig().mode === "fastapi") return purpose === "active" ? fastapiAuth.read() : null;
  repository ??= await getAuthRepository();
  if (!repository || !(await cookies()).has(cookieKeys[purpose])) return null;
  const user = await repository.getIdentity();
  if (!user) return null;
  const expiresAt = await expiryForUser(purpose, user);
  return expiresAt ? { user, expiresAt } : null;
}
