# Process-only settings. Project Python commands use the E:-based virtual environment.
$projectWorkspace = Split-Path $PSScriptRoot
$env:TMP = Join-Path $projectWorkspace '_dev\scratch\tmp'
$env:TEMP = $env:TMP
$env:TMPDIR = $env:TMP
$env:HF_HOME = Join-Path $projectWorkspace '_dev\hf'
$env:PIP_CACHE_DIR = Join-Path $projectWorkspace '_dev\pipcache'
$env:XDG_CACHE_HOME = Join-Path $projectWorkspace '_dev\cache'
$env:TORCH_HOME = Join-Path $projectWorkspace '_dev\cache\torch'
New-Item -ItemType Directory -Force $env:TMP | Out-Null
$python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $python)) {
    $python = Join-Path $projectWorkspace '_dev\av\Scripts\python.exe'
}
if (-not (Test-Path -LiteralPath $python)) {
    throw 'Create a Python virtual environment on the project drive before running ASPIRE.'
}
