"""Persist the result and its three case rows in the caller's transaction."""

from psycopg.types.json import Jsonb

from .contracts import Result


class KeyConflict(ValueError):
    pass


async def read(conn, run_id):
    row = await (
        await conn.execute(
            "SELECT payload FROM agents.simulation_runs WHERE id=%s", (run_id,)
        )
    ).fetchone()
    if not row:
        return None
    payload = row["payload"]
    if payload["outcome"]:
        rows = await (
            await conn.execute(
                """SELECT payload FROM agents.simulation_cases WHERE run_id=%s
           ORDER BY CASE name WHEN 'pessimistic' THEN 1 WHEN 'expected' THEN 2 ELSE 3 END""",
                (run_id,),
            )
        ).fetchall()
        payload["outcome"]["cases"] = [r["payload"] for r in rows]
    return Result.model_validate(payload)


async def previous(conn, key, request):
    row = await (
        await conn.execute(
            "SELECT id FROM agents.simulation_runs WHERE request_key=%s", (key,)
        )
    ).fetchone()
    if row:
        saved = await read(conn, row["id"])
        if saved.prepared.request != request:
            raise KeyConflict("Key already used with different inputs")
        return saved


async def insert(conn, key, result):
    if conn.autocommit and conn.info.transaction_status == 0:
        raise RuntimeError("Simulation writes require a transaction")
    req = result.prepared.request
    run = result.simulation_run_id
    payload = result.model_dump(mode="json", exclude={"outcome": {"cases"}})
    cur = await conn.execute(
        """INSERT INTO agents.simulation_runs(id,debate_run_id,request_key,status,payload)
        VALUES(%s,%s,%s,%s,%s) ON CONFLICT(request_key) DO NOTHING""",
        (run, req.debate_run_id, key, result.status, Jsonb(payload)),
    )
    if not cur.rowcount:
        return await previous(conn, key, req)
    if result.outcome:
        async with conn.cursor() as cursor:
            await cursor.executemany(
                """INSERT INTO agents.simulation_cases(run_id,name,trials,probability,payload)
                VALUES(%s,%s,%s,%s,%s)""",
                [
                    (
                        run,
                        c.name,
                        c.count,
                        c.probability,
                        Jsonb(c.model_dump(mode="json")),
                    )
                    for c in result.outcome.cases
                ],
            )
    return result
