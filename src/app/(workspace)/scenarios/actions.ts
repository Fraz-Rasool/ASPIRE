"use server";

import { revalidatePath } from "next/cache";
import {
  manageScenario as manage,
  saveScenario as save,
} from "@/application/use-cases/scenario-mutations";
import { showScenarioDeletedNotice } from "@/application/use-cases/scenario-notice";

function refreshScenarioViews() {
  revalidatePath("/scenarios");
  revalidatePath("/dashboard");
}

export async function saveScenario(input: unknown, status: unknown, id?: string, version?: number) {
  const result = await save(input, status, id, version);
  if (result.ok) refreshScenarioViews();
  return result;
}

export async function manageScenario(
  id: string,
  operation: "duplicate" | "delete" | "run",
  fixture?: unknown,
  requestKey?: string,
) {
  const result = await manage(id, operation, fixture, requestKey);
  if (result.ok) {
    refreshScenarioViews();
    if (operation === "delete") {
      await showScenarioDeletedNotice();
      revalidatePath("/memory");
    }
  }
  return result;
}
