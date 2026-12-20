import { getConfig } from "@/lib/config/env";
import { redirect } from "next/navigation";
import { analysisContext } from "@/application/use-cases/analysis";
import { scenarioRepository } from "@/application/use-cases/scenarios";
import { WorkspaceShell } from "@/presentation/features/workspace/workspace-shell";
import { MemoryHistory } from "@/presentation/features/memory/memory-history";

export const metadata = { title: "Memory" };
export const dynamic = "force-dynamic";

export default async function Memory() {
  const { session, repository } = await analysisContext("/memory");
  if (!session) redirect("/sign-in?next=%2Fmemory");
  const history = repository ? await repository.history().catch(() => null) : null;
  const demo = getConfig().mode === "mock";
  const scenarios = history?.length
    ? ((await scenarioRepository(session.user.id)
        ?.list()
        .catch(() => [])) ?? [])
    : [];
  return (
    <WorkspaceShell
      view="memory"
      email={session.user.email}
      accountName={session.user.name}
      expiresAt={session.expiresAt}
      demo={demo}
    >
      <MemoryHistory history={history} demo={demo} scenarios={scenarios.map(({ id }) => id)} />
    </WorkspaceShell>
  );
}
