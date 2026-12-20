import { OutcomeBar } from "@/presentation/components/shared/outcome-chart";
import Link from "next/link";
import { ArrowDownRight, ArrowRight, ArrowUpRight, CircleHelp } from "lucide-react";
import type { ReactNode } from "react";
import { roles } from "@/domain/contracts/analysis";
import { riskTypes, type AnalysisResult } from "@/domain/contracts/result";
import { contextLabel, displayContextValue } from "@/domain/schemas/scenario-catalogue";

const percentFormat = new Intl.NumberFormat("en", { style: "percent", maximumFractionDigits: 2 });
const scoreFormat = new Intl.NumberFormat("en", { maximumFractionDigits: 12 });
export const percent = (value: number) => percentFormat.format(value);
const number = (value: number) => scoreFormat.format(value);
const trendIcons = {
  Growing: ArrowUpRight,
  Stable: ArrowRight,
  Declining: ArrowDownRight,
  Uncertain: CircleHelp,
};

export function SourceLinks({
  refs,
  sources,
  runId,
}: {
  refs?: string[];
  runId: string;
  sources: AnalysisResult["evidence"]["sources"];
}) {
  if (!refs?.length) return null;
  return (
    <ul className="result-source-links" aria-label="Supporting sources">
      {sources
        .filter(({ id }) => refs.includes(id))
        .map(({ id, title }) => (
          <li key={id}>
            <Link prefetch={false} href={`/runs/${runId}/results/market-intel#evidence-${id}`}>
              {title}
            </Link>
          </li>
        ))}
    </ul>
  );
}

export function Lines({ label, values }: { label: string; values?: string[] }) {
  if (!values?.length) return null;
  return (
    <div className="result-lines">
      <p className="font-semibold">{label}</p>
      <ul className="list-disc space-y-1 pl-5">
        {values.map((value, index) => (
          <li key={index}>{value}</li>
        ))}
      </ul>
    </div>
  );
}

function Meter({ value, label, level }: { value: number; label: string; level?: string }) {
  return (
    <div
      className="result-meter"
      role="meter"
      aria-label={label}
      aria-valuemin={0}
      aria-valuemax={100}
      aria-valuenow={value}
    >
      <span data-level={level} style={{ width: `${value}%` }} />
    </div>
  );
}

export function Headline({ result }: { result: AnalysisResult }) {
  const Icon = trendIcons[result.trend.label];
  const { recommendation, reasoning, confidence, trend, risk, evidence } = result;
  return (
    <section className="result-headline" aria-label="Decision at a glance">
      <div className="result-decision">
        <h2 className="result-kicker">Final recommendation</h2>
        <p className="result-decision-text">{recommendation.decision}</p>
        <p className="result-decision-why">{reasoning.summary}</p>
        <Link className="result-inline" href={`/runs/${result.runId}/results/confidence`}>
          Why this recommendation? <ArrowDownRight size={15} aria-hidden="true" />
        </Link>
        {evidence.limited && (
          <p className="result-limited">
            <strong>Limited evidence</strong> · Fewer than three relevant chunks supported this run.
            Confidence is capped at 60%.
          </p>
        )}
      </div>
      <div className="result-metrics">
        <article className="result-metric result-confidence" aria-labelledby="headline-confidence">
          <div>
            <h2 id="headline-confidence">Decision confidence</h2>
            <p className="result-value">{percent(confidence.score)}</p>
            <p>
              {evidence.limited
                ? "Limited by available evidence"
                : "Assessment of the recommendation"}
            </p>
          </div>
          <svg className="result-gauge" viewBox="0 0 42 42" aria-hidden="true">
            <circle cx="21" cy="21" r="17" fill="none" strokeWidth="3.5" />
            <circle
              cx="21"
              cy="21"
              r="17"
              fill="none"
              strokeWidth="3.5"
              pathLength="100"
              strokeDasharray={`${confidence.score * 100} 100`}
              strokeLinecap={confidence.score === 0 ? "butt" : "round"}
              transform="rotate(-90 21 21)"
            />
          </svg>
        </article>
        <article className="result-metric" aria-labelledby="headline-trend">
          <h2 id="headline-trend">Market trend</h2>
          <p className="result-value">
            <Icon size={20} aria-hidden="true" /> {trend.label}
          </p>
          <p>Trend score {number(trend.score)} / 1</p>
        </article>
        <article className="result-metric" aria-labelledby="headline-risk">
          <h2 id="headline-risk">Overall risk</h2>
          <p className="result-value">
            <span className="result-tone" data-level={risk.level}>
              {risk.level}
            </span>
            <span className="result-scale">{number(risk.score)} / 100</span>
          </p>
          <Meter value={risk.score} label="Overall risk score" level={risk.level} />
        </article>
      </div>
    </section>
  );
}

export function Panel({
  id,
  title,
  children,
}: {
  id?: string;
  title: string;
  children: ReactNode;
}) {
  return (
    <section id={id} className="result-panel">
      <h2>{title}</h2>
      {children}
    </section>
  );
}

export function RiskAndOutcomes({ result }: { result: AnalysisResult }) {
  const { risk, trend, simulation, evidence } = result;
  return (
    <div id="results" className="result-support">
      <Panel title="Risk profile">
        <p>{risk.summary}</p>
        <Lines label="Key drivers" values={risk.drivers} />
        <Lines label="Mitigations" values={risk.mitigations} />
        <SourceLinks runId={result.runId} refs={risk.sources} sources={evidence.sources} />
        {risk.weighting && (
          <p>
            Risk weights · Rules {percent(risk.weighting.rules)} · Model{" "}
            {percent(risk.weighting.model)}
          </p>
        )}
        <ul className="result-breakdown">
          {riskTypes.map((kind) => {
            const item = risk.breakdown[kind];
            return (
              <li key={kind}>
                <details>
                  <summary>
                    <strong>{kind} risk</strong>
                    <span className="result-tone" data-level={item.level}>
                      {item.level} · {number(item.score)} / 100
                    </span>
                  </summary>
                  <p>{item.summary}</p>
                  <Lines label="Drivers" values={item.drivers} />
                  <Lines label="Mitigations" values={item.mitigations} />
                  <SourceLinks
                    runId={result.runId}
                    refs={item.sources}
                    sources={evidence.sources}
                  />
                </details>
                <Meter value={item.score} label={`${kind} risk score`} level={item.level} />
              </li>
            );
          })}
        </ul>
      </Panel>
      <Panel title="Outcome simulation">
        <p>
          {simulation.metric} · {simulation.horizon}
        </p>
        <ul className="result-outcomes">
          {simulation.cases.map((item) => (
            <li key={item.name}>
              <div>
                <h3>{item.name}</h3>
                <span>{percent(item.probability)} modeled probability</span>
              </div>
              <p className="result-outcome-value">
                <span>
                  {number(item.value)} {simulation.currency ?? simulation.unit}
                </span>
                <OutcomeBar cases={simulation.cases} item={item} />
              </p>
              {simulation.currency && simulation.unit !== simulation.currency && (
                <p>{simulation.unit}</p>
              )}
              <Meter value={item.probability * 100} label={`${item.name} probability`} />
              <p>{item.summary}</p>
              <SourceLinks runId={result.runId} refs={item.sources} sources={evidence.sources} />
            </li>
          ))}
        </ul>
        <p className="result-footnote">
          Modeled outcomes depend on the scenario assumptions. Displayed probabilities are rounded.
        </p>
      </Panel>
      <Panel title="Market outlook">
        <p>
          <strong>{trend.label}</strong> · Trend score {number(trend.score)} / 1
        </p>
        <p>{trend.summary}</p>
        <SourceLinks runId={result.runId} refs={trend.sources} sources={evidence.sources} />
      </Panel>
    </div>
  );
}

export function AgentAndEvidence({ result }: { result: AnalysisResult }) {
  const { agents, consensus, evidence } = result;
  return (
    <div className="result-support">
      <Panel id="agents" title="Specialist perspectives">
        <div className="result-agent-grid">
          {roles.map(({ id, name, specialty }) => {
            const item = agents.find(({ role }) => role === id)!;
            return (
              <article key={id} className="result-agent" data-agent={id}>
                <h3>{name}</h3>
                <p className="result-footnote">{specialty}</p>
                <p>{item.summary}</p>
                <Lines label="Concern" values={item.concern ? [item.concern] : undefined} />
                {item.initial && (
                  <details>
                    <summary>Initial position</summary>
                    <p>{item.initial}</p>
                  </details>
                )}
                <SourceLinks runId={result.runId} refs={item.sources} sources={evidence.sources} />
              </article>
            );
          })}
        </div>
        <div className="result-consensus">
          <h3>Consensus and agreement</h3>
          <p>
            {consensus.participants.length} specialists · {consensus.rounds} debate{" "}
            {consensus.rounds === 1 ? "round" : "rounds"}
          </p>
          {consensus.agreement !== undefined && (
            <p>
              <strong>{percent(consensus.agreement)} agreement</strong>
            </p>
          )}
          <p>{consensus.summary}</p>
          <Lines label="Unresolved disagreements" values={consensus.disagreements} />
          <SourceLinks runId={result.runId} refs={consensus.sources} sources={evidence.sources} />
        </div>
      </Panel>
      <Panel id="market-intel" title="Market evidence">
        <dl className="result-evidence-count">
          <div>
            <dt>Relevant chunks</dt>
            <dd>{evidence.chunks ?? "Unavailable"}</dd>
          </div>
          <div>
            <dt>Unique sources</dt>
            <dd>{evidence.uniqueSources ?? "Unavailable"}</dd>
          </div>
          {evidence.citedClaims !== undefined && (
            <div>
              <dt>Cited claims</dt>
              <dd>{evidence.citedClaims}</dd>
            </div>
          )}
        </dl>
        {(result.source === "demo" || result.fixture) && (
          <p>Source previews are synthetic sample material.</p>
        )}
        {evidence.sources.length ? (
          <ul className="result-evidence">
            {evidence.sources.map((item, index) => (
              <li key={item.id} id={`evidence-${item.id}`}>
                <details open={index < 3 ? true : undefined}>
                  <summary>{item.title}</summary>
                  {item.excerpt && <p>{item.excerpt}</p>}
                  {item.relevance !== undefined && <p>Relevance {number(item.relevance)} / 1</p>}
                  {item.publicationDate && (
                    <p>
                      Published <time>{item.publicationDate}</time>
                    </p>
                  )}
                  {item.collectedDate && (
                    <p>
                      Collected <time>{item.collectedDate}</time>
                    </p>
                  )}
                  {item.url && (
                    <a href={item.url} className="result-inline">
                      Open source <ArrowUpRight size={15} aria-hidden="true" />
                    </a>
                  )}
                </details>
              </li>
            ))}
          </ul>
        ) : (
          <p>No source previews are available for this run.</p>
        )}
      </Panel>
    </div>
  );
}

const components = {
  agreement: "Agent agreement",
  evidence: "Evidence quality",
  recommendation: "Recommendation quality",
} as const;
export function Explanation({ result }: { result: AnalysisResult }) {
  return (
    <Panel id="confidence" title="Confidence and explanation">
      <p>{result.confidence.summary}</p>
      {result.confidence.components && (
        <ul className="result-components">
          {(Object.keys(components) as (keyof typeof components)[]).map((key) => {
            const item = result.confidence.components?.[key];
            return (
              item && (
                <li key={key}>
                  <p>
                    <strong>{components[key]}</strong> · {percent(item.score)}
                  </p>
                  <Meter value={item.score * 100} label={components[key]} />
                  {item.weight !== undefined && <p>Weight {percent(item.weight)}</p>}
                  {item.contribution !== undefined && (
                    <p>Weighted contribution {percent(item.contribution)}</p>
                  )}
                </li>
              )
            );
          })}
        </ul>
      )}
      <details className="result-disclosure">
        <summary>Read the full recommendation and reasoning</summary>
        <p className="font-semibold">{result.recommendation.decision}</p>
        <p>{result.recommendation.summary}</p>
        <Lines label="Conditions" values={result.recommendation.conditions} />
        <Lines label="Suggested next steps" values={result.recommendation.nextSteps} />
        <SourceLinks
          runId={result.runId}
          refs={result.recommendation.sources}
          sources={result.evidence.sources}
        />
        <ol className="result-reasoning">
          {result.reasoning.steps.map(({ topic, summary, sources }, index) => (
            <li key={index}>
              <h3>{topic}</h3>
              <p>{summary}</p>
              <SourceLinks runId={result.runId} refs={sources} sources={result.evidence.sources} />
            </li>
          ))}
        </ol>
      </details>
    </Panel>
  );
}

export function ScenarioSnapshot({ scenario }: { scenario: AnalysisResult["scenario"] }) {
  return (
    <details className="result-panel result-context">
      <summary>Scenario at the time of analysis</summary>
      {scenario ? (
        <>
          <p className="whitespace-pre-wrap">{scenario.description}</p>
          <div className="result-context-grid">
            {(["assumptions", "constraints"] as const).map((key) => (
              <div key={key}>
                <h3 className="capitalize">{key}</h3>
                {scenario[key].length ? (
                  <dl>
                    {scenario[key].map(({ kind, value }, index) => (
                      <div key={index}>
                        <dt>{contextLabel(key, kind)}</dt>
                        <dd>{displayContextValue(key, kind, value)}</dd>
                      </div>
                    ))}
                  </dl>
                ) : (
                  <p>None recorded.</p>
                )}
              </div>
            ))}
          </div>
        </>
      ) : (
        <p>The analysis did not provide a saved scenario snapshot.</p>
      )}
    </details>
  );
}
