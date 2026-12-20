import "server-only";
import { redirect } from "next/navigation";
import { getConfig } from "@/lib/config/env";
import { mockScenarios } from "@/infrastructure/mocks/scenarios";
import { fastapiScenarios } from "@/infrastructure/repositories/fastapi-scenarios";
import { readSession } from "./session";

export function scenarioRepository(owner: string) {
  const { mode } = getConfig();
  if (mode === "fastapi") return fastapiScenarios;
  return mode === "mock" ? mockScenarios(owner) : null;
}

export async function scenarioContext(destination?: string) {
  const session = await readSession("active");
  if (!session && destination) redirect(`/sign-in?next=${encodeURIComponent(destination)}`);
  const demo = getConfig().mode === "mock";
  return {
    session,
    demo,
    repository: session ? scenarioRepository(session.user.id) : null,
  };
}
