import "server-only";
import { cookies } from "next/headers";
import { getConfig } from "@/lib/config/env";

const noticeCookie = "aspire_scenario_deleted";

export async function showScenarioDeletedNotice() {
  (await cookies()).set(noticeCookie, "1", {
    httpOnly: true,
    secure: getConfig().secure,
    sameSite: "lax",
    path: "/scenarios",
    maxAge: 30,
  });
}

export async function hasScenarioDeletedNotice() {
  return (await cookies()).get(noticeCookie)?.value === "1";
}
