"""One durable recovery attempt per unavailable M6 role, scoped to this debate."""

import asyncio

from psycopg.types.json import Jsonb

from Aspire_Agents import runner
from Aspire_Agents.adapter import packets
from Aspire_Agents.contracts import Packet
from Aspire_Agents.worker import TASKS

from .adapter import adapt


def prepare(output, roles):
    data = adapt(output, roles, minimum=0)
    pending = {}
    for role in data["excluded"]:
        old = roles.get(role)
        if old and old.get("decision"):
            continue
        try:
            packet = (
                Packet.model_validate(old["packet"]) if old else packets(output)[role]
            )
            if packet.role == role and packet.scenario.model_dump() == data["scenario"]:
                pending[role] = packet.model_dump()
        except (KeyError, ValueError, TypeError):
            continue
    if len(data["positions"]) + len(pending) < 2:
        raise ValueError("Too few recoverable positions")
    data.update(retry_packets=pending, recovery={}, recovered={})
    return data


async def checkpoint(pool, job):
    async with pool.connection() as c:
        row = await c.execute(
            """UPDATE agents.debate_runs SET inputs=%s
          WHERE id=%s AND owner=%s AND status='running'""",
            (Jsonb(job["inputs"]), job["id"], job["owner"]),
        )
        if not row.rowcount:
            raise RuntimeError("Lost debate lease")


async def recover(pool, job):
    data = job["inputs"]
    for role, raw in data.get("retry_packets", {}).items():
        status = data["recovery"]
        if role in status:
            if status[role] == "started":
                status[role] = "interrupted"
                await checkpoint(pool, job)
            continue
        status[role] = "started"
        await checkpoint(pool, job)
        request = {
            **job,
            "id": f"m7-{job['id']}-recover",
            "policy": {
                **job["policy"],
                "mode": job["policy"].get("retry_mode", job["policy"]["mode"]),
                "agent_prompt": runner.PROMPT_VERSION,
            },
        }
        try:
            async with asyncio.timeout(220):
                result = await runner.analyze(
                    pool, request, Packet.model_validate(raw), TASKS[role]
                )
            saved = {**result.model_dump(), "packet": raw}
            validated = adapt(data, {role: saved}, minimum=1)
        except (ValueError, KeyError, TypeError, RuntimeError, TimeoutError) as exc:
            status[role] = type(exc).__name__
        else:
            data["positions"].update(validated["positions"])
            data["sources"].update(validated["sources"])
            data.setdefault("quantities", {}).update(validated["quantities"])
            data["excluded"].remove(role)
            data["recovered"][role] = saved
            status[role] = "recovered"
        await checkpoint(pool, job)
