import { getConfig } from "@/lib/config/env";
import Link from "next/link";
import { notFound, redirect } from "next/navigation";
import { loadAnalysis } from "@/application/use-cases/analysis";
import { runIdSchema } from "@/domain/contracts/analysis";
import { LiveAnalysis } from "@/presentation/features/live-analysis/live-analysis";
import { WorkspaceShell } from "@/presentation/features/workspace/workspace-shell";
import { Notice } from "@/presentation/components/feedback/notice";

export const metadata = { title: "Live analysis" };
export const dynamic = "force-dynamic";

export default async function LiveRun({ params }: { params: Promise<{ runId: string }> }) {
  const { runId } = await params;
  if (!runIdSchema.safeParse(runId).success) notFound();
  const { session, run, repository } = await loadAnalysis(runId, "live");
  if (!session || (repository && !run)) notFound();
  if (run?.status === "completed" && run.result) redirect(`/runs/${run.runId}/results`);
  return (
    <WorkspaceShell
      view="live-runs"
      email={session.user.email}
      expiresAt={session.expiresAt}
      demo={run?.source === "demo"}
    >
      {run ? (
        <LiveAnalysis
          key={run.runId}
          initial={run}
          stream={
            run.source === "demo" ? "demo" : getConfig().ASPIRE_WS_ORIGIN ? "websocket" : null
          }
        />
      ) : (
        <>
          <div className="desk-title">
            <h1>Live analysis</h1>
          </div>
          <Notice>
            Analysis execution is unavailable.{" "}
            <Link className="underline" href="/dashboard?view=live-runs">
              Return to Live Runs
            </Link>
            .
          </Notice>
        </>
      )}
    </WorkspaceShell>
  );
}
