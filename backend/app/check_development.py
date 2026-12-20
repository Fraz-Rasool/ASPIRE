"""Verify the Windows development database using the API's runtime settings."""

from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import create_engine, inspect, text

from app.config import LOOPBACK, Settings, psycopg_url
from app.db.business import metadata


class DevelopmentCheckError(Exception):
    pass


def check():
    settings = Settings()
    url = psycopg_url(settings.database_url.get_secret_value())
    if (
        url.host not in LOOPBACK
        or url.port != 5432
        or url.database != "aspiredb"
        or not settings.aspire_db_role
    ):
        raise DevelopmentCheckError(
            "Set DB_CONNECTION to the local aspiredb on port 5432 and configure the application role."
        )
    if (
        settings.aspire_environment != "development"
        or settings.aspire_public_origin != "http://127.0.0.1:3000"
        or not (settings.aspire_dev_runner or settings.aspire_orchestrator_url)
        or not settings.aspire_data_key
        or not settings.smtp_host
    ):
        raise DevelopmentCheckError(
            "Configure the development worker, application origin and SMTP in backend/.env."
        )
    head = ScriptDirectory.from_config(Config("alembic.ini")).get_current_head()
    engine = create_engine(
        url,
        hide_parameters=True,
        connect_args={
            "connect_timeout": 4,
            "options": f"-c role={settings.aspire_db_role}",
        },
    )
    with engine.connect() as db:
        current = db.execute(
            text("""
            SELECT current_database(), current_user, current_schema(), host(inet_server_addr()),
                   inet_server_port(), current_setting('server_version')
        """)
        ).one()
        if (current[0], current[1], current[2], current[4]) != (
            "aspiredb",
            settings.aspire_db_role,
            "public",
            5432,
        ) or current[3] not in LOOPBACK:
            raise DevelopmentCheckError("The database connection did not reach the intended target.")
        elevated = db.execute(
            text("""
            SELECT rolsuper OR rolcreatedb OR rolcreaterole OR rolreplication OR rolbypassrls
            FROM pg_roles WHERE rolname = current_user
        """)
        ).scalar_one()
        if elevated or db.scalar(text("SELECT has_schema_privilege(current_user, 'public', 'CREATE')")):
            raise DevelopmentCheckError("The application role has elevated PostgreSQL permissions.")
        expected_tables = set(metadata.tables) | {"alembic_version"}
        if expected_tables - set(inspect(db).get_table_names(schema="public")):
            raise DevelopmentCheckError(
                "The development schema is incomplete. Check the migration before starting."
            )
        revision = db.execute(text("SELECT version_num FROM public.alembic_version")).scalar_one()
        if revision != head:
            raise DevelopmentCheckError(
                "The development database is behind the Alembic head. Follow the migration runbook."
            )
        if not db.scalar(text("SELECT has_table_privilege(current_user, 'public.scenarios', 'DELETE')")):
            raise DevelopmentCheckError(
                "Grant the application role DELETE on public.scenarios for the scenario cascade."
            )
        print(
            f"PostgreSQL {current[5]} at localhost:5432, aspiredb.public, role {current[1]}, revision {revision}"
        )


if __name__ == "__main__":
    try:
        check()
    except DevelopmentCheckError as exc:
        raise SystemExit(str(exc)) from None
    except Exception:  # noqa: BLE001 - redact errors at the process or request boundary
        raise SystemExit(
            "Development database preflight failed. Check the restricted role, database and migrations."
        ) from None
