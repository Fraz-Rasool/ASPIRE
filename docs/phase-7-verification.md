# Phase 7 detailed intelligence verification

Phase 7 adds SC-11 through SC-14 to the protected Phase 6 result. The current checkout has no FastAPI source or configured hosted API-9 service. Production remains unavailable for business analysis. The Phase 6 checkpoint confirmed an owner-scoped loopback repository, immutable analyzed inputs and validated recommendation, confidence and reasoning. The earlier verified Phase 6 browser record and the focused regression cover this boundary. [Phase 6 verification](phase-6-verification.md)

The revised SRS, original SRS, panel revision and original results and live-run mockups informed the work. Wix, ValidatorAI, Leapd, IdeaProof, Motion and React Bits were reviewed. MotionSites MCP returned 401. The exact Landproof reference remains unidentified. The design uses native disclosures, a compact run header and charts that only render supplied data. [Wix Business Launcher](https://www.wix.com/business/business-launcher) · [ValidatorAI](https://validatorai.com/) · [Leapd](https://www.leapd.ai/tools/business-idea-generator) · [IdeaProof](https://ideaproof.io/tools/startup-idea-generator) · [Motion accessibility](https://motion.dev/docs/react-accessibility) · [React Bits](https://reactbits.dev/components/spotlight-card)

| Criterion                                   | Status                            | Evidence                                                                                                      |
| ------------------------------------------- | --------------------------------- | ------------------------------------------------------------------------------------------------------------- |
| P7-AC-01 Protected detail routes            | Implemented with Development Mock | Four exact App Router routes use the shared completed-result access guard.                                    |
| P7-AC-02 Overview links                     | Implemented with Development Mock | Results navigation routes to each detail screen for the selected run.                                         |
| P7-AC-03 Run identity                       | Passed                            | The Phase 6 validation gate checks run, scenario, reference and source.                                       |
| P7-AC-04 Read-only access                   | Passed                            | Every detail route calls the same read use case.                                                              |
| P7-AC-05 Shared result                      | Implemented with Development Mock | The owner-scoped repository retains one completed fixture per run. Hosted API-9 is unavailable.               |
| P7-AC-06 Four specialists                   | Passed                            | All four registered roles appear in the correct order.                                                        |
| P7-AC-07 Assessments and revisions          | Implemented with Development Mock | Recorded positions are distinct from optional revisions.                                                      |
| P7-AC-08 Debate rounds                      | Implemented with Development Mock | Fixtures cover zero, one, two and three rounds.                                                               |
| P7-AC-09 Round limit                        | Passed                            | Schema caps rounds at three and validates cross-references.                                                   |
| P7-AC-10 Contradictions                     | Implemented with Development Mock | Topic, status and recorded perspectives are available.                                                        |
| P7-AC-11 Consensus weights                  | Implemented with Development Mock | The applied weights are validated and shown when supplied.                                                    |
| P7-AC-12 Agreement distinct from confidence | Passed                            | Agent agreement is shown separately with its meaning.                                                         |
| P7-AC-13 Evidence records                   | Implemented with Development Mock | Source records and optional per-source chunks render without fabricated provenance.                           |
| P7-AC-14 Metadata and relevance             | Implemented with Development Mock | Available publication, collection, relevance and source URLs are shown.                                       |
| P7-AC-15 Evidence filters                   | Implemented with Development Mock | Title and excerpt search, reported metadata filters, relevance and sorting.                                   |
| P7-AC-16 Chunks versus sources              | Passed                            | Counts and document groupings are separate.                                                                   |
| P7-AC-17 Citation deep links                | Implemented with Development Mock | Shared run-qualified evidence IDs focus and expose the cited source.                                          |
| P7-AC-18 Limited evidence                   | Passed                            | The run warning and valid evidence counts carry across routes.                                                |
| P7-AC-19 Official trend label               | Passed                            | The result retains all four SRS labels and 0–1 score.                                                         |
| P7-AC-20 Dated trend chart                  | Implemented with Development Mock | Recharts plots supplied observations and optional separate forecast.                                          |
| P7-AC-21 Missing trend series               | Passed                            | Shows summary and unavailable detail without inferred time series.                                            |
| P7-AC-22 Four risk categories               | Passed                            | Financial, Market, Product and Competitive are required.                                                      |
| P7-AC-23 Risk chart scale                   | Implemented with Development Mock | Recharts and its text table show the same 0–100 values.                                                       |
| P7-AC-24 Risk mitigations                   | Passed                            | A High risk without mitigation fails validation with a specific explanation.                                  |
| P7-AC-25 Risk scoring weights               | Passed                            | Supplied rule and model weights are shown without a frontend default.                                         |
| P7-AC-26 Outcomes and probabilities         | Passed                            | Required stored cases are displayed with probability comparison.                                              |
| P7-AC-27 KPI unit, currency and horizon     | Passed                            | Display preserves supplied values and negative operating outcomes.                                            |
| P7-AC-28 Probability validation             | Passed                            | Existing Phase 6 range and total checks are retained.                                                         |
| P7-AC-29 Plotly data support                | Implemented with Development Mock | Plots supplied raw samples grouped as display bins or recorded frequency bins.                                |
| P7-AC-30 Missing distribution               | Passed                            | Missing samples and bins show an unavailable message.                                                         |
| P7-AC-31 Historical inputs                  | Implemented with Development Mock | Run snapshots and supplied simulation assumptions preserve historical inputs.                                 |
| P7-AC-32 Shared confidence                  | Passed                            | The detail confidence uses the same validated value as Overview.                                              |
| P7-AC-33 Confidence signals                 | Passed                            | Three official components remain distinct, with explicit unavailable values.                                  |
| P7-AC-34 Weights and contributions          | Passed                            | Raw scores, applied weights and reported contributions have separate columns.                                 |
| P7-AC-35 Limited-evidence cap               | Passed                            | Greater than 60% is rejected. The capped fixture preserves the uncapped value separately.                     |
| P7-AC-36 Mandatory explanation              | Passed                            | The shared gate suppresses invalid recommendations on every route.                                            |
| P7-AC-37 Structured reasoning               | Implemented with Development Mock | Stored steps link to the relevant analytical views.                                                           |
| P7-AC-38 Evidence-linked explanation        | Implemented with Development Mock | Only validated source references link into the current run.                                                   |
| P7-AC-39 Themes                             | Implemented with Development Mock | Shared theme tokens apply to navigation, evidence and chart palettes.                                         |
| P7-AC-40 Responsive layouts                 | Implemented with Development Mock | Detail panels stack on narrow screens.                                                                        |
| P7-AC-41 Chart accessibility                | Implemented with Development Mock | Charts have textual values, captions and accessible tables.                                                   |
| P7-AC-42 Ownership                          | Implemented with Development Mock | Existing session and owner scope protects all four direct URLs.                                               |
| P7-AC-43 Production fixture exclusion       | Passed                            | Configuration restricts the fixture repository to loopback development.                                       |
| P7-AC-44 Previous functionality             | Fixed and Verified                | Four focused checks passed initially. The chart navigation and delayed-result regression passed on rerun.     |
| P7-AC-45 Engineering checks                 | Passed                            | Lint, type-check, formatting, 36 unit tests, six focused Edge journeys across runs, and the production build. |
| P7-AC-46 Documentation                      | Passed                            | Updated route, API, architecture, design and traceability records.                                            |

## Engineering evidence

- Tests cover optional contract validation, fixture consistency, security boundaries and visual interactions. [Unit tests](../tests/unit/analytics.test.ts) · [Browser tests](../tests/e2e/analytics.spec.ts)
- Edge rendered the four protected screens with the shared run selection, checked desktop and mobile overflow, and reported zero axe violations in the tested dark mobile confidence view. It exercised a focused citation, source filters, the supplied frequency bins, theme switching, refresh and browser history.
- The production smoke test confirmed that all four signed-out detail routes redirect to sign-in with their exact run-specific return path. Separate demo accounts verified that another user cannot read any detail route or resolve a cited source there.
- Dependency validation resolved Recharts 3.11.3, React Is 18.3.1 and Plotly Cartesian 4.3.1. The production audit still reports the existing critical Next.js advisory group. The Overview uses 165 kB of first-load JavaScript. Analytical routes use approximately 304–309 kB before the separately loaded Plotly chunk. Staging load times were not measured.
- Hosted API-9 authorization, real data, ingestion provenance, encrypted storage and measured service performance remain blocked. Dataset evaluation, held-out results and risk weight sensitivity analysis remain part of the panel commitments.
- Phase 8 continues to own durable Memory and PDF export.

- The focused Edge run passed four of six journeys. The two remaining journeys passed after prewarming detail routes and making the delayed-result assertion account for an in-flight retry navigation. This phase did not rerun the entire auth and scenario suite.
