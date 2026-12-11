# Each legacy suite owns process-global configuration and therefore runs in its own interpreter.
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'Set-ProjectEnvironment.ps1')
$env:HF_HUB_OFFLINE = '1'
$env:ANONYMIZED_TELEMETRY = 'False'
Push-Location $PSScriptRoot
try {
    foreach ($suite in @('test_quality', 'test_extract', 'test_pipeline', 'test_phase3', 'test_phase4', 'test_modular_compatibility')) {
        & $python -m pytest -q (Join-Path 'tests' ($suite + '.py')) `
            --basetemp (Join-Path $env:TMP ('pytest-' + $suite)) -o cache_dir=.pytest_cache
        if ($LASTEXITCODE -ne 0) { throw "Test suite failed: $suite" }
    }
} finally {
    Pop-Location
}
