import { ResultRoute } from "@/presentation/features/results/result-route";
import { MarketIntel } from "@/presentation/features/results/analytics/market-intel";

export const metadata = { title: "Market intelligence" };
export const dynamic = "force-dynamic";

export default async function Page({ params }: { params: Promise<{ runId: string }> }) {
  const { runId } = await params;
  return (
    <ResultRoute runId={runId} section="market-intel">
      {(result) => <MarketIntel result={result} />}
    </ResultRoute>
  );
}
