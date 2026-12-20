import { describe, expect, it } from "vitest";
import { fixtureIds, type FixtureId } from "@/domain/contracts/analysis";
import { validateResult, type AnalysisResult } from "@/domain/contracts/result";
import { safeDestination } from "@/domain/rules/session";
import { demoSnapshot, type DemoRun } from "@/infrastructure/mocks/analysis-fixtures";
import { demoResult } from "@/infrastructure/mocks/result-fixtures";

const base = {
  runId: "00000000-0000-4000-8000-000000000001",
  scenarioId: "00000000-0000-4000-8000-000000000002",
  title: "Sample campus pilot",
  created: 0,
};
function complete(fixture: FixtureId) {
  const record: DemoRun = { ...base, fixture };
  const run = demoSnapshot(record, 60_000);
  const read = demoResult(record, 60_000);
  if (read.status !== "ready") throw new Error("Completed fixture required");
  return { run, result: read.data as AnalysisResult };
}
const rejected = [
  "result-confidence",
  "result-explanation",
  "result-cap",
  "result-probabilities",
  "result-agent",
];

describe("Phase 7 analytics", () => {
  it("validates the entire completed fixture family while preserving the Phase 6 safeguards", () => {
    for (const fixture of fixtureIds.filter(
      (id) => !["failed", "result-missing", "result-unavailable"].includes(id),
    )) {
      const { run, result } = complete(fixture);
      expect(validateResult(result, run).ok, fixture).toBe(!rejected.includes(fixture));
    }
  });

  it("preserves signed positions, 0–3 rounds, contradiction state and applied weights", () => {
    for (const [id, count] of [
      ["no-debate", 0],
      ["standard", 1],
      ["analytics-two-rounds", 2],
      ["three-rounds", 3],
    ] as const) {
      const { run, result } = complete(id);
      const read = validateResult(result, run);
      expect(read.ok).toBe(true);
      if (!read.ok) continue;
      expect(read.result.analytics?.agents?.rounds).toHaveLength(count);
      expect(read.result.consensus.weights?.ceo).toBe(0.35);
      expect(read.result.analytics?.agents?.contradictions[0]?.resolved).toBe(
        count === 0 ? undefined : count < 3,
      );
    }
    expect(complete("three-rounds").result.analytics?.agents?.history[1].finalStance).toBeLessThan(
      0,
    );
  });

  it("screens out invalid optional details without erasing valid summary data", () => {
    const { run, result } = complete("analytics-invalid");
    const read = validateResult(result, run);
    expect(read).toMatchObject({
      ok: true,
      result: { invalidAnalytics: ["evidence"], recommendation: result.recommendation },
    });
    if (read.ok) expect(read.result.analytics?.evidence).toBeUndefined();
    const trend = result.analytics?.trend;
    if (!trend) throw new Error("Expected fixture trend");
    trend.observations = [trend.observations[0], ...trend.observations];
    expect(validateResult(result, run)).toMatchObject({
      ok: true,
      result: { invalidAnalytics: ["evidence", "trend"] },
    });
  });

  it("preserves distinct source counts and zero evidence", () => {
    expect(
      complete("standard").result.analytics?.evidence?.filter(
        ({ sourceId }) => sourceId === "sample-demand",
      ),
    ).toHaveLength(2);
    expect(complete("analytics-zero").result.evidence).toMatchObject({
      chunks: 0,
      uniqueSources: 0,
      limited: true,
      sources: [],
    });
    const { run, result } = complete("analytics-capped");
    expect(validateResult(result, run)).toMatchObject({
      ok: true,
      result: { confidence: { score: 0.6 }, analytics: { confidence: { uncapped: 0.64 } } },
    });
  });

  it("preserves dated observations and raw negative values, with a distinct missing state", () => {
    const { result, run } = complete("analytics-samples");
    expect(validateResult(result, run)).toMatchObject({
      ok: true,
      result: {
        simulation: { currency: "PKR" },
        analytics: { simulation: { distribution: { kind: "samples" } } },
      },
    });
    expect(result.simulation.cases[0].value).toBe(-18000);
    expect(result.analytics?.trend?.observations[3].observed).toBeNull();
    expect(complete("result-stable").result.analytics).toBeUndefined();
    const simulation = result.analytics?.simulation;
    if (!simulation) throw new Error("Expected fixture distribution");
    simulation.distribution = { kind: "bins", bins: [{ lower: 3, upper: 2, count: 10 }] };
    expect(validateResult(result, run)).toMatchObject({
      ok: true,
      result: { invalidAnalytics: ["simulation"] },
    });
  });

  it("allowlists exact detail destinations during sign-in", () => {
    const path = `/runs/${base.runId}/results`;
    for (const section of ["agents", "market-intel", "details", "confidence"])
      expect(safeDestination(`${path}/${section}`)).toBe(`${path}/${section}`);
    expect(safeDestination(`${path}/arbitrary`)).toBe("/dashboard");
  });
});
