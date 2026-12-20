# ASPIRE design system

The Results Overview places the recommendation, reasoning summary and limitations next to confidence, trend and risk. Confidence uses a static radial gauge with an adjacent percentage. Risk and simulated probability bars have text labels and stored values. The full recommendation, mitigations, evidence details and scenario snapshot use native disclosures. Color reinforces labeled states and follows the workspace theme tokens.

Phase 7 retains the single workspace sidebar and adds a run-scoped navigation row with an active section. Charts keep labeled axes, units and a keyboard-operable data table. Dark and light themes use the existing foreground, surface, border, primary and agent tokens. Evidence deep links focus and highlight the source card. Recorded gaps are visible on trend charts. The interactive distribution uses axis reset and zoom controls.

Memory uses filterable, wrapping history rows with text status labels and the existing workspace panels. Settings groups working account and privacy controls. Export uses a focused native dialog with Cancel, Escape and focus restoration. The PDF uses embedded static Inter, a light print palette, readable headings, stored-value vector bars and numbered pages.

## Midnight Intelligence · Phase 9.2

The public site keeps a midnight background regardless of workspace preference. The same ASPIRE mark and four agent colors carry through the authentication panel and workspace. The large sign-in layout pairs the artwork with a clean form. Smaller screens retain the form, logo and theme picker in one column.

The AI Core is conceptual artwork. Its lazily loaded Canvas renderer draws four selectable streams with a pause control and suspends animation offscreen, in hidden tabs and under reduced motion. Compact instances use a static frame. [React Bits Spotlight Card](https://reactbits.dev/components/spotlight-card) highlights the agent profiles. The public simulation illustrates the existing paid-orders example. The same comparison chart accepts validated cases on owned results.

The live Agent Mesh uses the reported stage and specialist states. The Executive view shows supplied summaries and references. Pending work has no inferred progress. The workflow disclosures show recorded times where available. The run navigation stays within the current analysis.

## Foundations

- Use locally packaged Geist Sans for the interface and Geist Mono for technical labels and timestamps. Keep Inter as the fallback and the existing PDF typeface. The application uses separate `--type-auth`, `--type-page` and `--type-greeting` sizes, plus section, card, supporting text, caption and metric tokens. Use sentence case.
- Use semantic tokens in `src/app/globals.css` for background, foreground, surface, card, border, input, primary, secondary, muted, accent, destructive, success, warning, focus ring, chart series, agent identities and shadows.
- Use light as the initial preference. Dark and system are available in the keyboard-accessible theme picker. The root appearance script applies the stored preference before hydration.
- Use Lucide icons with accessible names on icon-only controls. Support keyboard-only use, visible focus and reduced-motion preferences. Pair all status colors with words or icons. Approve contrast on actual screens.
- Keep labels and inline validation adjacent to inputs. Delay error styling until an error has been identified. Announce request outcomes and use actual pending, disabled and error states.

## Component inventory

| Available in Phase 0/1                                                                                                               | Planned for the phase that needs it                                                                                                                                              |
| ------------------------------------------------------------------------------------------------------------------------------------ | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| shadcn/ui-style Button and Input, password visibility, brand and icon buttons, menu primitives and theme picker                      | Textarea, select, checkbox, radio, status badge and account settings controls                                                                                                    |
| Auth and workspace layout, section framing, inline notice, form error, small workspace card, loading button, global and route errors | Shared page containers and headings, dialogs, confirmation dialogs, tooltips, tabs, breadcrumbs, tables, skeletons, empty states, toasts, progress indicators and chart wrappers |

Use Recharts for standard charts and Plotly for outcome distributions. Load chart packages only on their relevant routes, use units and alternatives to graphical information, and design for the four required results signals above the fold at 1366 × 768.

The workspace guide uses a keyboard-operable disclosure. It starts collapsed and stays available after dismissal. Only its dismissal preference may be stored on the device. Theme-aware focus and subdued transitions apply throughout the workspace.

Scenario forms use the shared workspace structure, visible field labels, contextual guidance and keyboard-accessible typed rows. The native delete dialog focuses Cancel, supports Escape, and restores focus. Example text is loaded only by an explicit action. Draft input stays in the editor after a failed operation and out of persistent browser storage.

The live workspace places the current stage and elapsed time above the timeline, four-agent network, evidence and activity. The network uses theme-aware agent tokens and real stage states. Text labels carry status, and CSS motion is optional. The mobile layout stacks the same accessible content. Cancellation uses the shared dialog pattern with initial focus on Continue analysis.
