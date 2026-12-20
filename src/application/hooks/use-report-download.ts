"use client";

import { useEffect, useRef, useState } from "react";
import { recognizedPdf } from "@/domain/contracts/report";

export function useReportDownload(runId: string) {
  const [pending, setPending] = useState(false);
  const [message, setMessage] = useState("");
  const controller = useRef<AbortController | null>(null);

  useEffect(() => () => controller.current?.abort(), []);
  async function download() {
    if (controller.current) return false;
    const request = new AbortController();
    controller.current = request;
    setPending(true);
    setMessage("");
    try {
      const response = await fetch(`/api/analyses/${runId}/report?format=pdf`, {
        cache: "no-store",
        redirect: "error",
        signal: AbortSignal.any([request.signal, AbortSignal.timeout(30_000)]),
      });
      if (!response.ok) {
        setMessage(
          response.status === 401
            ? "Your session ended. Sign in again to download the report."
            : response.status === 409
              ? "This analysis is not ready to export."
              : "The report could not be downloaded. Try again.",
        );
        return false;
      }
      if (
        response.headers.get("content-type")?.split(";")[0]?.trim() !== "application/pdf" ||
        !response.body ||
        Number(response.headers.get("content-length")) > 20 * 1024 * 1024
      ) {
        setMessage("The server returned an invalid PDF. Try again.");
        return false;
      }
      const reader = response.body.getReader();
      const chunks: Uint8Array<ArrayBuffer>[] = [];
      let length = 0;
      try {
        for (;;) {
          const { done, value } = await reader.read();
          if (done) break;
          length += value.byteLength;
          if (length > 20 * 1024 * 1024) {
            await reader.cancel();
            setMessage("The server returned an oversized PDF.");
            return false;
          }
          chunks.push(Uint8Array.from(value));
        }
      } finally {
        reader.releaseLock();
      }
      const blob = new Blob(chunks, { type: "application/pdf" });
      if (!recognizedPdf(new Uint8Array(await blob.arrayBuffer()))) {
        setMessage("The server returned an invalid PDF. Try again.");
        return false;
      }
      if (request.signal.aborted) return false;
      const filename =
        /filename="(aspire-(?:example-)?\d{4}-\d{2}-\d{2}-[0-9a-f]{8}\.pdf)"/.exec(
          response.headers.get("content-disposition") ?? "",
        )?.[1] ?? "aspire-analysis.pdf";
      const url = URL.createObjectURL(blob);
      const anchor = document.createElement("a");
      anchor.href = url;
      anchor.download = filename;
      document.body.append(anchor);
      anchor.click();
      anchor.remove();
      window.setTimeout(() => URL.revokeObjectURL(url), 1000);
      return true;
    } catch {
      if (!request.signal.aborted)
        setMessage("The report could not be downloaded. Check your connection and try again.");
      return false;
    } finally {
      if (controller.current === request) {
        controller.current = null;
        setPending(false);
      }
    }
  }
  return {
    pending,
    message,
    download,
    cancel: () => controller.current?.abort(),
    clear: () => setMessage(""),
  };
}
