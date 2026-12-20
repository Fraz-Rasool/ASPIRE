import { analysisRepository } from "@/application/use-cases/analysis";
import Link from "next/link";
import { scenarioContext } from "@/application/use-cases/scenarios";
import { hasScenarioDeletedNotice } from "@/application/use-cases/scenario-notice";
import { Notice } from "@/presentation/components/feedback/notice";
import { ScenarioList } from "@/presentation/features/scenarios/scenario-list";
import { ScenarioPage } from "@/presentation/features/scenarios/scenario-page";
import { Button } from "@/presentation/components/ui/button";

export const metadata = { title: "Scenarios" };
export const dynamic = "force-dynamic";

export default async function Scenarios() {
  const context = await scenarioContext("/scenarios");
  const items = (await context.repository?.list()) ?? [];
  const runs = context.session
    ? ((await analysisRepository(context.session.user.id)?.list()) ?? [])
    : [];
  return (
    <ScenarioPage
      list
      context={context}
      title="Scenarios"
      description="Open saved scenarios and continue working on drafts."
    >
      {(await hasScenarioDeletedNotice()) && (
        <div className="mb-4">
          <Notice tone="success">
            {context.demo
              ? "Scenario removed from your list."
              : "Scenario permanently deleted. Its analysis history and reports were removed from ASPIRE."}
          </Notice>
        </div>
      )}
      {items.length ? (
        <ScenarioList scenarios={items} runs={runs} permanentDelete={!context.demo} />
      ) : (
        <section className="desk-card grid justify-items-start gap-3">
          <h2>No scenarios yet</h2>
          <p>Describe a business decision to start your first scenario.</p>
          <Button asChild>
            <Link href="/scenarios/new">Create your first scenario</Link>
          </Button>
        </section>
      )}
    </ScenarioPage>
  );
}
