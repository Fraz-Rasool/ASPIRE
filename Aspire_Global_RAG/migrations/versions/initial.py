from alembic import op

revision = "001"
down_revision = None


def upgrade():
    op.execute("""
    CREATE TABLE rag.runs(
        id uuid PRIMARY KEY, request_key text UNIQUE, input jsonb NOT NULL,
        policy jsonb NOT NULL, status text NOT NULL CHECK(status IN ('queued','running','complete','failed')),
        created timestamptz DEFAULT now(), deadline timestamptz NOT NULL,
        lease_until timestamptz, owner uuid, output jsonb, error text,
        finished timestamptz);
    CREATE INDEX work ON rag.runs(status,lease_until);
    CREATE TABLE rag.publishers(host text PRIMARY KEY,status text CHECK(status IN ('pending','approved','revoked')),updated timestamptz DEFAULT now());
    CREATE TABLE rag.decisions(id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, host text REFERENCES rag.publishers, status text, reviewer text, reason text, changed timestamptz DEFAULT now());
    CREATE TABLE rag.cache(key text PRIMARY KEY,host text REFERENCES rag.publishers, payload jsonb,expires timestamptz NOT NULL);
    CREATE TABLE usage.budgets(period date,resource text,used numeric NOT NULL DEFAULT 0,held numeric NOT NULL DEFAULT 0, PRIMARY KEY(period,resource), CHECK(used>=0 AND held>=0));
    CREATE TABLE usage.calls(
        run_id uuid REFERENCES rag.runs, call_id text, model text, resource text, period date,
        status text, reserved numeric, actual numeric, tokens integer, created timestamptz DEFAULT now(),
        PRIMARY KEY(run_id,call_id), FOREIGN KEY(period,resource) REFERENCES usage.budgets);
    """)
