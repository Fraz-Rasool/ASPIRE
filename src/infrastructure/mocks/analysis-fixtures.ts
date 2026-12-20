import { stages, roles, type AnalysisSnapshot, type FixtureId } from "@/domain/contracts/analysis";
import type { ScenarioInput } from "@/domain/schemas/scenario";

type Stage = AnalysisSnapshot["stage"];
type Patch = Partial<Omit<AnalysisSnapshot, "stages" | "agents">> & {
  stages?: Partial<AnalysisSnapshot["stages"]>;
  agents?: Partial<AnalysisSnapshot["agents"]>;
};
type Frame = { at: number; summary: string; patch: Patch };

export type DemoRun = {
  runId: string;
  scenarioId: string;
  title: string;
  fixture: FixtureId;
  created: number;
  cancelled?: number;
  scenario?: ScenarioInput;
  completedResult?: Extract<import("@/domain/contracts/result").ResultRead, { status: "ready" }>;
  historySummary?: import("@/domain/contracts/history").HistoryRun;
};

const agentRoles = roles.map(({ id }) => id);
const time = (value: number) => new Date(value).toISOString();
const allAgents = (status: AnalysisSnapshot["agents"]["ceo"]["status"]) =>
  Object.fromEntries(agentRoles.map((id) => [id, { status }])) as AnalysisSnapshot["agents"];

function frames(fixture: FixtureId): Frame[] {
  const events: Frame[] = [];
  const add = (at: number, summary: string, patch: Patch) => events.push({ at, summary, patch });
  const begin = (at: number, stage: NonNullable<Stage>, summary: string, extra: Patch = {}) => {
    const previous = stages[stages.findIndex((item) => item.id === stage) - 1]?.id;
    add(at, summary, {
      ...extra,
      stage,
      stages: {
        ...(previous && { [previous]: { status: "completed" } }),
        [stage]: { status: "running" },
      },
    });
  };

  begin(600, "retrieval", "Market research started.", { status: "running" });
  if (fixture === "retry" || fixture === "failed") {
    add(2400, "Market research is retrying once.", {
      stages: { retrieval: { status: "retrying", retry: 1 } },
    });
    if (fixture === "failed") {
      add(5200, "Market research could not finish after a retry.", {
        status: "failed",
        failure: "stage",
        evidence: { status: "failed" },
        stages: { retrieval: { status: "failed", retry: 1 } },
      });
      return events;
    }
  }
  const zeroEvidence = fixture === "analytics-zero";
  const limited =
    zeroEvidence ||
    fixture === "limited" ||
    fixture === "result-cap" ||
    fixture === "analytics-capped";
  begin(4300, "agents", "Evidence checked. Four specialists are reviewing the decision.", {
    evidence: {
      status: limited ? "limited" : "available",
      chunks: zeroEvidence ? 0 : limited ? 2 : 5,
      uniqueSources: zeroEvidence ? 0 : limited ? 1 : 3,
    },
    agents: allAgents("analyzing"),
  });
  agentRoles.forEach((id, index) =>
    add(5700 + index * 900, `${roles[index].name} finished its first review.`, {
      agents: {
        [id]: {
          status: "initial-ready",
          summary: [
            "Compare the options against the business objective.",
            "Review the costs and budget assumptions.",
            "Check how customer demand could affect the decision.",
            "Check capacity and delivery constraints.",
          ][index],
        },
      },
    }),
  );
  const noDebate = fixture === "no-debate";
  const maxRounds =
    fixture === "three-rounds" || fixture === "result-high-risk"
      ? 3
      : fixture === "analytics-two-rounds"
        ? 2
        : 1;
  begin(
    9500,
    "debate",
    noDebate ? "No further debate was needed." : "The specialists are comparing their positions.",
    {
      debate: noDebate
        ? { status: "not-needed", round: 0, contradictions: 0 }
        : { status: "in-progress", round: 1, contradictions: 1, participants: agentRoles },
      agents: allAgents(noDebate ? "final-ready" : "debating"),
    },
  );
  const summaries: NonNullable<AnalysisSnapshot["debate"]["rounds"]> = [];
  for (let round = 1; !noDebate && round <= maxRounds; round++) {
    if (round > 1)
      add(9500 + (round - 1) * 2000, `Debate round ${round} started.`, {
        debate: {
          status: "in-progress",
          round,
          contradictions: 1,
          participants: agentRoles,
          rounds: [...summaries],
        },
      });
    summaries.push({
      round,
      summary: "The specialists compared the demand and budget assumptions.",
    });
    add(10500 + (round - 1) * 2000, `Debate round ${round} reviewed.`, {
      debate: {
        status: "in-progress",
        round,
        contradictions: 1,
        participants: agentRoles,
        rounds: [...summaries],
      },
      agents: { finance: { status: "revising", summary: "Rechecking the budget assumptions." } },
    });
  }
  const last = noDebate ? 0 : maxRounds;
  const tail = 10800 + last * 2000 + (fixture === "reconnect" ? 6000 : 0);
  begin(tail, "outlook", "The market outlook and risks are being assessed.", {
    agents: allAgents("final-ready"),
    debate: {
      status: noDebate ? "not-needed" : maxRounds === 3 ? "round-limit" : "early-consensus",
      round: last,
      contradictions: maxRounds === 3 && !noDebate ? 1 : 0,
      rounds: summaries,
      consensus: {
        summary:
          maxRounds === 3 && !noDebate
            ? "The review combined the available perspectives. A budget disagreement remains."
            : "The review combined the four specialist perspectives.",
      },
    },
  });
  begin(tail + 2200, "simulation", "The run is exploring possible outcomes.");
  begin(tail + 4200, "confidence", "The run is assessing confidence in the recommendation.");
  begin(tail + 6000, "recommendation", "The decision summary is being prepared.");
  add(tail + 8000, "The demo analysis finished.", {
    status: "completed",
    stages: { recommendation: { status: "completed" } },
    result: { reference: "ready", limitedEvidence: limited },
  });
  return events;
}

export function demoSnapshot(run: DemoRun, now: number): AnalysisSnapshot {
  const snapshot: AnalysisSnapshot = {
    runId: run.runId,
    scenarioId: run.scenarioId,
    title: run.title,
    source: "demo",
    revision: 0,
    status: "queued",
    createdAt: time(run.created),
    stages: Object.fromEntries(
      stages.map(({ id }) => [id, { status: "pending" }]),
    ) as AnalysisSnapshot["stages"],
    agents: allAgents("waiting"),
    evidence: { status: "pending" },
    debate: { status: "pending", round: 0 },
    activity: [],
    cancellationSupported: true,
  };
  const through = Math.min(now, run.cancelled ?? now);
  for (const { at, summary, patch } of frames(run.fixture)) {
    if (run.created + at > through) break;
    const { stages: nextStages, agents: nextAgents, ...rest } = patch;
    Object.assign(snapshot, rest);
    Object.assign(snapshot.stages, nextStages);
    for (const id of agentRoles) {
      if (nextAgents?.[id]) snapshot.agents[id] = { ...snapshot.agents[id], ...nextAgents[id] };
    }
    snapshot.startedAt ??= time(run.created + at);
    snapshot.activity.unshift({
      sequence: ++snapshot.revision,
      at: time(run.created + at),
      summary,
    });
    if (snapshot.status === "failed" || snapshot.status === "completed")
      snapshot.finishedAt = time(run.created + at);
  }
  if (snapshot.result) snapshot.result = { ...snapshot.result, reference: run.runId };
  if (run.cancelled !== undefined && !snapshot.finishedAt) {
    snapshot.status = "cancelled";
    snapshot.finishedAt = time(run.cancelled);
    snapshot.activity.unshift({
      sequence: ++snapshot.revision,
      at: snapshot.finishedAt,
      summary: "Cancellation confirmed. Your scenario is still saved.",
    });
    for (const id of stages.map((item) => item.id)) {
      if (snapshot.stages[id].status !== "completed") snapshot.stages[id] = { status: "cancelled" };
    }
    for (const id of agentRoles) {
      if (snapshot.agents[id].status !== "final-ready")
        snapshot.agents[id] = { status: "cancelled" };
    }
  }
  return snapshot;
}
