import { z } from "zod";
import { draftScenarioSchema, scenarioId } from "@/domain/schemas/scenario";
import { roleId, roles, runIdSchema, type AnalysisSnapshot } from "./analysis";
import { analyticsSchema, parseAnalytics } from "./analytics";

export const trendLabels = ["Growing", "Stable", "Declining", "Uncertain"] as const;
export const riskTypes = ["Financial", "Market", "Product", "Competitive"] as const;
export const outcomeTypes = ["Pessimistic", "Expected", "Optimistic"] as const;
export const reasoningTopics = [
  "Scenario",
  "Evidence",
  "Agent perspectives",
  "Consensus",
  "Market trend",
  "Business risk",
  "Simulation",
  "Confidence",
  "Recommendation",
] as const;

const text = z.string().trim().min(1).max(15000);
const title = z.string().trim().min(1).max(400);
const id = z.string().regex(/^[a-z0-9][a-z0-9_-]{0,99}$/i);
const refs = z.array(id).max(20).optional();
const points = z.array(text).max(12).optional();
const fraction = z.number().min(0).max(1);
const riskLevel = z.enum(["Low", "Medium", "High"]);
const date = z.iso.date();
const finding = z.object({ summary: text, sources: refs });
const risk = finding.extend({
  score: z.number().min(0).max(100),
  level: riskLevel,
  drivers: points,
  mitigations: points,
});
const component = z.object({
  score: fraction,
  weight: fraction.optional(),
  contribution: fraction.optional(),
});
const link = z
  .string()
  .max(2048)
  .refine((value) => {
    if (!value.startsWith("https://") || !URL.canParse(value)) return false;
    const parsed = new URL(value);
    return !parsed.username && !parsed.password;
  });

const resultSchema = z.object({
  reference: z.string().min(1).max(200),
  runId: runIdSchema,
  scenarioId,
  source: z.enum(["demo", "backend"]),
  fixture: z.literal(true).optional(),
  status: z.literal("completed"),
  completedAt: z.iso.datetime(),
  scenario: draftScenarioSchema.optional(),
  durationSeconds: z.number().nonnegative().optional(),
  recommendation: finding.extend({ decision: text, conditions: points, nextSteps: points }),
  confidence: finding.extend({
    score: fraction,
    components: z
      .object({
        agreement: component.optional(),
        evidence: component.optional(),
        recommendation: component.optional(),
      })
      .optional(),
  }),
  trend: finding.extend({ label: z.enum(trendLabels), score: fraction }),
  risk: risk.extend({
    breakdown: z.record(z.enum(riskTypes), risk),
    weighting: z.object({ rules: fraction, model: fraction }).optional(),
  }),
  simulation: z.object({
    metric: title,
    horizon: title,
    unit: title,
    currency: z
      .string()
      .regex(/^[A-Z]{3}$/)
      .optional(),
    cases: z
      .array(
        finding.extend({
          name: title,
          kind: z.enum(outcomeTypes).or(z.literal("Additional")),
          probability: fraction,
          value: z.number(),
        }),
      )
      .min(3)
      .max(12),
  }),
  agents: z
    .array(finding.extend({ role: roleId, initial: text.optional(), concern: text.optional() }))
    .length(4),
  consensus: finding.extend({
    participants: z.array(roleId).min(1).max(4),
    rounds: z.number().int().min(0).max(3),
    agreement: fraction.optional(),
    disagreements: points,
    weights: z.record(roleId, fraction).optional(),
  }),
  evidence: z.object({
    limited: z.boolean(),
    chunks: z.number().int().nonnegative().optional(),
    uniqueSources: z.number().int().nonnegative().optional(),
    citedClaims: z.number().int().nonnegative().optional(),
    sources: z
      .array(
        z.object({
          id,
          title,
          url: link.optional(),
          publicationDate: date.optional(),
          collectedDate: date.optional(),
          relevance: fraction.optional(),
          excerpt: text.optional(),
        }),
      )
      .max(50),
  }),
  reasoning: z.object({
    summary: text,
    steps: z
      .array(finding.extend({ topic: z.enum(reasoningTopics) }))
      .min(1)
      .max(20),
  }),
  analytics: z.unknown().optional(),
});

export type AnalysisResult = Omit<z.infer<typeof resultSchema>, "analytics"> & {
  analytics?: z.infer<typeof analyticsSchema>;
  invalidAnalytics?: (keyof z.infer<typeof analyticsSchema>)[];
};
export type ResultRead =
  { status: "ready"; data: unknown } | { status: "pending" | "missing" | "unavailable" };

export const probabilityTolerance = 0.000001;
const sumsToOne = (values: number[]) =>
  Math.abs(values.reduce((total, value) => total + value, 0) - 1) <= probabilityTolerance;

export function validateResult(
  input: unknown,
  run: AnalysisSnapshot,
): { ok: true; result: AnalysisResult } | { ok: false; message: string } {
  const parsed = resultSchema.safeParse(input);
  if (!parsed.success) {
    const section = parsed.error.issues[0]?.path[0];
    return {
      ok: false,
      message:
        section === "confidence" || section === "reasoning" || section === "recommendation"
          ? "A complete recommendation, valid confidence score and readable explanation are required."
          : "The result is missing required information or contains an invalid value.",
    };
  }
  const result = parsed.data;
  const fail = (message: string) => ({ ok: false as const, message });
  if (
    run.status !== "completed" ||
    !run.finishedAt ||
    result.completedAt !== run.finishedAt ||
    result.runId !== run.runId ||
    result.scenarioId !== run.scenarioId ||
    result.source !== run.source ||
    result.reference !== run.result?.reference
  )
    return fail("The result does not match the saved run.");
  const { evidence, confidence, risk, simulation, agents, consensus } = result;
  if (
    evidence.limited !== run.result.limitedEvidence ||
    (evidence.chunks !== undefined && evidence.limited !== evidence.chunks < 3) ||
    (run.evidence.chunks !== undefined &&
      evidence.chunks !== undefined &&
      evidence.chunks !== run.evidence.chunks) ||
    (run.result.confidence !== undefined && run.result.confidence !== confidence.score)
  )
    return fail("The result conflicts with the run’s evidence or confidence record.");
  if (evidence.limited && confidence.score > 0.6)
    return fail("Limited-evidence results require confidence of 60% or below.");

  for (const [label, value] of [
    ["Overall", risk] as const,
    ...riskTypes.map((kind) => [kind, risk.breakdown[kind]] as const),
  ]) {
    const expected = value.score <= 33 ? "Low" : value.score <= 66 ? "Medium" : "High";
    if (value.level !== expected) return fail(`${label} risk category conflicts with its score.`);
    if (value.level === "High" && !value.mitigations?.length)
      return fail(`${label} risk is High and its mitigation is missing.`);
  }
  if (
    !sumsToOne(simulation.cases.map(({ probability }) => probability)) ||
    outcomeTypes.some(
      (kind) => simulation.cases.filter((item) => item.kind === kind).length !== 1,
    ) ||
    new Set(simulation.cases.map(({ name }) => name.toLowerCase())).size !== simulation.cases.length
  )
    return fail(
      "Simulation outcomes must have distinct names, the three required cases and probabilities totaling 100%.",
    );
  if (
    roles.some(({ id }) => !agents.some(({ role }) => role === id)) ||
    new Set(consensus.participants).size !== consensus.participants.length ||
    (consensus.weights && !sumsToOne(Object.values(consensus.weights))) ||
    (risk.weighting && !sumsToOne(Object.values(risk.weighting))) ||
    (confidence.components &&
      Object.values(confidence.components).every((item) => item.weight !== undefined) &&
      Object.values(confidence.components).length === 3 &&
      !sumsToOne(Object.values(confidence.components).map((item) => item.weight!)))
  )
    return fail("The result does not contain the expected specialist perspectives.");
  const sources = new Set(evidence.sources.map((source) => source.id));
  const findings = [
    result.recommendation,
    confidence,
    result.trend,
    risk,
    ...Object.values(risk.breakdown),
    ...simulation.cases,
    ...agents,
    consensus,
    ...result.reasoning.steps,
  ];
  if (
    sources.size !== evidence.sources.length ||
    (evidence.uniqueSources !== undefined && evidence.uniqueSources < sources.size) ||
    (evidence.chunks !== undefined &&
      evidence.uniqueSources !== undefined &&
      evidence.uniqueSources > evidence.chunks) ||
    findings.some((finding) => finding.sources?.some((source) => !sources.has(source)))
  )
    return fail("One or more evidence references could not be verified.");
  const { analytics, ...overview } = result;
  if (analytics === undefined) return { ok: true, result: overview };
  const { details, invalid } = parseAnalytics(analytics, {
    rounds: consensus.rounds,
    sources,
    chunks: evidence.chunks,
    confidence: confidence.score,
    limited: evidence.limited,
  });
  return {
    ok: true,
    result: {
      ...overview,
      analytics: details,
      ...(invalid.length ? { invalidAnalytics: invalid } : {}),
    },
  };
}
