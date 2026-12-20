import { analysisRepository } from "@/application/use-cases/analysis";
import { ManagedRuns } from "@/presentation/features/live-analysis/managed-runs";
import { failureMessage } from "@/domain/contracts/analysis";
import { Notice } from "@/presentation/components/feedback/notice";
import { notFound } from "next/navigation";
import { scenarioId } from "@/domain/schemas/scenario";
import { contextLabel, displayContextValue } from "@/domain/schemas/scenario-catalogue";
import { scenarioContext } from "@/application/use-cases/scenarios";
import { ScenarioActions } from "@/presentation/features/scenarios/scenario-actions";
import { ScenarioPage } from "@/presentation/features/scenarios/scenario-page";
export const metadata = { title: "Scenario detail" };

export default async function ScenarioDetail({ params }: { params: Promise<{ id: string }> }) {
  if (!scenarioId.safeParse((await params).id).success) notFound();
  const context = await scenarioContext(`/scenarios/${(await params).id}`);
  const scenario = await context.repository?.get((await params).id);
  if (context.repository && !scenario) notFound();
  const runs =
    context.session && scenario
      ? ((await analysisRepository(context.session.user.id)?.list())?.filter(
          (item) => item.scenarioId === scenario.id,
        ) ?? [])
      : [];
  const latest = runs[0];
  return (
    <ScenarioPage
      context={context}
      title={scenario?.title || "Untitled draft"}
      description={
        scenario
          ? `${scenario.status} · Created ${scenario.createdAt.slice(0, 10)} · Updated ${scenario.updatedAt.slice(0, 10)}`
          : "Scenario detail"
      }
    >
      {scenario && (
        <article className="desk-card grid gap-5">
          {latest?.status === "failed" && (
            <Notice tone="error">{failureMessage(latest.failure)}</Notice>
          )}
          <ScenarioActions
            scenario={scenario}
            detail
            latestRun={latest}
            permanentDelete={!context.demo}
          />
          <section>
            <h2>Business decision</h2>
            <p className="mt-2 whitespace-pre-wrap break-words">
              {scenario.description || "No description yet."}
            </p>
          </section>
          {(["assumptions", "constraints"] as const).map((key) => (
            <section key={key}>
              <h2 className="capitalize">{key}</h2>
              {scenario[key].length ? (
                <ul className="mt-2 list-disc space-y-1 pl-5 text-sm">
                  {scenario[key].map((item, index) => (
                    <li key={index} className="break-words">
                      <strong>{contextLabel(key, item.kind)}</strong>{" "}
                      {displayContextValue(key, item.kind, item.value)}
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="mt-2">None added.</p>
              )}
            </section>
          ))}
          <ManagedRuns runs={runs} title="Analysis history" />
        </article>
      )}
    </ScenarioPage>
  );
}
