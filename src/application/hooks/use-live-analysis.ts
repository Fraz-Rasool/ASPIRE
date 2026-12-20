"use client";

import { useEffect, useRef, useState } from "react";
import { applySnapshot, isSettled, type AnalysisSnapshot } from "@/domain/contracts/analysis";
import {
  openRunStream,
  parseRunEvent,
  requestRun,
  type StreamKind,
} from "@/infrastructure/api/analysis-client";

type Connection = "connecting" | "live" | "polling" | "offline" | "closed";
const fallbackMs = 5000;
const maxReconnects = 5;

export function useLiveAnalysis(initial: AnalysisSnapshot, kind: StreamKind) {
  const [run, setRun] = useState(initial);
  const current = useRef(initial);
  const [connection, setConnection] = useState<Connection>(
    isSettled(initial) ? "closed" : "connecting",
  );
  const [access, setAccess] = useState(true);
  const [error, setError] = useState("");
  const [cancelling, setCancelling] = useState(false);
  const [restart, setRestart] = useState(0);
  const cancelRequest = useRef<AbortController | null>(null);

  function accept(snapshot: AnalysisSnapshot) {
    const updated = applySnapshot(current.current, snapshot);
    if (current.current === updated) return;
    current.current = updated;
    setRun(updated);
  }

  const settled = isSettled(run);
  const awaitingResult = run.status === "completed" && !run.result;
  useEffect(() => {
    if (settled) return;
    let disposed = false;
    let stopStream: (() => void) | undefined;
    let socketGeneration = 0;
    let retry: ReturnType<typeof setTimeout> | undefined;
    let handshake: ReturnType<typeof setTimeout> | undefined;
    let watchdog: ReturnType<typeof setTimeout> | undefined;
    let pollTimer: ReturnType<typeof setInterval> | undefined;
    let inFlight = false;
    let attempts = 0;
    let resultChecks = 0;
    let lastRecovery = -Infinity;
    const abort = new AbortController();

    const stopPolling = () => {
      clearInterval(pollTimer);
      pollTimer = undefined;
    };
    const closeStream = () => {
      socketGeneration++;
      stopStream?.();
      stopStream = undefined;
      clearTimeout(handshake);
      clearTimeout(watchdog);
    };
    const end = () => {
      disposed = true;
      abort.abort();
      stopPolling();
      clearTimeout(retry);
      closeStream();
    };

    async function refresh(onOpen = false) {
      if (disposed || inFlight || isSettled(current.current)) return;
      if (awaitingResult && resultChecks++ >= 6) {
        end();
        setConnection("offline");
        setError("The saved result is taking longer than expected. Reconnect to check again.");
        return;
      }
      inFlight = true;
      const response = await requestRun(initial.runId, abort.signal);
      inFlight = false;
      if (disposed) return;
      if ("snapshot" in response) {
        accept(response.snapshot);
        if (!stopStream || onOpen) setConnection(onOpen && stopStream ? "live" : "polling");
        setError("");
      } else if (response.code === "unauthorized" || response.code === "missing") {
        end();
        setAccess(false);
        if (response.code === "unauthorized")
          location.replace(`/sign-in?next=${encodeURIComponent(`/runs/${initial.runId}/live`)}`);
        else location.replace("/dashboard?view=live-runs");
      } else if (!stopStream || onOpen) {
        setConnection("offline");
        setError("Updates are temporarily unavailable. Your last confirmed progress is shown.");
      }
    }

    function fallback() {
      if (disposed || isSettled(current.current)) return;
      closeStream();
      setConnection("polling");
      if (!pollTimer) pollTimer = setInterval(() => void refresh(), fallbackMs);
      if (kind && !awaitingResult && attempts < maxReconnects) {
        clearTimeout(retry);
        retry = setTimeout(connect, Math.min(12_000, 1500 * 2 ** attempts++));
      }
    }

    function connect() {
      if (!kind || disposed || isSettled(current.current)) return;
      const generation = ++socketGeneration;
      const active = () => !disposed && generation === socketGeneration;
      try {
        stopStream = openRunStream(kind, initial.runId, {
          connected() {
            if (!active()) return;
            clearTimeout(handshake);
            stopPolling();
            setConnection("live");
            void refresh(true);
            // Periodically recheck ownership/session and reconcile quiet connections.
            watchdog = setTimeout(fallback, 30_000);
          },
          message(data) {
            if (!active()) return;
            const event = parseRunEvent(data);
            if (event.kind === "snapshot") {
              if (event.snapshot.runId !== initial.runId) return;
              accept(event.snapshot);
              setError("");
            } else if (event.kind === "invalid" && Date.now() - lastRecovery >= fallbackMs) {
              lastRecovery = Date.now();
              void refresh(true);
            }
          },
          disconnected() {
            if (active()) fallback();
          },
        });
        handshake = setTimeout(fallback, 7000);
      } catch {
        fallback();
      }
    }

    if (kind && !awaitingResult) connect();
    else {
      fallback();
      void refresh();
    }
    return end;
  }, [initial, kind, restart, settled, awaitingResult]);

  useEffect(() => () => cancelRequest.current?.abort(), []);

  async function cancel() {
    if (cancelRequest.current || isSettled(current.current)) return false;
    const abort = new AbortController();
    cancelRequest.current = abort;
    setCancelling(true);
    setError("");
    const response = await requestRun(initial.runId, abort.signal, "POST");
    if (abort.signal.aborted) return false;
    cancelRequest.current = null;
    setCancelling(false);
    if ("snapshot" in response) {
      accept(response.snapshot);
      return true;
    }
    if (response.code === "unauthorized")
      location.replace(`/sign-in?next=${encodeURIComponent(`/runs/${initial.runId}/live`)}`);
    else if (response.code === "missing") location.replace("/dashboard?view=live-runs");
    else setError("Cancellation could not be confirmed. Updates will continue.");
    return false;
  }

  return {
    run,
    access,
    connection: settled ? "closed" : connection,
    error,
    cancelling,
    cancel,
    reconnect: () => setRestart((x) => x + 1),
  };
}
