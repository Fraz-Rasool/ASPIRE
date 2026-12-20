import type { Scenario, ScenarioInput, ScenarioStatus } from "@/domain/schemas/scenario";

export interface ScenarioRepository {
  list(): Promise<readonly Scenario[]>;
  get(id: string): Promise<Scenario | undefined>;
  save(
    input: ScenarioInput,
    status: ScenarioStatus,
    id?: string,
    version?: number,
  ): Promise<Scenario | undefined>;
  remove(id: string): Promise<boolean>;
}
