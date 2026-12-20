# ASPIRE design system

The Results Overview places the recommendation, reasoning summary and limitations next to confidence, trend and risk. Confidence uses a static radial gauge with an adjacent percentage. Risk and simulated probability bars have text labels and stored values. The full recommendation, mitigations, evidence details and scenario snapshot use native disclosures. Color reinforces labeled states and follows the workspace theme tokens.

Phase 7 retains the single workspace sidebar and adds a run-scoped navigation row with an active section. Charts keep labeled axes, units and a keyboard-operable data table. Dark and light themes use the existing foreground, surface, border, primary and agent tokens. Evidence deep links focus and highlight the source card. Recorded gaps are visible on trend charts. The interactive distribution uses axis reset and zoom controls.

Memory uses filterable, wrapping history rows with text status labels and the existing workspace panels. Settings groups working account and privacy controls. Export uses a focused native dialog with Cancel, Escape and focus restoration. The PDF uses embedded static Inter, a light print palette, readable headings, stored-value vector bars and numbered pages.

Authentication uses a quiet lavender surface, a restrained compass motif and a short text reveal. The form comes first on small screens. The provisional vector mark appears in navigation.

The landing page uses a light canvas with a cinematic navy hero and an interactive sample decision brief. MotionSites’ free **Intelligence Layer** blueprint informed the dark visual stage, restrained headings and paired calls to action. ASPIRE uses its own content, artwork and navigation. [MotionSites gallery](https://motionsites.ai/)

The static WebP at `public/images/aspire-evidence-hero.webp` was made with built-in ImageGen. The brief asked for a wide ink-navy image with open space for copy on the left and a sculptural fan of frosted optical glass on the right, with cyan light and bronze edges. [React Bits Blur Text](https://reactbits.dev/text-animations/blur-text) provides a short headline reveal and falls back to static text when reduced motion is on. [React Bits Spotlight Card](https://reactbits.dev/components/spotlight-card) adds pointer-responsive highlights to advisor cards. Both are from the free registry and carry the upstream license beside their source.

## Foundations

- Use Inter for interfaces, auth and application headings. Keep Instrument Serif for selective marketing headlines. The application uses separate `--type-auth`, `--type-page` and `--type-greeting` sizes, plus section, card, supporting text, caption and metric tokens. Use sentence case.
- Use semantic tokens in `src/app/globals.css` for background, foreground, surface, card, border, input, primary, secondary, muted, accent, destructive, success, warning, focus ring, chart series, agent identities and shadows.
- Use light as the initial preference. Dark and system are available in the keyboard-accessible theme picker. next-themes applies the stored preference before hydration.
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
