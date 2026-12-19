"""Add recoverable debate jobs and immutable per-round records."""

from alembic import op

revision = "003"
down_revision = "002"


def upgrade():
    op.execute("""
    CREATE TABLE agents.debate_runs(
      id uuid PRIMARY KEY, agent_run_id uuid NOT NULL REFERENCES agents.runs,
      rag_run_id uuid NOT NULL REFERENCES rag.runs, request_key text UNIQUE NOT NULL,
      policy jsonb NOT NULL, inputs jsonb NOT NULL,
      status text NOT NULL DEFAULT 'queued' CHECK(status IN ('queued','running','complete','failed')),
      owner uuid, lease_until timestamptz, attempts int NOT NULL DEFAULT 0,
      created timestamptz NOT NULL DEFAULT now(), finished timestamptz,
      output jsonb,error text);
    CREATE INDEX debate_queue ON agents.debate_runs(status,lease_until,created);
    CREATE TABLE agents.debate_events(
      run_id uuid REFERENCES agents.debate_runs, round int CHECK(round BETWEEN 0 AND 3),
      stage text NOT NULL, payload jsonb NOT NULL, created timestamptz NOT NULL DEFAULT now(),
      PRIMARY KEY(run_id,round,stage));
    """)
