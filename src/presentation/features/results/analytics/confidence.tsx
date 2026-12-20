import Link from "next/link";
import type { AnalysisResult } from "@/domain/contracts/result";
import { Lines, Panel, SourceLinks, percent } from "../result-panels";
import { ComparisonChart } from "./charts";
import { DataTable } from "./table";

const labels = {
  agreement: "Agent agreement",
  evidence: "Evidence quality",
  recommendation: "Recommendation quality",
} as const;

export function ConfidenceDetail({ result }: { result: AnalysisResult }) {
  const { confidence, recommendation, reasoning, evidence, runId } = result;
  const details = result.analytics?.confidence;
  const cite = (refs?: string[]) => (
    <SourceLinks runId={runId} refs={refs} sources={evidence.sources} />
  );
  const signals = (Object.keys(labels) as (keyof typeof labels)[]).map((key) => ({
    name: labels[key],
    item: confidence.components?.[key],
  }));
  const route = `/runs/${runId}/results`;
  const sections: Partial<Record<(typeof reasoning.steps)[number]["topic"], string>> = {
    "Agent perspectives": "agents",
    Consensus: "agents",
    Evidence: "market-intel",
    "Market trend": "details#trend",
    "Business risk": "details#risk",
    Simulation: "details#simulation",
  };
  return (
    <div className="analytic-stack">
      <div className="analytic-grid">
        <Panel title="Final decision confidence">
          <p className="analytic-metric">{percent(confidence.score)}</p>
          <p>{confidence.summary}</p>
          {cite(confidence.sources)}
          {evidence.limited && (
            <p>
              BR-10 applies because fewer than three relevant chunks supported the result. The
              maximum is 60%.
            </p>
          )}
          {details?.uncapped !== undefined && evidence.limited && (
            <p>Before the evidence cap · {percent(details.uncapped)}</p>
          )}
          {details?.method && <p>{details.method}</p>}
          {result.invalidAnalytics?.includes("confidence") && (
            <p role="status" className="result-limited">
              The additional scoring details could not be validated.
            </p>
          )}
        </Panel>
        <Panel title="Recommendation and conditions">
          <h3>{recommendation.decision}</h3>
          <p>{reasoning.summary}</p>
          {recommendation.summary !== reasoning.summary && <p>{recommendation.summary}</p>}
          <Lines label="Conditions" values={recommendation.conditions} />
          <Lines label="Suggested next steps" values={recommendation.nextSteps} />
          {cite(recommendation.sources)}
        </Panel>
      </div>
      <Panel title="Confidence components">
        <div className="analytic-grid">
          {signals.some(({ item }) => item) ? (
            <ComparisonChart
              title="Reported component scores"
              scale={[0, 100]}
              unit="%"
              rows={signals.map(({ name, item }) => ({
                name,
                value: item ? item.score * 100 : null,
              }))}
            />
          ) : (
            <p className="analytic-empty">Component scores were not supplied.</p>
          )}
          <DataTable
            headers={["Signal", "Raw score", "Applied weight", "Contribution"]}
            rows={signals.map(({ name, item }) => [
              name,
              item ? percent(item.score) : "Unavailable",
              item?.weight !== undefined ? percent(item.weight) : "Unavailable",
              item?.contribution !== undefined ? percent(item.contribution) : "Unavailable",
            ])}
          />
        </div>
        <p>
          Agent agreement measures alignment between specialists. The final confidence also
          considers the quality of evidence and the recommendation.
        </p>
      </Panel>
      <Panel title="Structured reasoning trace">
        <ol className="analytic-list">
          {reasoning.steps.map((step, index) => (
            <li key={index}>
              <h3>{step.topic}</h3>
              <p>{step.summary}</p>
              {cite(step.sources)}
              {sections[step.topic] && (
                <Link className="result-inline" href={`${route}/${sections[step.topic]}`}>
                  Inspect {step.topic.toLowerCase()}
                </Link>
              )}
            </li>
          ))}
        </ol>
      </Panel>
    </div>
  );
}
