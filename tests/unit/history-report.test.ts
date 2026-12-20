import { expect, it, vi } from "vitest";
import { randomUUID } from "node:crypto";
import { filterHistory, historyDefaults, type HistoryRun } from "@/domain/contracts/history";
import { recognizedPdf, reportFilename } from "@/domain/contracts/report";
import { mockAnalysis } from "@/infrastructure/mocks/analysis";
import { validateResult } from "@/domain/contracts/result";
import { renderDemoReport } from "@/infrastructure/reports/demo-pdf";
import { profileSchema } from "@/domain/schemas/auth";

vi.mock("server-only", () => ({}));

const scenarioId = "00000000-0000-4000-8000-000000000011";
const snapshot = {
  title: "Pilot Café",
  description: "Measure demand and operating costs during a small launch before expanding.",
  assumptions: [{ kind: "expected-demand", value: "145" }],
  constraints: [{ kind: "maximum-risk", value: "Low" }],
};
const row = (slug: string, date: string, score?: number): HistoryRun => ({
  runId: slug,
  scenarioId,
  title: "Pilot Café",
  createdAt: `2026-01-${date}T00:00:00Z`,
  status: score === undefined ? "running" : "completed",
  result:
    score === undefined
      ? undefined
      : {
          confidence: score,
          trend: "Growing",
          risk: "Medium",
          limitedEvidence: false,
          exportable: true,
        },
});

it("filters by status, UTC date, title and reference without discarding zero confidence", () => {
  const runs = [row("111-abc", "01", 0), row("222-abc", "02"), row("333-abc", "03", 0.78)];
  expect(
    filterHistory(runs, { ...historyDefaults, order: "confidence" }).map(({ runId }) => runId),
  ).toEqual(["333-abc", "111-abc", "222-abc"]);
  expect(
    filterHistory(runs, {
      ...historyDefaults,
      query: "PILOT",
      status: "completed",
      from: "2026-01-02",
    }),
  ).toEqual([runs[2]]);
  expect(filterHistory(runs, { ...historyDefaults, query: "111" })).toEqual([runs[0]]);
  expect(filterHistory(runs, { ...historyDefaults, query: "unknown" })).toHaveLength(0);
});

it("returns owner-only validated summaries and generates an actual PDF from the retained snapshot", async () => {
  const owner = mockAnalysis(randomUUID());
  const other = mockAnalysis(randomUUID());
  const input = structuredClone(snapshot);
  const started = await owner.start({
    scenarioId,
    title: input.title,
    scenario: input,
    fixture: "limited",
  });
  if (!("runId" in started)) throw new Error("Run was not started");
  expect(await owner.history()).toMatchObject([{ status: "queued" }]);
  const clock = vi.spyOn(Date, "now").mockReturnValue(Date.now() + 60_000);
  try {
    input.assumptions[0].value = "900";
    expect(await owner.history()).toMatchObject([
      { status: "completed", result: { confidence: 0.58, exportable: true } },
    ]);
    expect(await other.history()).toEqual([]);
    expect(await other.getResult(started.runId)).toEqual({ status: "missing" });
    const run = await owner.get(started.runId);
    const read = await owner.getResult(started.runId);
    if (!run || read.status !== "ready") throw new Error("Result was unavailable");
    const result = validateResult(read.data, run);
    if (!result.ok) throw new Error(result.message);
    expect(result.result.scenario?.assumptions[0].value).toBe("145");
    expect(reportFilename(result.result)).toMatch(
      /^aspire-example-\d{4}-\d{2}-\d{2}-[a-f0-9]{8}\.pdf$/,
    );
    expect(recognizedPdf(await renderDemoReport(result.result))).toBe(true);
  } finally {
    clock.mockRestore();
  }
});

it("rejects malformed files and validates profile values", () => {
  expect(recognizedPdf(new TextEncoder().encode("not a PDF"))).toBe(false);
  expect(
    recognizedPdf(new TextEncoder().encode("%PDF-1.7\nThis download has no end marker.")),
  ).toBe(false);
  expect(profileSchema.parse({ fullName: "  Test Analyst  " })).toEqual({
    fullName: "Test Analyst",
  });
  for (const fullName of ["  ", "a".repeat(121), "Two\nLines"])
    expect(profileSchema.safeParse({ fullName }).success).toBe(false);
});
