param([ValidateSet('Run','Evaluate','Test','Review','Demo')][string]$Action='Run')
$ErrorActionPreference='Stop'
$project=Split-Path $PSScriptRoot
$dev=Join-Path $project '_dev'
$env:ASPIRE_ENV=Join-Path $dev 'rag.env'
$env:TEMP=$env:TMP=$env:TMPDIR=Join-Path $dev 'scratch'
$env:HF_HOME=Join-Path $dev 'hf'
$env:HF_HUB_OFFLINE='1'
$env:XDG_CACHE_HOME=Join-Path $dev 'cache'
$env:TIKTOKEN_CACHE_DIR=Join-Path $dev 'cache\tiktoken'
$env:PIP_CACHE_DIR=Join-Path $dev 'pipcache'
$env:ANONYMIZED_TELEMETRY='False'
$env:LITELLM_LOCAL_MODEL_COST_MAP='True'
$env:PYTHONDONTWRITEBYTECODE='1'
$env:OMP_NUM_THREADS=$env:MKL_NUM_THREADS='4'
$rag=Join-Path $dev 'ragvenv\Scripts\python.exe'
$ingest=Join-Path $project 'Aspire_Ingestion'
$av=Join-Path $dev 'av\Scripts\python.exe'
$env:STATE_ROOT=Join-Path $ingest 'runtime\local'
$env:ASPIRE_API_KEY=((Get-Content -LiteralPath (Join-Path $ingest '.env') | Where-Object {$_ -match '^ASPIRE_API_KEY='}) -split '=',2)[1].Trim()
if (!(Test-Path -LiteralPath $env:ASPIRE_ENV)) {throw 'Configure _dev\rag.env first'}
function Test-AspireService([int]$Port,[string]$Title) {
    try {$spec=Invoke-RestMethod "http://127.0.0.1:$Port/openapi.json" -TimeoutSec 5}
    catch {return $false}
    if ($spec.info.title -ne $Title){throw "Another service occupies port $Port"}
    return $true
}
function Start-AspireLocalProcess($File,$Arguments,$Directory,$Name) {
    Start-Process -FilePath $File -ArgumentList $Arguments -WorkingDirectory $Directory -WindowStyle Hidden -RedirectStandardOutput "$dev/$Name.log" -RedirectStandardError "$dev/$Name-error.log" -PassThru
}
function Wait-AspireService($Process,$Port,$Title){
    for ($i=0;$i -lt 60;$i++){
        if($Process.HasExited){throw "Startup failed on $Port. Inspect _dev error logs."}
        if(Test-AspireService $Port $Title){return}
        Start-Sleep -Seconds 1
    }
    throw "Service timeout on port $Port"
}
Push-Location $project
try{
    if($Action -eq 'Test'){
        & $rag -m Aspire_Global_RAG.db
        if($LASTEXITCODE){throw 'Check database configuration'}
        & $rag -c "import asyncio,pytest; asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy());raise SystemExit(pytest.main(['Aspire_Global_RAG','Aspire_Agents/tests','Aspire_Debate/tests','Aspire_Simulation/tests','-p','no:cacheprovider','-q']))"
        if($LASTEXITCODE){throw 'Tests failed'}
        return
    }
    if($Action -eq 'Review'){
        & $rag -m Aspire_Global_RAG.publishers list
        return
    }
    $env:PYTHONPATH="$project;$ingest"
    if(!(Test-AspireService 8000 'ASPIRE evidence')){
        $p=Start-AspireLocalProcess $av '-m uvicorn Aspire_Agents.evidence_host:app --host 127.0.0.1 --port 8000' $ingest 'evidence'
        Wait-AspireService $p 8000 'ASPIRE evidence'
    }
    $env:RAG_PORT='8001'
    if($Action -eq 'Evaluate'){
        $env:RAG_PORT='8002'
        $env:LIVE_MODE='false'
        $env:EVALUATION_MODE='true'
        $env:PINNED_MODEL='groq/openai/gpt-oss-120b'
        $env:LLM_MODE='free'
    }
    $port=$env:RAG_PORT
    $base="http://127.0.0.1:$port"
    if(!(Test-AspireService $port 'ASPIRE Global RAG')){
        $p=Start-AspireLocalProcess $rag '-m Aspire_Global_RAG.server' $project "rag-$port"
        Wait-AspireService $p $port 'ASPIRE Global RAG'
    }
    Write-Output "ASPIRE is running at $base/"
    if($Action -eq 'Evaluate'){
        & $rag -m Aspire_Global_RAG.evaluate --target "$dev/review-$(Get-Date -Format yyyyMMdd-HHmmss)"
        if($LASTEXITCODE){throw 'Review failed'}
    }
    if($Action -eq 'Demo'){
        $job=Invoke-RestMethod "$base/api/global-rag/runs" -Method Post -ContentType 'application/json' -InFile "$PSScriptRoot/examples/perfumes.json"
        Write-Output "$base/#$($job.run_id)"
        do {
            Start-Sleep -Seconds 2
            $result=Invoke-RestMethod "$base$($job.url)"
        } while ($result.status -in 'queued','running')
        if($result.status -ne 'complete'){throw $result.error}
        $result.output | ConvertTo-Json -Depth 64 | Set-Content "$dev/demo.json" -Encoding UTF8
        $result.output.quality
    }
} finally {Pop-Location}
