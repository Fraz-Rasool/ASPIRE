# Phase 5.5 catalogue and handoff verification

Each menu previously had four predefined choices and Other. Each now has 22 predefined choices plus a custom option. The 18 additions per menu include demand, retention, margin, capacity, spending limits, break-even, geography and regulatory requirements. Existing `Budget`, `Market`, `Timeline`, `Operations` and `Other` identifiers retain their existing string values. Unrecognized historical identifiers appear using their stored labels. See the [shared catalogue](../src/domain/schemas/scenario-catalogue.ts) for every option.

The demo persists a string per row. Numeric entries validate their individual ranges, percentages use a visible percent unit, currency and duration use text with an explicit unit, dates use a date control and qualitative levels use a selection. Triangular ranges require an agreed FastAPI contract. The frontend keeps point estimates and preserves legacy text without manufacturing simulation inputs.

| Criterion            | Evidence                                                                                                                                       |
| -------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------- |
| P55-AC-01, P55-AC-02 | Existing identifiers and their values are still supported in both lists.                                                                       |
| P55-AC-03, P55-AC-04 | Unit tests count 18 distinct predefined IDs per catalogue.                                                                                     |
| P55-AC-05, P55-AC-06 | Edge exercised adding, editing, removing and saving shared contextual rows.                                                                    |
| P55-AC-07, P55-AC-08 | Legacy text and retired identifiers round-trip without a migration. Edge verified detail, duplication, refresh and reauthentication.           |
| P55-AC-09, P55-AC-11 | Three Edge journeys passed for starting, resuming and completing owned runs, including the correct handoff, cancellation and terminal failure. |
| P55-AC-10            | Edge captured the editor in light and dark, checked six viewports and reported no axe violations in the tested editor state.                   |
| P55-AC-12            | Lint, type-check, 22 unit tests, four focused Edge browser tests and the production build passed.                                              |

Hosted business data and AI execution still require FastAPI. The loopback demo retains records for the process lifetime.
