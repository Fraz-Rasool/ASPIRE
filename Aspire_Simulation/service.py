"""Shared service for M5, CLI, evaluation and HTTP callers."""

import asyncio
from uuid import uuid4

from . import store
from .adapter import load_context, prepare
from .contracts import Result
from .engine import simulate


def run(prepared):
    outcome = simulate(prepared) if prepared.status == "ready" else None
    return Result(
        simulation_run_id=uuid4(),
        status="complete" if outcome else prepared.status,
        prepared=prepared,
        outcome=outcome,
    )


async def submit(conn, request, key):
    if not key.strip() or len(key) > 120:
        raise ValueError("Invalid idempotency key")
    async with conn.transaction():
        saved = await store.previous(conn, key, request)
        if saved:
            return saved
        context = await load_context(conn, request.debate_run_id)
        result = await asyncio.to_thread(run, prepare(request, context))
        return await store.insert(conn, key, result)
