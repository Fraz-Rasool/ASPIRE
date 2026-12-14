import asyncio
import uuid

import pytest

from Aspire_Common import usage
from Aspire_Common.llm_gateway import routes
from Aspire_Global_RAG import db


def test_policy(monkeypatch):
    monkeypatch.setenv(
        "PAID_ROUTES", '[{"model":"vendor/test","key_env":"TEST","max_usd":0.10}]'
    )
    assert len(routes("free")) == 3
    assert len(routes("paid")) == 1
    assert len(routes("fallback")) == 4
    assert routes("free", "vendor/test") == []
    assert len(routes("fallback", "vendor/test")) == 1


@pytest.mark.skipif(not db.DB, reason="PostgreSQL required")
async def test_atomic():
    run = uuid.uuid4()
    resource = str(run)
    async with db.resources() as (pool, saver):
        async with pool.connection() as c:
            await c.execute(
                "insert into rag.runs(id,input,policy,status,deadline) values(%s,'{}','{}','complete',now())",
                (run,),
            )
            try:

                async def hold(i):
                    return await usage.reserve(
                        pool, run, str(i), "fake", resource, 1, 1
                    )

                results = await asyncio.gather(hold(0), hold(1))
                assert sum(results) == 1
                key = str(results.index(True))
                await usage.settle(pool, run, key, 1)
                await usage.settle(pool, run, key, 1)
                row = await (
                    await c.execute(
                        "select * from usage.budgets where resource=%s", (resource,)
                    )
                ).fetchone()
                assert row["used"] == 1 and row["held"] == 0
            finally:
                await c.execute("delete from usage.calls where run_id=%s", (run,))
                await c.execute(
                    "delete from usage.budgets where resource=%s", (resource,)
                )
                await c.execute("delete from rag.runs where id=%s", (run,))
