# M2-1 implementation log

- Added Alembic revision `m210001` to cascade the scenario/context, scenario/run and run/result, snapshot, report and ticket foreign keys. Applied the migration after verifying an encrypted archive. The restricted runtime role received `DELETE` on the parent scenario table only.
- Implemented permanent removal in the scenario service and API. The scenario lock coordinates deletion with run start. The report and ticket routes lock the run for their final writes. Report rendering remains outside the lock.
- Extended the Next.js adapter for empty HTTP 204 and the active-run conflict. The existing list and detail confirmations require a permanent-delete action and offer a link to export in Memory. The in-memory demo still uses its existing scenario removal behavior.
- Extended the PostgreSQL integration suite and the FastAPI browser journey. The working database was migrated with unchanged application row counts. Deletion verification uses disposable data.

[M2 plan](aspire-m2-backend-foundation.md) · [Verification evidence](m2-verification-evidence.md)

## 20 December 2026 application backend

The latest request authorized the remaining application-side work together. Local provider cleanup, Next.js request compatibility, worker integration, result validation, encryption, report checks and regression tests extend M2-1. Follow the [execution record](phase-9.1-postgresql-migration.md#progress) and [verification](m2-verification-evidence.md). Teammate algorithms, ingestion and hosting remain outside this scope.
