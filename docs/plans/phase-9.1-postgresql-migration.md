# ASPIRE Phase 9.1 — PostgreSQL migration execution plan

## 1. Purpose and intended outcome

Replace Supabase Auth with FastAPI-managed identity and a dedicated PostgreSQL database. Connect the existing Next.js frontend to durable, owner-scoped scenarios, analysis runs, results, Memory, and PDF export. Preserve all sixteen SRS screens and their current visual design.

Execute the migration in three milestones: **9.1A PostgreSQL Foundation and Authentication**, **9.1B Durable Business Workflows**, and **9.1C Authentication Cutover and Complete Supabase Removal**. Each milestone ends at a verification gate and a safe stopping point. This document defines the work. Implementation, administrative changes, hosted data access, and cutover require the authorizations described below.

## 2. Project background and completed phases

ASPIRE is a university business decision-support prototype in `F:\ASPIRE`. The frontend uses Next.js 14 App Router, React 18, strict TypeScript, Tailwind 3, and shadcn/ui. Preserve the single Business User role and the CEO, Finance, Marketing, and Product agents. Preserve the decision-first result hierarchy, approved citations, Light by default, persistent Dark and System preferences, and accessibility behavior.

Phases 0–2 established the design system, account flows, and public landing page. Phases 3–3.5 established the workspace and recorded partial hosted Auth verification. Phases 4–5.5 verified scenario management and live run workflows in the loopback demo. Phases 6–8 verified the results overview, analytical details, Memory, genuine example PDF downloads, and Settings in that demo. The project owner reported successful hosted signup and receipt of a recovery email. Hosted password reset completion was deferred. Phase 8 recorded 39 passing unit tests and 22 Edge journeys passing across runs and targeted reruns. These are baseline results. Repeat the relevant tests during migration.

Read [phase status](../phase-status.md), the [Phase 3.5 gate](../phase-3-5-verification.md), the [Phase 8 evidence](../phase-8-verification.md), and the [frontend roadmap](../frontend-roadmap.md).

## 3. Current repository state and verified audit findings

| Area               | Verified state                                                                                                                                                                                                                                                                                                                                              |
| ------------------ | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Identity           | Supabase Auth handles hosted email/password accounts, verification, recovery, sessions, and display names. Next.js separately tracks its active and recovery deadlines with signed cookies.                                                                                                                                                                 |
| Scenarios and runs | `src/infrastructure/mocks/scenarios.ts` and `src/infrastructure/mocks/analysis.ts` use owner-scoped process memory. Hosted repository selectors in `src/application/use-cases/scenarios.ts` and `analysis.ts` return `null`. The demo records reset with the process.                                                                                       |
| Workspace          | `src/application/use-cases/workspace.ts` produces an unavailable snapshot outside mock mode. `src/app/(workspace)/dashboard/page.tsx` directly imports `mockScenarios` for saved scenarios.                                                                                                                                                                 |
| Live progress      | A same-origin server-sent events route serves the demo. `src/infrastructure/api/analysis-client.ts` has a WebSocket branch. The hosted live page passes `null` for the stream.                                                                                                                                                                              |
| Results and export | A shared validator gates completed results. The selected run supplies the historical scenario snapshot. The Next.js PDF route and `src/infrastructure/reports/demo-pdf.ts` only serve example reports.                                                                                                                                                      |
| Backend            | No FastAPI application, Python dependency manifest, Alembic setup, or PostgreSQL business migrations were found in this checkout. `ASPIRE_API_BASE_URL` is declared and unused. The sole SQL migration is the Supabase Auth hook.                                                                                                                           |
| Local database     | PostgreSQL 19.0 tools exist in `C:\Program Files\PostgreSQL\19\bin`. Windows service `postgresql-x64-19` was running. `pg_isready` accepted connections at `127.0.0.1:5432`. A Windows listener check also showed `0.0.0.0:5432`. Firewall reachability, effective `pg_hba.conf`, authenticated database access, and existing ASPIRE roles were unverified. |
| Change tracking    | The audited folder had no Git metadata. Recheck this before implementation. Record the exact starting revision or an approved source snapshot and rollback artifact before changing it.                                                                                                                                                                     |
| Hosted data        | The audit inspected source code and configuration key names. Hosted project data, hooks, buckets, and individual accounts were outside that audit. Section 18 defines how to establish the actual inventory.                                                                                                                                                |

## 4. Complete Supabase dependency inventory

| Repository path                                                                                                                                          | Role and migration action                                                                                                                                                                                                                                  |
| -------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `src/infrastructure/repositories/supabase-auth.ts`                                                                                                       | Calls `signInWithPassword`, `signUp`, `resetPasswordForEmail`, `resend`, `exchangeCodeForSession`, `verifyOtp`, `getUser`, `getSession`, `updateUser` for passwords and `full_name`, and `signOut`. Replace through the existing auth repository boundary. |
| `src/infrastructure/supabase/server.ts`                                                                                                                  | Creates the Supabase server client and adapts provider cookies. Remove after cutover.                                                                                                                                                                      |
| `src/infrastructure/supabase/browser.ts`                                                                                                                 | Defines a browser client factory with no callers found. Remove during cleanup.                                                                                                                                                                             |
| `src/middleware.ts`                                                                                                                                      | Recognizes Supabase cookies and calls `getUser` to refresh them. Remove that path after FastAPI sessions are proven.                                                                                                                                       |
| `src/application/use-cases/session.ts`                                                                                                                   | Selects Supabase Auth and binds ASPIRE cookie proofs to provider identity and session IDs. Delegate authoritative checks to FastAPI in the new mode.                                                                                                       |
| `src/app/api/auth/[operation]/route.ts`, `src/application/hooks/use-confirm-link.ts`, `src/infrastructure/api/auth-client.ts`                            | Browser-facing Auth routes and clients. Keep their same-origin contracts where practical. Adapt proof handling, session cookies, and status mapping.                                                                                                       |
| `src/app/(auth)/auth/callback/page.tsx`, `src/domain/contracts/auth.ts`, `src/domain/schemas/auth.ts`, `src/presentation/features/auth/confirm-link.tsx` | Supabase PKCE and OTP proof shapes and callback copy. Replace provider-specific shapes and keep the confirmation and recovery screens.                                                                                                                     |
| `src/presentation/features/auth/sign-in-form.tsx`, `src/app/(workspace)/settings/page.tsx`                                                               | Supabase mode type and provider-specific copy. Update without redesigning either screen.                                                                                                                                                                   |
| `src/lib/config/env.ts`, `.env.example`, ignored `.env.local`                                                                                            | Supabase mode, `NEXT_PUBLIC_SUPABASE_URL`, and `NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY`. Remove provider entries from active configuration at cutover. Inspect environment key names only.                                                                   |
| `package.json`, `package-lock.json`                                                                                                                      | Direct `@supabase/ssr` and `@supabase/supabase-js` dependencies, with transitive Auth, PostgREST, Storage, Realtime, Functions, and Phoenix packages. Regenerate the lockfile after removal.                                                               |
| `tests/unit/supabase-email.test.ts`                                                                                                                      | Provider email-link coverage. Replace with equivalent FastAPI adapter and integration coverage before removing the old test.                                                                                                                               |
| `supabase/migrations/202612050001_password_verification_hook.sql`                                                                                        | Depends on `auth.users` and `supabase_auth_admin`. Reimplement the policy in FastAPI and PostgreSQL. Archive the SQL outside active migrations. Hosted hook activation is unverified.                                                                      |

The audit found no application calls to Supabase business tables, RPC, Storage, Realtime, or Edge Functions and no generated Supabase database types. Also review `AGENTS.md`, `README.md`, and `docs/{api-contracts,architecture,frontend-roadmap,phase-status,requirements-traceability,source-discrepancies,supabase-setup,phase-3-5-verification,phase-8-verification}.md` plus `docs/decisions/001-authentication.md`. Update active instructions. Preserve historical evidence.

## 5. SRS requirements and business rules

Use the revised SRS/SDS as the primary source. The audited copy is `F:\Studiees\Final Year Project\SRS\ASPIRE_SRS_SDS_v2.0.docx`. A PDF copy and `ASPIRE_SRS_SDS_v1.0.pdf` are in that directory. Use the panel commitments, original SRS/SDS, mockup, and engineering decisions in the order given by `AGENTS.md`. Record discrepancies rather than silently changing a requirement.

- Cover FR-1, FR-2, and FR-14–18 directly. Preserve the validated result and integration contracts for FR-3–13 and the boundaries of all thirteen modules.
- Preserve BR-1 owner-only access, BR-2 password policy, BR-3 60-minute inactivity, BR-4 title and at least 50 description characters before analysis, and BR-5 one active run per scenario.
- Preserve BR-6 at most three debate rounds, BR-7 four approved trend labels, BR-8 risk scale and categories, BR-9 recommendation with confidence and structured explanation, BR-10 limited evidence with a 0.6 confidence cap, BR-11 approved and deduplicated sources, and BR-12 one retry per failed stage.
- Revised SRS §3.2, UC-1 exception 5b, explicitly requires a **five-minute account pause after five failed attempts in ten minutes**. Preserve the exact rule.
- Retain API-1–12. Implement the Phase 9.1 Auth and business routes in scope and document API-12’s n8n contract. CI-2 requires secure WebSockets with five-second fallback polling. FR-15 sets a two-second progress target for a healthy socket.
- Preserve the nonfunctional targets in [traceability](../requirements-traceability.md), including 1366 × 768 results visibility, WCAG 2.1 AA, security and isolation, dashboard performance, and backend test coverage. Record which tests use real services and which use fixtures.

## 6. Architectural conflicts and decisions

| Decision                                                | Implementation consequence                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                               |
| ------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| **FastAPI will own identity.**                          | The approved migration supersedes the Supabase identity direction in `AGENTS.md` and ADR 001. Add `docs/decisions/002-fastapi-postgresql-identity.md` in 9.1A and mark ADR 001 superseded for the target architecture. Document the coexistence window. Finalize active setup instructions at cutover.                                                                                                                                                                                                                                                                                                                   |
| **Scenario deletion requires an SRS decision.**         | Revised SRS §4.4 explicitly describes cascading scenario deletion through assumptions, runs, and results. Phase 8 preserves terminal history after a demo scenario is deleted. `docs/source-discrepancies.md` currently says the SRS does not specify this cascade. Correct that entry. Propose a user-facing delete that hides the scenario and preserves independently owned history. Require project and SRS owner approval of retention and purge semantics before enabling durable deletion. Block deletion during an active run. Until approval, fail closed for durable deletion while other 9.1B work continues. |
| **Document the physical schema mapping.**               | The revised SDS lists normalized entities and relationships. Use normalized ownership and lifecycle tables plus a versioned, validated result payload for nested analytical values. Map the payload to each SDS entity and record any approved divergence from prescribed physical tables. Obtain SRS owner approval if the physical layout is graded as mandatory.                                                                                                                                                                                                                                                      |
| **Keep one identity provider per running environment.** | During rehearsal, the old environment can continue using Supabase while an isolated environment uses FastAPI. Never fall back from a failed FastAPI login or protected request to Supabase or demo data.                                                                                                                                                                                                                                                                                                                                                                                                                 |
| **Preserve the approved stack and UI.**                 | Keep the existing Next.js 14 frontend for local migration work. Public deployment requires resolving the documented support issue. Preserve device-local theme and read-only verified email. A verified email-change feature requires a separate approved flow if scoped in. [Next.js support policy](https://nextjs.org/support-policy)                                                                                                                                                                                                                                                                                 |

## 7. Target FastAPI and PostgreSQL architecture

```text
Browser
  ├─ Same-origin pages and /api/* → Next.js → FastAPI REST → PostgreSQL
  └─ /ws/runs/{run_id} → approved WebSocket ingress → FastAPI → run state
                                                            ↑
                                                     analysis worker
```

Put FastAPI under `backend/`. Use `backend/app/api/` for routes and Pydantic DTOs, `backend/app/services/` for use cases, `backend/app/db/` for schema and repositories, and `backend/app/security/` for identity, encryption, and credentials. Keep the analysis worker behind a runner interface and use the same run repository for progress, results, Memory, and export. Use a separate worker process so browser requests and web process restarts do not own the lifetime of a run.

Keep Next.js route handlers and server actions thin. Use the existing application use cases and TypeScript contracts. Point the server-only `ASPIRE_API_BASE_URL` at a validated FastAPI REST origin. Use a separate configured WebSocket ingress when the hosting layout requires it. Keep Next.js database credentials out of the design.

Scope the runner to durable orchestration contracts, lifecycle, and recovery. Keep LangGraph, LangChain, retrieval, analytics predictors, FAISS or ChromaDB, market ingestion, n8n, and AI evaluation on their approved tracks. A deterministic runner may exercise the real database and API in dedicated development or testing. Label its outputs and disable it in production. Return an explicit unavailable response when the production runner is unconfigured.

## 8. Required database schema and relationships

| Proposed table        | Required fields and constraints                                                                                                                                                                                                    |
| --------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `users`               | UUID PK, normalized unique email, display name, nullable bcrypt hash for reset-required accounts, verified timestamp, active/reset state, creation and update timestamps.                                                          |
| `auth_sessions`       | UUID PK, user FK, unique opaque credential digest, creation, last meaningful activity, absolute deadline, revocation fields. Index active sessions by user.                                                                        |
| `email_action_tokens` | User FK, purpose, unique digest, issuance, expiry and consumption. Give recovery grants a separate purpose and limited endpoint scope.                                                                                             |
| `auth_attempts`       | Keyed account or rate-limit subject, bounded recent failures and `locked_until`. Make concurrent updates atomic. Use generic behavior for unknown addresses and bound retained records.                                            |
| `scenarios`           | UUID, owner FK, title, status, version, timestamps, ciphertext/encryption metadata and deletion fields subject to the retention decision. Unique `(id, owner_id)`.                                                                 |
| `scenario_context`    | Ordered assumption and constraint rows with scenario FK, kind and value. Preserve catalogue IDs and compatible legacy values. Store sensitive values encrypted where required.                                                     |
| `analysis_runs`       | UUID, owner and scenario FKs, creation/start/terminal timestamps, status, revision, stage/debate state, safe failure category, worker lease and retry state. Use a partial unique index on scenario ID for `queued` and `running`. |
| `run_snapshots`       | One immutable row per run. Include scenario/version reference, title, frozen context, snapshot format version and encrypted sensitive data.                                                                                        |
| `analysis_results`    | Unique run FK, result UUID, completion timestamp, schema version, versioned validated payload, and approved summary fields needed for history search and sort. Keep scenario description in the encrypted snapshot.                |
| `report_exports`      | Run and owner relationship, generation timestamp, status and report version. Record no report bytes in the audit table.                                                                                                            |
| `ws_tickets`          | Unique token digest, session and run references, expected Origin, expiry and used timestamp. Consume once, atomically.                                                                                                             |

Use UUIDs and UTC-aware timestamps. Index foreign keys plus owner/date history access. Where related rows repeat ownership, enforce it with composite foreign keys. Document the mapping to SDS entities for agent output, consensus, risk, trend, prediction, evidence, confidence, and simulation. Keep market or vector references extensible. Add pgvector only if independently approved and required.

## 9. PostgreSQL Windows service configuration

Start with read-only checks. Use the installation’s executables even when `psql` is absent from `PATH`.

```powershell
Get-Service postgresql-x64-19
& 'C:\Program Files\PostgreSQL\19\bin\postgres.exe' --version
& 'C:\Program Files\PostgreSQL\19\bin\pg_isready.exe' -h 127.0.0.1 -p 5432
netstat -ano -p TCP | Select-String ':5432\s+.*LISTENING'
```

With authorized database administration, inspect `SHOW server_version`, `SHOW listen_addresses`, `SHOW port`, `SHOW config_file`, and `SHOW hba_file`. Review the effective `pg_hba.conf` rules, Windows Firewall, and other applications sharing the service. Verify dedicated application and test databases. Use `aspire_dev` and `aspire_test` as proposed local names after checking for existing databases. Use distinct migration and runtime roles scoped to their database. Give the runtime role only the required connection, schema, and DML grants.

The observed `0.0.0.0` listener is a gate before importing account data. Prefer a loopback-only instance for local ASPIRE. A shared-service configuration edit, firewall change, or restart needs administrator approval and impact review. If the shared service cannot be safely changed, propose an isolated local instance with a different port. Recheck the effective listener and role privileges after any approved change.

## 10. Backend dependency and version strategy

Use Python **3.11**, FastAPI, Uvicorn with WebSocket support, Pydantic v2 and settings, SQLAlchemy 2.x, Psycopg 3, and Alembic. Use maintained bcrypt, a maintained JWT library, `cryptography` for AES-GCM, and a tested PDF library such as ReportLab for hosted reports. Use pytest, coverage, and HTTPX for tests.

Declare direct requirements in `backend/pyproject.toml` and check in a reproducible Python 3.11 dependency lock covering Windows development and the Linux container. Verify native wheels, compatibility with installed PostgreSQL and the deployment target, and security advisories before locking. Pin transitive packages through the lock. Keep Auth, persistence, and worker setup independent from heavy AI libraries where possible. Record any supported-version or Windows-specific constraints in `backend/README.md`.

## 11. SQLAlchemy connection and session architecture

Create one SQLAlchemy async engine per process with `postgresql+psycopg`, bounded pool sizes, connection health checks, and explicit timeouts. Use one `AsyncSession` per REST request or worker transaction. Roll back on exceptions, release sessions in `finally`, and dispose of the engine on shutdown.

Keep transaction control in services. Repositories accept a session and verified principal and use bound parameters. Hold row locks only across the relevant database operations. Release DB connections before waiting for SMTP, providers, PDF generation, or WebSocket messages. Each WebSocket revalidation uses a short-lived database session.

Expose a process liveness check and a readiness check for database connectivity and schema compatibility. Return sanitized errors. A backend or DB outage remains visible as unavailable, including from Next.js.

## 12. Alembic migration strategy

Create `backend/alembic.ini` and `backend/alembic/`. Use a dedicated migration credential injected outside source control. Apply reviewed migrations explicitly. Keep migration application and schema privileges out of web startup.

1. Add identity and security tables.
2. Add scenarios and ordered context.
3. Add runs, immutable snapshots, results, report audit, and WebSocket tickets.
4. Use a separately invoked import command for authorized source data.

Test `alembic upgrade head` from empty and from the previous revision on dedicated test databases. Verify constraints with integration tests. Use additive schema changes during the rollback window. Use a forward fix or restore rehearsal on a separate database for incompatible changes. Production rollback must preserve accepted data.

## 13. Authentication architecture

Keep browser-facing `POST /api/auth/[operation]`, same-origin JSON submissions, safe return paths, and existing form UX. Preserve backend API-1 `POST /api/auth/register` and API-2 `POST /api/auth/login`. Map the browser `/sign-in` operation to backend login. Add FastAPI endpoints for current user, logout, activity, profile, verification, resend, recovery, and password reset. Document status and error mapping in `docs/api-contracts.md`.

Normalize email consistently with the frontend and preserve `full_name` as display metadata on the single user record. Use generic credential, registration, and reset responses and explicit trusted Origins. Preserve the minimum of eight characters including an ASCII letter and digit. For new bcrypt passwords, enforce a **72 UTF-8 byte maximum** consistently in the browser and server, with a clear validation message. Confirm imported credentials separately and use the recovery path for an incompatible account.

## 14. JWT and authoritative session management

After successful login, FastAPI issues a short-lived signed JWT and an opaque session credential for the Next.js server integration. The BFF sets the opaque credential in a host-only, HttpOnly, SameSite=Lax cookie. Use Secure under HTTPS. The browser gets no bearer token in JavaScript, localStorage, or URLs. Use a server-only exchange so Next.js can obtain a short JWT from a valid session credential during SSR and BFF requests, without cookie writes during Server Component rendering. Keep the cookie scoped to the ASPIRE origin.

Use signed claims `sub`, `sid`, `iss`, `aud`, `iat`, and `exp`. Pin the signing algorithm, use a server-only key with versioning, and check the referenced session on protected calls. Begin with a five-minute JWT lifetime and a 12-hour configurable absolute session deadline. The **60-minute inactivity deadline** applies independently. Use server time and expire at the deadline. Return the deadline to the existing workspace inactivity UI.

Renew inactivity through the existing interaction-based activity path and approved intentional mutations. JWT exchange, polling, prefetch, page verification, PDF status checks, and WebSocket heartbeats leave the idle clock unchanged. Logout revokes the session row before reporting revocation confirmed. Clear browser credentials on logout even if the backend is unavailable, surface unconfirmed revocation, and let the server’s deadline limit the outstanding session. Reset revokes all active sessions for that account. Test expired, revoked, and previous-provider credentials against REST and WebSockets.

## 15. Login-attempt protection

Implement a transaction-safe rolling ten-minute window. The fifth failed password check sets the account pause to five minutes from that failure. Attempts received while paused do not extend the pause. Define exact boundary behavior with a controlled clock and test it. A successful permitted sign-in clears the applicable failure state. Use atomic writes across concurrent backend instances.

Apply separate abuse limits for IPs and unknown identities. Keep public responses generic and avoid confirming account existence through error detail. Record safe security events without passwords, raw tokens, or unnecessary personal data. Port the policy and test vectors from the existing mock and provider hook. Keep provider event assumptions out of the new implementation.

## 16. Email verification and password recovery

Use a mail adapter with an authorized SMTP sender and explicit public callback origin. Provide a local mail sink for integration tests. Store only digests of high-entropy, purpose-bound, expiring proofs. Start with 24 hours for verification, 30 minutes for recovery links, and a 15-minute reset-only grant. Document these as configurable implementation defaults.

An email GET shows the existing confirmation screen. The authorized POST consumes the proof atomically. Verification can establish a fresh active session and return to the dashboard. Recovery can only establish a reset-only grant. Changing the password consumes that grant and revokes other sessions. Retrying or clicking a stale link shows the existing recovery/resend options. Send links only to approved test inboxes during verification. Treat SMTP delivery failure as a gate for hosted account cutover. Ensure pending Supabase links transition to the new resend path.

## 17. Existing account migration and password compatibility

After an authorized source inventory, map only verified source fields: user UUID, normalized email, approved display name, verification state, timestamps, active state, and a compatible hash if approved. Preserve UUIDs. Quarantine duplicate normalized emails, ambiguous identities, or orphaned owner references. Record aggregate reconciliation evidence without account details.

Supabase documents bcrypt hashes in `auth.users.encrypted_password`. Availability and compatibility must be proven with an authorized disposable account and the pinned verifier. If the project cannot export hashes safely or a hash is incompatible, import a reset-required account and send a purpose-bound setup link to its authorized address. An account whose source verification cannot be established must verify its address first. Use no shared default password. Require a fresh sign-in for every migrated user. [Supabase password security](https://supabase.com/docs/guides/auth/password-security)

## 18. Secure source-data backup and restoration

Require owner approval identifying the source project, authorized operator, allowed data classes, export destination, retention period, and disposable restore target. Inventory schemas, account counts, business tables, buckets and object counts, hooks, and external consumers. Inventory metadata and aggregate counts before requesting sensitive rows or hashes.

Use an authorized platform backup or database export with a version-compatible tool. If genuine business tables or objects are discovered, approve their field and owner mappings first. Keep backups encrypted with access restricted, store keys separately, and record checksum, source identifier, time, tool version, and object counts. Rehearse restoring to a separate disposable target and comparing UUIDs, relationships, verification state, and approved sample values.

Make imports repeatable with stable source UUIDs, transactional batches, and a reconciliation report. Quarantine invalid records. Preserve historical analytics as recorded. Keep generated demo records outside the import and leave unverified data classes marked as such. Use **Not Applicable** for a data class only after an authorized inventory confirms it is absent.

## 19. Replacement of frontend repository adapters

Add server-only `src/infrastructure/api/fastapi-client.ts` and modules `fastapi-auth.ts`, `fastapi-scenarios.ts`, `fastapi-analysis.ts`, and `fastapi-workspace.ts` under `src/infrastructure/repositories/`. Require the configured `ASPIRE_API_BASE_URL` for `fastapi` mode. Accept HTTPS or HTTP loopback for development, validate the origin, use bounded timeouts, and parse responses at the boundary with Zod. Keep browser transport code separate from backend credentials.

Update `src/application/use-cases/{session,scenarios,scenario-mutations,analysis,workspace}.ts` to select the right adapter. Remove the dashboard’s direct mock import and support a typed backend workspace snapshot. Preserve the existing same-origin API and server-action surfaces, redirect allowlist, auth notices, and presentation. Move demo-only fields and controls behind the loopback mode. Normalize missing, unauthorized, conflict, throttled, invalid, and unavailable states. Derive ownership from the validated session at both server boundaries.

## 20. Durable scenario persistence

Implement API-3–6 and document detail `GET /api/scenarios/{id}` and an owner-checked duplicate operation. Preserve drafts, stable catalogue IDs, legacy context values, constraints, search, sorting, and analysis readiness. Use validated input and cover edits from two tabs with version checks. A stale write returns `409`. An unrecognized or other-owned UUID returns the same outward response. Mutations never accept an effective owner from the browser.

Keep draft validation distinct from readiness to analyze. Apply the deletion gate in §6 and use a transaction to prevent a start/delete race. Return a clear conflict if an owned run is active. Assert that scenarios and context survive independent frontend, backend, and worker restarts.

## 21. Durable analysis-run and result persistence

Implement API-7 start, API-8 progress, API-9 results, and a documented cancel extension. Start a run in one transaction with the owned scenario and its snapshot. Return `202` and a stable UUID. Enforce the one-active-run rule in PostgreSQL and support an idempotency key per owner for retrying the same start request. A different conflicting start returns `409`.

Use durable worker claims and leases, versioned progress, a bounded retry budget, and idempotent terminal writes. A lost worker lease must permit safe recovery without duplicate results. Persist the final validated result and terminal state atomically. A failed or cancelled run retains its status and historical context. Carry version-one snapshot structure, monotonic revisions, and stage timestamps through the transport. Stored payloads preserve all supplied Phase 7 data. Missing optional sections stay unavailable. Invalid recommendation, confidence, reasoning, or result identity blocks result display and export.

## 22. Historical scenario snapshots

Freeze the analyzed inputs in the start transaction. Capture title, description, ordered assumptions and constraints, scenario version, and timestamp. Use the snapshot for results, Memory summaries, and PDFs. Scenario edits and duplication leave it unchanged. The run must remain attributable to its owner even when the source scenario becomes inaccessible under the approved retention policy.

Encrypt sensitive values before the snapshot reaches PostgreSQL. Keep a missing historical snapshot explicitly unavailable. Suppress report export when the required analyzed inputs cannot be established. Verify a run before and after editing its source scenario, plus the approved deletion behavior.

## 23. Memory integration

Add owner-scoped `GET /api/analyses` with stable cursor pagination. Support existing title/run-reference, status, UTC date, and sorting controls. Cursor ordering must include a stable run ID tie-breaker. Compute totals over the documented owner-scoped population and distinguish empty history, no filter matches, and temporary service failure.

Feed `src/app/(workspace)/memory/page.tsx` and `src/presentation/features/memory/memory-history.tsx` through the existing repository boundary. Preserve active resume, terminal investigation, exact historical result reopening, and eligible export. Verify pagination across new records and equal timestamps, tab refresh, sign-out and sign-in, and service restart.

## 24. PDF report integration

Implement API-10 `GET /api/analyses/{run_id}/report?format=pdf` in FastAPI and retain the same-origin Next.js download endpoint. Reuse the current document layout and result validation concepts. Keep `src/infrastructure/reports/demo-pdf.ts` loopback-only. Build a hosted renderer under `backend/app/services/reports/` using the exact authorized result and snapshot.

Include scenario and analyzed inputs, recommendation, confidence, trend, risk, simulation, structured explanation, and approved evidence. Render charts from supplied validated values. Disclose missing observations or distributions. Generate on demand and record the outcome in `report_exports`. Keep response size bounded, set PDF MIME, safe attachment name, `private, no-store`, and `nosniff`. Keep client validation in `src/application/hooks/use-report-download.ts`. Reject unsigned-in, other-owner, unfinished, invalid, or incomplete requests using the current safe status patterns. Parse and visually inspect a real downloaded file.

## 25. WebSocket authentication and polling fallback

Preserve `/ws/runs/{run_id}` at the approved ingress. Mint a short-lived, single-use run ticket through an authenticated same-origin POST. Bind it to session, owner, run, and exact Origin. Pass it in a negotiated WebSocket subprotocol with a separate fixed application protocol and redact it from logs. Never place long-lived credentials in query strings. Accept only after validating the ticket, Origin, session, and ownership. During the connection, recheck revocation and idle expiry. Close on invalidation or terminal completion.

Use HTTPS/WSS outside loopback. For local development, allow `ws://` only on the explicitly configured loopback ingress. Enable the hosted stream in `src/app/(workspace)/runs/[runId]/live/page.tsx` only after the actual ingress is verified. Reuse versioned messages and bounded reconnect behavior in `src/application/hooks/use-live-analysis.ts`. Reconcile over API-8 on disconnect and poll every five seconds. Reconnect to the same run without starting another. Test wrong-owner, expired, reused, and wrong-Origin tickets, runtime revocation, sequence ordering, and the healthy two-second progress target.

## 26. Complete Supabase dependency removal

Perform removal in 9.1C after verified replacement flows, authorized source reconciliation, and release approval.

- Remove the active files and branches listed in §4, including provider cookie refresh and PKCE handling. Handle old cookies and outstanding links through safe expiry and reissue instructions.
- Remove the two direct SDK dependencies with npm and verify the installed tree and lockfile lose the transitive Supabase packages. Replace the provider-specific tests with equivalent FastAPI evidence.
- Remove Supabase environment keys and mode from application, examples, and authorized deployment environments. Confirm secrets remain server-side. Preserve ADR 001 and phase records as historical evidence. Archive the SQL hook and old setup instructions outside the active path.
- Run a clean dependency install, build, and end-to-end suite with all Supabase environment keys absent. Inspect server and browser requests during startup, Auth, run, Memory, and export workflows. Require zero runtime requests to Supabase.

Retain the external project and approved backups through the rollback window. Any later retirement requires separate authorization.

## 27. Data encryption and ownership authorization

Use AES-256-GCM for sensitive scenario descriptions and their historical copies. Keep versioned keys outside PostgreSQL. Use a unique nonce per encrypted value and authenticated context tied to the record and field. Describe key rotation and backup recovery in the runbook. Exclude plaintext and secrets from logs, exceptions, caches, report audits, and debug payloads. Verify with a disposable database export containing deliberately recognizable test descriptions.

Require verified principal and owner-scoped queries on scenarios, runs, results, history, report, and WebSocket operations. Return an indistinguishable outward missing response for absent and other-owned IDs. Treat PostgreSQL RLS as optional defense in depth. If adopted, use a restricted runtime role and validate transaction-scoped identity with pooling. Keep the worker isolated by run and scope its access to the required data and tools. [PostgreSQL row security](https://www.postgresql.org/docs/18/ddl-rowsecurity.html)

## 28. Testing and regression strategy

- **Backend unit:** Pydantic contracts, normalized email uniqueness, bcrypt policy, controlled-clock lockout and idle boundaries, JWT claims and expiry, token consumption, state transitions, encryption, and report eligibility.
- **Real PostgreSQL integration:** Alembic fresh and incremental upgrades, role grants, owner authorization, start concurrency, one retry, cancellation/completion races, worker recovery, restart persistence, owner-consistent FKs, immutable snapshots, history pagination, audit rows, and encrypted storage. Use `aspire_test` or disposable isolated databases.
- **Browser and transport:** Keep `tests/e2e/{auth,landing,workspace,scenario,analysis,results,analytics,memory}.spec.ts`. Run the loopback baseline and an explicit FastAPI-backed suite. Cover actual verification and recovery through a test mailbox, activity and timeout, WSS and polling, profile, exact-run PDF download, error recovery, responsive layouts, keyboard access, and Light, Dark, and System.
- **Sixteen-screen matrix:** Record SC-1 landing, SC-2 sign-in, SC-3 register, SC-4 home, SC-5 create scenario, SC-6 assumptions, SC-7 scenario detail, SC-8 scenario management, SC-9 live progress, SC-10 results overview, SC-11 agents, SC-12 Market Intel, SC-13 result details, SC-14 confidence and explanation, SC-15 Memory, and SC-16 export. Also verify supporting Auth and Settings routes.
- **Evidence:** Run `npm run lint`, `npm run typecheck`, `npm run format:check`, `npm test`, `npm run build`, `npm run test:e2e`, dependency audits, and `python -m pytest --cov=app --cov-report=term-missing` from the backend environment. Preserve the SRS backend coverage target of at least 70%. Record commands, environment, pass counts, and redacted assertions. Keep timings from test fixtures distinct from real AI performance and from the 150-case evaluation.

## 29. Migration rollback and recovery strategy

Before cutover, require a verified backup/restore rehearsal, exact release and configuration snapshots, the final account reconciliation, and an identified decision maker. Schedule a controlled source-write window or an approved final delta import. Record the final source watermark. Keep the replacement closed to new writes until the operator approves the end-to-end smoke tests.

If smoke tests fail before writes reopen, restore the prior application release/configuration and direct users back to the old sign-in path. Discard staged imports only under the applicable data-retention authorization. If writes have reopened, pause new writes, preserve PostgreSQL and its keys, reconcile accounts and business data, and choose a forward fix or an explicitly approved recovery. Reverting the application alone would strand newly written data. Retain the old Supabase project during the agreed rollback window.

## 30. Development startup instructions

These commands describe the target after implementation. Run each service in its own PowerShell window. Install backend dependencies from the checked-in lock using the exact Windows command added to `backend/README.md`. Use disposable development data.

```powershell
# Install the frontend from its lockfile.
Set-Location F:\ASPIRE
npm ci

# Set up the backend environment and migrate the dedicated development database.
Set-Location F:\ASPIRE\backend
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m alembic upgrade head

# Start FastAPI after dependency installation and configuration.
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000

# In a separate window, start the worker after 9.1B.
Set-Location F:\ASPIRE\backend
.\.venv\Scripts\python.exe -m app.worker

# In another window, start Next.js.
Set-Location F:\ASPIRE
npm run dev
```

Set Next.js server configuration `ASPIRE_AUTH_MODE=fastapi`, `ASPIRE_APP_ORIGIN=http://127.0.0.1:3000`, and `ASPIRE_API_BASE_URL=http://127.0.0.1:8000`. Set the approved WebSocket ingress for the chosen local topology. Keep the existing mock launcher and its mock session secret for loopback demo use.

Configure backend values through local ignored settings or deployment secret injection: `DATABASE_URL`, `MIGRATION_DATABASE_URL` for the migration process only, `JWT_SIGNING_KEY`, `JWT_ISSUER`, `JWT_AUDIENCE`, `ASPIRE_PUBLIC_ORIGIN`, data-encryption key configuration, SMTP configuration, and runner mode. Examples contain placeholders only. Document the local mail sink and WebSocket ingress startup. Confirm FastAPI readiness before sign-in and worker availability before starting a run.

## 31. Acceptance criteria

Track each original P91 acceptance ID independently in execution evidence. The ranges below define who verifies each item and the expected evidence.

| Original criteria | Milestone and passing evidence                                                                                                                                                                                                                          |
| ----------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| P91-AC-01–08      | A. Identify PostgreSQL, establish authenticated reachability, verify a dedicated database and restricted role, apply Alembic, inspect schema, and confirm credentials stay server-side.                                                                 |
| P91-AC-09–18      | A. Real account registration, bcrypt, FastAPI login, JWT checks, reload restoration, revocation, password policy, exact lockout and idle behavior, and verified email delivery and recovery.                                                            |
| P91-AC-19–23      | A rehearsal, C reconciliation. Record authorized backup and validated identity migration. Reconcile actual scenarios, constraints, runs, and results if source inventory finds them. Give evidence-backed dispositions for absent or inaccessible data. |
| P91-AC-24–26      | B. Independently reopen historical runs and verify scenarios and completed results after restart.                                                                                                                                                       |
| P91-AC-27–34      | B. Preserve scenario actions, real transport integration, Results Overview, four analytics views, Memory, PDF, Settings, and both themes plus System. Record any AI results supplied by a development fixture.                                          |
| P91-AC-35–40      | C. No active Supabase dependencies, environment requirements, provider fallback, or runtime traffic.                                                                                                                                                    |
| P91-AC-41–44      | A and B, then C smoke. Verify two-user isolation, PDF permissions, application encryption, and database network boundaries.                                                                                                                             |
| P91-AC-45–48      | Each milestone records engineering checks. C records all sixteen screen regressions, final docs, and remaining Phase 9 dependencies.                                                                                                                    |

Use **Passed**, **Failed**, **Fixed and Verified**, **Implemented but Not Integrated**, **Verified Using Development Fixtures**, **Blocked by External Dependency**, or **Not Applicable with Explanation**. Keep a milestone gate open where its required behavior lacks proof. Record an authorized exception explicitly if a narrower local milestone is accepted.

## 32. Final deliverables

- A runnable FastAPI backend with versioned dependencies, Alembic migrations, an isolated PostgreSQL test setup, and operator instructions.
- A Next.js frontend using the FastAPI adapters with all sixteen SRS screens covered.
- Authorized inventory, backup and restore evidence, account import and reconciliation evidence, and a cutover and rollback record.
- A traceable verification record for Auth, persisted business workflows, WSS, historical results, Memory, PDF, and isolation.
- Updated ADRs, `AGENTS.md`, `README.md`, API contracts, architecture, route map, setup instructions, phase status, requirements traceability, and source discrepancies.
- A Phase 9.2 handoff covering unavailable AI services, provider and n8n integration, operational readiness, performance, accessibility, the 150-case evaluation, and the supported Next.js deployment prerequisite.

## Ordered implementation milestones

### Phase 9.1A — PostgreSQL Foundation and Authentication

| Task                                         | Prerequisites, files, and changes                                                                                                                                                                                                                                                                     | Commands, output, verification, and failure handling                                                                                                                                                                                                                                                         |
| -------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| **A1. Establish the database boundary**      | Capture repo baseline and review SRS and `AGENTS.md`. Verify PostgreSQL with authorized admin access. Propose `backend/README.md` and a local database runbook. Verify dedicated dev/test databases and least-privilege roles before use.                                                             | Run the read-only checks in §9 and authenticated `psql` checks against the intended database. Verify actual listener, HBA, firewall, and grants. Stop administrative changes if the instance is shared or approval is missing. Continue independent design and tests with an approved isolated target.       |
| **A2. Build the backend foundation**         | Depends on a dedicated test target. Add `backend/pyproject.toml`, lock, `app/main.py`, config, DB modules, health routes, Alembic, and tests. Apply identity migrations through the restricted migration process.                                                                                     | Verify reproducible install, `alembic upgrade head`, schema constraints, health/readiness, and rollback of a failing transaction. A failed migration blocks startup for that schema until reviewed.                                                                                                          |
| **A3. Implement Auth and email**             | Depends on A2. Add Auth services/routes, security modules and mail adapter. Implement §§13–16. Update the existing frontend Auth route, session use case, schemas and callback, and add `fastapi-client.ts` and `fastapi-auth.ts`. Update ADRs and `AGENTS.md` for the target and rehearsal boundary. | Run backend Auth tests and Edge journeys on dedicated accounts. Require exact timing, replay protection, session restoration, verified delivery or a recorded external mail gate, and successful reset. On outages show safe errors. Keep the current environment’s Auth path active until cutover approval. |
| **A4. Rehearse source inventory and import** | Requires project owner authorization, approved storage, and a dedicated restore target. Add a restricted import command and mapping documentation. Use source UUIDs and the compatibility and recovery rules in §§17–18.                                                                              | Run the inventory, backup, restore, and dry-run import with redacted evidence. Reconcile all inspected records or quarantine discrepancies. If access is missing, rehearse with disposable data and keep the real cutover gate open.                                                                         |

**Exit gate.** Prove a real PostgreSQL-backed test account can register, verify, sign in, reload, recover, update its name, and sign out. Prove backend lockout, revocation, and authoritative idle expiry with controlled time. Confirm the database network and role boundaries. Record the source rehearsal outcome. **Safe stop:** FastAPI Auth is available in its isolated environment, the existing hosted identity remains available, and business routes can remain unavailable.

### Phase 9.1B — Durable Business Workflows

| Task                                                 | Prerequisites, files, and changes                                                                                                                                                                                                                                                                  | Commands, output, verification, and failure handling                                                                                                                                                                                                                                                                        |
| ---------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **B1. Persist scenarios and connect workspace**      | Requires A’s identity gate. Add scenario/context migrations, routes, repositories and integration tests. Add the FastAPI scenario/workspace adapters and update dashboard and scenario use cases. Implement owner scope, validation, encryption and concurrency. Gate deletion as described in §6. | Apply migrations to the test DB. Run a real-account scenario journey and restart all services. Verify ownership, drafts, version conflicts, and encrypted storage. Keep durable deletion unavailable until approved. Preserve unsaved form values on failures.                                                              |
| **B2. Persist run lifecycle, snapshots and results** | Requires B1. Add run/snapshot/result migrations, `backend/app/worker.py`, worker claim and terminal-write services, and a development-only runner adapter. Update analysis use cases and result DTO mapping.                                                                                       | Run real PostgreSQL concurrency and fault tests. Prove one active run, retry once, cancellation, restart recovery, monotonically increasing revisions, and immutable results. A bad payload becomes invalid or unavailable, with no fabricated result.                                                                      |
| **B3. Activate live transport and Memory**           | Requires B2 and an approved WSS ingress for hosted testing. Add WebSocket ticket and history routes. Update `analysis-client.ts`, the live page and Memory adapter. Preserve optional analytics validation.                                                                                        | Run browser and backend WSS journeys with two users, expiry, reconnect, and five-second polling. Verify stable pagination, active resume, failed-run inspection and exact result reopening. If the WSS ingress cannot be verified, keep that environment on the explicitly documented fallback and leave the WSS gate open. |
| **B4. Connect hosted-style PDF export**              | Requires B2’s result gate. Add report audit migration, renderer, API-10, and Next.js forwarding. Reuse the existing report UI and demo path.                                                                                                                                                       | Verify report ownership and invalid-response behavior, parse selected-run values, render representative pages, and check audit rows. Surface generation failure through the existing retry state. Keep exports unavailable for ineligible results.                                                                          |

**Exit gate.** A real test account can create an owned scenario that survives restart, start an analysis, open the exact stored results, find them in Memory, and download a matching PDF. A second account cannot read, subscribe to, mutate, or export that run. Confirm encryption, worker recovery, report auditing, and integrated ingress behavior. Record the approved deletion behavior or keep that acceptance gate open. **Safe stop:** the full backend path runs in an isolated environment and the old hosted identity remains available. Fixture-based AI output is labeled.

### Phase 9.1C — Authentication Cutover and Complete Supabase Removal

| Task                                                       | Prerequisites, files, and changes                                                                                                                                                                      | Commands, output, verification, and failure handling                                                                                                                                                                                                                     |
| ---------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| **C1. Reconcile source and authorize cutover**             | Requires A and B exit evidence, owner authorization, a verified restore, and a documented freeze or delta strategy. Prepare final import mappings and rollback configuration.                          | Run the authorized final inventory and import. Compare counts, UUIDs, owner relationships and verification state. Record discrepancies and any recoveries required. Stop cutover on unexpected rows, missing owners, unavailable recovery or a failed restore rehearsal. |
| **C2. Switch identity and verify before reopening writes** | Requires C1 and an approved cutover window. Activate FastAPI as the only provider in the target environment and require fresh sign-in. Verify selected imported test users and the protected workflow. | Confirm current user, login, expired provider cookies, profile, scenario read, WSS, Memory, and PDF. Reopen writes only after sign-off. On failure follow §29 based on whether the target accepted new writes.                                                           |
| **C3. Remove Supabase and finalize evidence**              | Requires successful replacement and retained rollback artifacts. Remove the active inventory in §4. Rebuild the dependency lock. Update active instructions, phase status, and traceability.           | Use a clean npm install and complete engineering and sixteen-screen checks with provider env keys absent. Audit the installed tree and runtime traffic. Confirm zero Supabase runtime dependency and requests. Preserve the source project and backups.                  |

**Exit gate.** The target starts, authenticates, and runs the protected workflows with Supabase configuration absent and zero traffic to Supabase. All applicable acceptance evidence is available and recovery ownership is documented. **Safe stop:** hand off the verified migration and open Phase 9.2 work. Keep the old project and rollback artifacts for the agreed retention period.

## Progress

### Application backend follow-through (20 December 2026)

- [x] Restore navigation and validate A foundation on m210001.
- [x] B local runtime retirement with rollback archive. Hosted reconciliation remains gated.
- [x] C–F API, typed orchestration, validated results and live updates.
- [x] G–I local history, reports, security checks, regression evidence and handoff. Hosted checks remain open.

The owner supplied the `aspiredb` connection on localhost port 5432 and selected it for regular local use. The active setup is `npm run dev` on port 3000, with the connection in the ignored backend env file. The port 55491 entries below document earlier verification. [Current setup and evidence](../aspiredb-local-verification.md)

The local Gmail registration check passed over authenticated SMTP. A disposable test account received a real message, confirmed from the original registration session, and signed back in against `aspiredb`. The verification URL used the local app origin. [Gmail setup and evidence](../aspiredb-local-verification.md#enable-gmail-delivery)

**Phase 9.1B.1 — Actual environment, authentication and PostgreSQL verification.** The checkpoint traced the manual entry point, verified the persistent runtime and schema, and introduced `npm run dev:postgres` and the browser-accessible test inbox. Owner confirmation remains pending. See the [verification record](../phase-9-1b-1-verification.md).

Development-only 9.1B is authorized on port 55491. Shared PostgreSQL and hosted gates remain open. The B1–B4 code paths passed PostgreSQL integration and the FastAPI browser workflow. The database, API and worker restarted successfully. A fresh authenticated API session reopened the edited scenario and its original historical result from PostgreSQL. A separate Edge rehearsal interrupted ticket delivery and verified REST polling through completion and reopening in Memory. Durable deletion and external WSS remain open.

**9.1B entry check:** The isolated 9.1A rehearsal passed again. The owner then approved proceeding on the isolated cluster. Authenticated access and network and role checks for the shared instance remain pending.

Phase 9.1A is in execution. The shared instance requires administrator credentials, so disposable checks use the installed PostgreSQL binaries with a separate loopback-only cluster on port 55491. The shared listener, firewall and Supabase project were left as observed.

- [x] Audit direct, indirect, and package-level Supabase dependencies.
- [x] Identify the installed PostgreSQL version, service, and observed listener.
- [x] Confirm the exact revised SRS lockout rule and deletion discrepancy.
- [ ] A1 — Verify the database network boundary, roles, and dedicated targets.
- [x] A2 — Establish FastAPI, SQLAlchemy, and Alembic against disposable PostgreSQL 19 targets.
- [x] A3 — Verify PostgreSQL-backed Auth and recovery through Edge and the disposable local SMTP sink. Hosted sender approval remains open.
- [ ] A4 — Rehearse authorized source inventory, restore, and migration.
- [ ] B1 — Scenario persistence and workspace verified in development. Durable deletion remains gated by the retention decision.
- [x] B2 — Verify durable runs, encrypted snapshots, results and worker recovery in the isolated environment.
- [ ] B3 — Loopback WebSockets, polling, and Memory passed. Hosted WSS remains open.
- [x] B4 — Verify selected-run PDF download and audit using development fixture results stored in PostgreSQL.
- [ ] C1 — Reconcile source data and obtain cutover approval.
- [ ] C2 — Switch identity and complete cutover smoke tests.
- [ ] C3 — Remove active Supabase dependencies and verify all screens.

## Decision Log

20 December 2026. The current request authorizes local runtime removal and application integration. No hosted cutover. Retain the leased queue and partial unique index. Use an outbound HTTPS stage port, one worker-owned retry and an idempotent per-attempt key pending M5 approval. Store external output in a run-bound AES-GCM envelope in existing JSONB. Keep existing fixture reads with their original integrity check. No DDL required. The dashboard continues composing the existing owned list and history APIs.

- Phase 9.1B.1 uses the persistent loopback stack at port 3091 for PostgreSQL development. Port 3000 remains the separate demo or hosted frontend depending on its launcher. Use `aspire_dev_inspector` for pgAdmin with selected-column read access.

- The owner explicitly approved the isolated 9.1B rehearsal while the full 9.1A gate remains open. No authorization was given for cutover, shared-instance changes, or hosted data migration.

| Decision                                                                     | State                            | Rationale or gate                                                                                                                                       |
| ---------------------------------------------------------------------------- | -------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Windows database rehearsal                                                   | Implemented                      | Use an isolated SCRAM-protected cluster bound to loopback on port 55491 and the installed PostgreSQL 19 binaries. Shared instance approval is separate. |
| Three milestones and FastAPI/PostgreSQL ownership                            | Approved direction               | Preserves a working identity path until the replacement is proven.                                                                                      |
| Next.js same-origin boundary and FastAPI session authority                   | Proposed implementation baseline | Preserves the existing screens and keeps credentials server-side.                                                                                       |
| Normalized ownership and lifecycle tables with versioned analytical payloads | Proposed implementation baseline | Preserves analytical detail while keeping SQL authorization and lifecycle queries simple. Confirm any required physical SDS mapping.                    |
| User-facing deletion and historical retention                                | Open                             | Obtain SRS owner approval of tombstones versus the revised cascade and document retention/purge behavior.                                               |
| Password hash import or verified recovery                                    | Conditional                      | Decide from authorized source access and a successful compatibility rehearsal.                                                                          |
| Cutover and rollback window                                                  | Open until release approval      | Confirm the source-write window, authority to reopen writes, and recovery operator.                                                                     |

## Discoveries and Surprises

20 December 2026. Next.js 16.5.3 was already installed with synchronous 14-era request handling. Updated cookies and route parameters and moved initial theme selection into the root layout with next/script. Back navigation and persisted themes passed in Edge. A disposable FastAPI registration transaction against aspiredb.public under aspire_local_app verified bcrypt, pre-confirmation rejection, verification with captured mail, login, exchange and logout. Rollback confirmed the identity was absent. 13 targeted PostgreSQL tests and 37 Vitest tests passed. A local rollback archive contains pre-change frontend sources and separately DPAPI-protected local settings. No hosted operation performed.

- The running port 3000 process came from `dev-mock.mjs`, which overrides the Supabase selection in `.env.local`. The previous verification targeted explicitly configured FastAPI on port 3091.

- The port 55491 cluster now contains a persistent `aspire_dev` database with its own runtime and migration roles, separate from `aspire_test`. Its database configuration is outside the repository. The `5432` service remains outside the rehearsal.

- Execution found no Git metadata and recorded a pre-edit hash manifest. The archive is partial because its first pass omitted paths containing route brackets.
- Windows did not have Python 3.11 on the launcher path. uv installed CPython 3.11.18 without altering the existing interpreter registrations. Psycopg async on Windows requires a selector loop. Uvicorn and the integration harness now select it explicitly.
- Initial Alembic execution exposed an unnecessary logging configuration lookup and an untyped detached foreign-key column. Removed the lookup and declared UUID types explicitly. The database transaction rolled back before retry.
- The main migration is Auth. The durable business backend is new.
- The local Windows service accepts loopback connections and also listens on all IPv4 interfaces.
- The existing WebSocket client branch has no hosted activation path.
- Revised SRS §4.4 specifies cascading deletion. The Phase 8 discrepancy record needs correction.
- The project has an on-demand PDF renderer for demo output. Hosted API-10, export auditing, and PDF isolation require integration.
- The audited folder had no Git metadata. Verify a recoverable baseline before relying on Git for rollback.

## Phase 9.1B.1 root cause

The running application at port 3000 was the in-memory demo. The persistent PostgreSQL development stack was stopped. The owner's supplied address had no matching row in `aspire_dev`. The previous browser harness exercised the separately configured FastAPI URL. The new launcher, explicit startup instructions, and visible local inbox address that environment mismatch. The historical account request was unavailable for tracing.

## Blockers

20 December 2026. No authenticated M5 endpoint or approved teammate transport was supplied. An operator must complete hosted source reconciliation and recovery testing before cutover. Hosted HTTPS/WSS ingress, load, availability and the independent 150-case scientific evaluation remain outside local evidence.

The owner’s independent check remains pending. The supplied address has no row in the authorized development database. Its historical provider and state cannot be inferred from the present database.

| Gate                          | Required resolution                                                                                                                                                                                                                          |
| ----------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Local database administration | Port 5432 requires credentials and has an IPv4 wildcard listener. The operator must confirm a private network boundary, effective HBA and firewall, and provision dedicated roles and databases before using that shared service for ASPIRE. |
| Hosted source access          | Obtain owner-approved inventory, backup, export scope, storage, and a disposable restore target.                                                                                                                                             |
| Verified mail delivery        | Configure and test an approved sender and recipient before requiring imported users to recover access.                                                                                                                                       |
| Scenario retention            | Obtain a recorded SRS decision before enabling durable scenario deletion.                                                                                                                                                                    |
| WSS and public deployment     | Verify the actual WebSocket ingress, private backend-to-database access, and a supported Next.js release before releasing publicly.                                                                                                          |
| Unavailable AI services       | Accept deterministic fixtures only as development evidence. Keep real provider behavior, performance targets that depend on it, and the panel evaluation explicitly open.                                                                    |

## Test Evidence

The final three-test FastAPI Edge suite passed together, including the cold-route probes, Back navigation, authentication, WebSocket, results, isolation, Memory, PDF and cascade. The rebuilt route table confirmed dynamic rendering for /scenarios/new. Production build, ESLint and type-check passed. See [M2 evidence](m2-verification-evidence.md) for coverage and remaining limits.

Final Python verification passed 37 database-free tests at 76.00% and 55 combined tests at 86.24%. The 22 demo browser checks and 37 frontend unit tests passed. The clean installation resolved without the retired provider SDK. A credential-free production build exposed a pre-rendered redirect on /scenarios/new, corrected with request-time rendering.

Edge business rerun passed with actual ticket issuance, socket, all result sections, Memory, download, two-account isolation, export warning, deletion and inaccessible prior report. A browser navigation check handles streamed redirects and the ticket probe verifies HTTP 401. The four-page downloaded PDF matched 10 checks including numeric risk, the stored inputs, recommendation, trend, confidence, probabilities and synthetic label. Database-free service coverage reached 76.10% in the first passing expanded run. Alembic check found no pending schema changes.

The first consolidated run passed 38 tests with 79.84% combined coverage. The database-free subset measured 49%, prompting additional service-level tests. Edge signup, profile, session restore, logout and recovery passed on isolated PostgreSQL. Cold live-page compilation outlasted the synthetic run. Browser coverage now exercises unauthenticated navigation and ticket rejection before starting the short workflow.

20 December 2026. Six business tests passed after worker and history changes. The 21 contract tests passed with synthetic HTTP transport, including encrypted result persistence across fresh worker and API engines, malformed responses, retry, deadlines, cancellation, report failure auditing, socket refresh within two seconds in the local test, logout and inactivity. External service and hosted browser latency remain unverified.

Existing evidence is the Phase 3.5 and Phase 8 records, the read-only repository audit, `pg_isready` on loopback, and the Windows listener observation. Add one row per execution check using this format:

| Date and revision  | Milestone / SRS or P91 ID        | Command or journey                                                                                          | Environment and data type                                  | Outcome and redacted evidence                                                                                                                                                                                                                                                                                          |
| ------------------ | -------------------------------- | ----------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Planning baseline  | A / P91-AC-01–02                 | Windows service, binary version, `pg_isready`, listener check                                               | Local Windows, unauthenticated probe                       | PostgreSQL 19.0, accepting loopback connections, IPv4 wildcard listener observed. Authenticated database reachability is pending.                                                                                                                                                                                      |
| 2026-12-08         | A2 / P91-AC-05–08                | Alembic upgrade and schema check on two disposable databases, restricted-role SQL and readiness probe       | Local PostgreSQL 19, synthetic only                        | Revision `91a0001` applied. Runtime DML and readiness verified. Runtime has no schema CREATE or migration writes.                                                                                                                                                                                                      |
| 2026-12-08         | A3 / P91-AC-09–18                | Python 3.11 pytest and coverage                                                                             | Real PostgreSQL, disposable accounts and captured inbox    | Eight tests passed at 77% coverage. Verified bcrypt and session/proof digests, session boundaries, lockout, reset revocation, authorization, import idempotence, and transaction rollback. Concurrent verification and lockout also passed.                                                                            |
| 2026-12-08         | A4 / P91-AC-19–23                | Synthetic import and encrypted `pg_dump` / `pg_restore`                                                     | Dedicated restore database                                 | Restored and reconciled nine disposable identity records. Hosted source inventory remains unapproved.                                                                                                                                                                                                                  |
| 2026-12-08         | A3 / P91-AC-09–18                | Edge browser and SMTP rehearsal                                                                             | Next.js :3091, FastAPI :8091, loopback PostgreSQL          | Registered, confirmed, edited profile, restored session in a fresh context, signed out, denied a copied revoked session, reset the password and logged in again.                                                                                                                                                       |
| 2026-12-08 recheck | 9.1A exit gate before B1         | Restricted-role SQL, eight backend integration tests, shared-instance listener and login probes             | Isolated PostgreSQL 19 and read-only shared-service probes | Isolated rehearsal passed at 77% coverage with revision `91a0001`. Shared port 5432 still listens on all IPv4 and IPv6 interfaces and requires credentials that were unavailable. Shared network and role checks remain open.                                                                                          |
| 2026-12-09         | 9.1B / PostgreSQL                | Incremental migrations, locked Python dependencies and pytest                                               | Local PostgreSQL 19 `aspire_dev` and separate tests        | Ten tests passed at 77% coverage. Run ownership, permissions, encrypted data, leases, retries, cursor and report audit verified.                                                                                                                                                                                       |
| 2026-12-09         | 9.1B / Browser and report        | Edge Auth journey and targeted durable workflow; PDF text extraction and rendering                          | FastAPI + loopback PostgreSQL, synthetic analysis          | Scenario saved, live connection established, Results and Analytics reopened, exact-run PDF downloaded, and second account isolated.                                                                                                                                                                                    |
| 2026-12-09         | 9.1B / Restart                   | PostgreSQL, FastAPI and worker restart, followed by fresh authentication and exact-run retrieval            | Persistent isolated `aspire_dev`                           | Revision `91b0002` remained accessible to the restricted runtime role. A fresh Edge sign-in reopened the edited value of 716, the original snapshot value of 145, and the matching PDF. Blocking ticket delivery confirmed fallback REST polling, completion of a distinct run, and both historical results in Memory. |
| 2026-12-09         | 9.1B / Backup                    | Encrypted full `pg_dump` and transactional `pg_restore`                                                     | Fresh isolated `aspire_91b_restore`                        | Restored schema and business records without changing the source. Verified scenarios, encrypted snapshots, results, and revision.                                                                                                                                                                                      |
| 2026-12-09         | 9.1B / Frontend and dependencies | `npm run build`, `npm run typecheck`, `npm run lint`, `npm run format:check`, `npm test`, dependency audits | Local clean production build, locked Python environment    | Build, types, lint and formatting passed. 39 frontend unit tests passed. Python audit passed after dependency update. The known critical Next.js advisory remains open.                                                                                                                                                |
| 2026-12-10 review  | 9.1B / Legacy browser regression | `npm run test:e2e` and targeted rerun of three cases                                                        | Edge, existing loopback demo                               | 19 passed on the full run. Three navigation timeouts passed on a targeted rerun with no application changes. All 22 cases passed across the two runs.                                                                                                                                                                  |

### Phase 9.1B.1 evidence

| Date       | Check                          | Outcome                                                                                                                                                                                                                                                                                                                 |
| ---------- | ------------------------------ | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 2026-12-11 | Environment and connection     | Port 3000 was the in-memory demo. Read-only runtime queries confirmed PostgreSQL 19.0 at 127.0.0.1:55491, `aspire_dev.public`, role `aspire_dev_runtime` and head `91b0002`. The owner's address had no local row.                                                                                                      |
| 2026-12-11 | Launcher and inspection login  | Confirmed FastAPI mode, readiness, wrong-target rejection and duplicate-port refusal. Tested the pgAdmin parameters through `psql` with the restricted inspection login.                                                                                                                                                |
| 2026-12-11 | Engineering and browser checks | Ten backend tests passed at 75% coverage. 39 frontend tests, build, TypeScript, lint and three focused Edge journeys passed. The FastAPI tests used the persistent development database.                                                                                                                                |
| 2026-12-11 | Restart                        | The isolated PostgreSQL cluster and application services restarted. Restricted SQL found the verified synthetic user, two scenario context sections, the completed run and its audited report. Edge reopened the stored result and PDF after fresh login. Blocking live ticket delivery triggered working REST polling. |

## Changes to the Original Plan

- Added a local startup and account verification checkpoint before any cutover activity. The launcher checks migrations without applying them. The development inbox identifies local delivery before the user enters registration details.

- The 9.1B rehearsal uses `aspire_dev` for persistent development and `aspire_test` for automated checks. The known corporate-hosted and shared 9.1A checks remain open.
- Local WebSockets use explicit `ws://127.0.0.1:8091` ingress and one-time run tickets. The hosted WSS gate remains open.
- Scenario deletion continues to return a retention conflict until the project and SRS owner settle cascading deletion versus historical retention. The development-only grant authorizes implementation but does not specify a retention or purge policy.

- Reframe Supabase business-table, Storage, and Realtime replacement as conditional inventory work. The application audit found no corresponding calls.
- Treat FastAPI and the business schema as new implementation. Retain the current demo as a labeled baseline.
- Make account lockout duration, idle authority, and background-traffic behavior explicit.
- Keep device theme preferences local and retain verified email as read-only within the current scope.
- Add the revised SRS deletion decision gate, a backup restore rehearsal, and a post-write rollback branch.

## Remaining Work

Record the owner's independent registration, login, and pgAdmin check when confirmed. The hosted and shared-service gates continue to require separate evidence.

The approved permanent deletion policy was implemented in M2-1. Verify approved hosted WSS ingress, and close the shared database and hosted identity gates from 9.1A. The Phase 9.1C cutover remains pending separate authorization.

Complete implementation in milestone order after separate authorization. Update this plan as decisions and evidence change. Carry forward real AI runners and data ingestion, backend performance and accessibility work beyond the verified scope, the 150-case evaluation, and production deployment preparation. Record the specific evidence needed for each remaining item in the Phase 9.2 handoff.

## Milestone Completion Status

**20 December 2026.** Local application work extends M2-1. See [current verification evidence](m2-verification-evidence.md). The hosted 9.1C exit is still blocked on source reconciliation, recovery and approval. Do not use the local acceptance record to authorize hosted operations.

**Earlier 9.1B.1 checkpoint.** The local configuration and synthetic workflow are verified. The owner's independent registration, sign-in and pgAdmin check remain pending. The overall 9.1A and 9.1B external gates remain open.

| Milestone                                                       | Current status                                                                    | Safe stopping point                                                                                      |
| --------------------------------------------------------------- | --------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------- |
| **9.1A — PostgreSQL Foundation and Authentication**             | Verified in the isolated rehearsal. Shared instance and hosted source gates open. | Isolated PostgreSQL Auth rehearsal verified, with existing hosted identity still available.              |
| **9.1B — Durable Business Workflows**                           | Local persistence and deletion verified. Hosted WSS remains open.                 | Durable workflows verified in isolation, with AI fixtures labeled and open integration gates documented. |
| **9.1C — Authentication Cutover and Complete Supabase Removal** | Local legacy runtime retired. Hosted cutover blocked.                             | Keep the hosted source and rollback artifacts until authorized reconciliation and verified restore.      |
