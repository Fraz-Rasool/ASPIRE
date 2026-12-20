import { NextRequest } from "next/server";
import { analysisContext } from "@/application/use-cases/analysis";
import { isSettled, runIdSchema } from "@/domain/contracts/analysis";
import { demoStreamInterrupted } from "@/infrastructure/mocks/analysis";

export const dynamic = "force-dynamic";
const headers = { "Cache-Control": "private, no-store, no-transform" };

export async function GET(
  request: NextRequest,
  { params }: { params: Promise<{ runId: string }> },
) {
  const { session, repository } = await analysisContext();
  const fail = (status: number) => new Response(null, { status, headers });
  if (!session) return fail(401);
  if (!repository) return fail(503);
  const id = (await params).runId;
  if (!runIdSchema.safeParse(id).success || !(await repository.get(id))) return fail(404);
  const owner = session.user.id;
  if (demoStreamInterrupted(owner, id)) return fail(503);

  const encoder = new TextEncoder();
  const until = Math.min(session.expiresAt, Date.now() + 25_000);
  let timer: ReturnType<typeof setTimeout> | undefined;
  let stop = () => {};
  let cancel = () => {};
  const stream = new ReadableStream<Uint8Array>({
    start(controller) {
      let closed = false;
      let revision = -1;
      let lastMessage = 0;
      cancel = () => {
        closed = true;
        clearTimeout(timer);
        request.signal.removeEventListener("abort", stop);
      };
      stop = () => {
        if (closed) return;
        cancel();
        controller.close();
      };
      async function emit() {
        if (closed) return;
        const now = Date.now();
        if (now >= until || demoStreamInterrupted(owner, id)) return stop();
        const snapshot = await repository!.get(id);
        if (closed) return;
        if (!snapshot) return stop();
        if (snapshot.revision !== revision) {
          controller.enqueue(
            encoder.encode(
              `data: ${JSON.stringify({ version: 1, type: "snapshot", snapshot })}\n\n`,
            ),
          );
          revision = snapshot.revision;
          lastMessage = now;
        } else if (now - lastMessage >= 4000) {
          controller.enqueue(encoder.encode(": keep-alive\n\n"));
          lastMessage = now;
        }
        if (isSettled(snapshot)) return stop();
        timer = setTimeout(() => void emit().catch(stop), 500);
      }
      request.signal.addEventListener("abort", stop, { once: true });
      if (request.signal.aborted) return stop();
      void emit().catch(stop);
    },
    cancel() {
      cancel();
    },
  });
  return new Response(stream, {
    headers: { ...headers, "Content-Type": "text/event-stream", "X-Accel-Buffering": "no" },
  });
}
