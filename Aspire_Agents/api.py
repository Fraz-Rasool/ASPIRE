from uuid import UUID, uuid4

from fastapi import APIRouter, Header, HTTPException, Request
from psycopg.types.json import Jsonb

from Aspire_Common.llm_gateway import paid_ready, routes
from Aspire_Global_RAG import config

from .adapter import packets
from .contracts import Start
from .runner import PROMPT_VERSION
from .store import results

router = APIRouter(prefix="/api/agents")


@router.post("/runs", status_code=202)
async def submit(
    request: Request,
    body: Start,
    idempotency_key: str = Header(min_length=1, max_length=120),
    pin: str = Header(default="", alias="X-Evaluation-Model"),
):
    async with request.app.state.pool.connection() as c, c.transaction():
        parent = await (
            await c.execute(
                "SELECT status,output,policy FROM rag.runs WHERE id=%s",
                (body.rag_run_id,),
            )
        ).fetchone()
        if not parent:
            raise HTTPException(404, "Unknown RAG run")
        if parent["status"] != "complete":
            raise HTTPException(409, "Wait for a complete RAG run")
        try:
            packets(parent["output"])
        except (KeyError, TypeError, ValueError):
            raise HTTPException(422, "Invalid saved packet")
        policy = parent["policy"].copy()
        mode = config.AGENT_LLM_MODE
        if policy.get("evaluation") and (
            not policy.get("pin") or mode != policy.get("mode")
        ):
            raise HTTPException(409, "Evaluation requires the original provider policy")
        if policy.get("pin") and not routes(mode, policy["pin"]):
            raise HTTPException(409, "Agent mode incompatible with pinned parent")
        policy.update(mode=mode, agent_prompt=PROMPT_VERSION)
        if config.EVALUATION_MODE and (
            not policy.get("evaluation") or policy.get("pin") != config.PIN
        ):
            raise HTTPException(409, "Evaluation requires matching pinned parent")
        if pin:
            if policy.get("pin") not in ("", None, pin) or not routes(mode, pin):
                raise HTTPException(422, "Incompatible pin")
            policy["pin"] = pin
        if mode == "paid" and not paid_ready(policy.get("pin", "")):
            raise HTTPException(
                503,
                "Configure PAID_ROUTES, credentials and MONTHLY_USD for paid agents",
            )
        row = await (
            await c.execute(
                """INSERT INTO agents.runs(id,rag_run_id,request_key,policy,use_playbooks)
        VALUES(%s,%s,%s,%s,%s) ON CONFLICT(request_key) DO UPDATE SET request_key=excluded.request_key
        RETURNING id,rag_run_id,policy,use_playbooks""",
                (
                    uuid4(),
                    body.rag_run_id,
                    idempotency_key,
                    Jsonb(policy),
                    body.use_playbooks,
                ),
            )
        ).fetchone()
        if (
            dict(
                row["policy"],
                agent_prompt=row["policy"].get("agent_prompt", PROMPT_VERSION),
            )
            != policy
            or row["rag_run_id"] != body.rag_run_id
            or row["use_playbooks"] != body.use_playbooks
        ):
            raise HTTPException(409, "Key already used for another analysis")
        return {"agent_run_id": row["id"], "url": "/api/agents/runs/" + str(row["id"])}


@router.get("/runs/{run}")
async def inspect(request: Request, run: UUID):
    async with request.app.state.pool.connection() as c:
        row = await (
            await c.execute(
                "SELECT id,rag_run_id,status,created,finished,policy,use_playbooks FROM agents.runs WHERE id=%s",
                (run,),
            )
        ).fetchone()
        if not row:
            raise HTTPException(404, "Unknown agent run")
        row["roles"] = await results(c, run)
        row["usage"] = await (
            await c.execute(
                "SELECT call_id,model,status,tokens,resource,actual FROM usage.calls WHERE run_id=%s AND call_id LIKE %s",
                (row["rag_run_id"], str(run) + "-%"),
            )
        ).fetchall()
        return row
