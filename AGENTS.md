# ASPIRE development instructions

Work in this project folder. Complete one approved phase at a time and update `docs/phase-status.md` after implementation and verification. Phases 0 and 1 cover the foundation and account flows. Use the Phase 3.5 verification record when assessing readiness for business-data integration.

## Requirements and scope

- Apply explicit user changes first. Light is the default. Dark and system settings are supported and persisted.
- Within the project materials, follow the revised SRS/SDS, panel commitments, original SRS/SDS, mockup references, and engineering decisions, in that order. Record conflicts or unverified interpretations in `docs/source-discrepancies.md`.
- Preserve the 13 modules, 18 functional requirements, 12 business rules, 16 screens and the nonfunctional targets. Maintain their links to tests and evidence in `docs/requirements-traceability.md`.
- Use the single Business User role. Preserve the CEO Agent, Finance Agent, Marketing Agent and Product Agent. Put the decision and its limits before detailed evidence. Display structured decision explanations and approved citations.

## Stack and boundaries

Keep the approved Next.js 14 App Router, React 18, strict TypeScript, Tailwind 3 and shadcn/ui. Add Recharts and Plotly when their screens need them. Preserve FastAPI, PostgreSQL 15+, REST, JWT, secure WebSockets, Python 3.11, LangGraph, LangChain, scikit-learn, Pandas, NumPy, FAISS or ChromaDB, n8n, Docker and the planned Vercel deployment. Resolve the documented Next.js support issue before public deployment.

Use thin server routes, reusable presentation primitives and feature components, application hooks and use cases, browser-independent domain rules and infrastructure adapters. Keep requests out of presentation components by routing mutations through application hooks or controllers. Parse external data at the edge. Keep secrets and authenticated data server-side. Introduce TanStack Query when server data needs client caching. Use React Hook Form with typed Zod schemas for forms.

## Visual design and security

Keep semantic theme and agent tokens, Inter for application and auth headings, selective Instrument Serif for marketing, Lucide icons, keyboard focus, reduced motion, accessible validation and responsive auth layouts. Design the workspace for 1366 × 768 and larger, with mobile support where practical.

Use one identity provider. Keep production mocks disabled. Enforce account ownership, HTTPS/WSS, validated JWTs, idle expiry, password policy and account throttling at the applicable server boundaries. Retain encrypted business context, isolated agents, parameterized queries, safe rendering, one retry per failed analysis stage and sanitized user errors. Use disposable test data for demos.

## Phase order

0 Foundation, 1 Authentication, 2 Public landing page, 3 Workspace and home, 3.5 Verification and refinement, 4 Scenarios, 5 Live analysis, 5.5 Catalogue refinement and handoff verification, 6 Results overview, 7 Result details, 8 Memory and exports with settings, 9 Integration and deployment preparation. Details and acceptance criteria are in `docs/frontend-roadmap.md`.

Phase 5 development runs use the owner-scoped loopback fixtures. Keep those fixtures disabled for hosted accounts, and verify the production FastAPI identity and WebSocket contract before connecting live analysis.

Keep Phase 6 and 7 data behind the same authenticated per-run result repository. Validate recommendation, confidence, reasoning and result identity before rendering. Validate optional analytical data within its section. Keep the analyzed scenario snapshot separate from subsequent edits. Use Recharts for dashboard charts and load Plotly on demand for supplied outcome samples or bins. Phase 8 owns PDF exports and durable Memory.

Memory and export extend the same owned run repository. Keep the interim PDF renderer server-only and loopback-only. Verify hosted history and API-10 before enabling those features for hosted accounts. Profile names are display metadata. Use ADR 002 for the approved FastAPI identity migration. Isolate FastAPI identity rehearsal from the existing Supabase environment through Phase 9.1A. Preserve the device theme provider.

## UI & Motion MCP Workflow (Phase 2+)

When implementing public-facing or interactive UI screens (especially **Phase 2: Public landing page** and interactive workspace enhancements in **Phases 3–8**), combine our connected MCP tools while strictly obeying the visual design, light-mode default, semantic tokens, typography (`Inter` + selective `Instrument Serif`), and `prefers-reduced-motion` rules above:

### 1. Layout & Motion Direction (`motionsites` MCP)

- Before scaffolding a new public page, hero section, feature showcase, or layout block, query the **MotionSites** MCP server for relevant layout prompts and motion choreography.
- Adapt any retrieved MotionSites structure to ASPIRE's semantic theme tokens, light-first palette, and clean architecture boundaries—do not override the project's approved fonts or color system.

### 2. Animated & Interactive Primitives (`shadcn` MCP + `@react-bits`)

- For subtle animated headings, backgrounds, cards, or interactive accents, query the **shadcn** MCP server for matching `@react-bits` components.
- Always select the **TypeScript + Tailwind CSS (`*-TS-TW`)** variant (e.g., `@react-bits/BlurText-TS-TW`) and install via the shadcn MCP tool or CLI (`npx shadcn@latest add @react-bits/<ComponentName>-TS-TW`) so files land inside `@/presentation/components`.
- Wrap or configure any animated component to respect `prefers-reduced-motion` and keep data-heavy workspace views (1366 × 768+) crisp, fast, and uncluttered.

<!-- BEGIN:nextjs-agent-rules -->

## This is NOT the Next.js you know

This version has breaking changes — APIs, conventions, and file structure may all differ from your training data. Read the relevant guide in `node_modules/next/dist/docs/` (resolved from this file's directory; in monorepos the `next` package may not be visible from the repo root) before writing any code. Heed deprecation notices.

This block is written and re-added by `next dev` — verify at `node_modules/next/dist/server/lib/generate-agent-files.js`. Removing it from a diff only re-creates the uncommitted change; committing it with your work keeps the tree clean.

<!-- END:nextjs-agent-rules -->

<!-- BEGIN:nextjs-agent-upgrade -->

## Next.js upgrade reminders

Upgrade reminders emitted by this project's installed Next.js CLI during `next dev` or `next build` are part of the `experimental.agentUpgrade` workflow. Follow these reminders' instructions while respecting user instructions declining upgrades.

<!-- END:nextjs-agent-upgrade -->
