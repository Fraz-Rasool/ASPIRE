import "server-only";
import { z } from "zod";
import type { ScenarioRepository } from "@/domain/contracts/scenario";
import { draftScenarioSchema, scenarioStatus } from "@/domain/schemas/scenario";
import { fastapiRequest } from "@/infrastructure/api/fastapi-client";
import { fastapiAuth } from "./fastapi-auth";

const scenario = draftScenarioSchema.extend({
  id: z.uuid(),
  status: scenarioStatus,
  version: z.number().int().positive(),
  createdAt: z.iso.datetime(),
  updatedAt: z.iso.datetime(),
});

export async function businessRequest<T>(
  path: string,
  schema: z.ZodType<T>,
  options: { body?: unknown; method?: string; expectedStatus?: number } = {},
) {
  const token = await fastapiAuth.exchange();
  if (!token.ok) return token;
  return fastapiRequest(path, schema, { ...options, bearer: token.data.accessToken });
}

export class BusinessError extends Error {
  constructor(public code: string) {
    super("Business request failed");
  }
}

export function businessValue<T>(result: { ok: true; data: T } | { ok: false; code: string }) {
  if (!result.ok) throw new BusinessError(result.code);
  return result.data;
}

export const fastapiScenarios: ScenarioRepository & {
  duplicate(id: string): Promise<z.infer<typeof scenario>>;
} = {
  async list() {
    return businessValue(await businessRequest("/api/scenarios", z.array(scenario)));
  },
  async get(id) {
    const result = await businessRequest(`/api/scenarios/${id}`, scenario);
    if (!result.ok && result.code === "missing") return undefined;
    return businessValue(result);
  },
  async save(input, status, id, version) {
    return businessValue(
      await businessRequest(id ? `/api/scenarios/${id}` : "/api/scenarios", scenario, {
        method: id ? "PUT" : "POST",
        body: { ...input, status, ...(id ? { version } : {}) },
      }),
    );
  },
  async duplicate(id) {
    return businessValue(
      await businessRequest(`/api/scenarios/${id}/duplicate`, scenario, { body: {} }),
    );
  },
  async remove(id) {
    businessValue(
      await businessRequest(`/api/scenarios/${id}`, z.null(), {
        method: "DELETE",
        expectedStatus: 204,
      }),
    );
    return true;
  },
};
