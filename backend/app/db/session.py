import asyncio

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine


def engine_for(url: str, role: str = ""):
    options = "-c statement_timeout=8000"
    if role:
        options += f" -c role={role}"
    return create_async_engine(
        url, pool_pre_ping=True, pool_size=5, max_overflow=5, pool_timeout=5,
        hide_parameters=True, connect_args={"connect_timeout": 5, "options": options},
    )


def sessions_for(engine):
    return async_sessionmaker(engine, expire_on_commit=False)


def selector_loop():
    return asyncio.SelectorEventLoop()
