"""Publisher review is local administration, never an LLM decision."""

import argparse
import asyncio
import sys
from datetime import datetime, timezone

from psycopg.types.json import Jsonb

from . import db
from .external import host, passage
from .graph import citation


async def review(pool, publisher, item, scope):
    async with pool.connection() as c, c.transaction():
        await c.execute(
            "INSERT INTO rag.publishers(host,status) VALUES(%s,'pending') ON CONFLICT DO NOTHING",
            (publisher,),
        )
        row = await (
            await c.execute(
                "SELECT status FROM rag.publishers WHERE host=%s FOR SHARE",
                (publisher,),
            )
        ).fetchone()
        if row["status"] != "approved" or not item:
            return None
        await c.execute(
            """INSERT INTO rag.cache(key,host,payload,expires) VALUES(%s,%s,%s,now()+interval '24 hours')
            ON CONFLICT(key) DO UPDATE SET payload=excluded.payload,expires=excluded.expires""",
            (citation(item["source_url"]), publisher, Jsonb(item)),
        )
        return item


async def cached(pool, scope):
    async with pool.connection() as c:
        rows = await (
            await c.execute("""SELECT payload FROM rag.cache JOIN rag.publishers USING(host)
        WHERE status='approved' AND expires>now() ORDER BY expires DESC LIMIT 100""")
        ).fetchall()
    for row in rows:
        hit = row["payload"]
        checked = passage(
            dict(
                url=hit["source_url"],
                raw_content=hit["text"],
                title=hit.get("title", ""),
                published_date=hit["published_at"],
            ),
            scope,
            datetime.now(timezone.utc),
        )
        if checked:
            yield {**hit, "body_words": checked["body_words"]}


async def decide(pool, publisher, status, reviewer, reason):
    if (
        host("https://" + publisher) != publisher
        or status not in ("approved", "revoked")
        or not reviewer.strip()
        or not reason.strip()
    ):
        raise ValueError("Supply an exact hostname, reviewer and reason")
    async with pool.connection() as c, c.transaction():
        await c.execute(
            """INSERT INTO rag.publishers(host,status) VALUES(%s,%s) ON CONFLICT(host) DO UPDATE SET status=excluded.status,updated=now()""",
            (publisher, status),
        )
        await c.execute(
            "INSERT INTO rag.decisions(host,status,reviewer,reason) VALUES(%s,%s,%s,%s)",
            (publisher, status, reviewer, reason),
        )
        if status == "revoked":
            await c.execute("DELETE FROM rag.cache WHERE host=%s", (publisher,))


async def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["list", "approved", "revoked"])
    parser.add_argument("--host", default="")
    parser.add_argument("--reviewer", default="")
    parser.add_argument("--reason", default="")
    args = parser.parse_args()
    async with db.resources() as (pool, _):
        if args.action == "list":
            async with pool.connection() as c:
                for row in await (
                    await c.execute(
                        "SELECT * FROM rag.publishers ORDER BY updated DESC"
                    )
                ).fetchall():
                    print(row)
        else:
            await decide(pool, args.host, args.action, args.reviewer, args.reason)


if __name__ == "__main__":
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    asyncio.run(main())
