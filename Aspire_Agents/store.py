from uuid import uuid4

from psycopg.types.json import Jsonb

from Aspire_Global_RAG import config


async def claim(pool):
    async with pool.connection() as c:
        return await (
            await c.execute(
                """
          WITH candidate AS (
            SELECT id FROM agents.runs WHERE policy->>'mode'=%s AND (NOT %s OR (policy->>'evaluation'='true' AND policy->>'pin'=%s)) AND (status='queued' OR
            (status='running' AND lease_until<now())) ORDER BY created
            LIMIT 1 FOR UPDATE SKIP LOCKED)
          UPDATE agents.runs a SET owner=%s, lease_until=now()+interval '60 seconds',
            status='running',attempts=attempts+1 FROM candidate,rag.runs r
          WHERE a.id=candidate.id AND r.id=a.rag_run_id
          RETURNING a.*,r.output""",
                (config.AGENT_LLM_MODE, config.EVALUATION_MODE, config.PIN, uuid4()),
            )
        ).fetchone()


async def save(pool, job, result, packet):
    async with pool.connection() as c:
        await c.execute(
            """INSERT INTO agents.outputs(run_id,role,result,packet)
          SELECT id,%s,%s,%s FROM agents.runs WHERE id=%s AND owner=%s AND status='running'
          ON CONFLICT DO NOTHING""",
            (
                result.role,
                Jsonb(result.model_dump(mode="json")),
                Jsonb(packet.model_dump(mode="json")),
                job["id"],
                job["owner"],
            ),
        )


async def results(c, run):
    rows = await (
        await c.execute(
            "SELECT role,result,packet FROM agents.outputs WHERE run_id=%s ORDER BY role",
            (run,),
        )
    ).fetchall()
    return {r["role"]: dict(r["result"], packet=r["packet"]) for r in rows}


async def finish(pool, job):
    async with pool.connection() as c:
        outputs = await results(c, job["id"])
        valid = sum(v["status"] != "failed" for v in outputs.values())
        status = "complete" if valid == 4 else "partial" if valid else "failed"
        await c.execute(
            "UPDATE agents.runs SET status=%s,finished=now(),lease_until=NULL WHERE id=%s AND owner=%s",
            (status, job["id"], job["owner"]),
        )
