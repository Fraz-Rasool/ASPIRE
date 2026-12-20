import "server-only";
import { z } from "zod";
import {
  analysisSnapshotSchema,
  runIdSchema,
  type AnalysisRepository,
} from "@/domain/contracts/analysis";
import { historyRunSchema } from "@/domain/contracts/history";
import { businessRequest, businessValue, BusinessError } from "./fastapi-scenarios";
import { fastapiAuth } from "./fastapi-auth";
import { fastapiFetch } from "@/infrastructure/api/fastapi-client";

const page = z.object({
  items: z.array(historyRunSchema.extend({ runResult: z.unknown() })),
  next: runIdSchema.nullable(),
  total: z.number().int().nonnegative(),
});
const runResult = z.object({
  reference: z.string(),
  limitedEvidence: z.boolean(),
  confidence: z.number().optional(),
});
const ticketSchema = z.object({ ticket: z.string().regex(/^[A-Za-z0-9_-]{43}$/) });

async function historyPages() {
  const rows = [];
  let after: string | null = null;
  const seen = new Set<string>();
  do {
    const query = new URLSearchParams({ limit: "100" });
    if (after) query.set("after", after);
    const current = businessValue(await businessRequest(`/api/analyses?${query}`, page));
    rows.push(...current.items);
    after = current.next;
    if (after && seen.has(after)) throw new BusinessError("unavailable");
    if (after) seen.add(after);
  } while (after);
  return rows;
}

export const fastapiAnalysis: AnalysisRepository = {
  async start(input) {
    return businessValue(
      await businessRequest(
        "/api/analyses",
        z.object({
          runId: runIdSchema,
          existing: z.boolean().optional(),
        }),
        {
          body: {
            scenario_id: input.scenarioId,
            request_key: input.requestKey ?? crypto.randomUUID(),
            fixture: input.fixture,
          },
        },
      ),
    );
  },
  async get(id) {
    const result = await businessRequest(`/api/analyses/${id}`, analysisSnapshotSchema);
    if (!result.ok && result.code === "missing") return undefined;
    const run = businessValue(result);
    if (run.runId !== id) throw new BusinessError("unavailable");
    return run;
  },
  async list() {
    return (await historyPages()).map(({ runResult: summary, ...row }) => ({
      ...row,
      result: runResult.safeParse(summary).data,
    }));
  },
  async cancel(id) {
    const result = await businessRequest(`/api/analyses/${id}/cancel`, analysisSnapshotSchema, {
      body: {},
    });
    if (!result.ok && result.code === "missing") return undefined;
    return businessValue(result);
  },
  async getResult(id) {
    const result = await businessRequest(`/api/analyses/${id}/results`, z.unknown());
    if (result.ok) return { status: "ready", data: result.data };
    if (result.code === "missing") return { status: "missing" };
    if (result.code === "conflict") return { status: "pending" };
    return { status: "unavailable" };
  },
  history: historyPages,
};

export async function requestRunTicket(id: string) {
  return businessRequest(`/api/analyses/${id}/ticket`, ticketSchema, { body: {} });
}

export async function backendReport(id: string) {
  const token = await fastapiAuth.exchange();
  if (!token.ok) return null;
  return fastapiFetch(`/api/analyses/${id}/report?format=pdf`, {
    bearer: token.data.accessToken,
    accept: "application/pdf",
  });
}
