# Frontend roadmap

| Phase                           | Scope and completion criteria                                                                                                                                                                                                                                                                                      |
| ------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| 0 Foundation                    | Set up the SRS framework versions, layered boundaries, tokens, brand, primitives, theme, environment validation, error handling and verification commands.                                                                                                                                                         |
| 1 Authentication                | Complete registration, verification, sign-in, password recovery, session restoration and sign-out. Use the protected workspace to verify session boundaries.                                                                                                                                                       |
| 2 Public landing page           | Explain the problem, product, four advisors, workflow, evidence, confidence, trust, intended users and FAQ. Use a clearly labeled example and actionable sign-in and register links. Confirm the content has no unverified timing, accuracy, real-time or certified security claims.                               |
| 3 Workspace and home            | Provide an authenticated shell with Overview, Scenarios, Live Runs, Results and Memory. Add searchable scenarios, recent activity, meaningful summary metrics, and direct links to active and completed runs.                                                                                                      |
| 3.5 Verification and refinement | Verify earlier flows, review provider evidence, share navigation, refine Inter headings and record release blockers.                                                                                                                                                                                               |
| 4 Scenario management           | Create, save, save draft, view, edit, duplicate, delete and start analysis. Capture assumptions and constraints, keyboard-accessible confirmation, server validation, unsaved changes and recoverable errors. A draft must satisfy BR-4 before submitting for analysis. Keep scenario content off browser storage. |
| 5 Live analysis                 | Show stage and agent status, elapsed time, progress, source availability, debate rounds and reconnection. Use authenticated WebSockets and five-second fallback polling. Wire supported cancellation only. Successful completion opens results, while failures preserve the scenario and offer a return path.      |
| 5.5 Catalogue and handoff       | Expand the shared scenario inputs, retain old identifiers and string values, and verify the completed-run handoff.                                                                                                                                                                                                 |
| 6 Results overview              | Present recommendation, confidence, trend and risk together above the fold at 1366 × 768. Show linked evidence and agent agreement. Retain placeholders or explicit error states for incomplete data, and apply BR-9 and BR-10.                                                                                    |
| 7 Result details                | Give individual agent positions, citations, debate and weighted consensus. Show evidence freshness, trend, four risk categories and mitigations, outcome distributions and confidence components. Show data in context with units, assumptions and uncertainty. Render safe user-facing explanations.              |
| 8 Memory, export and settings   | Provide searchable owned run history with date, status, confidence, appropriate navigation and rerun actions. Download a real PDF for completed runs, containing all required result summaries. Add account settings with a single Business User role.                                                             |
| 9 Integration and deployment    | Validate the live Supabase and FastAPI handoff, WebSocket, ownership, audit, accessibility, performance and security. Confirm evaluation with the supervisor and prepare the intended Vercel release after resolving the framework support issue.                                                                  |

Add dependencies when a phase uses them and keep the implemented phase stable. Recharts covers standard charts, while Plotly renders outcome distributions. Update traceability and run relevant unit, integration, browser and production build checks before finishing a phase. Start each later phase when the user authorizes it.

## Screen inventory

| Screen                           | Route or entry                               | Phase                        |
| -------------------------------- | -------------------------------------------- | ---------------------------- |
| SC-1 Landing                     | `/`                                          | 2                            |
| SC-2 Sign In                     | `/sign-in`                                   | 1                            |
| SC-3 Register                    | `/register`                                  | 1                            |
| SC-4 Home                        | `/dashboard`                                 | 3, with Phase 1 access shell |
| SC-5 Create Scenario             | `/scenarios/new`                             | 4                            |
| SC-6 Assumptions and Constraints | Scenario form section                        | 4                            |
| SC-7 Scenario Detail             | `/scenarios/[id]` and `/scenarios/[id]/edit` | 4                            |
| SC-8 Manage Scenarios            | `/scenarios`                                 | 4                            |
| SC-9 Live Progress               | `/runs/[runId]/live`                         | 5                            |
| SC-10 Results Overview           | `/runs/[runId]/results`                      | 6                            |
| SC-11 Agents                     | `/runs/[runId]/results/agents`               | 7                            |
| SC-12 Market Intel               | `/runs/[runId]/results/market-intel`         | 7                            |
| SC-13 Results Detail             | `/runs/[runId]/results/details`              | 7                            |
| SC-14 Confidence and Explanation | `/runs/[runId]/results/confidence`           | 7                            |
| SC-15 Memory                     | `/memory`                                    | 8                            |
| SC-16 Export Report              | Completed results dialog                     | 8                            |

Phase 1 adds `/forgot-password`, `/reset-password`, `/verify-email` and `/auth/callback`. Phase 5 opens protected live analysis. Phase 6 opens the validated overview. Phase 7 adds the four run-specific detail routes in the loopback demo. Phase 8 adds protected Memory, genuine example PDF generation and account settings. Hosted business history, API-10 and verified email changes remain integration dependencies.

## Analysis and results handoff

1. Retrieve market evidence before starting the four agents. Display sources and limited-evidence state from the backend.
2. Run the CEO, Finance, Marketing and Product agents and display final and initial positions, arguments, citations, contradictions, role weights, agreement, and up to three debate rounds. Display disagreements honestly.
3. After consensus processing, show market trend and risk prediction. Allowed trends are Growing, Stable, Declining and Uncertain, with a score from 0 to 1, explanation and sources. Show financial, market, product and competitive risk, drivers and mitigation, with at least one mitigation for every High risk.
4. Simulate pessimistic, expected and optimistic outcomes, with probabilities summing to one, KPIs, units, currency, horizon, assumptions and a distribution.
5. Show backend confidence, weights and components for agent agreement, evidence quality and recommendation quality. Preserve limited-evidence warnings and explanation.
6. Render the recommendation, cited reasoning and final metrics. Missing metrics remain explicitly unavailable. The frontend does not create substitute data.

Market evidence should show source name, URL, publication and collection dates, domain, relevance and excerpt through safely rendered text. Historical reports include scenario, recommendation, confidence, trend, risk summary and simulation summary. Failed runs keep their details and link back for a supported rerun.
