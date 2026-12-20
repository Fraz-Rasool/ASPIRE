"""Cascade an owned scenario deletion to its context and analysis history."""

from alembic import op

revision = "m210001"
down_revision = "91b0002"
branch_labels = None
depends_on = None

CASCADE_KEYS = (
    ("scenario_context_scenario_id_fkey", "scenario_context", "scenarios", ["scenario_id"], ["id"]),
    ("analysis_runs_scenario_id_owner_id_fkey", "analysis_runs", "scenarios",
     ["scenario_id", "owner_id"], ["id", "owner_id"]),
    ("analysis_results_run_id_fkey", "analysis_results", "analysis_runs", ["run_id"], ["id"]),
    ("run_snapshots_run_id_fkey", "run_snapshots", "analysis_runs", ["run_id"], ["id"]),
    ("report_exports_run_id_owner_id_fkey", "report_exports", "analysis_runs",
     ["run_id", "owner_id"], ["id", "owner_id"]),
    ("ws_tickets_run_id_fkey", "ws_tickets", "analysis_runs", ["run_id"], ["id"]),
)


def replace_keys(ondelete):
    for name, child, parent, columns, referenced in CASCADE_KEYS:
        op.drop_constraint(name, child, type_="foreignkey", schema="public")
        op.create_foreign_key(name, child, parent, columns, referenced,
                              source_schema="public", referent_schema="public", ondelete=ondelete)


def upgrade():
    replace_keys("CASCADE")


def downgrade():
    replace_keys(None)
