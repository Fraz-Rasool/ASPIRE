# Start the ASPIRE backend on THIS laptop. Everything stays on the E: drive:
#   Python environment  ..\_dev\av            (or .venv in this folder if it exists)
#   AI models           ..\_dev\hf            (download once: download_models.py with HF_HOME set, see guide)
#   database + index    runtime\local          (SQLite + ChromaDB)
#   dataset files       ..\Aspire Dataset
# n8n runs separately in Docker Desktop (your own container on http://localhost:5678).
# Leave this window open while ASPIRE is in use.
$ErrorActionPreference='Stop'
. (Join-Path $PSScriptRoot 'Set-ProjectEnvironment.ps1')
Set-Location -LiteralPath $PSScriptRoot
$root=Split-Path $PSScriptRoot
Get-Content -LiteralPath '.env' | ForEach-Object { if ($_ -match '^([^#=]+)=(.*)$' -and $matches[1] -ne 'DATA_ROOT') { [Environment]::SetEnvironmentVariable($matches[1],$matches[2],'Process') } }
$env:DATA_ROOT=Join-Path $root 'Aspire Dataset'
$env:STATE_ROOT=Join-Path $PSScriptRoot 'runtime\local'
New-Item -ItemType Directory -Force $env:STATE_ROOT | Out-Null
$env:DATABASE_URL='sqlite:///'+($env:STATE_ROOT -replace '\\','/')+'/aspire.db'
$env:HF_HOME=Join-Path $root '_dev\hf'; $env:HF_HUB_OFFLINE='1'
$env:TMP=Join-Path $root '_dev\scratch\tmp'; $env:TEMP=$env:TMP; New-Item -ItemType Directory -Force $env:TMP | Out-Null
$python=Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (-not (Test-Path $python)) { $python=Join-Path $root '_dev\av\Scripts\python.exe' }
Write-Host "ASPIRE backend: state $env:STATE_ROOT, dataset $env:DATA_ROOT"
# 0.0.0.0 so the n8n Docker container can reach it through host.docker.internal:8000
& $python -m uvicorn app:app --host 0.0.0.0 --port 8000
