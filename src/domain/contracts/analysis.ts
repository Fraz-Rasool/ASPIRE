import { z } from "zod";
import type { ScenarioInput } from "@/domain/schemas/scenario";
import type { ResultRead } from "./result";
import type { HistoryRun } from "./history";

export const stages = [
  {
    id: "retrieval",
    label: "Market research",
    detail: "Find relevant evidence in the market knowledge base.",
  },
  {
    id: "agents",
    label: "Specialist analysis",
    detail: "Review the decision from four perspectives in parallel.",
  },
  {
    id: "debate",
    label: "Debate and consensus",
    detail: "Compare positions and combine findings.",
  },
  {
    id: "outlook",
    label: "Market outlook and risk",
    detail: "Assess the market direction and business risks.",
  },
  { id: "simulation", label: "Outcome simulation", detail: "Explore possible business outcomes." },
  {
    id: "confidence",
    label: "Confidence assessment",
    detail: "Assess how well the evidence supports the decision.",
  },
  {
    id: "recommendation",
    label: "Recommendation",
    detail: "Prepare and save the decision summary.",
  },
] as const;

export const roles = [
  { id: "ceo", name: "CEO Agent", specialty: "Business strategy" },
  { id: "finance", name: "Finance Agent", specialty: "Financial feasibility" },
  { id: "marketing", name: "Marketing Agent", specialty: "Market demand" },
  { id: "product", name: "Product Agent", specialty: "Product and execution" },
] as const;
export const stageId = z.enum(stages.map((stage) => stage.id));
export const roleId = z.enum(roles.map((role) => role.id));
export const runIdSchema = z.uuid();
export const resultFixtures = {
  "analytics-capped": "Analytics confidence cap applied",
  "analytics-two-rounds": "Two debate rounds",
  "analytics-samples": "Raw simulation samples with negative outcomes",
  "analytics-zero": "No relevant market evidence",
  "analytics-invalid": "Invalid optional analytical evidence",
  "analytics-component": "Unreported confidence component",
  "result-stable": "Stable market and low risk",
  "result-declining": "Declining market",
  "result-high-risk": "Uncertain market and high risk",
  "result-long": "Long recommendation and evidence titles",
  "result-confidence": "Missing confidence",
  "result-explanation": "Missing explanation",
  "result-cap": "Invalid limited-evidence confidence",
  "result-probabilities": "Invalid simulation probabilities",
  "result-agent": "Missing specialist output",
  "result-delayed": "Result still saving",
  "result-missing": "Missing result",
  "result-unavailable": "Result service unavailable",
} as const;
export const fixtureIds = [
  "standard",
  "no-debate",
  "three-rounds",
  "limited",
  "retry",
  "failed",
  "reconnect",
  ...(Object.keys(resultFixtures) as (keyof typeof resultFixtures)[]),
] as const;
export type FixtureId = (typeof fixtureIds)[number];

const timestamp = z.iso.datetime();
const status = z.enum(["queued", "running", "completed", "failed", "cancelled"]);
const stageStatus = z.enum(["pending", "running", "retrying", "completed", "failed", "cancelled"]);
const source = z.object({
  id: z.string().max(100),
  title: z.string().max(200),
  publisher: z.string().max(120),
  url: z
    .url({ protocol: /^https$/ })
    .refine((value) => {
      const url = new URL(value);
      return !url.username && !url.password;
    })
    .optional(),
  publishedAt: z.iso.date().optional(),
});
const agent = z.object({
  status: z.enum([
    "waiting",
    "analyzing",
    "initial-ready",
    "debating",
    "revising",
    "final-ready",
    "failed",
    "cancelled",
  ]),
  summary: z.string().max(500).optional(),
  citations: z.array(z.string().max(100)).max(12).optional(),
});
const round = z.object({ round: z.number().int().min(1).max(3), summary: z.string().max(500) });
const debate = z.object({
  status: z.enum(["pending", "not-needed", "in-progress", "early-consensus", "round-limit"]),
  round: z.number().int().min(0).max(3),
  contradictions: z.number().int().nonnegative().optional(),
  participants: z.array(roleId).max(4).optional(),
  rounds: z.array(round).max(3).optional(),
  disagreements: z
    .array(
      z.object({
        topic: z.string().max(140),
        status: z.enum(["open", "resolved"]),
        perspectives: z
          .array(z.object({ role: roleId, summary: z.string().max(400) }))
          .min(2)
          .max(4),
      }),
    )
    .max(8)
    .optional(),
  consensus: z
    .object({
      summary: z.string().max(500),
      agreement: z.number().min(0).max(1).optional(),
      weights: z.partialRecord(roleId, z.number().min(0).max(1)).optional(),
    })
    .optional(),
});
export const analysisSnapshotSchema = z
  .object({
    runId: runIdSchema,
    scenarioId: z.uuid(),
    title: z.string().max(140),
    source: z.enum(["demo", "backend"]),
    fixture: z.literal(true).optional(),
    revision: z.number().int().nonnegative(),
    status,
    createdAt: timestamp,
    startedAt: timestamp.optional(),
    finishedAt: timestamp.optional(),
    stage: stageId.optional(),
    stages: z.record(
      stageId,
      z.object({
        status: stageStatus,
        retry: z.literal(1).optional(),
        startedAt: timestamp.optional(),
        finishedAt: timestamp.optional(),
      }),
    ),
    agents: z.record(roleId, agent),
    evidence: z.object({
      status: z.enum(["pending", "available", "limited", "failed"]),
      chunks: z.number().int().nonnegative().optional(),
      uniqueSources: z.number().int().nonnegative().optional(),
      freshAsOf: z.iso.date().optional(),
      sources: z.array(source).max(12).optional(),
    }),
    debate,
    activity: z
      .array(
        z.object({
          sequence: z.number().int().positive(),
          at: timestamp,
          summary: z.string().max(300),
        }),
      )
      .max(30),
    failure: z.enum(["stage", "provider", "quota"]).optional(),
    cancellationSupported: z.boolean(),
    result: z
      .object({
        reference: z.string().min(1).max(128),
        limitedEvidence: z.boolean(),
        confidence: z.number().min(0).max(1).optional(),
      })
      .optional(),
  })
  .superRefine((run, context) => {
    const limited = run.evidence.chunks !== undefined && run.evidence.chunks < 3;
    const inconsistent =
      (limited && run.evidence.status === "available") ||
      (run.evidence.status === "limited" && run.evidence.chunks !== undefined && !limited) ||
      (run.result &&
        (run.status !== "completed" ||
          (run.evidence.status === "limited" && !run.result.limitedEvidence) ||
          (run.result.limitedEvidence && (run.result.confidence ?? 0) > 0.6)));
    const stageIndex = stages.findIndex((item) => item.id === run.stage);
    const orderInvalid =
      (stageIndex >= 0 &&
        stages.slice(0, stageIndex).some(({ id }) => run.stages[id].status !== "completed")) ||
      (run.status === "completed" &&
        stages.some(({ id }) => run.stages[id].status !== "completed"));
    if (inconsistent || orderInvalid)
      context.addIssue({ code: "custom", message: "Inconsistent evidence or result state" });
  });

export type AnalysisSnapshot = z.infer<typeof analysisSnapshotSchema>;
export const analysisEventSchema = z.object({
  version: z.literal(1),
  type: z.literal("snapshot"),
  snapshot: analysisSnapshotSchema,
});
export type RunLink = Pick<
  AnalysisSnapshot,
  | "runId"
  | "scenarioId"
  | "title"
  | "status"
  | "createdAt"
  | "finishedAt"
  | "result"
  | "failure"
  | "fixture"
>;
export type AnalysisStartResult = { runId: string; existing?: boolean } | { code: "unavailable" };

export interface AnalysisRepository {
  start(input: {
    scenarioId: string;
    title: string;
    fixture: FixtureId;
    requestKey?: string;
    scenario?: ScenarioInput;
  }): Promise<AnalysisStartResult>;
  get(id: string): Promise<AnalysisSnapshot | undefined>;
  list(): Promise<RunLink[]>;
  cancel(id: string): Promise<AnalysisSnapshot | undefined>;
  getResult(id: string): Promise<ResultRead>;
  history(): Promise<HistoryRun[]>;
}

export function isActiveRun(run: Pick<AnalysisSnapshot, "status">) {
  return run.status === "queued" || run.status === "running";
}

export function isSettled(run: AnalysisSnapshot) {
  return !isActiveRun(run) && (run.status !== "completed" || Boolean(run.result));
}

export function applySnapshot(current: AnalysisSnapshot, next: AnalysisSnapshot) {
  if (
    current.runId !== next.runId ||
    current.scenarioId !== next.scenarioId ||
    current.source !== next.source ||
    next.revision <= current.revision ||
    isSettled(current)
  )
    return current;
  if (current.status === "completed" && next.status !== "completed") return current;
  if (
    stages.some(
      ({ id }) =>
        current.stages[id].status === "completed" && next.stages[id].status !== "completed",
    )
  )
    return current;
  return next;
}

export function failureMessage(code: AnalysisSnapshot["failure"]) {
  return code === "quota"
    ? "The analysis service reached its usage limit. Try again later."
    : code === "provider"
      ? "The analysis service is temporarily unavailable."
      : "An analysis stage could not finish after one retry. Your scenario is still saved.";
}
