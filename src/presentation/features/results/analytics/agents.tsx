import { Compass, Landmark, Megaphone, Boxes } from "lucide-react";
import { roles } from "@/domain/contracts/analysis";
import type { AnalysisResult } from "@/domain/contracts/result";
import { Lines, Panel, SourceLinks, percent } from "../result-panels";
import { ComparisonChart } from "./charts";
import { DataTable } from "./table";

export const roleName = Object.fromEntries(roles.map(({ id, name }) => [id, name]));

export function AgentDetail({ result }: { result: AnalysisResult }) {
  const { consensus, agents, evidence, runId } = result;
  const detail = result.analytics?.agents;
  const cite = (refs?: string[]) => (
    <SourceLinks runId={runId} refs={refs} sources={evidence.sources} />
  );
  const stances = roles.map(({ id, name }) => {
    const history = detail?.history.find(({ role }) => role === id);
    return {
      name: name.replace(" Agent", ""),
      initial: history?.initialStance ?? null,
      value: history?.finalStance ?? null,
    };
  });
  return (
    <div className="analytic-stack">
      {result.invalidAnalytics?.includes("agents") && (
        <p role="status" className="result-limited">
          The recorded agent history could not be validated. The specialist summaries are available
          below.
        </p>
      )}
      <div className="analytic-grid">
        <Panel title="Specialist perspectives">
          <div className="result-agent-grid">
            {roles.map(({ id, name, specialty }) => {
              const Icon = {
                ceo: Compass,
                finance: Landmark,
                marketing: Megaphone,
                product: Boxes,
              }[id];
              const agent = agents.find(({ role }) => role === id)!;
              const history = detail?.history.find(({ role }) => role === id);
              return (
                <article key={id} className="result-agent" data-agent={id}>
                  <h3>
                    <Icon aria-hidden="true" size={18} />
                    {name}
                  </h3>
                  <p className="result-footnote">{specialty}</p>
                  <div>
                    <p className="analytic-label">
                      {agent.initial ? "Final position" : "Recorded assessment"}
                    </p>
                    <p>{agent.summary}</p>
                  </div>
                  {agent.concern && (
                    <p>
                      <strong>Concern</strong> · {agent.concern}
                    </p>
                  )}
                  {cite(agent.sources)}
                  <details>
                    <summary>Initial position and revisions</summary>
                    <p>{agent.initial ?? "An initial position was not supplied."}</p>
                    {history?.revisions.length ? (
                      <ol className="analytic-list">
                        {[...history.revisions]
                          .sort((a, b) => a.round - b.round)
                          .map((revision) => (
                            <li key={revision.round}>
                              <strong>Round {revision.round}</strong>
                              {revision.stance !== undefined && (
                                <span> · Stance {revision.stance}</span>
                              )}
                              <p>{revision.summary}</p>
                              {cite(revision.sources)}
                            </li>
                          ))}
                      </ol>
                    ) : (
                      <p>No revisions were supplied.</p>
                    )}
                  </details>
                </article>
              );
            })}
          </div>
        </Panel>
        <Panel title="Weighted consensus">
          <p>{consensus.summary}</p>
          <p>
            {consensus.participants.length} participating specialists · {consensus.rounds} debate
            rounds
          </p>
          {consensus.agreement !== undefined && (
            <p>
              <strong>{percent(consensus.agreement)} agent agreement</strong> · How closely the
              positions align.
            </p>
          )}
          {detail?.fusedStance !== undefined && (
            <p>
              <strong>Fused stance</strong> · {detail.fusedStance} on the −1 to +1 scale
            </p>
          )}
          {consensus.weights ? (
            <DataTable
              headers={["Specialist", "Applied weight"]}
              rows={roles.map(({ id, name }) => [name, percent(consensus.weights![id])])}
            />
          ) : (
            <p>Applied consensus weights were not supplied.</p>
          )}
          <Lines label="Unresolved disagreements" values={consensus.disagreements} />
          {cite(consensus.sources)}
        </Panel>
      </div>
      <div className="analytic-grid">
        <Panel title="Initial and final stance">
          <p>Scores range from −1 for opposition to +1 for support. Zero is neutral.</p>
          {stances.some((row) => row.value !== null || row.initial !== null) ? (
            <ComparisonChart
              title="Specialist stance comparison"
              rows={stances}
              scale={[-1, 1]}
              compare
            />
          ) : (
            <p>Numerical stance scores were not supplied.</p>
          )}
        </Panel>
        <Panel title="Debate timeline">
          {!consensus.rounds ? (
            <p>No debate rounds were recorded.</p>
          ) : detail?.rounds.length ? (
            <ol className="analytic-list">
              {detail.rounds.map((round) => (
                <li key={round.round}>
                  <strong>Round {round.round} of up to 3</strong>
                  <p>{round.summary}</p>
                  {round.agents.length > 0 && (
                    <p className="result-footnote">
                      {round.agents.map((role) => roleName[role]).join(", ")}
                    </p>
                  )}
                  {cite(round.sources)}
                </li>
              ))}
            </ol>
          ) : (
            <p>{consensus.rounds} rounds were recorded. Per-round details are unavailable.</p>
          )}
        </Panel>
      </div>
      <Panel title="Contradictions">
        {detail?.contradictions.length ? (
          detail.contradictions.map((item) => (
            <details key={item.id} className="result-disclosure">
              <summary>
                {item.topic} · {item.resolved ? "Resolved" : "Unresolved"}
              </summary>
              <p>
                Identified in round {item.round}. {item.summary}
              </p>
              <ul className="analytic-list">
                {item.positions.map((position) => (
                  <li key={position.role}>
                    <strong>{roleName[position.role]}</strong>
                    <p>{position.summary}</p>
                    {cite(position.sources)}
                  </li>
                ))}
              </ul>
              {item.resolution && <p>{item.resolution}</p>}
              {cite(item.sources)}
            </details>
          ))
        ) : (
          <p>
            {detail
              ? "No contradictions were recorded."
              : "A contradiction record was not supplied."}
          </p>
        )}
      </Panel>
    </div>
  );
}
