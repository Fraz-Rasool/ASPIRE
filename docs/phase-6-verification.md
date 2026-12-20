# Phase 6 Results Overview verification

SC-10 opens an owned, completed run and its validated result. ASPIRE’s loopback fixtures model the UI contract. API-9 and API-10 remain integration targets pending the FastAPI service. See the [Phase 5.5 checkpoint](phase-5-5-verification.md) for prerequisites.

| Criterion                                       | Status                            | Evidence or dependency                                                                                             |
| ----------------------------------------------- | --------------------------------- | ------------------------------------------------------------------------------------------------------------------ |
| P6-AC-01 Completed run opens the correct result | Implemented with Development Mock | The live route uses the run UUID and waits for a result reference.                                                 |
| P6-AC-02 Result reads never start a run         | Passed                            | The server use case calls only existing-session, run-status and result-read operations.                            |
| P6-AC-03 Active results redirect to live        | Implemented with Development Mock | The active-route guard uses the stored run status.                                                                 |
| P6-AC-04 Authoritative repository               | Implemented with Development Mock | A scoped run result is read through the analysis repository. API-9 hosting is blocked.                             |
| P6-AC-05 Stored recommendation                  | Implemented with Development Mock | Only the validated decision and reasoning are shown.                                                               |
| P6-AC-06 Confidence scale                       | Passed                            | Normalized scores are validated and formatted as percentages.                                                      |
| P6-AC-07 BR-9 protection                        | Passed                            | Missing or invalid recommendation, confidence and explanation fail validation before rendering.                    |
| P6-AC-08 Four outputs at 1366 × 768             | Passed                            | Edge measured all four values wholly within the 1366 × 768 viewport.                                               |
| P6-AC-09 Official trend label                   | Passed                            | Four approved labels validated.                                                                                    |
| P6-AC-10 Risk scale and category                | Passed                            | Exact supplied scores and boundaries are checked.                                                                  |
| P6-AC-11 Four risk types                        | Passed                            | Financial, Market, Product and Competitive are required.                                                           |
| P6-AC-12 High-risk mitigation                   | Passed                            | Required for each High risk. Missing mitigations fail validation with a specific reason.                           |
| P6-AC-13 Three outcomes                         | Passed                            | The validator requires Pessimistic, Expected and Optimistic.                                                       |
| P6-AC-14 Valid probabilities                    | Passed                            | Values must total 1 within 0.000001.                                                                               |
| P6-AC-15 KPI units and horizon                  | Passed                            | The stored metric, units, values and horizon are displayed.                                                        |
| P6-AC-16 Four specialists                       | Passed                            | The domain requires one output for each official role.                                                             |
| P6-AC-17 Consensus distinct from confidence     | Passed                            | Separate agreement measure, round count and supported unresolved concerns.                                         |
| P6-AC-18 Limited evidence warning               | Implemented with Development Mock | The main recommendation includes the limit and the market evidence panel separates chunk and source counts.        |
| P6-AC-19 Reject excess confidence               | Passed                            | The explicit invalid-cap fixture demonstrates the contract violation.                                              |
| P6-AC-20 Source integrity                       | Passed                            | Known evidence IDs and safe HTTPS links are validated. Demo sources are labeled synthetic.                         |
| P6-AC-21 Analyzed inputs retained               | Implemented with Development Mock | A snapshot is cloned at run start. Editing a scenario cannot change its historical result.                         |
| P6-AC-22 Reopening and refresh                  | Implemented with Development Mock | Local results remain stable for the server process. Durable API-9 storage is blocked.                              |
| P6-AC-23 Results navigation                     | Passed                            | Results navigation uses in-page sections and the existing Memory view.                                             |
| P6-AC-24 Export behavior                        | Blocked by Backend Dependency     | An accessible disclosure describes the unavailable service. API-10 PDF delivery is pending.                        |
| P6-AC-25 Themes                                 | Passed                            | Desktop light and dark mobile screenshots were inspected.                                                          |
| P6-AC-26 Responsive layout                      | Passed                            | Edge measured horizontal overflow at six viewport sizes.                                                           |
| P6-AC-27 Accessible presentation                | Passed                            | Targeted axe checks passed in desktop light and dark mobile. Native disclosures are keyboard-operable.             |
| P6-AC-28 Account isolation                      | Implemented with Development Mock | Run lookup and result-read use the verified owner scope.                                                           |
| P6-AC-29 Hosted mode stays clear of fixtures    | Passed                            | Existing configuration rejects mock auth outside loopback development.                                             |
| P6-AC-30 Prior phases                           | Fixed and Verified                | 18 passed in the full run. The scenario check passed in isolation after prewarming its list and verifying removal. |
| P6-AC-31 Engineering commands                   | Passed                            | 30 unit tests, 19 browser journeys across the regression and scoped rerun, and production checks.                  |
| P6-AC-32 Project evidence                       | Passed                            | Updated phase, design, route, architecture, API and traceability records.                                          |

## Scope and design

The original ASPIRE Results mockup and revised SRS Figure 10 informed the compact workspace and result navigation. The prior business-planning references informed the decision-first structure and progressively disclosed context. [Wix Business Launcher](https://www.wix.com/business/business-launcher) · [ValidatorAI](https://validatorai.com/) · [Leapd](https://www.leapd.ai/tools/business-idea-generator) · [IdeaProof](https://ideaproof.io/tools/startup-idea-generator)

The result page uses a static gauge, CSS meters and native disclosures. It adds no charting dependency. Motion's reduced-motion guidance and the React Bits TS-TW registry informed the choice to avoid pointer-dependent effects. MotionSites MCP returned 401 and the exact Landproof reference could not be verified. Detailed trends and distributions remain Phase 7 work when genuine data exists. [Motion accessibility](https://motion.dev/docs/react-accessibility) · [React Bits Spotlight Card](https://reactbits.dev/components/spotlight-card) · [MotionSites](https://motionsites.ai/)

The checkout has no FastAPI results or report service. The smoke and fixture checks exercise Next.js authorization and result behavior. Hosted token handoff, encrypted storage, owned report downloads, measured backend latency and the evaluation commitments remain pending. No production result is substituted with a fixture.

## Commands and evidence

- `npm ls --depth=0` resolved the installed dependencies. `npm audit --omit=dev` reported one existing critical Next.js advisory group. The approved stack stays pinned.
- `npm run lint`, `npm run typecheck`, `npm run format:check`, `npm test` and `npm run build` passed. Vitest ran 30 tests. The build reported 4.07 kB for the results route and 164 kB of first-load JavaScript. This is a bundle measurement. Staging network and service timing remain unmeasured.
- Edge exercised the real components at 1920 × 1080, 1440 × 900, 1366 × 768, 1024 × 768, 768 × 1024 and 390 × 844. The targeted accessibility checks returned zero axe violations in desktop light and dark mobile.
- A browser smoke test against `npm run start` confirmed that the results URL redirects guests to sign-in, the demo sign-in control is absent, and the unauthenticated status request returns 401.
- The initial targeted Edge run identified a test assertion that matched duplicate trend labels, and a development chunk-load error during a hot source change. Both results journeys passed in the full run after the assertion was scoped and source changes were complete.
- The automated tests are [result validation](../tests/unit/result.test.ts), [scenario catalogue validation](../tests/unit/scenario.test.ts), [results journeys](../tests/e2e/results.spec.ts) and [live run regressions](../tests/e2e/analysis.spec.ts).

- The isolated scenario rerun passed after preparing the list route before the delete assertion. The full run had timed out awaiting that route. A separate browser smoke captured the live-to-results loading skeleton and confirmed it gave way to a completed result.
