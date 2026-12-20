import Link from "next/link";
import { notFound, redirect } from "next/navigation";
import { loadCompletedResult } from "@/application/use-cases/analysis";
import { scenarioRepository } from "@/application/use-cases/scenarios";
import { failureMessage, runIdSchema } from "@/domain/contracts/analysis";
import { WorkspaceShell } from "@/presentation/features/workspace/workspace-shell";
import { Notice } from "@/presentation/components/feedback/notice";
import { Button } from "@/presentation/components/ui/button";
import type { ReactNode } from "react";
import type { AnalysisResult } from "@/domain/contracts/result";
import type { AnalysisSnapshot } from "@/domain/contracts/analysis";
import { ResultHeader, type ResultSection } from "./result-header";
import "./results.css";
import { RetryResult } from "@/presentation/features/results/retry-result";

export async function ResultRoute({
  runId,
  section,
  children,
}: {
  runId: string;
  section: ResultSection;
  children: (
    result: AnalysisResult,
    run: AnalysisSnapshot,
    scenarioAvailable: boolean,
  ) => ReactNode;
}) {
  const suffix = section === "overview" ? "" : `/${section}`;
  if (!runIdSchema.safeParse(runId).success) notFound();
  const state = await loadCompletedResult(runId, suffix);
  if (state.status === "not-found" || state.status === "unauthorized") notFound();
  if (state.status === "queued" || state.status === "running") redirect(`/runs/${runId}/live`);
  const run = "run" in state ? state.run : undefined;
  const scenarioAvailable = Boolean(
    run &&
    (section === "overview" || state.status !== "ready") &&
    (await scenarioRepository(state.session.user.id)?.get(run.scenarioId)),
  );
  const terminal = state.status === "failed" || state.status === "cancelled";
  const problem =
    state.status === "invalid" || state.status === "missing" || state.status === "failed";

  const message =
    state.status === "failed"
      ? failureMessage(run?.failure)
      : state.status === "cancelled"
        ? "This analysis was cancelled. Your scenario is still saved."
        : state.status === "invalid"
          ? state.message
          : state.status === "pending"
            ? "The analysis is complete. Its results are still being saved."
            : state.status === "missing"
              ? "The saved result could not be found. Your run is still recorded."
              : "The analysis results service is unavailable. Try again when the service is available.";

  return (
    <WorkspaceShell
      view="results"
      email={state.session.user.email}
      expiresAt={state.session.expiresAt}
      demo={run?.source === "demo"}
    >
      {state.status === "ready" ? (
        <div className="results-view">
          <ResultHeader run={state.run} result={state.result} section={section} />
          {children(state.result, state.run, scenarioAvailable)}
        </div>
      ) : (
        <>
          <div className="desk-title">
            <h1>
              {terminal
                ? "Analysis ended"
                : state.status === "invalid"
                  ? "Result could not be validated"
                  : "Results unavailable"}
            </h1>
            {run && <p>{run.title}</p>}
          </div>
          <div className="grid justify-items-start gap-4">
            <Notice tone={problem ? "error" : "info"}>{message}</Notice>
            <div className="flex flex-wrap gap-2">
              {!terminal && <RetryResult />}
              <Button asChild variant="outline">
                <Link href={run && scenarioAvailable ? `/scenarios/${run.scenarioId}` : "/memory"}>
                  {run && scenarioAvailable ? "Back to scenario" : "Back to Memory"}
                </Link>
              </Button>
            </div>
          </div>
        </>
      )}
    </WorkspaceShell>
  );
}
