# Phase 9.1A verification

The setup below records the earlier rehearsal. For the current workstation, use the [aspiredb setup and verification](aspiredb-local-verification.md).
FastAPI identity was implemented in an explicit rehearsal mode. The shared Windows PostgreSQL service still requires authenticated administrative access. The rehearsal used a separate cluster initialized with the installed PostgreSQL 19 binaries, SCRAM authentication, and the listener `127.0.0.1:55491`. The existing Supabase mode remains available.

## Phase 9.1A acceptance

| ID           | Evidence and outcome                                                                                                                                                                                                                         |
| ------------ | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| P91-AC-01    | Passed. Identified PostgreSQL 19.0 and the running Windows service.                                                                                                                                                                          |
| P91-AC-02    | Shared service loopback probe passed. Authenticated shared-instance access is blocked by missing credentials. Authenticated access passed on the isolated instance.                                                                          |
| P91-AC-03    | Passed in rehearsal. Dedicated `aspire_test` and `aspire_restore` databases. Shared-instance ASPIRE databases remain unverified.                                                                                                             |
| P91-AC-04    | Passed in rehearsal. Runtime has required DML and no schema CREATE, elevated role flags, or write access to the migration version table.                                                                                                     |
| P91-AC-05    | Passed in rehearsal. FastAPI readiness checked with the runtime role.                                                                                                                                                                        |
| P91-AC-06    | Passed in rehearsal. `alembic upgrade head` and `alembic check` ran on both isolated databases.                                                                                                                                              |
| P91-AC-07    | Passed in rehearsal. Revision `91a0001` creates users, sessions, email actions, and attempt counters. SQL tests verified constraints and rollback.                                                                                           |
| P91-AC-08    | Passed for the rehearsal implementation. PostgreSQL credentials are backend-only. Browser Auth responses exclude FastAPI bearer tokens and session credentials.                                                                              |
| P91-AC-09    | Passed in rehearsal. Registration produced a normalized PostgreSQL user with an unverified state until link consumption.                                                                                                                     |
| P91-AC-10    | Passed. Stored value was bcrypt and verified against the disposable account password. Session and one-time proof credentials are digested.                                                                                                   |
| P91-AC-11    | Passed in rehearsal. Login processed through FastAPI.                                                                                                                                                                                        |
| P91-AC-12    | Passed. JWT issuer, audience, signature and timing tests. Missing or invalid tokens and unauthorized Origin were rejected.                                                                                                                   |
| P91-AC-13    | Passed through API exchange, browser reload and restoration in a fresh browser context.                                                                                                                                                      |
| P91-AC-14    | Passed in rehearsal. Revoked session fails bearer API checks and further exchange.                                                                                                                                                           |
| P91-AC-15    | Passed. SRS minimum and letter/digit requirement, plus matching 72-byte bcrypt limit for new and reset passwords.                                                                                                                            |
| P91-AC-16    | Passed. Five failures within ten minutes cause a five-minute pause. Attempts during the pause did not extend it. The ten-minute boundary and recovery were verified.                                                                         |
| P91-AC-17    | Passed in rehearsal. Exchange did not renew idle expiry, interaction did, and the exact 60-minute deadline blocked further exchange.                                                                                                         |
| P91-AC-18    | Passed through the local SMTP sink with disposable addresses in Edge. Hosted sender and delivery remain unverified.                                                                                                                          |
| P91-AC-19    | Synthetic evidence only. A Windows DPAPI-encrypted PostgreSQL identity archive was restored to a separate disposable database. Nine restored records matched UUID, verification and password-presence state. Hosted backup approval is open. |
| P91-AC-20    | Synthetic evidence only. Import dry run, apply and repeat run preserved UUID and verification state and used the reset-required path. Hosted hash compatibility remains unverified.                                                          |
| P91-AC-21–23 | Await authorized source inventory. The application audit found no Supabase business-data calls. Business persistence belongs to 9.1B.                                                                                                        |
| P91-AC-44    | Passed only on the isolated instance. The shared listener still requires operator review.                                                                                                                                                    |

## Commands and evidence

- Database probes used Windows service inspection, `pg_isready`, `netstat`, and read-only SQL for effective listen addresses, host authentication and role privileges. `psql -X -w` against the shared service required credentials.
- The Python dependency lock was resolved and checked with uv and Python 3.11.18. `pip-audit` reported no known vulnerabilities for the tested Python environment.
- `alembic upgrade head`, `alembic check`, and `GET /health/ready` passed on the isolated target.
- `python -m pytest --tb=short --cov=app --cov-report=term-missing` passed eight tests at 77% coverage. The integration tests used real PostgreSQL.
- The concurrent Auth check confirmed only one verification replay succeeds and the fifth concurrent failed login triggers the account pause.
- `npm run test:e2e -- tests/e2e/auth.spec.ts` passed all nine existing mock Auth journeys in Edge.
- `npm test` passed 39 tests, TypeScript passed, and `npm run build` passed. `npm audit --omit=dev` still reported the known critical Next.js finding.
- `npx playwright test --config playwright.fastapi.config.ts` passed after a first cold-compile navigation timed out. Verified registration, SMTP confirmation, profile persistence, session restoration in a fresh context, rejection of a previously copied revoked credential, password reset, and sign-in with the replacement password.
- `pg_dump` and `pg_restore` exercised the disposable identity-only archive. Hosted credentials, production account data, and source project objects stayed outside the rehearsal.

## Files changed

- **Backend added:** `backend/pyproject.toml`, `uv.lock`, `.env.example`, `.gitignore`, `README.md`, `alembic.ini`, `alembic/{env.py,script.py.mako,versions/91a0001_auth.py}`, `app/{main.py,config.py,import_identities.py}`, `app/api/auth.py`, `app/db/{schema.py,session.py}`, `app/security/credentials.py`, `app/services/{auth.py,mail.py}`, package initializers, and `tests/{test_auth.py,test_foundation.py,mail_sink.py}`.
- **Frontend added:** `src/infrastructure/api/fastapi-client.ts`, `src/infrastructure/repositories/fastapi-auth.ts`, and `src/application/use-cases/fastapi-auth.ts`.
- **Frontend updated:** `src/lib/config/env.ts`, `src/infrastructure/api/read-json.ts`, `src/application/use-cases/{session,auth-notice}.ts`, `src/domain/{contracts,schemas}/auth.ts`, `src/presentation/features/auth/{confirm-link,register-form,reset-form,sign-in-form}.tsx`, `src/app/page.tsx`, `src/app/(workspace)/settings/page.tsx`, `src/app/(auth)/{register,reset-password,auth/callback}/page.tsx`, and `src/app/api/auth/[operation]/route.ts`.
- **Tests and tooling:** added `playwright.fastapi.config.ts` and `tests/fastapi/auth.spec.ts`. Updated `.env.example`, `.prettierignore`, and `eslint.config.mjs` for the rehearsal and Python environment.
- **Documentation:** added ADR 002 and this verification record. Updated ADR 001, `AGENTS.md`, `README.md`, the execution plan, architecture, API contracts, requirements traceability, source discrepancies, and phase status.

## Corrections made during verification

- The first Alembic run failed on an unused logging setup path and two foreign-key columns without explicit UUID types. The migration transaction rolled back. The corrected migration passed on both isolated targets.
- Psycopg async rejected the default Windows Proactor event loop. The service and tests now use a selector loop. The successful readiness, PostgreSQL and browser tests used that configuration.
- An initial pytest traceback displayed a disposable connection string. Its runtime credential was rotated and test traceback representations now hide the URL. The shared server and its credentials were outside that test.
- The initial repository baseline contains complete pre-edit file hashes and a partial source archive. The archive omitted bracketed route paths. A full supervised baseline is still required before cutover.

## Scope and restart instructions

Follow [backend setup](../backend/README.md). For the automated browser journey, start the backend with `uv run --locked python tests/mail_sink.py` in a separate window, set its SMTP target to `127.0.0.1:55991`, configure the exact browser origin `http://127.0.0.1:3091`, and start FastAPI and Next.js in their respective windows. Run `npx playwright test --config playwright.fastapi.config.ts` from the repository root. Use only disposable addresses at `example.com` with the test sink. The sink exposes the current link locally at port 55992 for the test harness.

### Reuse the verification environment on this Windows machine

The disposable cluster and its ACL-protected test configuration were created under `%LOCALAPPDATA%\ASPIRE-91A-Test`. Start the cluster if needed, then run the mail sink and FastAPI from separate PowerShell windows. The existing Python 3.11 environment is in `backend/.venv`.

```powershell
$rehearsal = Join-Path $env:LOCALAPPDATA 'ASPIRE-91A-Test'
& 'C:\Program Files\PostgreSQL\19\bin\pg_isready.exe' -h 127.0.0.1 -p 55491
# If that dedicated cluster is stopped:
& 'C:\Program Files\PostgreSQL\19\bin\pg_ctl.exe' -D (Join-Path $rehearsal 'pgdata') -l (Join-Path $rehearsal 'postgres.log') -o '-p 55491 -h 127.0.0.1' -w start
```

In the FastAPI window:

```powershell
Set-Location F:\ASPIRE\backend
$test = Get-Content -Raw -LiteralPath (Join-Path $env:LOCALAPPDATA 'ASPIRE-91A-Test/test-env.json') | ConvertFrom-Json
$test.PSObject.Properties | Where-Object { $_.Name -notmatch 'MIGRATION_DATABASE_URL|^RESTORE_' } | ForEach-Object { [Environment]::SetEnvironmentVariable($_.Name, [string]$_.Value, 'Process') }
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8091 --loop app.db.session:selector_loop --no-access-log
```

Start `.\.venv\Scripts\python.exe tests/mail_sink.py` from the backend in another window. In the Next.js window:

```powershell
Set-Location F:\ASPIRE
$test = Get-Content -Raw -LiteralPath (Join-Path $env:LOCALAPPDATA 'ASPIRE-91A-Test/test-env.json') | ConvertFrom-Json
$env:ASPIRE_AUTH_MODE = 'fastapi'
$env:ASPIRE_APP_ORIGIN = 'http://127.0.0.1:3091'
$env:ASPIRE_API_BASE_URL = 'http://127.0.0.1:8091'
$env:ASPIRE_BFF_KEY = $test.ASPIRE_BFF_KEY
npm run dev -- --port 3091
```

Open `http://127.0.0.1:3091/register` or run the browser test from a separate window. Do not print the configuration object or use the test inbox with real accounts.

The authorized operator must provision the intended shared-service database and restricted roles, verify effective host authentication and firewall, and approve any service/network changes. A source inventory or backup requires explicit project owner approval and a secured restore destination. Keep these gates open until verified. No business persistence, production rollout, or Supabase cutover was started.

[Approved execution plan](plans/phase-9.1-postgresql-migration.md) · [Target identity decision](decisions/002-fastapi-postgresql-identity.md)
