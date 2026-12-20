import { ResultRoute } from "@/presentation/features/results/result-route";
import { AnalyticsDetail } from "@/presentation/features/results/analytics/details";

export const metadata = { title: "Results detail" };
export const dynamic = "force-dynamic";

export default async function Page({ params }: { params: Promise<{ runId: string }> }) {
  const { runId } = await params;
  return (
    <ResultRoute runId={runId} section="details">
      {(result) => <AnalyticsDetail result={result} />}
    </ResultRoute>
  );
}
