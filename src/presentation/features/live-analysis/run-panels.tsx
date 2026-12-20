"use client";
import { useState } from "react";
import {
  Activity,
  CircleCheck,
  CircleDashed,
  CircleX,
  Clock3,
  Compass,
  Database,
  Landmark,
  Megaphone,
  Boxes,
  RotateCw,
  Waypoints,
} from "lucide-react";
import { roles, stages, type AnalysisSnapshot } from "@/domain/contracts/analysis";

export const stateLabel = {
  queued: "Queued",
  running: "In progress",
  completed: "Completed",
  failed: "Failed",
  cancelled: "Cancelled",
};
const stageLabels = {
  pending: "Pending",
  running: "In progress",
  retrying: "Retrying once",
  completed: "Completed",
  failed: "Failed",
  cancelled: "Cancelled",
};
const agentLabels = {
  waiting: "Waiting",
  analyzing: "Analyzing",
  "initial-ready": "First review ready",
  debating: "In debate",
  revising: "Revising",
  "final-ready": "Final position ready",
  failed: "Failed",
  cancelled: "Cancelled",
};
const statusIcons = {
  pending: CircleDashed,
  running: Activity,
  retrying: RotateCw,
  completed: CircleCheck,
  failed: CircleX,
  cancelled: CircleX,
};
const agentIcons = { ceo: Compass, finance: Landmark, marketing: Megaphone, product: Boxes };

export function Workflow({ run }: { run: AnalysisSnapshot }) {
  const completed = stages.filter(({ id }) => run.stages[id].status === "completed").length;
  return (
    <section className="run-panel run-workflow" aria-labelledby="workflow-heading">
      <div className="run-panel-title">
        <div>
          <h2 id="workflow-heading">Workflow</h2>
        </div>
        <span className="run-tag">{completed} / 7</span>
      </div>
      <ol className="run-timeline">
        {stages.map(({ id, label, detail }) => {
          const status = run.stages[id].status;
          const Icon = statusIcons[status];
          return (
            <li
              key={id}
              data-stage={status}
              aria-current={
                run.stage === id && (status === "running" || status === "retrying")
                  ? "step"
                  : undefined
              }
            >
              <span className="run-step-icon">
                <Icon size={17} aria-hidden="true" />
              </span>
              <div>
                <details>
                  <summary>{label}</summary>
                  <p>{detail}</p>
                  {run.stages[id].startedAt && (
                    <p>
                      Started{" "}
                      <time dateTime={run.stages[id].startedAt}>
                        {run.stages[id].startedAt?.slice(11, 19)}
                      </time>
                    </p>
                  )}
                  {run.stages[id].finishedAt && (
                    <p>
                      Finished{" "}
                      <time dateTime={run.stages[id].finishedAt}>
                        {run.stages[id].finishedAt?.slice(11, 19)}
                      </time>
                    </p>
                  )}
                </details>
                <p>{stageLabels[status]}</p>
              </div>
            </li>
          );
        })}
      </ol>
    </section>
  );
}

export function AgentNetwork({ run }: { run: AnalysisSnapshot }) {
  const [mesh, setMesh] = useState(true);
  const participating = (id: keyof AnalysisSnapshot["agents"]) =>
    ["analyzing", "debating", "revising"].includes(run.agents[id].status);
  return (
    <section className="run-panel" aria-labelledby="agents-heading">
      <div className="run-panel-title">
        <div>
          <h2 id="agents-heading">Agent Mesh</h2>
          <p>Four specialist perspectives on the same decision</p>
        </div>
        <div className="mesh-switch" role="group" aria-label="Agent view">
          <button aria-pressed={mesh} onClick={() => setMesh(true)}>
            Live Mesh
          </button>
          <button aria-pressed={!mesh} onClick={() => setMesh(false)}>
            Executive
          </button>
        </div>
      </div>
      <div className="run-network" data-mesh={mesh}>
        <svg
          className="run-connections"
          viewBox="0 0 400 240"
          preserveAspectRatio="none"
          aria-hidden="true"
        >
          {roles.map(({ id }, i) => (
            <path
              key={id}
              className={participating(id) ? "run-edge-active" : ""}
              style={{ stroke: `hsl(var(--agent-${id}))` }}
              d={`M ${i % 2 === 0 ? 88 : 312} ${i < 2 ? 58 : 182} C ${i % 2 === 0 ? 88 : 312} 120 ${i % 2 === 0 ? 135 : 265} 120 200 120`}
            />
          ))}
        </svg>
        <div className="run-hub">
          <Waypoints size={23} aria-hidden="true" />
          <span>
            {run.debate.status === "in-progress"
              ? "Debate · Round " + run.debate.round
              : run.debate.consensus
                ? "Consensus"
                : "Coordination"}
          </span>
        </div>
        <ul className="run-agents">
          {roles.map(({ id, name, specialty }) => {
            const Icon = agentIcons[id];
            const agent = run.agents[id];
            return (
              <li
                key={id}
                data-agent={id}
                data-active={participating(id)}
                data-state={agent.status}
              >
                <div className="run-agent-name">
                  <span className="run-agent-icon">
                    <Icon size={17} aria-hidden="true" />
                  </span>
                  <div>
                    <h3>{name}</h3>
                    <p>{specialty}</p>
                  </div>
                </div>
                <span className="run-agent-status">{agentLabels[agent.status]}</span>
                {!mesh && agent.summary && <p className="executive-note">{agent.summary}</p>}
                {((mesh && agent.summary) || Boolean(agent.citations?.length)) && (
                  <details>
                    <summary>Review notes</summary>
                    {mesh && agent.summary && <p>{agent.summary}</p>}
                    {agent.citations?.map((id) => {
                      const source = run.evidence.sources?.find((item) => item.id === id);
                      return (
                        source && (
                          <p key={id}>
                            {source.url ? (
                              <a
                                href={source.url}
                                target="_blank"
                                rel="noreferrer"
                                className="underline"
                              >
                                {source.title}
                              </a>
                            ) : (
                              source.title
                            )}
                          </p>
                        )
                      );
                    })}
                  </details>
                )}
              </li>
            );
          })}
        </ul>
      </div>
    </section>
  );
}

export function EvidenceAndDebate({ run }: { run: AnalysisSnapshot }) {
  const { evidence, debate } = run;
  const debateText = {
    pending: "Waiting for specialist reviews.",
    "not-needed": "Further debate was not needed.",
    "in-progress": `Round ${debate.round} of up to 3.`,
    "early-consensus": `Comparison ended after ${debate.round} ${debate.round === 1 ? "round" : "rounds"}.`,
    "round-limit": "The three-round limit was reached.",
  };
  return (
    <div className="run-support">
      <section className="run-panel">
        <div className="run-panel-title">
          <h2>Market evidence</h2>
          <Database className="text-primary" size={20} aria-hidden="true" />
        </div>
        {evidence.status === "pending" ? (
          <p>Evidence availability is being checked.</p>
        ) : evidence.status === "failed" ? (
          <p role="alert">Market research could not retrieve evidence.</p>
        ) : (
          <>
            <dl className="run-evidence-counts">
              <div>
                <dt>Relevant chunks</dt>
                <dd>{evidence.chunks ?? "Unavailable"}</dd>
              </div>
              <div>
                <dt>Unique sources</dt>
                <dd>{evidence.uniqueSources ?? "Unavailable"}</dd>
              </div>
            </dl>
            {evidence.status === "limited" && (
              <p className="run-limited">
                Limited evidence. The run can continue, with confidence capped at 0.6.
              </p>
            )}
            {evidence.freshAsOf && <p>Evidence current as of {evidence.freshAsOf}.</p>}
            {Boolean(evidence.sources?.length) && (
              <details>
                <summary>Sources available</summary>
                <ul>
                  {evidence.sources?.map((source) => (
                    <li key={source.id}>
                      {source.url ? (
                        <a href={source.url} target="_blank" rel="noreferrer" className="underline">
                          {source.title}
                        </a>
                      ) : (
                        source.title
                      )}{" "}
                      · {source.publisher}
                      {source.publishedAt && ` · ${source.publishedAt}`}
                    </li>
                  ))}
                </ul>
              </details>
            )}
          </>
        )}
      </section>
      <section className="run-panel">
        <div className="run-panel-title">
          <h2>Debate and consensus</h2>
          <Waypoints className="text-primary" size={20} aria-hidden="true" />
        </div>
        <p>{debateText[debate.status]}</p>
        {debate.contradictions !== undefined && (
          <p>
            {debate.contradictions} {debate.contradictions === 1 ? "difference" : "differences"}{" "}
            remaining.
          </p>
        )}
        {Boolean(debate.participants?.length) && (
          <p>
            {roles
              .filter((role) => debate.participants?.includes(role.id))
              .map((role) => role.name)
              .join(", ")}
          </p>
        )}
        {debate.consensus && <p>{debate.consensus.summary}</p>}
        {Boolean(debate.disagreements?.length) && (
          <details>
            <summary>Differences in position</summary>
            <ul>
              {debate.disagreements?.map((item) => (
                <li key={item.topic} data-difference={item.status}>
                  <strong>{item.topic}</strong> · {item.status === "open" ? "Open" : "Resolved"}
                  {item.perspectives.map((position) => (
                    <p key={position.role}>
                      {roles.find((role) => role.id === position.role)?.name} · {position.summary}
                    </p>
                  ))}
                </li>
              ))}
            </ul>
          </details>
        )}
        {debate.consensus?.agreement !== undefined && (
          <p>Agent agreement {Math.round(debate.consensus.agreement * 100)}%</p>
        )}
        {debate.consensus?.weights && (
          <details>
            <summary>Agent weights</summary>
            <ul>
              {roles.map((role) => {
                const weight = debate.consensus?.weights?.[role.id];
                return weight === undefined ? null : (
                  <li key={role.id}>
                    {role.name} · {Math.round(weight * 100)}%
                  </li>
                );
              })}
            </ul>
          </details>
        )}
        {Boolean(debate.rounds?.length) && (
          <details>
            <summary>Round notes</summary>
            <ol>
              {debate.rounds?.map((item) => (
                <li key={item.round}>
                  Round {item.round} · {item.summary}
                </li>
              ))}
            </ol>
          </details>
        )}
      </section>
    </div>
  );
}

export function RunActivity({ run }: { run: AnalysisSnapshot }) {
  return (
    <section className="run-panel">
      <div className="run-panel-title">
        <div>
          <h2>Activity</h2>
          <p>Latest confirmed updates</p>
        </div>
        <Clock3 className="text-primary" size={20} aria-hidden="true" />
      </div>
      {run.activity.length ? (
        <ol className="run-activity" aria-label="Analysis updates">
          {run.activity.map((item) => (
            <li key={item.sequence}>
              <time dateTime={item.at}>{item.at.slice(11, 19)} UTC</time>
              <p>{item.summary}</p>
            </li>
          ))}
        </ol>
      ) : (
        <p>Waiting for the first update.</p>
      )}
    </section>
  );
}
