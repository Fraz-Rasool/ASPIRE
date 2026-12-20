import { ResultRoute } from "@/presentation/features/results/result-route";
import { ResultsOverview } from "@/presentation/features/results/results-overview";

export const metadata = { title: "Results overview" };
export const dynamic = "force-dynamic";

export default async function RunResults({ params }: { params: Promise<{ runId: string }> }) {
  const { runId } = await params;
  return (
    <ResultRoute runId={runId} section="overview">
      {(result, run, scenarioAvailable) => (
        <ResultsOverview run={run} result={result} scenarioAvailable={scenarioAvailable} />
      )}
    </ResultRoute>
  );
}
