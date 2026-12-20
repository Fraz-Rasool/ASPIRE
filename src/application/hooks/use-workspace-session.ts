"use client";

import { useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import type { Failure } from "@/domain/contracts/auth";
import { authRequest } from "@/infrastructure/api/auth-client";

const UPDATE_INTERVAL = 60_000;
const TRAILING_UPDATE_MS = 1_500;
const SESSION_CHANNEL = "aspire-session";

export function useWorkspaceSession(expiresAt: number) {
  const [renewedDeadline, setRenewedDeadline] = useState(0);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<Failure>();
  const signingOut = useRef(false);
  const deadline = Math.max(expiresAt, renewedDeadline);
  const router = useRouter();

  useEffect(() => {
    let lastUpdate = 0;
    let timer: number | undefined;
    let pending = false;
    let disposed = false;

    async function recordActivity() {
      if (pending || disposed || signingOut.current) return;
      window.clearTimeout(timer);
      lastUpdate = Date.now();
      pending = true;
      const result = await authRequest("activity");
      pending = false;
      if (disposed || signingOut.current) return;
      if (result.ok && result.data.expiresAt) setRenewedDeadline(result.data.expiresAt);
      if (!result.ok && result.code === "unauthorized") {
        window.location.replace("/sign-in");
      }
    }

    function onInteraction() {
      if (document.hidden) return;
      window.clearTimeout(timer);
      if (Date.now() - lastUpdate >= UPDATE_INTERVAL) {
        void recordActivity();
      } else {
        timer = window.setTimeout(recordActivity, TRAILING_UPDATE_MS);
      }
    }

    window.addEventListener("pointerdown", onInteraction);
    window.addEventListener("keydown", onInteraction);
    return () => {
      disposed = true;
      window.clearTimeout(timer);
      window.removeEventListener("pointerdown", onInteraction);
      window.removeEventListener("keydown", onInteraction);
    };
  }, []);

  useEffect(() => {
    const verify = () => {
      if (Date.now() >= deadline) router.refresh();
    };
    const timeout = window.setTimeout(verify, Math.max(0, deadline - Date.now()));
    const restore = (event: PageTransitionEvent) => {
      if (event.persisted) window.location.reload();
    };
    window.addEventListener("pageshow", restore);
    window.addEventListener("focus", verify);
    const channel =
      typeof BroadcastChannel === "undefined" ? null : new BroadcastChannel(SESSION_CHANNEL);
    if (channel) {
      channel.onmessage = (event: MessageEvent<unknown>) => {
        if (event.data === "signed-out") window.location.replace("/");
      };
    }
    return () => {
      window.clearTimeout(timeout);
      window.removeEventListener("focus", verify);
      window.removeEventListener("pageshow", restore);
      channel?.close();
    };
  }, [deadline, router]);

  async function signOut() {
    if (signingOut.current) return;
    signingOut.current = true;
    setError(undefined);
    setBusy(true);
    const result = await authRequest("sign-out");
    if (result.ok) {
      if (typeof BroadcastChannel !== "undefined") {
        const channel = new BroadcastChannel(SESSION_CHANNEL);
        channel.postMessage("signed-out");
        channel.close();
      }
      // A document navigation drops the protected page and its client state.
      window.location.replace(result.data.destination ?? "/");
      return;
    }
    signingOut.current = false;
    setError(result);
    setBusy(false);
  }

  return { busy, error, signOut };
}
