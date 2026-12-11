# ASPIRE ingestion

The active pipeline collects approved market sources, extracts and validates their
content, embeds searchable passages, and serves text evidence and numeric observations.

## Start and verify

Copy `.env.example` to `.env` and set a unique `ASPIRE_API_KEY`. Supply any
provider credentials you need through that local file. Place your licensed
dataset in the sibling `Aspire Dataset/` directory for local-file ingestion.
The registry and current n8n workflow definitions are included in this repository.

Run these commands from this folder in PowerShell.

```powershell
.\Start-ASPIRE-Local.ps1
```

In a second PowerShell window, inspect health or query the evidence.

```powershell
.\Use-ASPIRE.ps1 -Action Health
.\Use-ASPIRE.ps1 -Action Query -Text 'bakery expansion in Rawalpindi'
.\Test-ASPIRE.ps1
```

The launchers select `.venv\Scripts\python.exe` or the existing
`..\_dev\av\Scripts\python.exe`. The test runner executes each suite in its own
interpreter because the existing suites configure process-global database/model state.

## Layout

| Location | Responsibility |
| --- | --- |
| `aspire_ingestion/context.py` | Process configuration, database connection, locks and lazy model state |
| `aspire_ingestion/runtime.py` | Assemble services and preserve the existing `app` interface |
| `aspire_ingestion/models.py` | SQLAlchemy records and validated API request bodies |
| `aspire_ingestion/embeddings.py` | Lazy embeddings, tokenizer, reranker and Chroma access |
| `aspire_ingestion/registry.py` | Authentication, approved-source resolution and registry synchronization |
| `aspire_ingestion/documents.py` | Relevance gate, deduplication and document persistence |
| `aspire_ingestion/processors.py` | RSS/API/PDF/remote-file/table/text processing and PBS reconciliation |
| `aspire_ingestion/retrieval.py` | BM25, vector fusion and reranked evidence search |
| `aspire_ingestion/collection.py` | Source schedules, URL templates and collection records |
| `aspire_ingestion/jobs.py` | Persistent job execution and background worker lifecycle |
| `aspire_ingestion/monitoring.py` | Shared alert-log reading |
| `aspire_ingestion/routes.py` | Existing HTTP routes, health, reports and source-health checks |
| `aspire_ingestion/snapshots.py` | Snapshot exports, implementation files and integrity manifests |
| `aspire_ingestion/quality.py` | Existing cleaning, domain/geography classification and evidence categories |
| `aspire_ingestion/extract.py` | Existing document extraction and sentence-aware chunking |
| `aspire_ingestion/api_adapters.py` | Existing provider-specific API normalization |
| `aspire_ingestion/utilities.py` | Shared dates, hashes and URL helpers |
| `aspire_ingestion/environment.py` | Keep caches and temporary files under this workspace |
| `scripts/` | Evaluation, reprocessing, model downloads and n8n operations |
| `scripts/legacy/` | Historical pilot/registry helpers and previous deployment launchers |
| `tests/` | Existing tests and modularization regression checks |
| `docs/` | Historical plans, change history and laptop-transfer guide |
| `registry/` | Active source workbook and registry-related artifacts |
| `n8n/` | Current workflow definitions and workflow generator |
| `review/` | Evidence-review questions, labels and scores |
| `runtime/` | Existing databases, raw files, vectors, snapshots and logs |

Root `app.py`, `quality.py`, `extract.py` and `api_adapters.py` are compatibility
imports. `uvicorn app:app`, `import app` and existing quality/extraction imports
continue to resolve the same shared module objects. Service implementations live
inside the package, with shared process state exported for existing callers.

Root operational Python commands forward to `scripts/`. Existing commands such as
`python evaluate.py --score ...` therefore retain their entry points and output paths.
Use the virtual-environment Python selected by the PowerShell launchers.

## Storage on the project drive

Process-only environment settings direct temporary files to
`..\_dev\scratch\tmp`, model downloads to `..\_dev\hf`, pip downloads to
`..\_dev\pipcache`, and other Python/model caches to `..\_dev\cache`.
The package also sets these locations for direct Python imports and commands.

Model downloads use the existing entry point.

```powershell
. .\Set-ProjectEnvironment.ps1
& $python download_models.py
```

Dataset inputs, active runtime paths, registry paths and existing snapshots retain
their locations. New snapshot exports include the entire `aspire_ingestion` Python
package and hash each implementation file. Their manifest also records a combined
package hash. Older manifests and snapshot contents remain readable as before.

See [FINAL_GUIDE.md](FINAL_GUIDE.md) for pipeline operation and saved evaluation results.
