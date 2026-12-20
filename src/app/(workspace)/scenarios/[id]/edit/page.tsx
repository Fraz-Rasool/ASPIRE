import { notFound } from "next/navigation";
import { scenarioId } from "@/domain/schemas/scenario";
import { scenarioContext } from "@/application/use-cases/scenarios";
import { ScenarioEditor } from "@/presentation/features/scenarios/scenario-editor";
import { ScenarioPage } from "@/presentation/features/scenarios/scenario-page";
export const metadata = { title: "Edit scenario" };

export default async function EditScenario({ params }: { params: Promise<{ id: string }> }) {
  if (!scenarioId.safeParse((await params).id).success) notFound();
  const context = await scenarioContext(`/scenarios/${(await params).id}/edit`);
  const scenario = await context.repository?.get((await params).id);
  if (context.repository && !scenario) notFound();
  return (
    <ScenarioPage
      context={context}
      title="Edit scenario"
      description="Update the decision, assumptions, or constraints."
    >
      {scenario && <ScenarioEditor scenario={scenario} />}
    </ScenarioPage>
  );
}
