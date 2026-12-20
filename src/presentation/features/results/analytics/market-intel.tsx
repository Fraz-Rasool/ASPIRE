import type { AnalysisResult } from "@/domain/contracts/result";
import { Panel } from "../result-panels";
import { EvidenceExplorer } from "./evidence-explorer";

export function MarketIntel({ result }: { result: AnalysisResult }) {
  const { evidence, analytics, invalidAnalytics } = result;
  return (
    <div className="analytic-stack">
      <Panel title="Evidence overview">
        <dl className="analytic-stats">
          <div>
            <dt>Relevant chunks</dt>
            <dd>{evidence.chunks ?? "Unavailable"}</dd>
          </div>
          <div>
            <dt>Unique sources</dt>
            <dd>{evidence.uniqueSources ?? "Unavailable"}</dd>
          </div>
          <div>
            <dt>Cited claims</dt>
            <dd>{evidence.citedClaims ?? "Unavailable"}</dd>
          </div>
        </dl>
        {(result.source === "demo" || result.fixture) && (
          <p>The sources and excerpts are synthetic samples.</p>
        )}
        {evidence.limited && (
          <p>Limited coverage reduces confidence in the final recommendation.</p>
        )}
      </Panel>
      {invalidAnalytics?.includes("evidence") && (
        <p role="status" className="result-limited">
          The chunk-level evidence could not be validated. The source records are available below.
        </p>
      )}
      <EvidenceExplorer sources={evidence.sources} chunks={analytics?.evidence} />
    </div>
  );
}
