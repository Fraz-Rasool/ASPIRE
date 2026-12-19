# ASPIRE four-agent review

The CEO, Finance, Marketing and Product roles each review the same saved decision independently. The owner decides when to start an analysis. Running Global RAG alone creates no agent calls.

## Run on a configured Windows workstation

1. Start local PostgreSQL and follow the [Global RAG setup](../Aspire_Global_RAG/README.md). Use the existing project environments under `_dev/ragvenv` and `_dev/av`. The API uses the first environment, the authenticated evidence service and local embedding model use the second.
2. New databases use [setup.sql](../Aspire_Global_RAG/setup.sql). For an existing v001 database run only `CREATE SCHEMA IF NOT EXISTS agents AUTHORIZATION aspire_rag;` as the database administrator in the ASPIRE database. The application role owns its schemas. Alembic revision 002 adds two tables and an index. Back up the database before upgrading. Leave ingestion SQLite and the frozen snapshot in place.
3. Configure the private `_dev/rag.env` with the application database URL, model credentials and `LLM_MODE=free` for development. Keep the local evidence key in `Aspire_Ingestion/.env`. Use sample scenarios. Selected passages, scenario fields, method excerpts and Finance comparisons can be sent to external model providers. Bind both services to loopback.
4. From the project root run the commands below. If upgrading running services, restart the ASPIRE evidence and API processes first. The launcher reuses services already on ports 8000 and 8001.

```powershell
.\Aspire_Global_RAG\Start-RAG.ps1 -Action Test
.\Aspire_Global_RAG\Start-RAG.ps1 -Action Run
```

Open [the inspector](http://127.0.0.1:8001/). Choose **Load example**, **Run scenario**, then **Run four agents** after retrieval finishes. A saved parent opens at `/#<rag_run_id>`. Uncheck **Consult role playbooks** for a methods-off run. Select each role to inspect its recommendation, sources, assumptions, constraints and gaps. **Open saved analysis** gives a reusable link. **Trace and usage** includes provider activity.

## API and persistence

```powershell
$base = 'http://127.0.0.1:8001'
$parent = Read-Host 'Completed Global RAG run UUID'
$key = [guid]::NewGuid().ToString()
$body = @{ rag_run_id = $parent; use_playbooks = $true } | ConvertTo-Json
$job = Invoke-RestMethod "$base/api/agents/runs" -Method Post -ContentType application/json -Headers @{'Idempotency-Key'=$key} -Body $body
do {
    Start-Sleep -Seconds 2
    $result = Invoke-RestMethod "$base$($job.url)"
} while ($result.status -in 'queued','running')
$result.roles.finance | ConvertTo-Json -Depth 32
```

POST returns HTTP 202. Reuse exactly the same key, parent and settings when retrying submission. Conflicting settings return 409. GET returns the saved packet, result and call records as roles finish. Unknown parents return 404, unfinished parents or incompatible policies return 409, and invalid references return 422. An optional X-Evaluation-Model header can narrow a compatible policy to one configured model. It cannot replace an existing pin.

```mermaid
flowchart LR
  R[(rag.runs)] --> A[Validate role packets]
  A --> J[(agents.runs)]
  J --> W[LangGraph worker]
  P[Role-filtered Chroma] -.-> W
  W --> CEO
  W --> Finance
  W --> Marketing
  W --> Product
  B[Benchmark CSV and Decimal math] --> Finance
  CEO & Finance & Marketing & Product --> V[Validate and cap confidence]
  V --> O[(agents.outputs)]
  O --> I[Inspector and future consensus reader]
```

- A 60-second PostgreSQL lease renews every 15 seconds. After expiry a compatible worker claims the run and skips roles with saved outputs. The fourth claim marks unfinished roles failed. Each role has a 220-second timeout and one schema or grounding repair. Calls are accounted against the parent with identifiers scoped to agent run, role, attempt, recovery and route. A lost response may require another provider call. Check held paid reservations before reconciling usage.
- The shared gateway reads AGENT_LLM_MODE from the private _dev/rag.env. Use free for only configured free providers, paid for only paid providers, or fallback for free providers first and paid providers after failure. An empty setting inherits LLM_MODE. Restart the API after changing settings. Paid calls require PAID_ROUTES (a JSON list of up to two objects with model, key_env and max_usd), the corresponding secrets and a positive MONTHLY_USD budget. Parent evaluation pins remain binding. Pinned calls cannot switch models. Free agent requests are paced per worker process. A free route receiving HTTP 429 cools down for 35 seconds for unpinned requests. An exhausted free chain or pinned free call can retry a transient failure once. Avoid concurrent evaluation processes on one free key.
- The worker preserves all resolved role inputs. The model sees a compact selection of up to four passages, three non-background observations, eligible comparisons, calculations and method excerpts. Context-only material stays outside claim references. Confidence inherits the parent cap and is further limited to 0.6 when evidence is limited or no direct passage survives. A valid reference still requires human review for support.

## Private inputs

Keep the following files outside version control under `_dev/agents/`.

| Path | Purpose |
|---|---|
| playbooks/{CEO,Finance,Marketing,Product}.md and playbooks/sections.json | Version 1.0 anchored sections. PDFs are review copies. |
| chroma/ | Rebuildable local method index keyed by model and section content. Restart the evidence service when editions change. |
| benchmarks.csv | Normalized comparisons. Retain source cells, periods, status and proxy labels. |
| review/ | Private evaluation packets, ratings and comparisons. |

The evidence host adds an authenticated POST /api/agent-methods to the existing evidence app. It returns up to three methods per role. Missing methods or benchmarks produce a limitation. Methods never count toward market coverage. Live Finance packets use dated gross and net margin comparators when compatible with the cutoff. Frozen runs exclude these live lookups. Forecasts stay separate. Enter Selling Price and Cost per Unit with matching currency, unit and period. Monthly Operating Costs must exclude the variable costs already counted. Optional Expected Sales Volume needs a matching monthly unit.

## Evaluation and handoff

Use a dedicated PowerShell session from the project root with the services running, free mode active and saved complete parent JSON files. The launcher supplies the same private environment to its own children. Set it for the standalone replay as well.

```powershell
$dev = (Resolve-Path _dev).Path
$env:TEMP = $env:TMP = "$dev\scratch"
$env:PYTHONDONTWRITEBYTECODE = '1'
$env:LITELLM_LOCAL_MODEL_COST_MAP = 'True'
$env:TIKTOKEN_CACHE_DIR = "$dev\cache\tiktoken"
$env:ASPIRE_API_KEY = ((Get-Content Aspire_Ingestion/.env | Where-Object {$_ -match '^ASPIRE_API_KEY='}) -split '=',2)[1].Trim()
$py = "$dev\ragvenv\Scripts\python.exe"
& $py -m Aspire_Agents.holdouts
$cases = Get-ChildItem "$dev\agents\review\holdout-*.json" | Select-Object -ExpandProperty FullName
& $py -m Aspire_Agents.evaluate --tag review01 --pin gemini/gemini-3.5-flash-lite $cases
& $py -m Aspire_Agents.compare review01
```

For pilots substitute the saved pilot paths, including the limited-evidence control. Use separate tags for each cohort and version. A repeated tag resumes missing exports and preserves failures. Verify case counts before interpreting results. The comparison checks identical inputs and reports matched decisions. Use [the rubric](RUBRIC.md) for independent scoring. Keep all failed roles in completion denominators. Comparisons of reliability alone cannot establish an improvement in advice.

For consensus, consume GET /api/agents/runs/{agent_run_id} and retain both run IDs. For role-v2.1 reviews, decision.review contains stance, metric, trigger and objection. Older decisions can omit this block. Treat an unverified cap as an outstanding check. Each role result version 1.0 includes its status, decision or error, and packet. Read claim refs against evidence, observations, calculations and benchmarks in that role's packet. Keep methods separate. Preserve limited status, confidence caps, assumptions and unresolved constraints. A complete run means four decisions returned. Partial runs contain failures. A missing or failed decision has no vote. After inspecting a saved analysis, start [M7 debate and weighted consensus](../Aspire_Debate/README.md) to compare positions and preserve dissent.

To roll back, stop newly submitted reviews and allow active jobs to settle. Run the preceding API and evidence code together while retaining the additive agents schema and existing private files. No downgrade or data deletion is needed.
