# ASPIRE Data Ingestion Layer — Final Guide

## Modular layout update — 11 December 2026

The active package is now `aspire_ingestion/`. The root Python files are compatibility
entry points. See [README.md](README.md) for the current module and folder map.
Operational Python implementations are in `scripts/`, tests are in `tests/`, and
historical pilot helpers are in `scripts/legacy/`. Previous workflow execution logs
are in `runtime/logs/`. Plans and historical guides are in `docs/`.

Use `.\Test-ASPIRE.ps1` to run the suites in isolated virtual-environment processes.
The package and PowerShell launchers direct temporary files and Python/model caches
to the project's `_dev` directory. New snapshots include the package sources and
integrity hashes. The earlier file inventory below describes the original layout.


This guide covers this laptop and the E: drive only. Everything lives inside `E:\UNI\FYP Project\Aspire web mockup`. Nothing is written to C:, except n8n's own data, which Docker Desktop keeps inside its container.

Contents:

1. What the ingestion layer does
2. Architecture (diagram)
3. How one piece of data travels through the layer
4. Technologies used
5. Every file and what it does
6. Start everything after shutting down the laptop
7. Daily checks
8. Ask the knowledge base
9. Numbers (prices and CPI)
10. Add or change a source
11. Evaluate evidence relevance
12. Freeze a version (snapshot)
13. Tests
14. Re-install the n8n workflows
15. Known limits
16. SRS checklist
17. Results of the final rebuild

---

## 1. What the ingestion layer does

ASPIRE answers business questions about Pakistan's Cosmetics, Technology and Food & Beverages markets. Before it can answer, it needs a **knowledge base** of trustworthy evidence. The ingestion layer builds and maintains that knowledge base. It works in four stages:

1. **Decide what to collect.** The source registry (an Excel sheet) is the only list of approved sources: RSS feeds, APIs, web pages, downloadable files and the local dataset folder (131 files plus 16 extra).
2. **Collect it automatically.** n8n workflows run on timers. They ask the backend which sources are due, fetch them, and post the raw content to the backend.
3. **Clean, check and store it.** The backend (Python, FastAPI):
   - extracts the text
   - removes boilerplate
   - rejects off-topic items with a relevance gate
   - removes duplicates
   - splits the text into chunks of about 450 tokens
   - turns each chunk into a 768-number vector (embedding)
   - stores the chunks in ChromaDB and the records and numbers in SQLite
4. **Serve it.** `POST /api/retrieve` finds the best evidence for a question using keyword plus vector search and a reranker. It flags thin evidence (SRS BR-10). This is the hand-over point to the next layer (global RAG).

---

## 2. Architecture

```
                         ┌────────────────────────────────────────────┐
                         │  SOURCE REGISTRY  (Excel, 260 rows)        │
                         │  registry\ASPIRE_Dataset1_Source_Inventory │
                         │  what to collect, how often, licence,      │
                         │  domain, evidence category, caps           │
                         └───────────────────┬────────────────────────┘
                                             │ WF-0 (daily) → POST /api/registry/sync
                                             ▼
┌──────────────────────── n8n (Docker container "n8n", localhost:5678) ────────────────────────┐
│  WF-1A RSS (hourly)   WF-1B API (6-hourly)   WF-1C Remote files + bulk (daily)               │
│  WF-1D Web pages (12-hourly)   WF-2 Local dataset files (manual)                             │
│  WF-4 Source health (daily)   WF-5 Daily report (daily)   WF-E Error alerts (on any failure) │
│                                                                                              │
│  each collector:  GET /api/sources/due → fetch source → POST /api/ingest (or /collect-log)   │
└───────────────────────────────────────────────┬──────────────────────────────────────────────┘
               internet sources ◄── fetch ──────┤ X-API-Key header (stored n8n credential)
                                                │ http://host.docker.internal:8000
                                                ▼
┌──────────────────────── BACKEND  app.py  (FastAPI + uvicorn, port 8000) ─────────────────────┐
│  /api/ingest ──► durable JOB QUEUE (SQLite table ingestion_job, 1 worker thread)             │
│                                     │                                                        │
│      ┌──────────────────────────────┼─────────────────────────────────────────┐              │
│      ▼            ▼             ▼           ▼             ▼            ▼                     │
│   feed (RSS)   api (JSON,     html (web   remote_file   bulk (huge   file (local:            │
│   feedparser   SDMX CPI)      pages)      (PDF/HTML)    CSV stream)  PDF/table/text)         │
│      │  api_adapters.py      extract.py                               extract.py, pandas     │
│      └──────────────┬──────────────────────────────────────────────────────┘                 │
│                     ▼                                                                        │
│   quality.py: best text, strip boilerplate, language/noise checks, domain + subdomain        │
│   relevance GATE (similarity to domain descriptions; trade/search/cross thresholds)          │
│   dedupe (SHA-256 of content) → chunk (~450 tokens, 60 overlap) → embed (bge-base, 768-d)    │
│                     │                                       │                                │
│                     ▼                                       ▼                                │
│   ChromaDB  runtime\local\chroma                SQLite  runtime\local\aspire.db              │
│   collection aspire_chunk450-v4                 data_source, ingestion_job,                  │
│   (chunks + vectors + metadata)                 market_document, market_observation          │
│                                                 (PBS prices, CPI index values)               │
│   runtime\local\raw (original bytes)   rejected\ (gate log)   alerts.jsonl   bulk\           │
│                     │                                                                        │
│                     ▼                                                                        │
│   /api/retrieve: BM25 + vector → RRF fusion → cross-encoder rerank → BR-10 limited flag      │
│   /api/observations  /api/report  /api/alerts  /api/snapshots                                │
└─────────────────────┬────────────────────────────────────────────────────────────────────────┘
                      ▼
          next layer: Global RAG / website (asks /api/retrieve)
```

---

## 3. How one piece of data travels through the layer

Example: a news item about lipstick prices.

1. **Registry.** The row "Google News — cosmetics Pakistan" has `source_kind=LIVE_RSS`, `enabled=TRUE`, `license_status=academic_pilot`, `domain=Cosmetics`, `refresh_hours=24` and `max_items=40`.
2. **Due check.** Every hour WF-1A calls `GET /api/sources/due?kind=LIVE_RSS`. The backend returns the RSS sources whose `refresh_hours` have passed. Disabled or unapproved sources are never returned (BR-11).
3. **Fetch.** n8n downloads the feed XML with an honest User-Agent and pauses one second between sources.
4. **Hand-over (SRS SI-2).** n8n posts `{source_id, mode:'feed', items:[{url, xml}]}` to `POST /api/ingest`. The backend answers `202 queued` at once and stores the job in the database, so it survives a restart.
5. **Worker.** The single worker thread takes the oldest job:
   - It parses the feed with feedparser and keeps at most `max_items` entries.
   - For each entry:
     1. `quality.py` picks the fullest text, strips boilerplate ("The post … appeared first on …"), splits "Headline – Publisher", and drops non-English, too-short or noisy text.
     2. **Relevance gate:** the text is embedded and compared with descriptions of the domain and its subdomains. If it is not similar enough, the item is written to `rejected\<date>.jsonl` with the reason.
     3. **Dedupe:** the content's SHA-256 is checked. A copy that is already stored counts as a *duplicate*.
     4. **Chunk:** the text is split into pieces of about 450 tokens with a 60-token overlap.
     5. **Embed:** each chunk becomes a 768-number vector (bge-base-en-v1.5).
     6. **Store:** the chunks, vectors and metadata go into ChromaDB. The metadata includes title, publisher, date, geography, domain, subdomain, data_type, evidence_category, source_url and pipeline_version. The document record goes into SQLite and the original bytes into `raw\`.
6. **Bookkeeping.** The source's `last_collected` time is updated. After 3 failures in a row the source appears under "Sources needing attention" in `/api/report`.
7. **Retrieval.** Someone asks "lipstick demand in Pakistan" for the Cosmetics domain:
   1. BM25 keyword search and vector search each return up to 150 candidates. Background chunks (PDFs, dataset profiles) and evidence older than a year are filtered out first, unless `include_background` is set.
   2. RRF fusion merges the two lists.
   3. The cross-encoder reranks the merged list and drops weak matches (`RERANK_MIN`). For a question like "X: costs, demand and competition", it also scores the main clause "X" and keeps the better score.
   4. The answer lists the evidence chunks and their sources. If fewer than 3 relevant chunks remain, `limited_evidence=true` and the confidence cap is 0.6 (BR-10).

Other kinds follow the same path; only step 5's extraction differs:

| Kind | How the content is extracted |
|---|---|
| **api** | `api_adapters.py` turns each API's JSON into readable records (openFDA, OpenAlex, USDA, World Bank, PubMed, GitHub, Hacker News, NVD, CISA, …). PBS CPI SDMX XML becomes official index observations plus readable tables. |
| **html** | `extract.py` uses trafilatura to pull the main article text and respects robots.txt. WF-1D also follows links that match `link_pattern`, up to `max_links`. |
| **remote_file** | PDF or HTML downloaded by n8n. |
| **bulk** | Files too big for n8n, such as Open Food Facts at 1.5 GB. The backend streams the file and keeps only the rows matching the registry filter (Pakistan). |
| **file (local)** | **PDF:** sections, tables and page numbers, with a flag for pages that need OCR. **Tables** (csv, tsv, dat, xlsx, parquet, json, jsonl): a *dataset profile* covering rows, columns, value ranges, date range, top categories, sample rows and sample texts. **PBS price table:** reconciled city and national price observations. **README/text:** documentation. |

---

## 4. Technologies used

| Purpose | Technology |
|---|---|
| Workflow automation and schedules | **n8n 3.4.4** in Docker Desktop |
| Backend API | **Python 3**, **FastAPI**, **uvicorn** |
| Database (records, jobs, numbers) | **SQLite** through **SQLAlchemy**; PostgreSQL also works via `DATABASE_URL` |
| Vector store | **ChromaDB** (local, persistent) |
| Embeddings | **BAAI/bge-base-en-v1.5** (768-d) via sentence-transformers, run offline |
| Reranker | **cross-encoder/ms-marco-MiniLM-L-6-v2** |
| Keyword search | BM25 (built in), fused with vector search by Reciprocal Rank Fusion |
| Feeds | **feedparser** |
| Web pages | **trafilatura**, robots.txt check |
| PDFs | **PyMuPDF** |
| Tables | **pandas**, **pyarrow** (parquet), **openpyxl** (xlsx) |
| HTTP | **httpx** |
| Tests | **pytest** |

---

## 5. Every file and what it does

Paths are relative to `Aspire_Ingestion\` unless they start with `..\`.

### 5.1 Core backend code (the ingestion layer itself)

| File | What it does |
|---|---|
| `app.py` (~910 lines) | **The backend.** Holds the FastAPI endpoints, database tables, job queue and worker, and every ingest mode (feed, api, html, remote_file, bulk, file). It also does PDF, table and text ingestion, PBS price reconciliation, the PBS CPI SDMX reader, dedupe, chunking, embedding, ChromaDB storage, retrieval (BM25, vector, RRF, reranker, BR-10), observations, report, alerts, health checks and snapshots. |
| `quality.py` | **Text quality rules** as pure, testable functions: best text field, boilerplate removal, publisher split, language and noise checks, domain names, and subdomain keyword rules (for example Makeup & Beauty, Food Inflation). |
| `extract.py` | **Document extraction.** PDF reading (headers and footers removed, sections, tables, OCR flag), web article extraction (trafilatura), the robots.txt check, the polite User-Agent, and chunk cleaning. |
| `api_adapters.py` | **One adapter per API:** openFDA, Hacker News, dev.to, Hugging Face, GitHub, OpenAlex, CISA KEV, NVD, EPSS, Wikipedia pageviews, World Bank, Open Food/Beauty Facts, PubMed, USDA, a generic fallback, and the PBS CPI SDMX parser. Each turns raw JSON or XML into readable records. |

### 5.2 Configuration and secrets

| File | What it does |
|---|---|
| `.env` | **Secrets and settings.** Holds `ASPIRE_API_KEY`, `USDA_API_KEY`, `OPENALEX_API_KEY`, `N8N_ENCRYPTION_KEY`, `POSTGRES_PASSWORD`, `EMBEDDING_MODEL` and `DATA_ROOT`. **Never share it.** |
| `requirements.txt` | Python packages the backend needs. |
| `requirements-lock.txt`, `environment-lock.txt` | Exact package versions, for reproducibility. |
| `.gitignore` | Keeps `.env`, `runtime\`, `.venv\` and caches out of version control. |
| `compose.yaml` | Docker Compose for the older setup (Postgres plus n8n). Not needed on this laptop, where your own `n8n` container and SQLite are used. |

### 5.3 Source registry

| File | What it does |
|---|---|
| `registry\ASPIRE_Dataset1_Source_Inventory.xlsx` | **The list of approved sources.** On the **Master Registry** sheet, every row is one source. Columns: source_id, name, domain, subdomains, source_kind, source_url, local_path, enabled, refresh_hours, geography, evidence_category, license_status, parser_hint, published_at, sha256, notes, fulltext_allowed, link_pattern, max_links, max_items. |
| `registry\ASPIRE_Dataset1_Source_Inventory.before-phase1.xlsx` | Original registry before any change (backup). |
| `registry\master_registry.json`, `*.inspect.ndjson`, `*.png`, `*-error.log` | Exports, previews and logs from the first registry build (history only). The backend reads only the xlsx. |

### 5.4 n8n workflows (`n8n\`)

| File | What it does |
|---|---|
| `build_workflows.py` | **Generates all 9 workflow JSON files.** Edit this file, never the JSONs, then run it. It contains no secrets. |
| `WF-0 Registry Sync.json` | Daily at 06:00: tells the backend to re-read the registry. |
| `WF-1A RSS Collector.json` | Hourly: due RSS feeds → fetch → `mode=feed`. |
| `WF-1B API Collector.json` | Every 6 h: due APIs → fetch → `mode=api`. |
| `WF-1C Remote Files.json` | Daily at 05:00: due downloadable files → `mode=remote_file`. Its second branch handles huge data files → `mode=bulk`. |
| `WF-1D Web Pages.json` | Every 12 h: web pages, plus links that match `link_pattern` → `mode=html`. |
| `WF-2 Local Files.json` | Manual: every file of the local dataset → `mode=file`. |
| `WF-4 Source Health.json` | Daily at 07:00: checks that every source URL answers and records failure streaks. |
| `WF-5 Daily Report.json` | Daily at 08:00: 24-hour report; low coverage or problem sources are saved as an alert. |
| `WF-E Error Alerts.json` | Runs whenever any workflow fails and saves the failure to the alert log. |
| `legacy_pilot\*.json` | The first pilot workflows. **They contain a literal API key: do not share them.** Kept for history only. |

### 5.5 Operating scripts

| File | What it does |
|---|---|
| `Start-ASPIRE-Local.ps1` | **Starts the backend on this laptop.** Loads `.env` and sets the dataset path, the state folder `runtime\local`, SQLite, the offline models in `..\_dev\hf` and a temp folder on E:. Then runs uvicorn on port 8000. |
| `Use-ASPIRE.ps1` | **One command for every task:** Health, Sync, Jobs, Report, Alerts, Due, Query, Prices, Rejected, Review, Snapshot, Reprocess, SetupN8n, RunWorkflows, PDFs, Tables. |
| `setup_n8n.py` | Imports the credential (from `.env`) and the 9 workflows into n8n, then publishes the schedules. |
| `run_workflows.py` | Runs the workflows once by hand through the n8n CLI. |
| `evaluate.py` | Runs the 16 review questions. It writes a CSV for your team to mark y/n and scores the marked CSV against the 80% target. |
| `reprocess.py` | Rebuilds the vector collection from stored raw inputs, with no downloads. |
| `download_models.py` | Downloads the embedding and reranker models once, while online. |
| `Start-ASPIRE.ps1`, `start_background.ps1` | Older start scripts for the Docker Postgres setup (friend's laptop). Not used here. |
| `bootstrap.py`, `configure_workflows.py`, `finalize_pilot.py`, `pilot_check.py`, `report_status.py`, `*.mjs` | One-time scripts from the first pilot: registry build, pilot workflow configuration, pilot report. History only; not needed to run. |

### 5.6 Tests (40 tests, run each file on its own)

| File | What it covers |
|---|---|
| `test_quality.py` (9) | Text cleaning, boilerplate, publisher split, subdomain rules. |
| `test_extract.py` (6) | PDF and web extraction, header and footer removal, chunk cleaning. |
| `test_pipeline.py` (9) | Ingest → gate → dedupe → chunk → retrieve; BR-10 flag; unverified sources blocked; synthetic sources flagged. |
| `test_phase3.py` (12) | Due sources, collect log, web links, alerts, report, feed parsing, API adapters, key redaction. |
| `test_phase4.py` (4) | PBS price reconciliation, PBS CPI SDMX reader, bulk streaming filter, and a retrieval regression check that background chunks cannot crowd out dated evidence. |

### 5.7 Review set

| File | What it does |
|---|---|
| `review\review_set.json` | The 16 evaluation questions, each with a domain, an on-topic keyword pattern and whether limited evidence is expected. |
| `review\runs\` | The CSV and summary of every evaluation run. |

### 5.8 Documentation

| File | What it does |
|---|---|
| `FINAL_GUIDE.md` | **This guide. Start here.** |
| `USER_GUIDE.txt` | Detailed change log and technical notes, phase by phase. |
| `PIPELINE_PLAN.md` | The approved plan, with its status. |
| `RUN_ON_FRIENDS_LAPTOP.md` | Older guide for the friend's laptop (obsolete). |
| `*.log` | Logs from earlier pilot runs (history). |

### 5.9 Data and state, created while running (`runtime\local\`)

| Path | What it holds |
|---|---|
| `aspire.db` | SQLite with four tables: data_source (registry plus collection state), ingestion_job (queue), market_document (one row per stored document), market_observation (prices, CPI values). |
| `chroma\` | ChromaDB: chunks, vectors and metadata, in collection `aspire_chunk450-v4`. |
| `raw\` | Original bytes of everything ingested, so the index can be rebuilt without downloading again. |
| `rejected\` | One JSON line per item the relevance gate refused, with the reason and similarity. |
| `bulk\` | Filtered subsets of huge data files, for example Open Food Facts Pakistan products. |
| `alerts.jsonl` | Workflow failures and daily-report warnings. |
| `health_checks.jsonl` | Source health-check history. |
| `snapshots\<name>\` | Frozen copies: database, vectors, registry, manifest and hashes. |

`runtime\` without `local` holds the older friend's-laptop state, kept untouched.

### 5.10 Outside `Aspire_Ingestion\`

| Path | What it holds |
|---|---|
| `..\Aspire Dataset\` | The dataset: Cosmetics, Technology and Food & Beverages folders with PDFs, CSVs, XLSX, parquet and JSON. |
| `..\_dev\av\` | Python virtual environment used by all scripts. |
| `..\_dev\hf\` | Downloaded AI models (Hugging Face cache). |
| `..\_dev\scratch\` | Backups (registry and app versions), test helpers (`runwf.py`, `wfcheck.js`) and temp files. |
| `..\.claude\launch.json` | Lets Claude Code start the backend (`aspire-backend`). |

---

## 6. Start everything after shutting down the laptop

Run this sequence every time you turn the laptop on.

**Step 1 — Docker and n8n**

1. Open **Docker Desktop** from the Start menu.
2. Wait until it says *Engine running*.
3. Under **Containers**, check that `n8n` is *Running*. If it is not, press ▶.
4. Optional: open http://localhost:5678 to see the workflows.

**Step 2 — Backend.** Open PowerShell, run the command below, and keep the window open:

```powershell
& "E:\UNI\FYP Project\Aspire web mockup\Aspire_Ingestion\Start-ASPIRE-Local.ps1"
```

Wait for `Uvicorn running on http://0.0.0.0:8000`, about 1 minute.

**Step 3 — Check.** Open a **second** PowerShell window:

```powershell
cd "E:\UNI\FYP Project\Aspire web mockup\Aspire_Ingestion"
```

```powershell
.\Use-ASPIRE.ps1 -Action Health
```

It should print `status ok`.

**Step 4 — Nothing else is needed.** The n8n schedules resume by themselves while the backend runs:

| Workflow | When it runs | What it does |
|---|---|---|
| WF-0 Registry sync | daily 06:00 | re-reads the registry |
| WF-1A RSS | every hour | news and RSS feeds |
| WF-1B API | every 6 hours | openFDA, OpenAlex, USDA, World Bank, PBS CPI, … |
| WF-1C Remote files + bulk | daily 05:00 | downloadable files, Open Food Facts weekly |
| WF-1D Web pages | every 12 hours | listed web pages |
| WF-4 Source health | daily 07:00 | flags sources that keep failing |
| WF-5 Daily report | daily 08:00 | coverage report saved to the alert log |
| WF-E Error alerts | whenever any workflow fails | records the failure in the alert log |

Runs that fired while the laptop was off are skipped, and the next run collects everything that is due. **n8n alone is not enough: the backend must also be running.** It is not in Docker. If the backend is off when a schedule fires, the run fails. The failure is visible only in n8n → Executions: WF-E cannot save the alert either, because it saves through the backend. Nothing is lost, because sources that were not collected stay due and the next run picks them up.

**Shutting down:** close the backend window, or press Ctrl+C in it. Jobs that were waiting stay in the database and continue at the next start.

**Optional — collect immediately** instead of waiting for the timers:

```powershell
.\Use-ASPIRE.ps1 -Action RunWorkflows -Container n8n
```

**Building from zero** (an empty `runtime\local`, for example on a new copy):

1. Do steps 1–3 above. The database and index are created automatically.
2. Run `.\Use-ASPIRE.ps1 -Action Sync` to load the registry.
3. In n8n, execute **WF-2 Local Files** to ingest the whole dataset (147 files, about 2–3 hours).
4. Run `.\Use-ASPIRE.ps1 -Action RunWorkflows -Container n8n` for all live sources.
5. Watch the progress with `.\Use-ASPIRE.ps1 -Action Report`.

**New laptop or missing models.** If `..\_dev\av` or `..\_dev\hf` are missing:

1. Create the venv and install `requirements.txt`.
2. Run `download_models.py` once with `HF_HOME` pointing at `..\_dev\hf`.
3. Run `.\Use-ASPIRE.ps1 -Action SetupN8n -Container n8n`.

## 7. Daily checks

```powershell
.\Use-ASPIRE.ps1 -Action Report
```
Shows jobs, documents per domain against the SRS target of 100–300, and the sources needing attention.

```powershell
.\Use-ASPIRE.ps1 -Action Alerts
```
Shows workflow failures and daily-report warnings.

```powershell
.\Use-ASPIRE.ps1 -Action Rejected
```
Shows items the relevance gate refused, with the reason.

```powershell
.\Use-ASPIRE.ps1 -Action Jobs
```
Shows the queue: queued, running, completed and failed jobs.

## 8. Ask the knowledge base (what the Global RAG layer will call)

```powershell
.\Use-ASPIRE.ps1 -Action Query -Text "lipstick demand in Pakistan" -Domain Cosmetics
```

Domains are `Cosmetics`, `Technology` and `Food and Beverages`. Add `-Background` to include undated PDF reports and dataset profiles.

The output ends with:
- **Limited evidence (BR-10)**: True when fewer than 3 relevant chunks were found. The confidence cap is then 0.6.
- **Limited local evidence**: True when there is too little Pakistan-specific evidence.

API for the next layer: `POST http://localhost:8000/api/retrieve`, header `X-API-Key`. Body:

```json
{"text": "...", "domain": "Cosmetics", "geography": "Pakistan", "top_k": 8, "include_background": false}
```

## 9. Numbers (prices and CPI)

| Data | Command |
|---|---|
| PBS city prices | `.\Use-ASPIRE.ps1 -Action Prices -Text "Wheat"` |
| PBS CPI by group (official index, 2015-16 = 100) | `.\Use-ASPIRE.ps1 -Action Prices -Text "CPI index – Food"` |

Only validated rows are shown. The API includes the others with `include_provisional=true`.

## 10. Add or change a source

1. Back up the registry by copying the xlsx into `..\_dev\scratch\`.
2. Edit the registry and fill these columns:
   - `source_kind`: LIVE_RSS, LIVE_API, REMOTE_FILE, LIVE_WEB or LOCAL_FILE
   - `source_url` or `local_path`
   - `domain`
   - `evidence_category`
   - `license_status = academic_pilot`
   - `enabled = TRUE`
   - optionally `refresh_hours`, `max_items`, `link_pattern` and `max_links`
3. In n8n run **WF-0 Registry Sync**, or run `.\Use-ASPIRE.ps1 -Action Sync`.
4. For a local file, execute **WF-2 Local Files** in n8n. Files already ingested are skipped as duplicates.

Large data files (a `REMOTE_FILE` ending in .gz, .csv and so on) are too big for n8n. Set `parser_hint` to `bulk_csv:<column>~<text>`, for example `bulk_csv:countries_en~pakistan` for Open Food Facts. WF-1C then queues the URL, and the backend streams the file, keeps the matching rows (saved in `runtime\local\bulk\`) and profiles them.

If a web row's file is already in `Aspire Dataset`, put its path in `local_path`. It is then marked *covered by local copy* and is not downloaded twice.

A source that needs a key reads it from `.env` and never from the registry:
- `api.nal.usda.gov` uses `USDA_API_KEY`
- `api.openalex.org` uses `OPENALEX_API_KEY`
- any other source uses `API_KEY_<source_id>`

The backend removes keys from every URL it stores.

## 11. Evaluate evidence relevance (SRS ≥ 80%)

1. Run the review questions:

```powershell
.\Use-ASPIRE.ps1 -Action Review
```

   This writes `review\runs\<time>.csv`.
2. Your team opens the CSV and types `y` or `n` in the **relevant** column for each row.
3. Score it:

```powershell
& "..\_dev\av\Scripts\python.exe" evaluate.py --score "review\runs\<time>.csv"
```

The score shows `overall_precision` and `meets_target`.

## 12. Freeze a version (snapshot)

Run this when `-Action Jobs` shows no queued jobs:

```powershell
.\Use-ASPIRE.ps1 -Action Snapshot -Name kb_pilot_v7
```

It writes the database, vectors, registry, a manifest and file hashes to `runtime\local\snapshots\`.

## 13. Tests

Run each file on its own:

```powershell
$env:HF_HOME="E:\UNI\FYP Project\Aspire web mockup\_dev\hf"; $env:HF_HUB_OFFLINE="1"
```

```powershell
foreach ($t in 'test_quality','test_extract','test_pipeline','test_phase3','test_phase4') { & "..\_dev\av\Scripts\python.exe" -m pytest -q "tests/$t.py" }
```

## 14. Re-install the n8n workflows (only if needed)

```powershell
.\Use-ASPIRE.ps1 -Action SetupN8n -Container n8n
```

This imports the 9 workflows and the "ASPIRE API key" credential, read from `.env`, then publishes the schedules. It takes about 5 minutes because n8n publishes slowly.

## 15. Known limits

| Source | Behaviour | Why |
|---|---|---|
| Wikipedia pageviews | 403 | Wikimedia requires a real contact e-mail in the User-Agent. We do not put personal details in requests. |
| Kaggle search | fails | needs a Kaggle login. The Sephora file is covered by its local copy. |
| SECP and other sites behind Cloudflare | 403 "Just a moment…" | a bot check that we do not bypass; logged as a failure |
| A few news sites | fail now and then | they block automated requests; the report flags a source after 3 failures in a row |
| PDF tables | not trusted as numbers | page text is indexed; only PBS tables and PBS CPI become numeric observations |
| Dataset files | indexed as profiles, not row by row | each file becomes one searchable summary; rows are never indexed as separate evidence |
| Website pages | not connected yet | connecting them to `/api/retrieve` is the next layer |

---

## 16. SRS checklist (ingestion part)

| Requirement | Where it is met | How to show it |
|---|---|---|
| **FR-3** Collect market data from approved sources | n8n WF-1A/1B/1C/1D/2, driven by the registry through `GET /api/sources/due` | n8n → Executions; `-Action Report` |
| **FR-4** Clean, validate and store: dedupe, relevance gate, chunk at ~450 tokens, embed | `app.py` ingest → `quality.py` gate → chunk → bge-base 768-d → ChromaDB; SHA-256 dedupe; rejected log | `-Action Rejected`; duplicates count in Report |
| **FR-5** Retrieve evidence for a business question | `POST /api/retrieve`: hybrid BM25 + vector (RRF) → cross-encoder rerank, domain and geography filters | `-Action Query` |
| **BR-10** Fewer than 3 relevant chunks → limited flag, confidence cap 0.6 | `limited_evidence` and `confidence_cap` in every retrieve response | Query output, last lines |
| **BR-11** Approved sources only | `eligible()`: only enabled, licensed registry sources; unverified rows blocked; synthetic data excluded from search unless requested | registry columns `enabled`, `license_status`, `evidence_category` |
| **SI-2** n8n posts content to the backend | every collector posts to `http://host.docker.internal:8000/api/ingest` with the X-API-Key credential | n8n workflow JSONs in `n8n\` |
| Coverage 100–300 documents per domain | `max_items` caps per source; `/api/report` coverage block | `-Action Report` |
| Evidence relevance ≥ 80% | `evaluate.py` with the team's y/n labels | section 11 |
| Monitoring and alerts | WF-E on any failure (proven 2026-12-06), WF-4 failure streaks, WF-5 daily report | `-Action Alerts` |
| Reproducibility | snapshots with manifest and hashes; pipeline version on every document; raw bytes kept | section 12 |

---

## 17. Results of the final rebuild (2026-12-06, snapshot `kb_pilot_v6`)

The index was rebuilt from an empty `runtime\local`, using all 266 registry sources through the n8n workflows.

| Measure | Result |
|---|---|
| Sources in the registry (all enabled) | 266: 147 local files, 69 RSS feeds, 32 APIs, 18 remote files |
| Ingestion jobs | 261 completed, **0 failed** |
| Local dataset files ingested | **147 of 147**: 102 dataset profiles (including the Open Food Facts Pakistan subset), 34 PDF reports, 13 text/README files, and the PBS price table |
| Documents in the knowledge base | **1,341**: 899 from RSS, 289 from APIs, 147 local files, 6 remote files |
| Chunks with embeddings in ChromaDB | **4,261** |
| Numeric observations | **12,354**: 10,976 PBS city and national prices, 1,378 PBS CPI index values and weights |
| Duplicates skipped / items rejected by the gate | 102 / 822 (see `-Action Rejected`) |
| Open Food Facts bulk file | 1.55 GB streamed; 4,949,278 products scanned; 2,009 Pakistan products kept |
| Sources needing attention | none |
| Tests | 40 of 40 pass |

**Coverage per domain** (SRS target 100–300):

| Domain | Documents | Status |
|---|---|---|
| Cosmetics | 297 | ✅ within target |
| Food and Beverages | 435 | above target |
| Technology | 606 | above target |

Every domain clears the minimum. Food and Technology are above 300 because they have the most sources, and every one of their documents passed the relevance gate. To slow further growth, the 30 non-Pakistan Technology feeds and APIs are capped at 15 items per run.

**Evidence relevance** (16 review questions, 8 chunks each):

| Measure | Result |
|---|---|
| Automatic keyword check (on-topic rate) | **0.897** |
| Provisional strict labels by Claude, 15 answerable questions | **0.748** (file `review\runs\20261206-093811_final_v6b_provisional_labels.csv`) |
| **Official score: labels reviewed and approved by the team (2026-12-10)** | **0.741 overall, 86 of 116 results relevant; SRS target 0.80 not met** (labels `review\runs\20261206-093811_final_v6b_labelled.csv`, score `review\runs\20261206-093811_final_v6b_score.json`) |
| Negative control N1 (ski shop in Karachi) | correctly flagged as limited evidence (BR-10) |

The official score comes from the team-approved labels: Claude's strict labels, which the team reviewed and accepted without changes. A result counts as relevant only when an analyst would use it for that exact question; partly relevant results count as "no". The overall figure includes the one result of the negative control N1; without it, the 15 answerable questions score 0.748.

Strong questions (7–8 of 8 relevant): mercury regulation, startups, smartphone prices, generative AI adoption, wheat and flour prices, beverages, global fragrance, and the bakery question (3 of 3).

Weak questions:

| Question | Score | Why |
|---|---|---|
| C4: international beauty brands entering Pakistan | 2/8 | little such news exists; mercury-cream stories fill the gap |
| F5: food safety rules in Punjab | 3/8 | some results come from other provinces or countries |
| T1, T3, C1, C2 | 4–5/8 | broad matches |

These are mostly questions of understanding the query, which the next layer (global RAG: query rewriting and answer-level filtering) can improve. Adding sources for C4 is the other lever.

**Fixes made during the final evaluation:**

1. Background chunks were crowding dated evidence out of the candidate pool. Retrieval now filters first, and a regression test was added.
2. The reranker scored long multi-part questions poorly. It now also scores the main clause.
3. Six targeted Google News feeds were added for gaps: Punjab Food Authority, bakeries, international beauty brands, global fragrance, generative AI adoption, and POS/e-invoicing.

Together these raised the strict score from 0.65 to 0.75 and the automatic rate from 0.86 to 0.90.

**Automation:** 8 schedules are live in n8n. WF-E was proven on a real scheduled failure, and WF-5 saved its daily report.

The snapshot is in `runtime\local\snapshots\kb_pilot_v6` and contains the database, vectors, registry, code, raw files and a manifest with SHA-256 hashes.
