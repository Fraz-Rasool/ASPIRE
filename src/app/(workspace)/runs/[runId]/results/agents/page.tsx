import { ResultRoute } from "@/presentation/features/results/result-route";
import { AgentDetail } from "@/presentation/features/results/analytics/agents";

export const metadata = { title: "Agent intelligence" };
export const dynamic = "force-dynamic";

export default async function Page({ params }: { params: Promise<{ runId: string }> }) {
  const { runId } = await params;
  return (
    <ResultRoute runId={runId} section="agents">
      {(result) => <AgentDetail result={result} />}
    </ResultRoute>
  );
}
