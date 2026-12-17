# Refreshing research evidence

The live evidence reader uses the current source registry. Archived snapshots keep their original corpus and publication cutoff. The full article permission flag remains separate from permissions for source summaries and research abstracts.

## Live lookup

With LIVE_MODE and EXTERNAL_SEARCH enabled outside evaluation, Global RAG can send a public topic code during its last corrective round. The reader maps that code to fixed terms in `aspire_ingestion/discovery.py`. Only exact registered hosts with the right domain, source type, license, category and enabled status qualify. The WordPress adapter requests title, publication time, public excerpt and link. The research adapters use OpenAlex abstracts and PubMed abstracts. The lookup leaves the index unchanged. It caches results in process for up to one hour and rechecks permissions on use.

A missing, disabled or unavailable channel is recorded in the retrieval trace. Additional countries and new public terms require explicit mappings. Keep private scenario details out of these mappings. Neither a publisher's location nor a search result ranking establishes geographic relevance.

## Reviewed additions

Run from the project root in PowerShell, with the local ingestion writer stopped and a backup of live SQLite and Chroma. Use the same state and embedding model as the evidence service.

```powershell
. .\Aspire_Ingestion\Set-ProjectEnvironment.ps1
$env:STATE_ROOT = (Resolve-Path 'Aspire_Ingestion/runtime/local').Path
$env:HF_HUB_OFFLINE = '1'
$env:ANONYMIZED_TELEMETRY = 'False'
Push-Location Aspire_Ingestion
try {
    & $python -m aspire_ingestion.refresh fragrance --geography Pakistan
} finally { Pop-Location }
```

Inspect the returned text, date, original URL, publisher, scope and evidence quality. To import only reviewed rows, repeat the command with one `--accept SHA256` argument per reviewed record. Replace SHA256 with the complete hash printed in the preview. A changed record requires a fresh review. Restart the reader after indexing. For OpenAlex, configure OPENALEX_API_KEY through a private environment if needed. Keep source content and credentials outside version control.

Indexed records use the original relevance gate and document deduplication. A reviewed excerpt may supersede an existing headline with matching title and date. The older row stays in storage. Confirm document and vector counts and check smoke queries after import. Research abstracts and publisher excerpts have different levels of detail. Treat them as attributed source material and review any high-stakes conclusions with a qualified reviewer.

## Interpreting results

The evidence endpoint accepts up to eight `subqueries`. Each receives a lexical shortlist of up to three candidates merged with the hybrid pool. The cross-encoder scores the added candidates against the question that surfaced them. These searches reuse the existing index.

Live discovery uses `regional.py` to select up to eight fixed or allowlisted search phrases per topic across registered sources. For example, a food safety query can include Punjab Food Authority posts when its registry entry is enabled and the robots check permits access. A trace entry of “checked” records a lookup attempt. Only returned references establish that material was used. Transient excerpts do not update the live index or a snapshot. Missing sources, unavailable endpoints and empty results can leave a question unresolved.

Sufficiency counts distinct current documents, subject and geographic matches, and coverage of recognized decision factors. Historical sources are labeled as background. Inspect the trace for registry checks, unsuccessful attempts and unresolved requirements. Three reports can describe the same event. Verify independence, dates and direct support before using the citations in a formal evaluation.
