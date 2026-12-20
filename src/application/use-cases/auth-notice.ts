import "server-only";
import { cookies } from "next/headers";
import { getConfig } from "@/lib/config/env";

const noticeCookie = "aspire_auth_notice";
const messages = {
  verified: "Email verified.",
  reset: "Password updated. Sign in with your new password.",
  signedOut: "You’re signed out.",
  revocationUnconfirmed:
    "Signed out on this device. The server could not confirm session revocation.",
} as const;
type Notice = keyof typeof messages;

export async function showAuthNotice(notice: Notice) {
  (await cookies()).set(noticeCookie, notice, {
    httpOnly: true,
    secure: getConfig().secure,
    sameSite: "lax",
    path: "/",
    maxAge: 60,
  });
}

export async function getAuthNotice(expected?: Notice) {
  const value = (await cookies()).get(noticeCookie)?.value;
  return value &&
    Object.hasOwn(messages, value) &&
    (expected ? value === expected : value === "reset")
    ? messages[value as Notice]
    : undefined;
}
