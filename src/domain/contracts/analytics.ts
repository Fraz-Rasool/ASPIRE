import { z } from "zod";
import { roleId } from "./analysis";

const id = z.string().regex(/^[a-z0-9][a-z0-9_-]{0,99}$/i);
const text = z.string().trim().min(1).max(4000);
const refs = z.array(id).max(20).optional();
const fraction = z.number().min(0).max(1);
const stance = z.number().min(-1).max(1);
const note = z.object({ summary: text, sources: refs });
const round = z.number().int().min(1).max(3);
const date = z.iso.date();
const count = z.number().int().nonnegative().max(Number.MAX_SAFE_INTEGER);

const agentDetail = z.object({
  history: z
    .array(
      z.object({
        role: roleId,
        initialStance: stance.optional(),
        finalStance: stance.optional(),
        revisions: z.array(note.extend({ round, stance: stance.optional() })).max(3),
      }),
    )
    .max(4),
  rounds: z.array(note.extend({ round, agents: z.array(roleId).max(4) })).max(3),
  contradictions: z
    .array(
      note.extend({
        id,
        topic: text,
        round,
        resolved: z.boolean(),
        resolution: text.optional(),
        positions: z
          .array(note.extend({ role: roleId }))
          .min(2)
          .max(4),
      }),
    )
    .max(18),
  fusedStance: stance.optional(),
});

const evidenceDetail = z
  .array(
    z.object({
      id,
      sourceId: id,
      excerpt: text,
      relevance: fraction.optional(),
      agents: z.array(roleId).max(4).optional(),
      claims: z.array(text).max(12).optional(),
      kind: z.string().trim().min(1).max(80).optional(),
    }),
  )
  .max(150);

const trendDetail = z.object({
  metric: text,
  unit: text,
  observations: z
    .array(
      z.object({
        date,
        observed: z.number().nullable(),
        forecast: z.number().nullable().optional(),
        sources: refs,
      }),
    )
    .min(2)
    .max(500),
  indicators: z
    .array(z.object({ name: text, value: z.number(), unit: text }))
    .max(20)
    .optional(),
  limitation: text.optional(),
});

const distribution = z.discriminatedUnion("kind", [
  z.object({ kind: z.literal("samples"), samples: z.array(z.number()).min(2).max(5000) }),
  z.object({
    kind: z.literal("bins"),
    bins: z
      .array(z.object({ lower: z.number(), upper: z.number(), count }))
      .min(1)
      .max(200),
  }),
]);
const simulationDetail = z.object({
  distribution: distribution.optional(),
  statistics: z
    .object({
      minimum: z.number(),
      maximum: z.number(),
      mean: z.number().optional(),
      median: z.number().optional(),
    })
    .optional(),
  assumptions: z
    .array(z.object({ name: text, value: text, origin: z.enum(["Scenario", "Model default"]) }))
    .max(30)
    .optional(),
  method: text.optional(),
});
const riskDetail = z.object({
  method: text.optional(),
  rulesScore: z.number().min(0).max(100).optional(),
  modelScore: z.number().min(0).max(100).optional(),
  constraints: z
    .array(note.extend({ name: text }))
    .max(20)
    .optional(),
});
const confidenceDetail = z.object({ uncapped: fraction.optional(), method: text.optional() });

export const analyticsSchema = z.object({
  agents: agentDetail.optional(),
  evidence: evidenceDetail.optional(),
  trend: trendDetail.optional(),
  risk: riskDetail.optional(),
  simulation: simulationDetail.optional(),
  confidence: confidenceDetail.optional(),
});
export type Analytics = z.infer<typeof analyticsSchema>;
const sectionKeys = ["agents", "evidence", "trend", "risk", "simulation", "confidence"] as const;

type Summary = {
  rounds: number;
  sources: ReadonlySet<string>;
  chunks?: number;
  confidence: number;
  limited: boolean;
};

export function parseAnalytics(input: unknown, summary: Summary) {
  const details: Analytics = {};
  const invalid: (keyof Analytics)[] = [];
  if (input === undefined) return { details, invalid };
  if (!input || typeof input !== "object" || Array.isArray(input))
    return { details, invalid: [...sectionKeys] };
  const data = input as Record<string, unknown>;
  const known = (entries?: string[]) => entries?.every((key) => summary.sources.has(key)) ?? true;
  const unique = (values: unknown[]) => new Set(values).size === values.length;
  const a = agentDetail.safeParse(data.agents);
  if (a.success) {
    const { history, rounds, contradictions } = a.data;
    const validRound = (value: number) => value <= summary.rounds;
    if (
      unique(history.map(({ role }) => role)) &&
      unique(rounds.map((item) => item.round)) &&
      unique(contradictions.map((item) => item.id)) &&
      history.every(
        ({ revisions }) =>
          unique(revisions.map((r) => r.round)) &&
          revisions.every((r) => validRound(r.round) && known(r.sources)),
      ) &&
      rounds.every((r) => validRound(r.round) && unique(r.agents) && known(r.sources)) &&
      contradictions.every(
        (r) =>
          validRound(r.round) &&
          known(r.sources) &&
          unique(r.positions.map((p) => p.role)) &&
          r.positions.every((p) => known(p.sources)),
      )
    ) {
      details.agents = { ...a.data, rounds: [...rounds].sort((x, y) => x.round - y.round) };
    } else invalid.push("agents");
  } else if (data.agents !== undefined) invalid.push("agents");

  const e = evidenceDetail.safeParse(data.evidence);
  if (
    e.success &&
    unique(e.data.map((item) => item.id)) &&
    e.data.every(({ sourceId, agents }) => known([sourceId]) && (!agents || unique(agents))) &&
    (summary.chunks === undefined || e.data.length <= summary.chunks)
  )
    details.evidence = e.data;
  else if (data.evidence !== undefined) invalid.push("evidence");

  const t = trendDetail.safeParse(data.trend);
  if (
    t.success &&
    unique(t.data.observations.map((item) => item.date)) &&
    t.data.observations.every((item) => known(item.sources)) &&
    t.data.observations.some((item) => item.observed !== null || item.forecast != null)
  )
    details.trend = {
      ...t.data,
      observations: [...t.data.observations].sort((x, y) => x.date.localeCompare(y.date)),
    };
  else if (data.trend !== undefined) invalid.push("trend");

  const r = riskDetail.safeParse(data.risk);
  if (r.success && r.data.constraints?.every((item) => known(item.sources)) !== false)
    details.risk = r.data;
  else if (data.risk !== undefined) invalid.push("risk");

  const s = simulationDetail.safeParse(data.simulation);
  const bins = s.success && s.data.distribution?.kind === "bins" ? s.data.distribution.bins : [];
  const stats = s.success ? s.data.statistics : undefined;
  if (
    s.success &&
    bins.every(
      (entry, index) =>
        entry.lower < entry.upper && (!index || bins[index - 1].upper <= entry.lower),
    ) &&
    (!bins.length ||
      (bins.some((entry) => entry.count > 0) &&
        Number.isSafeInteger(bins.reduce((total, entry) => total + entry.count, 0)))) &&
    (!stats ||
      (stats.minimum <= stats.maximum &&
        [stats.mean, stats.median].every(
          (value) => value === undefined || (value >= stats.minimum && value <= stats.maximum),
        )))
  )
    details.simulation = s.data;
  else if (data.simulation !== undefined) invalid.push("simulation");

  const c = confidenceDetail.safeParse(data.confidence);
  if (
    c.success &&
    (c.data.uncapped === undefined ||
      Math.abs(
        (summary.limited ? Math.min(c.data.uncapped, 0.6) : c.data.uncapped) - summary.confidence,
      ) <= 0.000001)
  )
    details.confidence = c.data;
  else if (data.confidence !== undefined) invalid.push("confidence");
  return { details, invalid };
}
