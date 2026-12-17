import uuid
from datetime import datetime, timezone

import pytest

from Aspire_Global_RAG import db, publishers


@pytest.mark.skipif(not db.DB, reason="PostgreSQL required")
async def test_approval():
    domain = uuid.uuid4().hex + ".example"
    scope = dict(anchors=["perfume"], geography="Pakistan")
    hit = dict(
        text="Perfume in Pakistan. " * 12,
        body_words=36,
        source_url="https://" + domain,
        published_at=datetime.now(timezone.utc).isoformat(),
    )
    async with db.resources() as (pool, _):
        try:
            assert await publishers.review(pool, domain, hit, scope) is None
            await publishers.decide(pool, domain, "approved", "fixture", "test")
            assert await publishers.review(pool, domain, hit, scope)
            assert hit in [x async for x in publishers.cached(pool, scope)]
            await publishers.decide(pool, domain, "revoked", "fixture", "test")
            assert hit not in [x async for x in publishers.cached(pool, scope)]
        finally:
            async with pool.connection() as c:
                for table in ["cache", "decisions", "publishers"]:
                    await c.execute(f"delete from rag.{table} where host=%s", (domain,))
