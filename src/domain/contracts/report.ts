import type { AnalysisResult } from "./result";

export function reportFilename(
  result: Pick<AnalysisResult, "runId" | "completedAt" | "source" | "fixture">,
) {
  return `aspire-${result.source === "demo" || result.fixture ? "example-" : ""}${result.completedAt.slice(0, 10)}-${result.runId.slice(0, 8)}.pdf`;
}

export function recognizedPdf(bytes: Uint8Array) {
  if (bytes.length < 32 || bytes.length > 20 * 1024 * 1024) return false;
  const decoder = new TextDecoder();
  return (
    /^%PDF-\d\.\d[\r\n]/.test(decoder.decode(bytes.slice(0, 9))) &&
    /%%EOF\s*$/.test(decoder.decode(bytes.slice(-128)))
  );
}

export const reportSections = [
  "Business scenario and analyzed inputs",
  "Recommendation and explanation",
  "Decision confidence",
  "Market trend and evidence",
  "Business risk and mitigations",
  "Outcome simulation",
  "Agent perspectives",
] as const;
