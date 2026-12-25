"""Append-only simulation results. Parent runs remain unchanged."""

from alembic import op

revision = "004"
down_revision = "003"


def upgrade():
    op.execute("""

    CREATE TABLE agents.simulation_runs (
        id uuid PRIMARY KEY,
        debate_run_id uuid NOT NULL REFERENCES agents.debate_runs(id),
        request_key text UNIQUE NOT NULL CHECK(length(request_key) BETWEEN 1 AND 120),
        status text NOT NULL CHECK(status IN ('complete','needs_inputs','unsupported')),
        payload jsonb NOT NULL,
        created timestamptz NOT NULL DEFAULT now()
    );
    CREATE INDEX simulation_parent ON agents.simulation_runs(debate_run_id,created);
    CREATE TABLE agents.simulation_cases (
        run_id uuid NOT NULL REFERENCES agents.simulation_runs(id),
        name text NOT NULL CHECK(name IN ('pessimistic','expected','optimistic')),
        trials integer NOT NULL CHECK(trials>=0),
        probability double precision NOT NULL CHECK(probability BETWEEN 0 AND 1),
        payload jsonb NOT NULL,
        PRIMARY KEY(run_id,name)
    );
    """)
