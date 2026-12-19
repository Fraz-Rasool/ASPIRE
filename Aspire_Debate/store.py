from uuid import uuid4

from psycopg.types.json import Jsonb

from Aspire_Global_RAG import config

from .configuration import ACTIVE


async def claim(pool):
    async with pool.connection() as c:
        return await (
            await c.execute(
                """
        WITH candidate AS (
          SELECT id FROM agents.debate_runs
          WHERE policy->>'mode'=%s AND (policy->>'evaluation')::boolean=%s
            AND policy->>'prompt'=%s AND (NOT %s OR policy->>'pin'=%s)
            AND (status='queued' OR (status='running' AND lease_until<now()))
          ORDER BY created LIMIT 1 FOR UPDATE SKIP LOCKED)
        UPDATE agents.debate_runs d SET status='running',owner=%s,
          lease_until=now()+interval '60 seconds', attempts=attempts+1
        FROM candidate WHERE d.id=candidate.id RETURNING d.*""",
                (
                    ACTIVE["mode"],
                    ACTIVE["evaluation"],
                    ACTIVE["prompt"],
                    ACTIVE["evaluation"],
                    config.PIN,
                    uuid4(),
                ),
            )
        ).fetchone()


async def events(c, run):
    return await (
        await c.execute(
            "SELECT round,stage,payload,created FROM agents.debate_events WHERE run_id=%s ORDER BY round,created,stage",
            (run,),
        )
    ).fetchall()


async def record(pool, job, number, stage, value):
    async with pool.connection() as c:
        saved = await c.execute(
            """
        INSERT INTO agents.debate_events(run_id,round,stage,payload)
        SELECT id,%s,%s,%s FROM agents.debate_runs WHERE id=%s AND owner=%s AND status='running'
        ON CONFLICT DO NOTHING""",
            (number, stage, Jsonb(value), job["id"], job["owner"]),
        )
        if not saved.rowcount:
            raise RuntimeError("Lost lease or duplicate event")


async def finish(pool, job, output=None, error=None):
    async with pool.connection() as c:
        await c.execute(
            """UPDATE agents.debate_runs SET output=%s,error=%s,
           status=%s,finished=now(),lease_until=NULL WHERE id=%s AND owner=%s AND status='running'""",
            (
                Jsonb(output) if output else None,
                error,
                "failed" if error else "complete",
                job["id"],
                job["owner"],
            ),
        )
