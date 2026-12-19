from uuid import UUID, uuid4

from fastapi import APIRouter, Header, HTTPException, Request
from psycopg.types.json import Jsonb

from Aspire_Agents.store import results

from . import store
from .contracts import Start
from .provider import policy_for
from .recovery import prepare

router = APIRouter(prefix="/api/debate")


async def submit_job(c, parent, key):
    row = await (
        await c.execute(
            """SELECT a.status,a.rag_run_id,a.policy,r.output
        FROM agents.runs a JOIN rag.runs r ON r.id=a.rag_run_id WHERE a.id=%s""",
            (parent,),
        )
    ).fetchone()
    if not row:
        raise HTTPException(404, "Unknown agent run")
    if row["status"] in ("queued", "running"):
        raise HTTPException(409, "Wait for the agent run to finish")
    try:
        inputs = prepare(row["output"], await results(c, parent))
    except (ValueError, TypeError, KeyError) as exc:
        raise HTTPException(
            422, "Need at least two valid positions on one saved proposal"
        ) from exc
    try:
        policy = policy_for(row["policy"])
        original_mode = row["policy"].get("mode", "free")
        if inputs["retry_packets"]:
            if policy["mode"] == "fallback":
                policy["retry_mode"] = original_mode
            elif original_mode not in (policy["mode"], "fallback"):
                inputs["recovery"] = {
                    role: "incompatible_mode" for role in inputs["retry_packets"]
                }
                inputs["retry_packets"] = {}
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(503, str(exc)) from exc
    saved = await (
        await c.execute(
            """INSERT INTO agents.debate_runs
        (id,agent_run_id,rag_run_id,request_key,policy,inputs)
        VALUES(%s,%s,%s,%s,%s,%s)
        ON CONFLICT(request_key) DO UPDATE SET request_key=excluded.request_key
        RETURNING id,agent_run_id,policy""",
            (uuid4(), parent, row["rag_run_id"], key, Jsonb(policy), Jsonb(inputs)),
        )
    ).fetchone()
    if saved["agent_run_id"] != parent or saved["policy"] != policy:
        raise HTTPException(409, "Key already used with a different input or policy")
    return {"debate_run_id": saved["id"], "url": "/api/debate/runs/" + str(saved["id"])}


@router.post("/runs", status_code=202)
async def submit(
    request: Request,
    body: Start,
    idempotency_key: str = Header(min_length=1, max_length=120),
):
    async with request.app.state.pool.connection() as c, c.transaction():
        return await submit_job(c, body.agent_run_id, idempotency_key)


@router.get("/runs/{run}")
async def inspect(request: Request, run: UUID):
    async with request.app.state.pool.connection() as c:
        row = await (
            await c.execute(
                """SELECT id,agent_run_id,rag_run_id,policy,status,created,finished,
            inputs->'proposal' AS proposal,inputs->'positions' AS initial, inputs->'excluded' AS excluded,
            inputs->'recovery' AS recovery,inputs->'recovered' AS recovered,
            output,error FROM agents.debate_runs WHERE id=%s""",
                (run,),
            )
        ).fetchone()
        if not row:
            raise HTTPException(404, "Unknown debate")
        row["events"] = await store.events(c, run)
        row["round"] = max((e["round"] for e in row["events"]), default=0)
        row["usage"] = await (
            await c.execute(
                """SELECT model,status,call_id,tokens,resource,actual FROM usage.calls
        WHERE run_id=%s AND call_id LIKE %s ORDER BY created""",
                (row["rag_run_id"], f"m7-{run}-%"),
            )
        ).fetchall()
        return row
