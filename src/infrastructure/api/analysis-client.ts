import {
  analysisEventSchema,
  analysisSnapshotSchema,
  type AnalysisSnapshot,
} from "@/domain/contracts/analysis";

export type RunRequest =
  { snapshot: AnalysisSnapshot } | { code: "unauthorized" | "missing" | "unavailable" };
export type StreamKind = "demo" | "websocket" | null;

export async function requestRun(
  id: string,
  signal: AbortSignal,
  method: "GET" | "POST" = "GET",
): Promise<RunRequest> {
  try {
    const response = await fetch(`/api/analyses/${encodeURIComponent(id)}`, {
      method,
      signal: AbortSignal.any([signal, AbortSignal.timeout(10_000)]),
      cache: "no-store",
      redirect: "error",
    });
    if (response.status === 401) return { code: "unauthorized" };
    if (response.status === 404 || response.status === 403) return { code: "missing" };
    if (!response.ok) return { code: "unavailable" };
    const payload = analysisSnapshotSchema.safeParse(await response.json());
    return payload.success && payload.data.runId === id
      ? { snapshot: payload.data }
      : { code: "unavailable" };
  } catch {
    return { code: "unavailable" };
  }
}

export function parseRunEvent(raw: unknown) {
  if (typeof raw !== "string" || raw.length > 65_536) return { kind: "invalid" } as const;
  try {
    const payload: unknown = JSON.parse(raw);
    if (
      typeof payload === "object" &&
      payload !== null &&
      "version" in payload &&
      payload.version === 1 &&
      "type" in payload &&
      payload.type === "heartbeat"
    )
      return { kind: "ignored" } as const;
    const result = analysisEventSchema.safeParse(payload);
    if (result.success) return { kind: "snapshot", snapshot: result.data.snapshot } as const;
    // Reconcile unrecognized events as well as malformed terminal snapshots.
    return { kind: "invalid" } as const;
  } catch {
    return { kind: "invalid" } as const;
  }
}

type Listeners = { connected(): void; message(data: unknown): void; disconnected(): void };

export function openRunStream(kind: Exclude<StreamKind, null>, id: string, callbacks: Listeners) {
  const run = encodeURIComponent(id);
  if (kind === "demo") {
    const eventSource = new EventSource(`/api/analyses/${run}/events`);
    eventSource.onopen = callbacks.connected;
    eventSource.onmessage = (event) => callbacks.message(event.data);
    eventSource.onerror = callbacks.disconnected;
    return () => eventSource.close();
  }
  const controller = new AbortController();
  let socket: WebSocket | undefined;
  void (async () => {
    try {
      const response = await fetch(`/api/analyses/${run}/ticket`, {
        method: "POST",
        cache: "no-store",
        signal: controller.signal,
      });
      if (!response.ok) throw new Error("Transport unavailable");
      const payload = (await response.json()) as { ticket?: string; origin?: string };
      if (controller.signal.aborted) return;
      if (!payload.origin || !payload.ticket || !/^[A-Za-z0-9_-]{43}$/.test(payload.ticket))
        throw new Error("Invalid ticket");
      const endpoint = new URL(`/ws/runs/${run}`, payload.origin);
      const loopback = ["127.0.0.1", "[::1]", "localhost"];
      if (
        endpoint.protocol !== "wss:" &&
        !(
          endpoint.protocol === "ws:" &&
          loopback.includes(endpoint.hostname) &&
          loopback.includes(location.hostname)
        )
      )
        throw new Error("Secure WebSocket origin required");
      socket = new WebSocket(endpoint, ["aspire.run.v1", `ticket.${payload.ticket}`]);
      socket.onopen = callbacks.connected;
      socket.onmessage = (event) => callbacks.message(event.data);
      socket.onclose = callbacks.disconnected;
      socket.onerror = callbacks.disconnected;
    } catch {
      if (!controller.signal.aborted) callbacks.disconnected();
    }
  })();
  return () => {
    controller.abort();
    socket?.close();
  };
}
