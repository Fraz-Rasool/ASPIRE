# Application architecture

The local application uses Next.js as a same-origin BFF, FastAPI for authenticated business operations and PostgreSQL for identity, sessions, scenarios, encrypted context, snapshots, progress, results, report audits and one-use WebSocket tickets. The dashboard composes owned scenario and history pages. No browser database client is installed. See ADR 002 and the [stage interface](api-contracts.md#outbound-orchestration-v1).

Worker claims are leased for 30 seconds. Completion locks the run and checks its lease, expiry, revision and running state. The partial unique index protects the one-active-run rule. External payloads are validated before persistence and revalidated after authenticated decryption on history, results and export. The existing development fixture stays readable. Titles, timestamps, catalogue keys, status, confidence summaries and activity metadata remain queryable. Sensitive descriptions, context values, immutable snapshots and new external result bodies are AES-256-GCM protected.

ASPIRE accepts a business scenario and helps a Business User assess a decision. The system retrieves approved market evidence, asks four agents to examine the scenario, resolves disagreements where possible, predicts trend and risk, simulates outcomes and delivers an explained recommendation.

## Layers and ownership

| Layer          | Paths                                                      | Responsibility                                                                                                         |
| -------------- | ---------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------- |
| Routing        | `src/app`                                                  | App Router routes, auth and workspace groups, server authorization, email confirmation and same-origin auth endpoints. |
| Presentation   | `src/presentation/components`, `src/presentation/features` | Shared primitives and layouts, four-advisor artwork, auth fields and accessible states.                                |
| Application    | `src/application`                                          | Form and workspace lifecycle hooks, theme provider, repository selection and signed session checks.                    |
| Domain         | `src/domain`                                               | Provider-independent account contracts, validation and session rules.                                                  |
| Infrastructure | `src/infrastructure`, `src/lib/config`                     | Validated HTTP response mapping, server-only FastAPI adapters and local mock repository.                               |

Route components use server rendering unless interaction requires a client boundary. The auth form starts a same-origin JSON request. The route validates its origin and payload and calls the configured server adapter. A session reaches the protected layout only after the repository validates the identity and ASPIRE validates an active session cookie. The browser never needs backend access tokens for these forms. Future account-dependent data caches must clear on sign-out and expiry.

## Application boundary

FastAPI owns all business scenarios, run state, report visibility and application authorization. PostgreSQL 15+ holds application records. REST serves requests. Secure WebSockets publish authenticated run events, with five-second polling as fallback. Drivers for orchestration, retrieval and evaluation stay behind FastAPI. The planned backend uses Python 3.11, LangGraph, LangChain, scikit-learn, Pandas, NumPy, FAISS or ChromaDB, and n8n. The SDS plans Docker-hosted backend services on Render or Railway and the frontend on Vercel.

Phase 6 uses a server-rendered results route, the existing authenticated analysis use case and an owner-scoped result read on the analysis repository. The application checks completion before reading and validates the result against the run, scenario, reference and source. The demo stores a cloned scenario snapshot at start and derives a deterministic result from that record. Completed views use no live connection and no browser persistence. FastAPI will provide the durable snapshot and the authoritative API-9 DTO.

Phase 7 shares the server guard, run header, navigation and read use case across SC-10 through SC-14. The local repository keeps one immutable completed payload per run in its verified owner scope. Sections render on the server and pass only selected chart arrays and evidence records to client components. Plotly loads after the user opens the distribution, and the browser stores only transient explorer settings. Real API-9 cache keys and invalidation must include authenticated owner and run identity when that service is connected.

Phase 8 adds a compact history summary to the same repository. The report route uses the shared completed-result validation gate and loads a Node-only PDFKit adapter on demand. It streams no secrets and retains no output files on the server. The interim adapter generates and buffers only an authorized example result. Settings uses the existing Auth repository and keeps appearance in the device theme provider. Hosted FastAPI persistence, authorization, encryption and export audit stay behind their service boundary.

Later phases should add explicit API use cases and repository interfaces, TanStack Query for remote state and a WebSocket adapter for live analysis. Keep results and evidence read-only in the browser. Encrypted business context, token verification, ownership enforcement, provider quotas, safe retry behavior, isolation and evaluation remain backend responsibilities.

## Module boundaries

| Module                                        | Application surface                                                                            |
| --------------------------------------------- | ---------------------------------------------------------------------------------------------- |
| M1 Frontend Dashboard                         | Account, workspace, scenarios, progress and result views.                                      |
| M2 FastAPI Backend                            | Business REST API, run channels and authorization.                                             |
| M3 Data Ingestion and Automation              | Scheduled approved-source ingestion. Results show source provenance and freshness.             |
| M4 Global Market Intelligence                 | Evidence search and retrieval. Market Intel presents relevant sources and citations.           |
| M5 Orchestration Engine                       | Owns execution and stage order. Live Progress follows authoritative events.                    |
| M6 Multi-Agent Intelligence                   | CEO, Finance, Marketing and Product agents. Results show their positions and proposed actions. |
| M7 Agent Debate, Consensus and Context Fusion | Debate rounds, disagreements, weighted consensus and agreement.                                |
| M8 Trusted Execution and Secure Memory        | Enforces token security, ownership, encryption and isolation. Memory opens owned runs.         |
| M9 Simulation Engine                          | Calculates outcome probabilities and distributions for Results Detail.                         |
| M10 Analytics and Visualization               | Presents metrics, charts and export-ready report summaries.                                    |
| M11 AI Market Trend Prediction                | Produces the trend label, score, explanation and supporting sources.                           |
| M12 AI Risk Prediction                        | Produces risk dimensions, score, category, drivers and mitigations.                            |
| M13 AI Decision Confidence and Explainability | Supplies backend confidence, score components and structured explanations.                     |

## Framework support

The installed Next.js 16.5.3 runtime requires async cookie, route and query APIs. React 18 remains installed and emits a deprecation notice. Keep the existing device preference and light default. The root layout initializes appearance through next/script, then a client store follows user choices and OS changes. Hosted readiness still requires a supported framework combination and deployment checks.

The public page resolves the active session before choosing its account links. A shared workspace shell owns navigation and session controls. Auth cookies and metadata never grant scenario ownership on their own. See the [route map](route-map.md) and [verification gate](phase-3-5-verification.md).

The scenario routes use a typed asynchronous repository interface and owner-scoped server actions. The local mock keeps data in memory for a single development server. FastAPI remains the sole planned source of durable business data. FastAPI identity uses a PostgreSQL session and server JWT in the isolated Phase 9.1A environment. Durable business data still requires Phase 9.1B repositories, operation-level ownership checks, and scenario encryption. See [ADR 002](decisions/002-fastapi-postgresql-identity.md).

Phase 5 uses one scoped run repository and authoritative snapshots rather than caching analysis outputs in the browser. The loopback fixture advances by server time and keeps the scenario ID, title and original start time independent of navigation and later scenario edits. Deletion is refused while a demo run is active. Hosted retention, atomic conflict handling, encryption and result persistence remain FastAPI responsibilities.

Development request and server function logging are disabled to protect callback proofs and scenario arguments. The development launcher sends the local loopback source to the API for IP throttling. HTTPS deployments use a shared fallback bucket until the trusted ingress strips and replaces X-ASPIRE-Client-IP and the operator explicitly sets ASPIRE_TRUSTED_INGRESS=1. Keep the BFF unreachable outside that ingress. Account limits are independent of source limits.
