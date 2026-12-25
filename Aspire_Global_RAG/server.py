"""Single local worker per process. Database claims are safe across restarts."""

import asyncio
import logging
import os
import sys
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from psycopg.types.json import Jsonb
from starlette.middleware.trustedhost import TrustedHostMiddleware

from Aspire_Agents.api import router as agents_router
from Aspire_Debate.api import router as debate_router
from Aspire_Debate.configuration import ACTIVE as debate_settings
from Aspire_Simulation.api import router as simulation_router
from . import config as cfg
from . import db, graph, package
from .scenario import ASSUMPTIONS, CONSTRAINTS, Scenario

POLICY = dict(
    version=cfg.VERSION,
    mode=cfg.LLM_MODE,
    evaluation=cfg.EVALUATION_MODE,
    pin=cfg.PIN,
    external=cfg.EXTERNAL,
    prompt=cfg.PROMPT,
    evidence_policy=cfg.EVIDENCE_POLICY,
)
PREFIX = "/api/global-rag"


async def worker(pool, compiled):
    owner = uuid.uuid4()

    async def execute(sql, args=()):
        async with pool.connection() as c:
            cur = await c.execute(sql, args)
            if cur.description:
                return await cur.fetchone()

    while True:
        await execute(
            "UPDATE rag.runs SET status='failed',error='DeadlineExceeded',finished=now() WHERE status IN ('queued','running') AND deadline<=now()"
        )
        row = await execute(
            """WITH next AS (SELECT id FROM rag.runs WHERE (status='queued' OR (status='running' AND lease_until<now())) AND policy=%s ORDER BY created LIMIT 1 FOR UPDATE SKIP LOCKED)
            UPDATE rag.runs r SET status='running',owner=%s,lease_until=now()+interval '30 seconds' FROM next WHERE r.id=next.id RETURNING r.*""",
            (Jsonb(POLICY), owner),
        )
        if not row:
            await asyncio.sleep(0.7)
            continue
        run = str(row["id"])

        async def heartbeat():
            while True:
                await asyncio.sleep(8)
                await execute(
                    "UPDATE rag.runs SET lease_until=now()+interval '30 seconds' WHERE id=%s AND owner=%s AND status='running'",
                    (run, owner),
                )

        beat = asyncio.create_task(heartbeat())
        try:
            config = {"configurable": {"thread_id": run}}
            async with asyncio.timeout(
                (row["deadline"] - datetime.now(timezone.utc)).total_seconds()
            ):
                state = await compiled.aget_state(config)
                if state.values.get("output"):
                    result = state.values
                else:
                    result = await compiled.ainvoke(
                        None
                        if state.next
                        else dict(
                            run=run,
                            scenario=row["input"],
                            deadline=row["deadline"].timestamp(),
                        ),
                        config,
                    )
                output = result["output"]
                await execute(
                    "UPDATE rag.runs SET status='complete',output=%s,finished=now() WHERE id=%s AND owner=%s AND status='running'",
                    (Jsonb(output), run, owner),
                )
        except Exception as exc:
            logging.error("Run %s failed (%s)", run, type(exc).__name__)
            await execute(
                "UPDATE rag.runs SET status='failed',error=%s,finished=now() WHERE id=%s AND owner=%s AND status='running'",
                (type(exc).__name__, run, owner),
            )
        finally:
            beat.cancel()
            await asyncio.gather(beat, return_exceptions=True)


@asynccontextmanager
async def lifespan(app):
    async with db.resources() as (pool, saver):
        app.state.pool = pool

        async def deliver(s):
            return await package.package(pool, s)

        from . import external, publishers

        async def discover(s):
            return await external.discover(pool, s, publishers.review)

        compiled = graph.build(pool, saver, deliver, discover if cfg.EXTERNAL else None)
        task = asyncio.create_task(worker(pool, compiled))
        app.state.worker = task
        from Aspire_Agents.worker import worker as run_agents

        from Aspire_Debate.worker import worker as run_debates

        agent_task = asyncio.create_task(run_agents(pool))
        debate_task = asyncio.create_task(run_debates(pool))
        try:
            yield
        finally:
            for background in (debate_task, agent_task, task):
                background.cancel()
            await asyncio.gather(task, agent_task, debate_task, return_exceptions=True)


app = FastAPI(title="ASPIRE Global RAG", lifespan=lifespan)
app.include_router(agents_router)
app.include_router(debate_router)
app.include_router(simulation_router)
app.add_middleware(
    TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "testserver"]
)


@app.get("/", include_in_schema=False)
async def inspector():
    return FileResponse(Path(__file__).with_name("inspect.html"))


@app.get("/simulation", include_in_schema=False)
async def simulation_inspector():
    return FileResponse(Path(__file__).resolve().parents[1] / "Aspire_Simulation" / "inspect.html")


@app.get(PREFIX + "/example")
async def example():
    return FileResponse(Path(__file__).with_name("examples") / "perfumes.json")


@app.get(PREFIX + "/catalog")
async def catalog():
    return dict(
        assumptions=ASSUMPTIONS,
        constraints=CONSTRAINTS,
        custom=True,
        agent_mode=cfg.AGENT_LLM_MODE,
        debate_rounds=debate_settings["max_rounds"],
        debate_mode=debate_settings["mode"],
        policy=POLICY,
        worker_running=not app.state.worker.done(),
    )


@app.post(PREFIX + "/runs", status_code=202)
async def submit(
    s: Scenario, idempotency_key: str | None = Header(default=None, max_length=120)
):
    if app.state.worker.done():
        raise HTTPException(503, "Worker unavailable")
    async with app.state.pool.connection() as c:
        item = await (
            await c.execute(
                """INSERT INTO rag.runs(id,request_key,input,policy,status,deadline) VALUES(%s,%s,%s,%s,'queued',now()+interval '180 seconds')
        ON CONFLICT(request_key) DO UPDATE SET request_key=excluded.request_key RETURNING id,input,policy""",
                (uuid.uuid4(), idempotency_key, Jsonb(s.model_dump()), Jsonb(POLICY)),
            )
        ).fetchone()
        if item["input"] != s.model_dump() or item["policy"] != POLICY:
            raise HTTPException(409, "Key already used for another request")
        return {"run_id": item["id"], "url": PREFIX + "/runs/" + str(item["id"])}


@app.get(PREFIX + "/runs/{run_id}")
async def inspect(run_id: uuid.UUID):
    async with app.state.pool.connection() as c:
        row = await (
            await c.execute(
                "SELECT id,status,created,finished,policy,output,error FROM rag.runs WHERE id=%s",
                (run_id,),
            )
        ).fetchone()
        if not row:
            raise HTTPException(404, "No such run")
        return row


if __name__ == "__main__":
    import uvicorn

    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    os.environ.setdefault("LITELLM_LOCAL_MODEL_COST_MAP", "True")
    db.migrate()
    asyncio.run(
        uvicorn.Server(
            uvicorn.Config(
                app, host="127.0.0.1", port=int(os.getenv("RAG_PORT", "8001"))
            )
        ).serve()
    )
