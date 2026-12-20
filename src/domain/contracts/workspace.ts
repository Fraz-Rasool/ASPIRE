export const workspaceViews = ["overview", "scenarios", "live-runs", "results", "memory"] as const;

export type WorkspaceView = (typeof workspaceViews)[number];

export type WorkspaceScenario = {
  id: string;
  title: string;
  category: string;
  question: string;
  status: "Draft" | "Saved" | "In analysis" | "Analyzed";
};

export type WorkspaceRun = {
  id: string;
  scenarioId: string;
  status: "Active" | "Completed";
  updatedAt: string;
  summary: string;
};

export type WorkspaceSnapshot = {
  source: "demo" | "backend" | "unavailable";
  scenarios: readonly WorkspaceScenario[];
  runs: readonly WorkspaceRun[];
};
