import { NextRequest, NextResponse } from "next/server";
import { analysisContext } from "@/application/use-cases/analysis";
import { runIdSchema } from "@/domain/contracts/analysis";
import { getConfig } from "@/lib/config/env";

export const dynamic = "force-dynamic";
const headers = { "Cache-Control": "private, no-store" };
type Params = { params: Promise<{ runId: string }> };

function reply(status: number, data: unknown) {
  return NextResponse.json(data, { status, headers });
}

async function readRun(id: string) {
  const { session, repository } = await analysisContext();
  if (!session) return { response: reply(401, { code: "unauthorized" }) };
  if (!repository) return { response: reply(503, { code: "unavailable" }) };
  let run;
  try {
    run = runIdSchema.safeParse(id).success ? await repository.get(id) : undefined;
  } catch {
    return { response: reply(503, { code: "unavailable" }) };
  }
  if (!run) return { response: reply(404, { code: "missing" }) };
  return { run, repository };
}

export async function GET(_request: NextRequest, { params }: Params) {
  const { runId } = await params;
  const result = await readRun(runId);
  return result.response ?? reply(200, result.run);
}

export async function POST(request: NextRequest, { params }: Params) {
  const { runId } = await params;
  if (request.headers.get("origin") !== getConfig().origin)
    return reply(403, { code: "forbidden" });
  const result = await readRun(runId);
  if (result.response) return result.response;
  if (!result.run.cancellationSupported) return reply(409, { code: "unsupported" });
  try {
    const run = await result.repository.cancel(runId);
    return run ? reply(200, run) : reply(404, { code: "missing" });
  } catch {
    return reply(503, { code: "unavailable" });
  }
}
