# ASPIRE data ingestion pipeline — plan to finish (on this laptop, E: drive only)

## Status on 2026-12-06: plan carried out

The step-by-step guide and architecture are in **FINAL_GUIDE.md**.

| Step | Status |
|---|---|
| 1. Run the stack on this laptop | ✅ `Start-ASPIRE-Local.ps1` (SQLite + Chroma in runtime\local, models in _dev\hf) |
| 2. Ingest the local dataset | ✅ all 131 files + 16 extra registered and enabled; PDFs, dataset profiles for every table, text files, PBS prices |
| 3. Balance the corpus | ✅ `max_items` caps (APIs 25, feeds 40, CISA/NVD/openFDA 20–25) |
| 4. Finish collection, rebuild cleanly | ✅ clean rebuild of all 260 sources (see FINAL_GUIDE section 17) |
| 5. Evaluate | ✅ review run done; the team's y/n labels give the official SRS score |
| 6. Turn on automation | ✅ 8 schedules published; WF-E proven on a real failure; WF-5 confirmed |
| 7. Freeze and hand over | ✅ snapshot `kb_pilot_v6`, FINAL_GUIDE.md with file guide and SRS checklist |

Added beyond the plan: a PBS CPI SDMX reader (official CPI index observations), bulk streaming for Open Food Facts (Pakistan rows only), and "covered by local copy" for web rows whose file is already in the dataset.

---
The original plan follows.


## Where we are now

| SRS part | Status |
|---|---|
| Source registry (Excel, 244 rows, 88 enabled) | ✅ done |
| n8n data layer, 9 workflows, running in **your** n8n (localhost:5678) | ✅ done, tested by running them manually |
| Backend: collection, cleaning, relevance gate, dedupe, chunking (~450 tokens), embeddings (bge-base, 768-d), ChromaDB | ✅ done |
| Hybrid retrieval + reranker + BR-10 limited-evidence flag | ✅ done |
| PDF extraction (sections, tables, OCR flag) | ✅ done, but only **6 of 131** local dataset files are enabled |
| PBS price reconciliation (608/612 validated) | ✅ code done, not yet run on your dataset copy |
| Alerts, daily report, source failure tracking | ✅ done, error alert not yet seen firing on a real schedule |
| Live collection on your laptop | 🔄 66/79 jobs done |

**Documents so far:**

| Domain | Documents | Against the 100–300 target |
|---|---|---|
| Cosmetics | 216 | ✅ within target |
| Food & Beverages | 337 | above target |
| Technology | 756 | far above target (a few APIs dominate) |

## What is left (in order)

1. **Run the stack on this laptop.**
   - Point the backend at `Aspire Dataset/`; all 131 registered files are present there.
   - Add a `Start-ASPIRE-Local.ps1` that uses the E: venv, models and state, so nothing goes on C:.
2. **Ingest the local dataset (the biggest gap).**
   - Enable and ingest the 27 remaining PDFs.
   - For the 98 tabular files (CSV/XLSX/parquet/JSON/TSV), add a **dataset-profile** ingester. For each file it produces a searchable summary: what it is, columns, row count, date range, top categories and key statistics, as type `dataset`. Numbers get stored as observations only where a mapping is clear, as was done for PBS.
   - Register the 16 extra files found in the folder that are not in the registry yet.
3. **Balance the corpus.**
   - Add a `max_items` per source per run.
   - Trim API floods (CISA, GitHub, Hacker News) so Technology isn't 60% of the index.
   - Keep each domain at roughly 150–300 good documents.
4. **Finish collection, then rebuild cleanly.**
   - Reprocess everything with the final settings.
   - Run all workflows through n8n.
   - Check the Report and the rejected-items log.
5. **Evaluate (SRS target ≥ 80% relevant evidence).**
   - Run the 16 review questions.
   - You or your team mark the CSV (y/n).
   - I score it and fix weak domains.
6. **Turn on automation.**
   - Publish the schedules in your n8n.
   - Check that the error-alert workflow fires on a real failure.
   - Confirm the daily report.
7. **Freeze and hand over.**
   - Snapshot `kb_pilot_v6`, with its manifest and hashes, under `Aspire_Ingestion/runtime/snapshots`.
   - Write the final guide for this laptop and an SRS checklist (FR-3/4/5, BR-10/11, SI-2) showing where each requirement is met.

Not part of ingestion, so out of scope: connecting the website pages (dashboard/results) to `/api/retrieve`.

## Permissions I need from you

| # | Question | My recommendation |
|---|---|---|
| P1 | May I enable the 27 PDFs + 98 tabular files in the registry as `academic_pilot` (FYP use only)? | Yes |
| P2 | Database: **SQLite on E:** (nothing on C:) or **PostgreSQL in Docker** (the image and its data go into Docker's disk on C:, ~200 MB+)? | SQLite on E: |
| P3 | May I publish the schedules in your n8n? They run hourly / 6-hourly whenever the backend is running; when it's off they fail and log alerts. | Yes |
| P4 | Is it OK that I install 2–3 small Python packages into the E: venv (e.g. `pyarrow` for parquet)? | Yes |

Rules I will follow:
- **no file deletion**
- **nothing written to C:**
- backups of the registry and code go to `_dev/` before every change
