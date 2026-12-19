# ASPIRE Global RAG

Global RAG prepares one evidence package for the CEO, Finance, Marketing and Product agents. Use the local inspector to check citations before using that package in a decision. Use the same inspector to start [four-agent analysis](../Aspire_Agents/README.md) and then [debate and weighted consensus](../Aspire_Debate/README.md). Each stage starts explicitly.

## Run on a configured Windows workstation

From the project root in PowerShell, run

```powershell
.\Aspire_Global_RAG\Start-RAG.ps1 -Action Run
```

Open [the evidence inspector](http://127.0.0.1:8001/). Edit the sample JSON, select **Run scenario**, and open a role, trace or the full result. Bookmark the resulting URL to inspect that stored run later. The API is loopback-only and intended for a single trusted local user. Anyone with local access to a run ID can read that run. Use sample business data.

| Action | Purpose |
| --- | --- |
| Run | Start or reuse the evidence service on 8000 and Global RAG on 8001 |
| Demo | Submit the perfume example and save the actual package to `_dev/demo.json` |
| Test | Apply migrations and run the unit and PostgreSQL integration tests |
| Review | List publisher decisions and the pending queue |
| Evaluate | Run the frozen pilot on 8002 with one pinned free Groq model and write private review files |

Stop the relevant server before changing its settings. Identify its Python PID using the startup line in `_dev/rag-8001-error.log`, `_dev/rag-8002-error.log` or `_dev/evidence-error.log`. Verify the process command and wait for open runs to finish before stopping that PID. The evidence reader uses port 8000 in this local setup. If the original ingestion API already uses 8000, run the reader on a separate port with Uvicorn and set INGEST_URL for a manually started Global RAG process.

## First setup

1. Use Python 3.12 with two virtual environments on the project drive. Configure ingestion per its guide, including the local BGE and MiniLM models, the ingestion API key and the private live data at `Aspire_Ingestion/runtime/local`. Obtain the authorized pilot export separately under `snapshots/kb_pilot_v6` there. The public repository excludes all runtime data.
2. Create a dedicated PostgreSQL database named `aspire`. Run `psql -d aspire -f Aspire_Global_RAG/setup.sql` once to create the restricted service role and schemas. Use a service-owned PostgreSQL tablespace on your project drive if required. PostgreSQL controls its own WAL and system storage. Never remove its tablespace directory manually.
3. From the root, install the locked RAG dependencies in an isolated environment. The launcher expects the ingestion virtual environment under `_dev/av`.

```powershell
New-Item -ItemType Directory -Force _dev/scratch | Out-Null
$env:TEMP=$env:TMP="$PWD\_dev\scratch"
$env:PIP_CACHE_DIR="$PWD\_dev\pipcache"
python -m venv _dev/ragvenv
& .\_dev\ragvenv\Scripts\python.exe -m pip install -r Aspire_Global_RAG/requirements-lock.txt
```

4. For a new installation only, copy `.env.example` to `_dev/rag.env`. Set DB_CONNECTION to the application role URL, set ASPIRE_API_KEY to the ingestion key, and add provider keys. Restrict the file to your Windows account. Never commit it. Use the Test action, then Run. The service migrates its own tables on startup. It never resets an existing database.
5. Back up with PostgreSQL custom-format pg_dump to a restricted location. Restore into an empty test database using pg_restore with the same role and tablespace mapping. Validate run counts, checkpoints and sample outputs before replacing a database.

## Data flow

```mermaid
flowchart TD
  S[Saved scenario] --> V[Pydantic validation and constraints]
  V --> R[(PostgreSQL runs and leases)]
  R --> G[LangGraph planner]
  G --> L[Shared LiteLLM gateway]
  L --> B[(PostgreSQL calls and budget reservations)]
  G --> H[Ingestion HTTP evidence reader]
  H --> D{LIVE_MODE}
  D -->|true| A[Current Chroma and SQLite]
  D -->|false| F[Verified pilot vectors and observations]
  H --> Q[Relevance, geography, freshness, deduplication]
  Q -->|Gaps, up to two rounds| H
  A -->|Final retry if public search enabled| M[Registered publisher excerpts and abstracts]
  M --> Q
  Q -->|Remaining gaps in live mode| T[Tavily basic]
  T --> P[(Publisher decisions and cache)]
  P -->|Approved dated passages| O[Evidence package]
  Q --> O
  O --> R
  O --> I[Local inspector and four agent contexts]
  G --> C[(PostgreSQL checkpoints)]
```

### Contracts

- POST `/api/global-rag/runs` with the [example](examples/perfumes.json). Use an optional Idempotency-Key header to replay the same submission. Conflicting input returns 409. GET the returned URL to read queued, running, complete or failed status. The `output` object is the agent handoff. See [OpenAPI](http://127.0.0.1:8001/docs).
- The screenshot-based contract requires a title, a scenario ID and a 50–2,000 character description. Drafts remain in the UI. GET `/api/global-rag/catalog` for all 22 assumption presets and 22 constraint presets. Use distinct row IDs and set custom to true for free-form labels. Geography, domain and subdomain are optional. Inference is heuristic. Send explicit values where possible.
- Each agent resolves its evidence_refs and observation_refs against the shared pools. Constraints are carried forward for feasibility checks. A geographic restriction is a hard filter. An assumption with candidate evidence remains unverified. Question coverage measures retrieval, not truth or probability. Fewer than three current passages, insufficient independent or local documents, conflicts or incomplete coverage cap confidence at 0.6. Historical observations and background documents cannot establish current prices.
- Retrieval uses up to six questions, fourteen indexed candidates per query and two corrective rounds. Generated query text cannot become evidence. Runs have a 180-second deadline including queue time. A slow query can yield partial results. An unavailable or invalid snapshot fails closed.
- The evidence policy requires at least 30 body words, three distinct current documents from at least two publishers, coverage of the requested questions and any recognized decision factors. A requested country needs three matching documents. Check the missing factors in the quality section and the limitations alongside the coverage score. A referenced brand can be a competitor without providing direct evidence for the premium segment. Syndication can still affect independence.
- With live mode and external search enabled outside evaluation, the final retry can add up to fourteen transient candidates from registered summary and research channels. The read-only lookup sends fixed public terms. A source is checked against the current ingestion registry before use. Each result carries a URL, publisher, publication date and content kind. See [source refresh](../Aspire_Ingestion/RESEARCH_REFRESH.md). New Tavily hosts still require a separate review.
- The reader checks the frozen manifest and file hashes on first use. It reads vectors in memory and applies a fixed cutoff. Live retrieval uses the current ingestion stores. Global RAG only depends on the HTTP contract, so the ingestion database can be migrated independently.
- PostgreSQL stores scenario data, traces and source excerpts. Keep access restricted. Checkpoints are keyed by run UUID. Expired leases allow recovery on restart under the same policy. Retain only as long as the project needs.

### Model and external data policy

- LIVE_MODE and LLM_MODE are independent. Free tries Groq, Gemini, then an explicit OpenRouter free model. Paid tries only configured paid routes. Fallback tries free routes before paid. The default monthly USD budget is zero. Paid routes require model, key_env and a conservative max_usd reservation per call. Position the primary route first. Unknown charges stay held for reconciliation. Monitor provider billing separately. Free mode depends on free-tier credentials without provider-side paid rollover.
- The model receives the title, description and market scope. Keep private information out of these fields. Set EVALUATION_MODE=true with LIVE_MODE=false and PINNED_MODEL for a single-model evaluation. The pinned route fails if unavailable. The evaluation launcher uses a free pilot configuration. A formal paid evaluation requires separately authorized paid credentials and budget.
- External search requires live mode, EXTERNAL_SEARCH=true and evaluation off. At most two Tavily basic searches use public taxonomy terms. Only dated original page passages can qualify. Unfamiliar publishers remain pending. No automatic changes are made to the ingestion registry. The monthly local ceiling is 900 Tavily calls or a lower configured TAVILY_LIMIT.
- After manually reviewing an exact hostname, run `_dev\ragvenv\Scripts\python.exe -m Aspire_Global_RAG.publishers approved --host example.org --reviewer NAME --reason "review notes"` from the root. Replace approved with revoked to invalidate cached material. Decisions apply to future runs. Approved passages expire from cache after 24 hours.

### Review workflow

With `regional-coverage-v3`, see **Decision questions** in the inspector. The planner uses business terms and geographic scope to split a decision into separate retrieval queries. An explicit request for a cost such as wages makes it required. A suggested cost breakdown stays optional. A corrective round focuses on unresolved questions. When permitted, it also looks for broader comparisons. A hard geographic restriction excludes those comparisons.

The JSON includes `decision_needs` for each role and the full set for the CEO. Look up each need's `evidence_refs` in `evidence`. Use only current items for present-day decisions. Historical items have `background=true`. Related or geographically broader passages are in `comparative_context` and flagged with `context_only`. Neither group counts toward sufficiency. A need's `context_refs` can reference either group. A supported need is a retrieval match and still requires checking the quoted passage against the claim.

For a local launch, a national input price can help set a range. It cannot establish demand in the requested city. For compliance, check the applicable rule itself before drawing conclusions from reports of inspections.

The Evaluate action exports one run per question and a CSV with blank human labels. Inspect the original passage against the question and enter y or n separately for relevance, source, recency and geographic fit. Keep a copy before rerunning. Use `python -m Aspire_Global_RAG.evaluate --score PATH` inside the RAG virtual environment. Report the labelled denominator with any score. The 16 pilot questions and the negative test do not replace the full formal evaluation.
