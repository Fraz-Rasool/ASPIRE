# ASPIRE application

ASPIRE stands for Autonomous Simulation, Prediction and Isolated Retrieval Engine. It is a final-year decision-support project that brings market evidence and four AI advisors to business decisions.

This checkout includes the foundation, authentication, public landing page, the protected workspace, and PostgreSQL-backed scenarios, analysis, Memory and PDF reporting. Open `/` to explore ASPIRE or use `/sign-in` and `/register` for accounts. The workspace and public site share the same active session and theme. See the [route map](docs/route-map.md) and [verification gate](docs/phase-3-5-verification.md). The [roadmap](docs/frontend-roadmap.md) covers dashboards, scenarios, analysis and reporting.

## Start persistent PostgreSQL development

From `F:\ASPIRE`, run `npm run dev`. The launcher reads `DB_CONNECTION` from the ignored `backend/.env` and checks `aspiredb` on PostgreSQL port 5432 before starting FastAPI, Next.js, the configured analysis worker and, in local mail mode, the development inbox.

Open [ASPIRE registration](http://127.0.0.1:3000/register). With an authenticated SMTP sender configured, register with an address ending in `@gmail.com` and open the verification link in the browser used to register. For local development mail, use a fresh `@example.com` address and find the link in the [local inbox](http://127.0.0.1:55992/). See the [PostgreSQL and SMTP setup](docs/aspiredb-local-verification.md).

## Start the in-memory demo

Use Node.js 22.12+ on the 22.x line, or Node.js 24.x, with npm.

```powershell
Set-Location F:\ASPIRE
npm ci
npm run dev:mock
```

Visit [the demo sign-in page](http://127.0.0.1:3100/sign-in). Select **Fill demo credentials**, then **Sign in**. To test the full account lifecycle, register with a disposable address you make up, such as `sample@example.test`. The **Open demo email link** button previews verification and reset emails. Mock accounts, links and sessions live in memory and are cleared when the server restarts. The demo listens on loopback only.

## Application configuration

The Windows launcher sets FastAPI mode on the Next.js server. Use the ignored backend/.env file for persistent local development. The root environment example documents the server-side boundary for a separately started frontend. Keep credentials out of public variables. Legacy email links must be reissued from the current application. The hosted identity migration is still gated.

Use [the Windows runbook](backend/README.md) for dependency setup, database checks and the local email modes. The normal development runner produces labeled synthetic analysis. The [versioned orchestration contract](docs/api-contracts.md#outbound-orchestration-v1) explains how to enable a reviewed teammate service. Ingestion, scientific evaluation and hosted deployment are separate responsibilities.

## Verify the checkout

```powershell
npm run lint
npm run typecheck
npm test
npx playwright install chromium
npm run test:e2e
npm run build
```

If Microsoft Edge is already installed, set `$env:ASPIRE_TEST_BROWSER='msedge'` for the browser tests. Playwright starts its own isolated loopback demo on port 3100. Use `npm run format:check` for formatting verification.

See [phase status](docs/phase-status.md) for results, [requirements traceability](docs/requirements-traceability.md) for SRS coverage and [architecture](docs/architecture.md) for release dependencies. The installed Next.js 16.5.3 build reports a React 18 deprecation. Verify the supported framework pair and deployment security before public release.

## Exercise scenario management locally

From the demo dashboard choose **New scenario** or **Scenarios**. Save an incomplete draft, reopen it, and add optional assumptions and constraints. To save for analysis, enter a title and at least 50 characters of description. The detail screen offers Edit, Duplicate, Delete and a readiness-checked Run analysis action. Confirm deletion to remove the selected record. Refresh or sign out and back in to check persistence during the same demo server process.

The loopback demo uses per-account server memory and sample business inputs. Hosted Auth uses `npm run dev:frontend` and the environment variables above. Its scenario pages show an unavailable state until the FastAPI contract, JWT handoff, ownership and encryption can be verified. See the [scenario contracts](docs/api-contracts.md) and [verification gate](docs/phase-3-5-verification.md).

## Follow a Phase 5 demo run

Run `npm run dev:mock`, sign in using **Fill demo credentials**, and save a scenario with a title and at least 50 characters of description. The optional assumption and constraint menus include grouped business inputs and custom entries. Open the scenario detail and choose **Run analysis**. **Demo run settings** contains limited-evidence, debate, retry, failure and connection-interruption fixtures. Open **Live Runs** to resume an analysis. The local records reset with the development server. The hosted Auth workspace has no analysis execution until FastAPI is connected.

See the [Phase 5 acceptance record](docs/phase-5-verification.md) and [route map](docs/route-map.md).

## Review an analysis result

Follow the run to **Results overview**, or reopen a previous run from **Results** or the scenario’s **Analysis history**. The result shows the recommendation, confidence, trend, risk, simulation, agents and their evidence. Open **Confidence and Explanation** for the full decision explanation. **Scenario at the time of analysis** shows the assumptions and constraints recorded when that run started. Editing the scenario and starting a new run preserves the previous result.

Choose **Uncertain market and high risk**, **Limited evidence**, **Missing explanation** or **Result still saving** under **Demo run settings** to exercise distinct states. A synthetic result is labeled **Development demo**. `npm run dev:mock` supplies its own loopback auth configuration and requires no FastAPI environment values. **Export Report** downloads an example PDF from an eligible demo result. See the [Phase 5.5 checkpoint](docs/phase-5-5-verification.md) and [Phase 6 verification](docs/phase-6-verification.md).

From the completed result use **Agents**, **Market Intel**, **Results**, or **Confidence and Explanation** to open its dedicated analytical screen. Try **Uncertain market and high risk** for unresolved debate, applicable mitigations, dated observations and supplied histogram bins. Choose **Raw simulation samples with negative outcomes** for the sample-backed histogram, or **Limited evidence** for unavailable trend and distribution detail. Open **Open interactive distribution** to load Plotly. Every chart provides values in a table. [Phase 7 verification](docs/phase-7-verification.md)

## Use Memory, export a report and manage your account

Start the loopback app with `npm run dev:mock`. Run a saved scenario, then open **Memory** to filter by title, run reference, status or dates. **Resume analysis** opens live progress. **View results** reopens the selected run and its original inputs. **Export Report** is available from valid completed results and eligible history rows. Example PDFs contain synthetic results and stay on the machine where they are downloaded. Loopback history survives sign-out and sign-in until the demo server restarts.

Use **Account → Account settings** to edit your name or choose Light, Dark or System. Password management uses the existing email recovery flow. Email changes remain read-only. Hosted analysis history and API-10 reports require FastAPI. [Phase 8 acceptance and screen coverage](docs/phase-8-verification.md)
