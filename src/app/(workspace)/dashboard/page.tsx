import { analysisRepository } from "@/application/use-cases/analysis";
import { scenarioRepository } from "@/application/use-cases/scenarios";
import { redirect } from "next/navigation";
import { getAuthNotice } from "@/application/use-cases/auth-notice";
import { safeDestination } from "@/domain/rules/session";
import { readSession } from "@/application/use-cases/session";
import { getWorkspaceSnapshot, getWorkspaceView } from "@/application/use-cases/workspace";
import { WorkspaceHome } from "@/presentation/features/workspace/workspace-home";

export const metadata = { title: "Workspace" };
export const dynamic = "force-dynamic";

type DashboardProps = {
  searchParams: Promise<{ view?: string | string[]; run?: string | string[] }>;
};

export default async function Dashboard({ searchParams }: DashboardProps) {
  const filters = await searchParams;
  const session = await readSession("active");
  const view = getWorkspaceView(filters.view);
  if (view === "memory") redirect("/memory");
  const runId = typeof filters.run === "string" ? filters.run : undefined;
  if (!session) {
    const params = new URLSearchParams({ view });
    const isRunView = view === "live-runs" || view === "results";
    if (isRunView && runId && /^[a-z0-9-]{1,64}$/.test(runId)) params.set("run", runId);
    const next = safeDestination(`/dashboard?${params}${params.has("run") ? "#run-summary" : ""}`);
    redirect(`/sign-in?next=${encodeURIComponent(next)}`);
  }

  const { snapshot, savedScenarios } = await getWorkspaceSnapshot(
    scenarioRepository(session.user.id),
  );
  const managedRuns =
    (await analysisRepository(session.user.id)
      ?.list()
      .catch(() => [])) ?? [];
  return (
    <WorkspaceHome
      message={await getAuthNotice("verified")}
      email={session.user.email}
      accountName={session.user.name}
      firstName={session.user.name?.trim().split(/\s+/)[0]}
      expiresAt={session.expiresAt}
      snapshot={snapshot}
      savedScenarios={savedScenarios}
      managedRuns={managedRuns}
      view={view}
      runId={runId}
    />
  );
}
