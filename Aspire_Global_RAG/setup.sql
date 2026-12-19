-- For a new local database only. Run once as a database administrator with psql.
-- Use a unique password when prompted. Never store it in this script.
CREATE ROLE aspire_rag LOGIN;
\password aspire_rag
GRANT CONNECT ON DATABASE aspire TO aspire_rag;
CREATE SCHEMA rag AUTHORIZATION aspire_rag;
CREATE SCHEMA usage AUTHORIZATION aspire_rag;
CREATE SCHEMA checkpoints AUTHORIZATION aspire_rag;
CREATE SCHEMA agents AUTHORIZATION aspire_rag;
