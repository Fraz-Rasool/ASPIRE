# Phase 9.1B development verification

Phase 9.1B runs on dedicated PostgreSQL 19 databases on the isolated loopback cluster at `127.0.0.1:55491`. This is the owner-approved development exception to the open Phase 9.1A shared-instance gate. The application and worker use `aspire_dev` for persistent development. Tests use `aspire_test`. The shared service on port 5432, the hosted Supabase project, and hosted account data were outside this work.

## Database and APIs

| Migration | Actual schema                                                                                                                                                                                                                                                                                                                                                                                                                            |
| --------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `91a0001` | Existing identity tables remain the authority for users, sessions, email actions and login-attempt limits.                                                                                                                                                                                                                                                                                                                               |
| `91b0001` | `scenarios` stores owner, dates, status and optimistic version. `scenario_context` holds ordered assumptions and constraints with encrypted values. Descriptions are encrypted with AES-256-GCM and authenticated record/field context.                                                                                                                                                                                                  |
| `91b0002` | `analysis_runs` stores owner, scenario, request key, revision, progress, worker lease, and retry state. A partial unique index enforces one active run per scenario. `run_snapshots` holds the encrypted original inputs. `analysis_results` holds the versioned result envelope. `report_exports` records successful generation/serving or failure. `ws_tickets` stores expiring one-time digests bound to the session, run and origin. |

Relationships use owner-consistent foreign keys for scenarios, runs, and export records. The runtime can select and insert immutable snapshots and results. It cannot update them or make schema changes. The full agent outputs, debate, consensus, approved evidence references, trend, risk, outcomes, confidence, recommendation and explanations are nested in the versioned result envelope. Phase 7 continues to parse the optional sections separately and shares the same mandatory result gate.

| API                                                                                            | Development behavior                                                                                                                                                                                   |
| ---------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `GET/POST /api/scenarios`, `GET/PUT /api/scenarios/{id}`, `POST /api/scenarios/{id}/duplicate` | Owner-scoped list, draft, save, retrieval, versioned edit and duplicate. The dashboard reads the same repository.                                                                                      |
| `DELETE /api/scenarios/{id}`                                                                   | Checks owner and returns a retention conflict for the owner. Destructive or user-visible durable deletion remains gated while the revised SRS cascade and Phase 8 history preservation are reconciled. |
| `POST /api/analyses`, `GET /api/analyses/{run}`, `POST /api/analyses/{run}/cancel`             | Transactional snapshot/start, status, explicit cancellation, idempotency key and duplicate-active rejection.                                                                                           |
| `GET /api/analyses`, `GET /api/analyses/{run}/results`                                         | Owner-scoped history with cursor, filtering and ordering, plus exact completed payload. The existing Memory UI retrieves the owner’s pages server-side for its client filter controls.                 |
| `POST /api/analyses/{run}/ticket`, `/ws/runs/{run}`                                            | BFF-owned issuance of a short-lived, single-use ticket. FastAPI revalidates session and ownership. The browser polls every five seconds when the connection drops.                                     |
| `GET /api/analyses/{run}/report?format=pdf`                                                    | Run ownership and completion gate, validated original inputs and stored values, on-demand PDF and export audit. Next.js forwards through the existing private download route.                          |

## Test evidence

- The final PostgreSQL suite passed **10 tests at 77% coverage**. It checked draft and context persistence, stale edits, ciphertext at rest, cross-owner scenario and run reads, concurrent starts and idempotency, lease expiry and claim recovery, one retry before failure, cancelled and failed export refusal, audit insertion, history filters and cursor ordering, ticket replay, wrong-Origin rejection and ticket expiry.
- The FastAPI Edge account journey passed. The durable workflow Edge journey passed on a targeted rerun. It created a PostgreSQL scenario, verified the dashboard, connected to the run over a WebSocket, opened Results and all four analytics routes, edited the scenario, reopened the exact snapshot through Memory, downloaded a PDF and verified isolation from another account.
- After stopping and restarting PostgreSQL, FastAPI and the worker, a fresh API session and a fresh Edge sign-in reopened the edited scenario, the original stored result and its report. Restricted role checks confirmed the runtime still lacked schema creation and snapshot mutation privileges.
- With live ticket delivery interrupted in Edge, the browser polled the real status endpoint, reached a new completed run, and showed both run identities in Memory. A separate browser journey established a working loopback WebSocket.
- The initial browser run exposed a time-zone mismatch. The PostgreSQL server returned local-offset timestamps while the frontend contract expected UTC. Serialization now normalizes timestamps to UTC. A separate stale test expected the former placeholder WebSocket contract. It now checks the actual ticket flow and secure origin requirement.
- The downloaded report matched the selected run’s synthetic recommendation, 78% confidence, Growing trend, 46/100 risk, and original assumption value of 145 after the live scenario was edited to 716. The final renderer produced three nonempty pages. Text extraction and page rendering confirmed these values and the development fixture label.
- Frontend formatting, linting, TypeScript, the production build, and all 39 unit tests passed. The frontend dependency audit still reports the known critical Next.js advisory.
- All 22 legacy Edge cases passed across two runs. `npm run test:e2e` passed 19 on the full run. Three timed out during recovery, scenario save, or the signed-out results redirect. All three passed on a targeted rerun after the concurrent verification processes had stopped. No application changes were needed between those runs.
- Updated cryptography to 50.0.2 after the dependency audit flagged the initially resolved version. The Python audit passed after the upgrade.

## Real data paths and development fixtures

PostgreSQL, FastAPI authorization, worker claiming, run lifecycle, WebSockets, Memory and PDF handling are genuine integration. The analytical values come from a versioned synthetic fixture using the Phase 7 contract. They are persisted and labeled in the UI and PDF. The fixture runner is opt-in, restricted to loopback, and refused in production. No external inference or source collection was enabled. No durable business features were added to the legacy Supabase environment.

## Changes and verification

- Backend migrations and schema are under `backend/alembic/versions` and `backend/app/db/business.py`. Endpoints and services are in `backend/app/api/{business,analysis}.py`, `backend/app/services/{scenarios,runs,reports}.py`, and `backend/app/worker.py`. AES-GCM lives in `backend/app/security/business.py`. The Python manifest and lockfile add cryptography and ReportLab.
- The FastAPI adapters are in `src/infrastructure/repositories/fastapi-{scenarios,analysis}.ts`. Wire-up spans the existing scenario/analysis application use cases, scenario actions and editor, dashboard, result routes, Memory, and the Next.js analysis endpoints. A same-origin ticket POST and the configured loopback WebSocket extend the existing progress client. Existing screens and theme providers remain in use.
- Automated evidence is in `backend/tests/test_business.py`, `tests/fastapi/business.spec.ts`, and the updated socket test in `tests/unit/analysis.test.ts`. The approved plan tracks the milestone outcomes.
- `alembic upgrade` applied both versioned migrations on `aspire_dev` and `aspire_test`. A DPAPI-protected `pg_dump` restored into `aspire_91b_restore`; schema revision, scenario records, snapshots and results were verified. Backup SHA-256 `2d3907340d23b748986ff55af3d02693d818cb2411c03e8ca7cb2aebcb1ce5b0`.
- The observed shared listener remains bound to all IPv4 and IPv6 interfaces on port 5432. Development traffic and the backup rehearsal used port 55491 only. Keep credentials and the application key server-side and outside the database backup. Avoid restoring over the active database.

### File inventory

- **New backend files:** `backend/app/db/business.py`, `backend/app/api/{business,analysis}.py`, `backend/app/security/business.py`, `backend/app/services/{scenarios,runs,reports}.py`, `backend/app/services/{scenario-catalogue,development-result-v1}.json`, `backend/app/worker.py`, and migrations `91b0001_scenarios.py` and `91b0002_durable_runs_results_tickets_and_report_.py`.
- **Updated backend files:** `backend/app/{config,main}.py`, `backend/alembic/env.py`, `backend/{.env.example,pyproject.toml,uv.lock,README.md}`, and `backend/tests/test_auth.py`. New PostgreSQL coverage is in `backend/tests/test_business.py`.
- **New frontend files:** `src/infrastructure/repositories/fastapi-{scenarios,analysis}.ts` and `src/app/api/analyses/[runId]/ticket/route.ts`. New Edge verification is in `tests/fastapi/business.spec.ts`.
- **Updated frontend files:** `src/infrastructure/api/{analysis-client,fastapi-client}.ts`, `src/infrastructure/repositories/fastapi-auth.ts`, `src/lib/config/env.ts`, `src/application/use-cases/{analysis,scenarios,scenario-mutations,workspace}.ts`, `src/domain/contracts/{analysis,auth,history,report,result,scenario,workspace}.ts`, and `src/domain/schemas/scenario.ts`.
- **Updated routes and UI:** `src/app/api/analyses/[runId]/{route.ts,report/route.ts}`, `src/app/api/auth/[operation]/route.ts`, `src/app/(workspace)/{dashboard/page.tsx,memory/page.tsx,runs/[runId]/live/page.tsx,scenarios/actions.ts}`, `src/presentation/features/{live-analysis/{live-analysis,managed-runs},memory/memory-history,results/{result-header,result-panels,analytics/market-intel},scenarios/{scenario-actions,scenario-editor},workspace/workspace-home}.tsx`, and `tests/unit/analysis.test.ts`.
- **Documentation:** Added this report. Updated the execution plan, API contracts, requirements traceability, phase status, scenario deletion discrepancy, and backend setup.

## Independent verification on Windows

The protected configuration file is `%LOCALAPPDATA%\ASPIRE-91A-Test\business-env.json`. See [Phase 9.1A restart steps](phase-9-1a-verification.md#reuse-the-verification-environment-on-this-windows-machine) for the isolated PostgreSQL cluster and the mail sink. In the FastAPI and worker windows, load runtime settings from `business-env.json` using the backend example. In the Next.js window, use that file only to read the BFF key and set the frontend variables from the Next.js example. Also set `ASPIRE_WS_ORIGIN=ws://127.0.0.1:8091` there. PostgreSQL credentials and the data encryption key belong in backend processes. Start the worker from `F:\ASPIRE\backend` with the same runtime-only settings as FastAPI and run `.\.venv\Scripts\python.exe -m app.worker`. Use Python 3.11 and the locked dependencies.

For a controlled restart of the isolated cluster, stop the rehearsal API and worker, then use the following commands. Start the API, worker, and frontend again and check `/health/ready` on port 8091.

```powershell
$rehearsal = Join-Path $env:LOCALAPPDATA 'ASPIRE-91A-Test'
& 'C:\Program Files\PostgreSQL\19\bin\pg_ctl.exe' -D (Join-Path $rehearsal 'pgdata') -m fast -w restart
Invoke-RestMethod http://127.0.0.1:8091/health/ready # Run after restarting FastAPI.
```

Register at `http://127.0.0.1:3091/register` with a disposable `example.com` address. Obtain the verification link through the local test inbox. Create a scenario, add an assumption and a constraint, and run analysis. Use Memory to reopen the result and export its PDF after editing the current scenario. Run the automated workflow with `npx playwright test --config playwright.fastapi.config.ts`. For backend automation, set the test database configuration and run `python -m pytest --cov=app --cov-report=term` inside the backend environment.

## Open gates

- **Phase 9.1A:** intended shared PostgreSQL access, role provisioning, listener/HBA/firewall validation, hosted Supabase account inventory and backup, and production SMTP remain open.
- **Phase 9.1B:** the scenario deletion/retention decision and hosted WSS deployment remain open. The production AI runner and its performance evidence remain outside this development milestone.
- **Phase 9.1C prerequisites:** authorized source inventory and reconciliation, verified recovery delivery, approved retention and cutover windows, a recoverable source baseline, private database connectivity, supported Next.js before public release, and explicit authorization to proceed.

[Execution plan](plans/phase-9.1-postgresql-migration.md) · [Backend setup](../backend/README.md)
