# Requirements traceability

Source IDs follow the revised SRS/SDS. **Planned** means specified for a later phase. **Mocked** means a local adapter supplies responses. **Implemented** means code exists. **Integrated** requires real provider or backend execution. **Verified** requires evidence for the stated scope. This file preserves SRS test IDs even where a frontend test exercises only part of an SRS case. See [Phase status](phase-status.md) for current evidence.

The [14 December 2026 pre-design audit](pre-design-requirements-audit.md) records the earlier status of all 18 functional requirements, based on PostgreSQL, browser, integration and specification evidence. Earlier phase rows below retain their original scope.

## Local application verification, 20 December 2026

These updates apply to the application side of the earlier audit. Business predictions, scientific evaluation and deployment need separate evidence.

| Requirement area             | Application evidence                                                                                                                                                                        | Boundary                                                                          |
| ---------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------- |
| Account and profile, API-1–2 | backend/tests/test_auth.py and tests/fastapi/auth.spec.ts exercise verification, protected login, recovery, profile changes, idle cutoff and revocation.                                    | Local SMTP capture for automated tests.                                           |
| Scenarios, API-3–6           | backend/tests/test_business.py and tests/fastapi/business.spec.ts cover drafts, version conflicts, duplication, ordered inputs, ownership and the M2-1 deletion warning and cascade.        | Existing active-run conflict retained.                                            |
| Execution, API-7–9           | backend/tests/test_orchestration.py checks immutable input, attempt identity, timeout, cancellation, result validation, encryption, dashboard history and retrieval across engine restarts. | Contract tests use synthetic outputs. No algorithm is certified.                  |
| Memory and PDF, API-9–10     | backend/tests/test_service_units.py and test_business.py check the snapshot, report input, output header, audit and concurrent deletion.                                                    | A downloaded file stays on the user's device.                                     |
| FR-15 and API-11             | test_orchestration.py covers local socket refresh, revocation and expiry. test_business.py covers origin, ownership and replay. tests/e2e/analysis.spec.ts covers polling and reconnect.    | Local timing does not certify hosted visible latency.                             |
| Security and coverage        | Unit-only and opt-in PostgreSQL runs are tracked in [the evidence record](plans/m2-verification-evidence.md).                                                                               | Hosted ingress, dedicated login, network posture, load and availability are open. |

## Functional requirements

| ID                                | Screens and frontend component                                               | Backend module or dependency                         | Acceptance and test                                                                                                                                                              | Status                                                                                                                                                                                   |
| --------------------------------- | ---------------------------------------------------------------------------- | ---------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| FR-1 Registration and login       | SC-2/3, SignInForm, RegisterForm, verification and recovery, dashboard guard | M2 and M8, Supabase SSR and FastAPI token contract   | Valid account can verify and sign in. Wrong credentials return a general error. Protected route requires a signed session. UT-01–03, FT-01–02 and local browser auth specs.      | Verified in mock mode. Hosted session reload and sign-out verified in Chrome. The user confirmed fresh signup and recovery email delivery. Hosted password reset completion is deferred. |
| FR-2 Manage scenarios             | SC-4–8, search/list, scenario editor and actions                             | M1/M2, scenario endpoints and ownership              | Create with assumptions, locate, edit, duplicate and delete owned scenarios. UT-04, FT-03–04, IT-01.                                                                             | SC-4 through SC-8 implemented and verified with the local demo repository. FastAPI persistence and real ownership integration are pending.                                               |
| FR-3 Market ingestion             | SC-12 provenance and freshness                                               | M3, n8n, API-12 and source registry                  | Approved scheduled collection resumes after failure and filters duplicate URL/hash. FT-05, IT-02, SRS business rule test BR-07.                                                  | Planned                                                                                                                                                                                  |
| FR-4 Embedding and storage        | SC-12 evidence and provenance                                                | M3/M4, embedder and FAISS or ChromaDB                | Collected chunks are indexed and searchable after ingestion. FT-05, IT-02.                                                                                                       | Planned                                                                                                                                                                                  |
| FR-5 Retrieve context             | SC-9/12, evidence notice and citation list                                   | M4 retriever                                         | Rank relevant evidence and flag fewer than three relevant chunks. UT-06, IT-03, EV-03.                                                                                           | Planned                                                                                                                                                                                  |
| FR-6 Orchestrate workflow         | SC-7/9, run action and progress                                              | M5 LangGraph and API-7/8                             | Start one active run for an owned scenario and follow ordered stages. FT-06, IT-03, SRS BR-04 test.                                                                              | Planned                                                                                                                                                                                  |
| FR-7 Multi-agent analysis         | SC-9/11, agent status and positions                                          | M6, LLM adapter and retrieval                        | Show outputs for all four official roles with evidence links. IT-03, EV-03/04.                                                                                                   | Planned                                                                                                                                                                                  |
| FR-8 Debate and consensus         | SC-9/11, timeline and consensus                                              | M7, debate and fusion nodes                          | Show early consensus or up to three rounds, weighted decision and continuing disagreement. IT-04, SRS BR-05 test, EV-04.                                                         | Planned                                                                                                                                                                                  |
| FR-9 Outcome simulation           | SC-13, scenario outcomes and Plotly distribution                             | M9 simulation service                                | Present three outcomes with probabilities totaling one, assumptions, KPI ranges and units. UT-10, IT-05, EV-04.                                                                  | Planned                                                                                                                                                                                  |
| FR-10 Trend prediction            | SC-10/13, trend summary and Recharts                                         | M11 trend classifier and rules fallback              | Show one of four allowed labels, score from 0 to 1, explanation and evidence. UT-08, IT-05, EV-01/03.                                                                            | Planned                                                                                                                                                                                  |
| FR-11 Risk prediction             | SC-10/13, risk summary and breakdown                                         | M12 configurable risk service                        | Four risk scores, overall score and category as specified, drivers and one or more mitigations for every High risk. UT-07, IT-05, EV-02/04.                                      | Planned                                                                                                                                                                                  |
| FR-12 Confidence score            | SC-10/14, score and components                                               | M13 confidence service                               | Show backend score and weights, with at most 0.6 when evidence is limited. UT-09, IT-06, SRS BR-06 test, EV-05.                                                                  | Planned                                                                                                                                                                                  |
| FR-13 Explained recommendation    | SC-10/14, cited recommendation and explanation                               | M7/M13 explainer                                     | Always show confidence and structured reasoning with the recommendation. FT-06, IT-06, EV-03/04/05.                                                                              | Planned                                                                                                                                                                                  |
| FR-14 Results dashboard           | SC-10–15, results navigation and Memory                                      | M1/M10 results/API-9                                 | Recommendation, confidence, trend and risk above fold at 1366 × 768. Open owned runs and browse details. FT-08.                                                                  | Planned                                                                                                                                                                                  |
| FR-15 Live progress               | SC-9, workflow and connection states                                         | M1/M2, API-11 and API-8                              | Stage changes appear within two seconds with healthy WebSocket, with five-second fallback. FT-07, IT-07.                                                                         | Planned                                                                                                                                                                                  |
| FR-16 Export report               | SC-16, export dialog                                                         | M10/API-10 reporting                                 | Completed owned runs download PDF with scenario, recommendation, confidence, trend, risk and simulation summaries. FT-09.                                                        | Planned                                                                                                                                                                                  |
| FR-17 Secure memory and isolation | SC-4–16, protected routing and ownership-aware data                          | M8, encryption, authorization and isolated execution | Encrypted sensitive data and no cross-account reads. UT-05, NF-07, SRS BR-01 test. Auth route gate is implemented.                                                               | Planned for business data                                                                                                                                                                |
| FR-18 Validation and faults       | SC-5–9, field errors and recoverable failure states                          | M2/M5/Pydantic/runner                                | Reject incomplete submissions, retry a failed stage once and preserve scenario with clear failure. FT-10, SRS BR-08 test. Current auth forms validate locally and on the server. | Planned for scenarios and runs                                                                                                                                                           |

## SC-4 workspace evidence

The protected Home screen exposes Overview, Scenarios, Live Runs, Results and Memory. [The workspace browser spec](../tests/e2e/workspace.spec.ts) exercises sign-in from a run link, case-insensitive scenario search, no-match and clear behavior, active and completed run summaries, Memory navigation, dashboard accessibility and mobile layout. The lists and counts currently exercise local sample records. SC-5 through SC-16 and ownership checks against real business data retain their roadmap phases.

## Business rules

| Rule  | Observable requirement                                                                 |
| ----- | -------------------------------------------------------------------------------------- |
| BR-1  | A Business User can view, edit, run or export only their scenarios and runs.           |
| BR-2  | Passwords require eight characters, one letter and one number.                         |
| BR-3  | Expire sessions at 60 minutes of inactivity.                                           |
| BR-4  | Require a title and at least 50 description characters before saving for analysis.     |
| BR-5  | Only one active analysis per scenario.                                                 |
| BR-6  | At most three debate rounds.                                                           |
| BR-7  | Trend labels are Growing, Stable, Declining or Uncertain.                              |
| BR-8  | Overall risk uses 0–100. Low is 0–33, Medium 34–66 and High 67–100.                    |
| BR-9  | Pair every recommendation with confidence and a structured reasoning explanation.      |
| BR-10 | Fewer than three qualifying chunks triggers limited evidence and a 0.6 confidence cap. |
| BR-11 | Ingest approved sources and deduplicate by URL or content hash.                        |
| BR-12 | Retry a failed analysis stage once before marking the run failed.                      |

UC-1 additionally requires a five-minute pause after five failures within a ten-minute window. The local mock and the Supabase migration implement that timing. Provider activation and the FastAPI session and ownership integration remain open. Use HTTPS/WSS, JWT verification, AES-256-GCM application-side encryption of sensitive scenario descriptions, least-privilege isolated agent execution, parameterized queries, safe rendering and sanitized logs.

## Nonfunctional requirements

| ID    | Target and verification                                                                                                                                 |
| ----- | ------------------------------------------------------------------------------------------------------------------------------------------------------- |
| REL-1 | At least 95% of 50 test runs reach a result or a clear failure. Check via timed batch records.                                                          |
| REL-2 | Preserve the scenario across 100% of injected stage faults. Fault-inject each stage.                                                                    |
| REL-3 | Ingestion resumes next cycle in 100% of failure-recovery tests. Restore a disabled source and check the next run.                                       |
| USE-1 | Four of five first-time users start an analysis within five minutes unaided. Observe moderated sessions.                                                |
| USE-2 | Show a visible progress indicator throughout, with no gap beyond five seconds. Record run screens.                                                      |
| USE-3 | Four mandatory signals visible above the fold at 1366 × 768. Inspect actual results.                                                                    |
| USE-4 | WCAG 2.1 AA contrast and keyboard navigation. Run automation and manual keyboard checks. Current verifications cover the specified local auth surfaces. |
| PER-1 | Dashboard loads in three seconds on a 20 Mbps connection. Test with browser throttling.                                                                 |
| PER-2 | 90% of runs complete within 60 seconds at normal load. Time batch runs.                                                                                 |
| PER-3 | Typical retrieval completes within two seconds. Review backend timings.                                                                                 |
| PER-4 | Ten concurrent analyses without errors. Run a concurrent load test.                                                                                     |
| SEC-1 | Every protected endpoint denies invalid or missing token. Verify API and WebSocket authorization.                                                       |
| SEC-2 | Scenario descriptions remain unreadable in a raw database dump. Verify application encryption and storage.                                              |
| SEC-3 | Zero cross-account reads. Test ownership with two accounts.                                                                                             |
| SEC-4 | No high-severity OWASP Top 10 findings in approved defensive checks. Review release audit.                                                              |
| MNT-1 | At least 70% backend unit-test coverage. Measure with pytest.                                                                                           |
| MNT-2 | Prompts, sources and weights reload from configuration. Change settings and verify behavior.                                                            |
| AVL-1 | 99% availability during scheduled demonstrations and evaluation. Monitor scheduled windows.                                                             |

## Evaluation and panel commitments

Review FR-1–18 against measurable criteria and record corresponding test IDs. Grow the dataset to at least 150 cases, balance labels and use a second reviewer. Keep a held-out test split and use k-fold validation only within the development data. Prefer rule-based fallback when labels are insufficient. Evaluate risk weight pairs such as 0.3/0.7, 0.5/0.5 and 0.7/0.3 on development data, keeping the selected split configurable. Handle provider changes, rate limits and quotas through approved fallbacks, caching, bounded retries, backoff and per-run request limits. Version dataset, prompts, models and scoring weights.

| Eval ID                    | Related FRs              | Proposed threshold                                    |
| -------------------------- | ------------------------ | ----------------------------------------------------- |
| EV-01 Trend classification | FR-10                    | Accuracy ≥70% and macro F1 ≥0.65                      |
| EV-02 Risk category        | FR-11                    | Accuracy ≥70%                                         |
| EV-03 Evidence relevance   | FR-5, FR-7, FR-10, FR-13 | ≥80% of evaluated claims backed by a retrieved source |
| EV-04 Explanation quality  | FR-7–9, FR-11, FR-13     | Human reviewer score ≥7/10                            |
| EV-05 Confidence alignment | FR-12, FR-13             | Correlation with reviewer rating ≥0.5                 |

The targets are pending supervisor confirmation. Compare with a single model without retrieval, a single model with retrieval, and a multi-agent setup without debate or confidence scoring using the held-out set. Preserve the comparison, evidence links and reviewed evaluation records. Results remain to be measured.

## Phase 4 scenario evidence

SC-5 through SC-8 implement the local create, contextual input, detail and management screens for FR-2 and UC-2/UC-5. See [scenario schema tests](../tests/unit/scenario.test.ts) for UT-04 and BR-03, and [browser coverage](../tests/e2e/scenario.spec.ts) for FT-03 and FT-04. The local owner check is exercised by a second account. BR-01 and IT-01 still require verification at the FastAPI boundary. FR-17 real ownership and encryption remain blocked. FR-18 input validation and recoverable save feedback are implemented locally. See Phase 5 for the analysis entry point and duplicate start protection.

## Phase 5 live analysis evidence

SC-9 and UC-3 use the seven FR-6 workflow stages and four FR-7 specialists. Development fixtures exercise evidence availability (FR-5, BR-10), debate (FR-8, BR-6), readiness and one active run (BR-4, BR-5), retry and failure (FR-18, BR-12), local ownership (FR-17, BR-1) and progress restoration (FR-15, CI-2). The unit and browser tests cover frontend behavior. The real FT-06, FT-07 latency target, IT-03, IT-04 and IT-07 require backend verification. Stage indicators for FR-9 through FR-13 and the SC-10 handoff leave the result features in their existing phases. See the [Phase 5 gate](phase-5-verification.md).

## Phase 5.5 and 6 evidence

SC-6 and FR-2 retain optional catalogue rows and are traced through [Phase 5.5](phase-5-5-verification.md), UT-04, FT-03 and FT-04. SC-10 and UC-4 use API-9 semantics and cover presentation and result validation for FR-5, FR-7 through FR-14, FR-17 and FR-18. Phase 6 displays the unavailable FR-16 export action. [Phase 6 acceptance](phase-6-verification.md) maps the local checks and dependencies.

Local results tests cover the frontend aspects of UT-05, UT-07 through UT-10, FT-08, BR-01, BR-06 and NF-06. The desktop browser asserts USE-3 with all four headline outputs fully in view. The suite checks local ownership for SEC-1 and SEC-3. Authority, source ingestion, risk and confidence model evaluation, genuine FT-06 and FT-08 payloads, IT-05 and IT-06, FT-09, and deployment NF checks remain service work. The panel's configurable risk weighting and held-out evaluation requirements remain in force.

## Phase 7 detailed intelligence evidence

SC-11 covers FR-7 and FR-8, SC-12 covers FR-5, SC-13 covers FR-9 through FR-11, and SC-14 covers FR-12 and FR-13. They extend UC-4 and FR-14 through the same API-9 result boundary and preserve BR-1 and BR-6 through BR-10. The fixture tests represent the frontend portions of UT-05, UT-07 through UT-10, FT-08, BR-05 and BR-06. Browser results include local SEC-1 and SEC-3, USE-4 and responsive checks. Real backend IT-03 through IT-06, evaluator outcomes and production latency remain dependent on FastAPI. [Phase 7 criteria and evidence](phase-7-verification.md)

## Phase 8 historical analysis and export evidence

SC-15 extends FR-14 and UC-4 with owned history. SC-16 extends FR-16 and UC-6 with a genuine example PDF from the selected completed run. Both enforce BR-1 and preserve BR-9 and BR-10. The local checks cover frontend FT-08, FT-09, SEC-1, SEC-3 and USE-4. Settings reuses FR-1 identity, password recovery and BR-3 idle expiry. Hosted encryption, authorization and PDF audit remain Phase 9 dependencies. [All sixteen screens and Phase 8 criteria](phase-8-verification.md)

## Phase 9.1A identity evidence

FR-1, BR-2, BR-3, UC-1 exception 5b, API-1, API-2 and the Auth scope of SEC-1 were exercised through FastAPI and a dedicated PostgreSQL 19 test database. Edge verified the original account screens with real SMTP delivery into a disposable loopback inbox. The test database role was restricted. The shared service, hosted account migration and deployed email delivery remain unverified. See [Phase 9.1A verification](phase-9-1a-verification.md).

## Phase 9.1B business evidence

The [Phase 9.1B record](phase-9-1b-verification.md) maps FR-2 and FR-14–18, BR-1/4/5/9/12, API-3–11 and SEC-1–3 to durable development integration. Analytical outputs exercise the Phase 5–7 contracts using synthetic data; production inference, source evaluation, hosted WSS and the scenario deletion decision remain open.

## Phase 9.1B.1 environment and provider evidence

The [Phase 9.1B.1 record](phase-9-1b-1-verification.md) maps FR-1, FR-2, BR-2 and BR-3, API-1 and API-2, and SEC-1 to the Windows PostgreSQL development startup, repository routing, local verification inbox and isolated persistence checks. The user's independent confirmation and the hosted and shared-service gates are tracked separately.

The Gmail signup revision exercises FR-1 and API-1/2 through typed FastAPI routes, PostgreSQL email identity, hashed passwords and JWTs. The supplied user module serves as the structure reference. ASPIRE retains email-based sign-in and applies browser-bound mailbox verification before issuing a session. See the [SMTP setup and signup behavior](aspiredb-local-verification.md#enable-gmail-delivery).

## M2-1 permanent scenario deletion

M2-1 applies the approved SDS §4.4 cascade to FR-2, UC-5 and API-6. It keeps BR-1 ownership, blocks queued or running analyses, and removes the scenario's FR-14 and FR-16 history and report access after deletion. Tests cover the export warning, the empty `204` response, dependent-row cleanup, run-start and report races, and access checks after deletion. [M2-1 verification evidence](plans/m2-verification-evidence.md)
