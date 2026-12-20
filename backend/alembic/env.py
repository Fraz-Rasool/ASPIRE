import os

from alembic import context
from dotenv import dotenv_values
from sqlalchemy import create_engine
from sqlalchemy.pool import NullPool

from app.db.business import metadata
from app.config import psycopg_url

env = dotenv_values(".env")
configured = os.environ.get("MIGRATION_DATABASE_URL") or env.get("MIGRATION_DATABASE_URL")
configured = configured or os.environ.get("DB_CONNECTION") or env.get("DB_CONNECTION")
url = psycopg_url(configured) if configured else None
if not url or url.drivername != "postgresql+psycopg":
    raise RuntimeError("Configure the PostgreSQL migration connection.")

if context.is_offline_mode():
    context.configure(dialect_name="postgresql", target_metadata=metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()
else:
    engine = create_engine(url, poolclass=NullPool, hide_parameters=True, connect_args={"connect_timeout": 5})
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=metadata)
        with context.begin_transaction():
            context.run_migrations()
    engine.dispose()
