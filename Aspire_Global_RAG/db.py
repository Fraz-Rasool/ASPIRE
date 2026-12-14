"""One migration entrypoint. Checkpoint storage is isolated by search_path."""

import asyncio
import sys
from contextlib import asynccontextmanager
from pathlib import Path

from alembic import command
from alembic.config import Config
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from psycopg.rows import dict_row
from psycopg_pool import AsyncConnectionPool
from sqlalchemy import create_engine

from .config import DB


def migrate():
    cfg = Config()
    cfg.set_main_option("script_location", str(Path(__file__).parent / "migrations"))
    engine = create_engine(DB.replace("postgresql://", "postgresql+psycopg://", 1))
    with engine.begin() as conn:
        conn.exec_driver_sql("SELECT pg_advisory_xact_lock(731451)")
        cfg.attributes["connection"] = conn
        command.upgrade(cfg, "head")
    engine.dispose()


@asynccontextmanager
async def resources():
    opts = dict(autocommit=True, row_factory=dict_row, prepare_threshold=0)
    async with (
        AsyncConnectionPool(
            DB, open=False, min_size=1, max_size=6, kwargs=opts
        ) as pool,
        AsyncConnectionPool(
            DB,
            open=False,
            min_size=1,
            max_size=4,
            kwargs={**opts, "options": "-c search_path=checkpoints"},
        ) as checkpoints,
    ):
        await pool.wait(10)
        saver = AsyncPostgresSaver(checkpoints)
        await saver.setup()
        yield pool, saver


async def check():
    async with resources() as (pool, _):
        async with pool.connection() as conn:
            print(
                await (
                    await conn.execute(
                        "select current_database(),current_user,current_setting('default_tablespace')"
                    )
                ).fetchone()
            )


if __name__ == "__main__":
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    migrate()
    asyncio.run(check())
