"use client";

import { useState } from "react";
import type { EmailLink, Failure } from "@/domain/contracts/auth";
import { authRequest } from "@/infrastructure/api/auth-client";

export function useConfirmLink(link: EmailLink) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<Failure>();

  async function confirm() {
    setBusy(true);
    setError(undefined);
    const result = await authRequest("confirm-link", link);
    if (result.ok && result.data.destination) {
      window.location.replace(result.data.destination);
      return;
    }
    setError(result.ok ? { ok: false, code: "server" } : result);
    setBusy(false);
  }

  return { busy, error, confirm };
}
