# M2 verification evidence

## Application backend · 20 December 2026

- The Windows preflight reached PostgreSQL 19 on localhost port 5432, database aspiredb, public schema, effective role aspire_local_app and revision m210001. Alembic check reported no new operations. No schema changes were needed. The existing partial unique index enforces one queued or running run per scenario.
- A FastAPI TestClient used the configured restricted connection with an outer rollback transaction and captured email delivery. Registration inserted an unverified bcrypt record. Login was rejected before verification and succeeded after browser-bound confirmation. Credential exchange succeeded before logout and returned 401 afterwards. A second query after rollback found no disposable user. No real email was sent for this verification.
- The final database-free run passed 37 tests with 76.00% application statement coverage. It excluded 18 database tests. The full suite passed all 55 tests with 86.24% coverage against isolated aspire_test on loopback port 55491. Both used pytest with --cov=app --cov-fail-under=70. The four warnings concern the Starlette HTTP test client and Python 3.11 development-only mail sink. Ruff checked and formatted the 12 changed Python files. The locked environment check found no package drift.
- The integration suite uses synthetic data with HTTPX MockTransport. It covers immutable dispatch, credential and response boundaries, timeout, invalid identity, one retry, cancellation during a remote request, encrypted output, fresh worker engines and a fresh API instance, report audit, and session logout and idle closure on an open socket. The local test observed a committed stage revision in under two seconds. This does not measure hosted browser latency.
- The 22 demo browser tests passed in Edge on port 3112. The separate FastAPI browser checks used 3091, 8093 and the local mail sink. The first short fixture completed during live-route compilation. Probing guest redirection and ticket rejection first made the socket check repeatable. The rerun retained the WebSocket assertion and verified all result sections, post-run editing, historical inputs, PDF download, cross-account rejection and deletion. A four-page PDF matched the recommendation, numeric risk, trend, confidence, three probabilities, two inputs and synthetic label. The browser received 404 for the removed report.
- A clean npm ci in an isolated directory installed 530 packages without the old provider SDK or inline-script theme library. A source and lockfile search found no active provider references. The existing launcher remains the Windows entry point. The old source and local configuration were archived outside the runtime for rollback.
- The installed Next.js 16.5.3 runtime still warns about React 18 deprecation. The Windows dev watcher reports an initial scan warning on the protected drive metadata directory. These warnings did not stop routing. No filesystem permissions were changed. The production build initially marked the new scenario route static when built without credentials. The page now explicitly requires request-time authorization. The rebuilt route table shows /scenarios/new as dynamic.

## Final local regression

The final Edge run passed all three FastAPI browser tests together. It covered Back navigation, reload and system appearance, recovery, session revocation, result detail pages, socket connection, history, report access, isolation and permanent deletion. Next.js request logs contained no callback URLs or server-action arguments during this run. ESLint, 37 Vitest tests, the optimized build and tsc passed. The workstation preflight confirmed m210001 at Alembic head, one partial unique active-run index and no snapshot UPDATE privilege for the effective runtime role.

The clean install, build and browser checks used local resources. No SMTP delivery to a real recipient or external AI request was part of this regression. The original hosted project remains unchanged. The operator must still reconcile source data and rehearse restoration before any hosted cutover. Deployment also requires dedicated runtime credentials, trusted ingress, HTTPS/WSS timing, operational logging, load and availability evidence.

## Previously verified M2-1 deletion

## Working development database

- Created an encrypted PostgreSQL archive before the migration. Verified the archive's encryption round trip and made `pg_restore` parse the entire archive into a null sink. No restore was executed.
- Applied `m210001` to local `aspiredb` and granted its effective runtime role `aspire_local_app` direct delete permission only on the scenario parent among the newly deletable records. Existing child-table permissions stayed unchanged. PostgreSQL cascades the child rows.
- The before/after row counts matched across all 11 application tables. Existing business records were not used to exercise deletion. Alembic's schema check found no model drift, and the development preflight confirmed the restricted runtime role and new revision.
- Restarted the local application. FastAPI readiness and Next.js registration responded successfully.

## Automated checks

- All 17 backend tests passed against the disposable PostgreSQL database. The integration tests exercise an empty 204, missing and foreign scenarios, queued and running conflict checks, full cleanup, unrelated record preservation, immutable snapshots before deletion and read boundaries afterwards. The isolated race tests use PostgreSQL locks to exercise both orders of analysis start versus deletion and PDF delivery versus deletion.
- Downgraded and re-applied the disposable database revision. Catalog queries verified the delete action on all six foreign keys in both directions. Alembic's schema check passed after the re-upgrade.
- Frontend unit suite (40 passed), ESLint, TypeScript and the production build passed.
- The isolated Edge journey passed with local SMTP, FastAPI, PostgreSQL and a real worker. It exercised both warning entry points, confirmed cancellation kept the scenario, followed the dialog's link to Memory, downloaded the selected PDF, checked another account's access, and permanently deleted the scenario. Memory no longer contained the run, and the old result and report could not be reopened. The first attempt timed out waiting for the WebSocket on cold routes. The warmed repeat observed the WebSocket and passed.
- The PDF downloaded before deletion still opened afterwards as a valid three-page file containing the analyzed scenario.

## Scenarios tab feedback

- Verified the focused Edge flow with disposable PostgreSQL data. **Review deletion** opened the PDF warning. Cancel kept the scenario, and the Memory link allowed the PDF to be downloaded before deletion.
- Confirming from the Scenarios tab showed **Scenario permanently deleted** after the list updated. Memory no longer listed the run, and the old PDF endpoint returned 404.
