import "server-only";
import { redirect } from "next/navigation";
import { runIdSchema } from "@/domain/contracts/analysis";
import { validateResult } from "@/domain/contracts/result";
import { fastapiAnalysis } from "@/infrastructure/repositories/fastapi-analysis";
import { mockAnalysis } from "@/infrastructure/mocks/analysis";
import { getConfig } from "@/lib/config/env";
import { readSession } from "./session";

export function analysisRepository(owner: string) {
  const { mode } = getConfig();
  if (mode === "fastapi") return fastapiAnalysis;
  return mode === "mock" ? mockAnalysis(owner) : null;
}

export async function analysisContext(destination?: string) {
  const session = await readSession("active");
  if (!session && destination) redirect(`/sign-in?next=${encodeURIComponent(destination)}`);
  return { session, repository: session ? analysisRepository(session.user.id) : null };
}

export async function loadAnalysis(id: string, view: "live" | "results", suffix = "") {
  const context = await analysisContext(`/runs/${id}/${view}${suffix}`);
  try {
    const run = runIdSchema.safeParse(id).success ? await context.repository?.get(id) : undefined;
    return { ...context, run };
  } catch {
    return { ...context, repository: null, run: undefined };
  }
}

export async function loadCompletedResult(id: string, suffix = "", redirectGuests = true) {
  const { session, repository } = await analysisContext(
    redirectGuests ? `/runs/${id}/results${suffix}` : undefined,
  );
  if (!session) return { status: "unauthorized" } as const;
  let run;
  try {
    run = runIdSchema.safeParse(id).success ? await repository?.get(id) : undefined;
  } catch {
    return { status: "unavailable", session } as const;
  }
  if (repository && !run) return { status: "not-found" } as const;
  if (!repository || !run) return { status: "unavailable", session } as const;
  if (run.status !== "completed") return { status: run.status, run, session } as const;
  if (!run.result) return { status: "pending", run, session } as const;
  const context = { run, session };
  try {
    const read = await repository.getResult(run.runId);
    if (read.status !== "ready") return { status: read.status, ...context };
    const validated = validateResult(read.data, run);
    return validated.ok
      ? ({ status: "ready", ...context, result: validated.result } as const)
      : ({ status: "invalid", ...context, message: validated.message } as const);
  } catch {
    return { status: "unavailable", ...context } as const;
  }
}
