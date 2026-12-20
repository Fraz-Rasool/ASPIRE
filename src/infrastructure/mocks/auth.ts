import "server-only";
import { randomBytes, randomUUID, scryptSync, timingSafeEqual } from "node:crypto";
import { cookies } from "next/headers";
import {
  failure,
  success,
  type AuthRepository,
  type LinkPurpose,
  type UserIdentity,
} from "@/domain/contracts/auth";
import { ATTEMPT_WINDOW_MS, LOCKOUT_MS, MAX_ATTEMPTS, RESEND_MS } from "@/domain/rules/session";

type Account = Omit<UserIdentity, "sessionId"> & { password: string; verified: boolean };
type Link = { email: string; purpose: LinkPurpose; expiresAt: number };
const MOCK_SESSION = "aspire_demo_session";
const TOKEN_MS = 30 * 60_000;
const STORE_LIMIT = 500;
const DEMO_EMAIL = "demo@aspire.test";

function hash(password: string, salt = randomBytes(16).toString("hex")) {
  return `${salt}:${scryptSync(password, salt, 32).toString("hex")}`;
}

function matches(password: string, stored: string) {
  const [salt] = stored.split(":");
  return timingSafeEqual(Buffer.from(hash(password, salt)), Buffer.from(stored));
}

function createStore() {
  const sample: Account = {
    id: randomUUID(),
    email: DEMO_EMAIL,
    name: "Demo analyst",
    password: hash("AspireDemo24"),
    verified: true,
  };
  return {
    accounts: new Map([[sample.email, sample]]),
    sessions: new Map<string, { email: string; expiresAt: number }>(),
    links: new Map<string, Link>(),
    attempts: new Map<string, { times: number[]; lockedUntil: number }>(),
    sent: new Map<string, number>(),
    dummy: hash(randomUUID()),
  };
}

const host = globalThis as typeof globalThis & { aspireMockAuth?: ReturnType<typeof createStore> };

export async function mockAuth(): Promise<AuthRepository> {
  const store = (host.aspireMockAuth ??= createStore());
  const cookie = await cookies();

  function open(account: Account) {
    const sessionId = randomUUID();
    if (store.sessions.size >= STORE_LIMIT) {
      const oldest = store.sessions.keys().next().value;
      if (oldest) store.sessions.delete(oldest);
    }
    store.sessions.set(sessionId, { email: account.email, expiresAt: Date.now() + 7 * 86400_000 });
    cookie.set(MOCK_SESSION, sessionId, {
      httpOnly: true,
      sameSite: "lax",
      path: "/",
      maxAge: 7 * 86400,
    });
    return { id: account.id, email: account.email, name: account.name, sessionId };
  }

  function close() {
    const sessionId = cookie.get(MOCK_SESSION)?.value;
    if (sessionId) store.sessions.delete(sessionId);
    cookie.delete(MOCK_SESSION);
  }

  function accountForSession() {
    const sessionId = cookie.get(MOCK_SESSION)?.value ?? "";
    const session = store.sessions.get(sessionId);
    const account =
      session && session.expiresAt > Date.now() ? store.accounts.get(session.email) : undefined;
    return account ? { account, sessionId } : null;
  }

  function mail(email: string, purpose: LinkPurpose) {
    const now = Date.now();
    const key = `${purpose}:${email}`;
    for (const [item, sentAt] of store.sent) if (now - sentAt >= RESEND_MS) store.sent.delete(item);
    for (const [token, link] of store.links) if (link.expiresAt <= now) store.links.delete(token);
    const remaining = RESEND_MS - (now - (store.sent.get(key) ?? 0));
    if (remaining > 0 || store.sent.size >= STORE_LIMIT || store.links.size >= STORE_LIMIT) {
      return failure(
        "throttled",
        Math.max(1, Math.ceil(remaining / 1000), store.sent.size >= STORE_LIMIT ? 60 : 1),
      );
    }
    store.sent.set(key, now);
    const token = randomBytes(24).toString("base64url");
    const account = store.accounts.get(email);
    if (account && account.email !== DEMO_EMAIL && account.verified === (purpose === "recovery")) {
      for (const [item, link] of store.links) {
        if (link.email === email && link.purpose === purpose) store.links.delete(item);
      }
      store.links.set(token, { email, purpose, expiresAt: now + TOKEN_MS });
    }
    // A disposable link is shown for any address, so the response does not enumerate accounts.
    const preview = `/auth/callback?type=${purpose}&token_hash=${token}`;
    return success({ preview, retryAfter: 60 });
  }

  return {
    async signIn({ email, password }) {
      const now = Date.now();
      for (const [item, entry] of store.attempts) {
        if (
          entry.lockedUntil
            ? entry.lockedUntil <= now
            : entry.times.every((at) => now - at >= ATTEMPT_WINDOW_MS)
        )
          store.attempts.delete(item);
      }
      const entry = store.attempts.get(email);
      if (entry?.lockedUntil && entry.lockedUntil > now) {
        return failure("throttled", Math.ceil((entry.lockedUntil - now) / 1000));
      }
      if (!store.attempts.has(email) && store.attempts.size >= STORE_LIMIT) {
        return failure("throttled", 60);
      }
      const account = store.accounts.get(email);
      const correct = matches(password, account?.password ?? store.dummy);
      if (!correct || !account?.verified) {
        const times = (entry?.times ?? []).filter((at) => now - at < ATTEMPT_WINDOW_MS);
        times.push(now);
        store.attempts.set(email, {
          times,
          lockedUntil: times.length >= MAX_ATTEMPTS ? now + LOCKOUT_MS : 0,
        });
        return failure("credentials");
      }
      store.attempts.delete(email);
      close();
      return success(open(account));
    },
    async register({ fullName, email, password }) {
      if (!store.accounts.has(email) && store.accounts.size < STORE_LIMIT) {
        store.accounts.set(email, {
          id: randomUUID(),
          name: fullName,
          email,
          password: hash(password),
          verified: false,
        });
      }
      return mail(email, "email");
    },
    async sendLink(email, purpose) {
      return mail(email, purpose);
    },
    async consumeLink(proof) {
      if (proof.kind !== "otp") return failure("expired");
      const { token, purpose } = proof;
      const link = store.links.get(token);
      if (!link || link.purpose !== purpose || link.expiresAt <= Date.now())
        return failure("expired");
      const account = store.accounts.get(link.email);
      store.links.delete(token);
      if (!account) return failure("expired");
      if (purpose === "email") account.verified = true;
      close();
      return success({ user: open(account), purpose });
    },
    async getIdentity() {
      const found = accountForSession();
      if (!found?.account.verified) return null;
      const { id, email, name } = found.account;
      return { id, email, name, emailVerified: found.account.verified, sessionId: found.sessionId };
    },
    async updateProfile(fullName) {
      const found = accountForSession();
      if (!found?.account.verified) return failure("unauthorized");
      found.account.name = fullName;
      return success(null);
    },
    async updatePassword(password) {
      const found = accountForSession();
      if (!found || found.account.email === DEMO_EMAIL) return failure("unauthorized");
      found.account.password = hash(password);
      for (const [id, session] of store.sessions) {
        if (session.email === found.account.email && id !== found.sessionId)
          store.sessions.delete(id);
      }
      return success(null);
    },
    async signOut() {
      close();
    },
  };
}
