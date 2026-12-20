import "server-only";
import { randomUUID } from "node:crypto";
import { isActiveRun, type AnalysisRepository } from "@/domain/contracts/analysis";
import { draftScenarioSchema } from "@/domain/schemas/scenario";
import { demoSnapshot, type DemoRun } from "./analysis-fixtures";
import { demoResult } from "./result-fixtures";
import { validateResult } from "@/domain/contracts/result";
import { historyRunSchema } from "@/domain/contracts/history";

function readDemoResult(run: DemoRun, now: number) {
  if (run.completedResult) return run.completedResult;
  const result = demoResult(run, now);
  if (result.status === "ready") run.completedResult = result;
  return result;
}

const scope = globalThis as typeof globalThis & {
  aspireDemoRuns?: Map<string, Map<string, DemoRun>>;
};
const owners = (scope.aspireDemoRuns ??= new Map<string, Map<string, DemoRun>>());

export function mockAnalysis(owner: string): AnalysisRepository {
  return {
    async start(input) {
      const now = Date.now();
      const owned = owners.get(owner) ?? new Map<string, DemoRun>();
      const existing = Array.from(owned.values()).find(
        (run) => run.scenarioId === input.scenarioId && isActiveRun(demoSnapshot(run, now)),
      );
      if (existing) return { runId: existing.runId, existing: true };
      if (owned.size >= 100) return { code: "unavailable" };
      const runId = randomUUID();
      const scenario = input.scenario ? draftScenarioSchema.parse(input.scenario) : undefined;
      owned.set(runId, { ...input, scenario, runId, created: now });
      owners.set(owner, owned);
      return { runId };
    },
    async get(id) {
      const run = owners.get(owner)?.get(id);
      return run ? demoSnapshot(run, Date.now()) : undefined;
    },
    async list() {
      const now = Date.now();
      return Array.from(owners.get(owner)?.values() ?? [])
        .reverse()
        .map((run) => {
          const { runId, scenarioId, title, status, createdAt, finishedAt, result, failure } =
            demoSnapshot(run, now);
          return { runId, scenarioId, title, status, createdAt, finishedAt, result, failure };
        });
    },
    async cancel(id) {
      const run = owners.get(owner)?.get(id);
      if (!run) return undefined;
      const now = Date.now();
      if (isActiveRun(demoSnapshot(run, now))) run.cancelled = now;
      return demoSnapshot(run, now);
    },
    async getResult(id) {
      const run = owners.get(owner)?.get(id);
      if (!run) return { status: "missing" };
      return readDemoResult(run, Date.now());
    },
    async history() {
      const now = Date.now();
      return Array.from(owners.get(owner)?.values() ?? [], (record) => {
        const run = demoSnapshot(record, now);
        if (record.historySummary) return record.historySummary;
        let result;
        if (run.status === "completed" && run.result) {
          const read = readDemoResult(record, now);
          if (read.status === "ready") {
            const verified = validateResult(read.data, run);
            if (verified.ok) {
              const data = verified.result;
              result = {
                confidence: data.confidence.score,
                trend: data.trend.label,
                risk: data.risk.level,
                limitedEvidence: data.evidence.limited,
                exportable: Boolean(data.scenario),
              };
            }
          }
        }
        const summary = historyRunSchema.parse({ ...run, result });
        if (result || run.status === "failed" || run.status === "cancelled")
          record.historySummary = summary;
        return summary;
      });
    },
  };
}

export function demoStreamInterrupted(owner: string, id: string) {
  const run = owners.get(owner)?.get(id);
  const elapsed = run ? Date.now() - run.created : 0;
  return run?.fixture === "reconnect" && elapsed >= 4200 && elapsed < 13000;
}
