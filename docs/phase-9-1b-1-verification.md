# Phase 9.1B.1 PostgreSQL development verification

The setup below records the earlier rehearsal. For the current workstation, use the [aspiredb setup and verification](aspiredb-local-verification.md).

## Root cause and original account

Before correction, the only running ASPIRE frontend was the Next.js server on port 3000. Its process tree led to `scripts/dev-mock.mjs`, and its sign-in page offered **Fill demo credentials**. The effective mock mode came from the launcher, overriding `.env.local`, which still selects Supabase for the separate hosted rehearsal. The isolated PostgreSQL cluster, FastAPI, local SMTP and the analysis worker were stopped. The Windows PostgreSQL service on port 5432 was unrelated to the mock site. Earlier browser tests supplied FastAPI configuration explicitly and addressed port 3091. They did not exercise the README startup path on port 3000.

A parameterized, read-only lookup of the owner's supplied address found no row and no active account-specific lock in `aspire_dev`. There was no PostgreSQL account, stored hash or verification record to repair for this address. The process and database evidence explain the configuration mismatch. It cannot reconstruct the historical request or identify an account in a stopped mock process or the hosted Supabase environment. The original account was left untouched. Independent reproduction by the owner remains pending.

The corrected Windows entry point is `npm run dev:postgres`. It selects FastAPI explicitly, checks the restricted runtime connection and exact schema revision, verifies the service URLs, and stops on a port conflict. The registration page links to the development inbox and requires a disposable address before submitting in this mode. SMTP captures email locally. Signing in before verification still returns the generic credential error. A backend outage returns the unavailable error category. The launcher redacts callback query strings from its child-process logs. Existing hosted and mock startup modes remain available through their own commands.

FastAPI mode uses its own host-only, HttpOnly, SameSite=Lax `aspire_fast_session` and `aspire_fast_recovery` cookies on path `/`. The legacy provider uses different cookie names. Next.js exchanges the FastAPI session credential server-side and forwards the short-lived JWT. The backend enforces idle expiry and revocation. Secure cookies apply for HTTPS. The development browser should use the exact `127.0.0.1` host throughout to keep the session and callback origin consistent.

## Actual connections

| Component                | Verified configuration                                                                                                                                                        |
| ------------------------ | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Persistent database      | PostgreSQL 19.0 on `127.0.0.1:55491`, database `aspire_dev`, schema `public`, search path `"$user", public`, runtime role `aspire_dev_runtime`                                |
| Development cluster      | `%LOCALAPPDATA%\ASPIRE-91A-Test\pgdata`; the launcher preserves it when stopped                                                                                               |
| Migration role and state | `aspire_dev_migrator`; `91a0001 → 91b0001 → 91b0002`; `alembic current` and `alembic check` passed                                                                            |
| Separate databases       | `aspire_test` for automated backend tests, `aspire_restore` for the 9.1A identity restore, and `aspire_91b_restore` for the 9.1B development backup restore                   |
| Shared Windows service   | PostgreSQL 19 executable with data under `C:\Program Files\PostgreSQL\19\data`; wildcard IPv4/IPv6 listeners on port 5432 observed. Authenticated verification is still open. |
| ASPIRE frontend          | `http://127.0.0.1:3091`; effective `ASPIRE_AUTH_MODE=fastapi`                                                                                                                 |
| FastAPI                  | `http://127.0.0.1:8091`; readiness at `/health/ready`, same-origin Next.js auth forwarding and loopback WebSockets                                                            |
| Development mail         | SMTP `127.0.0.1:55991`; browser inbox `http://127.0.0.1:55992/`; captured messages are in memory                                                                              |
| Development worker       | `python -m app.worker` using the same runtime configuration and persistent database as FastAPI                                                                                |

### Physical tables

| Physical table                   | Purpose                                                                         |
| -------------------------------- | ------------------------------------------------------------------------------- |
| `alembic_version`                | Applied migration                                                               |
| `users`                          | Business User identity, password hash and email verification status             |
| `auth_sessions`                  | Digested session credentials, last activity, expiry and revocation              |
| `email_action_tokens`            | Digested verification, recovery and reset credentials, distinguished by purpose |
| `auth_attempts`                  | Account and source throttling                                                   |
| `scenarios`, `scenario_context`  | Owned scenarios and ordered encrypted assumptions and constraints               |
| `analysis_runs`, `run_snapshots` | Run ownership, worker state and immutable encrypted historical scenario         |
| `analysis_results`               | Completed result and versioned analytical payload                               |
| `ws_tickets`                     | Digested short-lived, single-use WebSocket tickets                              |
| `report_exports`                 | Report-creation and serving audit rows                                          |

The runtime inventory matches SQLAlchemy metadata and the three Alembic revisions. Revised SRS/SDS §4.4, Table 39, describes individual entities for agent output, evidence, recommendation, trend, risk and simulation. Phase 9.1B maps those fixture outputs into the versioned `analysis_results` document. Data-source management, ingestion and the external market-document store remain future integration. The approved plan records the physical schema difference.

## Windows startup and independent verification

```powershell
Set-Location F:\ASPIRE
npm run dev:postgres
```

Wait for **ASPIRE PostgreSQL development is ready**. If the launcher reports occupied ports, use the existing verified application or stop its launcher window before retrying.

1. Open [Register](http://127.0.0.1:3091/register). Use a fresh invented address such as `aspire-check-01@example.com` and a disposable password.
2. Choose **Open local development inbox**, enter the same address and select **Find latest message**. Open **Open latest ASPIRE email link**, then select **Verify email**. If the inbox was restarted, request a fresh link through **Resend verification**.
3. Confirm the dashboard opens. Refresh, sign out, and sign in again with the same local account. Keep the exact `127.0.0.1:3091` address for the browser session.
4. Save a synthetic scenario with an assumption and a constraint. Run analysis, edit the scenario after completion, then reopen the old run from Memory to inspect its original snapshot and export its PDF.
5. Follow the pgAdmin steps below to see the new user, scenario and run rows. Repeat after restarting the application to check persistence.

### Manual component startup

Use separate PowerShell windows. Start the isolated PostgreSQL cluster using the [Phase 9.1A cluster command](phase-9-1a-verification.md#reuse-the-verification-environment-on-this-windows-machine). For FastAPI and the worker, load the protected backend settings as shown below. Keep the runtime and migration credential separate.

```powershell
Set-Location F:\ASPIRE\backend
$profile = Join-Path $env:LOCALAPPDATA 'ASPIRE-91A-Test/business-env.json'
$config = Get-Content -Raw -LiteralPath $profile | ConvertFrom-Json
$config.PSObject.Properties |
  Where-Object { $_.Name -notmatch 'MIGRATION_DATABASE_URL|^RESTORE_' } |
  ForEach-Object { [Environment]::SetEnvironmentVariable($_.Name, [string]$_.Value, 'Process') }
.\.venv\Scripts\python.exe -m app.check_development
# FastAPI window after the check passes
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8091 --loop app.db.session:selector_loop --no-access-log
# Worker window with the same runtime configuration
.\.venv\Scripts\python.exe -m app.worker
# Local mail window, also from F:\ASPIRE\backend
.\.venv\Scripts\python.exe tests/mail_sink.py
```

For Next.js, use the [Phase 9.1A frontend command](phase-9-1a-verification.md#reuse-the-verification-environment-on-this-windows-machine) with `business-env.json` as the source of the BFF key. Also set `ASPIRE_LOCAL_INBOX=1`, `ASPIRE_WS_ORIGIN=ws://127.0.0.1:8091` and `ASPIRE_TEST_BUILD_DIR=.next-postgres` in that window. Prefer the launcher for callback log redaction. If preflight reports a schema mismatch, confirm the database and migration state, take an encrypted backup and review the planned revision before a migration operator runs `alembic upgrade head`. This checkpoint required no schema migration.

## pgAdmin

1. Open pgAdmin. Right-click **Servers**, choose **Register → Server**, and name it **ASPIRE local PostgreSQL 55491**.
2. In **Connection** enter host `127.0.0.1`, port `55491`, maintenance database `aspire_dev`, and username `aspire_dev_inspector`. Use the workstation-bound inspection password. Keep the existing port 5432 registration separate.
3. Use the locally provisioned credential for the read-only inspection role.

4. Save and expand **Databases → aspire_dev → Schemas → public → Tables**. Use **Refresh** on the Tables node if needed. In Query Tool, use the column-specific queries below. pgAdmin’s automatic row viewer may request every column and be denied by the inspection role.
5. The connection settings and queries were exercised with PostgreSQL’s `psql` client as `aspire_dev_inspector`. This role has selected-column read access and default read-only transactions. It cannot read hashes, sessions, or action tokens, update scenarios, or connect to `aspire_test`. The owner can independently verify the pgAdmin interface.

```sql
SELECT current_database(), current_user, current_schema(), inet_server_addr(), inet_server_port();
SHOW search_path;
SELECT version_num FROM public.alembic_version;
SELECT schemaname, tablename FROM pg_catalog.pg_tables
WHERE schemaname = 'public' ORDER BY tablename;
SELECT count(*) AS registered_users FROM public.users;
SELECT id, email, created_at, verified_at IS NOT NULL AS verified, is_active
FROM public.users ORDER BY created_at DESC;
SELECT id, owner_id, title, status, version, updated_at
FROM public.scenarios ORDER BY updated_at DESC;
SELECT scenario_id, section, position, kind FROM public.scenario_context
ORDER BY scenario_id, section, position;
SELECT id, scenario_id, owner_id, status, fixture, revision, created_at, finished_at
FROM public.analysis_runs ORDER BY created_at DESC;
SELECT id, run_id, schema_version FROM public.analysis_results;
SELECT run_id, scenario_version, schema_version FROM public.run_snapshots;
SELECT id, run_id, owner_id, status, created_at FROM public.report_exports ORDER BY created_at DESC;
```

## Verification evidence and open gates

The isolated runtime connected on port 55491 with the expected role and migration head. It had no superuser, role-creation, database-creation, replication, RLS-bypass, or schema-creation privilege. The listener remained loopback-only. Launcher tests exercised the wrong-database and duplicate-listener rejections. The shared service and hosted identity remain outside this checkpoint.

The working folder has no Git metadata. The changed files are limited to the development launcher and config, the local inbox and account UI, the workspace sign-out hook, the targeted tests, and the checkpoint documentation. The database change was limited to provisioning the isolated read-only inspection login.

- `python -m alembic history`, `current`, and `check` confirmed the revision chain and model parity on `aspire_dev`. No migration was applied.
- Restricted SQL confirmed a synthetic user's registration had committed while the address was still unverified. The password was present in bcrypt format. The browser's control login before verification returned HTTP 401 with the generic credentials category.
- `python -m pytest --tb=short --cov=app --cov-report=term` passed 10 tests at 75% coverage on the separate `aspire_test` database.
- `npm test` passed 39 tests. `npm run lint`, `npm run build`, and `npm run typecheck` passed. The production build used a separate output directory while the two development listeners were running.
- `npx playwright test --config playwright.fastapi.config.ts` passed both Edge journeys against the launched stack and persistent `aspire_dev`. The account journey checked local-address validation, refusal before email confirmation, registration via the browser inbox, dashboard sessions, reload, logout, revoked-session refusal, profile settings and password recovery. The business journey checked an assumption and constraint, scenario editing, authenticated local WebSocket progress, four results detail views, exact-run history and export, and a second account's denied access. The matching legacy mock session and logout regression also passed.
- The first Edge attempt found that the inbox's initial referrer policy changed the form's Origin to `null`. The corrected `same-origin` policy preserves the Origin check for the inbox submission while suppressing referrer data on the callback to the other port. The browser regression now opens and uses the inbox form.
- Another Edge run reproduced a logout race. A late unauthorized activity response redirected to Sign In even though logout had already succeeded. During an explicit logout, the workspace now suppresses activity refresh and ignores any activity response already in flight. Idle expiry and authoritative revocation still apply. The business test was also corrected to include the required currency code for a monetary constraint.
- The post-restart cold compile exposed a cross-stylesheet `@apply shadow-menu` failure on the live run page. The stylesheet now uses the existing shadow token directly, preserving the visual styling.
- After the isolated PostgreSQL, API, worker and Next.js restart, restricted SQL confirmed the verified synthetic account, matching bcrypt, both saved context sections, an owned result and an export audit record. A fresh browser reopened the edited scenario, the original Memory result and the matching PDF. Interrupting ticket delivery made the browser poll the real status endpoint and finish a distinct run.

Phase 9.1A still requires shared database access and network validation, authorized hosted inventory and backup, and production SMTP. Phase 9.1B still requires the scenario deletion and retention decision and hosted WSS. Real AI execution and performance evaluation remain separate. Public deployment requires a supported Next.js release. Phase 9.1C requires those prerequisite decisions, authorized inventory reconciliation and recovery or rollback verification, a cutover window, and explicit authorization.
