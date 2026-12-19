from alembic import op

revision = "002"
down_revision = "001"


def upgrade():
    op.execute("""
    CREATE TABLE agents.runs(
        id uuid PRIMARY KEY, rag_run_id uuid NOT NULL REFERENCES rag.runs,
        request_key text UNIQUE NOT NULL, policy jsonb NOT NULL, use_playbooks boolean NOT NULL,
        status text NOT NULL DEFAULT 'queued' CHECK(status IN ('queued','running','complete','partial','failed')),
        created timestamptz DEFAULT now(), finished timestamptz, owner uuid, lease_until timestamptz,
        attempts int NOT NULL DEFAULT 0);
    CREATE INDEX jobs ON agents.runs(status, lease_until);
    CREATE TABLE agents.outputs(
        run_id uuid REFERENCES agents.runs, role text CHECK(role IN ('ceo','finance','marketing','product')),
        result jsonb NOT NULL, packet jsonb NOT NULL, created timestamptz DEFAULT now(),
        PRIMARY KEY(run_id,role));
    """)
