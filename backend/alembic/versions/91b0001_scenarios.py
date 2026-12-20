"""Create durable scenarios and ordered context."""
from alembic import op
from sqlalchemy import BigInteger, CheckConstraint, Column, DateTime, ForeignKey, Integer, LargeBinary, String, UniqueConstraint, Uuid

revision = "91b0001"
down_revision = "91a0001"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "scenarios", Column("id", Uuid, primary_key=True),
        Column("owner_id", Uuid, ForeignKey("users.id"), nullable=False),
        Column("title", String(140), nullable=False), Column("description", LargeBinary, nullable=False),
        Column("status", String(8), nullable=False), Column("version", Integer, nullable=False),
        Column("created_at", DateTime(timezone=True), nullable=False),
        Column("updated_at", DateTime(timezone=True), nullable=False),
        Column("deleted_at", DateTime(timezone=True)),
        UniqueConstraint("id", "owner_id"), CheckConstraint("version > 0 AND status IN ('Draft', 'Saved')"),
    )
    op.create_index("scenario_owner_updated", "scenarios", ["owner_id", "updated_at"])
    op.create_table(
        "scenario_context", Column("scenario_id", Uuid, ForeignKey("scenarios.id"), primary_key=True),
        Column("section", String(12), primary_key=True), Column("position", Integer, primary_key=True),
        Column("kind", String(100), nullable=False), Column("value", LargeBinary, nullable=False),
        CheckConstraint("section IN ('assumptions', 'constraints') AND position BETWEEN 0 AND 19"),
    )


def downgrade():
    raise RuntimeError("Restore to a separate database for rollback.")
