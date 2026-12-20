import { riskTypes, type AnalysisResult } from "@/domain/contracts/result";
import { contextLabel } from "@/domain/schemas/scenario-catalogue";
import { Lines, Panel, ScenarioSnapshot, SourceLinks, percent } from "../result-panels";
import { ComparisonChart, TrendChart } from "./charts";
import { DistributionExplorer } from "./distribution";
import { DataTable } from "./table";

export function AnalyticsDetail({ result }: { result: AnalysisResult }) {
  const { trend, risk, simulation, analytics, invalidAnalytics, evidence, runId } = result;
  const cite = (refs?: string[]) => (
    <SourceLinks runId={runId} refs={refs} sources={evidence.sources} />
  );
  const analyticalIssues = invalidAnalytics?.filter(
    (key) => key === "trend" || key === "risk" || key === "simulation",
  );
  const sim = analytics?.simulation;
  const value = new Intl.NumberFormat("en", { maximumFractionDigits: 6 });
  const unit = simulation.currency ?? simulation.unit;
  return (
    <div className="analytic-stack">
      <nav className="analytic-jumps" aria-label="Analytics topics">
        <a href="#trend">Market trend</a>
        <a href="#risk">Risk assessment</a>
        <a href="#simulation">Outcome simulation</a>
      </nav>
      {analyticalIssues?.length ? (
        <p role="status" className="result-limited">
          Some analytical detail could not be validated ({analyticalIssues.join(", ")}). The
          reported summaries remain available.
        </p>
      ) : null}
      <div className="analytic-grid">
        <Panel id="trend" title="Market trend">
          <p className="analytic-metric">
            {trend.label} <span>Prediction score {trend.score} / 1</span>
          </p>
          <p>{trend.summary}</p>
          {cite(trend.sources)}
          {analytics?.trend ? (
            <>
              <TrendChart trend={analytics.trend} />
              {analytics.trend.limitation && (
                <p className="result-footnote">{analytics.trend.limitation}</p>
              )}
              {analytics.trend.indicators?.length ? (
                <DataTable
                  headers={["Reported model indicator", "Value"]}
                  rows={analytics.trend.indicators.map((item) => [
                    item.name,
                    `${value.format(item.value)} ${item.unit}`,
                  ])}
                />
              ) : null}
              {cite([
                ...new Set(analytics.trend.observations.flatMap((item) => item.sources ?? [])),
              ])}
            </>
          ) : (
            <p className="analytic-empty">
              Dated observations were not supplied. The trend label and prediction score are
              available.
            </p>
          )}
        </Panel>
        <Panel id="risk" title="Risk assessment">
          <p className="analytic-metric">
            <span className="result-tone" data-level={risk.level}>
              {risk.level}
            </span>{" "}
            {risk.score} <span>/ 100</span>
          </p>
          <p>{risk.summary}</p>
          {cite(risk.sources)}
          <ComparisonChart
            title="Risk scores by category"
            scale={[0, 100]}
            rows={riskTypes.map((name) => ({ name, value: risk.breakdown[name].score }))}
          />
          <Lines label="Overall risk drivers" values={risk.drivers} />
          <Lines label="Overall mitigations" values={risk.mitigations} />
          {riskTypes.map((name) => {
            const item = risk.breakdown[name];
            return (
              <details className="result-disclosure" key={name}>
                <summary>
                  {name} risk ·{" "}
                  <span className="result-tone" data-level={item.level}>
                    {item.level} · {item.score} / 100
                  </span>
                </summary>
                <p>{item.summary}</p>
                <Lines label="Drivers" values={item.drivers} />
                <Lines label="Mitigations" values={item.mitigations} />
                {cite(item.sources)}
              </details>
            );
          })}
          <details className="result-disclosure">
            <summary>Scoring method and scenario constraints</summary>
            <p>{analytics?.risk?.method ?? "A scoring method was not supplied."}</p>
            {risk.weighting ? (
              <DataTable
                headers={["Input", "Applied weight", "Reported score"]}
                rows={[
                  [
                    "Rules",
                    percent(risk.weighting.rules),
                    analytics?.risk?.rulesScore ?? "Unavailable",
                  ],
                  [
                    "Model",
                    percent(risk.weighting.model),
                    analytics?.risk?.modelScore ?? "Unavailable",
                  ],
                ]}
              />
            ) : (
              <p>Applied risk weights were not supplied.</p>
            )}
            {analytics?.risk?.constraints?.length ? (
              <ul className="analytic-list">
                {analytics.risk.constraints.map((item, index) => (
                  <li key={index}>
                    <strong>{item.name}</strong>
                    <p>{item.summary}</p>
                    {cite(item.sources)}
                  </li>
                ))}
              </ul>
            ) : (
              <p>No constraint impact assessment was supplied.</p>
            )}
          </details>
        </Panel>
      </div>
      <Panel id="simulation" title="Outcome simulation">
        <p>
          {simulation.metric} · {simulation.horizon} · {unit}
          {simulation.currency && simulation.unit !== unit ? ` / ${simulation.unit}` : ""}
        </p>
        <div className="analytic-grid">
          <div className="analytic-stack">
            <ComparisonChart
              title="Modeled probability by outcome"
              scale={[0, 100]}
              unit="%"
              rows={simulation.cases.map((item) => ({
                name: item.name,
                value: item.probability * 100,
              }))}
            />
            <DataTable
              headers={["Outcome", "Probability", `KPI (${unit})`, "Summary"]}
              rows={simulation.cases.map((item) => [
                item.name,
                percent(item.probability),
                value.format(item.value),
                <>
                  <p>{item.summary}</p>
                  {cite(item.sources)}
                </>,
              ])}
            />
          </div>
          <div className="analytic-stack">
            {sim?.distribution ? (
              <DistributionExplorer
                data={sim.distribution}
                metric={simulation.metric}
                unit={unit}
                horizon={simulation.horizon}
              />
            ) : (
              <p className="analytic-empty">
                Distribution samples or frequency bins were not supplied. The three outcome
                summaries are available.
              </p>
            )}
            {sim?.statistics && (
              <DataTable
                headers={["Reported statistic", unit]}
                rows={Object.entries(sim.statistics).map(([key, item]) => [
                  key,
                  value.format(item),
                ])}
              />
            )}
            {sim?.distribution && sim.method && <p>{sim.method}</p>}
          </div>
        </div>
        {sim?.assumptions?.length ? (
          <details>
            <summary>Inputs applied by the simulation</summary>
            <DataTable
              headers={["Input", "Value", "Origin"]}
              rows={sim.assumptions.map((item) => [
                contextLabel("assumptions", item.name),
                item.value,
                item.origin,
              ])}
            />
          </details>
        ) : (
          <p className="result-footnote">
            No simulation-specific inputs were reported. The scenario snapshot shows the inputs
            saved for this run.
          </p>
        )}
        <p className="result-footnote">
          Modeled probabilities depend on the input assumptions. Displayed values may be rounded.
        </p>
      </Panel>
      <ScenarioSnapshot scenario={result.scenario} />
    </div>
  );
}
