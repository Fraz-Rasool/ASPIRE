import type { WorkspaceRun, WorkspaceView } from "@/domain/contracts/workspace";

export function workspaceHref(view: WorkspaceView) {
  return view === "overview"
    ? "/dashboard"
    : view === "memory"
      ? "/memory"
      : `/dashboard?view=${view}`;
}

export function runHref(run: WorkspaceRun) {
  const view = run.status === "Active" ? "live-runs" : "results";
  return `${workspaceHref(view)}&run=${encodeURIComponent(run.id)}#run-summary`;
}
