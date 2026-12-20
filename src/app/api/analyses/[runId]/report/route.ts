import { backendReport } from "@/infrastructure/repositories/fastapi-analysis";
import { loadCompletedResult } from "@/application/use-cases/analysis";
import { runIdSchema } from "@/domain/contracts/analysis";
import { recognizedPdf, reportFilename } from "@/domain/contracts/report";

const maximumBytes = 20_000_000;

async function boundedPdf(response: Response) {
  const size = Number(response.headers.get("content-length"));
  if (!Number.isInteger(size) || size < 32 || size > maximumBytes || !response.body) return null;
  const reader = response.body.getReader();
  const data = new Uint8Array(size);
  let offset = 0;
  try {
    while (true) {
      const chunk = await reader.read();
      if (chunk.done) return offset === size ? data : null;
      if (offset + chunk.value.length > size) {
        void reader.cancel().catch(() => undefined);
        return null;
      }
      data.set(chunk.value, offset);
      offset += chunk.value.length;
    }
  } finally {
    reader.releaseLock();
  }
}

export const runtime = "nodejs";
export const dynamic = "force-dynamic";
const headers = { "Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff" };
const fail = (status: number, code: string) => Response.json({ code }, { status, headers });

export async function GET(request: Request, { params }: { params: Promise<{ runId: string }> }) {
  const { runId } = await params;
  if (!runIdSchema.safeParse(runId).success) return fail(404, "missing");
  const search = new URL(request.url).searchParams;
  if (search.get("format") !== "pdf") return fail(400, "format");
  try {
    const state = await loadCompletedResult(runId, "", false);
    switch (state.status) {
      case "unauthorized":
        return fail(401, "unauthorized");
      case "not-found":
      case "missing":
        return fail(404, "missing");
      case "unavailable":
        return fail(503, "unavailable");
      case "ready": {
        if (!state.result.scenario) return fail(409, "missing-snapshot");
        let buffer: Uint8Array;
        if (state.result.source === "backend") {
          const upstream = await backendReport(runId);
          if (!upstream?.ok || !upstream.headers.get("content-type")?.startsWith("application/pdf"))
            return fail(
              upstream?.status === 401 ? 401 : upstream?.status === 404 ? 404 : 503,
              "unavailable",
            );
          const bytes = await boundedPdf(upstream);
          if (!bytes) return fail(503, "invalid-report");
          buffer = bytes;
        } else {
          const { renderDemoReport } = await import("@/infrastructure/reports/demo-pdf");
          buffer = await renderDemoReport(state.result);
        }
        if (!recognizedPdf(buffer)) return fail(500, "invalid-report");
        return new Response(Uint8Array.from(buffer), {
          headers: {
            ...headers,
            "Content-Type": "application/pdf",
            "Content-Disposition": `attachment; filename="${reportFilename(state.result)}"`,
            "Content-Length": String(buffer.length),
          },
        });
      }
      default:
        return fail(409, "not-ready");
    }
  } catch {
    return fail(500, "unavailable");
  }
}
