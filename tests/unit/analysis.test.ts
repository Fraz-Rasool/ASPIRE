import { afterEach, describe, expect, it, vi } from "vitest";
import {
  analysisSnapshotSchema,
  applySnapshot,
  fixtureIds,
  isSettled,
  roles,
  stages,
} from "@/domain/contracts/analysis";
import { demoSnapshot, type DemoRun } from "@/infrastructure/mocks/analysis-fixtures";
import { openRunStream, parseRunEvent } from "@/infrastructure/api/analysis-client";
import { safeDestination } from "@/domain/rules/session";

vi.mock("server-only", () => ({}));

const base: DemoRun = {
  runId: "00000000-0000-4000-8000-000000000001",
  scenarioId: "00000000-0000-4000-8000-000000000002",
  fixture: "standard",
  title: "Café pilot",
  created: 0,
};
const state = (now: number) => demoSnapshot(base, now);
const packet = (snapshot: unknown) => JSON.stringify({ version: 1, type: "snapshot", snapshot });

afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

describe("analysis snapshots and development fixtures", () => {
  it("keeps the official seven stages ordered and lets the four agents advance independently", () => {
    const snapshots = [600, 4300, 9500, 12800, 15000, 17000, 18800].map(state);
    expect(snapshots.map((run) => run.stage)).toEqual(stages.map((item) => item.id));
    const agents = state(7200).agents;
    expect(roles.map((role) => agents[role.id].status)).toEqual([
      "initial-ready",
      "initial-ready",
      "analyzing",
      "analyzing",
    ]);
  });
  it("validates every fixture and supports early debate, no debate and the maximum three rounds", () => {
    for (const fixture of fixtureIds) {
      for (const ms of [0, 3190, 4500, 7000, 9800, 14000, 23000, 30000]) {
        expect(
          analysisSnapshotSchema.safeParse(demoSnapshot({ ...base, fixture }, ms)).success,
        ).toBe(true);
      }
    }
    expect(state(30000).debate).toMatchObject({ status: "early-consensus", round: 1 });
    expect(demoSnapshot({ ...base, fixture: "no-debate" }, 30000).debate).toMatchObject({
      status: "not-needed",
      round: 0,
    });
    expect(demoSnapshot({ ...base, fixture: "three-rounds" }, 30000).debate).toMatchObject({
      status: "round-limit",
      round: 3,
      contradictions: 1,
    });
  });
  it("keeps limited evidence distinct from a failed retrieval and rejects an excessive confidence score", () => {
    const limited = demoSnapshot({ ...base, fixture: "limited" }, 30000);
    expect(limited.evidence).toMatchObject({ status: "limited", chunks: 2, uniqueSources: 1 });
    expect(limited.result?.limitedEvidence).toBe(true);
    expect(
      analysisSnapshotSchema.safeParse({
        ...limited,
        result: { ...limited.result, confidence: 0.61 },
      }).success,
    ).toBe(false);
    const failure = demoSnapshot({ ...base, fixture: "failed" }, 6000);
    expect(failure.evidence.status).toBe("failed");
    expect(failure.stages.retrieval).toEqual({ status: "failed", retry: 1 });
    expect(demoSnapshot({ ...base, fixture: "retry" }, 3000).stages.retrieval.status).toBe(
      "retrying",
    );
    expect(demoSnapshot({ ...base, fixture: "retry" }, 30000).status).toBe("completed");
  });
  it("restores time, settles cancellation and only settles completion with an available result", () => {
    const cancelled = demoSnapshot({ ...base, cancelled: 5000 }, 30000);
    expect(cancelled).toMatchObject({
      status: "cancelled",
      startedAt: new Date(600).toISOString(),
      finishedAt: new Date(5000).toISOString(),
    });
    expect(cancelled.stages.retrieval.status).toBe("completed");
    expect(isSettled({ ...state(30000), result: undefined })).toBe(false);
    expect(isSettled(state(30000))).toBe(true);
  });
  it("rejects duplicates, old or unrelated snapshots and does not overwrite a settled run", () => {
    const first = state(3000);
    const next = state(7000);
    const complete = state(30000);
    expect(applySnapshot(first, next)).toBe(next);
    expect(applySnapshot(next, next)).toBe(next);
    expect(applySnapshot(next, first)).toBe(next);
    expect(applySnapshot(first, { ...next, runId: base.scenarioId })).toBe(first);
    expect(applySnapshot(complete, { ...next, revision: 200 })).toBe(complete);
    expect(
      applySnapshot({ ...complete, result: undefined }, { ...complete, revision: 200 }),
    ).toHaveProperty("result.reference");
  });
  it("parses snapshot events and requests reconciliation for unknown or malformed updates", () => {
    expect(parseRunEvent(packet(state(7000))).kind).toBe("snapshot");
    expect(parseRunEvent(packet({ ...state(30000), status: "fake" })).kind).toBe("invalid");
    expect(parseRunEvent('{"version":1,"type":"heartbeat"}').kind).toBe("ignored");
    expect(parseRunEvent('{"version":1,"type":"future-event"}').kind).toBe("invalid");
    expect(safeDestination(`/runs/${base.runId}/live`)).toBe(`/runs/${base.runId}/live`);
    expect(safeDestination(`/runs/${base.runId}/live?next=//external.test`)).toBe("/dashboard");
  });
  it("uses a one-time ticket subprotocol and rejects an insecure remote ingress", async () => {
    const callbacks = { connected: vi.fn(), message: vi.fn(), disconnected: vi.fn() };
    const close = vi.fn();
    const opened = vi.fn();
    const ticket = "p".repeat(43);
    class Socket {
      constructor(endpoint: URL, protocols: string[]) {
        opened(endpoint.href, protocols);
      }
      close = close;
    }
    const request = vi
      .fn()
      .mockResolvedValue(new Response(JSON.stringify({ ticket, origin: "wss://aspire.test" })));
    vi.stubGlobal("fetch", request);
    vi.stubGlobal("location", { hostname: "aspire.test" });
    vi.stubGlobal("WebSocket", Socket);
    const stop = openRunStream("websocket", base.runId, callbacks);
    await vi.waitFor(() =>
      expect(opened).toHaveBeenCalledWith(`wss://aspire.test/ws/runs/${base.runId}`, [
        "aspire.run.v1",
        `ticket.${ticket}`,
      ]),
    );
    expect(request).toHaveBeenCalledWith(
      `/api/analyses/${base.runId}/ticket`,
      expect.objectContaining({ method: "POST" }),
    );
    stop();
    expect(close).toHaveBeenCalledOnce();
    request.mockResolvedValue(new Response(JSON.stringify({ ticket, origin: "ws://aspire.test" })));
    const stopInsecure = openRunStream("websocket", base.runId, callbacks);
    await vi.waitFor(() => expect(callbacks.disconnected).toHaveBeenCalledOnce());
    expect(opened).toHaveBeenCalledOnce();
    stopInsecure();
  });
  it("serializes competing starts, isolates owners and preserves completion when cancellation arrives late", async () => {
    vi.useFakeTimers({ toFake: ["Date"] });
    vi.setSystemTime(new Date(0));
    const { mockAnalysis } = await import("@/infrastructure/mocks/analysis");
    const owner = mockAnalysis("phase5-owner");
    const other = mockAnalysis("phase5-other");
    const [one, two] = await Promise.all(
      Array.from({ length: 2 }, () =>
        owner.start({ scenarioId: base.scenarioId, title: base.title, fixture: "standard" }),
      ),
    );
    if (!("runId" in one) || !("runId" in two)) throw new Error("Unexpected start response");
    expect(two).toMatchObject({ runId: one.runId, existing: true });
    expect(await other.get(one.runId)).toBeUndefined();
    expect(await other.cancel(one.runId)).toBeUndefined();
    vi.setSystemTime(new Date(30000));
    expect(await owner.cancel(one.runId)).toMatchObject({ status: "completed" });
    expect(await owner.list()).toHaveLength(1);
  });
});
