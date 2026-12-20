import { scenarioContext } from "@/application/use-cases/scenarios";
import { ScenarioEditor } from "@/presentation/features/scenarios/scenario-editor";
import { ScenarioPage } from "@/presentation/features/scenarios/scenario-page";

// Authorization depends on the request, including when the build has no credentials.
export const dynamic = "force-dynamic";
export const metadata = { title: "New scenario" };

export default async function NewScenario() {
  const context = await scenarioContext("/scenarios/new");
  return (
    <ScenarioPage
      context={context}
      title="New scenario"
      description="Describe a business decision and the context ASPIRE should consider."
    >
      <ScenarioEditor />
    </ScenarioPage>
  );
}
