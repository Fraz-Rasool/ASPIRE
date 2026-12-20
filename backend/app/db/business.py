from sqlalchemy import (BigInteger, CheckConstraint, Column, DateTime, ForeignKey,
                        ForeignKeyConstraint, Index, Integer, LargeBinary, String,
                        Table, UniqueConstraint, Uuid, text)
from sqlalchemy.dialects.postgresql import JSONB

from app.db.schema import metadata

BUSINESS_REVISION = "m210001"
ACTIVE = ("queued", "running")

scenarios = Table(
    "scenarios", metadata,
    Column("id", Uuid, primary_key=True),
    Column("owner_id", ForeignKey("users.id"), nullable=False),
    Column("title", String(140), nullable=False),
    Column("description", LargeBinary, nullable=False),
    Column("status", String(8), nullable=False),
    Column("version", Integer, nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("updated_at", DateTime(timezone=True), nullable=False),
    Column("deleted_at", DateTime(timezone=True)),
    UniqueConstraint("id", "owner_id"),
    CheckConstraint("version > 0 AND status IN ('Draft', 'Saved')"),
)
Index("scenario_owner_updated", scenarios.c.owner_id, scenarios.c.updated_at)
context_rows = Table(
    "scenario_context", metadata,
    Column("scenario_id", ForeignKey("scenarios.id", ondelete="CASCADE"), primary_key=True),
    Column("section", String(12), primary_key=True),
    Column("position", Integer, primary_key=True),
    Column("kind", String(100), nullable=False),
    Column("value", LargeBinary, nullable=False),
    CheckConstraint("section IN ('assumptions', 'constraints') AND position BETWEEN 0 AND 19"),
)
runs = Table(
    "analysis_runs", metadata,
    Column("id", Uuid, primary_key=True),
    Column("owner_id", ForeignKey("users.id"), nullable=False),
    Column("scenario_id", Uuid, nullable=False),
    Column("request_key", Uuid, nullable=False),
    Column("title", String(140), nullable=False),
    Column("status", String(12), nullable=False),
    Column("revision", BigInteger, nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("finished_at", DateTime(timezone=True)),
    Column("progress", JSONB, nullable=False),
    Column("fixture", String(20), nullable=False),
    Column("lease_id", Uuid),
    Column("lease_until", DateTime(timezone=True)),
    Column("stage_index", Integer, nullable=False),
    Column("retry", Integer, nullable=False),
    ForeignKeyConstraint(["scenario_id","owner_id"], ["scenarios.id","scenarios.owner_id"], ondelete="CASCADE"),
    UniqueConstraint("id","owner_id"),
    UniqueConstraint("owner_id","request_key"),
    CheckConstraint("status IN ('queued','running','failed','cancelled','completed')"),
)
Index("run_one_active", runs.c.scenario_id, unique=True,
      postgresql_where=text("status IN ('queued','running')"))
Index("run_owner_created", runs.c.owner_id, runs.c.created_at, runs.c.id)
Index("run_worker_lease", runs.c.status, runs.c.lease_until)
snapshots = Table(
    "run_snapshots", metadata,
    Column("run_id", ForeignKey("analysis_runs.id", ondelete="CASCADE"), primary_key=True),
    Column("scenario_version", Integer, nullable=False),
    Column("schema_version", Integer, nullable=False),
    Column("context", LargeBinary, nullable=False),
)
results = Table(
    "analysis_results", metadata,
    Column("run_id", ForeignKey("analysis_runs.id", ondelete="CASCADE"), primary_key=True),
    Column("id", Uuid, unique=True, nullable=False),
    Column("schema_version", Integer, nullable=False),
    Column("payload", JSONB, nullable=False),
)
exports = Table(
    "report_exports", metadata,
    Column("id", Uuid, primary_key=True),
    Column("run_id", Uuid, nullable=False),
    Column("owner_id", Uuid, nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("status", String(12), nullable=False),
    Column("version", Integer, nullable=False),
    ForeignKeyConstraint(["run_id","owner_id"], ["analysis_runs.id","analysis_runs.owner_id"], ondelete="CASCADE"),
)
Index("report_exports_run_owner", exports.c.run_id, exports.c.owner_id)
tickets = Table(
    "ws_tickets", metadata,
    Column("digest", String(64), primary_key=True),
    Column("run_id", ForeignKey("analysis_runs.id", ondelete="CASCADE"), nullable=False),
    Column("session_id", ForeignKey("auth_sessions.id"), nullable=False),
    Column("origin", String(256), nullable=False),
    Column("expires_at", DateTime(timezone=True), index=True, nullable=False),
    Column("used_at", DateTime(timezone=True)),
)
Index("ws_tickets_run_session", tickets.c.run_id, tickets.c.session_id)
