# Running ASPIRE (Phases 1–4) on the n8n laptop — step by step

This guide is for the laptop where the ASPIRE pilot already runs:
- Docker Desktop
- this `Aspire_Ingestion` folder with its `.venv`
- n8n on **http://localhost:5680**
- Postgres on port 5433

Do every step in order the first time. After that, only **Part D (daily use)** is needed.

> **Never share** `.env` or anything in `n8n/legacy_pilot/`. Both contain secret keys.
> The new workflow files in `n8n/` contain no keys, so they are safe to share.

---

## Part A — Copy the new files (one time)

**A1.** On the laptop, close any PowerShell window that is running `Start-ASPIRE.ps1` (press `Ctrl+C` in it).

**A2.** Copy these items from this folder into the laptop's `Aspire_Ingestion` folder, replacing the old copies. Files:

| File | Contains |
|---|---|
| `app.py` | the backend |
| `quality.py` | relevance gate and keyword lists |
| `extract.py` | PDF and HTML extraction |
| `api_adapters.py` | how each API's data is read |
| `reprocess.py` | rebuilds the index |
| `evaluate.py` | runs the review questions |
| `download_models.py` | downloads the AI models |
| `setup_n8n.py` | installs the n8n workflows |
| `run_workflows.py` | runs all workflows once |
| `Use-ASPIRE.ps1` | everyday commands |
| `Start-ASPIRE.ps1` | starts everything |
| `requirements.txt` | Python packages |
| `USER_GUIDE.txt` | reference notes |
| `RUN_ON_FRIENDS_LAPTOP.md` | this guide |
| `test_*.py` (5 files) | tests |
| `registry/ASPIRE_Dataset1_Source_Inventory.xlsx` | the registry (88 sources enabled) |

Folders:
- the whole `n8n/` folder: the 9 new workflows plus `build_workflows.py`
- `review/`: the 16 review questions

**Do not copy:**
- `.venv`
- `runtime/`: the laptop's own database and index
- `__pycache__`
- the `_dev` folder (it only exists on the development laptop)

**A3. `.env`:** open the laptop's `.env` in Notepad and make sure it contains these lines. Add the missing ones and keep everything else unchanged:

```
EMBEDDING_MODEL=BAAI/bge-base-en-v1.5
USDA_API_KEY=<the USDA key>
OPENALEX_API_KEY=<the OpenAlex key>
```

The two API keys are the ones you pasted in chat. They are already in the development copy of `.env`, so copying that `.env` file over the laptop's one also works.

---

## Part B — Install and prepare (one time, needs internet)

Open **PowerShell** in the `Aspire_Ingestion` folder: Shift + right-click in the folder → *Open PowerShell window here*.

**B1. Start Docker Desktop** and wait until it says *Engine running*.

**B2. Install the new Python packages** (PyMuPDF, trafilatura, feedparser…):
```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

**B3. Download the AI models** (about 530 MB, one time):
```powershell
.\.venv\Scripts\python.exe download_models.py
```
It should end with `All models cached. The backend can now run offline.`

**B4. (Optional) Run the tests.** Each file runs separately; all 37 tests should pass:
```powershell
$env:HF_HUB_OFFLINE='1'; Get-ChildItem test_*.py | ForEach-Object { .\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider $_.Name }
```

---

## Part C — First run (one time)

**C1. Start everything.** This starts Postgres and n8n in Docker, then the backend. Leave this window open:
```powershell
.\Start-ASPIRE.ps1
```
Wait for the line `Uvicorn running on http://127.0.0.1:8000`.

**C2.** Open a **second** PowerShell window in the same folder for all the remaining commands.

**C3. Check the backend is healthy:**
```powershell
.\Use-ASPIRE.ps1 -Action Health
```
You should see `pipeline_version: chunk450-v4` and `embedding_model: BAAI/bge-base-en-v1.5`.

**C4. Load the registry** (88 enabled sources):
```powershell
.\Use-ASPIRE.ps1 -Action Sync
```

**C5. Rebuild the index with the new pipeline.** This re-processes everything already collected (PDFs and stored feed items) with the Phase 2 extraction. It takes 20–60 minutes, mostly because of the PDFs:
```powershell
.\Use-ASPIRE.ps1 -Action Reprocess
```

**C6. Install the n8n workflows.** This creates the credential, imports the 9 workflows, switches on their schedules and restarts n8n:
```powershell
.\Use-ASPIRE.ps1 -Action SetupN8n
```
Each workflow should print `imported …` and `activated …`.

**C7. Look at the workflows in the browser.**
1. Open **http://localhost:5680** and log in (owner account).
2. You will see these workflows:
   - WF-0 Registry Sync
   - WF-1A RSS Collector
   - WF-1B API Collector
   - WF-1C Remote Files
   - WF-1D Web Pages
   - WF-2 Local Files
   - WF-4 Source Health
   - WF-5 Daily Report
   - WF-E Error Alerts
3. The old **WF-1 RSS Pilot, WF-2 PDF Pilot and WF-3 PBS Pilot**: open each → menu (⋯) → *Archive*. They are replaced.

**C8. Run every workflow once.**

*Option 1 (one command):*
```powershell
.\Use-ASPIRE.ps1 -Action RunWorkflows
```
This runs the workflows in this order:
1. WF-0
2. WF-2: local PDFs, plus the PBS price table, now reconciled
3. WF-1A
4. WF-1B
5. WF-1C
6. WF-1D
7. WF-4
8. WF-5

It then waits for the backend jobs to finish. The first full run queues about 80 jobs, which take **1–2 hours on CPU**. The command waits up to 10 minutes and then stops waiting, but the backend keeps working. Use C9 to follow it.

*Option 2 (in the browser):* open each workflow and click **Execute workflow**, in the same order as above.

**C9. Watch progress and results:**
```powershell
.\Use-ASPIRE.ps1 -Action Report   # jobs, documents per domain vs the 100–300 target, problem sources
.\Use-ASPIRE.ps1 -Action Jobs     # raw job list
.\Use-ASPIRE.ps1 -Action Alerts   # workflow errors and daily-report warnings
```
When `Report` shows no pending jobs, collection is complete.

**C10. Try queries:**
```powershell
.\Use-ASPIRE.ps1 -Action Query -Text "perfume brands demand in Karachi" -Domain Cosmetics
.\Use-ASPIRE.ps1 -Action Query -Text "AI startups funding in Pakistan" -Domain Technology
.\Use-ASPIRE.ps1 -Action Query -Text "bakery expansion food costs in Pakistan" -Domain "Food and Beverages"
.\Use-ASPIRE.ps1 -Action Prices -Text "Wheat Flour"    # reconciled PBS prices (city + national average)
```

**C11. Evaluate quality (Phase 2/3 evaluation).** This runs the 16 review questions and writes a CSV in `review\runs\` for your team to mark relevant / not relevant:
```powershell
.\Use-ASPIRE.ps1 -Action Review
.\Use-ASPIRE.ps1 -Action Review -Background
```

**C12. Freeze a snapshot** for the report/demo. Only do this when there are no pending jobs:
```powershell
.\Use-ASPIRE.ps1 -Action Snapshot -Name kb_pilot_v6
```

---

## Part D — Daily use (after every restart)

1. Start **Docker Desktop**.
2. In PowerShell in `Aspire_Ingestion`: `.\Start-ASPIRE.ps1` and leave the window open.
3. That's all. While the laptop is on, n8n runs everything by itself on these schedules:

| When | Workflow |
|---|---|
| 05:00 | remote files |
| 06:00 | registry sync |
| 07:00 | source health |
| 08:00 | daily report |
| every hour | RSS |
| every 6 h | APIs |
| every 12 h | web pages |

4. Check once a day: `.\Use-ASPIRE.ps1 -Action Report` and `.\Use-ASPIRE.ps1 -Action Alerts`.

**Add or remove a source:**
1. Edit the Excel registry: `enabled`, `license_status`, `source_url`, `refresh_hours`.
2. Run `.\Use-ASPIRE.ps1 -Action Sync`, or wait for the 06:00 sync.

No workflow editing is needed.

---

## Troubleshooting

| Problem | What to do |
|---|---|
| `SetupN8n` says the n8n container is not running | Start Docker Desktop, then run `.\Start-ASPIRE.ps1` again. |
| `Health` fails / connection refused | The `Start-ASPIRE.ps1` window was closed. Start it again. |
| Model error / 401 from Hugging Face | Run `download_models.py` again (Part B3). |
| `Report` lists a source with `collect_failures>=3` | The website is down or changed. Check its URL in the registry, or set `enabled=false`. |
| `needs_configuration` in Report | The registry URL still has a `{QUERY}`/`{INDICATOR}` placeholder. Put a real value in the URL. |
| `robots_disallow` | The site does not allow automated fetching. Leave it off. |
| A workflow shows red in n8n | Open it → *Executions* to see the failing node. The error is also in `-Action Alerts`. |
| Workflows don't run on schedule | In n8n each ASPIRE workflow must show *Published/Active*. Re-run `-Action SetupN8n`. |

## What each phase added (for your report)

- **Phase 1 — trustworthy results:**
  - full feed text instead of headlines
  - a relevance gate that rejects off-topic items
  - correct Pakistan geography
  - hybrid search (vector + keyword) with reranking
  - honest "limited evidence" flags
- **Phase 2 — better extraction:**
  - layout-aware PDF parsing: headers/footers removed, sections, tables as separate chunks
  - ~450-token chunks with a context line
  - bge-base embeddings
  - optional article-page extraction (off unless allowed)
  - near-duplicate removal
- **Phase 3 — the real n8n data layer:**
  - the registry decides what is collected
  - collectors for RSS, APIs, remote files and web pages
  - the API key kept in n8n credentials
  - error alerts, a daily report and source failure tracking
- **Phase 4 — coverage and operations:**
  - 88 enabled sources: 57 news/trade feeds, 25 APIs and 6 local files, including World Bank indicators, OpenAlex research and USDA product data
  - PBS price table reconciled: city prices checked against PBS's 17-city national average, 608 of 612 item-months validated
  - API keys kept only in `.env` and stripped from every stored URL
  - a new snapshot
