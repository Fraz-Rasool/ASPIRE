import { requestRunTicket } from "@/infrastructure/repositories/fastapi-analysis";
import { runIdSchema } from "@/domain/contracts/analysis";
import { getConfig } from "@/lib/config/env";

export async function POST(request: Request, { params }: { params: Promise<{ runId: string }> }) {
  const { runId } = await params;
  const config = getConfig();
  const headers = { "Cache-Control": "private, no-store" };
  if (request.headers.get("origin") !== config.origin)
    return Response.json({ code: "forbidden" }, { status: 403, headers });
  if (
    config.mode !== "fastapi" ||
    !config.ASPIRE_WS_ORIGIN ||
    !runIdSchema.safeParse(runId).success
  )
    return Response.json({ code: "missing" }, { status: 404, headers });
  const result = await requestRunTicket(runId);
  if (result.ok)
    return Response.json({ ...result.data, origin: config.ASPIRE_WS_ORIGIN }, { headers });
  return Response.json(
    { code: result.code },
    {
      status: result.code === "missing" ? 404 : result.code === "unauthorized" ? 401 : 503,
      headers,
    },
  );
}
