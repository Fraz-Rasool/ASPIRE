import "server-only";
import { randomUUID } from "node:crypto";
import type { ScenarioRepository } from "@/domain/contracts/scenario";
import type { Scenario } from "@/domain/schemas/scenario";

const scope = globalThis as typeof globalThis & {
  aspireScenarioDemo?: Map<string, Map<string, Scenario>>;
};
const owners = (scope.aspireScenarioDemo ??= new Map());

export function mockScenarios(ownerId: string): ScenarioRepository {
  const findOwned = () => owners.get(ownerId);

  return {
    list: async () =>
      [...(findOwned()?.values() ?? [])].sort((a, b) => b.updatedAt.localeCompare(a.updatedAt)),
    get: async (id) => findOwned()?.get(id),
    async save(input, status, id) {
      const owned = findOwned() ?? new Map<string, Scenario>();
      if (!id && owned.size >= 100) return undefined;
      const previous = id ? owned.get(id) : undefined;
      if (id && !previous) return undefined;
      const updatedAt = new Date().toISOString();
      const record = {
        ...input,
        id: previous?.id ?? randomUUID(),
        status,
        createdAt: previous?.createdAt ?? updatedAt,
        updatedAt,
      };
      owned.set(record.id, record);
      owners.set(ownerId, owned);
      return record;
    },
    remove: async (id) => findOwned()?.delete(id) ?? false,
  };
}
