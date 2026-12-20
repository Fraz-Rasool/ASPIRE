import { ResultRoute } from "@/presentation/features/results/result-route";
import { ConfidenceDetail } from "@/presentation/features/results/analytics/confidence";

export const metadata = { title: "Confidence and explanation" };
export const dynamic = "force-dynamic";

export default async function Page({ params }: { params: Promise<{ runId: string }> }) {
  const { runId } = await params;
  return (
    <ResultRoute runId={runId} section="confidence">
      {(result) => <ConfidenceDetail result={result} />}
    </ResultRoute>
  );
}
