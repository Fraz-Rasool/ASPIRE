import { describe, expect, it, vi } from "vitest";
import { validateResult, type AnalysisResult } from "@/domain/contracts/result";
import type { FixtureId } from "@/domain/contracts/analysis";
import { demoSnapshot, type DemoRun } from "@/infrastructure/mocks/analysis-fixtures";
import { demoResult } from "@/infrastructure/mocks/result-fixtures";
import { mockAnalysis } from "@/infrastructure/mocks/analysis";

vi.mock("server-only", () => ({}));

const scenarioId = "00000000-0000-4000-8000-000000000010";
const runId = "00000000-0000-4000-8000-000000000020";
const scenario = {
  title: "Local pilot",
  description: "Evaluate a small local pilot before committing to a full regional rollout.",
  assumptions: [{ kind: "market-growth", value: "-3" }],
  constraints: [{ kind: "maximum-risk", value: "Low" }],
};

function completed(fixture: FixtureId = "standard") {
  const run: DemoRun = { scenarioId, runId, title: scenario.title, scenario, fixture, created: 0 };
  const snapshot = demoSnapshot(run, 60_000);
  const read = demoResult(run, 60_000);
  if (read.status !== "ready") throw new Error("Fixture requires a result");
  return { read: read.data as AnalysisResult, snapshot };
}

describe("Phase 6 result contracts", () => {
  it("preserves identity, supplied values, context, units and four roles", () => {
    const { read, snapshot } = completed();
    expect(validateResult(read, snapshot)).toEqual({ ok: true, result: read });
    expect(read.scenario).toEqual(scenario);
    expect(read.confidence.score).toBe(0.78);
    expect(read.simulation.cases[1]).toMatchObject({
      name: "Expected",
      probability: 0.5,
      value: 140,
    });
    expect(read.simulation).toMatchObject({ unit: "orders", horizon: "First 90 days" });
    expect(read.agents.map(({ role }) => role)).toEqual(["ceo", "finance", "marketing", "product"]);
    for (const patch of [
      { runId: scenarioId },
      { scenarioId: runId },
      { reference: "other" },
      { source: "backend" },
    ]) {
      expect(validateResult({ ...read, ...patch }, snapshot).ok).toBe(false);
    }
  });

  it("suppresses recommendations for missing confidence, explanation or invalid scores", () => {
    const { read, snapshot } = completed();
    for (const patch of [
      { recommendation: undefined },
      { confidence: undefined },
      { reasoning: undefined },
      { reasoning: { ...read.reasoning, steps: [] } },
      { confidence: { ...read.confidence, score: -0.01 } },
      { confidence: { ...read.confidence, score: 1.01 } },
    ]) {
      expect(validateResult({ ...read, ...patch }, snapshot)).toMatchObject({
        ok: false,
        message: expect.stringMatching(/confidence score/),
      });
    }
    const validZero = {
      ...read,
      confidence: { ...read.confidence, score: 0, components: undefined },
    };
    expect(validateResult(validZero, snapshot).ok).toBe(true);
  });

  it("handles the four official trends and rejects arbitrary labels and ranges", () => {
    for (const [fixture, label] of [
      ["standard", "Growing"],
      ["result-stable", "Stable"],
      ["result-declining", "Declining"],
      ["result-high-risk", "Uncertain"],
    ] as const) {
      const { read, snapshot } = completed(fixture);
      expect(read.trend.label).toBe(label);
      expect(validateResult(read, snapshot).ok).toBe(true);
    }
    const { read, snapshot } = completed();
    expect(
      validateResult({ ...read, trend: { ...read.trend, label: "Booming" } }, snapshot).ok,
    ).toBe(false);
    expect(validateResult({ ...read, trend: { ...read.trend, score: 1.001 } }, snapshot).ok).toBe(
      false,
    );
  });

  it("enforces risk boundaries and High-risk mitigations", () => {
    const { read, snapshot } = completed("result-high-risk");
    for (const [score, level] of [
      [0, "Low"],
      [33, "Low"],
      [33.01, "Medium"],
      [66, "Medium"],
      [66.01, "High"],
      [100, "High"],
    ] as const) {
      expect(validateResult({ ...read, risk: { ...read.risk, score, level } }, snapshot).ok).toBe(
        true,
      );
    }
    expect(
      validateResult({ ...read, risk: { ...read.risk, score: 67, level: "Low" } }, snapshot),
    ).toMatchObject({ ok: false, message: expect.stringMatching(/conflicts/) });
    expect(
      validateResult({ ...read, risk: { ...read.risk, mitigations: [] } }, snapshot),
    ).toMatchObject({ ok: false, message: expect.stringMatching(/mitigation/) });
    const incomplete = { ...read.risk.breakdown, Product: undefined };
    expect(
      validateResult({ ...read, risk: { ...read.risk, breakdown: incomplete } }, snapshot).ok,
    ).toBe(false);
  });

  it("validates simulation probabilities, case identities, KPIs and agent identities", () => {
    const { read, snapshot } = completed();
    const simulation = read.simulation;
    const cases = simulation.cases;
    for (const invalid of [
      cases.slice(0, 2),
      [cases[0], cases[0], cases[2]],
      [{ ...cases[0], probability: 1.01 }, ...cases.slice(1)],
      [{ ...cases[0], probability: 0.3 }, ...cases.slice(1)],
      [{ ...cases[0], value: undefined }, ...cases.slice(1)],
    ]) {
      expect(
        validateResult({ ...read, simulation: { ...simulation, cases: invalid } }, snapshot).ok,
      ).toBe(false);
    }
    const duplicate = [read.agents[0], ...read.agents.slice(0, 3)];
    expect(validateResult({ ...read, agents: duplicate }, snapshot).ok).toBe(false);
    const unresolved = completed("three-rounds");
    expect(unresolved.read.consensus.disagreements).toHaveLength(1);
    expect(validateResult(unresolved.read, unresolved.snapshot).ok).toBe(true);
  });

  it("validates limited evidence and refuses fabricated or unsafe citations", () => {
    const { read, snapshot } = completed("limited");
    expect(read.evidence).toMatchObject({ limited: true, chunks: 2, uniqueSources: 1 });
    expect(validateResult(read, snapshot).ok).toBe(true);
    const invalid = completed("result-cap");
    expect(validateResult(invalid.read, invalid.snapshot)).toMatchObject({
      ok: false,
      message: expect.stringMatching(/60%/),
    });
    expect(
      validateResult({ ...read, trend: { ...read.trend, sources: ["unknown"] } }, snapshot).ok,
    ).toBe(false);
    for (const url of [
      "not a link",
      "javascript:alert(1)",
      "https://username:pass@example.test/",
    ]) {
      const evidence = { ...read.evidence, sources: [{ ...read.evidence.sources[0], url }] };
      expect(validateResult({ ...read, evidence }, snapshot).ok).toBe(false);
    }
  });

  it("keeps unfinished, delayed, missing and unavailable results distinct", () => {
    const base: DemoRun = {
      runId,
      scenarioId,
      title: scenario.title,
      created: 0,
      fixture: "standard",
    };
    expect(demoResult(base, 1000)).toEqual({ status: "pending" });
    expect(demoResult({ ...base, fixture: "failed" }, 60_000)).toEqual({ status: "pending" });
    expect(demoResult({ ...base, cancelled: 500 }, 60_000)).toEqual({ status: "pending" });
    expect(demoResult({ ...base, fixture: "result-delayed" }, 23_000)).toEqual({
      status: "pending",
    });
    expect(demoResult({ ...base, fixture: "result-delayed" }, 60_000).status).toBe("ready");
    expect(demoResult({ ...base, fixture: "result-missing" }, 60_000)).toEqual({
      status: "missing",
    });
    expect(demoResult({ ...base, fixture: "result-unavailable" }, 60_000)).toEqual({
      status: "unavailable",
    });
  });

  it("keeps the original scenario snapshot and rejects another account's result read", async () => {
    const owner = mockAnalysis("result-snapshot-owner");
    const other = mockAnalysis("result-snapshot-outsider");
    const initial = structuredClone(scenario);
    const now = Date.now();
    const started = await owner.start({
      scenarioId,
      title: initial.title,
      scenario: initial,
      fixture: "standard",
    });
    if (!("runId" in started)) throw new Error("Expected analysis to start");
    initial.assumptions[0].value = "42";
    expect(await owner.getResult(started.runId)).toEqual({ status: "pending" });
    expect(await other.getResult(started.runId)).toEqual({ status: "missing" });
    const clock = vi.spyOn(Date, "now").mockReturnValue(now + 60_000);
    try {
      const owned = await owner.getResult(started.runId);
      expect(owned).toMatchObject({ status: "ready", data: { scenario } });
      const next = await owner.start({
        scenarioId,
        title: initial.title,
        scenario: initial,
        fixture: "standard",
      });
      expect(next).toMatchObject({ runId: expect.not.stringMatching(started.runId) });
      expect(await owner.getResult(started.runId)).toEqual(owned);
    } finally {
      clock.mockRestore();
    }
  });
});
