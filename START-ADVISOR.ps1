$ErrorActionPreference = 'Stop'
$oldWeb = $env:WEB_PORT
$oldApi = $env:API_PORT
Push-Location -LiteralPath $PSScriptRoot
try {
    $required = @(
        'backend/app/main.py', 'backend/app/forecast_runs.py', 'backend/app/ml_duration.py',
        'ml/models/unit_cycle_rf.joblib', 'ml/models/equipment_rf.joblib',
        'data/reference/active-reference-profile.json', 'frontend/workshop-3d.js',
        'defense/evidence.js', 'demo/seed_advisor.py', 'compose.override.yaml'
    )
    $missing = @($required | Where-Object { -not (Test-Path -LiteralPath $_ -PathType Leaf) })
    if ($missing.Count -gt 0) {
        throw ("Open the combined checkout with both contributors' changes. Missing files include " + ($missing -join ', '))
    }
    $env:WEB_PORT = '8090'
    $env:API_PORT = '8091'
    $compose = @('compose', '-p', 'sylva-advisor', '-f', 'compose.yaml', '-f', 'compose.override.yaml')
    & docker @compose up --build -d --wait db api web
    if ($LASTEXITCODE -ne 0) { throw 'Check Docker Desktop and the availability of ports 8090 and 8091.' }
    $script = Get-Content -LiteralPath './demo/seed_advisor.py' -Raw -Encoding UTF8
    $script | & docker @compose exec -T api python -
    if ($LASTEXITCODE -ne 0) { throw 'Demo data check failed. Existing orders have been retained.' }
    $health = Invoke-RestMethod -Uri 'http://127.0.0.1:8090/api/health' -TimeoutSec 10
    if ($health.status -ne 'ok') { throw 'The manager interface cannot reach the API.' }
    $catalog = Invoke-RestMethod -Uri 'http://127.0.0.1:8090/api/catalog/products' -TimeoutSec 10
    if (@($catalog.products).Count -ne 10) { throw 'Expected the integrated ten-product catalog.' }
    $study = Invoke-WebRequest -UseBasicParsing -Uri 'http://127.0.0.1:8090/defense/' -TimeoutSec 10
    if ($study.StatusCode -ne 200) { throw 'Study page missing.' }
    Write-Output 'Manager     http://127.0.0.1:8090/#orders'
    Write-Output 'Study       http://127.0.0.1:8090/defense/'
    Write-Output 'Model       http://127.0.0.1:8090/ml/'
    Write-Output 'API         http://127.0.0.1:8091/docs'
} finally {
    $env:WEB_PORT = $oldWeb
    $env:API_PORT = $oldApi
    Pop-Location
}
