# API contracts

## Current browser boundary

The same-origin Next.js endpoints accept JSON, require the configured Origin, validate requests with Zod and return a discriminated response envelope. Errors use a small set of codes mapped to safe messages. Credentials, provider tokens and raw errors stay on the server.

| POST under `/api/auth`        | Input                                              | Outcome                                         |
| ----------------------------- | -------------------------------------------------- | ----------------------------------------------- |
| `/sign-in`                    | `email`, `password`, optional `next`               | Active session and allowlisted workspace route  |
| `/register`                   | `fullName`, `email`, `password`, `confirmPassword` | Generic email instructions                      |
| `/forgot-password`, `/resend` | `email`                                            | Generic reset or verification instructions      |
| `/confirm-link`               | FastAPI proof (`kind`, `token`, `purpose`)         | Sign-in confirmation or time-limited recovery   |
| `/reset-password`             | `password`, `confirmPassword`                      | Password update for a valid recovery session    |
| `/activity`, `/sign-out`      | Empty JSON object                                  | Renew activity deadline or close ASPIRE session |

Responses are `{ ok: true, data }` or `{ ok: false, code, retryAfter? }`. A demo email preview returns a local relative link. HTTP statuses cover invalid input, unauthorized access, expired links, rate limitation and service failure. Frontend timeout and offline failures are normalized separately. When implementing business features, extend the client for forbidden, not found and conflict errors, and add typed DTOs and loading, empty and success states.

## Outbound orchestration v1

This is an ASPIRE-side integration contract pending M5 agreement. The configured worker calls the exact HTTPS origin with its dedicated bearer credential. It sends no user password, session, user email, raw JWT, BFF key or database credential. Environment proxies and redirects are disabled. The development runner is mutually exclusive with this adapter.

- POST /v1/stages takes StageRequest from backend/app/orchestration.py. The JSON fields are version (1), runId, scenarioId, scenarioVersion, scenario (immutable title, description, assumptions and constraints), stage, attempt (1 or 2), and deadline (UTC). The Idempotency-Key header combines run ID, stage and attempt. The service must deduplicate repeated delivery for the same attempt, preserve its own intermediate state by run ID, enforce the deadline and honor cancellation. ASPIRE owns the single stage retry. No nested provider retries.
- Return HTTP 200 application/json with version, runId, stage, attempt and status. A completed nonfinal stage acknowledges actual work. The final recommendation must also return result matching Output in backend/app/services/outputs.py. A failed stage must supply only the safe failure code provider, stage or quota alongside its envelope. Limit replies to 1,500,000 bytes, uncompressed. The client uses a 20-second HTTP timeout and a 25-second total stage budget within a 30-second lease.
- Stages run in order through retrieval, agents, debate, outlook, simulation, confidence and recommendation. The worker records dispatch and acknowledgements, verifies the response identity and fences stale commits. A lost database lease reuses the same attempt. POST /v1/runs/{runId}/cancel is best effort for an in-flight remote call. Local cancellation invalidates the lease immediately. A late reply cannot resurrect the run.
- Output contains completed status, recommendation, confidence with three components, trend, four risk categories, simulation, four unique agent perspectives, consensus, evidence and reasoning. Optional analytics cover revisions, contradictions, citations, dated observations, histogram bins or samples, assumptions and confidence details. The application validates these values and relationships without generating predictions. ASPIRE supplies IDs, fixture provenance, duration, completion time and the stored snapshot.
- API-8 and API-11 use the same current revision. The socket checks the session and owner on each refresh at 600 ms intervals. Multiple fast transitions can be coalesced into one snapshot with ordered activity. On reconnect request a new 25-second one-use ticket and read the current state. During interruption the browser polls every five seconds with bounded reconnect attempts. A terminal snapshot closes the socket.
- The dashboard uses GET /api/scenarios and paginated GET /api/analyses. Memory, results and reports consume the same owned run. Invalid data is withheld. Report audits record served or failed rendering, and downloads are private. API-12 belongs to the separate ingestion module.

Generate JSON schemas using StageRequest.model_json_schema() and StageReply.model_json_schema(). The HTTP contract test uses synthetic data with a MockTransport. No live data-team or AI execution is asserted.

## Retained FastAPI contracts

These are the integration targets from SRS Table 45. The Next.js auth surface above is a browser-facing adapter. FastAPI routes keep their original paths for integration. See [ADR 002](decisions/002-fastapi-postgresql-identity.md) for the effective identity handoff.

| ID     | Method and path                                | Main outcome or contract                                                  |
| ------ | ---------------------------------------------- | ------------------------------------------------------------------------- |
| API-1  | POST `/api/auth/register`                      | Name/email/password → neutral 201 receipt with browser binding for Gmail. |
| API-2  | POST `/api/auth/login`                         | SRS email/password → 200 token, generic 401 or rate-limited 429.          |
| API-3  | GET `/api/scenarios`                           | List the current user's scenarios.                                        |
| API-4  | POST `/api/scenarios`                          | Create scenario with title, description and assumptions.                  |
| API-5  | PUT `/api/scenarios/{id}`                      | Update owned scenario.                                                    |
| API-6  | DELETE `/api/scenarios/{id}`                   | Delete owned scenario with 204.                                           |
| API-7  | POST `/api/analyses`                           | Start one analysis per scenario, return 202 or conflict if active.        |
| API-8  | GET `/api/analyses/{run_id}`                   | Get current status and stage.                                             |
| API-9  | GET `/api/analyses/{run_id}/results`           | Get completed results, with conflict while incomplete.                    |
| API-10 | GET `/api/analyses/{run_id}/report?format=pdf` | Download an actual PDF after completion.                                  |
| API-11 | WSS `/ws/runs/{run_id}`                        | Authenticated progress events for the owner.                              |
| API-12 | POST `/api/ingest`                             | n8n submits source ID and items using its internal API key.               |

Protected endpoints require a validated token and resource ownership. For authenticated WebSockets, agree on a same-origin gateway or short-lived single-run ticket. Reconnect with bounded backoff and poll API-8 every five seconds while disconnected. Agree on an event sequence ID, stage timestamps, agent status, debate rounds, availability state and failure fields before wiring the interface.

## Proposed contract additions

- Scenario detail `GET /api/scenarios/{id}`, searchable or filterable history `GET /api/analyses`, typed constraints and draft state. Duplicate may use an owner-checked copy action or reuse create after reading an owned scenario.
- Draft validation should permit incomplete content while rejecting submission for analysis until BR-4 is met. Resolve the constraints field and mutability together with backend schema.
- Cancellation needs an agreed state transition and endpoint, for example `POST /api/analyses/{run_id}/cancel`. Expose the control after backend support is verified.
- Give results DTOs units, probability, horizon, timestamps, citation IDs, score components, warnings and a structured explanation. Preserve distinctions among empty, pending, limited evidence and unavailable data.

## Phase 4 browser and repository boundary

Next.js server actions revalidate the signed ASPIRE session for every mutation. The server derives the repository scope from the verified identity. A browser payload provides a scenario ID and form fields. The active demo repository supports drafts and saved scenarios with typed assumption and constraint rows. The server validates input and reports unavailable, expired session and missing or other-owned records without exposing provider details.

API-3 through API-6 remain FastAPI integration targets. The detail contract, typed constraints, draft state, DTO shape, and concurrency rules require agreement with the FastAPI implementation. The UI fails closed for real scenario storage. The API-7 handoff accepts a typed `scenario_id`, after ownership and readiness validation. The Phase 5 service must enforce one active run atomically and return 202 or 409 under the existing contract. Only a real accepted run ID may open the live route.

## Phase 5 live progress boundary

The development-only ASPIRE browser adapter provides an owner-checked snapshot through `GET /api/analyses/{runId}`, a same-origin cancellation mutation through `POST /api/analyses/{runId}`, and a local event stream through `GET /api/analyses/{runId}/events`. The last endpoint emits server-sent events in loopback mock mode. Every request rechecks the established active session and run ownership. The short-lived stream is bounded by its session deadline and closes at terminal state. Responses use private, no-store caching. Run creation uses the server action on the owned scenario.

The version-one transport message contains `version: 1`, `type: "snapshot"` and `snapshot`. A snapshot includes run and scenario UUIDs, source, monotonic revision, status, timestamps, seven stage states, four specialist states, evidence and debate status and activity summaries. Optional fields include evidence references, agreed agent weights, structured differences in position, public summaries, failure category and a result reference with its limited-evidence flag. `heartbeat` is a version-one application keepalive. Wrong-run, stale and duplicate snapshots do not replace accepted state. Invalid or unknown frames request a rate-limited snapshot reconciliation. Six consecutive checks bound the wait for a missing completion reference.

FastAPI-mode live pages use a session-bound ticket and the configured socket origin. See the current transport contract below.

## Phase 5.5 context and Phase 6 results

Each scenario context row remains `{ kind, value }` with string fields. The [catalogue](../src/domain/schemas/scenario-catalogue.ts) defines stable IDs, display labels, input types and validation. The older General identifiers keep their existing free text. Currency and duration entries carry an explicit unit in the string. Range structures and per-field periods require a coordinated FastAPI change. The proposed API-7 request still needs only `scenario_id`. The service must resolve the owned record and take a versioned snapshot.

For API-9, use a server-side adapter with the existing Supabase identity handoff and access checks once a real endpoint and DTO are available. The current [result contract](../src/domain/contracts/result.ts) describes the validated frontend representation, including completed run identity, result reference, optional scenario snapshot, decision and reasoning, confidence, trend, four risk types, simulation, agents, consensus and evidence. The result read distinguishes pending persistence, missing data, service failure and invalid data. The status/read split stays within the analysis repository in demo mode.

Confidence and trend scores use 0 to 1. Risk uses 0 to 100 with category boundaries at 33 and 66. Each High risk requires supplied mitigations. Limited evidence requires confidence at or below 0.6. Simulation uses finite KPI values with a unit and horizon. Case probabilities must total 1 within a tolerance of 0.000001. Evidence references must resolve within the result. External links require HTTPS without URL credentials.

Hosted report generation remains API-10 with `format=pdf`. The local adapter described below serves demo reports. Hosted results fail closed, even if a demo result exists locally.

## Phase 7 optional API-9 analytical data

The frontend [analytics schema](../src/domain/contracts/analytics.ts) extends the same result. It accepts signed initial and final stance, recorded agent revisions and contradictions; stable chunk and document IDs; dated observed or separately forecast values; reported risk method inputs; and raw simulation samples or ordered nonoverlapping bins. Confidence methodology may supply the uncapped score. A malformed optional section is unavailable and flagged while valid overview values remain visible. Mandatory recommendation, confidence, evidence-reference and identity failures retain the Phase 6 validation gate.

No new business endpoint is introduced. The production adapter needs the agreed DTO, validated Supabase identity handoff and owner authorization. Large distributions may need a later authenticated endpoint or server-side bins. Display histogram bins derived from supplied samples are equal width, use up to twelve intervals, and count the right boundary in the final interval. The aggregate cases remain separate from the distribution.

## Phase 8 history, reports and profile

The loopback Memory page reads a compact owner-scoped summary from the existing analysis repository. Proposed FastAPI extension `GET /api/analyses` should return run/scenario IDs, snapshot title, timestamps, status, available validated headline values, export eligibility and stable cursor pagination. Derive owner from the validated identity and compute any totals over the correct population. The browser searches the complete bounded demo list and does not persist it.

The same-origin development adapter implements `GET /api/analyses/{run_id}/report?format=pdf`. It returns `401` for an invalid session, `404` for missing or other-owned runs, `409` for unfinished runs or invalid required content, and a private, no-store PDF attachment for eligible demo runs. The local adapter does not call hosted API-10, retain files or create REPORT_EXPORT rows. A future FastAPI implementation must authorize each read and define the audit event for generation or delivery.

`POST /api/auth/profile` validates same Origin, active session and the existing name schema. FastAPI updates the authenticated display name. The development demo updates its in-memory profile.

## Phase 9.1A identity rehearsal

The browser keeps the existing same-origin Auth operations. In FastAPI mode, `/sign-in` maps to backend `POST /api/auth/login`; registration uses `POST /api/auth/register`. Next.js validates and translates request payloads and responses. The transport authenticates with the server-only BFF key. Login and email verification return a credential, short-lived server JWT and identity to Next.js. The browser receives only its HttpOnly credential cookie and the existing public response envelope.

Backend `POST /api/auth/exchange` checks the stored credential digest and current session deadline. `GET /api/auth/me` and profile/activity mutations validate the server JWT and session row. Exchange and identity reads leave the idle timestamp unchanged. Logout and reset revoke sessions. The callback displays `token` and `type` links in FastAPI mode and consumes them only on POST. The reset grant cannot grant workspace access. Protected Auth routes use private, no-store responses. Planned business routes and authenticated WSS remain Phase 9.1B work.

## Phase 9.1B local business rehearsal

The owner-scoped [Phase 9.1B endpoint table](phase-9-1b-verification.md#database-and-apis) describes FastAPI's implemented scenario, run, history and report endpoints. Scenario writes include an optimistic version and ordered context. Analysis start takes the owned scenario ID and a client request UUID. The worker persists immutable original inputs and versioned results. The development worker uses explicitly labeled synthetic values and is disabled by default. On-demand API-10 records the result of rendering and serving the document.

The same-origin ticket POST requires the configured browser Origin. The ticket is bound to the current session, run and Origin. The WebSocket offers `aspire.run.v1` and the ticket subprotocol; only the fixed protocol is echoed. A verified deployment ingress remains required. The local socket and five-second polling fallback are separate from the old loopback SSE transport.

## M2-1 scenario deletion

`DELETE /api/scenarios/{id}` commits an owner-scoped permanent cascade and returns an empty `204`. An active run returns `409 active_run`. Missing, deleted and other-owned scenarios return `404`. The cascade includes context, runs, snapshots, results, export records and run tickets. Result and report endpoints return `404` after deletion. The report endpoint rechecks ownership under a run lock after rendering and before recording a successful export. The Next.js confirmation guides the user to Memory to download any PDFs before confirming. Files already downloaded remain with the user.
