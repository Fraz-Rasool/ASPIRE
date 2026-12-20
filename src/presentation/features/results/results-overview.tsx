import Link from "next/link";
import type { AnalysisSnapshot } from "@/domain/contracts/analysis";
import type { AnalysisResult } from "@/domain/contracts/result";
import { Button } from "@/presentation/components/ui/button";
import {
  AgentAndEvidence,
  Explanation,
  Headline,
  RiskAndOutcomes,
  ScenarioSnapshot,
} from "./result-panels";
import "./results.css";

export function ResultsOverview({
  run,
  result,
  scenarioAvailable,
}: {
  run: AnalysisSnapshot;
  result: AnalysisResult;
  scenarioAvailable: boolean;
}) {
  const scenarioUrl = `/scenarios/${run.scenarioId}`;
  return (
    <>
      <Headline result={result} />
      <RiskAndOutcomes result={result} />
      <AgentAndEvidence result={result} />
      <Explanation result={result} />
      <ScenarioSnapshot scenario={result.scenario} />
      <div className="result-actions">
        {scenarioAvailable ? (
          <>
            <Button asChild variant="outline">
              <Link href={scenarioUrl}>Back to scenario</Link>
            </Button>
            <Button asChild variant="outline">
              <Link href={`${scenarioUrl}/edit`}>Edit scenario for reanalysis</Link>
            </Button>
          </>
        ) : (
          <Button asChild variant="outline">
            <Link href="/memory">Back to Memory</Link>
          </Button>
        )}
        <p className="result-footnote">
          ASPIRE is an academic decision-support prototype. Results depend on the evidence and
          inputs available for this run.
        </p>
      </div>
    </>
  );
}
