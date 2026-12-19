"""Parallel role nodes with durable per-role checkpoints in agents.outputs."""

import asyncio
import logging
from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from . import ceo, finance, marketing, product, retrieve, runner, store
from .adapter import packets
from .contracts import Result

TASKS = {
    "ceo": ceo.TASK,
    "finance": finance.TASK,
    "marketing": marketing.TASK,
    "product": product.TASK,
}


class State(TypedDict):
    job: dict
    packets: dict
    done: list


def build(pool):
    graph = StateGraph(State)

    def branch(role):
        async def process(state):
            if role in state["done"]:
                return {}
            job = state["job"]
            p = state["packets"][role]
            try:
                if job["attempts"] > 3:
                    raise TimeoutError()
                if role == "finance":
                    finance.prepare(p, job["output"])
                async with asyncio.timeout(220):
                    result = await runner.analyze(pool, job, p, TASKS[role])
            except Exception as exc:  # noqa: BLE001 - Isolate agent and job failures from sibling tasks.
                logging.getLogger(__name__).warning(
                    "Agent %s %s: %s", job["id"], role, type(exc).__name__
                )
                result = Result(role=role, status="failed", error=type(exc).__name__)
            await store.save(pool, job, result, p)
            return {}

        return process

    for role in TASKS:
        graph.add_node(role, branch(role))
        graph.add_edge(START, role)
        graph.add_edge(role, END)
    return graph.compile()


async def heartbeat(pool, job):
    while True:
        await asyncio.sleep(15)
        async with pool.connection() as c:
            await c.execute(
                "UPDATE agents.runs SET lease_until=now()+interval '60 seconds' WHERE id=%s AND owner=%s AND status='running'",
                (job["id"], job["owner"]),
            )


async def process_job(pool, compiled, job):
    beat = asyncio.create_task(heartbeat(pool, job))
    try:
        async with pool.connection() as c:
            done = list(await store.results(c, job["id"]))
        ps = packets(job["output"])
        if job["use_playbooks"] and len(done) < 4 and job["attempts"] <= 3:
            await retrieve.enrich(ps)
        await compiled.ainvoke({"job": job, "packets": ps, "done": done})
        await store.finish(pool, job)
    finally:
        beat.cancel()
        await asyncio.gather(beat, return_exceptions=True)


async def worker(pool):
    compiled = build(pool)
    while True:
        try:
            job = await store.claim(pool)
            if job:
                await process_job(pool, compiled, job)
            else:
                await asyncio.sleep(0.55)
        except Exception as exc:  # noqa: BLE001 - Isolate agent and job failures from sibling tasks.
            logging.getLogger(__name__).error(
                "Agent job interrupted (%s)", type(exc).__name__
            )
            await asyncio.sleep(2)
