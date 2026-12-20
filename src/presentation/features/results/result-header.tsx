import Link from "next/link";
import { ArrowLeft, Check } from "lucide-react";
import type { AnalysisSnapshot } from "@/domain/contracts/analysis";
import type { AnalysisResult } from "@/domain/contracts/result";
import { ExportReport } from "./export-report";

const navigation = [
  ["overview", "Overview"],
  ["agents", "Agents"],
  ["market-intel", "Market Intel"],
  ["details", "Results"],
  ["confidence", "Confidence and Explanation"],
] as const;
export type ResultSection = (typeof navigation)[number][0];
const sectionTitles = {
  overview: "Results overview",
  agents: "Agent intelligence",
  "market-intel": "Market intelligence",
  details: "Results detail",
  confidence: "Confidence and explanation",
} as const;
const completedDate = new Intl.DateTimeFormat("en", {
  dateStyle: "medium",
  timeStyle: "short",
  timeZone: "UTC",
});

export function ResultHeader({
  run,
  result,
  section,
}: {
  run: AnalysisSnapshot;
  result: AnalysisResult;
  section: ResultSection;
}) {
  const base = `/runs/${run.runId}/results`;
  const timestamp = completedDate.format(new Date(result.completedAt));
  return (
    <>
      <header className="result-header">
        <div>
          <Link
            href={section === "overview" ? "/dashboard?view=results" : base}
            className="result-inline"
          >
            <ArrowLeft size={15} aria-hidden="true" />{" "}
            {section === "overview" ? "All results" : "Back to overview"}
          </Link>
          <h1>{sectionTitles[section]}</h1>
          <p className="result-scenario">{result.scenario?.title || run.title}</p>
          <p className="result-meta">
            <span className="result-complete">
              <Check size={14} aria-hidden="true" /> Completed
            </span>
            <time dateTime={result.completedAt}>{timestamp} UTC</time>
            {result.durationSeconds !== undefined && (
              <span>{Math.round(result.durationSeconds)}s analysis time</span>
            )}
          </p>
        </div>
        <ExportReport
          runId={run.runId}
          title={result.scenario?.title || run.title}
          completedAt={result.completedAt}
          limited={result.evidence.limited}
          available={Boolean(result.scenario)}
          demo={result.source === "demo" || result.fixture === true}
        />
      </header>
      <nav className="result-nav" aria-label="Sections for this analysis">
        {navigation.map(([key, label]) => (
          <Link
            prefetch={false}
            key={key}
            href={key === "overview" ? base : `/runs/${run.runId}/results/${key}`}
            aria-current={section === key ? "page" : undefined}
          >
            {label}
          </Link>
        ))}
        <Link href="/memory">Memory</Link>
      </nav>
      {(result.source === "demo" || result.fixture) && (
        <p className="result-demo">Development demo · Synthetic analysis results</p>
      )}
      {section !== "overview" && result.evidence.limited && (
        <p className="result-limited">
          <strong>Limited evidence</strong> · Fewer than three relevant chunks. Confidence is capped
          at 60%.
        </p>
      )}
    </>
  );
}
