import { z } from "zod";
import { runIdSchema } from "./analysis";
import { trendLabels } from "./result";

export const historyStatuses = ["queued", "running", "completed", "failed", "cancelled"] as const;
export const historyLabels = {
  queued: "Queued",
  running: "Running",
  completed: "Completed",
  failed: "Failed",
  cancelled: "Cancelled",
} as const;
export const historyRunSchema = z.object({
  runId: runIdSchema,
  scenarioId: runIdSchema,
  title: z.string().max(140),
  fixture: z.literal(true).optional(),
  status: z.enum(historyStatuses),
  createdAt: z.iso.datetime(),
  finishedAt: z.iso.datetime().optional(),
  failure: z.enum(["stage", "provider", "quota"]).optional(),
  result: z
    .object({
      confidence: z.number().min(0).max(1),
      trend: z.enum(trendLabels),
      risk: z.enum(["Low", "Medium", "High"]),
      limitedEvidence: z.boolean(),
      exportable: z.boolean(),
    })
    .optional(),
});
export type HistoryRun = z.infer<typeof historyRunSchema>;
export type HistoryFilters = {
  query: string;
  status: string;
  from: string;
  to: string;
  order: string;
};
export const historyDefaults: HistoryFilters = {
  query: "",
  status: "",
  from: "",
  to: "",
  order: "newest",
};

export function filterHistory(runs: readonly HistoryRun[], filters: HistoryFilters) {
  const query = filters.query.trim().toLowerCase();
  return runs
    .filter((run) => {
      const date = run.createdAt.slice(0, 10);
      return (
        (!filters.status || run.status === filters.status) &&
        (!filters.from || date >= filters.from) &&
        (!filters.to || date <= filters.to) &&
        (!query ||
          run.title.toLowerCase().includes(query) ||
          run.runId.toLowerCase().startsWith(query))
      );
    })
    .sort((a, b) => {
      if (filters.order === "oldest") return a.createdAt.localeCompare(b.createdAt);
      if (filters.order === "confidence") {
        const difference = (b.result?.confidence ?? -1) - (a.result?.confidence ?? -1);
        if (difference) return difference;
      }
      return b.createdAt.localeCompare(a.createdAt);
    });
}
