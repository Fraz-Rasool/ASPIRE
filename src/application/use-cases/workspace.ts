import "server-only";
import type { ScenarioRepository } from "@/domain/contracts/scenario";
import {
  workspaceViews,
  type WorkspaceSnapshot,
  type WorkspaceView,
} from "@/domain/contracts/workspace";
import { demoWorkspace } from "@/infrastructure/mocks/workspace";
import { getConfig } from "@/lib/config/env";

export async function getWorkspaceSnapshot(repository: ScenarioRepository | null) {
  const unavailable: WorkspaceSnapshot = { source: "unavailable", scenarios: [], runs: [] };
  try {
    const savedScenarios = (await repository?.list()) ?? [];
    const snapshot: WorkspaceSnapshot =
      getConfig().mode === "mock"
        ? demoWorkspace
        : repository
          ? { source: "backend", scenarios: [], runs: [] }
          : unavailable;
    return { snapshot, savedScenarios };
  } catch {
    return { snapshot: unavailable, savedScenarios: [] };
  }
}

export function getWorkspaceView(value?: string | string[]): WorkspaceView {
  return workspaceViews.find((view) => view === value) ?? "overview";
}
