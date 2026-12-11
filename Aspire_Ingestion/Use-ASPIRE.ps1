param(
 [ValidateSet('Sync','PDFs','Tables','Jobs','Query','Prices','Snapshot','Health','Reprocess','Review','Rejected','Report','Alerts','Due','SetupN8n','RunWorkflows')][string]$Action='Health',
 [string]$Text='bakery expansion food costs in Pakistan',
 [string]$Domain='Food and Beverages',
 [string]$Name='',
 [string]$Container='',   # n8n container name when n8n was not started from this folder's compose.yaml (e.g. n8n)
 [string]$Kind='LIVE_RSS',   # for -Action Due: LIVE_RSS | LIVE_API | REMOTE_FILE | LIVE_WEB
 [int]$Hours=24,           # for -Action Report
 [int]$TopK=8,
 [switch]$Background,   # include undated background reports (PDFs) in Query results
 [switch]$Raw           # print the full JSON instead of the readable table
)
$ErrorActionPreference='Stop'
. (Join-Path $PSScriptRoot 'Set-ProjectEnvironment.ps1')
$configuration=@{}
Get-Content -LiteralPath (Join-Path $PSScriptRoot '.env') | ForEach-Object { if ($_ -match '^([^#=]+)=(.*)$') { $configuration[$matches[1]]=$matches[2] } }
$headers=@{'X-API-Key'=$configuration.ASPIRE_API_KEY}
$base='http://localhost:8000'
$python=Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (-not (Test-Path $python)) { $python=Join-Path (Split-Path $PSScriptRoot) '_dev\av\Scripts\python.exe' }   # this laptop: venv on E: in _dev
$state=if ($env:STATE_ROOT) { $env:STATE_ROOT } elseif (Test-Path (Join-Path $PSScriptRoot 'runtime\local')) { Join-Path $PSScriptRoot 'runtime\local' } else { Join-Path $PSScriptRoot 'runtime' }
function Call-API([string]$method,[string]$path,$body=$null) {
 $requestOptions=@{Uri=$base+$path;Method=$method;Headers=$headers;TimeoutSec=300}
 if ($null -ne $body) { $requestOptions.ContentType='application/json';$requestOptions.Body=($body|ConvertTo-Json -Depth 10) }
 Invoke-RestMethod @requestOptions
}
switch ($Action) {
 'Health' { Call-API GET '/health' }
 'Sync' { Call-API POST '/api/registry/sync' }
 'Jobs' { Call-API GET '/api/jobs' | ConvertTo-Json -Depth 8 }
 'Query' {
  $r=Call-API POST '/api/retrieve' @{text=$Text;domain=$Domain;top_k=$TopK;include_background=[bool]$Background}
  if ($Raw) { $r | ConvertTo-Json -Depth 8; break }
  $i=0
  $r.evidence | ForEach-Object { $i++; $m=$_.metadata
   [pscustomobject]@{ '#'=$i; Score=$_.rerank_score; Geo=$m.geography; Date=([string]$m.published_at).Substring(0,[Math]::Min(10,([string]$m.published_at).Length)); Kind=$m.content_kind; Type=$m.data_type; Publisher=$m.publisher; Title=$m.title; Page=$m.page } } | Format-Table -AutoSize -Wrap
  ''
  "Relevant chunks: $($r.relevant_chunks)   Distinct documents: $($r.distinct_documents)   Distinct publishers: $($r.distinct_publishers)   Pakistan documents: $($r.local_documents)"
  "Limited evidence (BR-10): $($r.limited_evidence)   Limited local evidence: $($r.limited_local_evidence)   Confidence cap: $($r.confidence_cap)"
  "Retrieval: $($r.retrieval.mode)   Background reports included: $($r.background_included)"
 }
 'Prices' { Call-API GET ('/api/observations?metric='+[uri]::EscapeDataString($Text)+'&limit=20&include_provisional=true') | ConvertTo-Json -Depth 8 }
 'Snapshot' { if (-not $Name) { throw 'Supply -Name, for example kb_pilot_v6' }; Call-API POST ('/api/snapshots/'+[uri]::EscapeDataString($Name)) | ConvertTo-Json -Depth 6 }
 'Reprocess' { & $python (Join-Path $PSScriptRoot 'reprocess.py') }
 'Review' { if ($Background) { & $python (Join-Path $PSScriptRoot 'evaluate.py') --background } else { & $python (Join-Path $PSScriptRoot 'evaluate.py') } }
 'Report' {
  $r=Call-API GET ('/api/report?hours='+$Hours)
  if ($Raw) { $r | ConvertTo-Json -Depth 8; break }
  "Last $Hours h: $($r.totals.jobs) jobs, $($r.totals.added) documents added, $($r.totals.duplicates) duplicates, $($r.totals.rejected) rejected, $($r.totals.failed) failed jobs"
  "`nDocuments per domain (SRS target 100-300):"
  $r.coverage.PSObject.Properties | ForEach-Object { [pscustomobject]@{Domain=$_.Name;Documents=$_.Value.documents;Status=$_.Value.status} } | Format-Table -AutoSize
  if ($r.problem_sources.Count) { "Sources needing attention:"; $r.problem_sources | ForEach-Object { [pscustomobject]@{Source=$_.name;Issues=($_.issues -join '; ');LastError=$_.last_error} } | Format-Table -AutoSize -Wrap } else { 'No problem sources.' }
 }
 'Alerts' { Call-API GET '/api/alerts?limit=30' | ForEach-Object { [pscustomobject]@{At=$_.at;Severity=$_.severity;Workflow=$_.workflow;Node=$_.node;Message=$_.message} } | Format-Table -AutoSize -Wrap }
 'Due' { Call-API GET ('/api/sources/due?force=true&kind='+$Kind) | ForEach-Object { [pscustomobject]@{Source=$_.source_id;Name=$_.name;Mode=$_.mode;Url=$_.url} } | Format-Table -AutoSize -Wrap }
 'SetupN8n' { Push-Location $PSScriptRoot; try { if ($Container) { & $python (Join-Path $PSScriptRoot 'setup_n8n.py') --container $Container } else { & $python (Join-Path $PSScriptRoot 'setup_n8n.py') } } finally { Pop-Location } }
 'RunWorkflows' { Push-Location $PSScriptRoot; try { if ($Container) { & $python (Join-Path $PSScriptRoot 'run_workflows.py') --container $Container } else { & $python (Join-Path $PSScriptRoot 'run_workflows.py') } } finally { Pop-Location } }
 'Rejected' {
  $f=Get-ChildItem (Join-Path $state 'rejected') -Filter *.jsonl -ErrorAction SilentlyContinue | Sort-Object Name | Select-Object -Last 1
  if (-not $f) { 'No rejected items logged yet.'; break }
  Get-Content $f.FullName -Encoding UTF8 | ForEach-Object { $x=$_ | ConvertFrom-Json; [pscustomobject]@{Reason=$x.reason; Sim=$x.similarity; Domain=$x.domain; Title=$x.title} } | Format-Table -AutoSize -Wrap
 }
 {$_ -in 'PDFs','Tables'} {
  $hint=if ($Action -eq 'PDFs') {'pdf'} else {'pbs_prices'}
  $sources=Call-API GET '/api/sources?kind=LOCAL_FILE'
  foreach ($s in $sources) { if ($s.parser_hint -eq $hint) { Call-API POST '/api/ingest' @{source_id=$s.source_id;mode='file'} } }
 }
}
