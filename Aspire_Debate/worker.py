"""Recover each persisted role independently after a lost worker lease."""

import asyncio
import logging

from . import graph, store
from .debate import Debate
from .fusion import fuse
from .provider import requester
from .recovery import recover

log = logging.getLogger(__name__)


async def heartbeat(pool, job):
    while True:
        await asyncio.sleep(15)
        async with pool.connection() as c:
            renewed = await c.execute(
                """UPDATE agents.debate_runs SET lease_until=now()+interval '60 seconds'
                WHERE id=%s AND owner=%s AND status='running'""",
                (job["id"], job["owner"]),
            )
            if not renewed.rowcount:
                raise RuntimeError("Debate lease expired")


async def process(pool, job):
    if job["attempts"] > 3:
        await store.finish(pool, job, error="RecoveryLimit")
        return
    async with pool.connection() as c:
        existing = await store.events(c, job["id"])

    async def save(n, stage, payload):
        await store.record(pool, job, n, stage, payload)

    await recover(pool, job)
    if len(job["inputs"]["positions"]) < 2:
        await store.finish(pool, job, error="InsufficientRoles")
        return
    debate = Debate(job, requester(pool, job), save, existing)
    state = await graph.run(debate)
    await store.finish(pool, job, output=fuse(job, state))


async def run_owned(pool, job):
    tasks = [asyncio.create_task(f(pool, job)) for f in (heartbeat, process)]
    try:
        done, _ = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
        for task in done:
            task.result()
    finally:
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)


async def worker(pool):
    while True:
        try:
            job = await store.claim(pool)
            if job:
                await run_owned(pool, job)
            else:
                await asyncio.sleep(0.75)
        except Exception as exc:  # noqa: BLE001 - isolate failed jobs and reconnect after database failures.
            log.error("Debate worker interrupted (%s)", type(exc).__name__)
            await asyncio.sleep(2)
