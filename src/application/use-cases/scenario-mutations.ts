import "server-only";

import { scenarioContext } from "@/application/use-cases/scenarios";
import { z } from "zod";
import { fixtureIds, isActiveRun } from "@/domain/contracts/analysis";
import { BusinessError, fastapiScenarios } from "@/infrastructure/repositories/fastapi-scenarios";
import { analysisRepository } from "./analysis";
import {
  draftScenarioSchema,
  readyScenarioSchema,
  scenarioId,
  scenarioStatus,
} from "@/domain/schemas/scenario";

type Outcome = { ok: true; id?: string } | { ok: false; message: string };
const missing = { ok: false, message: "Scenario not found." } as const;
const unavailable = {
  ok: false,
  message: "Scenario storage is unavailable. Your entries have been kept in this form.",
} as const;
const signedOut = {
  ok: false,
  message: "Your session ended. Sign in again before saving or changing a scenario.",
} as const;
const activeRun = {
  ok: false,
  message: "Cancel the active run or wait for it to finish before deleting this scenario.",
} as const;

export async function saveScenario(
  input: unknown,
  requestedStatus: unknown,
  id?: string,
  version?: number,
): Promise<Outcome> {
  const { session, repository } = await scenarioContext();
  if (!session) return signedOut;
  if (!repository) return unavailable;
  if (id !== undefined && !scenarioId.safeParse(id).success) return missing;
  const status = scenarioStatus.safeParse(requestedStatus);
  if (!status.success) return { ok: false, message: "Choose Save draft or Save scenario." };
  const schema = status.data === "Draft" ? draftScenarioSchema : readyScenarioSchema;
  const parsed = schema.safeParse(input);
  if (!parsed.success)
    return { ok: false, message: parsed.error.issues[0]?.message ?? "Check the scenario fields." };
  let saved;
  try {
    saved = await repository.save(parsed.data, status.data, id, version);
  } catch (error) {
    return mutationFailure(error);
  }
  if (!saved)
    return id
      ? missing
      : { ok: false, message: "This demo account has reached its scenario limit." };
  return { ok: true, id: saved.id };
}

function mutationFailure(error: unknown): Outcome {
  if (error instanceof BusinessError) {
    if (error.code === "missing") return missing;
    if (error.code === "unauthorized") return signedOut;
    if (error.code === "active_run") return activeRun;
    if (error.code === "conflict")
      return { ok: false, message: "This scenario changed. Reopen it before saving again." };
    if (error.code === "retention")
      return {
        ok: false,
        message: "Permanent deletion is unavailable on this backend.",
      };
  }
  return unavailable;
}

export async function manageScenario(
  id: string,
  operation: "duplicate" | "delete" | "run",
  fixture?: unknown,
  requestKey?: string,
): Promise<Outcome> {
  const { session, repository } = await scenarioContext();
  if (!session) return signedOut;
  if (!repository) return unavailable;
  if (!scenarioId.safeParse(id).success) return missing;
  let current;
  try {
    if (repository === fastapiScenarios && operation === "duplicate")
      return { ok: true, id: (await fastapiScenarios.duplicate(id)).id };
    if (repository === fastapiScenarios && operation === "delete")
      return (await repository.remove(id)) ? { ok: true } : missing;
    current = await repository.get(id);
  } catch (error) {
    return mutationFailure(error);
  }
  if (!current) return missing;

  const analyses = analysisRepository(session.user.id);
  if (operation === "run") {
    if (current.status !== "Saved" || !readyScenarioSchema.safeParse(current).success) {
      return { ok: false, message: "Save a ready scenario before starting analysis." };
    }
    const demo = z.enum(fixtureIds).safeParse(fixture ?? "standard");
    if (!demo.success) return { ok: false, message: "Choose an available demo." };
    let result;
    try {
      result = await analyses?.start({
        scenarioId: current.id,
        title: current.title,
        fixture: repository === fastapiScenarios ? "standard" : demo.data,
        requestKey: requestKey && scenarioId.safeParse(requestKey).success ? requestKey : undefined,
        scenario: current,
      });
    } catch (error) {
      if (error instanceof BusinessError && error.code === "conflict")
        return {
          ok: false,
          message: "An analysis is already active for this scenario. Open Live Runs to resume it.",
        };
      return {
        ok: false,
        message: "Analysis execution is unavailable. Your scenario is still saved.",
      };
    }
    return result && "runId" in result
      ? { ok: true, id: result.runId }
      : { ok: false, message: "Analysis execution is unavailable. Your scenario is still saved." };
  }
  if (operation === "duplicate") {
    const { title, description, assumptions, constraints } = current;
    const copy = await repository.save(
      { title: `${title.slice(0, 133)} (copy)`, description, assumptions, constraints },
      current.status,
    );
    if (!copy) return unavailable;
    return { ok: true, id: copy.id };
  }
  if (
    operation === "delete" &&
    (await analyses?.list())?.some((run) => run.scenarioId === id && isActiveRun(run))
  ) {
    return activeRun;
  }
  if (operation !== "delete" || !(await repository.remove(id))) return missing;
  return { ok: true };
}
